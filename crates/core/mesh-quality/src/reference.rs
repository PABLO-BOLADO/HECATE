//! Juez con respuesta de referencia: puntúa por Jaccard contra la verdad del banco.
//!
//! # Qué problema resuelve
//!
//! El [`MockEvaluator`](crate::quality::MockEvaluator) puntúa por longitud y por cobertura de las
//! palabras del **enunciado**. Eso no mide si la respuesta es correcta: mide si es larga y si
//! repite el vocabulario de la pregunta. Una respuesta que dice «la capital de Francia es Lyon,
//! y la de Italia Roma, y la de España Madrid» repite el enunciado y saca más nota que «París».
//!
//! Este juez cambia la vara de medir: compara los tokens de la respuesta con los de una
//! **respuesta de referencia** escrita de antemano, y devuelve el índice de Jaccard entre ambos
//! conjuntos. Un `1.0` significa «todos los tokens de la referencia están en la respuesta y no
//! sobra ninguno»; `0.0`, «ni un token en común».
//!
//! # Por qué devuelve `Option` y no `f32`
//!
//! [`QualityEvaluator::score`](crate::quality::QualityEvaluator::score) devuelve `f32` porque el
//! camino de la petición necesita un número con el que ordenar, siempre. Pero un juez con
//! referencia **no puede puntuar lo que no tiene referencia**: si el prompt no está en el banco,
//! inventar un número sería exactamente el defecto que este juez viene a corregir. Por eso la
//! pregunta honesta —«¿tengo referencia para esto?»— se expresa en [`ReferenceEvaluator::puntuar`]
//! con un `Option<f32>`, y [`QualityEvaluator`] se implementa encima **delegando en un juez de
//! reserva** que se declara al construir. La diferencia entre ambos caminos está a la vista en los
//! tipos, no escondida en un `0.0` que parece una nota.
//!
//! # Solapamiento declarado con `TaskSetEvaluator`
//!
//! `benchmark_quality` ya trae un
//! [`TaskSetEvaluator`](crate::benchmark_quality::TaskSetEvaluator) que busca la tarea por su
//! enunciado y puntúa por Jaccard. **No se duplica la búsqueda** —se reutiliza
//! `TaskSetEvaluator::tarea_para`— pero **sí cambia la vara de medir**, y ese es justo el punto:
//!
//! | | `TaskSetEvaluator` | `ReferenceEvaluator` |
//! |---|---|---|
//! | Contra qué compara | `keywords`, una lista curada de 1–6 palabras | `referencia`, la frase completa |
//! | Prompt fuera del banco | `0.0` (una nota, indistinguible de un fallo) | `None` (un no-lo-sé) |
//! | Como `QualityEvaluator` | puntúa `0.0` | delega en el juez de reserva |
//! | Uso previsto | informes del banco | medir un agregador en caliente |
//!
//! La diferencia no es cosmética y es la razón de que el ticket 10 exista: comparar contra tres
//! palabras clave premia repetir esas tres palabras; comparar contra la referencia entera premia
//! decir lo mismo que la referencia. El agregador `quality` hereda la vara de su juez, así que
//! cambiar de juez puede cambiar el resultado, y hay que medirlo en vez de suponerlo.
//!
//! El `0.0` del `TaskSetEvaluator` es correcto **para lo suyo**: en un informe sobre las cien
//! tareas nadie pregunta fuera del banco, y un `0.0` ahí es una respuesta. En caliente, en cambio,
//! cualquier prompt del usuario cae fuera, y un `0.0` haría que el agregador eligiera candidatas
//! al azar creyendo que las está midiendo.

use std::collections::BTreeSet;

use crate::benchmark_quality::{Categoria, TaskSetEvaluator, tokens};
use crate::quality::{MockEvaluator, QualityEvaluator};

