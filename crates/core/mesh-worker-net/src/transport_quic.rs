//! Elección de transporte entre nodos, con la parte de QUIC que sí está implementada.
//!
//! # Qué hay aquí y qué no
//!
//! QUIC mejora el TCP en un caso concreto y medible: **una pérdida no bloquea las demás
//! conexiones**, porque cada flujo es independiente dentro de la misma conexión UDP. En un
//! pipeline eso significa que un paquete perdido de una etapa no congela las otras.
//!
//! Lo que **no** hay aquí es una implementación de QUIC. Rust no lo trae en la biblioteca
//! estándar: hace falta `quinn` (o `s2n-quic`) con su pila de TLS. Este proyecto no la tiene, y
//! añadirla es una decisión de dependencias que no se toma desde una fase de roadmap: son ~30
//! cajas transitivas y una pila criptográfica más que mantener.
//!
//! Así que este módulo implementa lo que sí es suyo y no depende de la pila:
//!
//! * la **política** de qué transporte elegir según la red medida;
//! * la **configuración** que un motor QUIC necesitaría (ventanas, *streams* por conexión);
//! * y decir en voz alta cuándo el transporte elegido **no** es el óptimo porque el óptimo no
//!   está disponible.
//!
//! Una fase que dice «QUIC medido» sin tener QUIC no es una fase: es una etiqueta.
//!
//! # La política
//!
//! | Red medida | Transporte | Motivo |
//! | --- | --- | --- |
//! | pérdida < 0,1 % y jitter < 5 ms | TCP | el *head-of-line blocking* no se manifiesta |
//! | pérdida ≥ 0,1 % o jitter ≥ 5 ms | QUIC | los flujos independientes evitan el bloqueo |
//! | pérdida ≥ 5 % | QUIC + FEC | a partir de ahí conviene redundancia explícita |
//!
//! Los umbrales son política, no medición: están aquí para poder discutirlos y cambiarlos con un
//! ADR, no escondidos en un `if`.

use serde::{Deserialize, Serialize};

/// Pérdida a partir de la cual el bloqueo entre flujos se nota.
pub const LOSS_THRESHOLD: f64 = 0.001;

/// Jitter a partir del cual el orden de los flujos deja de ser predecible.
pub const JITTER_THRESHOLD_MS: f64 = 5.0;

/// Pérdida a partir de la cual conviene redundancia explícita.
pub const LOSS_FOR_FEC: f64 = 0.05;

/// Transporte disponible o recomendado.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Transport {
    /// TCP: lo que hay implementado y probado en este repositorio.
    Tcp,
    /// QUIC: recomendado por la política, **no implementado** aquí.
    Quic,
    /// QUIC con corrección de errores hacia delante.
    QuicFec,
}

impl Transport {
    /// Nombre estable para JSON y logs.
    #[must_use]
    pub const fn as_str(self) -> &'static str {
        match self {
            Self::Tcp => "tcp",
            Self::Quic => "quic",
            Self::QuicFec => "quic_fec",
        }
    }

    /// `true` si este repositorio puede servir con este transporte hoy.
    ///
    /// Es la diferencia entre recomendar y poder. Un informe que las confunda es un folleto.
    #[must_use]
    pub const fn is_available(self) -> bool {
        matches!(self, Self::Tcp)
    }
}

/// Recomendación con su motivo.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct TransportRecommendation {
    /// Transporte que la política prefiere.
    pub preferred: Transport,
    /// Transporte que este repositorio puede usar hoy.
    pub available: Transport,
    /// Por qué se prefiere.
    pub reason: String,
}

impl TransportRecommendation {
    /// `true` si se está sirviendo con el transporte recomendado.
    ///
    /// **Regla 10 del ADR 0040: hardware bloqueado se documenta, no se simula.** Esta función
    /// devuelve `false` cuando la política pide QUIC y solo hay TCP, y eso es el
    /// comportamiento diseñado: el proyecto prefiere declarar el bloqueo a fingir que la pila
    /// existe. La Fase 6 quedó parcial por esto, y el ADR 0008 lo dejó escrito con los tres pasos
    /// que faltan en vez de estimar un resultado.
    #[doc(alias = "regla_10_hardware_bloqueado")]
    #[must_use]
    pub const fn is_optimal(&self) -> bool {
        matches!(
            (self.preferred, self.available),
            (Transport::Tcp, Transport::Tcp)
        )
    }
}

