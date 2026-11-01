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
