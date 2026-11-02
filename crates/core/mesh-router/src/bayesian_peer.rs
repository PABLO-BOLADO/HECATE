//! Estimación bayesiana por par: media, incertidumbre y confianza de una serie de observaciones.
//!
//! # Qué problema resuelve
//!
//! El enrutado ordenaba a los pares por una media suavizada (EWMA) y nada más. Eso tiene dos
//! defectos que sólo se notan cuando el sistema lleva poco tiempo arriba:
//!
//! 1. **Una media sola no distingue «bueno» de «sin datos».** Un par con una sola observación
//!    excelente y otro con cien observaciones buenas empatan, y el router elige por el orden del
//!    mapa. Eso es lo que mide el paper de referencia (ArcAsha): los perfiles estáticos aciertan
//!    el 20 % de las veces en tareas no vistas; con estimación por observación, el 60 %.
//! 2. **Una media sola no dice cuánto se puede confiar en ella.** Un par que acaba de entrar no
//!    debería recibir el mismo tráfico que uno con cien peticiones medidas.
//!
//! La solución que se implementa aquí es un estimador por par que publica **tres** cifras: la media
//! (`mu`), la desviación (`sigma`) y la confianza (`confidence`), de modo que el router pueda
//! ordenar por `mu - lambda * sigma` en vez de por `mu`.
//!
//! # Por qué la varianza se encoge hacia una previa
//!
//! Con una sola observación no hay varianza muestral. Usar `sigma = 0` haría que un par con **una**
//! medición pareciera perfectamente fiable, que es justo el error contrario al que se quiere evitar.
//! La varianza posterior es
//!
//! ```text
//! var = (KAPPA_0 * var_previa + M2) / (KAPPA_0 + n)
//! ```
//!
//! que con `n = 0` devuelve la previa (mucha incertidumbre), con `n` grande converge a la varianza
//! muestral, y en medio reparte. Es la forma estándar de encoger hacia la previa, y tiene la
//! propiedad que hace falta: **misma media, más observaciones, menos `sigma`**.
//!
//! # Por qué `1 - exp(-n / TAU)` y no `1 - exp(-n)` ni `n / (n + k)`
//!
//! El encargo pedía `1 - exp(-n)`. **Esa forma no cumple su propio criterio**: con una sola
//! observación da `1 - e^-1 = 0,632`, que no es «confianza baja» sino casi dos tercios. El test que
//! el propio ticket pide (`1 observación → confianza baja`) fallaría. Se añade una escala `TAU`:
//!
//! ```text
//! confidence = 1 - exp(-n / TAU)      con TAU = 20
//! ```
//!
//! Con eso, `n = 1` da `0,049` (baja) y `n = 100` da `0,993` (alta), que es lo que se pedía.
//!
//! Frente a la alternativa racional `n / (n + k)`, la exponencial **satura antes**: con `TAU = 20`
//! y `k = 20`, la exponencial llega al 95 % en `n ≈ 60` mientras la racional lo hace en `n = 380`.
//! Saturar antes es lo preferible aquí porque la confianza gobierna cuánto tráfico recibe un par:
//! un nodo con sesenta mediciones ya está caracterizado, y seguir tratándolo como desconocido
//! repartiría carga por ignorancia en vez de por mérito.
//!
//! # Lo que este módulo NO hace
//!
//! No decide rutas ni guarda estado por sesión: es aritmética sobre una serie de números. Quien
//! ordena es el router, y quien persiste es quien lo contenga.

#![deny(missing_docs)]

use std::collections::BTreeMap;

use crate::expert_profile::GeneradorLineal;

/// Escala de la confianza: número de observaciones para el que la confianza vale `1 - e^-1`.
///
/// `20` observaciones dan el 63 % y `60` el 95 %. Se elige por el orden de magnitud del tráfico de
/// un nodo en producción: con una petición cada pocos segundos, veinte observaciones son minutos,
/// no días.
pub const TAU_CONFIANZA: f64 = 20.0;

