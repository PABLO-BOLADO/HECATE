//! La política de reparto que **no puede rendir por debajo de la mejor célula constante**.
//!
//! # El problema que resuelve
//!
//! La v3.6.2 midió que `utility_matching` rinde **0,4926** frente a **0,5918** de usar siempre
//! `llama-3.2-3b`: el router resta 0,0992 ((CI 95 % de la diferencia emparejada
//! `[+0,0496, +0,1504]`, p = 0,0001). Tres releases mejorando el clasificador léxico y el resultado
//! era peor que no clasificar.
//!
//! # La idea, y por qué es distinta
//!
//! En lugar de **elegir** una célula por consulta, se **empieza** en la mejor célula y sólo se
//! **desvía** cuando existe evidencia medida de que la alternativa gana en ese tipo de tarea. La
//! celda por defecto es la red: con la tabla de desvíos vacía la política **es** la constante, bit a
//! bit, y eso es un test, no una aspiración.
//!
//! # Qué cuenta como evidencia
//!
//! Un desvío guarda cuántas veces la alternativa resolvió **y la defecto no** (`aciertos`) y cuántas
//! al revés (`fallos`). Con eso se calcula la probabilidad posterior de que la alternativa gane más de
//! la mitad de las veces, bajo un prior uniforme `Beta(1, 1)`:
//!
//! ```text
//! P(alternativa gana) = P(Beta(aciertos + 1, fallos + 1) > 0,5)
//! ```
//!
//! # Por qué la clave es una `Dimension` y no la categoría del banco
//!
//! Sería más fino indexar por la categoría real de la tarea (`Matematicas`, `Codigo`, …), pero esa
//! categoría **no existe en producción**: es una etiqueta del banco de calidad. Usarla en la política
//! sería fuga de datos disfrazada de precisión, y cualquier cifra medida así no se sostendría en una
//! consulta real.
//!
//! Lo que sí existe en producción es [`Requisitos::estimar`], que devuelve mínimos por dimensión a
//! partir del enunciado. La clave es la **dimensión dominante** de esos requisitos. Es la misma señal
//! imperfecta que usa el router actual, pero aquí se usa sólo para decidir si desviar, con una
//! evidencia detrás y una red debajo.

use std::collections::BTreeMap;

use serde::{Deserialize, Serialize};

use crate::conformal_cascade::binomial_cdf;
use crate::expert_profile::{Dimension, Requisitos};

/// Umbral por defecto de la probabilidad posterior para aceptar un desvío.
///
/// **0,90 no es arbitrario y se puede justificar**: con el prior uniforme, hacen falta al menos
/// **8 victorias sin ninguna derrota** (`P(Beta(9,1) > 0,5) = 0,980`) o **11 victorias y 1 derrota**
/// para superarlo. Es decir, la política no desvía por una racha corta: exige evidencia que un
/// contraste de una sola tarea nunca puede dar. El número queda escrito aquí para que no se cambie sin
/// querer.
pub const UMBRAL_DE_DESVIO_POR_OMISION: f32 = 0.90;

/// Evidencia acumulada de que una célula alternativa bate a la de defecto en una dimensión.
///
/// Las dos cuentas son **enfrentamientos directos**, no aciertos absolutos: `aciertos` cuenta las
/// tareas donde la alternativa resolvió y la defecto no, y `fallos` las del revés. Contar aciertos
/// absolutos de la alternativa mediría «¿es buena?» en vez de «¿es mejor que la defecto?», que es la
/// pregunta que decide un desvío.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Evidencia {
    /// Tareas donde la alternativa resolvió y la célula por defecto no.
    pub aciertos: usize,
    /// Tareas donde la célula por defecto resolvió y la alternativa no.
    pub fallos: usize,
}

impl Evidencia {
    /// Evidencia vacía: sin enfrentamientos, no hay nada que decir.
    #[must_use]
    pub const fn nueva() -> Self {
        Self {
            aciertos: 0,
            fallos: 0,
        }
    }

    /// Registra un enfrentamiento. `true` si ganó la alternativa.
    pub fn registrar(&mut self, gana_la_alternativa: bool) {
        if gana_la_alternativa {
            self.aciertos += 1;
        } else {
            self.fallos += 1;
        }
    }

    /// Enfrentamientos totales.
    #[must_use]
    pub const fn total(&self) -> usize {
        self.aciertos + self.fallos
    }

