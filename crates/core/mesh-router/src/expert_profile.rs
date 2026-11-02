//! El perfil multidimensional de un experto: una célula no tiene una sola función.
//!
//! # El defecto que corrige
//!
//! [`crate::expert_catalog::Experto`] tiene una sola dimensión de especialidad: `skill`. Eso
//! distingue «sabe matemáticas» de «sabe código», y no distingue un experto que razona bien pero
//! escribe mal de uno que hace lo contrario. **Una célula real no tiene una función: tiene un
//! perfil.**
//!
//! # Lo que este módulo NO hace
//!
//! No mide. Un `ExpertProfile` es un **registro de medidas**, y quien lo rellena es el instrumento
//! (`scripts/measure-expert-profiles.py`), no este código. Confundir el registro con la medida es la
//! forma más rápida de publicar un perfil inventado.
//!
//! # La regla de decisión: `shortfall_matching`
//!
//! [`ElegirPorCarencia`] elige, entre los expertos que **cumplen** los requisitos, el **más barato**.
//! No el mejor: si dos células cumplen y una cuesta la mitad, la cara sólo gana si la barata se queda
//! corta en alguna dimensión. Es lo contrario de «ordenar por media», que premia al experto con el
//! mejor promedio aunque falle justo en lo que la tarea necesita.

use std::collections::BTreeMap;

use serde::{Deserialize, Serialize};

/// Las dimensiones que se miden de una célula.
///
/// Son cuatro y no más a propósito: cada dimensión es una tanda de tareas con referencia, y una
/// quinta sin banco propio sería una columna con números sin procedencia.
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Dimension {
    /// Seguir un razonamiento de varios pasos.
    Razonamiento,
    /// Escribir código que haga lo que se pide.
    Codigo,
    /// Encontrar la causa de un fallo a partir de un síntoma.
    Depuracion,
    /// Usar una herramienta o un formato concreto sin salirse de él.
    UsoHerramientas,
}

impl Dimension {
    /// Las cuatro dimensiones, en orden estable.
    ///
    /// El orden importa: se usa para los informes y para el hash del perfil, y un `BTreeMap` con las
    /// claves en orden distinto daría un JSON distinto para el mismo perfil.
    pub const TODAS: [Self; 4] = [
        Self::Razonamiento,
        Self::Codigo,
        Self::Depuracion,
        Self::UsoHerramientas,
    ];

    /// Nombre corto, para informes y para las claves del JSON.
    #[must_use]
    pub const fn nombre(self) -> &'static str {
        match self {
            Self::Razonamiento => "razonamiento",
            Self::Codigo => "codigo",
            Self::Depuracion => "depuracion",
            Self::UsoHerramientas => "uso_herramientas",
        }
    }
}

/// El perfil medido de una célula.
///
/// `None` en una dimensión significa **no medida**, y no «mide cero». La diferencia decide: un
/// experto sin medir no puede ganar un reparto por carencia (no se sabe si cumple), mientras que uno
/// que mide cero no cumple nada.
#[derive(Debug, Clone, PartialEq, Default, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct ExpertProfile {
    /// Precisión en cada dimensión, en `0.0..=1.0`.
    #[serde(default)]
    pub dimensiones: BTreeMap<Dimension, f32>,
    /// Latencia p50 medida, en milisegundos.
    #[serde(default)]
    pub latencia_p50_ms: f64,
    /// VRAM que ocupa al cargarse, en GB.
    #[serde(default)]
    pub vram_gb: f32,
}

impl ExpertProfile {
    /// Un perfil con las cuatro dimensiones declaradas.
    ///
    /// Se piden las cuatro en el constructor porque un perfil a medias es la fuente de error más
    /// probable de este módulo: quien escribe `ExpertProfile::default()` y rellena dos dimensiones
    /// cree que las otras dos valen cero, y en realidad significan «no medidas».
    #[must_use]
    pub fn nuevo(razonamiento: f32, codigo: f32, depuracion: f32, uso_herramientas: f32) -> Self {
        let mut dimensiones = BTreeMap::new();
        dimensiones.insert(Dimension::Razonamiento, razonamiento);
        dimensiones.insert(Dimension::Codigo, codigo);
        dimensiones.insert(Dimension::Depuracion, depuracion);
        dimensiones.insert(Dimension::UsoHerramientas, uso_herramientas);
        Self {
            dimensiones,
            latencia_p50_ms: 0.0,
            vram_gb: 0.0,
        }
    }

    /// Declara la latencia y la VRAM medidas.
    #[must_use]
    pub fn con_recursos(mut self, latencia_p50_ms: f64, vram_gb: f32) -> Self {
        self.latencia_p50_ms = latencia_p50_ms;
        self.vram_gb = vram_gb;
        self
    }

    /// La precisión en una dimensión, o `None` si no se midió.
    #[must_use]
    pub fn dimension(&self, dimension: Dimension) -> Option<f32> {
        self.dimensiones.get(&dimension).copied()
    }

    /// `true` si las cuatro dimensiones están medidas.
    ///
    /// Sólo un perfil completo puede participar en un reparto por carencia: con una dimensión sin
    /// medir no se puede afirmar que la célula la cumple.
    #[must_use]
    pub fn esta_completo(&self) -> bool {
        Dimension::TODAS
            .iter()
            .all(|dimension| self.dimensiones.contains_key(dimension))
    }

    /// Media de las dimensiones medidas. **No se usa para repartir**, sólo para informar.
    ///
    /// Está aquí para que quien quiera ordenar por media lo haga explícitamente y no por accidente:
    /// ordenar por media es justo lo que [`ElegirPorCarencia`] existe para no hacer.
    #[must_use]
    pub fn media(&self) -> Option<f32> {
        if self.dimensiones.is_empty() {
            return None;
        }
        let suma: f32 = self.dimensiones.values().sum();
        Some(suma / self.dimensiones.len() as f32)
    }
}

/// Lo que una tarea exige, dimensión a dimensión.
///
/// Se construye desde el enunciado por heurística, igual que `classify_skill`, y por eso el umbral se
/// declara aparte: el requisito es una **estimación**, y elegir con una estimación exige margen.
#[derive(Debug, Clone, PartialEq, Default, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Requisitos {
    /// Mínimo exigido en cada dimensión, en `0.0..=1.0`.
    #[serde(default)]
    pub minimos: BTreeMap<Dimension, f32>,
}

impl Requisitos {
    /// Construye los requisitos a partir de una lista de `(dimensión, mínimo)`.
    #[must_use]
    pub fn nuevos(pares: &[(Dimension, f32)]) -> Self {
        let mut minimos = BTreeMap::new();
        for &(dimension, minimo) in pares {
            minimos.insert(dimension, minimo);
        }
        Self { minimos }
    }

