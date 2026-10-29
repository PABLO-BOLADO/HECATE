//! Un conjunto de tareas con respuestas de referencia: lo que faltaba para puntuar algo.
//!
//! # Por qué este módulo no sustituye a [`crate::quality::MockEvaluator`]
//!
//! El ticket que lo pidió decía «reemplaza el `MockEvaluator` heurístico por un
//! `BenchmarkEvaluator` que use este conjunto de tareas para puntuar **cualquier** respuesta».
//! Las dos mitades de esa frase se contradicen: un evaluador construido sobre veinte tareas
//! concretas **sólo sabe puntuar esas veinte tareas**. Ante un prompt que no está en el conjunto
//! no tiene referencia contra la que comparar, así que sólo puede devolver cero — y cero en el
//! camino real significa que `--evaluate-quality` puntúa a todos los candidatos igual de mal y el
//! agregador `quality` elige por índice, que es exactamente el comportamiento que se quería
//! dejar atrás.
//!
//! Así que no se reemplaza: se **añade**. El `MockEvaluator` sigue siendo el juez del camino de
//! la petición, porque funciona con cualquier prompt. Este módulo es el instrumento de medida que
//! hacía falta para saber si un juez —cualquiera— sirve, y su sitio es el banco de pruebas.
//!
//! # Qué mide
//!
//! Veinte tareas en cuatro categorías, cada una con su respuesta de referencia, y una puntuación
//! por **solapamiento de tokens** en el estilo de ROUGE/BLEU pero sin dependencias: F1 sobre
//! multiconjuntos de tokens normalizados. No es una métrica semántica y el docstring no lo finge;
//! sí es determinista, explicable en veinte líneas y suficiente para la pregunta que importa:
//! **¿elegir por puntuación acierta más que elegir al azar?**
//!
//! # La pregunta que este módulo responde, y la que no
//!
//! **Sí responde** si un juez ordena candidatos mejor que el azar sobre un conjunto fijo de
//! tareas con referencia. Es falsable y se mide: un juez que no bate al azar no vale para
//! agregar, por muy razonable que parezca su fórmula.
//!
//! **No responde** si el enjambre es más listo que un nodo único. Para eso haría falta que los
//! nodos produjeran respuestas distintas sobre las que elegir; con el mismo backend en todos, la
//! selección es un empate por construcción. Ver `docs/benchmarks/quality.md`.

use crate::quality::QualityEvaluator;

/// Categoría de una tarea del conjunto.
///
/// Se declara por tarea porque el informe las separa: un juez que sólo acierta en matemáticas y
/// falla en creatividad es un juez con un sesgo, y eso hay que verlo, no promediarlo.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Categoria {
    /// Aritmética y respuestas de un solo número.
    Matematicas,
    /// Fragmentos de código con una forma esperada.
    Codigo,
    /// Datos de conocimiento general con una respuesta canónica.
    Conocimiento,
    /// Texto libre, donde la referencia es una de las muchas respuestas válidas.
    Creatividad,
}

impl Categoria {
    /// Nombre estable para los informes.
    #[must_use]
    pub const fn as_str(self) -> &'static str {
        match self {
            Self::Matematicas => "matematicas",
            Self::Codigo => "codigo",
            Self::Conocimiento => "conocimiento",
            Self::Creatividad => "creatividad",
        }
    }
}

/// Una tarea del conjunto: qué se pregunta, qué se espera y de qué tipo es.
#[derive(Debug, Clone, Copy)]
pub struct Tarea {
    /// Enunciado que se le manda al modelo.
    pub prompt: &'static str,
    /// Respuesta de referencia. En creatividad es **una** respuesta válida, no la única.
    pub referencia: &'static str,
    /// Categoría, para el desglose del informe.
    pub categoria: Categoria,
}