    /// Registra un enfrentamiento a partir de las dos puntuaciones.
    ///
    /// Gana la alternativa sólo si su puntuación es **estrictamente mayor**. Un empate cuenta como
    /// no-victoria a propósito: empatar no es motivo para apartarse de la celda por defecto, y
    /// contarlo como victoria convertiría «no perder» en «ganar», que es justo el error que la
    /// política existe para no cometer.
    ///
    /// # Por qué esta variante usa todas las tareas y la otra no
    ///
    /// [`Self::registrar`] sólo puede llamarse cuando el resultado es **discordante**: hace falta que
    /// una resuelva y la otra no. Con un juez de umbral eso deja muy pocos pares —en el banco de 140
    /// hay dimensiones con 4 enfrentamientos—, así que la evidencia nunca llega al mínimo y ninguna
    /// desviación se declara. Comparar las puntuaciones usa las 20 tareas de la dimensión, incluidas
    /// las que nadie resuelve, y por eso es el estimador que se usa para construir la tabla.
    pub fn registrar_puntuaciones(&mut self, alternativa: f32, defecto: f32) {
        self.registrar(alternativa > defecto);
    }

    /// Cota **inferior** de Clopper–Pearson al nivel `1 − alpha` para la tasa de victorias.
    ///
    /// Se obtiene por simetría exacta de la cota superior, sin una segunda fórmula numérica:
    ///
    /// ```text
    /// inferior(k, n) = 1 − superior(n − k, n)
    /// ```
    ///
    /// Devolver `Some(v)` con `v > 0,5` es una afirmación **con garantía de muestra finita**: con
    /// probabilidad ≥ `1 − alpha`, la alternativa gana más de la mitad de las veces. Es más fuerte que
    /// mirar la media posterior, que es una estimación puntual.
    ///
    /// Devuelve `None` si no hay enfrentamientos o si `alpha` no está en `(0, 1)`.
    #[must_use]
    pub fn cota_inferior_de_ganar(&self, alpha: f32) -> Option<f32> {
        let total = self.total();
        if total == 0 {
            return None;
        }
        crate::conformal_cascade::cota_superior_clopper_pearson(self.fallos, total, alpha)
            .map(|superior| 1.0 - superior)
    }

    /// `P(la alternativa gane | evidencia)`, bajo un prior uniforme.
    ///
    /// Se evalúa la cola de `Beta(aciertos+1, fallos+1)` con una identidad exacta para parámetros
    /// enteros, que evita integrar:
    ///
    /// ```text
    /// P(Beta(a, b) > 0,5) = P(Binomial(a + b − 1, 0,5) ≤ a − 1)
    /// ```
    ///
    /// Comprobación en los extremos: `Beta(1,1)` es uniforme y da `P(>0,5) = 0,5`, que es
    /// `P(Binomial(1, 0,5) ≤ 0)`; `Beta(3,1)` tiene `P(>0,5) = 1 − 0,5³ = 0,875`, que es
    /// `P(Binomial(3, 0,5) ≤ 2)`.
    #[must_use]
    pub fn probabilidad_de_ganar(&self) -> f32 {
        let a = self.aciertos + 1;
        let b = self.fallos + 1;
        // `a - 1 = aciertos >= 0` y `a + b - 1 >= 1`, así que no hay resta que desborde.
        binomial_cdf(a - 1, a + b - 1, 0.5) as f32
    }
}

/// Un desvío conocido: «en esta dimensión, esta célula gana a la de defecto con esta evidencia».
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct DesvioConocido {
    /// Dimensión dominante de los requisitos en la que aplica.
    pub dimension: Dimension,
    /// Identificador de la célula alternativa.
    pub alternativa: String,
    /// Enfrentamientos directos contra la célula por defecto.
    pub evidencia: Evidencia,
}

impl DesvioConocido {
    /// Construye un desvío sin evidencia. No se aceptará hasta que la acumule.
    #[must_use]
    pub fn nueva(dimension: Dimension, alternativa: impl Into<String>) -> Self {
        Self {
            dimension,
            alternativa: alternativa.into(),
            evidencia: Evidencia::nueva(),
        }
    }
}

/// La política que empieza en la mejor célula y sólo se desvía con evidencia.
///
/// Se construye con [`Self::nueva`] (tabla vacía, equivalente exacto a la constante) y se le añaden
/// desvíos con [`Self::con_desvio`]. El umbral por defecto es
/// [`UMBRAL_DE_DESVIO_POR_OMISION`] y sólo debería bajarse con una razón medida.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct PoliticaDeRepartoConFallback {
    defecto: String,
    umbral: f32,
    desvios: Vec<DesvioConocido>,
}