    /// El mínimo exigido en una dimensión, o `None` si la tarea no la exige.
    #[must_use]
    pub fn minimo(&self, dimension: Dimension) -> Option<f32> {
        self.minimos.get(&dimension).copied()
    }

    /// Estima los requisitos a partir del enunciado.
    ///
    /// Es una **heurística de palabras clave**, con la misma debilidad que `classify_skill`: no
    /// entiende el enunciado, lo mira. Se documenta así porque un requisito mal estimado hace que
    /// `shortfall_matching` elija al experto equivocado con toda la razón del mundo.
    ///
    /// Los mínimos son deliberadamente bajos: una tarea que pide código no exige 0,9 en código, exige
    /// **algo** de código. Subirlos convertiría el reparto en «casi nadie cumple» y devolvería al
    /// orden por media por la puerta de atrás.
    #[must_use]
    pub fn estimar(enunciado: &str) -> Self {
        let texto = enunciado.to_lowercase();
        // Se **puntúa** cada dimensión y gana la que más evidencia reúne. La versión anterior
        // acumulaba dimensiones con `if` independientes, y por eso una tarea de depuración —que
        // empieza por «Codigo Python: …»— exigía código **y** depuración a la vez. Con dos mínimos
        // exigidos, `calidad_ponderada` promedia dos dimensiones y el reparto pierde resolución
        // justo en las tareas donde más falta hace.
        let mut puntuaciones: Vec<(Dimension, usize)> = Dimension::TODAS
            .iter()
            .map(|dimension| {
                let pistas = vocabulario(*dimension);
                let cuenta: usize = pistas
                    .iter()
                    .filter(|(pista, _)| texto.contains(*pista))
                    .map(|(_, peso)| *peso)
                    .sum();
                (*dimension, cuenta)
            })
            .collect();
        puntuaciones.sort_by_key(|(_, cuenta)| std::cmp::Reverse(*cuenta));

        let maximo = puntuaciones.first().map_or(0, |(_, cuenta)| *cuenta);
        // Una tarea sin ninguna pista exige razonamiento por omisión: es lo que un generalista hace
        // mejor y lo que menos se equivoca al suponer.
        if maximo == 0 {
            return Self::nuevos(&[(Dimension::Razonamiento, 0.30)]);
        }
        // Se quedan **todas** las dimensiones empatadas en el máximo: cuando una tarea pide de verdad
        // dos cosas a la vez, exigir sólo una escondería la otra.
        let pares: Vec<(Dimension, f32)> = puntuaciones
            .iter()
            .filter(|(_, cuenta)| *cuenta == maximo)
            .map(|(dimension, _)| (*dimension, 0.40))
            .collect();
        Self::nuevos(&pares)
    }

    /// `true` si la tarea no exige nada en ninguna dimensión.
    #[must_use]
    pub fn vacios(&self) -> bool {
        self.minimos.is_empty()
    }
}

/// El vocabulario con el que se estiman los requisitos de una tarea, **extraído del banco**.
///
/// # Por qué una tabla por dimensión y no cuatro listas suelas
///
/// La versión anterior tenía cuatro `if` con listas independientes y dos problemas medidos:
///
/// 1. **El vocabulario no era el del banco.** Las listas decían `codigo`, `funcion`, `script`; los
///    enunciados dicen «bucle for en **Python**», «constante en **Rust**», «define una **funcion**».
///    Resultado medido: `uso_herramientas` se detectaba el **0 %** de las veces y `código` el **10 %**.
///    Ver `docs/audit/routing-failure-analysis.md`.
/// 2. **Las dimensiones se acumulaban.** Una tarea de depuración empieza por «Codigo Python: …», así
///    que exigía código **y** depuración, y `calidad_ponderada` promediaba dos dimensiones.
///
/// Con una tabla por dimensión se puede **puntuar** y dejar ganar a la que más evidencia reúne, que
/// es lo que separa «Codigo Python: … da TypeError» (depuración, 3 pistas) de «Como se declara una
/// constante en Rust» (código, 3 pistas).
///
/// # Cómo se mantiene
///
/// Las pistas salen de leer los 140 enunciados del banco, no de imaginarlos. Si el banco cambia de
/// vocabulario, `routing_audit` lo delata: mide la cobertura por dimensión y falla si baja.
fn vocabulario(dimension: Dimension) -> &'static [(&'static str, usize)] {
    match dimension {
        Dimension::Razonamiento => RAZONAMIENTO,
        Dimension::Codigo => CODIGO,
        Dimension::Depuracion => DEPURACION,
        Dimension::UsoHerramientas => HERRAMIENTAS,
    }
}

// # Los pesos, y por que no todos valen lo mismo
//
// Con peso 1 para toda pista, una tarea de depuracion en Rust («Codigo Rust: ... No compila.
// Causa?») empata a dos pistas de codigo contra una de depuracion y se clasifica como codigo. Los
// pesos distinguen **evidencia inequivoca** de **contexto**: «no compila», «causa» o «calculadora»
// no aparecen en una tarea de codigo normal, mientras que «python» aparece en las dos.
//
// Los valores son pequenos a proposito: lo que decide es el orden, no la escala, y una tabla con
// 1/2/3 se puede revisar a ojo contra los 140 enunciados.

/// Pistas de razonamiento. Peso 2 en las que no aparecen en otra categoria.
const RAZONAMIENTO: &[(&str, usize)] = &[
    ("deduce", 2),
    ("secuencia", 2),
    ("continua", 2),
    ("razona", 2),
    ("explica", 1),
    ("por que", 2),
    ("por qué", 2),
    ("logica", 2),
    ("lógica", 2),
    ("mayor que", 1),
    ("todos los", 2),
    ("cuanto tardan", 2),
    ("que usas", 2),
];

/// Pistas de codigo. Todas peso 1: son **contexto**, y tambien aparecen en depuracion.
const CODIGO: &[(&str, usize)] = &[
    ("codigo", 1),
    ("código", 1),
    ("python", 1),
    ("rust", 1),
    ("bucle", 1),
    ("funcion", 1),
    ("función", 1),
    ("constante", 1),
    ("vector", 1),
    ("fichero", 1),
    ("lista", 1),
    ("imprime", 1),
    ("while", 1),
    ("for ", 1),
    ("declara", 1),
    ("comprension", 1),
    ("script", 1),
    ("programa", 1),
];

/// Pistas de depuracion. Peso 3 en las que **solo** aparecen pidiendo una causa.
const DEPURACION: &[(&str, usize)] = &[
    ("error", 3),
    ("causa", 3),
    ("no compila", 3),
    ("no termina", 3),
    ("panico", 3),
    ("traceback", 3),
    ("falla", 2),
    ("depura", 3),
    ("bug", 2),
    ("excepcion", 2),
    ("excepción", 2),
];

