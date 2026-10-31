//! La cascada conformal: aceptar la célula barata sólo cuando su confianza lo justifica.
//!
//! # El problema
//!
//! [`crate::expert_profile::shortfall_matching`] elige la célula **más barata que cumple**. Eso
//! responde «¿puede con la tarea en principio?» y no responde «¿lo ha hecho bien **esta vez**?». Un
//! experto que cumple el mínimo de código al 0,42 puede fallar esa tarea concreta, y hoy nadie se
//! entera hasta que la respuesta ya salió.
//!
//! La cascada añade la pregunta que faltaba: **si la célula barata no está segura, que suba la
//! siguiente**. El coste sube sólo cuando hace falta, y la decisión de «hace falta» no se toma a ojo:
//! se calibra con **cobertura conformal**, que garantiza una fracción de aciertos sin suponer nada
//! sobre la forma de las confianzas.
//!
//! # La premisa del encargo que estaba invertida, y la aritmética
//!
//! El ticket 6 pedía «calibration = 90th percentile of correct-answer scores for alpha=0.1». Eso es
//! al revés, y se demuestra con números:
//!
//! ```text
//! 100 confianzas de 0.01 a 1.00, alpha = 0.1 (se quiere cubrir el 90 % de las correctas)
//!   umbral = percentil 90 = 0.90 -> pasan 10 de 100 = 10 %
//!   umbral = percentil 10 = 0.11 -> pasan 90 de 100 = 90 %
//! ```
//!
//! Si se acepta cuando `confianza >= umbral`, el umbral tiene que ser el percentil **alpha**, no
//! `1 - alpha`. Usar el percentil 90 con `alpha = 0.1` habría rechazado el 90 % de las respuestas
//! correctas y la cascada habría escalado casi siempre: coste máximo con la misma calidad.
//!
//! Lo que se implementa es el **cuantil conformal de split-conformal**, que además corrige el sesgo
//! de muestra finita:
//!
//! ```text
//! score de no conformidad  s = 1 - confianza
//! nivel                    = ceil((n + 1) * (1 - alpha)) / n     (acotado a 1)
//! umbral de confianza      = 1 - cuantil(nivel) de los s
//! ```
//!
//! Con 100 confianzas y `alpha = 0.1`, el nivel es 0,909 y el umbral sale 0,10: cubre 90 de 100, que
//! es exactamente lo pedido. El `(n + 1)` no es un adorno: sin él, con pocas muestras la cobertura
//! real queda por debajo de la nominal.
//!
//! # Lo que este módulo NO hace
//!
//! No mide confianzas. Igual que [`crate::expert_profile`] no mide perfiles, esto **consume** una
//! confianza que alguien midió. Si el llamador pasa una confianza inventada, la garantía conformal se
//! rompe y el módulo no puede saberlo: la cobertura se cumple **sobre la calibración**, no sobre la
//! realidad.
//!
//! # Qué combinación hace, y qué propiedad aparece
//!
//! Toma la elección por carencia del ticket 2 y la decisión por confianza de este módulo, y las
//! encadena. Aislado, `shortfall_matching` elige una célula y no sabe si acertó. Aislada, la cascada
//! sabe cuánta confianza hace falta y no tiene a quién subir. Juntas permiten algo que ninguna puede:
//! **gastar el presupuesto de cómputo en las tareas donde hace falta y no en las demás**, con una
//! garantía de cobertura que se puede comprobar.

use serde::{Deserialize, Serialize};

use crate::expert_profile::{CelulaPerfilada, Requisitos, carencia};
use crate::isotonic::CalibradorIsotonico;

#[cfg(test)]
mod tests;

/// Por qué no se pudo calibrar la cascada.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case", tag = "error")]
pub enum ErrorCalibracion {
    /// No hay muestras de calibración.
    SinMuestras,
    /// `alpha` tiene que estar en `(0, 1)`: en los extremos la garantía deja de tener sentido.
    AlphaFueraDeRango {
        /// Milésimas de `alpha`, para que el error sea serializable.
        milesimas: u32,
    },
    /// Una confianza no está en `0.0..=1.0` o es `NaN`.
    ConfianzaInvalida {
        /// Milésimas de la confianza recibida.
        milesimas: u32,
    },
}