/// Fuerza de la previa, en «observaciones equivalentes».
///
/// `KAPPA_0 = 5` significa que hacen falta más de cinco observaciones reales para que los datos
/// pesen más que la previa. Es deliberadamente pequeño: la previa existe para cubrir el arranque en
/// frío, no para mandar.
pub const KAPPA_PREVIA: f64 = 5.0;

/// Desviación previa cuando no hay ninguna observación.
///
/// `0.25` es una cuarta parte del rango útil de una nota en `[0, 1]`: expresa «no sé nada de este
/// par» sin ser tan grande que haga falta un número absurdo de muestras para salir de ella.
pub const SIGMA_PREVIA: f64 = 0.25;

/// Olvido por observación, por omisión: `1.0` significa **no olvidar nunca**.
///
/// Se deja en `1.0` para que el estimador sea un promedio exacto de toda la serie, que es lo
/// verificable y lo que quieren los tests de aritmética. Un valor menor que uno convierte el
/// promedio en exponencial y permite que un par que **mejora** deje de estar penalizado.
///
/// # Por qué existe
///
/// Sin olvido, la media es la de toda la historia: un par que estuvo mal veinte peticiones y lleva
/// doscientas siendo el mejor sigue arrastrando esas veinte para siempre. Es la misma razón por la
/// que el enrutado usaba EWMA, y quitarla habría sido una regresión disfrazada de mejora.
///
/// `DECAIMIENTO_LENTO` es el valor recomendado cuando los pares cambian de comportamiento con el
/// tiempo (el escenario del banco A/B): con `0,99` la vida media son ~69 observaciones, suficiente
/// para no reaccionar a una muestra mala y corto para seguir una degradación real.
pub const DECAIMIENTO_LENTO: f64 = 0.99;

/// Cuánto pesa la incertidumbre al ordenar, por omisión.
///
/// El router ordena por `mu - LAMBDA * sigma`. Con `LAMBDA = 1.0` un par cuya media está a menos de
/// una desviación de otro pierde el desempate por tener menos confianza, que es la política que se
/// quiere: ante la duda, el que ya ha demostrado.
pub const LAMBDA_INCERTIDUMBRE: f64 = 1.0;

/// Estimación publicada por el estimador: lo que el router necesita para decidir.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Posterior {
    /// Media estimada de la serie.
    pub mu: f64,
    /// Desviación estimada, encogida hacia [`SIGMA_PREVIA`] cuando hay pocas observaciones.
    pub sigma: f64,
    /// Confianza en la media, en `[0, 1)`. Es `1 - exp(-efectivas / TAU)`.
    ///
    /// Se calcula sobre las observaciones **efectivas**, que con olvido son menos que las brutas:
    /// no es lo mismo cien medidas de hace un mes que cien de hace un minuto.
    pub confidence: f64,
    /// Observaciones brutas acumuladas.
    pub n: u64,
    /// Observaciones efectivas: lo que queda de la historia después del olvido.
    pub efectivas: f64,
}

impl Posterior {
    /// Cota inferior de la media: `mu - lambda * sigma`.
    ///
    /// Es la cifra con la que se ordenan las magnitudes donde **más es mejor** (calidad): un par con
    /// media alta pero poca confianza queda penalizado.
    #[must_use]
    pub fn lower_bound(&self, lambda: f64) -> f64 {
        lambda.mul_add(-self.sigma, self.mu)
    }

    /// Cota superior de la media: `mu + lambda * sigma`.
    ///
    /// Es la cifra con la que se ordenan las magnitudes donde **menos es mejor** (latencia): un par
    /// con media baja pero poca confianza queda penalizado hacia arriba, porque su latencia real
    /// puede ser peor de lo medido.
    #[must_use]
    pub fn upper_bound(&self, lambda: f64) -> f64 {
        lambda.mul_add(self.sigma, self.mu)
    }