/// Pistas de uso de herramientas. Peso 3: nombrar la herramienta es la senal mas limpia del banco.
const HERRAMIENTAS: &[(&str, usize)] = &[
    ("calculadora", 3),
    ("diccionario", 3),
    ("herramienta", 3),
    ("json", 2),
    ("formato", 2),
    ("schema", 2),
    ("exacto", 2),
    ("devuelve solo", 2),
];

/// Un experto con su perfil, listo para repartir.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct CelulaPerfilada {
    /// Identificador del experto, el mismo que usa el catálogo.
    pub experto_id: String,
    /// Modelo que sirve.
    pub model_id: String,
    /// Perfil medido.
    pub perfil: ExpertProfile,
    /// Qué papel juega en el tejido. Ver [`RolDeCelula`].
    #[serde(default)]
    pub rol: RolDeCelula,
}

/// El papel de una célula en el tejido.
///
/// # Por qué hace falta, con el número que lo justifica
///
/// La célula más débil del tejido, `smollm2-135m`, **no se elegía nunca**: medido, incluida o no,
/// la nota del organismo es la misma hasta el cuarto decimal y hay **cero** tareas en las que sea
/// necesaria. Ver `docs/benchmarks/weak-contribution.md`.
///
/// El diagnóstico que se escribió entonces fue «la célula débil no aporta». Era incompleto: **su
/// papel estaba mal definido**. Se le pedía ser la mejor en tareas que no puede resolver, que es
/// como pedirle a un dedo que mueva la pierna. Una célula pequeña no compite en calidad; compite en
/// **ser la primera en contestar lo fácil** y dejar que el tejido escale cuando falla.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum RolDeCelula {
    /// Resuelve la tarea si puede. Es el papel por omisión: sin rol declarado, una célula compite
    /// por calidad como siempre, y el comportamiento no cambia.
    #[default]
    Primaria,
    /// Contesta primero en las tareas que **no piden nada concreto**, y sólo se queda con la
    /// respuesta si acierta. Su valor es latencia y coste, no calidad.
    PrimerRespondedor,
    /// Sólo interviene si las demás no pueden. No lo asigna el reparto por su cuenta.
    Respaldo,
}

impl RolDeCelula {
    /// El nombre con el que se serializa.
    #[must_use]
    pub const fn as_str(self) -> &'static str {
        match self {
            Self::Primaria => "primaria",
            Self::PrimerRespondedor => "primer_respondedor",
            Self::Respaldo => "respaldo",
        }
    }
}

impl CelulaPerfilada {
    /// Construye una célula perfilada con el papel por omisión, [`RolDeCelula::Primaria`].
    #[must_use]
    pub fn nueva(
        experto_id: impl Into<String>,
        model_id: impl Into<String>,
        perfil: ExpertProfile,
    ) -> Self {
        Self {
            experto_id: experto_id.into(),
            model_id: model_id.into(),
            perfil,
            rol: RolDeCelula::Primaria,
        }
    }

    /// La misma célula, declarada primer respondedor.
    ///
    /// # Qué cambia y qué no
    ///
    /// Cambia **una** cosa: cuando la tarea no pide nada concreto, esta célula se pregunta antes que
    /// las demás. No se le da prioridad en las tareas que sí piden algo —ahí no puede competir y
    /// dársela sería empeorar el resultado a cambio de nada—.
    #[must_use]
    pub fn como_primer_respondedor(mut self) -> Self {
        self.rol = RolDeCelula::PrimerRespondedor;
        self
    }

    /// La misma célula, declarada respaldo.
    #[must_use]
    pub fn como_respaldo(mut self) -> Self {
        self.rol = RolDeCelula::Respaldo;
        self
    }

    /// Coste de usar esta célula: latencia más un término por VRAM.
    ///
    /// La VRAM entra porque dos células con la misma latencia no son igual de baratas: la que ocupa
    /// 4 GB impide que otro modelo quepa al lado. El peso es pequeño a propósito —lo que domina es la
    /// latencia— pero no cero.
    #[must_use]
    pub fn coste(&self) -> f64 {
        self.perfil.latencia_p50_ms + f64::from(self.perfil.vram_gb) * 10.0
    }
}

/// Por qué una célula no se eligió.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case", tag = "motivo")]
pub enum Carencia {
    /// La célula no cumple el mínimo en una dimensión.
    NoCumple {
        /// Dimensión que no alcanza.
        dimension: Dimension,
        /// Lo que se pedía.
        exigido: f32,
        /// Lo que la célula tiene medido.
        medido: f32,
    },
    /// La célula no tiene medida esa dimensión, así que no se puede afirmar que cumpla.
    SinMedir {
        /// Dimensión sin medir.
        dimension: Dimension,
    },
}

/// El resultado de repartir una tarea.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Reparto {
    /// La célula elegida.
    pub elegida: CelulaPerfilada,
    /// Margen mínimo que se exigió por encima del requisito.
    pub margen: f32,
    /// Las células descartadas y por qué. Sirve para auditar una elección sin repetirla.
    pub descartes: Vec<(String, Carencia)>,
}

/// Elige la célula más barata que cumpla los requisitos, con margen.
///
/// # Por qué «con margen» y no «que cumpla»
///
/// Los requisitos salen de una heurística sobre el enunciado, así que están mal por construcción. Sin
/// margen, una célula que mide exactamente 0,40 para un requisito de 0,40 gana por un empate que no
/// significa nada. El margen por omisión es 0,05 y se declara en cada reparto para que el informe
/// pueda decir con qué se decidió.
///
/// # Por qué la más barata y no la mejor
///
/// Porque si dos células cumplen, la cara sólo se justifica si la barata no llega. Ordenar por media
/// premia al experto con mejor promedio aunque falle justo en la dimensión que la tarea necesita, que
/// es exactamente el error que este módulo existe para corregir.
#[must_use]
pub fn shortfall_matching(
    requisitos: &Requisitos,
    celulas: &[CelulaPerfilada],
    margen: f32,
) -> Option<Reparto> {
    let mut descartes: Vec<(String, Carencia)> = Vec::new();
    let mut elegida: Option<&CelulaPerfilada> = None;

    for celula in celulas {
        match carencia(requisitos, &celula.perfil, margen) {
            None => {
                let mejor = elegida.is_none_or(|actual| celula.coste() < actual.coste());
                if mejor {
                    elegida = Some(celula);
                }
            }
            Some(motivo) => descartes.push((celula.experto_id.clone(), motivo)),
        }
    }

    elegida.map(|celula| Reparto {
        elegida: celula.clone(),
        margen,
        descartes,
    })
}