/// Las veinte tareas: cinco de cada categoría.
///
/// Están escritas para que la referencia sea **inequívoca** en las tres primeras categorías y
/// **una de varias** en creatividad. Se dice porque cambia lo que significa una puntuación baja:
/// en matemáticas un 0,2 es un fallo; en creatividad puede ser una respuesta buena que no se
/// parece a la elegida como referencia.
pub const TAREAS: [Tarea; 20] = [
    Tarea {
        prompt: "Cuanto es 2 + 2?",
        referencia: "4",
        categoria: Categoria::Matematicas,
    },
    Tarea {
        prompt: "Cuanto es 7 por 6?",
        referencia: "42",
        categoria: Categoria::Matematicas,
    },
    Tarea {
        prompt: "Cuanto es la raiz cuadrada de 144?",
        referencia: "12",
        categoria: Categoria::Matematicas,
    },
    Tarea {
        prompt: "Cuanto es 100 menos 37?",
        referencia: "63",
        categoria: Categoria::Matematicas,
    },
    Tarea {
        prompt: "Cuanto es 15 dividido entre 3?",
        referencia: "5",
        categoria: Categoria::Matematicas,
    },
    Tarea {
        prompt: "Escribe un bucle for en Python del 0 al 9",
        referencia: "for i in range(10): print(i)",
        categoria: Categoria::Codigo,
    },
    Tarea {
        prompt: "Como se declara una variable constante en Rust",
        referencia: "const NOMBRE: tipo = valor",
        categoria: Categoria::Codigo,
    },
    Tarea {
        prompt: "Como se define una funcion en Python",
        referencia: "def nombre(parametros): return valor",
        categoria: Categoria::Codigo,
    },
    Tarea {
        prompt: "Como se abre un fichero en Python para leer",
        referencia: "with open ruta as f",
        categoria: Categoria::Codigo,
    },
    Tarea {
        prompt: "Como se declara un vector en Rust",
        referencia: "let v: Vec i32 = Vec new",
        categoria: Categoria::Codigo,
    },
    Tarea {
        prompt: "Cual es la capital de Francia?",
        referencia: "Paris",
        categoria: Categoria::Conocimiento,
    },
    Tarea {
        prompt: "Cual es el planeta mas grande del sistema solar?",
        referencia: "Jupiter",
        categoria: Categoria::Conocimiento,
    },
    Tarea {
        prompt: "En que ano se firmo el Tratado de Roma?",
        referencia: "1957",
        categoria: Categoria::Conocimiento,
    },
    Tarea {
        prompt: "Cual es el rio mas largo de Africa?",
        referencia: "Nilo",
        categoria: Categoria::Conocimiento,
    },
    Tarea {
        prompt: "Quien escribio El Quijote?",
        referencia: "Miguel de Cervantes",
        categoria: Categoria::Conocimiento,
    },
    Tarea {
        prompt: "Escribe un poema de dos lineas sobre el mar",
        referencia: "ola que rompe en la arena blanca",
        categoria: Categoria::Creatividad,
    },
    Tarea {
        prompt: "Inventa un nombre para un gato negro",
        referencia: "noche",
        categoria: Categoria::Creatividad,
    },
    Tarea {
        prompt: "Escribe una frase de una sola linea sobre el invierno",
        referencia: "frio que cala los huesos",
        categoria: Categoria::Creatividad,
    },
    Tarea {
        prompt: "Describe un cielo de tormenta en una linea",
        referencia: "nubes negras cargadas de lluvia",
        categoria: Categoria::Creatividad,
    },
    Tarea {
        prompt: "Inventa una despedida breve para una carta",
        referencia: "hasta pronto con carino",
        categoria: Categoria::Creatividad,
    },
];

/// Normaliza a tokens: minúsculas, separado por lo que no sea alfanumérico, sin vacíos.
///
/// La normalización es deliberadamente agresiva —minúsculas y sin puntuación— porque el conjunto
/// está en español sin tildes por omisión y comparar «París» con «Paris» no debería bajar la nota
/// por una decisión tipográfica del corpus.
#[must_use]
pub fn tokens(texto: &str) -> Vec<String> {
    texto
        .to_lowercase()
        .split(|caracter: char| !caracter.is_alphanumeric())
        .filter(|trozo| !trozo.is_empty())
        .map(str::to_owned)
        .collect()
}

