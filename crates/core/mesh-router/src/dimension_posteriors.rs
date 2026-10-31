//! Homeostasis de la célula: la calidad se estima **por dimensión**, y el perfil medido es la previa.
//!
//! # Por qué este módulo existe y no un `odar_estimator.rs`
//!
//! El ticket 3 pedía crear `odar_estimator.rs` con `mu`, `n` y `confidence = 1 - exp(-n)` por
//! dimensión. **El estimador ya existe** y es [`crate::bayesian_peer::BayesianPeerEstimator`], que el
//! prompt 46 escribió con esa misma aritmética y esa misma confianza, ya corregida a
//! `1 - exp(-n / tau)` porque la forma del encargo daba `0,632` con una sola observación y fallaba su
//! propio test de «confianza baja».
//!
//! Escribir un segundo estimador con la misma matemática sería la trampa que este repositorio tiene
//! anotada: dos implementaciones de la misma cifra acaban midiendo cosas distintas, y la del prompt
//! 45 (`for objetivo, _ in grupo`) es la prueba de lo que cuesta. Lo que **faltaba** de verdad es:
//!
//! 1. **un eje por dimensión** — el estimador existente era de un solo eje de calidad;
//! 2. **la previa correcta** — el estimador arranca con una media genérica, y desde el ticket 2 hay
//!    un perfil medido de cada célula que es una previa mucho mejor.
//!
//! Este módulo añade esas dos cosas **sin tocar** el estimador ni el enrutado de producción.
//!
//! # La combinación, y qué propiedad emerge
//!
//! | Pieza sola | Qué no podía hacer |
//! | --- | --- |
//! | `ExpertProfile` (ticket 2) | no se actualiza: un perfil medido una vez envejece |
//! | `BayesianPeerEstimator` (prompt 46) | no sabe de dimensiones: una célula es «buena» o no |
//! | **las dos** | una célula que se degrada **en una dimensión** baja en esa dimensión y sólo en ésa |
//!
//! Esa es la propiedad emergente del órgano: antes, una célula que empezaba a fallar en código pero
//! seguía razonando bien perdía tráfico en todo; ahora pierde sólo el de código. Ninguna de las dos
//! piezas por separado puede expresarlo.
//!
//! # Por qué la previa no infla la confianza
//!
//! La media se mezcla con la previa, pero **la confianza no**: sale de las observaciones reales. Si
//! la previa contara como observaciones, una célula recién registrada tendría 0,22 de confianza por
//! haber sido medida una vez en otro banco, y el router le daría tráfico por un dato que no es de
//! esta tarea. La media es una creencia; la confianza es evidencia.

use std::collections::BTreeMap;

use crate::bayesian_peer::{BayesianPeerEstimator, DECAIMIENTO_LENTO, Posterior};
use crate::expert_profile::{Dimension, ExpertProfile};

/// Peso de la previa en «observaciones equivalentes».
///
/// `3` significa que tres observaciones reales en una dimensión pesan más que el perfil medido. Es
/// deliberadamente bajo: el perfil viene de cinco tareas de otro banco, así que es una creencia
/// débil y no debe resistir al tráfico real durante mucho tiempo.
pub const PESO_PREVIA: f64 = 3.0;

/// Las estimaciones de una célula, una por dimensión.
///
/// Se indexa por [`Dimension`] y no por cadena: una dimensión escrita a mano («codigo» / «código»)
/// sería un eje distinto para la misma cosa, y el fallo saldría como «esta célula no tiene historial
/// en código» sin que nadie lo notara.
#[derive(Debug, Clone, PartialEq)]
pub struct DimensionPosteriors {
    /// Perfil medido que hace de previa. `None` para una célula sin medir.
    previa: Option<ExpertProfile>,
    /// Un estimador por dimensión. Sólo existen las dimensiones que se han observado.
    estimadores: BTreeMap<Dimension, BayesianPeerEstimator>,
    /// Peso de la previa, en observaciones equivalentes.
    peso_previa: f64,
}

impl DimensionPosteriors {
    /// Crea el estado de una célula sin previa y sin observaciones.
    #[must_use]
    pub fn new() -> Self {
        Self::con_previa(None)
    }

    /// Crea el estado de una célula usando su perfil medido como previa.
    ///
    /// Es la forma que tiene sentido en producción: el ticket 2 mide el perfil, y aquí se usa como
    /// punto de partida en vez de la media genérica del estimador.
    #[must_use]
    pub fn con_previa(previa: Option<ExpertProfile>) -> Self {
        Self {
            previa,
            estimadores: BTreeMap::new(),
            peso_previa: PESO_PREVIA,
        }
    }

    /// Cambia el peso de la previa. Existe para los tests y para poder apagarla (`0.0`).
    #[must_use]
    pub fn con_peso_previa(mut self, peso: f64) -> Self {
        self.peso_previa = if peso.is_finite() && peso >= 0.0 {
            peso
        } else {
            PESO_PREVIA
        };
        self
    }

    /// Sustituye la previa conservando las observaciones.
    ///
    /// Sirve para cuando el perfil se remide: se cambia la creencia y no se tira el historial, que
    /// es lo que pasaría si se construyera el estado desde cero.
    #[must_use]
    pub fn con_perfil(mut self, previa: Option<ExpertProfile>) -> Self {
        self.previa = previa;
        self
    }

    /// Anota una observación en una dimensión.
    ///
    /// Los valores no finitos se ignoran, igual que en el estimador de abajo: una muestra `NaN`
    /// envenenaría la media de esa dimensión para siempre.
    pub fn update(&mut self, dimension: Dimension, observacion: f64) {
        if !observacion.is_finite() {
            return;
        }
        self.estimadores
            .entry(dimension)
            .or_insert_with(|| BayesianPeerEstimator::con_olvido(DECAIMIENTO_LENTO))
            .update(observacion);
    }