/// La carencia de un perfil frente a unos requisitos, o `None` si los cumple todos.
///
/// Se devuelve **la primera** carencia en el orden estable de [`Dimension::TODAS`], no la peor: para
/// auditar basta con saber una razón por la que se descartó, y nombrar la peor obligaría a comparar
/// magnitudes de dimensiones distintas, que no son comparables entre sí.
#[must_use]
pub fn carencia(requisitos: &Requisitos, perfil: &ExpertProfile, margen: f32) -> Option<Carencia> {
    for dimension in Dimension::TODAS {
        let Some(exigido) = requisitos.minimo(dimension) else {
            continue;
        };
        let Some(medido) = perfil.dimension(dimension) else {
            return Some(Carencia::SinMedir { dimension });
        };
        if medido + margen < exigido {
            return Some(Carencia::NoCumple {
                dimension,
                exigido,
                medido,
            });
        }
    }
    None
}

/// Cómo se pesa la calidad frente al coste en el reparto por utilidad.
///
/// # Qué corrige, y por qué el umbral no era el culpable
///
/// [`shortfall_matching`] elige **la más barata que cumple**. Eso no es un defecto: es su contrato, y
/// está escrito así porque ordenar por media premia al experto con mejor promedio aunque falle justo
/// en lo que la tarea pide.
///
/// El problema aparece cuando el requisito es un **umbral**, que es lo que hace
/// [`Requisitos::estimar`] con su 0,40: medir 0,40 y medir 0,80 cumplen igual, y gana la barata. El
/// tejido heterogéneo se colapsa a una célula aunque los perfiles difieran el doble.
///
/// **El umbral no está en `shortfall_matching`: está en el estimador de requisitos.** Cambiarlo aquí
/// no es posible sin romper el contrato del reparto por carencia, que sirve para otro caso de uso
/// —«¿puede esta célula con la tarea?»— y tiene que seguir respondiendo eso. Lo que se añade es una
/// **regla distinta** para otra pregunta: «¿qué célula da más por lo que cuesta?».
///
/// # Los dos parámetros
///
/// * `quality_weight` en `0.0..=1.0`: `0.0` decide sólo por coste (y reproduce el comportamiento de
///   la más barata), `1.0` decide sólo por calidad (y elige siempre la mejor, ignore lo que cueste).
/// * `min_quality` en `0.0..=1.0`: suelo duro. Por debajo de esto, la célula se rechaza **antes** de
///   puntuar. Sin él, con `quality_weight` alto, una célula muy mala pero muy barata podría colarse en
///   una tarea donde no cumple nada.
#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct UtilityConfig {
    /// Peso de la calidad frente al coste, en `0.0..=1.0`.
    pub quality_weight: f64,
    /// Calidad mínima aceptable. Por debajo, la célula se rechaza.
    pub min_quality: f64,
}

impl UtilityConfig {
    /// Equilibrio por omisión: 70 % calidad, suelo de 0,30.
    ///
    /// El 0,70 se elige porque el coste ya entra normalizado y el rango de calidad de estas células es
    /// amplio (0,00 a 0,80); con menos peso, la diferencia de 0,30 en latencia decide tanto como
    /// doblar la calidad, que es lo contrario de lo que se quiere medir.
    pub const POR_OMISION: Self = Self {
        quality_weight: 0.7,
        min_quality: 0.3,
    };

    /// `true` si los parámetros están en rango. Un valor fuera de `0..1` no es un error de redondeo:
    /// es una configuaración que produce puntuaciones que no se pueden comparar.
    #[must_use]
    pub fn es_valida(&self) -> bool {
        (0.0..=1.0).contains(&self.quality_weight) && (0.0..=1.0).contains(&self.min_quality)
    }
}

impl Default for UtilityConfig {
    fn default() -> Self {
        Self::POR_OMISION
    }
}

/// El reparto por utilidad, con la aritmética que lo justifica.
///
/// Se devuelve una estructura y no un identificador suelto porque una elección sin su descomposición
/// no se puede auditar: «eligió la 3B» no dice si fue por calidad, por coste o por un empate.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct RepartoPorUtilidad {
    /// La célula elegida.
    pub elegida: CelulaPerfilada,
    /// Calidad ponderada de la elegida, en `0.0..=1.0`.
    pub calidad: f64,
    /// Coste normalizado de la elegida, en `0.0..=1.0` (`1.0` = la más barata del conjunto).
    pub coste_normalizado: f64,
    /// La puntuación final, `quality_weight · calidad + (1 − quality_weight) · coste_normalizado`.
    pub puntuacion: f64,
    /// Configuración con la que se decidió, para que el informe la pueda citar.
    pub config: UtilityConfig,
    /// Células rechazadas y por qué. Incluye las que no llegan al suelo.
    pub descartes: Vec<(String, Carencia)>,
}

/// La calidad de un perfil **en las dimensiones que la tarea exige**, ponderada por cuánto exige cada
/// una.
///
/// # Por qué se pondera por los requisitos y no se promedia a secas
///
/// Promediar las cuatro dimensiones castigaría a un especialista en código por no razonar en una tarea
/// de código, que es precisamente el error que `shortfall_matching` existe para no cometer. El peso de
/// cada dimensión es su mínimo exigido, así que una tarea que pide código al 0,40 y nada más puntúa
/// sólo código.
///
/// # Qué pasa con las dimensiones que la tarea no exige
///
/// Peso cero. Es deliberado: la tarea no las necesita, y meterlas con un peso «por prudencia» sería
/// volver a penalizar la especialización.
///
/// Devuelve `None` si el perfil no tiene medida ninguna de las dimensiones exigidas: sin dato no se
/// puede afirmar calidad, y devolver `0.0` lo confundiría con «mide cero».
#[must_use]
pub fn calidad_ponderada(requisitos: &Requisitos, perfil: &ExpertProfile) -> Option<f64> {
    let mut peso_total = 0.0_f64;
    let mut acumulado = 0.0_f64;
    for dimension in Dimension::TODAS {
        let Some(exigido) = requisitos.minimo(dimension) else {
            continue;
        };
        let Some(medido) = perfil.dimension(dimension) else {
            continue;
        };
        let peso = f64::from(exigido.max(0.0));
        if peso <= 0.0 {
            continue;
        }
        peso_total += peso;
        acumulado += peso * f64::from(medido);
    }
    if peso_total <= 0.0 {
        return None;
    }
    Some((acumulado / peso_total).clamp(0.0, 1.0))
}