/// La cascada calibrada: un umbral de confianza y la garantía que lo acompaña.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct CascadaConformal {
    alpha: f32,
    umbral: f32,
    nivel: f32,
    muestras: usize,
}

impl CascadaConformal {
    /// Calibra el umbral con las confianzas de las respuestas **correctas**.
    ///
    /// # Por qué sólo las correctas
    ///
    /// El umbral tiene que responder «¿qué confianza tienen las respuestas que sí valen?». Incluir las
    /// incorrectas mezclaría dos poblaciones y el umbral saldría por debajo de lo necesario: la
    /// cascada aceptaría respuestas malas con confianza media porque la media de las malas está ahí.
    ///
    /// # Por qué el nivel lleva `(n + 1)`
    ///
    /// Es la corrección de muestra finita del split-conformal. Con `n = 10` y `alpha = 0.1`, el nivel
    /// sin corregir sería 0,9 y el cuantil caería en el noveno valor de diez; con la corrección es
    /// `ceil(11 * 0.9) / 10 = 1,0`, que es el máximo. La diferencia es que la primera promete 90 % de
    /// cobertura sobre 10 muestras, cosa que no puede, y la segunda lo reconoce.
    ///
    /// # Errors
    ///
    /// Devuelve [`ErrorCalibracion`] si no hay muestras, si `alpha` no está en `(0, 1)` o si alguna
    /// confianza se sale de `0.0..=1.0`.
    pub fn calibrar(correctas: &[f32], alpha: f32) -> Result<Self, ErrorCalibracion> {
        if !(alpha > 0.0 && alpha < 1.0) {
            return Err(ErrorCalibracion::AlphaFueraDeRango {
                milesimas: (alpha * 1000.0).round() as u32,
            });
        }
        if correctas.is_empty() {
            return Err(ErrorCalibracion::SinMuestras);
        }
        for &confianza in correctas {
            if !(0.0..=1.0).contains(&confianza) || confianza.is_nan() {
                return Err(ErrorCalibracion::ConfianzaInvalida {
                    milesimas: (confianza * 1000.0).round() as u32,
                });
            }
        }

        let n = correctas.len();
        let nivel = (((n + 1) as f64 * f64::from(1.0 - alpha)) / n as f64).min(1.0);
        // Se ordenan las no conformidades y se toma el cuantil por posición, que es lo que define el
        // split-conformal. Interpolar entre dos vecinos daría un umbral que no corresponde a ninguna
        // muestra y rompería la garantía de cobertura exacta.
        let mut no_conformidades: Vec<f32> = correctas.iter().map(|c| 1.0 - c).collect();
        no_conformidades.sort_by(|a, b| a.partial_cmp(b).unwrap_or(std::cmp::Ordering::Equal));
        let posicion = ((nivel * n as f64).ceil() as usize).clamp(1, n) - 1;
        let cuantil = no_conformidades[posicion];

        Ok(Self {
            alpha,
            umbral: 1.0 - cuantil,
            nivel: nivel as f32,
            muestras: n,
        })
    }

    /// El umbral de confianza por debajo del cual hay que subir de célula.
    #[must_use]
    pub fn umbral(&self) -> f32 {
        self.umbral
    }

    /// La probabilidad de error que se aceptó al calibrar.
    #[must_use]
    pub fn alpha(&self) -> f32 {
        self.alpha
    }

    /// La cobertura nominal, `1 - alpha`.
    #[must_use]
    pub fn cobertura(&self) -> f32 {
        1.0 - self.alpha
    }

    /// El nivel del cuantil que se usó, con la corrección de muestra finita.
    ///
    /// Se publica porque es lo que hace reproducible la calibración: con el mismo nivel y las mismas
    /// muestras, el umbral sale igual.
    #[must_use]
    pub fn nivel(&self) -> f32 {
        self.nivel
    }

    /// Cuántas respuestas correctas se usaron para calibrar.
    #[must_use]
    pub fn muestras(&self) -> usize {
        self.muestras
    }

