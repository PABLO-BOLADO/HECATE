//! Decodificación especulativa: el modelo pequeño propone, el grande verifica.
//!
//! # La idea
//!
//! Generar un token cuesta una pasada completa por el modelo. Un modelo *borrador* —más
//! pequeño, más rápido y peor— puede proponer `k` tokens seguidos; el modelo objetivo los
//! verifica **en una sola pasada**, porque evalúa los `k` a la vez. Si el borrador acierta,
//! se han producido `k` tokens al precio de una pasada. Si falla en el primero, se ha gastado
//! una pasada y no se ha ganado nada.
//!
//! Lo que hace que esto sea correcto y no una apuesta es el **muestreo por rechazo**: un token
//! propuesto con probabilidad `q` se acepta con probabilidad `min(1, p/q)`, donde `p` es la
//! probabilidad del objetivo. Esa regla garantiza que la distribución de salida es
//! **exactamente** la del objetivo. Sin ella, la decodificación especulativa cambiaría el
//! modelo, que es un cambio silencioso e inaceptable.
//!
//! # Lo que este módulo mide y lo que no
//!
//! Mide la **tasa de aceptación** del algoritmo sobre distribuciones controladas: es una
//! propiedad del par (borrador, objetivo) y se puede comprobar contra su valor teórico
//! —la aceptación esperada es `Σ min(p_i, q_i)`—, lo que convierte el test en una validación
//! del muestreo, no en una observación anecdótica.
//!
//! **No mide la velocidad en tokens por segundo de ningún motor real**, porque no hay dos
//! modelos cargados en esta máquina. La tasa de aceptación se mide; la ganancia de latencia se
//! **predice** a partir de ella y así se declara.

use serde::{Deserialize, Serialize};

/// Parámetros de una ronda especulativa.
#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
pub struct SpeculativeConfig {
    /// Tokens que propone el borrador en cada ronda.
    pub draft_tokens: u32,
    /// Semilla del generador: la misma semilla da el mismo resultado.
    pub seed: u64,
}

impl Default for SpeculativeConfig {
    fn default() -> Self {
        Self {
            draft_tokens: 4,
            seed: 0x5EED_1234_ABCD_0001,
        }
    }
}

/// Resultado de una ronda.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct SpeculativeRound {
    /// Tokens aceptados.
    pub accepted: u32,
    /// Tokens propuestos.
    pub proposed: u32,
    /// Comprobaciones de aceptación realizadas.
    ///
    /// Es `aceptados` si se agotó el presupuesto y `aceptados + 1` si hubo rechazo: ese
    /// rechazo también fue una decisión y contarlo es lo que distingue la **tasa de
    /// aceptación** de la **longitud media del prefijo**. Confundirlas es el error clásico
    /// al medir decodificación especulativa: con `k = 4` y aceptación por token de 0,8, el
    /// prefijo medio es 2,36 (un 59 % de `k`) y no un 80 %.
    pub decisions: u32,
    /// Tokens aceptados, en orden.
    pub tokens: Vec<usize>,
    /// `true` si se aceptaron todos y hay que pedir un token extra al objetivo.
    pub exhausted: bool,
}

/// Generador determinista xorshift64*.
///
/// Se implementa aquí en lugar de añadir `rand`: hace falta un flujo reproducible con una
/// semilla, no un generador criptográfico, y una dependencia menos es una actualización menos.
#[derive(Debug, Clone, Copy)]
pub struct SeededRng {
    state: u64,
}

impl SeededRng {
    /// Crea el generador con una semilla; la semilla cero se desplaza para no degenerar.
    #[must_use]
    pub const fn new(seed: u64) -> Self {
        Self {
            state: if seed == 0 {
                0x9E37_79B9_7F4A_7C15
            } else {
                seed
            },
        }
    }

    /// Siguiente entero de 64 bits.
    pub fn next_u64(&mut self) -> u64 {
        let mut value = self.state;
        value ^= value >> 12;
        value ^= value << 25;
        value ^= value >> 27;
        self.state = value;
        value.wrapping_mul(0x2545_F491_4F6C_DD1D)
    }