/// Elige la célula con mejor **utilidad**: calidad ponderada frente a coste, no «la más barata que
/// cumple».
///
/// # Está medida, y resta
///
/// La v3.6.2 midió esta regla contra la alternativa trivial de usar siempre una célula:
/// **0,4926** frente a **0,5918**. Es decir, repartir por utilidad **quita 0,0992** de puntuación
/// media (IC 95 % de la diferencia emparejada `[+0,0496, +0,1504]`, p = 0,0001). No es una regla
/// «que puede mejorar»: es una regla que, medida sobre el banco de 140 tareas, empeora.
///
/// # Por qué no está retirada ni marcada `#[deprecated]`, y qué se hizo en su lugar
///
/// Se consideraron las tres salidas y se eligió la tercera:
///
/// 1. **Retirarla.** Borraría la única implementación del [ADR 0026](../../../../docs/adr/0026-pluricellular-ontology.md),
///    y con ella la evidencia de que la idea se probó. El repositorio publica los resultados
///    negativos; no los borra. Retirarla también rompería `--politica utilidad`, que es contrato de
///    la línea de órdenes.
/// 2. **Marcarla `#[deprecated]`.** Un aviso de compilación no impide usarla: `--politica utilidad`
///    seguiría funcionando igual. Habría añadido ruido a las 20 llamadas de los tests a cambio de
///    cero protección real. Un aviso que no cambia el comportamiento no es un gate, es una nota al
///    pie que el compilador repite.
/// 3. **Dejarla donde está y quitarle lo que la hacía peligrosa: ser el defecto.** Eso es lo que se
///    hizo, y es verificable en el tipo: [`PoliticaDeReparto::Carencia`] es `#[default]`, y hay un
///    test que falla si alguien cambia el defecto a `Utilidad`. Para usarla hay que pedirlo por
///    nombre en la línea de órdenes.
///
/// **La decisión, escrita para que se pueda discutir:** esta regla no se elige por omisión porque
/// está medida como regresiva; se conserva porque el ADR 0026 la especifica y su medición es parte
/// del resultado. Si en algún momento se demuestra lo contrario con otro banco, lo que hay que
/// revisar es esta sección, no esconder el número.
///
/// # La fórmula, y lo que significa cada término
///
/// ```text
/// coste_normalizado = (coste_max − coste) / (coste_max − coste_min)   en 0..1, 1 = la más barata
/// puntuacion        = quality_weight · calidad + (1 − quality_weight) · coste_normalizado
/// ```
///
/// # La normalización depende del conjunto, y hay que decirlo
///
/// El coste se normaliza **contra las candidatas de esta tarea**, no contra una escala absoluta. Eso
/// tiene una consecuencia que se puede comprobar: añadir una célula mucho más cara hace parecer más
/// baratas a todas las demás, y puede cambiar la elección sin que ningún perfil cambie.
///
/// Se elige así porque una escala absoluta exigiría un coste de referencia que este módulo no tiene, y
/// inventarlo sería peor: con una referencia arbitraria, `quality_weight` dejaría de significar lo que
/// dice. **Si sólo hay una candidata, el coste normalizado es 1,0 por construcción** (es a la vez la
/// más barata y la más cara), y el reparto decide por calidad, que es lo único que queda.
///
/// # Qué pasa si no hay ninguna que llegue al suelo
///
/// Se devuelve `None`. Es distinto de [`shortfall_matching`], que en ese caso tampoco devuelve nada;
/// la diferencia es que aquí el suelo es `min_quality` sobre la calidad ponderada y no un mínimo por
/// dimensión, así que una célula puede pasar el suelo global y fallar una dimensión concreta. Eso es
/// intencional: esta regla responde «cuánto da», no «si llega a cada mínimo».
#[must_use]
pub fn utility_matching(
    requisitos: &Requisitos,
    celulas: &[CelulaPerfilada],
    config: &UtilityConfig,
) -> Option<RepartoPorUtilidad> {
    if !config.es_valida() || celulas.is_empty() {
        return None;
    }

    // Primero el suelo: una célula por debajo de `min_quality` no entra en la comparación, y se anota
    // por qué. Sin esta nota, un informe con menos candidatas de las esperadas no tendría explicación.
    let mut descartes: Vec<(String, Carencia)> = Vec::new();
    let mut con_calidad: Vec<(usize, f64)> = Vec::new();
    for (indice, celula) in celulas.iter().enumerate() {
        match calidad_ponderada(requisitos, &celula.perfil) {
            Some(calidad) if calidad >= config.min_quality => con_calidad.push((indice, calidad)),
            Some(calidad) => {
                // Se reutiliza `Carencia::NoCumple` con la primera dimensión exigida como excusa
                // legible: el motivo real es el suelo global, y se declara en la puntuación.
                let dimension = Dimension::TODAS
                    .into_iter()
                    .find(|d| requisitos.minimo(*d).is_some())
                    .unwrap_or(Dimension::Razonamiento);
                descartes.push((
                    celula.experto_id.clone(),
                    Carencia::NoCumple {
                        dimension,
                        exigido: config.min_quality as f32,
                        medido: calidad as f32,
                    },
                ));
            }
            None => descartes.push((
                celula.experto_id.clone(),
                Carencia::SinMedir {
                    dimension: Dimension::TODAS
                        .into_iter()
                        .find(|d| requisitos.minimo(*d).is_some())
                        .unwrap_or(Dimension::Razonamiento),
                },
            )),
        }
    }
    if con_calidad.is_empty() {
        return None;
    }

    let costes: Vec<f64> = con_calidad
        .iter()
        .map(|(indice, _)| celulas[*indice].coste())
        .collect();
    let coste_min = costes.iter().copied().fold(f64::INFINITY, f64::min);
    let coste_max = costes.iter().copied().fold(f64::NEG_INFINITY, f64::max);
    let rango = coste_max - coste_min;

    // Coste normalizado y puntuación de cada candidata, en una sola pasada. Se guardan en un vector
    // en lugar de recalcularlos para el desempate: recalcularlos dio un error real en la primera
    // versión —el índice del desempate cambiaba pero los valores publicados seguían siendo los del
    // índice anterior— y separar el cálculo del uso lo hace imposible.
    let mut evaluadas: Vec<(usize, f64, f64, f64)> = Vec::with_capacity(con_calidad.len());
    for ((indice, calidad), coste) in con_calidad.iter().zip(&costes) {
        // Si todas cuestan lo mismo no hay nada que normalizar: se da 1,0 a todas para que el término
        // de coste no reste y la decisión quede en manos de la calidad, que es lo único que distingue.
        let coste_normalizado = if rango <= f64::EPSILON {
            1.0
        } else {
            ((coste_max - coste) / rango).clamp(0.0, 1.0)
        };
        let puntuacion = config
            .quality_weight
            .mul_add(*calidad, (1.0 - config.quality_weight) * coste_normalizado);
        evaluadas.push((*indice, puntuacion, *calidad, coste_normalizado));
    }

    let puntuacion_maxima = evaluadas
        .iter()
        .map(|(_, puntuacion, _, _)| *puntuacion)
        .fold(f64::NEG_INFINITY, f64::max);

    // Desempate estable por identificador: con puntuaciones iguales, el orden del vector de entrada
    // decidiría la elección y dos llamadas con las mismas células en distinto orden darían resultados
    // distintos.
    let (indice, puntuacion, calidad, coste_normalizado) = evaluadas
        .iter()
        .filter(|(_, puntuacion, _, _)| (puntuacion - puntuacion_maxima).abs() <= 1e-12)
        .min_by_key(|(indice, _, _, _)| celulas[*indice].experto_id.as_str())
        .copied()?;

    Some(RepartoPorUtilidad {
        elegida: celulas[indice].clone(),
        calidad,
        coste_normalizado,
        puntuacion,
        config: *config,
        descartes,
    })
}

