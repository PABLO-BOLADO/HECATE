//! Mide el sesgo de longitud del juez que hoy decide en el camino de la petición.
//!
//! # La pregunta
//!
//! `MockEvaluator` puntúa `0,55 · longitud + 0,45 · cobertura_del_prompt`. Su docstring dice,
//! con honestidad, que esos pesos **no están medidos contra nada**. Este test los mide.
//!
//! La pregunta no es «¿premia la longitud?» —eso está en la fórmula y no hace falta medirlo— sino
//! **cuánto**: cuántas de las 140 tareas del banco las gana una respuesta que no dice nada pero
//! repite el enunciado, frente a la respuesta de referencia que sí contesta.
//!
//! # Por qué el loro y no una respuesta mala cualquiera
//!
//! Repetir el enunciado es el modo de fallo más común de un modelo pequeño y el que el propio
//! `quality.rs` usa como ejemplo en su documentación. Además es el adversario **óptimo** contra
//! este juez concreto: maximiza las dos componentes a la vez, porque rellena los 240 caracteres
//! y contiene todas las palabras significativas del prompt. Si el juez no distingue al loro de la
//! referencia, no distingue nada.
//!
//! # Qué NO se mide aquí
//!
//! No se mide si un juez mejor arreglaría el enrutado. Se mide el defecto del juez actual, que es
//! la condición previa para que cualquier resultado de la fase B signifique algo.

use std::fmt::Write as _;
use std::path::PathBuf;

use mesh_quality::benchmark_quality::{TAREAS, Tarea};
use mesh_quality::quality::{MockEvaluator, QualityEvaluator};

/// Longitud a la que el juez deja de premiar más texto.
const SATURACION: usize = 240;

/// Construye un «loro»: el enunciado repetido hasta pasar la saturación.
///
/// No inventa contenido: repite el prompt. Eso le da cobertura máxima de las palabras
/// significativas del prompt, que es exactamente lo que el juez premia.
fn loro(tarea: &Tarea) -> String {
    let mut texto = String::new();
    while texto.chars().count() < SATURACION + 20 {
        texto.push_str(tarea.prompt);
        texto.push(' ');
        if tarea.prompt.is_empty() {
            break;
        }
    }
    texto
}

/// Rellena la referencia con texto neutro hasta la saturación, sin cambiar su contenido.
///
/// Sirve para separar dos cosas que el juez mezcla: «la respuesta es buena» y «la respuesta es
/// larga». Si rellenar la referencia con paja cambia la nota, el juez está mirando la paja.
fn referencia_rellena(tarea: &Tarea) -> String {
    let mut texto = tarea.referencia.to_string();
    while texto.chars().count() < SATURACION {
        texto.push_str(" y ademas conviene senalar que");
    }
    texto
}

/// Correlación de Pearson entre dos series del mismo tamaño.
fn pearson(x: &[f64], y: &[f64]) -> f64 {
    assert_eq!(x.len(), y.len());
    let n = x.len() as f64;
    let media_x = x.iter().sum::<f64>() / n;
    let media_y = y.iter().sum::<f64>() / n;
    let mut numerador = 0.0;
    let mut varianza_x = 0.0;
    let mut varianza_y = 0.0;
    for (a, b) in x.iter().zip(y.iter()) {
        let dx = a - media_x;
        let dy = b - media_y;
        numerador += dx * dy;
        varianza_x += dx * dx;
        varianza_y += dy * dy;
    }
    let denominador = (varianza_x * varianza_y).sqrt();
    if denominador == 0.0 {
        0.0
    } else {
        numerador / denominador
    }
}