    /// Siguiente número en `[0, 1)`.
    pub fn next_unit(&mut self) -> f64 {
        // 53 bits de mantisa: el mismo truco que `f64::from_bits` de los generadores serios.
        (self.next_u64() >> 11) as f64 / 9_007_199_254_740_992.0
    }
}

/// `true` si un token propuesto con probabilidad `q` se acepta contra el objetivo `p`.
///
/// Es la regla de muestreo por rechazo. Con `q` mayor que `p` la aceptación es proporcional
/// —el borrador propone demasiado ese token— y con `q` menor es total: proponer un token poco
/// probable nunca sesga el resultado hacia el objetivo.
#[must_use]
pub fn accepts(target: f64, draft: f64, uniform: f64) -> bool {
    if draft <= 0.0 {
        return false;
    }
    uniform < (target / draft).min(1.0)
}

/// Ejecuta una ronda: el borrador propone `draft_tokens`, el objetivo acepta hasta el primer
/// rechazo.
#[must_use]
pub fn speculative_round(
    target: &[f64],
    draft: &[f64],
    config: SpeculativeConfig,
) -> SpeculativeRound {
    let mut rng = SeededRng::new(config.seed);
    let mut tokens = Vec::new();
    let mut accepted = 0_u32;
    for _ in 0..config.draft_tokens {
        let candidate = sample(draft, &mut rng);
        if accepts(target[candidate], draft[candidate], rng.next_unit()) {
            tokens.push(candidate);
            accepted += 1;
        } else {
            break;
        }
    }
    SpeculativeRound {
        accepted,
        proposed: config.draft_tokens,
        decisions: if accepted == config.draft_tokens {
            accepted
        } else {
            accepted + 1
        },
        exhausted: accepted == config.draft_tokens,
        tokens,
    }
}

fn sample(distribution: &[f64], rng: &mut SeededRng) -> usize {
    let total: f64 = distribution.iter().sum();
    if total <= 0.0 {
        return 0;
    }
    let mut threshold = rng.next_unit() * total;
    for (index, weight) in distribution.iter().enumerate() {
        threshold -= weight;
        if threshold <= 0.0 {
            return index;
        }
    }
    distribution.len().saturating_sub(1)
}

/// Tasa de aceptación esperada por la teoría: `Σ min(p_i, q_i)`.
#[must_use]
pub fn expected_acceptance(target: &[f64], draft: &[f64]) -> f64 {
    target.iter().zip(draft).map(|(p, q)| p.min(*q)).sum()
}

/// Distancia de variación total entre dos distribuciones, en `[0, 1]`.
///
/// `1 - aceptación esperada`. Se informa porque es la magnitud que un ingeniero puede medir
/// entre dos modelos sin hablar de decodificación especulativa.
#[must_use]
pub fn total_variation(target: &[f64], draft: &[f64]) -> f64 {
    (1.0 - expected_acceptance(target, draft)).clamp(0.0, 1.0)
}

/// Resultado agregado de una simulación.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct SpeculativeReport {
    /// Rondas ejecutadas.
    pub rounds: u32,
    /// Tokens aceptados en total.
    pub accepted: u64,
    /// Tokens propuestos en total.
    pub proposed: u64,
    /// Comprobaciones de aceptación realizadas.
    pub decisions: u64,
    /// Tasa de aceptación medida por token.
    pub observed: f64,
    /// Tasa de aceptación que predice la teoría.
    pub expected: f64,
    /// Tokens por pasada del objetivo: `1 + aceptados / rondas`.
    pub tokens_per_pass: f64,
}

