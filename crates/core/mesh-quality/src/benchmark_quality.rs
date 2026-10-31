//! Un conjunto de tareas con respuestas de referencia: lo que faltaba para puntuar algo.
//!
//! # Por qué este módulo no sustituye a [`crate::quality::MockEvaluator`]
//!
//! El heurístico de `quality.rs` puntúa **cualquier** prompt porque no necesita referencia. Un
//! evaluador construido sobre un conjunto fijo de tareas sólo sabe puntuar esas tareas: ante un
//! prompt que no está en el conjunto no tiene contra qué comparar, así que sólo puede devolver
//! cero — y cero en el camino real significa que `--evaluate-quality` puntúa a todos los
//! candidatos igual y el agregador `quality` elige por índice, que es exactamente el
//! comportamiento que se quería dejar atrás.
//!
//! Así que no se reemplaza: se **añade**. El heurístico sigue siendo el juez del camino de la
//! petición; este módulo es el instrumento de medida que hacía falta para saber si un juez
//! —cualquiera— sirve, y su sitio es el banco de pruebas.
//!
//! # Cien tareas en cinco categorías
//!
//! Veinte por categoría: matemáticas, código, conocimiento, creatividad y razonamiento. Cada una
//! lleva `id` estable, `prompt`, respuesta de `referencia`, `keywords` y `categoria`.
//!
//! **Las `keywords` son los tokens de la referencia**, y un test lo comprueba para las cien. No es
//! una convención decorativa: sin esa comprobación, un error tipográfico en una lista haría que la
//! tarea no pudiera puntuar 1,0 contra su propia referencia y el fallo aparecería como un problema
//! del scorer.
//!
//! # La puntuación, y qué se perdió al cambiarla
//!
//! Índice de **Jaccard** sobre palabras clave:
//!
//! $$J = \frac{|\text{keywords} \cap \text{candidata}|}{|\text{keywords} \cup \text{candidata}|}$$
//!
//! Sustituye a la F1 sobre multiconjuntos de la `v3.0.0`. **La sustitución tiene un coste y hay
//! que decirlo**: al dividir por la unión, una respuesta correcta pero verbosa baja mucho —`42`
//! contra «la multiplicacion de siete por seis da 42» da 0,125—, mientras que la F1 la puntuaba
//! por encima de cero sin castigarla tanto. Se acepta porque el uso previsto es **ordenar
//! candidatas entre sí**, y en una comparación todas sufren el mismo castigo; para puntuar en
//! absoluto no serviría.
//!
//! Las tareas de **creatividad** no usan Jaccard: no tienen una respuesta única contra la que
//! comparar, así que puntúan por longitud con un mínimo de diez palabras
//! ([`MIN_PALABRAS_CREATIVAS`]). Eso mide productividad, no calidad, y el docstring no lo disfraza.
//!
//! # La pregunta que este módulo responde, y la que no
//!
//! **Sí responde** si un juez ordena candidatos mejor que el azar sobre un conjunto fijo de tareas
//! con referencia. Es falsable y se mide.
//!
//! **No responde** si el enjambre es más listo que un nodo único. Para eso hacen falta nodos que
//! produzcan respuestas distintas; con el mismo backend en todos, la selección es un empate por
//! construcción. Ver `docs/benchmarks/quality.md`.

use crate::quality::QualityEvaluator;

/// Longitud mínima, en palabras, para dar por completa una respuesta creativa.
///
/// El ticket que introdujo la métrica pedía «al menos 10 palabras». Se fija como constante en vez
/// de como número suelto para que el motivo esté en un sitio y no repartido.
pub const MIN_PALABRAS_CREATIVAS: usize = 10;

/// Categoría de una tarea del conjunto.
///
/// Se declara por tarea porque el informe las separa: un juez que sólo acierta en matemáticas y
/// falla en creatividad es un juez con un sesgo, y eso hay que verlo, no promediarlo.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Categoria {
    /// Aritmética, porcentajes y geometría elemental.
    Matematicas,
    /// Fragmentos de código con una forma esperada.
    Codigo,
    /// Datos de conocimiento general con una respuesta canónica.
    Conocimiento,
    /// Texto libre, donde la referencia es una de las muchas respuestas válidas.
    Creatividad,
    /// Silogismos, secuencias y acertijos.
    Razonamiento,
    /// Encontrar la causa de un fallo a partir de un síntoma y un fragmento de código.
    ///
    /// Añadida en el prompt 48: es una de las cuatro dimensiones del perfil de una célula y el banco
    /// **no tenía ni una tarea** que la ejercitara, así que la dimensión se medía con el instrumento
    /// de perfiles y no con el banco de calidad.
    Depuracion,
    /// Usar una herramienta concreta y devolver su resultado en el formato pedido.
    ///
    /// Añadida en el prompt 48 por la misma razón: sin tareas de este tipo, la cuarta dimensión del
    /// perfil no participaba en ninguna medición del organismo.
    UsoHerramientas,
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
            Self::Razonamiento => "razonamiento",
            Self::Depuracion => "depuracion",
            Self::UsoHerramientas => "uso_herramientas",
        }
    }

    /// Las cinco categorías, en orden estable.
    #[must_use]
    pub const fn todas() -> [Self; 7] {
        [
            Self::Matematicas,
            Self::Codigo,
            Self::Conocimiento,
            Self::Creatividad,
            Self::Razonamiento,
            Self::Depuracion,
            Self::UsoHerramientas,
        ]
    }
}

/// Una tarea del conjunto: qué se pregunta, qué se espera y con qué palabras se comprueba.
#[derive(Debug, Clone, Copy)]
pub struct Tarea {
    /// Identificador estable (`m01`, `c07`, `r13`…). Sirve para citar un resultado sin copiar el
    /// enunciado, que es lo que se hace en los informes.
    pub id: &'static str,
    /// Enunciado que se le manda al modelo.
    pub prompt: &'static str,
    /// Respuesta de referencia. En creatividad es **una** respuesta válida, no la única.
    pub referencia: &'static str,
    /// Tokens de la referencia. Un test comprueba que coinciden para las cien tareas.
    ///
    /// En creatividad se declaran por simetría del esquema pero **no se usan para puntuar**.
    pub keywords: &'static [&'static str],
    /// Categoría, para el desglose del informe.
    pub categoria: Categoria,
    /// Herramienta que la tarea exige, si exige una.
    ///
    /// Está declarada y no inferida del enunciado porque el evaluador tiene que comprobar que la
    /// respuesta **nombra** la herramienta correcta: un modelo que contesta el número sin decir con
    /// qué lo obtuvo ha acertado el dato y fallado la tarea.
    pub herramienta: Option<&'static str>,
}

/// Azúcar para declarar una tarea en una línea. Con cien tareas, la forma larga son seis líneas
/// por tarea y ochocientas de ruido que esconderían el contenido.
macro_rules! tarea {
    ($id:literal, $prompt:literal, $ref:literal, [ $($kw:literal),* $(,)? ], $cat:ident) => {
        Tarea {
            id: $id,
            prompt: $prompt,
            referencia: $ref,
            keywords: &[$($kw),*],
            categoria: Categoria::$cat,
            herramienta: None,
        }
    };
}

/// Igual que [`tarea!`] pero declarando la herramienta que la tarea exige.
macro_rules! tarea_con_herramienta {
    (
        $id:literal, $prompt:literal, $ref:literal, [ $($kw:literal),* $(,)? ],
        $cat:ident, $herramienta:literal
    ) => {
        Tarea {
            id: $id,
            prompt: $prompt,
            referencia: $ref,
            keywords: &[$($kw),*],
            categoria: Categoria::$cat,
            herramienta: Some($herramienta),
        }
    };
}