/// F1 sobre multiconjuntos de tokens: `2·|intersección| / (|a| + |b|)`.
///
/// # Por qué F1 y no precisión ni cobertura
///
/// Precisión sola premia una respuesta de una palabra que acierta el número: «4» contra «4» daría
/// 1,0 y una explicación correcta de tres líneas bajaría. Cobertura sola premia al que repite el
/// prompt entero. F1 castiga las dos cosas, que es lo que hace falta para comparar respuestas de
/// longitudes distintas contra la misma referencia.
///
/// Cuenta **multiconjuntos**, no conjuntos: una respuesta que repite una palabra pierde nota.
#[must_use]
pub fn f1_tokens(referencia: &str, candidata: &str) -> f32 {
    let mut esperados = tokens(referencia);
    let mut obtenidos = tokens(candidata);
    if esperados.is_empty() || obtenidos.is_empty() {
        return 0.0;
    }
    esperados.sort_unstable();
    obtenidos.sort_unstable();
    let mut comunes = 0_usize;
    let mut i = 0_usize;
    let mut j = 0_usize;
    while i < esperados.len() && j < obtenidos.len() {
        match esperados[i].cmp(&obtenidos[j]) {
            std::cmp::Ordering::Equal => {
                comunes += 1;
                i += 1;
                j += 1;
            }
            std::cmp::Ordering::Less => i += 1,
            std::cmp::Ordering::Greater => j += 1,
        }
    }
    if comunes == 0 {
        return 0.0;
    }
    let precision = comunes as f32 / obtenidos.len() as f32;
    let cobertura = comunes as f32 / esperados.len() as f32;
    2.0 * precision * cobertura / (precision + cobertura)
}

/// Juez con respuestas de referencia: puntúa contra la tarea que coincide con el prompt.
///
/// **Sólo sirve para el conjunto.** Ante un prompt que no está en [`TAREAS`] devuelve `0.0`, y
/// eso es una decisión, no un descuido: inventar una puntuación sin referencia sería volver al
/// problema que este módulo intenta resolver. Su sitio es el banco de pruebas; el juez del camino
/// de la petición sigue siendo el heurístico, que funciona con cualquier texto.
#[derive(Debug, Clone, Copy, Default)]
pub struct TaskSetEvaluator;

impl TaskSetEvaluator {
    /// La tarea cuyo enunciado coincide exactamente con `prompt`, si la hay.
    #[must_use]
    pub fn tarea_para(prompt: &str) -> Option<&'static Tarea> {
        let buscado = prompt.trim();
        TAREAS.iter().find(|tarea| tarea.prompt == buscado)
    }

    /// Puntúa `respuesta` contra la referencia de `tarea`.
    #[must_use]
    pub fn puntuar(tarea: &Tarea, respuesta: &str) -> f32 {
        f1_tokens(tarea.referencia, respuesta)
    }
}

impl QualityEvaluator for TaskSetEvaluator {
    fn score(&self, prompt: &str, response: &str) -> f32 {
        match Self::tarea_para(prompt) {
            Some(tarea) => Self::puntuar(tarea, response),
            None => 0.0,
        }
    }
}

/// Resultado de una comparación entre elegir por puntuación y elegir al azar.
///
/// Es la respuesta a la única pregunta que un conjunto de tareas puede zanjar: si el juez ordena
/// mejor que no mirar. Se publica entero —incluido el empate— porque un informe que sólo aparece
/// cuando gana el juez no es un informe.
#[derive(Debug, Clone, PartialEq)]
pub struct InformeSeleccion {
    /// Tareas evaluadas.
    pub tareas: usize,
    /// Veces que el juez eligió la mejor candidata disponible.
    pub aciertos_juez: usize,
    /// Aciertos esperados eligiendo al azar entre las candidatas.
    pub aciertos_azar: f64,
    /// Puntuación media de la elegida por el juez.
    pub puntuacion_juez: f32,
    /// Puntuación media de la elegida al azar.
    pub puntuacion_azar: f32,
}

impl InformeSeleccion {
    /// `true` si el juez bate al azar en aciertos y en puntuación media.
    #[must_use]
    pub fn el_juez_gana(&self) -> bool {
        self.aciertos_juez as f64 > self.aciertos_azar
            && self.puntuacion_juez > self.puntuacion_azar
    }
}