    /// Una muestra de `N(mu, sigma)`, la regla de decisión de Thompson Sampling.
    ///
    /// # Qué cambia frente a [`Self::lower_bound`]
    ///
    /// `lower_bound` es **pesimista y determinista**: resta `lambda * sigma` y siempre da el mismo
    /// número para el mismo posterior. Eso explota lo que sabe y no explora nunca, así que un par
    /// castigado por una racha temprana no vuelve.
    ///
    /// Thompson Sampling **muestrea**: un par con `sigma` grande tiene muestras dispersas y gana el
    /// turno de vez en cuando, sin `epsilon` que decidir. Es la diferencia entre «ordenar por una
    /// cota» y «ordenar por una creencia», y no es la misma política con otro nombre.
    ///
    /// # La transformación, y por qué es Box–Muller
    ///
    /// `GeneradorLineal` da uniformes en `[0, 1)`. Box–Muller los convierte en normales con dos
    /// logaritmos y una raíz, sin dependencias nuevas. Se descarta el segundo valor de la pareja
    /// porque aquí se pide una muestra cada vez y guardar estado entre llamadas haría la función
    /// `&mut` sobre un `Posterior` que es `Copy`.
    ///
    /// El `log` de un uniforme puede ser cero si el generador devuelve exactamente `0.0`, y
    /// `ln(0)` es `-inf`. Se acota el uniforme a `f64::MIN_POSITIVE` para que la muestra sea finita:
    /// una muestra infinita ordenaría mal en silencio.
    #[must_use]
    pub fn muestra(&self, generador: &mut GeneradorLineal) -> f64 {
        // `siguiente_real` está en `[0, 1)`, así que `1 - u` está en `(0, 1]` y su logaritmo nunca
        // es `-inf`. Se usa esa forma en vez de acotar el resultado.
        let u1: f64 = 1.0 - generador.siguiente_real();
        let u2: f64 = generador.siguiente_real();
        let radio: f64 = (-2.0 * u1.ln()).sqrt();
        let normal: f64 = radio * (std::f64::consts::TAU * u2).cos();
        self.mu + self.sigma * normal
    }
}

/// Estimador incremental de una serie de observaciones de un par.
///
/// Usa el algoritmo de Welford para la varianza, que es numéricamente estable con muchas
/// observaciones y no necesita guardar la serie entera.
///
/// # Ejemplo
///
/// ```
/// use mesh_router::bayesian_peer::BayesianPeerEstimator;
///
/// let mut estimador = BayesianPeerEstimator::new();
/// assert_eq!(estimador.posterior().n, 0);
/// assert!(estimador.posterior().confidence < 0.01);
///
/// for _ in 0..100 {
///     estimador.update(0.9);
/// }
/// let posterior = estimador.posterior();
/// assert!(posterior.confidence > 0.99);
/// assert!((posterior.mu - 0.9).abs() < 1e-9);
/// ```
#[derive(Debug, Clone, PartialEq)]
pub struct BayesianPeerEstimator {
    mu: f64,
    m2: f64,
    n: u64,
    efectivas: f64,
    kappa_previa: f64,
    sigma_previa: f64,
    tau: f64,
    decaimiento: f64,
}

impl Default for BayesianPeerEstimator {
    fn default() -> Self {
        Self::new()
    }
}

impl BayesianPeerEstimator {
    /// Crea un estimador sin observaciones, con las constantes por omisión.
    #[must_use]
    pub fn new() -> Self {
        Self::con_priores(KAPPA_PREVIA, SIGMA_PREVIA, TAU_CONFIANZA)
    }