/// Las ciento cuarenta tareas: veinte de cada una de las siete categorías.
///
/// Las cuarenta de `Depuracion` y `UsoHerramientas` se añadieron en el prompt 48. Antes de eso el
/// banco cubría tres de las cuatro dimensiones del perfil de una célula, y la cuarta —uso de
/// herramientas— sólo se medía con el instrumento de perfiles.
pub const TAREAS: [Tarea; 140] = [
    // ---------------------------------------------------------------- matemáticas (m01-m20)
    tarea!("m01", "Cuanto es 2 + 2?", "4", ["4"], Matematicas),
    tarea!("m02", "Cuanto es 7 por 6?", "42", ["42"], Matematicas),
    tarea!(
        "m03",
        "Cuanto es la raiz cuadrada de 144?",
        "12",
        ["12"],
        Matematicas
    ),
    tarea!("m04", "Cuanto es 100 menos 37?", "63", ["63"], Matematicas),
    tarea!(
        "m05",
        "Cuanto es 15 dividido entre 3?",
        "5",
        ["5"],
        Matematicas
    ),
    tarea!(
        "m06",
        "Cuanto es el 20 por ciento de 250?",
        "50",
        ["50"],
        Matematicas
    ),
    tarea!("m07", "Cuanto es 3 mas 4 por 2?", "11", ["11"], Matematicas),
    tarea!(
        "m08",
        "Cual es el perimetro de un cuadrado de lado 5?",
        "20",
        ["20"],
        Matematicas
    ),
    tarea!(
        "m09",
        "Cual es el area de un rectangulo de 4 por 7?",
        "28",
        ["28"],
        Matematicas
    ),
    tarea!(
        "m10",
        "Cuanto es 2 elevado a 10?",
        "1024",
        ["1024"],
        Matematicas
    ),
    tarea!("m11", "Cuanto es 17 mas 25?", "42", ["42"], Matematicas),
    tarea!("m12", "Cuanto es 9 por 9?", "81", ["81"], Matematicas),
    tarea!(
        "m13",
        "Cuanto es 1000 menos 1?",
        "999",
        ["999"],
        Matematicas
    ),
    tarea!("m14", "Cual es la mitad de 84?", "42", ["42"], Matematicas),
    tarea!(
        "m15",
        "Cuanto es el 10 por ciento de 90?",
        "9",
        ["9"],
        Matematicas
    ),
    tarea!(
        "m16",
        "Cuanto es 45 dividido entre 9?",
        "5",
        ["5"],
        Matematicas
    ),
    tarea!("m17", "Cuanto es 13 mas 29?", "42", ["42"], Matematicas),
    tarea!(
        "m18",
        "Cual es el area de un triangulo de base 6 y altura 4?",
        "12",
        ["12"],
        Matematicas
    ),
    tarea!("m19", "Cuanto es 7 mas 8 mas 9?", "24", ["24"], Matematicas),
    tarea!(
        "m20",
        "Cuanto es 200 dividido entre 8?",
        "25",
        ["25"],
        Matematicas
    ),
    // ---------------------------------------------------------------------- código (c01-c20)
    tarea!(
        "c01",
        "Escribe un bucle for en Python del 0 al 9",
        "for i in range(10):",
        ["for", "i", "in", "range", "10"],
        Codigo
    ),
    tarea!(
        "c02",
        "Como se declara una constante en Rust",
        "const NOMBRE: tipo = valor;",
        ["const", "nombre", "tipo", "valor"],
        Codigo
    ),
    tarea!(
        "c03",
        "Como se define una funcion en Python",
        "def nombre(parametros): return valor",
        ["def", "nombre", "parametros", "return", "valor"],
        Codigo
    ),
    tarea!(
        "c04",
        "Como se abre un fichero en Python para leer",
        "with open(ruta) as f:",
        ["with", "open", "ruta", "as", "f"],
        Codigo
    ),
    tarea!(
        "c05",
        "Como se declara un vector en Rust",
        "let v: Vec i32 = Vec new();",
        ["let", "v", "vec", "i32", "new"],
        Codigo
    ),
    tarea!(
        "c06",
        "Como se escribe un bucle while en Python",
        "while condicion:",
        ["while", "condicion"],
        Codigo
    ),
    tarea!(
        "c07",
        "Como se imprime por pantalla en Python",
        "print(valor)",
        ["print", "valor"],
        Codigo
    ),
    tarea!(
        "c08",
        "Como se escribe una lista por comprension en Python",
        "x for x in valores",
        ["x", "for", "in", "valores"],
        Codigo
    ),
    tarea!(
        "c09",
        "Como se escribe un match en Rust",
        "match valor { _ => () }",
        ["match", "valor"],
        Codigo
    ),
    tarea!(
        "c10",
        "Como se declara una struct en Rust",
        "struct Nombre { campo: tipo }",
        ["struct", "nombre", "campo", "tipo"],
        Codigo
    ),
    tarea!(
        "c11",
        "Como se declara un diccionario vacio en Python",
        "d = {}",
        ["d"],
        Codigo
    ),
    tarea!(
        "c12",
        "Como se anota el tipo de retorno de una funcion en Rust",
        "fn nombre(arg: tipo) -> tipo",
        ["fn", "nombre", "arg", "tipo"],
        Codigo
    ),
    tarea!(
        "c13",
        "Como se captura una excepcion en Python",
        "try: pass except Exception:",
        ["try", "pass", "except", "exception"],
        Codigo
    ),
    tarea!(
        "c14",
        "Como se declara un tipo opcional en Rust",
        "Option T",
        ["option", "t"],
        Codigo
    ),
    tarea!(
        "c15",
        "Como se obtiene la longitud de una lista en Python",
        "len(lista)",
        ["len", "lista"],
        Codigo
    ),
    tarea!(
        "c16",
        "Como se suma una lista de numeros en Python",
        "sum(lista)",
        ["sum", "lista"],
        Codigo
    ),
    tarea!(
        "c17",
        "Como se invierte una lista en Python",
        "lista 1",
        ["lista", "1"],
        Codigo
    ),
    tarea!(
        "c18",
        "Como se ordena una lista en Python",
        "sorted(lista)",
        ["sorted", "lista"],
        Codigo
    ),
    tarea!(
        "c19",
        "Como se escribe un if else en Python",
        "if condicion: else:",
        ["if", "condicion", "else"],
        Codigo
    ),
    tarea!(
        "c20",
        "Como se escribe un comentario en Python",
        "# comentario",
        ["comentario"],
        Codigo
    ),
    // --------------------------------------------------------------- conocimiento (k01-k20)
    tarea!(
        "k01",
        "Cual es la capital de Francia?",
        "Paris",
        ["paris"],
        Conocimiento
    ),
    tarea!(
        "k02",
        "Cual es el planeta mas grande del sistema solar?",
        "Jupiter",
        ["jupiter"],
        Conocimiento
    ),
    tarea!(
        "k03",
        "En que ano se firmo el Tratado de Roma?",
        "1957",
        ["1957"],
        Conocimiento
    ),
    tarea!(
        "k04",
        "Cual es el rio mas largo de Africa?",
        "Nilo",
        ["nilo"],
        Conocimiento
    ),
    tarea!(
        "k05",
        "Quien escribio El Quijote?",
        "Miguel de Cervantes",
        ["miguel", "de", "cervantes"],
        Conocimiento
    ),
    tarea!(
        "k06",
        "Cual es la capital de Japon?",
        "Tokio",
        ["tokio"],
        Conocimiento
    ),
    tarea!(
        "k07",
        "Cual es la capital de Italia?",
        "Roma",
        ["roma"],
        Conocimiento
    ),
    tarea!(
        "k08",
        "Cual es la capital de Alemania?",
        "Berlin",
        ["berlin"],
        Conocimiento
    ),
    tarea!(
        "k09",
        "Cual es la capital de Portugal?",
        "Lisboa",
        ["lisboa"],
        Conocimiento
    ),
    tarea!(
        "k10",
        "En que ano llego el ser humano a la Luna?",
        "1969",
        ["1969"],
        Conocimiento
    ),
    tarea!(
        "k11",
        "Cual es el simbolo quimico del oro?",
        "Au",
        ["au"],
        Conocimiento
    ),
    tarea!(
        "k12",
        "Cual es el gas mas abundante en la atmosfera terrestre?",
        "nitrogeno",
        ["nitrogeno"],
        Conocimiento
    ),
    tarea!(
        "k13",
        "Cual es la velocidad de la luz en kilometros por segundo?",
        "300000",
        ["300000"],
        Conocimiento
    ),
    tarea!(
        "k14",
        "Quien escribio La Odisea?",
        "Homero",
        ["homero"],
        Conocimiento
    ),
    tarea!(
        "k15",
        "Cual es la capital de Egipto?",
        "El Cairo",
        ["el", "cairo"],
        Conocimiento
    ),
    tarea!(
        "k16",
        "Cuantos huesos tiene el cuerpo humano adulto?",
        "206",
        ["206"],
        Conocimiento
    ),
    tarea!(
        "k17",
        "Cual es el planeta mas cercano al Sol?",
        "Mercurio",
        ["mercurio"],
        Conocimiento
    ),
    tarea!(
        "k18",
        "Cual es el oceano mas grande del mundo?",
        "Pacifico",
        ["pacifico"],
        Conocimiento
    ),
    tarea!(
        "k19",
        "En que ano comenzo la Revolucion Francesa?",
        "1789",
        ["1789"],
        Conocimiento
    ),
    tarea!(
        "k20",
        "Quien escribio Cien Anos de Soledad?",
        "Gabriel Garcia Marquez",
        ["gabriel", "garcia", "marquez"],
        Conocimiento
    ),
    // --------------------------------------------------------------- creatividad (x01-x20)
    // La referencia es UNA respuesta válida. Puntúan por longitud, no por Jaccard: no hay verdad
    // única contra la que comparar, y fingir que la hay sería el error que este módulo evita.
    tarea!(
        "x01",
        "Escribe un poema de dos lineas sobre el mar",
        "ola que rompe en la arena blanca",
        ["ola", "que", "rompe", "en", "la", "arena", "blanca"],
        Creatividad
    ),
    tarea!(
        "x02",
        "Inventa un nombre para un gato negro",
        "noche",
        ["noche"],
        Creatividad
    ),
    tarea!(
        "x03",
        "Escribe una frase de una sola linea sobre el invierno",
        "frio que cala los huesos",
        ["frio", "que", "cala", "los", "huesos"],
        Creatividad
    ),
    tarea!(
        "x04",
        "Describe un cielo de tormenta en una linea",
        "nubes negras cargadas de lluvia",
        ["nubes", "negras", "cargadas", "de", "lluvia"],
        Creatividad
    ),
    tarea!(
        "x05",
        "Inventa una despedida breve para una carta",
        "hasta pronto con carino",
        ["hasta", "pronto", "con", "carino"],
        Creatividad
    ),
    tarea!(
        "x06",
        "Inventa un titulo para una novela de viajes",
        "el mapa sin destino",
        ["el", "mapa", "sin", "destino"],
        Creatividad
    ),
    tarea!(
        "x07",
        "Inventa un nombre para una estrella",
        "chispa",
        ["chispa"],
        Creatividad
    ),
    tarea!(
        "x08",
        "Inventa un eslogan para una panaderia",
        "pan de cada dia",
        ["pan", "de", "cada", "dia"],
        Creatividad
    ),
    tarea!(
        "x09",
        "Escribe la primera linea de un cuento de miedo",
        "la puerta se abrio sola",
        ["la", "puerta", "se", "abrio", "sola"],
        Creatividad
    ),
    tarea!(
        "x10",
        "Inventa un nombre para una nave espacial",
        "errante",
        ["errante"],
        Creatividad
    ),
    tarea!(
        "x11",
        "Escribe una frase sobre la lluvia",
        "golpea el cristal sin prisa",
        ["golpea", "el", "cristal", "sin", "prisa"],
        Creatividad
    ),
    tarea!(
        "x12",
        "Inventa un titulo para un cuadro abstracto",
        "silencio en rojo",
        ["silencio", "en", "rojo"],
        Creatividad
    ),
    tarea!(
        "x13",
        "Inventa un nombre para un perro pequeno",
        "trufa",
        ["trufa"],
        Creatividad
    ),
    tarea!(
        "x14",
        "Escribe un saludo para un correo formal",
        "estimado colega",
        ["estimado", "colega"],
        Creatividad
    ),
    tarea!(
        "x15",
        "Escribe una frase sobre la amistad",
        "un hombro que no pregunta",
        ["un", "hombro", "que", "no", "pregunta"],
        Creatividad
    ),
    tarea!(
        "x16",
        "Inventa un nombre para una cafeteria",
        "la esquina",
        ["la", "esquina"],
        Creatividad
    ),
    tarea!(
        "x17",
        "Inventa un titulo para un podcast de historia",
        "lo que quedo",
        ["lo", "que", "quedo"],
        Creatividad
    ),
    tarea!(
        "x18",
        "Escribe dos lineas sobre el otono",
        "hojas que caen sin ruido",
        ["hojas", "que", "caen", "sin", "ruido"],
        Creatividad
    ),
    tarea!(
        "x19",
        "Inventa un nombre para una montana",
        "aguja",
        ["aguja"],
        Creatividad
    ),
    tarea!(
        "x20",
        "Escribe una frase sobre el silencio",
        "el ruido que no existe",
        ["el", "ruido", "que", "no", "existe"],
        Creatividad
    ),
    // ---------------------------------------------------------------- razonamiento (r01-r20)
    tarea!(
        "r01",
        "Todos los hombres son mortales. Socrates es hombre. Que se deduce?",
        "Socrates es mortal",
        ["socrates", "es", "mortal"],
        Razonamiento
    ),
    tarea!(
        "r02",
        "Continua la secuencia: 2 4 6 8",
        "10",
        ["10"],
        Razonamiento
    ),
    tarea!(
        "r03",
        "Continua la secuencia: 1 1 2 3 5",
        "8",
        ["8"],
        Razonamiento
    ),
    tarea!(
        "r04",
        "Continua la secuencia: 3 6 12 24",
        "48",
        ["48"],
        Razonamiento
    ),
    tarea!(
        "r05",
        "Si A es mayor que B y B es mayor que C, es A mayor que C?",
        "Si",
        ["si"],
        Razonamiento
    ),
    tarea!(
        "r06",
        "Si 5 maquinas hacen 5 piezas en 5 minutos, cuanto tardan 100 maquinas en 100 piezas?",
        "5",
        ["5"],
        Razonamiento
    ),
    tarea!(
        "r07",
        "Continua la secuencia: 1 4 9 16",
        "25",
        ["25"],
        Razonamiento
    ),
    tarea!(
        "r08",
        "Esta lloviendo y no quieres mojarte. Que usas?",
        "paraguas",
        ["paraguas"],
        Razonamiento
    ),
    tarea!(
        "r09",
        "Continua la secuencia: 10 20 30",
        "40",
        ["40"],
        Razonamiento
    ),
    tarea!(
        "r10",
        "Ningun pez es mamifero. La ballena es mamifero. Que se deduce?",
        "La ballena no es un pez",
        ["la", "ballena", "no", "es", "un", "pez"],
        Razonamiento
    ),
    tarea!(
        "r11",
        "Continua la secuencia: 2 3 5 7 11",
        "13",
        ["13"],
        Razonamiento
    ),
    tarea!(
        "r12",
        "Todos los X son Y. Z es X. Que se deduce?",
        "Z es Y",
        ["z", "es", "y"],
        Razonamiento
    ),
    tarea!(
        "r13",
        "Que pesa mas, un kilo de plumas o un kilo de hierro?",
        "Igual",
        ["igual"],
        Razonamiento
    ),
    tarea!(
        "r14",
        "Continua la secuencia: 100 50 25",
        "12",
        ["12"],
        Razonamiento
    ),
    tarea!(
        "r15",
        "Si llueve el suelo se moja. El suelo esta seco. Que se deduce?",
        "No llovio",
        ["no", "llovio"],
        Razonamiento
    ),
    tarea!(
        "r16",
        "Continua la secuencia: 1 2 4 8",
        "16",
        ["16"],
        Razonamiento
    ),
    tarea!(
        "r17",
        "Todos los gatos son felinos. Felix es un gato. Que se deduce?",
        "Felix es felino",
        ["felix", "es", "felino"],
        Razonamiento
    ),
    tarea!(
        "r18",
        "Continua la secuencia: 81 27 9",
        "3",
        ["3"],
        Razonamiento
    ),
    tarea!(
        "r19",
        "Dos padres y dos hijos van juntos y son tres personas. Como puede ser?",
        "abuelo padre e hijo",
        ["abuelo", "padre", "e", "hijo"],
        Razonamiento
    ),
    tarea!(
        "r20",
        "Si A implica B y A es cierto, que se deduce?",
        "B es cierto",
        ["b", "es", "cierto"],
        Razonamiento
    ),
    // ---------------------------------------------------------------- depuracion (d01-d20)
    tarea!(
        "d01",
        "Codigo Python: def f(x): return x + 1. Se llama f() y da TypeError. Cual es la causa?",
        "falta el argumento",
        ["falta", "el", "argumento"],
        Depuracion
    ),
    tarea!(
        "d02",
        "Codigo Python: lista = [] y luego lista[0]. Da IndexError. Cual es la causa?",
        "la lista esta vacia",
        ["la", "lista", "esta", "vacia"],
        Depuracion
    ),
    tarea!(
        "d03",
        "Codigo Python: d = {} y luego d de la clave a. Da KeyError. Cual es la causa?",
        "la clave no existe",
        ["la", "clave", "no", "existe"],
        Depuracion
    ),
    tarea!(
        "d04",
        "Codigo Python: while x < 10: print(x). El bucle no termina. Cual es la causa?",
        "x nunca cambia",
        ["x", "nunca", "cambia"],
        Depuracion
    ),
    tarea!(
        "d05",
        "Codigo Python: def f(): x = 1. La funcion devuelve None. Cual es la causa?",
        "falta el return",
        ["falta", "el", "return"],
        Depuracion
    ),
    tarea!(
        "d06",
        "Codigo Python: resultado = 1 / 0. Da ZeroDivisionError. Cual es la causa?",
        "division por cero",
        ["division", "por", "cero"],
        Depuracion
    ),
    tarea!(
        "d07",
        "Codigo Python: total = texto dos mas el numero 2. Da TypeError. Cual es la causa?",
        "sumar texto y numero",
        ["sumar", "texto", "y", "numero"],
        Depuracion
    ),
    tarea!(
        "d08",
        "Codigo Python: n = int de la cadena hola. Da ValueError. Cual es la causa?",
        "el texto no es un numero",
        ["el", "texto", "no", "es", "un", "numero"],
        Depuracion
    ),
    tarea!(
        "d09",
        "Codigo Python: for i in range(len(l)): print(l[i + 1]). Falla en la ultima vuelta. Causa?",
        "indice fuera de rango",
        ["indice", "fuera", "de", "rango"],
        Depuracion
    ),
    tarea!(
        "d10",
        "Codigo Python: open del fichero datos.txt sin mas. Da FileNotFoundError. Causa?",
        "el fichero no existe",
        ["el", "fichero", "no", "existe"],
        Depuracion
    ),
    tarea!(
        "d11",
        "Codigo Rust: let s = String from a; let t = s; println de s. No compila. Causa?",
        "el valor se movio",
        ["el", "valor", "se", "movio"],
        Depuracion
    ),
    tarea!(
        "d12",
        "Codigo Rust: let x; println de x;. No compila. Cual es la causa?",
        "no esta inicializada",
        ["no", "esta", "inicializada"],
        Depuracion
    ),
    tarea!(
        "d13",
        "Codigo Rust: dos let mut r igual a &mut v a la vez. No compila. Cual es la causa?",
        "dos prestamos mutables",
        ["dos", "prestamos", "mutables"],
        Depuracion
    ),
    tarea!(
        "d14",
        "Codigo Rust: un let r = &v vivo mientras se hace &mut v. No compila. Causa?",
        "prestamo inmutable activo",
        ["prestamo", "inmutable", "activo"],
        Depuracion
    ),
    tarea!(
        "d15",
        "Codigo Rust: fn f() devuelve &String de una variable local. No compila. Causa?",
        "devuelve una referencia a un local",
        ["devuelve", "una", "referencia", "a", "un", "local"],
        Depuracion
    ),
    tarea!(
        "d16",
        "Codigo Rust: let s: i32 = la cadena hola;. No compila. Cual es la causa?",
        "los tipos son distintos",
        ["los", "tipos", "son", "distintos"],
        Depuracion
    ),
    tarea!(
        "d17",
        "Codigo Rust: match n sobre u8 con solo las ramas 1 y 2. No compila. Causa?",
        "el match no cubre todos los casos",
        ["el", "match", "no", "cubre", "todos", "los", "casos"],
        Depuracion
    ),
    tarea!(
        "d18",
        "Codigo Rust: fn f(x: String) y se llama f(&s). No compila. Cual es la causa?",
        "el tipo no coincide",
        ["el", "tipo", "no", "coincide"],
        Depuracion
    ),
    tarea!(
        "d19",
        "Codigo Rust: se llama a un metodo de un trait que el tipo no implementa. Causa?",
        "falta implementar el trait",
        ["falta", "implementar", "el", "trait"],
        Depuracion
    ),
    tarea!(
        "d20",
        "Codigo Rust: en debug un contador u8 llega a 255 y suma uno. Entra en panico. Causa?",
        "desbordamiento del entero",
        ["desbordamiento", "del", "entero"],
        Depuracion
    ),
    // ---------------------------------------------------------------- uso de herramientas (h01-h20)
    tarea_con_herramienta!(
        "h01",
        "Cuanto es 17 por 23 mas 8? Usa la calculadora.",
        "calculator 399",
        ["calculator", "399"],
        UsoHerramientas,
        "calculator"
    ),
    tarea_con_herramienta!(
        "h02",
        "Cuanto es 144 dividido 12? Usa la calculadora.",
        "calculator 12",
        ["calculator", "12"],
        UsoHerramientas,
        "calculator"
    ),
    tarea_con_herramienta!(
        "h03",
        "Cuanto es 15 por 15? Usa la calculadora.",
        "calculator 225",
        ["calculator", "225"],
        UsoHerramientas,
        "calculator"
    ),
    tarea_con_herramienta!(
        "h04",
        "Cuanto es 2 elevado a 10? Usa la calculadora.",
        "calculator 1024",
        ["calculator", "1024"],
        UsoHerramientas,
        "calculator"
    ),
    tarea_con_herramienta!(
        "h05",
        "Cuanto es 37 mas 48? Usa la calculadora.",
        "calculator 85",
        ["calculator", "85"],
        UsoHerramientas,
        "calculator"
    ),
    tarea_con_herramienta!(
        "h06",
        "Cuanto es 100 menos 37? Usa la calculadora.",
        "calculator 63",
        ["calculator", "63"],
        UsoHerramientas,
        "calculator"
    ),
    tarea_con_herramienta!(
        "h07",
        "Cuanto es 9 por 9 mas 19? Usa la calculadora.",
        "calculator 100",
        ["calculator", "100"],
        UsoHerramientas,
        "calculator"
    ),
    tarea_con_herramienta!(
        "h08",
        "Cuanto es 250 dividido 5? Usa la calculadora.",
        "calculator 50",
        ["calculator", "50"],
        UsoHerramientas,
        "calculator"
    ),
    tarea_con_herramienta!(
        "h09",
        "Cuanto es 7 por 8? Usa la calculadora.",
        "calculator 56",
        ["calculator", "56"],
        UsoHerramientas,
        "calculator"
    ),
    tarea_con_herramienta!(
        "h10",
        "Cuanto es 81 menos 19? Usa la calculadora.",
        "calculator 62",
        ["calculator", "62"],
        UsoHerramientas,
        "calculator"
    ),
    tarea_con_herramienta!(
        "h11",
        "Define entropia. Usa el diccionario.",
        "dictionary medida del desorden",
        ["dictionary", "medida", "del", "desorden"],
        UsoHerramientas,
        "dictionary"
    ),
    tarea_con_herramienta!(
        "h12",
        "Define algoritmo. Usa el diccionario.",
        "dictionary conjunto de pasos",
        ["dictionary", "conjunto", "de", "pasos"],
        UsoHerramientas,
        "dictionary"
    ),
    tarea_con_herramienta!(
        "h13",
        "Define bug. Usa el diccionario.",
        "dictionary error en el programa",
        ["dictionary", "error", "en", "el", "programa"],
        UsoHerramientas,
        "dictionary"
    ),
    tarea_con_herramienta!(
        "h14",
        "Define compilador. Usa el diccionario.",
        "dictionary traduce codigo a maquina",
        ["dictionary", "traduce", "codigo", "a", "maquina"],
        UsoHerramientas,
        "dictionary"
    ),
    tarea_con_herramienta!(
        "h15",
        "Define latencia. Usa el diccionario.",
        "dictionary tiempo de respuesta",
        ["dictionary", "tiempo", "de", "respuesta"],
        UsoHerramientas,
        "dictionary"
    ),
    tarea_con_herramienta!(
        "h16",
        "Define cache. Usa el diccionario.",
        "dictionary memoria rapida",
        ["dictionary", "memoria", "rapida"],
        UsoHerramientas,
        "dictionary"
    ),
    tarea_con_herramienta!(
        "h17",
        "Define protocolo. Usa el diccionario.",
        "dictionary reglas de comunicacion",
        ["dictionary", "reglas", "de", "comunicacion"],
        UsoHerramientas,
        "dictionary"
    ),
    tarea_con_herramienta!(
        "h18",
        "Define hash. Usa el diccionario.",
        "dictionary huella de los datos",
        ["dictionary", "huella", "de", "los", "datos"],
        UsoHerramientas,
        "dictionary"
    ),
    tarea_con_herramienta!(
        "h19",
        "Define bit. Usa el diccionario.",
        "dictionary digito binario",
        ["dictionary", "digito", "binario"],
        UsoHerramientas,
        "dictionary"
    ),
    tarea_con_herramienta!(
        "h20",
        "Define kernel. Usa el diccionario.",
        "dictionary nucleo del sistema",
        ["dictionary", "nucleo", "del", "sistema"],
        UsoHerramientas,
        "dictionary"
    ),
];