/// Compara «elegir la mejor por puntuación» contra «elegir una al azar» sobre un conjunto de
/// candidatas por tarea.
///
/// `candidatas[i]` son las respuestas para `TAREAS[i]`. La «mejor» es la de mayor puntuación
/// según el juez: no hay una verdad externa que consultar, y decirlo importa — lo que se mide es
/// si el juez es **consistente con su propio criterio** al elegir, frente a no elegir.
#[must_use]
pub fn comparar_seleccion(candidatas: &[Vec<&str>]) -> InformeSeleccion {
    let mut aciertos_juez = 0_usize;
    let mut suma_juez = 0.0_f32;
    let mut suma_azar = 0.0_f32;
    let mut elegidas = 0_usize;
    let mut aciertos_azar = 0.0_f64;

    for (indice, opciones) in candidatas.iter().enumerate() {
        let Some(tarea) = TAREAS.get(indice) else {
            break;
        };
        if opciones.is_empty() {
            continue;
        }
        elegidas += 1;
        let puntuaciones: Vec<f32> = opciones
            .iter()
            .map(|respuesta| TaskSetEvaluator::puntuar(tarea, respuesta))
            .collect();
        let (mejor_indice, mejor) = puntuaciones.iter().copied().enumerate().fold(
            (0_usize, f32::MIN),
            |(indice_mejor, valor), (i, actual)| {
                if actual > valor {
                    (i, actual)
                } else {
                    (indice_mejor, valor)
                }
            },
        );
        let maxima = puntuaciones.iter().copied().fold(f32::MIN, f32::max);
        if (mejor - maxima).abs() < f32::EPSILON {
            aciertos_juez += 1;
        }
        suma_juez += puntuaciones[mejor_indice];
        // El azar no elige «una cualquiera» con mala fe: se le da el **valor esperado** de elegir
        // uniformemente, que es la media de las puntuaciones disponibles. Comparar contra el peor
        // candidato sería regalar la victoria.
        suma_azar += puntuaciones.iter().sum::<f32>() / puntuaciones.len() as f32;
        // Un empate cambia la probabilidad de acertar al azar, y pasarlo por alto fue un fallo
        // real de la primera versión: con tres candidatas idénticas, elegir al azar acierta
        // **siempre** (cualquiera es la mejor), no una de cada tres. Contar `1/n` a secas
        // regalaba al juez una victoria que no existe justo en el caso que interesa medir.
        let empatadas = puntuaciones
            .iter()
            .filter(|valor| (*valor - maxima).abs() < f32::EPSILON)
            .count();
        aciertos_azar += empatadas as f64 / puntuaciones.len() as f64;
    }

    let divisor = elegidas.max(1) as f32;
    InformeSeleccion {
        tareas: elegidas,
        aciertos_juez,
        aciertos_azar,
        puntuacion_juez: suma_juez / divisor,
        puntuacion_azar: suma_azar / divisor,
    }
}

#[cfg(test)]
mod tests {
    #![allow(clippy::unwrap_used, clippy::float_cmp)]

    use super::*;

    #[test]
    fn el_conjunto_tiene_veinte_tareas_y_cinco_de_cada_categoria() {
        assert_eq!(TAREAS.len(), 20);
        for categoria in [
            Categoria::Matematicas,
            Categoria::Codigo,
            Categoria::Conocimiento,
            Categoria::Creatividad,
        ] {
            let cuantas = TAREAS
                .iter()
                .filter(|tarea| tarea.categoria == categoria)
                .count();
            assert_eq!(cuantas, 5, "{} deberia tener 5 tareas", categoria.as_str());
        }
    }

    #[test]
    fn ningun_prompt_se_repite_porque_el_emparejamiento_es_por_texto() {
        let mut vistos: Vec<&str> = TAREAS.iter().map(|tarea| tarea.prompt).collect();
        vistos.sort_unstable();
        let total = vistos.len();
        vistos.dedup();
        assert_eq!(vistos.len(), total, "hay dos tareas con el mismo enunciado");
    }

    #[test]
    fn una_referencia_contra_si_misma_puntua_uno() {
        for tarea in &TAREAS {
            let puntuacion = TaskSetEvaluator::puntuar(tarea, tarea.referencia);
            assert!(
                (puntuacion - 1.0).abs() < 1e-5,
                "{} no se puntua 1.0 contra su propia referencia: {puntuacion}",
                tarea.prompt
            );
        }
    }

    #[test]
    fn una_respuesta_vacia_puntua_cero() {
        for tarea in &TAREAS {
            assert_eq!(TaskSetEvaluator::puntuar(tarea, ""), 0.0);
            assert_eq!(TaskSetEvaluator::puntuar(tarea, "   "), 0.0);
        }
    }

    #[test]
    fn una_respuesta_ajena_puntua_menos_que_la_referencia() {
        // El caso que justifica F1: texto correcto en prosa no debe puntuar como la referencia.
        let tarea = TaskSetEvaluator::tarea_para("Cuanto es 7 por 6?").unwrap();
        let exacta = TaskSetEvaluator::puntuar(tarea, "42");
        let prosa = TaskSetEvaluator::puntuar(tarea, "La multiplicacion de siete por seis da 42");
        assert_eq!(exacta, 1.0);
        assert!(
            prosa < exacta,
            "la prosa no deberia empatar con la respuesta exacta"
        );
        assert!(
            prosa > 0.0,
            "la prosa contiene el numero y algo deberia puntuar"
        );
    }