/// Configuración que un motor QUIC necesitaría. Se declara para que la decisión esté escrita.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub struct QuicConfig {
    /// Flujos concurrentes por conexión: uno por etapa del pipeline.
    pub streams_per_connection: u32,
    /// Ventana de recepción en kilobytes.
    pub receive_window_kb: u32,
    /// Si se abre una conexión nueva por sesión o se reutiliza la del nodo.
    pub reuse_connection: bool,
}

impl Default for QuicConfig {
    fn default() -> Self {
        Self {
            // Un *stream* por etapa más uno para control: con más, el *scheduler* del motor
            // reparte CPU entre flujos que no compiten.
            streams_per_connection: 9,
            receive_window_kb: 256,
            reuse_connection: true,
        }
    }
}

/// Elige el transporte según la red medida.
#[must_use]
pub fn recommend(rtt_ms: f64, jitter_ms: f64, loss: f64) -> TransportRecommendation {
    let (preferred, reason) = if loss >= LOSS_FOR_FEC {
        (
            Transport::QuicFec,
            format!(
                "pérdida {:.2} %: a partir del 5 % conviene redundancia explícita",
                loss * 100.0
            ),
        )
    } else if loss >= LOSS_THRESHOLD || jitter_ms >= JITTER_THRESHOLD_MS {
        (
            Transport::Quic,
            format!(
                "pérdida {:.2} % y jitter {jitter_ms:.1} ms: los flujos independientes evitan el bloqueo",
                loss * 100.0
            ),
        )
    } else {
        (
            Transport::Tcp,
            format!(
                "pérdida {:.2} % y jitter {jitter_ms:.1} ms con RTT {rtt_ms:.1} ms: el bloqueo entre flujos no se manifiesta",
                loss * 100.0
            ),
        )
    };
    TransportRecommendation {
        preferred,
        available: Transport::Tcp,
        reason,
    }
}

#[cfg(test)]
mod tests {
    #![allow(clippy::unwrap_used, clippy::expect_used, clippy::float_cmp)]

    use super::*;

    #[test]
    fn a_clean_loopback_stays_on_tcp() {
        let recommendation = recommend(0.2, 0.1, 0.0);
        assert_eq!(recommendation.preferred, Transport::Tcp);
        assert!(recommendation.is_optimal());
    }

    #[test]
    fn loss_pushes_to_quic() {
        let recommendation = recommend(20.0, 1.0, 0.01);
        assert_eq!(recommendation.preferred, Transport::Quic);
        assert!(
            !recommendation.is_optimal(),
            "la política pide QUIC y este repositorio sólo sirve TCP: decirlo es el punto"
        );
    }

    #[test]
    fn heavy_loss_asks_for_redundancy() {
        let recommendation = recommend(40.0, 15.0, 0.08);
        assert_eq!(recommendation.preferred, Transport::QuicFec);
        assert!(recommendation.reason.contains("8.00 %") || recommendation.reason.contains("8,00"));
    }

    #[test]
    fn jitter_alone_justifies_quic() {
        assert_eq!(recommend(2.0, 9.0, 0.0).preferred, Transport::Quic);
    }

    #[test]
    fn only_tcp_is_available_and_the_type_says_so() {
        assert!(Transport::Tcp.is_available());
        assert!(!Transport::Quic.is_available());
        assert!(!Transport::QuicFec.is_available());
    }

    #[test]
    fn the_quic_configuration_is_declared_with_a_reason() {
        let config = QuicConfig::default();
        assert!(config.streams_per_connection >= 2);
        assert!(config.receive_window_kb > 0);
    }
}