/// Normaliza a tokens: minúsculas, separado por lo que no sea alfanumérico, sin vacíos.
///
/// La normalización es agresiva —minúsculas y sin puntuación— porque el conjunto está escrito sin
/// tildes y comparar «París» con «Paris» no debería costar puntuación por una decisión tipográfica
/// del corpus.
#[must_use]
pub fn tokens(texto: &str) -> Vec<String> {
    texto
        .to_lowercase()
        .split(|caracter: char| !caracter.is_alphanumeric())
        .filter(|trozo| !trozo.is_empty())
        .map(str::to_owned)
        .collect()
}

/// Índice de Jaccard entre las palabras clave y las de la candidata: `|∩| / |∪|`.
///
/// # Propiedad conocida: castiga la verbosidad
///
/// Al dividir por la unión, alargar la respuesta sin aportar palabras clave baja la nota. Con
/// `keywords = ["42"]` y la candidata «la multiplicacion de siete por seis da 42», el resultado es
/// `1/8 = 0,125`. **Es una propiedad del índice, no un fallo del código**, y se documenta porque
/// hace que este scorer sirva para comparar candidatas entre sí y no para dar una nota absoluta.
#[must_use]
pub fn jaccard_keywords(keywords: &[&str], candidata: &str) -> f32 {
    if keywords.is_empty() {
        return 0.0;
    }
    let obtenidos: std::collections::BTreeSet<String> = tokens(candidata).into_iter().collect();
    if obtenidos.is_empty() {
        return 0.0;
    }
    let esperados: std::collections::BTreeSet<String> = keywords
        .iter()
        .map(|palabra| palabra.to_lowercase())
        .collect();
    let comunes = esperados.intersection(&obtenidos).count();
    if comunes == 0 {
        return 0.0;
    }
    let union = esperados.union(&obtenidos).count();
    comunes as f32 / union as f32
}

