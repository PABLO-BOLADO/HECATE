//! Métrica de calidad: el juez que faltaba para poder *elegir* en vez de adivinar.
//!
//! # El problema que resuelve
//!
//! Hasta la `v2.3.0` el enjambre sabía medir latencia, caudal, bytes y errores, y **no sabía
//! medir si una respuesta era mejor que otra**. Por eso `--skill-aggregate longest` elige por
//! longitud, que es una heurística comprobable pero no una medida de calidad: la respuesta más
//! larga puede ser la que se fue por las ramas. El ADR 0019 lo dice sin rodeos y este módulo
//! existe para dejar de tener esa excusa, no para fingir que ya está resuelta.
//!
//! # Qué es esto y qué **no** es
//!
//! **No es una métrica de calidad.** Es un juez *sustituible* con una implementación de
//! referencia que se puede auditar leyendo treinta líneas. Sirve para dos cosas concretas:
//!
//! 1. **Ejercitar la fontanería**: que el ingress tenga un punto donde puntuar, que el agregador
//!    pueda elegir por puntuación y que la respuesta declare el número. Sin eso, enchufar un juez
//!    de verdad más adelante volvería a exigir tocar el camino de la petición.
//! 2. **Fijar el contrato**: `score(prompt, response) -> f32` en `[0, 1]`, determinista y sin
//!    efectos. Cualquier evaluador futuro —un modelo juez, una comparación contra referencias—
//!    cabe detrás del mismo trait sin que el ingress se entere.
//!
//! Lo que el repositorio sigue sin tener es el **conjunto de tareas con respuestas de
//! referencia** que haría falta para afirmar que un evaluador mide calidad de verdad. Está en
//! [`docs/targets.md`](../../../../docs/targets.md) §2.3, y hasta que exista, cualquier número
//! que salga de aquí es una señal para ordenar candidatos, no un veredicto.
//!
//! # Por qué el trait no es `async`
//!
//! Un juez de verdad puede necesitar una llamada a otro modelo, y entonces esto tendrá que ser
//! `async`. Se deja síncrono a propósito: el `MockEvaluator` es puro y hacerlo `async` obligaría
//! a `Box::pin` en el camino caliente de cada respuesta para no ganar nada. Cuando llegue el juez
//! que necesite red, el cambio será del trait y no de quien lo llama, porque el ingress lo tiene
//! detrás de un `Arc<dyn …>`.

/// Puntuación de una respuesta frente al prompt que la provocó.
///
/// El contrato es estrecho a propósito:
///
/// - el resultado está en `[0, 1]`, donde `0` es «inútil» y `1` es «lo mejor que este juez sabe
///   distinguir»;
/// - es **determinista**: la misma pareja `(prompt, response)` da siempre el mismo número, porque
///   un agregador que cambia de opinión entre ejecuciones idénticas no se puede probar;
/// - no hace E/S ni bloquea.
///
/// Las puntuaciones **sólo se comparan dentro del mismo prompt**. Dos respuestas a preguntas
/// distintas con puntuación 0,8 no son igual de buenas: el número ordena candidatos, no mide
/// bondad absoluta.
///
/// **Regla 1 del ADR 0040: cero stubs.** Toda implementación de este trait puntúa de verdad. En la
/// `v3.6.0` se publicó un `check_metrics.py` que daba verde sin comparar nada —dos fuentes que se
/// copiaban la una a la otra— y la release llevó cifras que no verificaban. Una implementación de
/// este trait que devuelva una constante sería exactamente ese defecto con otro nombre.
#[doc(alias = "regla_1_cero_stubs")]
pub trait QualityEvaluator: Send + Sync + std::fmt::Debug {
    /// Puntúa `response` como contestación a `prompt`.
    fn score(&self, prompt: &str, response: &str) -> f32;

    /// What this judge can say about **which judge is really scoring**, for an operator.
    ///
    /// `None` for a judge that is always itself. A judge that can fall back to another one
    /// —the embedding client falls back to Jaccard when its sidecar is absent— returns its state
    /// and its counters, so that the node can publish them: two nodes that score the same answer
    /// with different judges must be told apart by something an operator can read.
    ///
    /// It must not start anything and must not block: it is called from `/health`.
    fn informe(&self) -> Option<InformeDelJuez> {
        None
    }
}