/// Juez que puntúa contra la respuesta de referencia del banco, con juez de reserva.
///
/// Construir con [`ReferenceEvaluator::new`] deja el
/// [`MockEvaluator`](crate::quality::MockEvaluator) de reserva, que es lo que quiere el camino de
/// la petición. Para medir «cuánto se nota el juez» —el experimento del ticket 10— se puede
/// cambiar la reserva con [`ReferenceEvaluator::con_reserva`].
///
/// No es `Clone` a propósito: los contadores son contadores, y clonar el juez para quedarse con la
/// copia que más interesa es la forma más fácil de publicar una cifra que no ocurrió.
#[derive(Debug, Default)]
pub struct ReferenceEvaluator {
    reserva: MockEvaluator,
    /// Cuántas veces no hubo referencia y hubo que delegar. Se publica para que el informe pueda
    /// decir qué parte de la nota vino del banco y qué parte del juez de reserva.
    sin_referencia: std::sync::atomic::AtomicU64,
    con_referencia: std::sync::atomic::AtomicU64,
}

impl ReferenceEvaluator {
    /// Juez con el `MockEvaluator` por omisión como reserva.
    #[must_use]
    pub fn new() -> Self {
        Self::default()
    }

    /// Juez con otra reserva.
    #[must_use]
    pub fn con_reserva(reserva: MockEvaluator) -> Self {
        Self {
            reserva,
            ..Self::default()
        }
    }

    /// La puntuación por Jaccard contra la referencia, o `None` si el prompt no está en el banco.
    ///
    /// No incrementa los contadores: es la consulta pura, la que usan los tests y los informes.
    ///
    /// # Creatividad
    ///
    /// En creatividad la `referencia` es **una** respuesta válida entre muchas, así que el Jaccard
    /// contra ella mediría «¿contestaste lo mismo que el banco?» y no «¿contestaste bien?». Para
    /// esas tareas se delega en [`TaskSetEvaluator::puntuar`], cuya regla —longitud condicionada a
    /// que aparezca algo de la referencia— está pensada exactamente para eso. La elección se
    /// declara aquí porque cambia lo que mide el número, y un número que cambia de significado sin
    /// avisar no vale para un informe.
    #[must_use]
    pub fn puntuar(&self, prompt: &str, response: &str) -> Option<f32> {
        let tarea = TaskSetEvaluator::tarea_para(prompt)?;
        // Las tres categorías que tienen una regla propia delegan en el juez del banco: si se
        // calcularan con Jaccard crudo, los dos jueces medirían cosas distintas sobre las mismas
        // tareas y la afirmación de que son la misma vara dejaría de ser cierta.
        if matches!(
            tarea.categoria,
            Categoria::Creatividad | Categoria::Depuracion | Categoria::UsoHerramientas
        ) {
            return Some(TaskSetEvaluator::puntuar(tarea, response));
        }
        Some(jaccard_con_referencia(tarea.referencia, response))
    }

    /// El mismo cálculo, pero dejando constancia de si hubo referencia.
    ///
    /// Es lo que llama [`QualityEvaluator::score`]. Se separa de [`Self::puntuar`] porque los
    /// contadores son estado mutable y una función `#[must_use]` que muta por detrás es una
    /// trampa para el siguiente que la lea.
    fn puntuar_contando(&self, prompt: &str, response: &str) -> Option<f32> {
        use std::sync::atomic::Ordering;
        let resultado = self.puntuar(prompt, response);
        if resultado.is_some() {
            self.con_referencia.fetch_add(1, Ordering::Relaxed);
        } else {
            self.sin_referencia.fetch_add(1, Ordering::Relaxed);
        }
        resultado
    }

    /// Puntuaciones que salieron del banco.
    #[must_use]
    pub fn con_referencia(&self) -> u64 {
        self.con_referencia
            .load(std::sync::atomic::Ordering::Relaxed)
    }

    /// Puntuaciones que hubo que delegar por no tener referencia.
    #[must_use]
    pub fn sin_referencia(&self) -> u64 {
        self.sin_referencia
            .load(std::sync::atomic::Ordering::Relaxed)
    }