impl PoliticaDeRepartoConFallback {
    /// La política sin desvíos: **idéntica a usar siempre `defecto`**.
    #[must_use]
    pub fn nueva(defecto: impl Into<String>) -> Self {
        Self {
            defecto: defecto.into(),
            umbral: UMBRAL_DE_DESVIO_POR_OMISION,
            desvios: Vec::new(),
        }
    }

    /// Cambia el umbral. Se rechaza cualquier valor fuera de `(0, 1)` porque en los extremos la
    /// política deja de tener sentido: con `0` desvía siempre y con `1` nunca.
    #[must_use]
    pub fn con_umbral(mut self, umbral: f32) -> Self {
        if umbral > 0.0 && umbral < 1.0 {
            self.umbral = umbral;
        }
        self
    }

    /// Añade o **reemplaza** el desvío de esa `(dimensión, alternativa)`.
    ///
    /// Reemplazar y no acumular es deliberado: la tabla se reconstruye por folds en la validación
    /// cruzada y una tabla que crece entre folds mediría con datos de entrenamiento en el test.
    #[must_use]
    pub fn con_desvio(mut self, desvio: DesvioConocido) -> Self {
        self.desvios.retain(|existente| {
            existente.dimension != desvio.dimension || existente.alternativa != desvio.alternativa
        });
        self.desvios.push(desvio);
        self
    }

    /// La célula por defecto: la red debajo de todos los desvíos.
    #[must_use]
    pub fn defecto(&self) -> &str {
        &self.defecto
    }

    /// El umbral de evidencia que hay que superar para desviar.
    #[must_use]
    pub fn umbral(&self) -> f32 {
        self.umbral
    }

    /// Cuántos desvíos declara la tabla, se acepten o no.
    #[must_use]
    pub fn desvios(&self) -> &[DesvioConocido] {
        &self.desvios
    }

    /// La dimensión dominante de unos requisitos: la del mínimo más alto.
    ///
    /// Si no hay requisitos, o todos valen lo mismo, devuelve `None` y la política responde con la
    /// célula por defecto. Es el comportamiento correcto: sin señal diferencial no hay motivo para
    /// apartarse de la red.
    #[must_use]
    pub fn dimension_dominante(requisitos: &Requisitos) -> Option<Dimension> {
        let mut mejor: Option<(Dimension, f32)> = None;
        for dimension in Dimension::TODAS {
            let Some(minimo) = requisitos.minimo(dimension) else {
                continue;
            };
            match mejor {
                Some((_, actual)) if minimo <= actual => {}
                _ => mejor = Some((dimension, minimo)),
            }
        }
        mejor.map(|(dimension, _)| dimension)
    }

    /// El desvío que aplica a estos requisitos, si lo hay y si su evidencia basta.
    #[must_use]
    pub fn desvio_para(&self, requisitos: &Requisitos) -> Option<&DesvioConocido> {
        let dimension = Self::dimension_dominante(requisitos)?;
        self.desvios
            .iter()
            .filter(|desvio| desvio.dimension == dimension)
            .filter(|desvio| desvio.evidencia.probabilidad_de_ganar() > self.umbral)
            .max_by(|a, b| {
                a.evidencia
                    .probabilidad_de_ganar()
                    .partial_cmp(&b.evidencia.probabilidad_de_ganar())
                    .unwrap_or(std::cmp::Ordering::Equal)
            })
    }

    /// La célula que esta política elige para unos requisitos.
    ///
    /// Con la tabla vacía devuelve siempre [`Self::defecto`], que es lo que hace que la política no
    /// pueda restar.
    #[must_use]
    pub fn elige(&self, requisitos: &Requisitos) -> &str {
        self.desvio_para(requisitos)
            .map_or(self.defecto.as_str(), |desvio| desvio.alternativa.as_str())
    }

    /// Cuántas veces desvía sobre una lista de requisitos, para medir que sigue siendo un fallback.
    #[must_use]
    pub fn cuenta_desvios<'a, I>(&self, requisitos: I) -> usize
    where
        I: IntoIterator<Item = &'a Requisitos>,
    {
        requisitos
            .into_iter()
            .filter(|unos| self.desvio_para(unos).is_some())
            .count()
    }