    /// Crea un estimador que olvida: cada observación pesa `decaimiento` veces la anterior.
    ///
    /// `decaimiento = 1.0` desactiva el olvido y da el promedio exacto de la serie.
    ///
    /// # Panics
    ///
    /// No entra en pánico: un valor fuera de `(0, 1]` se sustituye por `1.0`.
    #[must_use]
    pub fn con_olvido(decaimiento: f64) -> Self {
        let mut estimador = Self::new();
        estimador.decaimiento =
            if decaimiento.is_finite() && decaimiento > 0.0 && decaimiento <= 1.0 {
                decaimiento
            } else {
                1.0
            };
        estimador
    }

    /// Crea un estimador con una previa explícita.
    ///
    /// Existe para que los tests puedan usar una previa trivial y comprobar la aritmética sin
    /// depender de las constantes del módulo, que pueden cambiar.
    ///
    /// # Panics
    ///
    /// No entra en pánico: los valores no finitos o no positivos se sustituyen por los de omisión
    /// para que un error de configuración no produzca `NaN` silenciosos en el enrutado.
    #[must_use]
    pub fn con_priores(kappa_previa: f64, sigma_previa: f64, tau: f64) -> Self {
        let kappa = if kappa_previa.is_finite() && kappa_previa > 0.0 {
            kappa_previa
        } else {
            KAPPA_PREVIA
        };
        let sigma = if sigma_previa.is_finite() && sigma_previa > 0.0 {
            sigma_previa
        } else {
            SIGMA_PREVIA
        };
        let tau = if tau.is_finite() && tau > 0.0 {
            tau
        } else {
            TAU_CONFIANZA
        };
        Self {
            mu: 0.0,
            m2: 0.0,
            n: 0,
            efectivas: 0.0,
            kappa_previa: kappa,
            sigma_previa: sigma,
            tau,
            decaimiento: 1.0,
        }
    }

    /// Anota una observación y actualiza media y varianza.
    ///
    /// Los valores no finitos se **ignoran** en vez de propagarse: una sola muestra `NaN` envenenaría
    /// la media para siempre y el par quedaría último en todas las rutas sin que nada lo explicara.
    ///
    /// Returns:
    /// La media posterior, que es lo que interesa a quien llama.
    pub fn update(&mut self, observacion: f64) -> f64 {
        if !observacion.is_finite() {
            return self.mu;
        }
        self.n = self.n.saturating_add(1);
        // Welford con olvido: con `decaimiento = 1.0` esto es el algoritmo clásico exacto; con
        // menos de uno, la historia se atenúa y la media sigue a la serie en vez de promediarla
        // entera. `efectivas` es el tamaño de muestra equivalente, y es lo que gobierna la
        // confianza: cien medidas de hace un mes no son cien medidas de ahora.
        self.efectivas = self.decaimiento.mul_add(self.efectivas, 1.0);
        let delta = observacion - self.mu;
        self.mu += delta / self.efectivas;
        self.m2 = self
            .decaimiento
            .mul_add(self.m2, delta * (observacion - self.mu));
        self.mu
    }

    /// Observaciones brutas acumuladas.
    #[must_use]
    pub const fn observaciones(&self) -> u64 {
        self.n
    }

    /// Observaciones efectivas: tamaño de muestra equivalente tras el olvido.
    #[must_use]
    pub const fn efectivas(&self) -> f64 {
        self.efectivas
    }

    /// Devuelve media, desviación y confianza.
    #[must_use]
    pub fn posterior(&self) -> Posterior {
        Posterior {
            mu: self.mu,
            sigma: self.sigma_encogida(),
            confidence: self.confianza(),
            n: self.n,
            efectivas: self.efectivas,
        }
    }

    /// Varianza encogida hacia la previa: `(KAPPA * var_previa + M2) / (KAPPA + n)`.
    fn sigma_encogida(&self) -> f64 {
        let var_previa = self.sigma_previa * self.sigma_previa;
        let var =
            self.kappa_previa.mul_add(var_previa, self.m2) / (self.kappa_previa + self.efectivas);
        var.max(0.0).sqrt()
    }