    /// La referencia del banco para `prompt`, si la tarea está en él.
    ///
    /// # Por qué es `pub` y `puntuar` no basta
    ///
    /// Porque un juez que mide de otra forma —el de embeddings— necesita **la referencia**, no la nota
    /// que produciría el Jaccard. Devolverla aquí evita dos cosas: que cada juez busque la tarea por su
    /// cuenta y que la busque con otro criterio, que es como se acaba con dos «bancos» distintos.
    ///
    /// `None` cuando el prompt no está en el banco. No se devuelve una cadena vacía: «no hay
    /// referencia» y «la referencia es el texto vacío» son dos cosas, y una de ellas hace que todo
    /// puntúe cero sin decir por qué.
    #[must_use]
    pub fn referencia_de(prompt: &str) -> Option<&'static str> {
        TaskSetEvaluator::tarea_para(prompt).map(|tarea| tarea.referencia)
    }

    /// La reserva que se usará cuando no haya referencia.
    #[must_use]
    pub fn reserva(&self) -> &MockEvaluator {
        &self.reserva
    }

    /// La modalidad de puntuación de la tarea, para que el informe pueda separar creatividad del
    /// resto: en creatividad la referencia es **una** respuesta válida, no la única, y por eso
    /// allí no se mide Jaccard sino longitud condicionada a contenido.
    #[must_use]
    pub fn es_creativa(prompt: &str) -> Option<bool> {
        TaskSetEvaluator::tarea_para(prompt).map(|tarea| tarea.categoria == Categoria::Creatividad)
    }
}

impl QualityEvaluator for ReferenceEvaluator {
    fn score(&self, prompt: &str, response: &str) -> f32 {
        self.puntuar_contando(prompt, response)
            .unwrap_or_else(|| self.reserva.score(prompt, response))
    }
}

/// Índice de Jaccard entre los tokens de la referencia y los de la candidata: `|∩| / |∪|`.
///
/// # Por qué no se reutiliza `jaccard_keywords`
///
/// Porque allí la primera parte es una lista de palabras clave y aquí es una frase. La fórmula es
/// la misma, pero `jaccard_keywords` recibe `&[&str]` ya troceado y normalizado a mano; pasarle
/// `tokens(referencia)` desde fuera obligaría a cada llamante a acordarse de normalizar, y el que
/// se olvidara obtendría ceros silenciosos. Aquí la normalización es parte de la función.
///
/// La propiedad conocida del índice —castiga la verbosidad, porque divide por la unión— se hereda
/// y está documentada en [`jaccard_keywords`](crate::benchmark_quality::jaccard_keywords).
#[must_use]
pub fn jaccard_con_referencia(referencia: &str, candidata: &str) -> f32 {
    let esperados: BTreeSet<String> = tokens(referencia).into_iter().collect();
    let obtenidos: BTreeSet<String> = tokens(candidata).into_iter().collect();
    if esperados.is_empty() || obtenidos.is_empty() {
        return 0.0;
    }
    let comunes = esperados.intersection(&obtenidos).count();
    if comunes == 0 {
        return 0.0;
    }
    comunes as f32 / esperados.union(&obtenidos).count() as f32
}

#[cfg(test)]
mod pruebas {
    use super::*;
    use crate::benchmark_quality::TAREAS;