/// The state of a judge that can fall back, as [`QualityEvaluator::informe`] reports it.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct InformeDelJuez {
    /// Stable name of the judge the node was configured with.
    pub juez: &'static str,
    /// Stable label of its state. For the embedding judge: `sin_intentar`, `disponible`,
    /// `no_arranco` or `caido`.
    pub estado: &'static str,
    /// Scores given by the configured judge.
    pub servidas: u64,
    /// Scores that fell back to the reserve judge.
    pub caidas: u64,
}

/// Cuánto pesa la longitud en la puntuación del [`MockEvaluator`].
const LENGTH_WEIGHT: f32 = 0.55;

/// Cuánto pesa la cobertura de palabras del prompt.
const KEYWORD_WEIGHT: f32 = 0.45;

/// A partir de esta longitud, alargar más no sube la nota.
///
/// Sin saturación, la puntuación se podría inflar repitiendo la misma frase: el juez premiaría
/// la verbosidad y no la respuesta. 240 caracteres es más o menos un párrafo corto, que es donde
/// una contestación deja de ser un telegrama.
const LENGTH_SATURATION_CHARS: usize = 240;

/// Longitud mínima para que una palabra del prompt cuente como «significativa».
///
/// Por debajo de cuatro caracteres dominan los artículos y las preposiciones, y entonces la
/// cobertura mediría el idioma y no el contenido.
const MIN_KEYWORD_CHARS: usize = 4;

/// Evaluador de referencia: premia longitud hasta un tope y cobertura de las palabras del prompt.
///
/// # Cómo puntúa
///
/// ```text
/// puntuación = 0.55 · longitud + 0.45 · cobertura
/// ```
///
/// - **longitud**: `min(caracteres, 240) / 240`. Satura, así que repetir texto no sube la nota.
/// - **cobertura**: proporción de palabras significativas del prompt (cuatro caracteres o más)
///   que aparecen en la respuesta, **sin distinguir mayúsculas**.
/// - Si el prompt no tiene ninguna palabra significativa —«¿y si?», por ejemplo—, la cobertura no
///   se puede calcular y la longitud pasa a valer el total. Inventar un cero ahí penalizaría al
///   candidato por una decisión del prompt, no por su respuesta.
/// - Una respuesta vacía vale `0.0` sin más cuentas. Es la penalización del ticket y también el
///   único caso en el que el juez puede estar seguro sin mirar el prompt.
///
/// # Por qué estos pesos y no otros
///
/// Están elegidos para que el caso del ticket salga sin discusión y para que ninguno de los dos
/// componentes pueda ganar solo: una respuesta que repite el prompt entero pero no dice nada
/// saca como mucho 0,45; una respuesta larguísima que ignora la pregunta, como mucho 0,55. Elegir
/// el ganador con un solo criterio es exactamente lo que el `longest` hacía y lo que se quiere
/// dejar atrás.
///
/// **No están medidos contra nada.** No hay conjunto de tareas con respuestas de referencia, así
/// que no se puede afirmar que 0,55/0,45 ordene mejor que 0,5/0,5. Se dice aquí para que nadie
/// cite estos números como si fueran un resultado.
///
/// # Este evaluador mide plausibilidad, no corrección
///
/// El ADR 0033 midió lo que produce esta fórmula: un loro que repite el enunciado gana a la
/// respuesta correcta **en las 140 tareas del banco**, y `R² = 0,9076` de la nota lo explica sólo
/// la longitud. Eso no es un defecto de implementación, y tratarlo como tal llevó tres releases a
/// la conclusión equivocada.
///
/// **Este evaluador existe porque es el único que corre sin una referencia.** No es un juez peor
/// que los demás: es un juez de **otro tipo**. `ReferenceEvaluator` y el `EmbeddingJudge` de
/// `python/hecate/runtime/` necesitan la respuesta de referencia para puntuar, y en producción no
/// la hay — el prompt de un usuario no está en ningún banco. Aquí no hay con qué comparar, así que
/// se mide lo único que se puede medir sin referencia: si la respuesta **parece** plausible para el
/// enunciado.
///
/// Toda política que optimice contra este evaluador está optimizando **plausibilidad**, no
/// corrección. Eso es lo que el ADR 0035 mide como `%_margen_capturado = 0,0 %`: la política
/// persigue un margen que el juez define sin comparar la respuesta con nada.
///
/// **No es un bug arreglable.** Cambiar los pesos no lo arregla; sustituirlo por otro juez tampoco,
/// porque los otros no pueden ejecutarse sin referencia (ADR 0034). La solución es que la política
/// **acepte la referencia cuando exista**, y que declare baja confianza cuando no. Mientras eso no
/// exista, este es el juez que hay, y decir que es «el juez malo» confunde el síntoma con la causa.
#[doc(alias = "juez_sin_referencia")]
#[derive(Debug, Clone, Copy)]
pub struct MockEvaluator {
    saturations_chars: usize,
}