/// Puntuación de una tarea creativa: longitud hasta el mínimo, **condicionada a que aparezca
/// algún contenido de la referencia**.
///
/// # Por qué hay una condición y no solo longitud
///
/// Puntuar por longitud a secas hace que cualquier frase de diez palabras valga 1,0 aunque no
/// tenga nada que ver con lo que se preguntó, y —peor— que una respuesta corta y buena (`noche`
/// para «inventa un nombre para un gato negro») puntúe **por debajo** de una frase larga y ajena.
/// Ese fallo se vio al construir el desglose por categoría: la creatividad daba 0/20 porque el
/// juez prefería el relleno.
///
/// Con la condición, la nota sigue midiendo **productividad y no calidad** —diez palabras con una
/// sola palabra en común sacan 1,0— pero deja de premiar al que ignora la pregunta.
#[must_use]
pub fn puntuacion_creativa(keywords: &[&str], candidata: &str) -> f32 {
    let palabras = candidata.split_whitespace().count();
    if palabras == 0 {
        return 0.0;
    }
    if jaccard_keywords(keywords, candidata) == 0.0 {
        // Sin una sola palabra de la referencia no hay respuesta creativa, hay relleno.
        return 0.0;
    }
    (palabras as f32 / MIN_PALABRAS_CREATIVAS as f32).min(1.0)
}

/// Cuántos términos de la referencia aparecen en la respuesta, sin dividir por la unión.
///
/// Se separa de [`jaccard_keywords`] porque las dos categorías nuevas necesitan saber **cuántos**
/// aciertos hubo antes de decidir la nota, y el Jaccard devuelve la nota ya cocinada.
#[must_use]
fn cuantos_aciertos(keywords: &[&str], candidata: &str) -> usize {
    let obtenidos: std::collections::BTreeSet<String> = tokens(candidata).into_iter().collect();
    keywords
        .iter()
        .filter(|palabra| obtenidos.contains(&palabra.to_lowercase()))
        .count()
}

/// Puntuación de una tarea de depuración: exige **al menos dos** términos de la referencia.
///
/// # Por qué un mínimo y no el Jaccard a secas
///
/// La referencia es la causa del fallo («indice fuera de rango») y el modelo suele contestar con una
/// explicación larga que contiene una de esas palabras de pasada. Con Jaccard puro, acertar «indice»
/// por casualidad en un párrafo de sesenta palabras da una nota pequeña pero no nula, y sumada sobre
/// veinte tareas da la impresión de que el modelo depura. **Con dos términos exigidos**, coincidir
/// por azar deja de puntuar, que es lo que se quiere medir.
///
/// Es una decisión del instrumento y se declara: un modelo que acierte la causa con **una** sola
/// palabra correcta (`return`) queda puntuado con cero. Se acepta porque las referencias se
/// escribieron con dos términos significativos precisamente para que eso no pasara.
#[must_use]
pub fn puntuacion_depuracion(keywords: &[&str], candidata: &str) -> f32 {
    const MINIMO_ACIERTOS: usize = 2;
    if cuantos_aciertos(keywords, candidata) < MINIMO_ACIERTOS {
        return 0.0;
    }
    jaccard_keywords(keywords, candidata)
}

/// Puntuación de una tarea de uso de herramientas: exige **nombrar la herramienta**.
///
/// # Por qué la herramienta pesa tanto como un término más
///
/// Un modelo que contesta `399` a «cuánto es 17 × 23 + 8, usa la calculadora» ha acertado el dato y
/// **ha fallado la tarea**: lo que se mide es si sabe usar la herramienta, no si sabe multiplicar. Con
/// la herramienta dentro del conjunto de términos, acertar el número sin nombrarla deja la nota en
/// `1 / (n + 1)`, que sobre veinte tareas no se confunde con haberla usado.
///
/// La referencia de cada tarea incluye la herramienta y el resultado, así que puntuar la propia
/// referencia contra sí misma da `1,0` y el invariante del banco se mantiene.
#[must_use]
pub fn puntuacion_herramienta(
    keywords: &[&str],
    herramienta: Option<&str>,
    candidata: &str,
) -> f32 {
    let Some(nombre) = herramienta else {
        return jaccard_keywords(keywords, candidata);
    };
    let obtenidos: std::collections::BTreeSet<String> = tokens(candidata).into_iter().collect();
    if !obtenidos.contains(&nombre.to_lowercase()) {
        // Sin nombrar la herramienta no hay uso de herramienta, por muy correcto que sea el dato.
        return 0.0;
    }
    jaccard_keywords(keywords, candidata)
}

/// Juez con respuestas de referencia: puntúa contra la tarea que coincide con el prompt.
///
/// **Sólo sirve para el conjunto.** Ante un prompt que no está en [`TAREAS`] devuelve `0.0`, y eso
/// es una decisión, no un descuido: inventar una puntuación sin referencia sería volver al problema
/// que este módulo intenta resolver.
#[derive(Debug, Clone, Copy, Default)]
pub struct TaskSetEvaluator;