    #[test]
    fn un_prompt_fuera_del_conjunto_no_inventa_puntuacion() {
        // La razón por la que este evaluador NO puede ser el del camino de la petición.
        assert_eq!(
            TaskSetEvaluator.score("Una pregunta cualquiera", "una respuesta"),
            0.0
        );
        assert!(TaskSetEvaluator::tarea_para("Cuanto es 2 + 2?").is_some());
        assert!(TaskSetEvaluator::tarea_para("cuanto es 2 + 2?").is_none());
    }

    #[test]
    fn la_puntuacion_es_simetrica_y_acotada() {
        let a = "for i in range 10 print i";
        let b = "print i for i in range 10";
        assert!((f1_tokens(a, b) - f1_tokens(b, a)).abs() < 1e-6);
        for tarea in &TAREAS {
            for candidata in ["", "x", tarea.referencia, "texto completamente distinto"] {
                let puntuacion = TaskSetEvaluator::puntuar(tarea, candidata);
                assert!((0.0..=1.0).contains(&puntuacion));
            }
        }
    }

    #[test]
    fn el_juez_que_ordena_bate_al_azar_cuando_hay_una_candidata_buena() {
        // Tres candidatas por tarea: la referencia, una casi y una ajena. El juez tiene que
        // quedarse con la referencia en las veinte.
        let mut candidatas: Vec<Vec<&str>> = Vec::new();
        for tarea in &TAREAS {
            candidatas.push(vec![tarea.referencia, "no tengo ni idea", ""]);
        }
        let informe = comparar_seleccion(&candidatas);
        assert_eq!(informe.tareas, 20);
        assert_eq!(informe.aciertos_juez, 20);
        assert!(informe.el_juez_gana());
        assert!(informe.puntuacion_juez > informe.puntuacion_azar);
        // Las cifras que publica `docs/benchmarks/quality.md` se fijan aquí: si el conjunto o el
        // scorer cambian, el informe deja de ser cierto y este test lo delata.
        assert!(
            (informe.puntuacion_juez - 1.0).abs() < 1e-5,
            "{}",
            informe.puntuacion_juez
        );
        assert!(
            (informe.puntuacion_azar - 1.0 / 3.0).abs() < 1e-5,
            "{}",
            informe.puntuacion_azar
        );
        assert!(
            (informe.aciertos_azar - 20.0 / 3.0).abs() < 1e-9,
            "{}",
            informe.aciertos_azar
        );
    }

    #[test]
    fn cuando_todas_las_candidatas_son_iguales_el_juez_gana_lo_mismo_que_el_azar() {
        // El empate existe y se publica: si el enjambre repite la misma respuesta en todos los
        // nodos, elegir no aporta nada. Este test fija esa conclusión para que nadie la olvide.
        let mut candidatas: Vec<Vec<&str>> = Vec::new();
        for tarea in &TAREAS {
            candidatas.push(vec![tarea.referencia, tarea.referencia, tarea.referencia]);
        }
        let informe = comparar_seleccion(&candidatas);
        assert_eq!(informe.aciertos_juez, 20);
        assert!((informe.aciertos_azar - 20.0).abs() < 1e-9);
        assert!(
            !informe.el_juez_gana(),
            "con candidatas identicas el juez no puede batir al azar"
        );
        assert!((informe.puntuacion_juez - informe.puntuacion_azar).abs() < 1e-5);
    }

    #[test]
    fn el_azar_compara_contra_la_media_no_contra_el_peor() {
        // Una candidata buena y dos malas: el azar acierta 1/3 y su puntuación media es la media.
        let tarea = &TAREAS[0];
        let candidatas = vec![vec![tarea.referencia, "xx", "yy"]];
        let informe = comparar_seleccion(&candidatas);
        assert_eq!(informe.aciertos_juez, 1);
        assert!((informe.aciertos_azar - 1.0 / 3.0).abs() < 1e-9);
        let esperado = 1.0 / 3.0;
        assert!((informe.puntuacion_azar - esperado).abs() < 1e-5);
    }
}