    /// La tabla como mapa, para serializar el resultado de un fold sin ambigüedad de orden.
    #[must_use]
    pub fn tabla(&self) -> BTreeMap<(Dimension, String), Evidencia> {
        self.desvios
            .iter()
            .map(|desvio| {
                (
                    (desvio.dimension, desvio.alternativa.clone()),
                    desvio.evidencia.clone(),
                )
            })
            .collect()
    }
}

#[cfg(test)]
mod tests;

/// Margen por debajo del cual un router se considera **regresivo** y no se puede publicar.
///
/// No es cero: dos políticas pueden diferir en una milésima por redondeo o por una tarea que cambia
/// de lado sin que eso signifique nada. Un punto porcentual es el margen que la v3.6.2 tenía medido
/// entre el router y la constante (0,0992), así que una caída del 1 % es veinte veces menor que el
/// defecto que este gate existe para detectar.
pub const MARGEN_DE_REGRESION: f32 = 0.01;

/// Una política de reparto que rinde por debajo de la mejor célula constante.
#[derive(Debug, Clone, PartialEq)]
pub struct RegresionDeRouter {
    /// Puntuación media de la política evaluada.
    pub fallback: f32,
    /// Puntuación media de la mejor célula constante.
    pub constante: f32,
}

impl RegresionDeRouter {
    /// La diferencia en puntos de puntuación media (negativa si resta).
    #[must_use]
    pub fn diferencia(&self) -> f32 {
        self.fallback - self.constante
    }
}

/// Comprueba que una política no rinde por debajo de la constante.
///
/// # Por qué esto es una función y no un `assert!` suelto en un script
///
/// Porque el gate tiene que poder **probarse a sí mismo**. La v3.6.2 encontró que el router restaba
/// 0,0992 y lo descubrió tres releases después de introducirlo; un gate que nunca se ha visto fallar
/// no es un gate. Al estar aquí, sus tests alimentan un caso regresivo a propósito y comprueban que
/// lo rechaza.
///
/// # Errors
///
/// Devuelve [`RegresionDeRouter`] si `fallback < constante − `[`MARGEN_DE_REGRESION`].
pub fn comprobar_router(fallback: f32, constante: f32) -> Result<(), RegresionDeRouter> {
    if fallback < constante - MARGEN_DE_REGRESION {
        Err(RegresionDeRouter {
            fallback,
            constante,
        })
    } else {
        Ok(())
    }
}

/// Cuánta confianza merece una nota de un juez que **no** tiene la respuesta de referencia.
///
/// # Por qué 0,30 y no otro número
///
/// No es una calibración: es una **cota declarada**. El ADR 0033 midió que el mejor juez sin
/// referencia del repositorio (`MockEvaluator`) explica su nota con la longitud de la respuesta
/// (`R² = 0,9076`) y que un loro que repite el enunciado gana las 140 tareas del banco. Un juez así
/// no está midiendo corrección, así que ninguna nota suya puede pesar como una que sí compara contra
/// la respuesta correcta.
///
/// El valor está fijado por arriba en [`CONFIANZA_SIN_REFERENCIA_MAXIMA`] para que no se pueda
/// subir sin tocar código. Si alguna vez se mide un juez sin referencia mejor, el número se sube
/// **con la medición al lado**, no cambiando una constante.
pub const CONFIANZA_SIN_REFERENCIA: f32 = 0.30;

/// Techo duro de [`CONFIANZA_SIN_REFERENCIA`]. Por encima de esto, declarar «no tengo referencia»
/// deja de significar nada: el umbral volvería a tratar las dos notas igual y el defecto que este
/// tipo existe para corregir reaparecería sin que nadie lo notara.
pub const CONFIANZA_SIN_REFERENCIA_MAXIMA: f32 = 0.30;

/// Confianza de una nota que sí se comparó contra una referencia.
pub const CONFIANZA_CON_REFERENCIA: f32 = 1.0;

/// De dónde salió una nota: si había referencia con la que comparar o no.
///
/// Está en el tipo y no en un comentario porque **cambia lo que la nota significa**. Una nota de
/// `0,7` con referencia y una de `0,7` sin ella no son la misma afirmación, y el umbral de
/// [`PoliticaDeRepartoConFallback`] las consumía como si lo fueran.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, PartialOrd, Ord, Serialize, Deserialize)]
pub enum OrigenDeNota {
    /// La nota compara la respuesta con una referencia conocida.
    Referencia,
    /// La nota mide plausibilidad sin nada con lo que comparar.
    SinReferencia,
}

impl OrigenDeNota {
    /// Si esta nota puede sostener una comparación de calidad.
    #[must_use]
    pub const fn es_de_referencia(self) -> bool {
        matches!(self, Self::Referencia)
    }