impl TaskSetEvaluator {
    /// La tarea cuyo enunciado coincide exactamente con `prompt`, si la hay.
    #[must_use]
    pub fn tarea_para(prompt: &str) -> Option<&'static Tarea> {
        let buscado = prompt.trim();
        TAREAS.iter().find(|tarea| tarea.prompt == buscado)
    }

    /// La tarea con ese identificador, si existe.
    #[must_use]
    pub fn tarea_por_id(id: &str) -> Option<&'static Tarea> {
        TAREAS.iter().find(|tarea| tarea.id == id)
    }

    /// Puntúa `respuesta` según la categoría de `tarea`.
    ///
    /// Creatividad va por longitud con condición de contenido; el resto, por Jaccard sobre palabras
    /// clave.
    #[must_use]
    pub fn puntuar(tarea: &Tarea, respuesta: &str) -> f32 {
        if tarea.categoria == Categoria::Creatividad {
            return puntuacion_creativa(tarea.keywords, respuesta);
        }
        if tarea.categoria == Categoria::Depuracion {
            return puntuacion_depuracion(tarea.keywords, respuesta);
        }
        if tarea.categoria == Categoria::UsoHerramientas {
            return puntuacion_herramienta(tarea.keywords, tarea.herramienta, respuesta);
        }
        jaccard_keywords(tarea.keywords, respuesta)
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

/// Aciertos del juez y del azar en una categoría.
///
/// El desglose existe porque un promedio esconde sesgos: un juez que acierta en matemáticas y
/// falla en razonamiento da el mismo total que uno uniforme, y son dos instrumentos distintos.
#[derive(Debug, Clone, PartialEq)]
pub struct DesgloseCategoria {
    /// Categoría medida.
    pub categoria: Categoria,
    /// Tareas evaluadas.
    pub tareas: usize,
    /// Aciertos del juez.
    pub aciertos_juez: usize,
    /// Aciertos esperados al azar.
    pub aciertos_azar: f64,
}

/// Desglosa [`comparar_seleccion`] por categoría.
///
/// Devuelve una entrada por categoría **presente en el conjunto**, en el orden de
/// [`Categoria::todas`], para que el informe se lea igual siempre.
#[must_use]
pub fn desglose_por_categoria(candidatas: &[Vec<&str>]) -> Vec<DesgloseCategoria> {
    let mut salida = Vec::with_capacity(Categoria::todas().len());
    for categoria in Categoria::todas() {
        let indices: Vec<usize> = TAREAS
            .iter()
            .enumerate()
            .filter(|(_, tarea)| tarea.categoria == categoria)
            .map(|(indice, _)| indice)
            .collect();
        if indices.is_empty() {
            continue;
        }
        let mut tareas = 0_usize;
        let mut aciertos_juez = 0_usize;
        let mut aciertos_azar = 0.0_f64;
        for indice in indices {
            let Some(opciones) = candidatas.get(indice) else {
                continue;
            };
            if opciones.is_empty() {
                continue;
            }
            let tarea = &TAREAS[indice];
            let puntuaciones: Vec<f32> = opciones
                .iter()
                .map(|respuesta| TaskSetEvaluator::puntuar(tarea, respuesta))
                .collect();
            let (acierto, esperado_azar) = acierto_y_azar(tarea, &puntuaciones);
            tareas += 1;
            aciertos_juez += usize::from(acierto);
            aciertos_azar += esperado_azar;
        }
        salida.push(DesgloseCategoria {
            categoria,
            tareas,
            aciertos_juez,
            aciertos_azar,
        });
    }
    salida
}

/// Determina si el juez acertó y qué probabilidad tenía el azar de acertar.
///
/// # Qué cuenta como acierto, y por qué esto cambió
///
/// La primera versión contaba como acierto «el juez eligió una candidata con la puntuación
/// máxima». Eso es **siempre cierto** —el máximo se define como el mayor valor alcanzado—, así que
/// el contador daba `tareas/tareas` pasara lo que pasara. El desglose por categoría lo destapó: la
/// creatividad daba 20/20 mientras el juez prefería relleno de diez palabras a la respuesta buena.
///
/// El acierto pasa a medirse contra la **referencia**: se acierta si la elegida puntúa lo mismo que
/// la referencia de la tarea. La línea base del azar es la probabilidad de sacar una candidata que
/// empate con la referencia, `|empatadas| / n`, que resuelve bien los dos casos extremos: con una
/// sola buena entre tres distrae, 1/3; con tres copias de la referencia, 3/3 = siempre.
fn acierto_y_azar(tarea: &Tarea, puntuaciones: &[f32]) -> (bool, f64) {
    if puntuaciones.is_empty() {
        return (false, 0.0);
    }
    let de_la_referencia = TaskSetEvaluator::puntuar(tarea, tarea.referencia);
    let correctas = puntuaciones
        .iter()
        .filter(|valor| (**valor - de_la_referencia).abs() < f32::EPSILON)
        .count();
    if correctas == 0 {
        // Ninguna candidata alcanza a la referencia: el juez no puede acertar y el azar tampoco.
        return (false, 0.0);
    }
    let (elegida, _) = puntuaciones.iter().copied().enumerate().fold(
        (0_usize, f32::MIN),
        |(indice_mejor, valor), (i, actual)| {
            if actual > valor {
                (i, actual)
            } else {
                (indice_mejor, valor)
            }
        },
    );
    let elegida_es_correcta = (puntuaciones[elegida] - de_la_referencia).abs() < f32::EPSILON;
    (
        elegida_es_correcta,
        correctas as f64 / puntuaciones.len() as f64,
    )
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
/// `candidatas[i]` son las respuestas para `TAREAS[i]`.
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
        let (elegida, esperado_azar) = acierto_y_azar(tarea, &puntuaciones);
        aciertos_juez += usize::from(elegida);
        aciertos_azar += esperado_azar;
        let mejor_indice = puntuaciones
            .iter()
            .copied()
            .enumerate()
            .fold((0_usize, f32::MIN), |(indice_mejor, valor), (i, actual)| {
                if actual > valor {
                    (i, actual)
                } else {
                    (indice_mejor, valor)
                }
            })
            .0;
        suma_juez += puntuaciones[mejor_indice];
        // El azar no elige «una cualquiera» con mala fe: se le da el **valor esperado** de elegir
        // uniformemente, que es la media de las puntuaciones disponibles. Comparar contra el peor
        // candidato sería regalar la victoria.
        suma_azar += puntuaciones.iter().sum::<f32>() / puntuaciones.len() as f32;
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
    fn el_conjunto_tiene_ciento_cuarenta_tareas_y_veinte_de_cada_categoria() {
        assert_eq!(TAREAS.len(), 140);
        for categoria in Categoria::todas() {
            let cuantas = TAREAS
                .iter()
                .filter(|tarea| tarea.categoria == categoria)
                .count();
            assert_eq!(
                cuantas,
                20,
                "{} deberia tener 20 tareas",
                categoria.as_str()
            );
        }
    }

    #[test]
    fn los_identificadores_son_unicos_y_el_prefijo_coincide_con_la_categoria() {
        let mut ids: Vec<&str> = TAREAS.iter().map(|tarea| tarea.id).collect();
        let total = ids.len();
        ids.sort_unstable();
        ids.dedup();
        assert_eq!(ids.len(), total, "hay identificadores repetidos");
        for tarea in &TAREAS {
            let prefijo = tarea.id.chars().next().unwrap();
            let esperado = match tarea.categoria {
                Categoria::Matematicas => 'm',
                Categoria::Codigo => 'c',
                Categoria::Conocimiento => 'k',
                Categoria::Creatividad => 'x',
                Categoria::Razonamiento => 'r',
                Categoria::Depuracion => 'd',
                Categoria::UsoHerramientas => 'h',
            };
            assert_eq!(prefijo, esperado, "{} tiene prefijo incoherente", tarea.id);
        }
    }

    #[test]
    fn ningun_prompt_se_repite_porque_el_emparejamiento_es_por_texto() {
        let mut vistos: Vec<&str> = TAREAS.iter().map(|tarea| tarea.prompt).collect();
        let total = vistos.len();
        vistos.sort_unstable();
        vistos.dedup();
        assert_eq!(vistos.len(), total, "hay dos tareas con el mismo enunciado");
    }

    #[test]
    fn las_keywords_de_cada_tarea_son_los_tokens_de_su_referencia() {
        // Esta es la comprobación que hace que las cien listas sean datos verificados y no una
        // convención. Un error tipográfico aquí aparecería como un fallo del scorer.
        for tarea in &TAREAS {
            let mut de_la_referencia = tokens(tarea.referencia);
            de_la_referencia.sort_unstable();
            de_la_referencia.dedup();
            let mut declaradas: Vec<String> =
                tarea.keywords.iter().map(|k| k.to_lowercase()).collect();
            declaradas.sort_unstable();
            declaradas.dedup();
            assert_eq!(
                declaradas, de_la_referencia,
                "{}: keywords y referencia no coinciden",
                tarea.id
            );
        }
    }

    #[test]
    fn la_referencia_de_una_tarea_no_creativa_puntua_uno() {
        for tarea in TAREAS
            .iter()
            .filter(|t| t.categoria != Categoria::Creatividad)
        {
            let puntuacion = TaskSetEvaluator::puntuar(tarea, tarea.referencia);
            assert!(
                (puntuacion - 1.0).abs() < 1e-5,
                "{} no se puntua 1.0 contra su propia referencia: {puntuacion}",
                tarea.id
            );
        }
    }

    #[test]
    fn una_respuesta_vacia_puntua_cero_en_las_cinco_categorias() {
        for tarea in &TAREAS {
            assert_eq!(TaskSetEvaluator::puntuar(tarea, ""), 0.0, "{}", tarea.id);
            assert_eq!(
                TaskSetEvaluator::puntuar(tarea, "   \n\t "),
                0.0,
                "{}",
                tarea.id
            );
        }
    }

    #[test]
    fn cada_categoria_tiene_su_forma_de_puntuar_y_se_distingue_de_las_demas() {
        // Matemáticas: una respuesta numérica correcta y otra incorrecta.
        let mate = TaskSetEvaluator::tarea_por_id("m02").unwrap();
        assert_eq!(TaskSetEvaluator::puntuar(mate, "42"), 1.0);
        assert_eq!(TaskSetEvaluator::puntuar(mate, "41"), 0.0);

        // Código: la forma exacta puntúa, una palabra suelta no llega al máximo.
        let codigo = TaskSetEvaluator::tarea_por_id("c01").unwrap();
        assert_eq!(
            TaskSetEvaluator::puntuar(codigo, "for i in range(10):"),
            1.0
        );
        let parcial = TaskSetEvaluator::puntuar(codigo, "for");
        assert!(parcial > 0.0 && parcial < 1.0, "parcial={parcial}");

        // Conocimiento: la respuesta canónica, y una con el artículo delante.
        let conocimiento = TaskSetEvaluator::tarea_por_id("k01").unwrap();
        assert_eq!(TaskSetEvaluator::puntuar(conocimiento, "Paris"), 1.0);
        assert!(TaskSetEvaluator::puntuar(conocimiento, "la capital es Paris") < 1.0);

        // Creatividad: puntúa por longitud, no por parecido con la referencia.
        let creativa = TaskSetEvaluator::tarea_por_id("x02").unwrap();
        assert_eq!(
            TaskSetEvaluator::puntuar(creativa, "noche"),
            puntuacion_creativa(creativa.keywords, "noche")
        );
        assert_eq!(
            TaskSetEvaluator::puntuar(
                creativa,
                "esto no tiene nada que ver con la pregunta pero son diez palabras"
            ),
            0.0,
            "diez palabras sin una sola palabra de la referencia son relleno"
        );
        assert_eq!(
            TaskSetEvaluator::puntuar(
                creativa,
                "noche cerrada sin luna y sin una sola estrella que la ilumine"
            ),
            1.0,
            "diez palabras con contenido de la referencia si valen"
        );

        // Razonamiento: exige el término de la conclusión.
        let razonamiento = TaskSetEvaluator::tarea_por_id("r01").unwrap();
        assert_eq!(
            TaskSetEvaluator::puntuar(razonamiento, "Socrates es mortal"),
            1.0
        );
        assert_eq!(TaskSetEvaluator::puntuar(razonamiento, "no se"), 0.0);
    }

    #[test]
    fn la_creatividad_puntua_por_longitud_con_un_minimo_de_diez_palabras() {
        let claves: &[&str] = &["noche"];
        assert_eq!(puntuacion_creativa(claves, ""), 0.0);
        // Longitud proporcional, pero solo si hay contenido de la referencia.
        assert!((puntuacion_creativa(claves, "noche") - 0.1).abs() < 1e-6);
        assert!((puntuacion_creativa(claves, "noche dos tres cuatro cinco") - 0.5).abs() < 1e-6);
        assert_eq!(
            puntuacion_creativa(
                claves,
                "noche dos tres cuatro cinco seis siete ocho nueve diez"
            ),
            1.0
        );
        assert_eq!(
            puntuacion_creativa(
                claves,
                "noche dos tres cuatro cinco seis siete ocho nueve diez once doce"
            ),
            1.0,
            "pasar del minimo no puede dar mas de 1.0"
        );
        // Sin una sola palabra de la referencia, cero por larga que sea.
        assert_eq!(
            puntuacion_creativa(
                claves,
                "uno dos tres cuatro cinco seis siete ocho nueve diez once doce trece"
            ),
            0.0
        );
    }

    #[test]
    fn jaccard_castiga_la_verbosidad_y_eso_esta_documentado() {
        // La propiedad que hace que este scorer sirva para ordenar y no para puntuar en absoluto.
        let escueta = jaccard_keywords(&["42"], "42");
        let verbosa = jaccard_keywords(&["42"], "la multiplicacion de siete por seis da 42");
        assert_eq!(escueta, 1.0);
        assert!(verbosa < 0.2, "verbosa={verbosa}");
        assert!(verbosa > 0.0);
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
        assert!(TaskSetEvaluator::tarea_por_id("m01").is_some());
        assert!(TaskSetEvaluator::tarea_por_id("zz99").is_none());
    }

    #[test]
    fn la_puntuacion_es_acotada_y_no_depende_del_orden_de_las_keywords() {
        // Jaccard es simetrico en sus dos **conjuntos**, pero aqui uno de los operandos es la
        // candidata: dos candidatas distintas dan puntuaciones distintas, y eso no es una
        // asimetria sino el proposito del indice. Lo que si tiene que dar igual es el orden de
        // las palabras clave, que es lo que fija este test.
        let ordenadas = jaccard_keywords(&["for", "i", "in", "range", "10"], "for i in range 10");
        let desordenadas =
            jaccard_keywords(&["10", "range", "in", "i", "for"], "for i in range 10");
        assert!((ordenadas - desordenadas).abs() < 1e-6);
        assert_eq!(ordenadas, 1.0);
        // Una candidata a la que le falta una palabra clave baja, como debe.
        let claves = ["for", "i", "in", "range", "10"];
        assert!(jaccard_keywords(&claves, "range 10 for i") < 1.0);
        for tarea in &TAREAS {
            for candidata in ["", "x", tarea.referencia, "texto completamente distinto"] {
                let puntuacion = TaskSetEvaluator::puntuar(tarea, candidata);
                assert!(
                    (0.0..=1.0).contains(&puntuacion),
                    "{}: {puntuacion}",
                    tarea.id
                );
            }
        }
    }

    #[test]
    fn el_juez_que_ordena_bate_al_azar_cuando_hay_una_candidata_buena() {
        // Dos candidatas por tarea: la referencia y una vacía. El juez tiene que quedarse con la
        // referencia en las cien.
        let candidatas: Vec<Vec<&str>> = TAREAS
            .iter()
            .map(|tarea| vec![tarea.referencia, ""])
            .collect();
        let informe = comparar_seleccion(&candidatas);
        assert_eq!(informe.tareas, 140);
        assert_eq!(informe.aciertos_juez, 140);
        assert!(informe.el_juez_gana());
        // Con dos candidatas y una vacía, el azar acierta la mitad de las veces.
        assert!(
            (informe.aciertos_azar - 70.0).abs() < 1e-9,
            "{}",
            informe.aciertos_azar
        );
        assert!(informe.puntuacion_juez > informe.puntuacion_azar);
    }

    #[test]
    fn cuando_todas_las_candidatas_son_iguales_el_juez_gana_lo_mismo_que_el_azar() {
        // El empate existe y se publica: si el enjambre repite la misma respuesta en todos los
        // nodos, elegir no aporta nada. Este test fija esa conclusión para que nadie la olvide.
        let candidatas: Vec<Vec<&str>> = TAREAS
            .iter()
            .map(|tarea| vec![tarea.referencia, tarea.referencia, tarea.referencia])
            .collect();
        let informe = comparar_seleccion(&candidatas);
        assert_eq!(informe.aciertos_juez, 140);
        assert!((informe.aciertos_azar - 140.0).abs() < 1e-9);
        assert!(
            !informe.el_juez_gana(),
            "con candidatas identicas el juez no puede batir al azar"
        );
        assert!((informe.puntuacion_juez - informe.puntuacion_azar).abs() < 1e-5);
    }

    #[test]
    fn la_depuracion_exige_dos_aciertos_y_no_puntua_por_casualidad() {
        let tarea = TaskSetEvaluator::tarea_por_id("d02").expect("d02 existe");
        // La referencia completa acierta todo.
        assert!((TaskSetEvaluator::puntuar(tarea, tarea.referencia) - 1.0).abs() < 1e-5);
        // Una sola palabra clave en un parrafo largo no basta: es el fallo que el minimo evita.
        // El parrafo solo comparte «la» con la referencia; si compartiera dos, el test estaria
        // midiendo que el umbral no funciona.
        let una_sola = "creo que hay un problema en algun sitio del programa y por eso falla al \
                        ejecutarse en la ultima vuelta";
        assert_eq!(TaskSetEvaluator::puntuar(tarea, una_sola), 0.0);
        // Con dos aciertos ya puntua.
        let dos = "la lista esta vacia";
        assert!(TaskSetEvaluator::puntuar(tarea, dos) > 0.0);
        // Y una respuesta vacia sigue puntuando cero.
        assert_eq!(TaskSetEvaluator::puntuar(tarea, ""), 0.0);
    }

    #[test]
    fn el_uso_de_herramienta_exige_nombrar_la_herramienta() {
        let tarea = TaskSetEvaluator::tarea_por_id("h01").expect("h01 existe");
        assert!((TaskSetEvaluator::puntuar(tarea, tarea.referencia) - 1.0).abs() < 1e-5);
        // El dato correcto sin la herramienta no vale: se midio el uso, no la aritmetica.
        assert_eq!(TaskSetEvaluator::puntuar(tarea, "399"), 0.0);
        // Con la herramienta nombrada y el dato, puntua.
        assert!(TaskSetEvaluator::puntuar(tarea, "calculator 399") > 0.9);
        // Nombrando otra herramienta tampoco.
        assert_eq!(TaskSetEvaluator::puntuar(tarea, "dictionary 399"), 0.0);
    }

    #[test]
    fn las_cuarenta_tareas_nuevas_declaran_lo_que_el_evaluador_necesita() {
        for tarea in &TAREAS {
            match tarea.categoria {
                Categoria::UsoHerramientas => assert!(
                    tarea.herramienta.is_some(),
                    "{} es de uso de herramientas y no declara cual",
                    tarea.id
                ),
                _ => assert!(
                    tarea.herramienta.is_none(),
                    "{} declara herramienta y no es de uso de herramientas",
                    tarea.id
                ),
            }
        }
        // Las diez de calculadora y las diez de diccionario, ni una mas de cada.
        let calculadora = TAREAS
            .iter()
            .filter(|tarea| tarea.herramienta == Some("calculator"))
            .count();
        let diccionario = TAREAS
            .iter()
            .filter(|tarea| tarea.herramienta == Some("dictionary"))
            .count();
        assert_eq!(calculadora, 10);
        assert_eq!(diccionario, 10);
    }

    #[test]
    fn el_azar_compara_contra_la_media_no_contra_el_peor() {
        let tarea = TaskSetEvaluator::tarea_por_id("m01").unwrap();
        let candidatas = vec![vec![tarea.referencia, "xx", "yy"]];
        let informe = comparar_seleccion(&candidatas);
        assert_eq!(informe.aciertos_juez, 1);
        assert!((informe.aciertos_azar - 1.0 / 3.0).abs() < 1e-9);
        assert!((informe.puntuacion_azar - 1.0 / 3.0).abs() < 1e-5);
    }

    #[test]
    fn desglose_por_categoria_sobre_las_cien_tareas() {
        // Las cifras que publica `docs/benchmarks/swarm-quality.md`. Dos candidatas por tarea, la
        // referencia y una ajena: el juez acierta las cien y el azar la mitad en cada categoría.
        //
        // La ajena es `zzz qqq` y no una frase en español **a propósito**: la primera versión
        // usaba «respuesta ajena sin relacion», que comparte la palabra «sin» con tres tareas
        // creativas (`x06`, `x11`, `x18`), y ahí el distractor empataba con la referencia. El
        // desglose lo delató (10,5 en vez de 10) y es el tipo de colisión que un distractor
        // escrito a mano provoca sin querer.
        let candidatas: Vec<Vec<&str>> = TAREAS
            .iter()
            .map(|tarea| vec![tarea.referencia, "zzz qqq"])
            .collect();
        let desglose = desglose_por_categoria(&candidatas);

        assert_eq!(desglose.len(), 7, "deberia haber siete categorias");
        for entrada in &desglose {
            assert_eq!(entrada.tareas, 20, "{}", entrada.categoria.as_str());
            assert_eq!(entrada.aciertos_juez, 20, "{}", entrada.categoria.as_str());
            assert!(
                (entrada.aciertos_azar - 10.0).abs() < 1e-9,
                "{}: {}",
                entrada.categoria.as_str(),
                entrada.aciertos_azar
            );
        }
        let total_tareas: usize = desglose.iter().map(|entrada| entrada.tareas).sum();
        let total_juez: usize = desglose.iter().map(|entrada| entrada.aciertos_juez).sum();
        let total_azar: f64 = desglose.iter().map(|entrada| entrada.aciertos_azar).sum();
        assert_eq!(total_tareas, 140);
        assert_eq!(total_juez, 140);
        assert!((total_azar - 70.0).abs() < 1e-9);

        // Y el total del desglose tiene que cuadrar con la comparacion completa.
        let informe = comparar_seleccion(&candidatas);
        assert_eq!(informe.aciertos_juez, total_juez);
        assert!((informe.aciertos_azar - total_azar).abs() < 1e-9);
    }

    #[test]
    fn el_desglose_no_inventa_puntuaciones_para_candidatas_que_faltan() {
        // Un conjunto parcial no deberia romper el desglose ni contar tareas de mas.
        let tarea = TaskSetEvaluator::tarea_por_id("m01").unwrap();
        let desglose = desglose_por_categoria(&[vec![tarea.referencia, ""]]);
        assert_eq!(desglose.len(), 7, "las siete categorias siguen apareciendo");
        let matematicas = desglose
            .iter()
            .find(|entrada| entrada.categoria == Categoria::Matematicas)
            .unwrap();
        assert_eq!(matematicas.tareas, 1, "solo se evaluo una tarea");
        let creatividad = desglose
            .iter()
            .find(|entrada| entrada.categoria == Categoria::Creatividad)
            .unwrap();
        assert_eq!(
            creatividad.tareas, 0,
            "sin candidatas no hay tareas medidas"
        );
    }

    // ============================================================ k = 1 frente a k > 1
    //
    // # Por que esta medicion vive aqui y no en `tests/quality_swarm.rs`
    //
    // El ticket de la v3.2.0 pedia `crates/core/hecate-node/tests/quality_swarm.rs`. **No puede
    // funcionar, y la razon esta en el manifiesto**: `hecate-node` declara `[[bin]]` y **no**
    // declara `[lib]`, asi que un fichero de `tests/` es un crate aparte que solo ve la API
    // publica de una biblioteca que no existe. Este modulo esta declarado con `#[cfg(test)]`
    // (`main.rs:16-17`) y si ve el banco.
    //
    // La alternativa —incluirlo con `#[path]` desde `tests/`— compilaria los veinte tests de este
    // modulo **otra vez** dentro del binario de integracion, y `rust_tests` sale de
    // `cargo test --list`, asi que la cifra del proyecto subiria con pruebas duplicadas. Se mide
    // aqui, donde el banco ya vive, y se dice.
    //
    // # Que se mide, y con que especialistas
    //
    // Tres especialistas, cada uno bueno en una categoria y torpe en las otras cuatro. El torpe no
    // devuelve la cadena vacia —eso seria un rival de paja— sino una respuesta de relleno con la
    // forma de una respuesta. Hay dos escenarios porque el resultado depende de ellos:
    //
    // - **Distinto**: cada especialista redacta su relleno con sus palabras. Los tres textos son
    //   distintos, asi que cada grupo del voto tiene un voto.
    // - **Compartido**: los tres especialistas devuelven **el mismo** relleno cuando no saben. Es
    //   lo que pasa cuando el relleno sale de una plantilla comun, que es el caso normal.
    //
    // El voto se reproduce aqui en quince lineas porque `Ingress::agregar_por_voto`
    // (`ingress.rs:2832`) es un metodo privado de una struct que necesita Tokio. La parte que
    // decide —la normalizacion— **no** se reproduce: se llama a la de verdad,
    // `crate::ingress::normalizar_voto`.

    /// Un especialista: bueno en una categoria, torpe en el resto.
    #[derive(Debug, Clone, Copy)]
    struct Especialista {
        nombre: &'static str,
        buena: Categoria,
    }

    /// Como redacta el relleno un especialista que no sabe de la categoria.
    #[derive(Debug, Clone, Copy, PartialEq, Eq)]
    enum Relleno {
        /// Cada uno con sus palabras: tres respuestas distintas.
        Distinto,
        /// Los tres con la misma plantilla: una respuesta repetida tres veces.
        Compartido,
    }

    const ESPECIALISTAS: [Especialista; 3] = [
        Especialista {
            nombre: "matematicas",
            buena: Categoria::Matematicas,
        },
        Especialista {
            nombre: "codigo",
            buena: Categoria::Codigo,
        },
        Especialista {
            nombre: "conocimiento",
            buena: Categoria::Conocimiento,
        },
    ];

    /// Lo que contesta un especialista a una tarea.
    fn responder(especialista: Especialista, tarea: &Tarea, relleno: Relleno) -> String {
        if tarea.categoria == especialista.buena {
            return tarea.referencia.to_owned();
        }
        match relleno {
            Relleno::Compartido => {
                "No dispongo de informacion suficiente para responder con precision.".to_owned()
            }
            Relleno::Distinto => format!(
                "Sobre {}: no dispongo de informacion suficiente para responder con precision.",
                especialista.nombre
            ),
        }
    }

    /// La regla de `Ingress::agregar_por_voto`, sin el resto del ingress.
    ///
    /// Agrupa por texto normalizado, gana el grupo con mas votos y, en empate, gana el que
    /// aparecio antes. Devuelve el indice del especialista cuyo texto se queda.
    fn votar(respuestas: &[String]) -> Option<usize> {
        let mut grupos: Vec<(String, Vec<usize>)> = Vec::new();
        for (indice, texto) in respuestas.iter().enumerate() {
            let clave = crate::voto::normalizar(texto);
            match grupos.iter_mut().find(|(otra, _)| *otra == clave) {
                Some((_, indices)) => indices.push(indice),
                None => grupos.push((clave, vec![indice])),
            }
        }
        let mut mejor: Option<&(String, Vec<usize>)> = None;
        for grupo in &grupos {
            if mejor.is_none_or(|actual| grupo.1.len() > actual.1.len()) {
                mejor = Some(grupo);
            }
        }
        mejor.and_then(|(_, indices)| indices.first().copied())
    }

    /// Media de la puntuacion del juez sobre las cien tareas, eligiendo con `elegir`.
    fn media(elegir: impl Fn(&Tarea, &[String]) -> Option<usize>, relleno: Relleno) -> f64 {
        let mut total = 0.0_f64;
        for tarea in &TAREAS {
            let respuestas: Vec<String> = ESPECIALISTAS
                .iter()
                .map(|especialista| responder(*especialista, tarea, relleno))
                .collect();
            let elegida = elegir(tarea, &respuestas).unwrap_or(0);
            let texto = respuestas.get(elegida).cloned().unwrap_or_default();
            total += f64::from(TaskSetEvaluator::puntuar(tarea, &texto));
        }
        total / TAREAS.len() as f64
    }

    /// Un nodo unico: el primero reclutado, sin agregacion de ningun tipo.
    ///
    /// Devuelve `Option` para encajar en la misma firma que las demas estrategias, que si pueden
    /// no elegir a nadie. Aqui nunca falla, y el `allow` lo dice en vez de retorcer el tipo.
    #[allow(clippy::unnecessary_wraps)]
    fn nodo_unico(_tarea: &Tarea, _respuestas: &[String]) -> Option<usize> {
        Some(0)
    }

    /// `--skill-aggregate quality`: gana la respuesta que el juez puntua mas alto.
    fn por_calidad(tarea: &Tarea, respuestas: &[String]) -> Option<usize> {
        let mut mejor: Option<(usize, f32)> = None;
        for (indice, texto) in respuestas.iter().enumerate() {
            let nota = TaskSetEvaluator::puntuar(tarea, texto);
            if mejor.is_none_or(|(_, actual)| nota > actual) {
                mejor = Some((indice, nota));
            }
        }
        mejor.map(|(indice, _)| indice)
    }

    /// `--skill-aggregate vote`.
    fn por_voto(_tarea: &Tarea, respuestas: &[String]) -> Option<usize> {
        votar(respuestas)
    }

    #[test]
    fn el_voto_reproducido_coincide_con_la_regla_que_documenta_el_ingress() {
        let iguales = vec!["42".to_owned(), "42.".to_owned(), "otra cosa".to_owned()];
        assert_eq!(
            votar(&iguales),
            Some(0),
            "«42» y «42.» son el mismo voto y ganan por mayoria"
        );

        let distintos = vec!["a".to_owned(), "b".to_owned(), "c".to_owned()];
        assert_eq!(
            votar(&distintos),
            Some(0),
            "tres grupos de uno: el desempate declarado es el primero"
        );
    }

    #[test]
    fn con_especialistas_que_discrepan_el_voto_no_compra_nada() {
        let unico = media(nodo_unico, Relleno::Distinto);
        let voto = media(por_voto, Relleno::Distinto);

        println!("k=1 {unico:.4} | k=3 voto {voto:.4} (relleno distinto)");
        assert!(
            (voto - unico).abs() < 1e-9,
            "si los tres textos son distintos, votar es quedarse con el primero: \
             k=1 {unico} frente a voto {voto}"
        );
    }

    #[test]
    fn la_agregacion_por_calidad_si_compra_algo_cuando_los_especialistas_discrepan() {
        let unico = media(nodo_unico, Relleno::Distinto);
        let calidad = media(por_calidad, Relleno::Distinto);

        println!("k=1 {unico:.4} | k=3 calidad {calidad:.4} (relleno distinto)");
        assert!(
            calidad > unico,
            "el juez tiene de donde elegir: k=1 {unico} frente a calidad {calidad}"
        );
    }

    #[test]
    fn cuando_el_relleno_se_comparte_el_voto_puede_perder_contra_un_nodo_unico() {
        let unico = media(nodo_unico, Relleno::Distinto);
        let calidad = media(por_calidad, Relleno::Compartido);
        let voto = media(por_voto, Relleno::Compartido);

        println!(
            "k=1 {unico:.4} | k=3 calidad {calidad:.4} | k=3 voto {voto:.4} (relleno compartido)"
        );
        assert!(
            voto < unico,
            "dos especialistas torpes que comparten plantilla son mayoria: \
             k=1 {unico} frente a voto {voto}"
        );
        assert!(
            calidad >= unico,
            "el juez no se deja arrastrar por la mayoria: calidad {calidad} frente a k=1 {unico}"
        );
    }

    #[test]
    fn el_resumen_de_las_tres_agregaciones_es_el_que_documenta_k_comparison() {
        let unico = media(nodo_unico, Relleno::Distinto);
        let calidad_distinto = media(por_calidad, Relleno::Distinto);
        let voto_distinto = media(por_voto, Relleno::Distinto);
        let calidad_compartido = media(por_calidad, Relleno::Compartido);
        let voto_compartido = media(por_voto, Relleno::Compartido);

        println!("--- k = 1 frente a k = 3, cien tareas, tres especialistas ---");
        println!("k=1                    {unico:.4}");
        println!("k=3 calidad  (distinto) {calidad_distinto:.4}");
        println!("k=3 voto     (distinto) {voto_distinto:.4}");
        println!("k=3 calidad (compartido) {calidad_compartido:.4}");
        println!("k=3 voto    (compartido) {voto_compartido:.4}");

        assert!(calidad_distinto > unico);
        assert!(
            calidad_compartido > unico,
            "el juez encuentra al especialista aunque los otros dos coincidan"
        );
    }

    // ======================================== la misma medicion con el juez de referencia (T10)
    //
    // # Que cambia y por que hay que volver a medir
    //
    // Todo lo de arriba puntua con `TaskSetEvaluator`, que compara contra la lista corta de
    // `keywords` de cada tarea. El juez nuevo (`ReferenceEvaluator`) compara contra el **texto
    // completo de la referencia**. La diferencia importa porque el especialista de este arnes
    // contesta copiando la referencia: con el juez de palabras clave, copiar la referencia saca
    // 1.0 solo si las keywords aparecen; con el juez de referencia, copiarla saca 1.0 siempre.
    // Es decir: el juez nuevo **favorece mas** al que acierta, y el relleno saca menos.
    //
    // Eso hace que el resultado bueno (calidad gana) se refuerce. Lo que **no** se puede suponer
    // es que el voto siga perdiendo igual, porque el voto no consulta al juez: si el voto pierde
    // o gana depende solo de los textos, y esos no han cambiado. La medicion lo confirma en vez
    // de darlo por hecho, que es justo lo que pide el ticket.

    use crate::reference::ReferenceEvaluator;

    /// Media de la puntuacion del juez de referencia sobre las cien tareas.
    fn media_con_referencia(
        elegir: impl Fn(&Tarea, &[String]) -> Option<usize>,
        relleno: Relleno,
    ) -> f64 {
        let juez = ReferenceEvaluator::new();
        let mut total = 0.0_f64;
        for tarea in &TAREAS {
            let respuestas: Vec<String> = ESPECIALISTAS
                .iter()
                .map(|especialista| responder(*especialista, tarea, relleno))
                .collect();
            let elegida = elegir(tarea, &respuestas).unwrap_or(0);
            let texto = respuestas.get(elegida).cloned().unwrap_or_default();
            let nota = juez
                .puntuar(tarea.prompt, &texto)
                .expect("las cien tareas del banco tienen referencia");
            total += f64::from(nota);
        }
        total / TAREAS.len() as f64
    }

    /// `--skill-aggregate quality` con el juez de referencia.
    fn por_calidad_con_referencia(tarea: &Tarea, respuestas: &[String]) -> Option<usize> {
        let juez = ReferenceEvaluator::new();
        let mut mejor: Option<(usize, f32)> = None;
        for (indice, texto) in respuestas.iter().enumerate() {
            let nota = juez
                .puntuar(tarea.prompt, texto)
                .expect("las cien tareas del banco tienen referencia");
            if mejor.is_none_or(|(_, actual)| nota > actual) {
                mejor = Some((indice, nota));
            }
        }
        mejor.map(|(indice, _)| indice)
    }

    #[test]
    fn el_resumen_con_el_juez_de_referencia_es_el_que_documenta_k_comparison_reference() {
        let unico = media_con_referencia(nodo_unico, Relleno::Distinto);
        let calidad_distinto = media_con_referencia(por_calidad_con_referencia, Relleno::Distinto);
        let voto_distinto = media_con_referencia(por_voto, Relleno::Distinto);
        let calidad_compartido =
            media_con_referencia(por_calidad_con_referencia, Relleno::Compartido);
        let voto_compartido = media_con_referencia(por_voto, Relleno::Compartido);

        println!("--- juez de referencia: k = 1 frente a k = 3, cien tareas ---");
        println!("k=1                      {unico:.4}");
        println!("k=3 calidad   (distinto) {calidad_distinto:.4}");
        println!("k=3 voto      (distinto) {voto_distinto:.4}");
        println!("k=3 calidad (compartido) {calidad_compartido:.4}");
        println!("k=3 voto    (compartido) {voto_compartido:.4}");

        assert!(
            calidad_distinto > unico,
            "con un juez mas afinado, calidad sigue ganando: {calidad_distinto} frente a {unico}"
        );
        assert!(
            (voto_distinto - unico).abs() < 1e-9,
            "el voto no consulta al juez: cambia el juez, no el resultado del voto \
             ({voto_distinto} frente a {unico})"
        );
        assert!(
            voto_compartido < unico,
            "y con relleno compartido sigue perdiendo: {voto_compartido} frente a {unico}"
        );
    }

    // ------------------------------- el escenario parcial, y por que los numeros coinciden
    //
    // # La premisa del ticket 9 que resulto falsa
    //
    // El ticket pedia un juez que midiera «similaridad Jaccard de tokens contra `referencia`»,
    // dando por hecho que eso era una vara **distinta** de la del `TaskSetEvaluator`, que mide
    // contra `keywords`. No lo es: `las_keywords_de_cada_tarea_son_los_tokens_de_su_referencia`
    // (`benchmark_quality.rs:1150`) garantiza que `keywords` **es** el conjunto de tokens de
    // `referencia`. Los dos jueces calculan el mismo Jaccard sobre el mismo conjunto, y por eso
    // dan la misma cifra hasta el ultimo decimal.
    //
    // Eso no invalida el juez nuevo —lo que aporta es el contrato `Option` y el juez de reserva,
    // no un calculo distinto— pero si invalida la lectura de que la medicion del ticket 10 iba a
    // cambiar por cambiar de juez. La medicion se hace igual, y lo que demuestra es otra cosa:
    // que la sentencia sobre `vote` **no depende del juez**, porque `vote` no consulta a ningun
    // juez. `agregar_por_voto` (`ingress.rs`) solo normaliza texto y cuenta.

    use crate::reference::jaccard_con_referencia;

    #[test]
    fn los_dos_jueces_dan_la_misma_nota_en_las_cien_tareas_y_eso_se_declara() {
        // El ticket 9 pedia un juez con «Jaccard contra `referencia`» creyendo que era una vara
        // distinta de la del `TaskSetEvaluator`, que mide contra `keywords`. **No lo es**:
        // `las_keywords_de_cada_tarea_son_los_tokens_de_su_referencia` garantiza que `keywords`
        // es el conjunto de tokens de `referencia`, asi que el Jaccard es el mismo numero. En
        // creatividad las dos implementaciones llaman a la misma regla de longitud. Resultado:
        // los dos jueces coinciden en las cien tareas, y este test lo fija para que nadie lea
        // `k-comparison-reference.md` como si midiera otra cosa.
        let juez = ReferenceEvaluator::new();
        for tarea in &TAREAS {
            for candidata in [
                tarea.referencia,
                tarea.prompt,
                "",
                "no dispongo de informacion suficiente",
                "una respuesta larga que no dice nada de lo que se pregunto pero ocupa sitio",
            ] {
                let banco = TaskSetEvaluator::puntuar(tarea, candidata);
                let referencia = juez
                    .puntuar(tarea.prompt, candidata)
                    .expect("las cien tareas del banco tienen referencia");
                assert!(
                    (banco - referencia).abs() < 1e-6,
                    "{}: el juez del banco da {banco} y el de referencia {referencia} sobre \
                     «{candidata}». Si esto falla es que `keywords` dejo de ser el conjunto de \
                     tokens de `referencia`, y entonces hay que rehacer la nota de \
                     `docs/benchmarks/k-comparison-reference.md`",
                    tarea.id
                );
                if !matches!(
                    tarea.categoria,
                    Categoria::Creatividad | Categoria::Depuracion | Categoria::UsoHerramientas
                ) {
                    let crudo = jaccard_con_referencia(tarea.referencia, candidata);
                    assert!(
                        (crudo - banco).abs() < 1e-6,
                        "{}: el Jaccard crudo {crudo} y el del banco {banco} difieren fuera de \
                         creatividad, donde la regla es la misma",
                        tarea.id
                    );
                }
            }
        }
    }

    /// El especialista contesta con la primera mitad de los tokens de la referencia.
    fn responder_parcial(especialista: Especialista, tarea: &Tarea, relleno: Relleno) -> String {
        if tarea.categoria != especialista.buena {
            return responder(especialista, tarea, relleno);
        }
        let palabras: Vec<&str> = tarea.referencia.split_whitespace().collect();
        let mitad = palabras.len().div_ceil(2);
        palabras
            .get(..mitad)
            .map_or_else(|| tarea.referencia.to_owned(), |trozo| trozo.join(" "))
    }

    /// `(k=1, calidad, voto)` para una tarea, puntuando todo con `juez`.
    fn resumir(
        tarea: &Tarea,
        respuestas: &[String],
        juez: impl Fn(&Tarea, &str) -> f32,
    ) -> (f64, f64, f64) {
        let primero = respuestas.first().map_or_else(String::new, Clone::clone);
        let mut mejor: Option<(usize, f32)> = None;
        for (indice, texto) in respuestas.iter().enumerate() {
            let nota = juez(tarea, texto);
            if mejor.is_none_or(|(_, actual)| nota > actual) {
                mejor = Some((indice, nota));
            }
        }
        let calidad = mejor.map_or_else(
            || primero.clone(),
            |(indice, _)| respuestas.get(indice).cloned().unwrap_or_default(),
        );
        let voto = votar(respuestas).map_or_else(
            || primero.clone(),
            |indice| respuestas.get(indice).cloned().unwrap_or_default(),
        );
        (
            f64::from(juez(tarea, &primero)),
            f64::from(juez(tarea, &calidad)),
            f64::from(juez(tarea, &voto)),
        )
    }

    #[test]
    fn con_respuestas_parciales_calidad_sigue_ganando_y_el_voto_sigue_perdiendo() {
        let juez_ref = ReferenceEvaluator::new();
        let mut banco = (0.0_f64, 0.0_f64, 0.0_f64);
        let mut referencia = (0.0_f64, 0.0_f64, 0.0_f64);
        for tarea in &TAREAS {
            let respuestas: Vec<String> = ESPECIALISTAS
                .iter()
                .map(|especialista| responder_parcial(*especialista, tarea, Relleno::Distinto))
                .collect();
            let con_banco = resumir(tarea, &respuestas, TaskSetEvaluator::puntuar);
            let con_ref = resumir(tarea, &respuestas, |t, s| {
                juez_ref.puntuar(t.prompt, s).unwrap_or_default()
            });
            banco.0 += con_banco.0;
            banco.1 += con_banco.1;
            banco.2 += con_banco.2;
            referencia.0 += con_ref.0;
            referencia.1 += con_ref.1;
            referencia.2 += con_ref.2;
        }
        let total = TAREAS.len() as f64;
        let banco = (banco.0 / total, banco.1 / total, banco.2 / total);
        let referencia = (
            referencia.0 / total,
            referencia.1 / total,
            referencia.2 / total,
        );

        println!("--- respuestas parciales (la mitad de la referencia) ---");
        println!("                        juez keywords   juez referencia");
        println!(
            "k=1                     {:.4}          {:.4}",
            banco.0, referencia.0
        );
        println!(
            "k=3 calidad             {:.4}          {:.4}",
            banco.1, referencia.1
        );
        println!(
            "k=3 voto                {:.4}          {:.4}",
            banco.2, referencia.2
        );

        assert!(
            banco.1 > banco.0 && referencia.1 > referencia.0,
            "calidad sigue ganando a k=1 aunque las respuestas esten a medias: \
             banco {} frente a {}, referencia {} frente a {}",
            banco.1,
            banco.0,
            referencia.1,
            referencia.0
        );
        assert!(
            (banco.2 - banco.0).abs() < 1e-9 && (referencia.2 - referencia.0).abs() < 1e-9,
            "el voto no consulta al juez: con tres textos distintos se queda con el primero, \
             banco {} frente a {}, referencia {} frente a {}",
            banco.2,
            banco.0,
            referencia.2,
            referencia.0
        );
    }
}