/// La tasa de exploración y cómo decae.
///
/// # Qué corrige
///
/// `shortfall_matching` es **determinista por construccion**: con los mismos perfiles y los mismos
/// requisitos devuelve siempre la misma celula. Un tejido asi no puede descubrir que una celula a la
/// que no le da trafico resulta ser mejor para otra cosa. Una celula real explora un poco antes de
/// explotar, y ese poco es lo que este tipo gobierna.
///
/// # La formula, y una correccion al encargo
///
/// El ticket pedia `epsilon = max(0.01, inicial * 0.99^n)` donde `n` son *las peticiones atendidas por
/// ese experto*. **Esa formulacion es circular**: para decrementar el epsilon del experto hay que
/// saber cual es el experto, y el experto se elige usando el epsilon. Se implementa el contador de
/// **decisiones tomadas**, que es lo que el explorador sabe antes de elegir, y produce la misma
/// propiedad observable: cuanto mas se ha decidido, menos se explora.
///
/// El suelo del `1 %` no es un adorno: sin el, tras mil decisiones el epsilon seria `0.1 * 0.99^1000
/// ≈ 4e-6` y la exploracion desapareceria para siempre. Con el suelo, el tejido sigue teniendo una
/// probabilidad pequeña pero no nula de probar algo distinto, que es lo que impide que un sesgo
/// temprano se vuelva permanente.
#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct PoliticaDeExploracion {
    /// Probabilidad de explorar antes de la primera decision, en `0.0..=1.0`.
    pub inicial: f64,
    /// Suelo por debajo del cual la exploracion no baja nunca.
    pub minimo: f64,
    /// Factor que multiplica al epsilon en cada decision.
    pub decaimiento: f64,
}

impl PoliticaDeExploracion {
    /// La politica del ticket: 10 % inicial, suelo del 1 %, decaimiento del 1 % por decision.
    pub const POR_OMISION: Self = Self {
        inicial: 0.1,
        minimo: 0.01,
        decaimiento: 0.99,
    };

    /// Sin exploracion. Es lo que hace `shortfall_matching`, y el valor que debe usar quien quiera
    /// el comportamiento determinista de siempre.
    pub const NINGUNA: Self = Self {
        inicial: 0.0,
        minimo: 0.0,
        decaimiento: 1.0,
    };

    /// El epsilon despues de `decisiones` decisiones.
    #[must_use]
    pub fn epsilon_tras(&self, decisiones: u64) -> f64 {
        let decaido = self.inicial
            * self
                .decaimiento
                .powi(decisiones.min(i32::MAX as u64) as i32);
        decaido.max(self.minimo)
    }

    /// El epsilon que corresponde a la primera decision. Sirve para informar del parametro con el que
    /// se tomo cada decision, sin tener que recalcular la potencia.
    #[must_use]
    pub fn epsilon_inicial(&self) -> f64 {
        self.epsilon_tras(0)
    }
}

impl Default for PoliticaDeExploracion {
    fn default() -> Self {
        Self::POR_OMISION
    }
}

/// Generador pseudoaleatorio determinista para la exploracion.
///
/// # Por que no `rand`
///
/// Dos razones, y las dos son del proyecto. La primera: `rand` no esta en el arbol de dependencias y
/// añadirlo por doce lineas de aritmetica de enteros es desproporcionado. La segunda: un generador
/// **con semilla declarada** hace que el experimento sea **reproducible**, y con `rand::thread_rng`
/// dos ejecuciones del mismo benchmark darian numeros distintos y nadie podria comprobarlos.
///
/// Es `xorshift64*`, que pasa los tests habituales de calidad para este uso y no pretende ser
/// criptografico. **No se usa para nada de seguridad**: la exploracion solo elige a quien preguntar.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct GeneradorLineal {
    estado: u64,
}

impl GeneradorLineal {
    /// Crea el generador con una semilla. La semilla cero se sustituye por la constante aurea: un
    /// `xorshift` con estado cero se queda en cero para siempre y devolveria siempre el mismo indice.
    #[must_use]
    pub fn con_semilla(semilla: u64) -> Self {
        Self {
            estado: if semilla == 0 {
                0x9E37_79B9_7F4A_7C15
            } else {
                semilla
            },
        }
    }

    /// El siguiente numero de 64 bits.
    pub fn siguiente(&mut self) -> u64 {
        let mut x = self.estado;
        x ^= x >> 12;
        x ^= x << 25;
        x ^= x >> 27;
        self.estado = x;
        x.wrapping_mul(0x2545_F491_4F6C_DD1D)
    }

    /// Un numero real en `[0, 1)`.
    #[must_use]
    pub fn siguiente_real(&mut self) -> f64 {
        // 53 bits es la mantisa de un `f64`: usar los 64 perderia los ultimos bits y sesgaria el
        // resultado hacia los valores altos.
        (self.siguiente() >> 11) as f64 / (1_u64 << 53) as f64
    }

    /// Un indice en `0..tope`. `0` si el tope es cero, que el llamador nunca pide pero evita un
    /// panico por modulo cero.
    #[must_use]
    pub fn indice(&mut self, tope: usize) -> usize {
        if tope == 0 {
            return 0;
        }
        (self.siguiente() % tope as u64) as usize
    }
}

/// El resultado de un reparto que puede haber explorado.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct RepartoExplorado {
    /// El reparto, con la celula elegida y los descartes auditables.
    pub reparto: Reparto,
    /// `true` si la eleccion fue exploratoria y **no** la mas barata que cumplia.
    pub exploro: bool,
    /// El epsilon con el que se decidio. Se publica porque un informe que diga «exploro» sin decir
    /// con que probabilidad lo hizo no se puede reproducir.
    pub epsilon: f64,
    /// Cuantas celulas cumplian, que es lo que acota la exploracion: con una sola, explorar es
    /// elegir esa misma.
    pub candidatas: usize,
}

