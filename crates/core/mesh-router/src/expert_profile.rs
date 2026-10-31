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
        let mut pares: Vec<(Dimension, f32)> = Vec::new();
        if contiene_alguno(
            &texto,
            &[
                "codigo", "código", "funcion", "función", "script", "programa",
            ],
        ) {
            pares.push((Dimension::Codigo, 0.40));
        }
        if contiene_alguno(
            &texto,
            &["error", "falla", "depura", "bug", "excepcion", "excepción"],
        ) {
            pares.push((Dimension::Depuracion, 0.40));
        }
        if contiene_alguno(
            &texto,
            &[
                "razona", "explica", "por que", "por qué", "deduce", "logica", "lógica",
            ],
        ) {
            pares.push((Dimension::Razonamiento, 0.40));
        }
        if contiene_alguno(
            &texto,
            &[
                "json",
                "formato",
                "herramienta",
                "schema",
                "exacto",
                "devuelve solo",
            ],
        ) {
            pares.push((Dimension::UsoHerramientas, 0.40));
        }
        // Una tarea sin ninguna pista exige razonamiento por omisión: es lo que un generalista hace
        // mejor y lo que menos se equivoca al suponer.
        if pares.is_empty() {
            pares.push((Dimension::Razonamiento, 0.30));
        }
        Self::nuevos(&pares)
    }

    /// `true` si la tarea no exige nada en ninguna dimensión.
    #[must_use]
    pub fn vacios(&self) -> bool {
        self.minimos.is_empty()
    }
}

/// Devuelve `true` si el texto contiene alguno de los fragmentos.
fn contiene_alguno(texto: &str, fragmentos: &[&str]) -> bool {
    fragmentos.iter().any(|fragmento| texto.contains(fragmento))
}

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
}

impl CelulaPerfilada {
    /// Construye una célula perfilada.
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
        }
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

#[cfg(test)]
mod tests;