    /// Confianza en `[0, 1)`: `1 - exp(-n / tau)`.
    fn confianza(&self) -> f64 {
        1.0 - (-self.efectivas / self.tau).exp()
    }
}

/// Tabla de estimadores indexada por identificador de par.
///
/// # Por qué existe, si el estimador ya es un mapa de un solo elemento
///
/// Porque el enrutado necesita recorrer **todos** los pares a la vez y ordenarlos por una misma
/// `lambda`. Tener la tabla aquí evita que el router repita el recorrido y la política en cada
/// llamada.
#[derive(Debug, Clone, Default, PartialEq)]
pub struct BayesianPeerTable {
    estimadores: BTreeMap<String, BayesianPeerEstimator>,
    lambda: f64,
}

impl BayesianPeerTable {
    /// Crea una tabla vacía que ordena con [`LAMBDA_INCERTIDUMBRE`].
    #[must_use]
    pub fn new() -> Self {
        Self {
            estimadores: BTreeMap::new(),
            lambda: LAMBDA_INCERTIDUMBRE,
        }
    }

    /// Crea una tabla vacía con una `lambda` explícita.
    #[must_use]
    pub fn con_lambda(lambda: f64) -> Self {
        let lambda = if lambda.is_finite() && lambda >= 0.0 {
            lambda
        } else {
            LAMBDA_INCERTIDUMBRE
        };
        Self {
            estimadores: BTreeMap::new(),
            lambda,
        }
    }

    /// Anota una observación de un par.
    pub fn update(&mut self, peer: &str, observacion: f64) {
        self.estimadores
            .entry(peer.to_owned())
            .or_default()
            .update(observacion);
    }

    /// Posterior de un par, si se ha observado alguna vez.
    #[must_use]
    pub fn posterior(&self, peer: &str) -> Option<Posterior> {
        self.estimadores
            .get(peer)
            .map(BayesianPeerEstimator::posterior)
    }

    /// Número de pares con historial.
    #[must_use]
    pub fn len(&self) -> usize {
        self.estimadores.len()
    }

    /// `true` si no hay ningún par con historial.
    #[must_use]
    pub fn is_empty(&self) -> bool {
        self.estimadores.is_empty()
    }

    /// Ordena los pares de **mejor a peor** para una magnitud donde más es mejor (calidad).
    ///
    /// El criterio es `mu - lambda * sigma`, no `mu`: así un par con media alta pero poca confianza
    /// pierde frente a uno con la misma media y más observaciones. El desempate final es por
    /// identificador para que el resultado sea determinista.
    #[must_use]
    pub fn ordenados_por_calidad(&self) -> Vec<(String, f64)> {
        let mut filas: Vec<(String, f64)> = self
            .estimadores
            .iter()
            .map(|(peer, estimador)| (peer.clone(), estimador.posterior().lower_bound(self.lambda)))
            .collect();
        filas.sort_by(|a, b| b.1.total_cmp(&a.1).then_with(|| a.0.cmp(&b.0)));
        filas
    }