#[test]
fn el_loro_que_repite_el_enunciado_gana_a_la_referencia() {
    let juez = MockEvaluator::new();
    let mut gana_loro = 0usize;
    let mut empate = 0usize;
    let mut margen_total = 0.0f32;
    let mut peores: Vec<(f32, &str)> = Vec::new();

    for tarea in &TAREAS {
        if tarea.prompt.is_empty() || tarea.referencia.is_empty() {
            continue;
        }
        let nota_referencia = juez.score(tarea.prompt, tarea.referencia);
        let nota_loro = juez.score(tarea.prompt, &loro(tarea));
        let margen = nota_loro - nota_referencia;
        margen_total += margen;
        if margen > f32::EPSILON {
            gana_loro += 1;
            peores.push((margen, tarea.id));
        } else if margen.abs() <= f32::EPSILON {
            empate += 1;
        }
    }

    peores.sort_by(|a, b| b.0.partial_cmp(&a.0).unwrap_or(std::cmp::Ordering::Equal));
    let evaluadas = TAREAS.len();

    println!("tareas evaluadas: {evaluadas}");
    println!("el loro gana en: {gana_loro}");
    println!("empates: {empate}");
    println!(
        "margen medio a favor del loro: {:.4}",
        margen_total / evaluadas as f32
    );
    println!(
        "peores casos (margen, id): {:.3?}",
        &peores[..peores.len().min(5)]
    );

    // TEST DE CARACTERIZACION, no de correccion.
    //
    // Este test fija el defecto medido para que no desaparezca sin que nadie lo vea. Hoy el juez
    // es `0,55·longitud + 0,45·cobertura_del_prompt`, y eso hace que repetir el enunciado puntue
    // mas que contestarlo en las 140 tareas del banco.
    //
    // **Cuando el juez se arregle, este test fallara.** Y debe fallar: entonces hay que cambiar
    // la cifra fijada y, sobre todo, el signo de la comprobacion. Que una regresion se detecte es
    // el unico motivo por el que un numero viejo merece estar escrito en un assert.
    assert_eq!(
        gana_loro, evaluadas,
        "el defecto del juez ha cambiado: eran {evaluadas} de {evaluadas}. Revisar \
         docs/benchmarks/judge-length-bias.md antes de actualizar esta cifra"
    );
    assert_eq!(
        empate, 0,
        "aparecieron empates: el comportamiento ya no es el medido"
    );
}

#[test]
fn rellenar_la_referencia_con_paja_sube_la_nota() {
    let juez = MockEvaluator::new();
    let mut sube = 0usize;
    let mut suma = 0.0f32;

    for tarea in &TAREAS {
        if tarea.referencia.is_empty() {
            continue;
        }
        let corta = juez.score(tarea.prompt, tarea.referencia);
        let larga = juez.score(tarea.prompt, &referencia_rellena(tarea));
        let delta = larga - corta;
        suma += delta;
        if delta > f32::EPSILON {
            sube += 1;
        }
    }

    let evaluadas = TAREAS.len();
    println!("la misma respuesta, rellenada con paja, sube en {sube} de {evaluadas} tareas");
    println!("subida media: {:.4}", suma / evaluadas as f32);

    assert!(
        sube > 0,
        "si no subiera en ninguna, el juez sería insensible a la longitud"
    );
}

#[test]
fn la_longitud_explica_la_nota_mejor_que_nada() {
    let juez = MockEvaluator::new();
    let mut longitudes: Vec<f64> = Vec::new();
    let mut notas: Vec<f64> = Vec::new();

    for tarea in &TAREAS {
        for respuesta in [
            tarea.referencia.to_string(),
            loro(tarea),
            referencia_rellena(tarea),
            String::new(),
        ] {
            let nota = juez.score(tarea.prompt, &respuesta);
            longitudes.push(respuesta.chars().count() as f64);
            notas.push(f64::from(nota));
        }
    }

    let r = pearson(&longitudes, &notas);
    println!(
        "Pearson(longitud, nota) = {r:.4} sobre {} respuestas",
        notas.len()
    );
    println!("R² = {:.4}", r * r);

    // La fórmula da 0,55 de peso a la longitud, así que se ESPERA correlación alta. Lo que este
    // test impide es que alguien cambie los pesos y la correlación caiga sin que nadie lo note.
    assert!(
        r > 0.5,
        "la longitud debería explicar buena parte de la nota con los pesos actuales, y r = {r:.4}"
    );
}