/// Simula `rounds` rondas y agrega el resultado.
#[must_use]
pub fn simulate(
    target: &[f64],
    draft: &[f64],
    config: SpeculativeConfig,
    rounds: u32,
) -> SpeculativeReport {
    let mut accepted = 0_u64;
    let mut proposed = 0_u64;
    let mut decisions = 0_u64;
    for round in 0..rounds {
        let mut round_config = config;
        // Cada ronda con su propia semilla derivada: repetible y sin correlación entre rondas.
        round_config.seed = config
            .seed
            .wrapping_add(u64::from(round).wrapping_mul(0x9E37_79B9));
        let outcome = speculative_round(target, draft, round_config);
        accepted += u64::from(outcome.accepted);
        proposed += u64::from(outcome.proposed);
        decisions += u64::from(outcome.decisions);
    }
    let rounds_f = f64::from(rounds.max(1));
    SpeculativeReport {
        rounds,
        accepted,
        proposed,
        decisions,
        observed: if decisions == 0 {
            0.0
        } else {
            accepted as f64 / decisions as f64
        },
        expected: expected_acceptance(target, draft),
        // Una pasada del objetivo produce siempre al menos un token (el que emite tras el
        // rechazo), de ahí el `1 +`.
        tokens_per_pass: 1.0 + accepted as f64 / rounds_f,
    }
}

#[cfg(test)]
mod tests {
    #![allow(clippy::unwrap_used, clippy::expect_used, clippy::float_cmp)]

    use super::*;

    fn uniform_set(size: usize) -> Vec<f64> {
        vec![1.0 / size as f64; size]
    }

    /// Un borrador que copia el objetivo acepta siempre.
    #[test]
    fn an_identical_draft_is_always_accepted() {
        let target = vec![0.5, 0.3, 0.2];
        let report = simulate(&target, &target, SpeculativeConfig::default(), 200);
        assert!((report.observed - 1.0).abs() < 1e-9, "{}", report.observed);
        assert_eq!(report.accepted, report.proposed);
        assert!((report.tokens_per_pass - 5.0).abs() < 1e-9);
    }

    /// Un borrador que propone algo imposible para el objetivo nunca acierta en ese token.
    #[test]
    fn a_disjoint_draft_is_never_accepted() {
        let target = vec![1.0, 0.0];
        let draft = vec![0.0, 1.0];
        let report = simulate(&target, &draft, SpeculativeConfig::default(), 100);
        assert_eq!(report.accepted, 0);
        assert_eq!(report.observed, 0.0);
        assert!((report.tokens_per_pass - 1.0).abs() < 1e-9);
    }

    /// La aceptación medida converge a `Σ min(p, q)`.
    #[test]
    fn the_observed_rate_matches_the_theory() {
        let target = vec![0.4, 0.3, 0.2, 0.1];
        let draft = vec![0.25, 0.25, 0.25, 0.25];
        let report = simulate(&target, &draft, SpeculativeConfig::default(), 4_000);
        assert!(
            (report.observed - report.expected).abs() < 0.03,
            "observado {} vs esperado {}",
            report.observed,
            report.expected
        );
    }

    #[test]
    fn identical_distributions_have_zero_variation() {
        let distribution = uniform_set(16);
        assert!(total_variation(&distribution, &distribution) < 1e-12);
        assert!((expected_acceptance(&distribution, &distribution) - 1.0).abs() < 1e-12);
    }

    #[test]
    fn the_rng_is_reproducible_and_bounded() {
        let mut first = SeededRng::new(42);
        let mut second = SeededRng::new(42);
        for _ in 0..64 {
            let value = first.next_unit();
            assert_eq!(value, second.next_unit());
            assert!((0.0..1.0).contains(&value));
        }
        // La semilla cero no degenera.
        let mut zero = SeededRng::new(0);
        assert_ne!(zero.next_u64(), 0);
    }

    #[test]
    fn a_draft_with_more_mass_on_a_token_still_follows_the_target() {
        // El borrador duplica la probabilidad del token 0. La aceptación debe ser la del
        // objetivo para ese token (0,5), no la del borrador (0,66).
        let target = [0.5, 0.5];
        let draft = [0.8, 0.2];
        assert!(accepts(target[0], draft[0], 0.5));
        assert!(!accepts(target[0], draft[0], 0.7));
        assert!(accepts(target[1], draft[1], 0.999));
    }
}