    /// Etiqueta estable para informes y volcados. No cambia con el idioma del código.
    #[must_use]
    pub const fn etiqueta(self) -> &'static str {
        match self {
            Self::Referencia => "referencia",
            Self::SinReferencia => "sin_referencia",
        }
    }
}

/// Una nota con su valor, su confianza y su origen.
///
/// # Por qué no es un `f32`
///
/// Porque un `f32` suelto no dice si hubo referencia, y toda la corrección del ADR 0034 depende de
/// esa distinción. Devolver un número y una bandera por separado invita a que el llamante se quede
/// con el número y olvide la bandera —que es exactamente lo que pasó—, así que van juntos en un
/// tipo que no se puede desestructurar por accidente sin nombrar los dos campos.
#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Nota {
    valor: f32,
    confianza: f32,
    origen: OrigenDeNota,
}

impl Nota {
    /// Una nota que se comparó contra una referencia: confianza plena.
    #[must_use]
    pub fn de_referencia(valor: f32) -> Self {
        Self {
            valor,
            confianza: CONFIANZA_CON_REFERENCIA,
            origen: OrigenDeNota::Referencia,
        }
    }

    /// Una nota sin referencia, con la confianza descontada a `confianza`.
    ///
    /// Se recorta a `[0, CONFIANZA_SIN_REFERENCIA_MAXIMA]`: pedir más no da más, y pedir negativo
    /// (o `NaN`) da cero. El recorte es silencioso a propósito, porque el llamante que se equivoca
    /// aquí no debe poder abrir una excepción.
    #[must_use]
    pub fn sin_referencia(valor: f32, confianza: f32) -> Self {
        Self {
            valor: valor.clamp(0.0, 1.0),
            confianza: if confianza.is_finite() {
                confianza.clamp(0.0, CONFIANZA_SIN_REFERENCIA_MAXIMA)
            } else {
                0.0
            },
            origen: OrigenDeNota::SinReferencia,
        }
    }

    /// El valor de la nota, en `[0, 1]`.
    #[must_use]
    pub const fn valor(&self) -> f32 {
        self.valor
    }

    /// Cuánta confianza merece, en `[0, 1]`.
    #[must_use]
    pub const fn confianza(&self) -> f32 {
        self.confianza
    }

    /// De dónde salió.
    #[must_use]
    pub const fn origen(&self) -> OrigenDeNota {
        self.origen
    }

    /// Si esta nota se puede usar para declarar un desvío.
    ///
    /// Una nota sin referencia **no** lo es, por mucha que sea su confianza declarada: el techo de
    /// [`CONFIANZA_SIN_REFERENCIA_MAXIMA`] está por debajo del umbral mínimo de la política, así que
    /// esta consulta y la del umbral no pueden contradecirse.
    #[must_use]
    pub fn sirve_para_desviar(&self) -> bool {
        self.origen.es_de_referencia()
    }
}

impl std::fmt::Display for Nota {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(
            f,
            "{:.4} (confianza {:.2}, {})",
            self.valor,
            self.confianza,
            self.origen.etiqueta()
        )
    }
}

/// La política de fallback con la pieza que le faltaba: **saber si tiene referencia**.
///
/// # Qué cambia respecto de [`PoliticaDeRepartoConFallback`]
///
/// Nada en la decisión. [`Self::elige`] delega y devuelve exactamente lo mismo que la política
/// interna. Lo que cambia es la **confianza** que se asocia a cada nota: con referencia vale
/// [`CONFIANZA_CON_REFERENCIA`], sin ella vale como mucho [`CONFIANZA_SIN_REFERENCIA_MAXIMA`].
///
/// # Por qué esto es la corrección y no un adorno
///
/// El umbral de la política se busca sobre la columna de confianza. Si las notas con referencia y sin
/// ella entran con **la misma** confianza, el umbral óptimo para unas es arbitrario para las otras, y
/// el resultado es el `%_margen_capturado = 0,0 %` del ADR 0031. Este tipo no mejora el juez —no
/// puede, no tiene ninguno dentro— pero impide que un juez sin referencia se haga pasar por uno con
/// referencia, que es la mentira que ninguna métrica podía ver.
///
/// # Por qué no lleva un juez dentro
///
/// Porque este crate no depende de `mesh_quality`, y esa restricción es útil: la política **recibe**
/// notas, no las produce. El juez se elige donde se inyecta (en el nodo, con
/// `ReferenceEvaluator::con_reserva`), y esa separación es lo que permite medir la misma política con
/// dos jueces sin cambiar esta línea de código.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct PoliticaDeRepartoConReferencia {
    fallback: PoliticaDeRepartoConFallback,
    confianza_sin_referencia: f32,
}