    /// `true` si la confianza basta para aceptar la respuesta de esta célula.
    ///
    /// El umbral se compara con `>=` y no con `>`: una confianza exactamente igual al umbral está
    /// dentro de la cobertura por construcción, porque el umbral **sale de una muestra**.
    #[must_use]
    pub fn acepta(&self, confianza: f32) -> bool {
        confianza >= self.umbral
    }

    /// `true` si hay que subir a la célula siguiente. Es el nombre que usa el encargo.
    #[must_use]
    pub fn deferir(&self, confianza: f32) -> bool {
        !self.acepta(confianza)
    }
}

/// Lo que la cascada necesita de un criterio de aceptación: decidir si una confianza basta.
///
/// # Por qué es un trait y no una sola estructura
///
/// Hay **dos** maneras de decidir, y no son la misma promesa:
///
/// - [`CascadaConformal`] compara la confianza con un umbral calibrado por cuantiles. Su garantía es
///   **distribución-libre y de muestra finita**: cubre la fracción pedida sin suponer nada sobre la
///   forma de las confianzas.
/// - [`CascadaCalibrada`] compara una **probabilidad de error calibrada** con `alpha`. Su garantía es
///   **empírica**: se apoya en que el ECE medido fuera de muestra sea pequeño.
///
/// Meterlas en el mismo tipo obligaría a documentar dos garantías distintas con una sola frase, que es
/// exactamente la clase de ambigüedad que este proyecto evita. El trait deja que el reparto sea el
/// mismo código y que la promesa se lea distinta en cada sitio.
pub trait Decisor {
    /// `true` si una respuesta con esta confianza se acepta sin escalar.
    fn acepta(&self, confianza: f32) -> bool;

    /// `true` si hay que subir a la célula siguiente.
    fn deferir(&self, confianza: f32) -> bool {
        !self.acepta(confianza)
    }
}

impl Decisor for CascadaConformal {
    fn acepta(&self, confianza: f32) -> bool {
        CascadaConformal::acepta(self, confianza)
    }
}

/// La cascada que decide con una probabilidad de error **calibrada** en vez de con la confianza cruda.
///
/// # Qué cambia respecto de [`CascadaConformal`], con los números medidos
///
/// La confianza cruda no es una probabilidad: se midió en 0,685 de media con un 37,7 % de aciertos.
/// Compararla con `alpha` era comparar dos cosas distintas. Aquí se compara lo que sí lo es:
///
/// ```text
/// P(error | confianza) = 0,60  y  alpha = 0,10  ->  se difiere
/// P(error | confianza) = 0,04  y  alpha = 0,10  ->  se acepta
/// ```
///
/// # La garantía que se gana y la que se pierde
///
/// **Se gana** que `alpha` signifique lo que dice: es una cota sobre la probabilidad de error, y el ECE
/// medido fuera de muestra la respalda (0,286 crudo → 0,060 calibrado).
///
/// **Se pierde** la garantía de cobertura de muestra finita del conformal, porque la curva se ajustó
/// con datos de la misma población y el cuantil ya no se recalcula. Es un cambio de régimen, no un
/// detalle: el conformal promete sobre la calibración, la calibrada promete sobre el ECE medido. Por
/// eso son dos tipos y no uno con una bandera.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct CascadaCalibrada {
    alpha: f32,
    calibrador: CalibradorIsotonico,
}

impl CascadaCalibrada {
    /// Construye el decisor calibrado.
    ///
    /// # Errors
    ///
    /// Devuelve [`ErrorCalibracion::AlphaFueraDeRango`] si `alpha` no está en `(0, 1)`: en los
    /// extremos la cota deja de tener sentido (con `alpha = 0` no se aceptaría nunca nada, con
    /// `alpha = 1` nunca se escalaría).
    pub fn nueva(calibrador: CalibradorIsotonico, alpha: f32) -> Result<Self, ErrorCalibracion> {
        if !(alpha > 0.0 && alpha < 1.0) {
            return Err(ErrorCalibracion::AlphaFueraDeRango {
                milesimas: (alpha * 1000.0).round() as u32,
            });
        }
        Ok(Self { alpha, calibrador })
    }

    /// La probabilidad de error calibrada para una confianza cruda.
    #[must_use]
    pub fn probabilidad_de_error(&self, confianza: f32) -> f32 {
        self.calibrador.probabilidad_de_error(confianza)
    }