    /// La estimación cruda de una dimensión, sin mezclar la previa. `None` si no se ha observado.
    #[must_use]
    pub fn posterior(&self, dimension: Dimension) -> Option<Posterior> {
        self.estimadores
            .get(&dimension)
            .map(BayesianPeerEstimator::posterior)
    }

    /// La estimación de una dimensión **mezclada con el perfil medido**.
    ///
    /// La media es `(peso * previa + n * media_observada) / (peso + n)`, la forma estándar de
    /// encoger hacia una previa. La desviación y la confianza **no** se mezclan: salen de las
    /// observaciones, porque son evidencia y no creencia (ver la nota del módulo).
    ///
    /// Args:
    ///     dimension: Qué dimensión se consulta.
    ///
    /// Returns:
    ///     La estimación, o `None` si no hay ni previa ni observaciones para esa dimensión.
    #[must_use]
    pub fn estimacion(&self, dimension: Dimension) -> Option<Estimacion> {
        let crudo = self.posterior(dimension);
        let previa = self
            .previa
            .as_ref()
            .and_then(|perfil| perfil.dimension(dimension))
            .map(f64::from);

        match (crudo, previa) {
            (None, None) => None,
            (None, Some(valor)) => Some(Estimacion {
                mu: valor,
                sigma: 0.0,
                confidence: 0.0,
                observaciones: 0,
                previa: Some(valor),
            }),
            (Some(posterior), None) => Some(Estimacion {
                mu: posterior.mu,
                sigma: posterior.sigma,
                confidence: posterior.confidence,
                observaciones: posterior.n,
                previa: None,
            }),
            (Some(posterior), Some(valor)) => {
                let peso = self.peso_previa;
                let total = peso + posterior.efectivas;
                let mu = if total > 0.0 {
                    (peso.mul_add(valor, posterior.efectivas * posterior.mu)) / total
                } else {
                    posterior.mu
                };
                Some(Estimacion {
                    mu,
                    sigma: posterior.sigma,
                    confidence: posterior.confidence,
                    observaciones: posterior.n,
                    previa: Some(valor),
                })
            }
        }
    }

    /// Cota inferior de la estimación en una dimensión: `mu - lambda * sigma`.
    ///
    /// Es la cifra que ordena, igual que en el enrutado existente: premia la calidad **con la
    /// incertidumbre descontada**, así que una célula con una suerte no adelanta a una con historial.
    #[must_use]
    pub fn lower_bound(&self, dimension: Dimension, lambda: f64) -> Option<f64> {
        self.estimacion(dimension)
            .map(|estimacion| estimacion.lower_bound(lambda))
    }

    /// Cuántas observaciones hay en una dimensión.
    #[must_use]
    pub fn observaciones(&self, dimension: Dimension) -> u64 {
        self.estimadores
            .get(&dimension)
            .map_or(0, BayesianPeerEstimator::observaciones)
    }

    /// Las dimensiones con alguna estimación disponible (observadas o con previa).
    #[must_use]
    pub fn dimensiones(&self) -> Vec<Dimension> {
        Dimension::TODAS
            .into_iter()
            .filter(|dimension| self.estimacion(*dimension).is_some())
            .collect()
    }
}

impl Default for DimensionPosteriors {
    fn default() -> Self {
        Self::new()
    }
}

/// La calidad estimada de una célula en una dimensión.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Estimacion {
    /// Media estimada, ya mezclada con la previa si la hay.
    pub mu: f64,
    /// Desviación de las observaciones. **No** mezclada con la previa.
    pub sigma: f64,
    /// Confianza en las observaciones, en `[0, 1)`. Cero sin observaciones.
    pub confidence: f64,
    /// Observaciones brutas acumuladas en esta dimensión.
    pub observaciones: u64,
    /// Valor del perfil medido que se usó como previa, si lo había.
    pub previa: Option<f64>,
}

impl Estimacion {
    /// Cota inferior `mu - lambda * sigma`, recortada a `[0, 1]` porque una calidad no es negativa.
    ///
    /// El recorte importa: sin él, una célula con mucha incertidumbre podría dar una cota negativa y
    /// quedaría detrás de una que nunca se ha medido, que es lo contrario de lo que la incertidumbre
    /// debe significar.
    #[must_use]
    pub fn lower_bound(&self, lambda: f64) -> f64 {
        (self.mu - lambda * self.sigma).clamp(0.0, 1.0)
    }
}

/// Cómo se ordenan varias células para una dimensión concreta.
///
/// Devuelve `(identificador, cota inferior)` ordenado de mejor a peor, con las células sin
/// estimación al final en vez de omitidas: una célula que no se ha medido sigue siendo una célula, y
/// esconderla haría que el operador creyera que ha desaparecido.
#[must_use]
pub fn ordenar_por_dimension<'a>(
    celulas: impl IntoIterator<Item = (&'a str, &'a DimensionPosteriors)>,
    dimension: Dimension,
    lambda: f64,
) -> Vec<(&'a str, Option<f64>)> {
    let mut filas: Vec<(&'a str, Option<f64>)> = celulas
        .into_iter()
        .map(|(nombre, estado)| (nombre, estado.lower_bound(dimension, lambda)))
        .collect();
    filas.sort_by(|a, b| match (a.1, b.1) {
        (Some(x), Some(y)) => y.partial_cmp(&x).unwrap_or(std::cmp::Ordering::Equal),
        (Some(_), None) => std::cmp::Ordering::Less,
        (None, Some(_)) => std::cmp::Ordering::Greater,
        (None, None) => a.0.cmp(b.0),
    });
    filas
}

#[cfg(test)]
mod tests;