    /// Una tarea del banco, para no teclear el enunciado.
    fn primera() -> &'static crate::benchmark_quality::Tarea {
        &TAREAS[0]
    }

    #[test]
    fn fuera_del_banco_devuelve_none_y_no_un_cero_que_parece_una_nota() {
        let juez = ReferenceEvaluator::new();
        assert_eq!(
            juez.puntuar("¿cuánto es 2+2?", "4"),
            None,
            "un prompt fuera del banco no tiene referencia: None, no 0.0"
        );
    }

    #[test]
    fn el_prompt_del_banco_con_su_referencia_saca_uno_y_una_respuesta_ajena_saca_cero() {
        let juez = ReferenceEvaluator::new();
        let tarea = primera();
        if tarea.categoria == Categoria::Creatividad {
            // En creatividad la referencia es una respuesta válida, no la única: copiarla acierta
            // pero el cálculo no es Jaccard. Se cubre en su propia prueba.
            return;
        }
        let buena = juez
            .puntuar(tarea.prompt, tarea.referencia)
            .expect("el prompt del banco tiene referencia");
        assert!(
            (buena - 1.0).abs() < 1e-6,
            "la referencia contra sí misma es 1.0, salió {buena}"
        );
        let mala = juez
            .puntuar(tarea.prompt, "no tengo ni idea de lo que me preguntas")
            .expect("el prompt del banco tiene referencia");
        assert!(
            mala.abs() < 1e-6,
            "una respuesta sin un solo token en común es 0.0, salió {mala}"
        );
    }

    #[test]
    fn el_juez_de_reserva_entra_solo_cuando_no_hay_referencia_y_se_puede_contar() {
        let juez = ReferenceEvaluator::new();
        let tarea = primera();
        let _ = juez.score(
            "un prompt que no está en el banco",
            "una respuesta cualquiera",
        );
        let _ = juez.score(tarea.prompt, "otra respuesta cualquiera");
        assert_eq!(juez.sin_referencia(), 1, "el prompt ajeno delegó");
        assert_eq!(juez.con_referencia(), 1, "el prompt del banco no delegó");
    }

    #[test]
    fn la_consulta_pura_no_mueve_los_contadores() {
        let juez = ReferenceEvaluator::new();
        let _ = juez.puntuar(primera().prompt, "x");
        assert_eq!(juez.con_referencia(), 0);
        assert_eq!(juez.sin_referencia(), 0);
    }

    #[test]
    fn en_creatividad_la_referencia_no_es_la_unica_respuesta_y_se_avisa() {
        let creativa = TAREAS
            .iter()
            .find(|tarea| tarea.categoria == Categoria::Creatividad)
            .expect("el banco tiene creatividad");
        assert_eq!(ReferenceEvaluator::es_creativa(creativa.prompt), Some(true));
        assert_eq!(
            ReferenceEvaluator::es_creativa(primera().prompt),
            Some(primera().categoria == Categoria::Creatividad)
        );
        assert_eq!(ReferenceEvaluator::es_creativa("fuera del banco"), None);
    }

    /// El experimento del ticket 10 en pequeño: sobre el banco, los dos jueces **no** coinciden
    /// en el orden, y el de referencia es el que tiene una verdad contra la que comparar.
    #[test]
    fn sobre_el_banco_el_juez_de_referencia_y_el_de_longitud_no_ordenan_igual() {
        let mock = MockEvaluator::new();
        let referencia = ReferenceEvaluator::new();
        let mut discrepancias = 0_usize;
        let mut medidas = 0_usize;
        for tarea in TAREAS.iter().take(20) {
            if tarea.categoria == Categoria::Creatividad {
                continue;
            }
            // Una respuesta correcta y corta contra una respuesta larga y vacía.
            let correcta = mock.score(tarea.prompt, tarea.referencia);
            let relleno = mock.score(
                tarea.prompt,
                &format!("{} {}", tarea.prompt, "bla ".repeat(80)),
            );
            if relleno > correcta {
                discrepancias += 1;
            }
            let correcta_ref = referencia
                .puntuar(tarea.prompt, tarea.referencia)
                .expect("está en el banco");
            let relleno_ref = referencia
                .puntuar(
                    tarea.prompt,
                    &format!("{} {}", tarea.prompt, "bla ".repeat(80)),
                )
                .expect("está en el banco");
            assert!(
                correcta_ref >= relleno_ref,
                "{}: el juez de referencia prefiere el relleno ({correcta_ref} < {relleno_ref})",
                tarea.id
            );
            medidas += 1;
        }
        assert!(medidas > 0, "no se midió ninguna tarea");
        assert!(
            discrepancias > 0,
            "si el juez de longitud nunca prefiere el relleno, esta prueba no demuestra nada"
        );
    }
}