// ------------------------------------------------------ exportación del conjunto de prueba

/// Escapa una cadena para meterla en un literal JSON. Sin `serde`, a propósito.
fn escapar(texto: &str) -> String {
    let mut salida = String::with_capacity(texto.len() + 8);
    for caracter in texto.chars() {
        match caracter {
            '"' => salida.push_str("\\\""),
            '\\' => salida.push_str("\\\\"),
            '\n' => salida.push_str("\\n"),
            '\r' => salida.push_str("\\r"),
            '\t' => salida.push_str("\\t"),
            c if (c as u32) < 0x20 => {
                let _ = write!(salida, "\\u{:04x}", c as u32);
            }
            c => salida.push(c),
        }
    }
    salida
}

/// Emite `examples/judge-probe.json`: 560 muestras con la nota del juez viejo ya calculada.
///
/// # Por qué se emite desde aquí
///
/// Las cuatro variantes de respuesta (`referencia`, `loro`, `rellena`, `vacia`) se construyen con
/// las funciones de arriba. Si el export viviera en otro fichero, esas funciones existirían dos
/// veces y podrían divergir — y entonces los cuatro jueces se compararían sobre textos distintos
/// sin que nadie lo notase. Escribiéndolo aquí, la comparación no puede mentir.
///
/// # Por qué incluye la nota del juez viejo
///
/// Para poder calcular el acuerdo entre jueces (ticket 7) sin reimplementar `MockEvaluator` en
/// Python. Una segunda implementación en otro lenguaje, sin comprobar contra la primera, es
/// exactamente el defecto que este repositorio ya pagó una vez.
#[test]
fn exportar_el_conjunto_de_prueba_para_los_jueces_de_python() {
    let juez = MockEvaluator::new();
    // El segundo juez que existe en el repositorio: puntúa por Jaccard contra la referencia y
    // devuelve `None` cuando la tarea no está en el banco. Se exporta su nota para que la
    // comparación de cuatro jueces (ticket 7) no deje fuera al que ya existe.
    let referencia = mesh_quality::reference::ReferenceEvaluator::new();
    let mut filas: Vec<String> = Vec::new();

    for tarea in &TAREAS {
        let variantes = [
            ("referencia", tarea.referencia.to_string()),
            ("loro", loro(tarea)),
            ("rellena", referencia_rellena(tarea)),
            ("vacia", String::new()),
        ];
        for (nombre, texto) in variantes {
            let nota = juez.score(tarea.prompt, &texto);
            let nota_ref = match referencia.puntuar(tarea.prompt, &texto) {
                Some(valor) => format!("{valor:.6}"),
                None => "null".to_string(),
            };
            filas.push(format!(
                "    {{\"id\": \"{}\", \"categoria\": \"{}\", \"variante\": \"{}\", \"longitud\": {}, \"nota_juez_viejo\": {:.6}, \"nota_reference_evaluator\": {}, \"prompt\": \"{}\", \"respuesta\": \"{}\"}}",
                escapar(tarea.id),
                tarea.categoria.as_str(),
                nombre,
                texto.chars().count(),
                nota,
                nota_ref,
                escapar(tarea.prompt),
                escapar(&texto)
            ));
        }
    }

    let mut json = String::from(
        "{\n  \"generado_por\": \"crates/core/mesh-quality/tests/judge_length_bias.rs\",\n",
    );
    let _ = writeln!(json, "  \"total\": {},", filas.len());
    json.push_str("  \"muestras\": [\n");
    json.push_str(&filas.join(",\n"));
    json.push_str("\n  ]\n}\n");

    assert_eq!(filas.len(), TAREAS.len() * 4);

    if std::env::var("HECATE_EMIT_TASKS").as_deref() == Ok("1") {
        let ruta =
            PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../../examples/judge-probe.json");
        std::fs::write(&ruta, json).expect("no se pudo escribir examples/judge-probe.json");
        println!("escrito {}", ruta.display());
    }
}