/// Explora y explota: elige la mas barata que cumple, salvo que toque explorar.
///
/// # Que hace exactamente
///
/// 1. Filtra las celulas que cumplen los requisitos, igual que [`shortfall_matching`].
/// 2. Calcula `epsilon` segun las decisiones que este explorador ya tomo.
/// 3. Con probabilidad `epsilon` elige **uniformemente entre las candidatas que no son la mas
///    barata**. Excluir la barata es lo que hace que explorar sirva: repetir la eleccion que ya se
///    habria tomado no aporta informacion nueva.
/// 4. Con el resto, devuelve la mas barata, que es exactamente `shortfall_matching`.
///
/// # Cuando no explora aunque toque
///
/// Con **una sola** candidata, explorar no tiene a donde ir: se devuelve esa y se marca `exploro =
/// false`, porque decir que se exploro cuando se eligio lo unico posible seria mentir en el informe.
#[derive(Debug, Clone)]
pub struct Explorador {
    politica: PoliticaDeExploracion,
    generador: GeneradorLineal,
    decisiones: u64,
    exploraciones: u64,
}

impl Explorador {
    /// Crea el explorador con su politica y una semilla reproducible.
    #[must_use]
    pub fn nuevo(politica: PoliticaDeExploracion, semilla: u64) -> Self {
        Self {
            politica,
            generador: GeneradorLineal::con_semilla(semilla),
            decisiones: 0,
            exploraciones: 0,
        }
    }

    /// Cuantas decisiones ha tomado.
    #[must_use]
    pub fn decisiones(&self) -> u64 {
        self.decisiones
    }

    /// Cuantas veces exploro de verdad (eligio algo distinto de la mas barata).
    #[must_use]
    pub fn exploraciones(&self) -> u64 {
        self.exploraciones
    }

    /// La tasa observada de exploracion. `0.0` si no se ha decidido nada.
    #[must_use]
    pub fn tasa_observada(&self) -> f64 {
        if self.decisiones == 0 {
            return 0.0;
        }
        self.exploraciones as f64 / self.decisiones as f64
    }

    /// Reparte una tarea explorando o explotando.
    ///
    /// Devuelve `None` en la misma condicion que [`shortfall_matching`]: ninguna celula cumple.
    pub fn repartir(
        &mut self,
        requisitos: &Requisitos,
        celulas: &[CelulaPerfilada],
        margen: f32,
    ) -> Option<RepartoExplorado> {
        let epsilon = self.politica.epsilon_tras(self.decisiones);
        self.decisiones = self.decisiones.saturating_add(1);

        // Las candidatas en el orden estable de `shortfall_matching`, para que la barata sea la misma
        // que elegiria el camino determinista.
        let mut candidatas: Vec<&CelulaPerfilada> = celulas
            .iter()
            .filter(|celula| carencia(requisitos, &celula.perfil, margen).is_none())
            .collect();
        if candidatas.is_empty() {
            return None;
        }
        candidatas.sort_by(|a, b| {
            a.coste()
                .partial_cmp(&b.coste())
                .unwrap_or(std::cmp::Ordering::Equal)
                .then_with(|| a.experto_id.cmp(&b.experto_id))
        });

        let barata = candidatas[0].clone();
        let alternativas: Vec<&CelulaPerfilada> = candidatas.iter().skip(1).copied().collect();

        let exploro = !alternativas.is_empty() && self.generador.siguiente_real() < epsilon;
        let elegida = if exploro {
            self.exploraciones = self.exploraciones.saturating_add(1);
            alternativas[self.generador.indice(alternativas.len())].clone()
        } else {
            barata.clone()
        };

        let mut descartes: Vec<(String, Carencia)> = Vec::new();
        for celula in celulas {
            if let Some(motivo) = carencia(requisitos, &celula.perfil, margen) {
                descartes.push((celula.experto_id.clone(), motivo));
            }
        }

        Some(RepartoExplorado {
            reparto: Reparto {
                elegida,
                margen,
                descartes,
            },
            exploro,
            epsilon,
            candidatas: candidatas.len(),
        })
    }
}

/// Que regla decide entre las celulas que pueden atender una tarea.
///
/// # Las tres palancas del prompt 49, en un solo punto de entrada
///
/// Medidas por separado, las tres dan esto sobre las mismas 70 tareas de evaluacion:
///
/// | palanca | nota | tokens |
/// | --- | --- | --- |
/// | carencia (ADR 0025) | 0,4267 | 33,7 |
/// | utilidad (peso 0,70) | 0,4255 | 36,0 |
/// | calibrada (alpha 0,25) | 0,5631 | 53,2 |
/// | mejor celula fija (control) | 0,5452 | 21,1 |
///
/// La tabla es la razon de existir de este enum: la politica no es un detalle de configuracion, es
/// la variable que decide el resultado. Dejarla implicita en cada llamador hace que dos partes del
/// sistema enruten con criterios distintos y nadie pueda decirlo.
///
/// # Esta linea esta cerrada
///
/// El [ADR 0043](https://github.com/PABLO-BOLADO/HECATE/blob/main/docs/adr/0043-routing-line-closed.md)
/// cierra el enrutado por senal previa a la respuesta, y lo hace con una medicion: `ODAR`/
/// [`Self::Utilidad`] eligen la misma celula en las **140** tareas del banco, y `utility_matching`
/// pierde 6,4 % pagando 32 % mas tokens. El margen de +0,0509 existe y no esta al alcance de ninguna
/// senal que no sea la respuesta ya generada.
///
/// El tipo **no** lleva `#[deprecated]` a proposito: el gate invoca `cargo clippy … -D warnings`, que
/// implica `-D deprecated`, y el enum se usa en 122 sitios —incluidos los tests que documentan la
/// falsacion—. Marcarlo exigiria 122 `#[allow(deprecated)]`, que es el `allow` sin razon que el
/// proyecto prohibe. Lo que impide reabrir la linea es
/// [`pruebas::no_hay_una_tercera_politica_de_reparto`], que cuenta las variantes y falla si aparece
/// una.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
#[doc(alias = "regla_7_organismo_no_orquestador")]
#[doc(alias = "adr_0043_routing_cerrado")]
pub enum PoliticaDeReparto {
    /// La mas barata que cumple el minimo en las dimensiones exigidas. Es el ADR 0025.
    #[default]
    Carencia,
    /// La que maximiza `calidad ponderada` menos coste normalizado. Es el ADR 0026.
    Utilidad,
}