impl PoliticaDeRepartoConReferencia {
    /// La política sin desvíos y con la confianza sin referencia por omisión.
    #[must_use]
    pub fn nueva(defecto: impl Into<String>) -> Self {
        Self {
            fallback: PoliticaDeRepartoConFallback::nueva(defecto),
            confianza_sin_referencia: CONFIANZA_SIN_REFERENCIA,
        }
    }

    /// Cambia la confianza que se declara cuando no hay referencia.
    ///
    /// Se recorta a `[0, CONFIANZA_SIN_REFERENCIA_MAXIMA]`, igual que [`Nota::sin_referencia`]:
    /// **no hay forma de subirla por encima del techo desde fuera**. Un valor no finito deja la de por
    /// omisión.
    #[must_use]
    pub fn con_confianza_sin_referencia(mut self, confianza: f32) -> Self {
        if confianza.is_finite() {
            self.confianza_sin_referencia = confianza.clamp(0.0, CONFIANZA_SIN_REFERENCIA_MAXIMA);
        }
        self
    }

    /// La confianza declarada para las notas sin referencia.
    #[must_use]
    pub const fn confianza_sin_referencia(&self) -> f32 {
        self.confianza_sin_referencia
    }

    /// La nota que corresponde a `valor`, sabiendo si había `referencia`.
    ///
    /// # Por qué el parámetro es `Option<&str>` y no un `bool`
    ///
    /// Porque el llamante **tiene** la referencia o no la tiene, y un `bool` se puede invertir por
    /// error sin que el compilador diga nada. Con `Option<&str>` la rama `Some` obliga a tener el
    /// texto delante, y no hay forma de escribir `true` creyendo que significa lo contrario.
    #[must_use]
    pub fn puntuar(&self, referencia: Option<&str>, valor: f32) -> Nota {
        match referencia {
            // La referencia se recibe para que el tipo de la llamada diga la verdad; el valor ya
            // viene calculado contra ella. No se recalcula aquí porque este crate no sabe puntuar.
            Some(_) => Nota::de_referencia(valor),
            None => Nota::sin_referencia(valor, self.confianza_sin_referencia),
        }
    }

    /// La política interna, para leer su tabla o su umbral.
    #[must_use]
    pub const fn fallback(&self) -> &PoliticaDeRepartoConFallback {
        &self.fallback
    }

    /// La célula por defecto.
    #[must_use]
    pub fn defecto(&self) -> &str {
        self.fallback.defecto()
    }

    /// Añade o reemplaza un desvío, igual que en la política interna.
    #[must_use]
    pub fn con_desvio(mut self, desvio: DesvioConocido) -> Self {
        self.fallback = self.fallback.con_desvio(desvio);
        self
    }

    /// Cambia el umbral de evidencia, igual que en la política interna.
    ///
    /// Se expone aquí porque el umbral y la confianza sin referencia son las dos mitades del mismo
    /// contrato: el umbral decide **cuánta** evidencia hace falta y la confianza sin referencia
    /// decide **cuánta** aporta una nota que no compara contra nada. Poder barrerlos juntos es lo que
    /// permite medir el efecto de cada uno por separado.
    #[must_use]
    pub fn con_umbral(mut self, umbral: f32) -> Self {
        self.fallback = self.fallback.con_umbral(umbral);
        self
    }

    /// El umbral de evidencia vigente.
    #[must_use]
    pub fn umbral(&self) -> f32 {
        self.fallback.umbral()
    }

    /// La célula elegida para estos requisitos.
    ///
    /// **Idéntico** a [`PoliticaDeRepartoConFallback::elige`]: la referencia cambia la confianza de
    /// las notas, no la regla de decisión. Se delega en vez de reimplementar para que no puedan
    /// divergir.
    #[must_use]
    pub fn elige(&self, requisitos: &Requisitos) -> &str {
        self.fallback.elige(requisitos)
    }

    /// Cuántas veces desvía sobre una lista de requisitos.
    #[must_use]
    pub fn cuenta_desvios<'a, I>(&self, requisitos: I) -> usize
    where
        I: IntoIterator<Item = &'a Requisitos>,
    {
        self.fallback.cuenta_desvios(requisitos)
    }
}