impl Default for MockEvaluator {
    fn default() -> Self {
        Self {
            saturations_chars: LENGTH_SATURATION_CHARS,
        }
    }
}

impl MockEvaluator {
    /// Crea un evaluador con su tope de longitud por omisión.
    #[must_use]
    pub fn new() -> Self {
        Self::default()
    }

    /// Crea un evaluador con otro tope de longitud.
    ///
    /// # Por qué existe sólo para los tests
    ///
    /// Sirve para provocar la saturación sin escribir párrafos: con un tope de veinte caracteres
    /// se comprueba en dos líneas lo que con el tope real exigiría comparar 240 contra 2000. No lo
    /// usa el camino de producción, y en vez de silenciar el aviso de código muerto con un `allow`
    /// que taparía también un uso futuro real, el constructor se compila sólo bajo `cfg(test)`:
    /// así, si alguien lo llamara desde producción, no compilaría y se enteraría.
    #[cfg(test)]
    #[must_use]
    pub fn with_saturation(saturations_chars: usize) -> Self {
        Self {
            saturations_chars: saturations_chars.max(1),
        }
    }
}

impl QualityEvaluator for MockEvaluator {
    fn score(&self, prompt: &str, response: &str) -> f32 {
        let texto = response.trim();
        if texto.is_empty() {
            return 0.0;
        }

        let longitud = texto.chars().count();
        let componente_longitud = (longitud as f32 / self.saturations_chars as f32).min(1.0);

        let palabras = palabras_significativas(prompt);
        if palabras.is_empty() {
            // Sin señal léxica en el prompt, la cobertura no se puede medir. Se da el total a la
            // longitud en vez de inventar un cero: el candidato no tiene la culpa de que la
            // pregunta no traiga palabras útiles.
            return componente_longitud.clamp(0.0, 1.0);
        }

        let minuscula = texto.to_lowercase();
        let cubiertas = palabras
            .iter()
            .filter(|palabra| minuscula.contains(palabra.as_str()))
            .count();
        let componente_cobertura = cubiertas as f32 / palabras.len() as f32;

        let total = LENGTH_WEIGHT * componente_longitud + KEYWORD_WEIGHT * componente_cobertura;
        total.clamp(0.0, 1.0)
    }
}

/// Palabras del prompt que cuentan para la cobertura: minúsculas, sin repetir, de cuatro o más
/// caracteres.
///
/// Se separa por todo lo que no sea alfanumérico, que cubre espacios, puntuación y saltos de
/// línea sin necesitar una tabla de signos.
fn palabras_significativas(prompt: &str) -> Vec<String> {
    let mut palabras: Vec<String> = prompt
        .split(|caracter: char| !caracter.is_alphanumeric())
        .map(str::to_lowercase)
        .filter(|palabra| palabra.chars().count() >= MIN_KEYWORD_CHARS)
        .collect();
    palabras.sort_unstable();
    palabras.dedup();
    palabras
}

#[cfg(test)]
mod tests {
    #![allow(clippy::float_cmp, clippy::unwrap_used, clippy::expect_used)]

    use super::*;

    #[test]
    fn una_respuesta_vacia_vale_cero() {
        let juez = MockEvaluator::new();
        assert_eq!(juez.score("¿qué es el enjambre?", ""), 0.0);
        assert_eq!(juez.score("¿qué es el enjambre?", "   \n\t "), 0.0);
    }

