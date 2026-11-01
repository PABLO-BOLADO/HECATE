//! Gate de no-regresión del router: **la puerta 19 de `verify.sh`**.
//!
//! # El fallo que este fichero existe para impedir
//!
//! La v3.6.2 midió que `utility_matching` rendía **0,4926** frente a **0,5918** de usar siempre la
//! mejor célula: el router restaba 0,0992. Eso no se detectó en el release que lo introdujo, sino
//! tres releases después. Ninguna puerta miraba el número que importaba.
//!
//! Este test es esa puerta. Corre en **menos de un segundo** (sólo lee el volcado, no llama a ningún
//! modelo) y falla con un mensaje explícito si la política de reparto rinde por debajo de la
//! constante.
//!
//! # Qué se comprueba exactamente
//!
//! Se evalúa `PoliticaDeRepartoConFallback` **tal como se despliega**: con la tabla de desvíos que
//! declare `examples/fallback-desvios.json` si existe, y vacía si no. Con la tabla vacía la política
//! es la constante y el gate pasa por construcción, que es el resultado honesto: en la v3.7.0 no hay
//! ningún desvío que sobreviva a la validación cruzada, así que la política correcta es no moverse.
//!
//! Cuando exista un artefacto de desvíos, este test es el que impide publicar una tabla que sobreajusta.

use std::collections::BTreeMap;
use std::path::PathBuf;

use mesh_quality::benchmark_quality::{Tarea, tokens};
use mesh_router::{PoliticaDeRepartoConFallback, Requisitos, comprobar_router};

fn ruta_volcado() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../../examples/emergence-raw-v2.json")
}

fn ruta_desvios() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../../examples/fallback-desvios.json")
}

/// Contención de palabras clave, el mismo juez que el resto de las mediciones.
fn puntuacion(tarea: &Tarea, respuesta: &str) -> f32 {
    if tarea.keywords.is_empty() {
        return 0.0;
    }
    let obtenidos: std::collections::BTreeSet<String> = tokens(respuesta).into_iter().collect();
    let encontrados = tarea
        .keywords
        .iter()
        .filter(|palabra| obtenidos.contains(&palabra.to_lowercase()))
        .count();
    encontrados as f32 / tarea.keywords.len() as f32
}

#[test]
fn la_politica_de_reparto_no_resta_respecto_de_la_mejor_celula() {
    let ruta = ruta_volcado();
    assert!(
        ruta.is_file(),
        "falta {}; el gate no puede verificar nada sin el volcado. Regeneralo con \
         `python scripts/measure-emergence.py --json examples/emergence-raw-v2.json`",
        ruta.display()
    );
    let datos: serde_json::Value =
        serde_json::from_str(&std::fs::read_to_string(&ruta).expect("el volcado se lee"))
            .expect("el volcado es JSON");
    let celdas: Vec<String> = datos["celdas"]
        .as_array()
        .expect("el volcado declara sus celdas")
        .iter()
        .map(|celda| {
            celda["id"]
                .as_str()
                .expect("cada celda tiene id")
                .to_owned()
        })
        .collect();

    // Matriz tarea × célula de puntuaciones.
    let mut matriz: BTreeMap<(String, String), f32> = BTreeMap::new();
    for fila in datos["filas"].as_array().expect("el volcado trae filas") {
        let id = fila["tarea"].as_str().expect("fila sin tarea");
        let Some(tarea) = mesh_quality::benchmark_quality::TAREAS
            .iter()
            .find(|candidata| candidata.id == id)
        else {
            continue;
        };
        let celda = fila["celda"].as_str().expect("fila sin celda").to_owned();
        let respuesta = fila["respuesta"].as_str().unwrap_or("");
        matriz.insert((id.to_owned(), celda), puntuacion(tarea, respuesta));
    }

    let tareas: Vec<&Tarea> = mesh_quality::benchmark_quality::TAREAS
        .iter()
        .filter(|tarea| matriz.contains_key(&(tarea.id.to_owned(), celdas[0].clone())))
        .collect();
    assert!(
        !tareas.is_empty(),
        "el volcado no cruza ninguna tarea del banco"
    );

    // La constante: la mejor célula por puntuación media.
    let media_de = |celda: &str| -> f32 {
        let suma: f32 = tareas
            .iter()
            .map(|tarea| matriz[&(tarea.id.to_owned(), celda.to_owned())])
            .sum();
        suma / tareas.len().max(1) as f32
    };
    let mejor = celdas
        .iter()
        .max_by(|a, b| media_de(a).total_cmp(&media_de(b)))
        .expect("hay células")
        .clone();
    let constante = media_de(&mejor);

    // La política, con los desvíos desplegados si existen.
    let mut politica = PoliticaDeRepartoConFallback::nueva(mejor.clone());
    let ruta_desvios = ruta_desvios();
    let mut desvios_cargados = 0_usize;
    if ruta_desvios.is_file() {
        let texto = std::fs::read_to_string(&ruta_desvios).expect("los desvíos se leen");
        let cargada: PoliticaDeRepartoConFallback =
            serde_json::from_str(&texto).expect("los desvíos son una política válida");
        desvios_cargados = cargada.desvios().len();
        politica = cargada;
    }

    let mut suma = 0.0_f32;
    for tarea in &tareas {
        let requisitos = Requisitos::estimar(tarea.prompt);
        let elegida = politica.elige(&requisitos).to_owned();
        suma += matriz[&(tarea.id.to_owned(), elegida)];
    }
    let fallback = suma / tareas.len() as f32;

    println!(
        "gate del router · constante ({mejor}) {constante:.4} · política {fallback:.4} · \
         desvíos declarados {desvios_cargados}"
    );

    if let Err(regresion) = comprobar_router(fallback, constante) {
        panic!(
            "ROUTER REGRESIVO: la política rinde {:.4} y la mejor célula constante {:.4} \
             (diferencia {:+.4}, margen permitido {}). No se puede etiquetar la release. \
             Tabla de desvíos: {} desvíos en {}.",
            regresion.fallback,
            regresion.constante,
            regresion.diferencia(),
            mesh_router::MARGEN_DE_REGRESION,
            desvios_cargados,
            ruta_desvios.display()
        );
    }
}