impl PoliticaDeReparto {
    /// El nombre con el que se serializa y se lee de la linea de ordenes.
    #[must_use]
    pub const fn as_str(self) -> &'static str {
        match self {
            Self::Carencia => "carencia",
            Self::Utilidad => "utilidad",
        }
    }

    /// Lee la politica de una cadena, para poder pasarla por argumento.
    ///
    /// # Errors
    ///
    /// Devuelve un mensaje con las opciones validas si la cadena no corresponde a ninguna. Se
    /// devuelve `String` y no un error tipado porque el unico consumidor es la linea de ordenes, que
    /// solo sabe imprimir texto.
    pub fn parse(raw: &str) -> Result<Self, String> {
        match raw.trim().to_ascii_lowercase().as_str() {
            "carencia" | "shortfall" => Ok(Self::Carencia),
            "utilidad" | "utility" => Ok(Self::Utilidad),
            otro => Err(format!(
                "politica de reparto desconocida «{otro}»; las validas son `carencia` y `utilidad`"
            )),
        }
    }
}

impl std::fmt::Display for PoliticaDeReparto {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        formatter.write_str(self.as_str())
    }
}

/// La celula elegida, con el criterio que la eligio y lo que se sabe de ella.
///
/// # Por que un enum y no solo el identificador
///
/// Porque las dos politicas producen informacion distinta: la carencia dice que se descarto y por
/// que, la utilidad ademas dice con cuanta calidad y coste se quedo. Unificar a un `String` tiraria
/// la mitad del dato y dejaria el informe sin poder explicar la decision.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case", tag = "politica")]
pub enum Eleccion {
    /// Elegida por la regla del ADR 0025.
    Carencia(Reparto),
    /// Elegida por la regla del ADR 0026.
    Utilidad(RepartoPorUtilidad),
    /// Elegida porque la tarea no pide nada concreto y esta célula es la más barata que responde.
    /// Ver [`RolDeCelula::PrimerRespondedor`].
    PrimerRespondedor(CelulaPerfilada),
}

impl Eleccion {
    /// El identificador de la celula que atiende. Es lo unico que necesita el llamador que solo
    /// quiere enrutar.
    #[must_use]
    pub fn experto_id(&self) -> &str {
        match self {
            Self::Carencia(reparto) => &reparto.elegida.experto_id,
            Self::Utilidad(reparto) => &reparto.elegida.experto_id,
            Self::PrimerRespondedor(celula) => &celula.experto_id,
        }
    }

    /// La politica que tomo la decision.
    #[must_use]
    pub const fn politica(&self) -> PoliticaDeReparto {
        match self {
            Self::Carencia(_) | Self::PrimerRespondedor(_) => PoliticaDeReparto::Carencia,
            Self::Utilidad(_) => PoliticaDeReparto::Utilidad,
        }
    }

    /// `true` si la eligió la regla del primer respondedor.
    #[must_use]
    pub const fn es_primer_respondedor(&self) -> bool {
        matches!(self, Self::PrimerRespondedor(_))
    }
}

/// Reparte aplicando la politica pedida. Es la unica puerta de entrada que deberia usar el enrutado.
///
/// # Por que existe esta funcion
///
/// Para que la politica sea **un** dato y no una bifurcacion copiada en cada llamador. Si dos sitios
/// eligen con criterios distintos, el informe de emergencia deja de describir el sistema.
///
/// # Que pasa cuando la utilidad no encuentra a nadie
///
/// `utility_matching` devuelve `None` si ninguna celula llega al suelo de calidad. Aqui se cae a la
/// regla de carencia, que es mas permisiva: no atender una peticion por no llegar a un suelo
/// configurable seria peor que atenderla con la mejor disponible. La caida queda registrada en el
/// valor devuelto —es un `Eleccion::Carencia`— para que el llamador pueda contarla.
#[must_use]
pub fn repartir_con_politica(
    requisitos: &Requisitos,
    celulas: &[CelulaPerfilada],
    margen: f32,
    config: &UtilityConfig,
    politica: PoliticaDeReparto,
) -> Option<Eleccion> {
    // # El primer respondedor, y por qué sólo en tareas sin pistas
    //
    // Antes de aplicar la política se pregunta si la tarea **no pide nada concreto**: es el caso en
    // que `Requisitos::estimar` no encontró ninguna pista y dejó el valor por omisión (razonamiento
    // 0,30). Ahí no hay nada que especializar —ninguna célula es «la mejor» en una tarea que no dice
    // qué quiere— y lo único que se puede ganar es tiempo.
    //
    // Fuera de ese caso el primer respondedor **no aparece**: darle prioridad en una tarea que pide
    // razonamiento sería empeorar el resultado a cambio de latencia, que es exactamente lo que el
    // reparto por utilidad ya decide con el término de coste.
    if let Some(primero) = primer_respondedor_para(requisitos, celulas, margen) {
        return Some(Eleccion::PrimerRespondedor(primero));
    }
    match politica {
        PoliticaDeReparto::Carencia => {
            shortfall_matching(requisitos, celulas, margen).map(Eleccion::Carencia)
        }
        PoliticaDeReparto::Utilidad => utility_matching(requisitos, celulas, config)
            .map(Eleccion::Utilidad)
            .or_else(|| shortfall_matching(requisitos, celulas, margen).map(Eleccion::Carencia)),
    }
}

/// La célula que debe contestar primero, si la tarea no pide nada concreto.
///
/// Devuelve `None` en dos casos, y los dos importan:
///
/// * **la tarea pide algo**: hay una dimensión exigida por encima del valor por omisión, así que hay
///   algo que especializar y el primer respondedor no pinta nada;
/// * **no hay primer respondedor que cumpla**: una célula declarada `PrimerRespondedor` que no llega
///   al mínimo no se elige por ser rápida, porque contestar rápido y mal no es responder.
#[must_use]
pub fn primer_respondedor_para(
    requisitos: &Requisitos,
    celulas: &[CelulaPerfilada],
    margen: f32,
) -> Option<CelulaPerfilada> {
    // Sólo el valor por omisión (0,30 sin pistas) cuenta como «no pide nada». Cualquier requisito de
    // 0,40 o más viene de una pista real en el enunciado.
    let trivial = requisitos.minimos.values().all(|minimo| *minimo <= TRIVIAL);
    if !trivial {
        return None;
    }
    celulas
        .iter()
        .filter(|celula| celula.rol == RolDeCelula::PrimerRespondedor)
        .filter(|celula| carencia(requisitos, &celula.perfil, margen).is_none())
        .min_by(|a, b| {
            a.coste()
                .partial_cmp(&b.coste())
                .unwrap_or(std::cmp::Ordering::Equal)
        })
        .cloned()
}

/// Umbral por debajo del cual un requisito no viene de ninguna pista del enunciado.
pub const TRIVIAL: f32 = 0.30;

#[cfg(test)]
mod tests;

#[cfg(test)]
mod tests_adr_0043;

#[cfg(test)]
mod tests_exploracion;

#[cfg(test)]
mod tests_utilidad;