    #[test]
    fn una_respuesta_que_cubre_el_prompt_bate_a_una_que_lo_ignora() {
        // El caso del ticket, en pequeño: el prompt habla de `enjambre` y `nodos`, y sólo una de
        // las dos respuestas los nombra.
        let juez = MockEvaluator::new();
        let prompt = "explica el enjambre de nodos";
        let ignorante = juez.score(prompt, "No sé.");
        let atenta = juez.score(prompt, "El enjambre reparte el trabajo entre sus nodos.");
        assert!(
            atenta > ignorante,
            "cubrir el prompt tiene que puntuar más: {atenta} frente a {ignorante}"
        );
    }

    #[test]
    fn la_longitud_satura_y_no_se_puede_inflar_repitiendo() {
        // Un tope de 20 caracteres deja ver la saturación sin escribir párrafos.
        let juez = MockEvaluator::with_saturation(20);
        let justo = juez.score("hola", &"a".repeat(20));
        let enorme = juez.score("hola", &"a".repeat(2000));
        assert_eq!(
            justo, enorme,
            "pasado el tope, alargar no puede subir la nota: {justo} frente a {enorme}"
        );
    }

    #[test]
    fn sin_palabras_utiles_en_el_prompt_manda_la_longitud() {
        // «¿y si?» no tiene ninguna palabra de cuatro caracteres, así que la cobertura no se puede
        // medir. La puntuación tiene que seguir siendo la de la longitud, no un cero.
        let juez = MockEvaluator::with_saturation(10);
        let puntuacion = juez.score("¿y si?", "una respuesta de veinte");
        assert_eq!(
            puntuacion, 1.0,
            "diecinueve caracteres saturan un tope de diez"
        );
    }

    #[test]
    fn la_puntuacion_siempre_esta_en_el_rango() {
        let juez = MockEvaluator::new();
        let casos = [
            ("", ""),
            ("", "algo"),
            (
                "una pregunta larga con muchas palabras significativas",
                "no",
            ),
            (
                "una pregunta larga con muchas palabras significativas",
                &"palabra ".repeat(500),
            ),
        ];
        for (prompt, response) in casos {
            let puntuacion = juez.score(prompt, response);
            assert!(
                (0.0..=1.0).contains(&puntuacion),
                "fuera de rango con prompt {prompt:?}: {puntuacion}"
            );
            assert!(puntuacion.is_finite(), "la puntuación no puede ser NaN");
        }
    }

    #[test]
    fn el_mismo_par_da_siempre_el_mismo_numero() {
        // Un agregador que cambia de opinión entre ejecuciones idénticas no se puede probar.
        let juez = MockEvaluator::new();
        let prompt = "describe el protocolo de transporte";
        let respuesta = "El transporte escribe su longitud y verifica al par antes de reenviar.";
        let primera = juez.score(prompt, respuesta);
        for _ in 0..20 {
            assert_eq!(juez.score(prompt, respuesta), primera);
        }
    }

    #[test]
    fn la_cobertura_ignora_mayusculas_y_puntuacion() {
        let juez = MockEvaluator::new();
        let prompt = "Transporte, ENJAMBRE y telomerasa";
        // Las tres palabras aparecen, pero con otra caja y otra puntuación.
        let puntuacion = juez.score(prompt, "transporte enjambre telomerasa");
        // Con tope por omisión, 30 caracteres dan 30/240 de longitud; la cobertura es completa.
        let esperado = LENGTH_WEIGHT * (30.0 / 240.0) + KEYWORD_WEIGHT;
        assert!(
            (puntuacion - esperado).abs() < 1e-6,
            "cobertura completa esperada: {puntuacion} frente a {esperado}"
        );
    }

    #[test]
    fn las_palabras_repetidas_del_prompt_cuentan_una_vez() {
        let juez = MockEvaluator::new();
        let repetido = juez.score("nodos nodos nodos", "nodos");
        let simple = juez.score("nodos", "nodos");
        assert_eq!(
            repetido, simple,
            "repetir una palabra en el prompt no puede cambiar la cobertura"
        );
    }
}