    /// Ordena los pares de **mejor a peor** para una magnitud donde menos es mejor (latencia).
    ///
    /// El criterio es `mu + lambda * sigma`: la incertidumbre empuja la estimación hacia arriba, no
    /// hacia abajo, porque equivocarse en la latencia de un par significa que tardará más.
    #[must_use]
    pub fn ordenados_por_latencia(&self) -> Vec<(String, f64)> {
        let mut filas: Vec<(String, f64)> = self
            .estimadores
            .iter()
            .map(|(peer, estimador)| (peer.clone(), estimador.posterior().upper_bound(self.lambda)))
            .collect();
        filas.sort_by(|a, b| a.1.total_cmp(&b.1).then_with(|| a.0.cmp(&b.0)));
        filas
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn sin_observaciones_la_confianza_es_baja() {
        let estimador = BayesianPeerEstimator::new();
        let posterior = estimador.posterior();
        assert_eq!(posterior.n, 0);
        assert!(posterior.confidence < 0.01, "{}", posterior.confidence);
        assert!((posterior.sigma - SIGMA_PREVIA).abs() < 1e-9);
    }

    #[test]
    fn una_observacion_da_confianza_baja() {
        // Es el criterio que el encargo pide y que `1 - exp(-n)` no cumplia: daba 0,632.
        let mut estimador = BayesianPeerEstimator::new();
        estimador.update(0.8);
        let posterior = estimador.posterior();
        assert!(posterior.confidence < 0.10, "{}", posterior.confidence);
        assert!(
            1.0 - (-1.0_f64).exp() > 0.6,
            "la formula literal del encargo da 0,632, no una confianza baja"
        );
    }

    #[test]
    fn cien_observaciones_dan_confianza_alta() {
        let mut estimador = BayesianPeerEstimator::new();
        for _ in 0..100 {
            estimador.update(0.8);
        }
        assert!(estimador.posterior().confidence > 0.99);
    }

    #[test]
    fn la_media_converge_al_valor_observado() {
        let mut estimador = BayesianPeerEstimator::new();
        for _ in 0..50 {
            estimador.update(0.75);
        }
        assert!((estimador.posterior().mu - 0.75).abs() < 1e-9);
    }

    #[test]
    fn con_mas_observaciones_la_sigma_baja() {
        let mut estimador = BayesianPeerEstimator::new();
        for _ in 0..5 {
            estimador.update(0.5);
        }
        let poca = estimador.posterior().sigma;
        for _ in 0..95 {
            estimador.update(0.5);
        }
        let mucha = estimador.posterior().sigma;
        assert!(mucha < poca, "{mucha} deberia ser menor que {poca}");
    }

    #[test]
    fn con_misma_media_gana_el_de_mas_confianza() {
        // El test que pide el ticket 8, comprobado sobre la tabla.
        let mut tabla = BayesianPeerTable::new();
        for _ in 0..2 {
            tabla.update("poco", 0.80);
        }
        for _ in 0..100 {
            tabla.update("mucho", 0.80);
        }
        let orden = tabla.ordenados_por_calidad();
        assert_eq!(orden[0].0, "mucho");
        assert!(orden[0].1 > orden[1].1);
    }

    #[test]
    fn en_latencia_la_incertidumbre_penaliza_hacia_arriba() {
        let mut tabla = BayesianPeerTable::new();
        for _ in 0..2 {
            tabla.update("poco", 10.0);
        }
        for _ in 0..100 {
            tabla.update("mucho", 10.0);
        }
        let orden = tabla.ordenados_por_latencia();
        assert_eq!(orden[0].0, "mucho");
        assert!(orden[0].1 < orden[1].1, "menos latencia es mejor");
    }

    #[test]
    fn una_observacion_no_finita_se_ignora() {
        let mut estimador = BayesianPeerEstimator::new();
        estimador.update(0.5);
        let antes = estimador.posterior();
        estimador.update(f64::NAN);
        estimador.update(f64::INFINITY);
        let despues = estimador.posterior();
        assert_eq!(antes, despues);
    }

    #[test]
    fn la_varianza_no_se_vuelve_negativa() {
        let mut estimador = BayesianPeerEstimator::new();
        for valor in [1.0, -1.0, 1.0, -1.0, 1.0, -1.0] {
            estimador.update(valor);
        }
        assert!(estimador.posterior().sigma >= 0.0);
        assert!(estimador.posterior().sigma.is_finite());
    }

    #[test]
    fn una_previa_invalida_cae_en_los_valores_por_omision() {
        let estimador = BayesianPeerEstimator::con_priores(f64::NAN, -1.0, 0.0);
        let posterior = estimador.posterior();
        assert!((posterior.sigma - SIGMA_PREVIA).abs() < 1e-9);
        assert_eq!(posterior.n, 0);
    }

    #[test]
    fn la_exponencial_satura_antes_que_la_racional() {
        // Justifica la eleccion que documenta el modulo.
        let k = TAU_CONFIANZA;
        let exponencial = |n: f64| 1.0 - (-n / k).exp();
        let racional = |n: f64| n / (n + k);
        assert!(exponencial(60.0) > 0.95);
        assert!(racional(60.0) < 0.80);
        assert!(exponencial(60.0) > racional(60.0));
    }

    #[test]
    fn el_orden_es_determinista_ante_empates() {
        let mut tabla = BayesianPeerTable::new();
        tabla.update("zeta", 0.5);
        tabla.update("alfa", 0.5);
        let orden = tabla.ordenados_por_calidad();
        assert_eq!(orden[0].0, "alfa");
        assert_eq!(orden[1].0, "zeta");
    }

    #[test]
    fn una_tabla_vacia_no_entra_en_panico() {
        let tabla = BayesianPeerTable::new();
        assert!(tabla.is_empty());
        assert_eq!(tabla.len(), 0);
        assert_eq!(tabla.ordenados_por_calidad().len(), 0);
        assert_eq!(tabla.ordenados_por_latencia().len(), 0);
        assert!(tabla.posterior("nadie").is_none());
    }

    #[test]
    fn sin_olvido_la_confianza_crece_con_cada_observacion() {
        let mut estimador = BayesianPeerEstimator::new();
        for esperadas in 1..=10_u64 {
            estimador.update(0.5);
            assert!((estimador.efectivas() - esperadas as f64).abs() < 1e-9);
        }
    }

    #[test]
    fn con_olvido_las_efectivas_se_estabilizan() {
        // Con decaimiento `d`, el punto fijo de `ef = d*ef + 1` es `1/(1-d)`.
        let mut estimador = BayesianPeerEstimator::con_olvido(0.9);
        for _ in 0..500 {
            estimador.update(0.5);
        }
        assert!((estimador.efectivas() - 10.0).abs() < 1e-6);
        assert_eq!(estimador.observaciones(), 500);
    }

    #[test]
    fn con_olvido_la_media_sigue_a_la_serie() {
        // Sin olvido, 100 muestras malas y luego 100 buenas dejan la media en 0,5.
        // Con olvido, la media tiene que acercarse a las buenas.
        let sin_olvido = {
            let mut estimador = BayesianPeerEstimator::new();
            for _ in 0..100 {
                estimador.update(0.0);
            }
            for _ in 0..100 {
                estimador.update(1.0);
            }
            estimador.posterior().mu
        };
        let con_olvido = {
            let mut estimador = BayesianPeerEstimator::con_olvido(DECAIMIENTO_LENTO);
            for _ in 0..100 {
                estimador.update(0.0);
            }
            for _ in 0..100 {
                estimador.update(1.0);
            }
            estimador.posterior().mu
        };
        assert!((sin_olvido - 0.5).abs() < 1e-9, "{sin_olvido}");
        assert!(
            con_olvido > 0.7,
            "con olvido deberia acercarse a 1,0: {con_olvido}"
        );
    }

    #[test]
    fn un_decaimiento_fuera_de_rango_cae_en_sin_olvido() {
        for valor in [0.0, -1.0, 2.0, f64::NAN] {
            let mut estimador = BayesianPeerEstimator::con_olvido(valor);
            estimador.update(0.5);
            estimador.update(0.5);
            assert!((estimador.efectivas() - 2.0).abs() < 1e-9, "valor {valor}");
        }
    }

    #[test]
    fn una_lambda_invalida_cae_en_la_de_omision() {
        let tabla = BayesianPeerTable::con_lambda(f64::NAN);
        assert_eq!(tabla, BayesianPeerTable::new());
    }

    #[test]
    fn la_muestra_cae_dentro_de_tres_sigmas_casi_siempre() {
        // La propiedad que hace util a la muestra: es de `N(mu, sigma)` de verdad. Con 2000
        // muestras, mas del 99 % debe caer en `mu +- 3 sigma`. Si Box-Muller estuviera mal (un
        // signo, un `TAU` cambiado), la distribucion saldria sesgada y esto lo caza.
        let posterior = Posterior {
            mu: 0.6,
            sigma: 0.1,
            confidence: 0.9,
            n: 50,
            efectivas: 40.0,
        };
        let mut generador = GeneradorLineal::con_semilla(12345);
        let mut dentro = 0_u32;
        for _ in 0..2000 {
            let muestra = posterior.muestra(&mut generador);
            assert!(muestra.is_finite(), "muestra no finita: {muestra}");
            if (muestra - posterior.mu).abs() <= 3.0 * posterior.sigma {
                dentro += 1;
            }
        }
        assert!(
            dentro > 1980,
            "solo {dentro} de 2000 muestras dentro de 3 sigma; la distribucion no es la declarada"
        );
    }

    #[test]
    fn la_media_de_las_muestras_se_acerca_a_mu() {
        // El sesgo de Box-Muller, si lo hubiera, se veria aqui: con 5000 muestras la media debe
        // quedar a menos de un sigma/10 de `mu`.
        let posterior = Posterior {
            mu: 0.75,
            sigma: 0.05,
            confidence: 0.9,
            n: 50,
            efectivas: 40.0,
        };
        let mut generador = GeneradorLineal::con_semilla(99);
        let suma: f64 = (0..5000).map(|_| posterior.muestra(&mut generador)).sum();
        #[allow(clippy::cast_precision_loss)]
        let media = suma / 5000.0;
        assert!(
            (media - posterior.mu).abs() < posterior.sigma / 10.0,
            "media de las muestras {media}, esperada cerca de {}",
            posterior.mu
        );
    }

    #[test]
    fn con_sigma_cero_la_muestra_es_la_media() {
        // Un par con una sola observacion no tiene dispersion: muestrear no puede inventar
        // variacion, o el explorador elegiria al azar sobre datos que no la sostienen.
        let posterior = Posterior {
            mu: 0.42,
            sigma: 0.0,
            confidence: 0.1,
            n: 1,
            efectivas: 1.0,
        };
        let mut generador = GeneradorLineal::con_semilla(7);
        for _ in 0..100 {
            assert!((posterior.muestra(&mut generador) - 0.42).abs() < 1e-12);
        }
    }

    #[test]
    fn thompson_explora_donde_odar_no() {
        // La diferencia entre las dos reglas, medida en vez de afirmada. Dos pares con la MISMA
        // media: uno con poca dispersion y otro con mucha. `lower_bound` prefiere siempre al de
        // poca sigma (es el que ha demostrado mas), asi que nunca elige al incierto. Thompson
        // Sampling lo elige algunas veces, que es lo que se le pide.
        let seguro = Posterior {
            mu: 0.60,
            sigma: 0.01,
            confidence: 0.99,
            n: 200,
            efectivas: 200.0,
        };
        let incierto = Posterior {
            mu: 0.60,
            sigma: 0.20,
            confidence: 0.10,
            n: 1,
            efectivas: 1.0,
        };

        // ODAR: el seguro gana siempre, porque su cota inferior es mas alta.
        assert!(seguro.lower_bound(1.0) > incierto.lower_bound(1.0));

        let mut generador = GeneradorLineal::con_semilla(2024);
        let mut gana_el_incierto = 0_u32;
        for _ in 0..1000 {
            if incierto.muestra(&mut generador) > seguro.muestra(&mut generador) {
                gana_el_incierto += 1;
            }
        }
        assert!(
            gana_el_incierto > 50,
            "Thompson solo eligio al incierto {gana_el_incierto} de 1000 veces: no esta explorando"
        );
    }
}