    /// El `alpha` que se exige a la probabilidad de error.
    #[must_use]
    pub fn alpha(&self) -> f32 {
        self.alpha
    }

    /// El calibrador que se está usando.
    #[must_use]
    pub fn calibrador(&self) -> &CalibradorIsotonico {
        &self.calibrador
    }
}

impl Decisor for CascadaCalibrada {
    /// Se acepta cuando la probabilidad de error calibrada **no supera** `alpha`, y se compara con
    /// `<=` porque `alpha` es una cota: un error exactamente igual al límite está dentro del límite.
    fn acepta(&self, confianza: f32) -> bool {
        self.calibrador.probabilidad_de_error(confianza) <= self.alpha
    }
}

/// Un escalón de la cascada, con el motivo por el que se tomó.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Escalon {
    /// Identificador de la célula que se descartó por poca confianza.
    pub descartada: String,
    /// La confianza que tenía.
    pub confianza: f32,
}

/// El resultado de repartir en cascada.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct RepartoEnCascada {
    /// La célula que atiende la tarea.
    pub elegida: CelulaPerfilada,
    /// Los escalones que se subieron, del más barato al más caro.
    pub escalones: Vec<Escalon>,
    /// `true` si la que atiende no es la más barata que cumplía.
    pub escalada: bool,
}

impl RepartoEnCascada {
    /// Cuántas células se descartaron por poca confianza.
    #[must_use]
    pub fn saltadas(&self) -> usize {
        self.escalones.len()
    }
}

/// Reparte en cascada: la más barata que cumpla **y** esté segura; si ninguna, la más capaz.
///
/// # El orden, y por qué no es el de `shortfall_matching`
///
/// `shortfall_matching` devuelve **una**: la más barata que cumple. La cascada necesita el orden
/// completo por coste para poder subir. Se recalcula aquí y no se reutiliza su resultado porque
/// reutilizarlo obligaría a llamarla una vez por escalón, y cada llamada volvería a auditar todas las
/// células.
///
/// # Qué pasa cuando la confianza no se puede medir
///
/// Si `confianza_de` devuelve `None` para una célula, esa célula **no se acepta** y se sube: no hay
/// evidencia de que acierte. Se distingue de una confianza baja porque una confianza baja es un dato
/// y `None` es su ausencia, pero la consecuencia es la misma, y por eso el `Escalon` guarda la
/// confianza que se usó (`0.0` cuando no había) para que el informe no invente.
///
/// # Qué pasa cuando ninguna acepta
///
/// Se devuelve la **más capaz** de las que cumplen —la última en coste— marcada como escalada. La
/// alternativa sería devolver `None` y dejar la tarea sin atender, que es peor: una cascada que se
/// queda sin salida no es una cascada, es un rechazo.
///
/// # Errors
///
/// Devuelve `None` sólo si **ninguna** célula cumple los requisitos. Es la misma condición que
/// `shortfall_matching`.
#[must_use]
pub fn repartir_en_cascada<F, D>(
    requisitos: &Requisitos,
    celulas: &[CelulaPerfilada],
    cascada: &D,
    confianza_de: F,
    margen: f32,
) -> Option<RepartoEnCascada>
where
    F: Fn(&CelulaPerfilada) -> Option<f32>,
    D: Decisor + ?Sized,
{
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
    });

    let mut escalones: Vec<Escalon> = Vec::new();
    for celula in &candidatas {
        let confianza = confianza_de(celula);
        let segura = confianza.is_some_and(|c| cascada.acepta(c));
        if segura {
            return Some(RepartoEnCascada {
                elegida: (*celula).clone(),
                escalada: !escalones.is_empty(),
                escalones,
            });
        }
        escalones.push(Escalon {
            descartada: celula.experto_id.clone(),
            confianza: confianza.unwrap_or(0.0),
        });
    }

    // Ninguna segura: la más capaz de las que cumplen. El `last` es la más caras tras ordenar por
    // coste, y el coste crece con la latencia y la VRAM, que es lo que se correlaciona con capacidad.
    let ultima = (*candidatas.last()?).clone();
    Some(RepartoEnCascada {
        elegida: ultima,
        escalada: escalones.len() > 1,
        escalones,
    })
}
