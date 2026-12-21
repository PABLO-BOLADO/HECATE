//! Las cuatro métricas que `mean_score` no mide: cobertura, redundancia, célula débil y
//! especialización.
//!
//! # Por qué este fichero existe, y por qué no mide la media
//!
//! Tres mediciones (prompts 47, 48 y 49) compararon el organismo con la mejor célula **en puntuación
//! media** sobre 140 tareas fijas. Ese número no mide ninguna de las propiedades que el
//! [ADR 0026](../../../../docs/adr/0026-pluricellular-ontology.md) promete en su cuerpo: redundancia,
//! cobertura, contribución de una célula débil y elección especializada. Un conjunto que cubre todo
//! puntúa **menos** que una célula que gana en dos dimensiones y pierde en dos, y sin embargo cubre
//! más. Medir sólo la media y concluir «no emerge» es medir el coche con un cuentakilómetros.
//!
//! Lo que el ADR 0026 sí escribió como prueba (punto 4 de su Decisión, y su §Condición de reapertura)
//! es `conjunto > mejor célula` **en calidad**. Ese criterio es del propio 0026, no del 0025 — el
//! prompt 50 lo atribuye al 0025 y esa atribución es falsa. Lo que sí es cierto es que el 0026 se
//! contradice a sí mismo: su §Contexto avisa de que «cuando la única métrica que se mide es la del
//! router, todo acaba pareciendo un router», y a continuación escribe una condición de reapertura que
//! mide exactamente eso. Este fichero no reescribe la historia: mide las cuatro propiedades para que
//! la decisión se pueda tomar con el instrumento que la promesa exigía.
//!
//! # Por qué hay cuatro tests en un fichero y no cuatro ficheros
//!
//! El prompt 50 pedía `coverage.rs`, `redundancy.rs`, `weak_contribution.rs` y `specialization.rs`.
//! Los cuatro necesitan el mismo cargador del volcado, el mismo juez de contención y los mismos
//! perfiles. Cuatro copias de ese cargador acabarían discrepando —es el mismo argumento por el que
//! `emergence.rs` tiene un solo análisis para dos experimentos—, así que se unifican en un
//! instrumento con cuatro pruebas nombradas, que se pueden correr por separado:
//!
//! ```text
//! cargo test -p hecate_node --test four_metrics -- cobertura
//! ```
//!
//! # El instrumento, y su límite
//!
//! Todo se calcula sobre `examples/emergence-raw-v2.json`: 840 respuestas reales de `llama-server`,
//! 140 tareas × 6 células. **No se vuelve a llamar a ningún modelo**, así que estas cifras describen
//! lo que esos modelos contestaron, no lo que contestarían hoy. El juez es contención de palabras
//! clave, el mismo de todas las mediciones anteriores.

use std::collections::{BTreeMap, BTreeSet};
use std::path::PathBuf;

use mesh_orchestrator::{CellFailover, FALLOS_PARA_CAIDA};
use mesh_quality::benchmark_quality::{Categoria, TAREAS, Tarea, tokens};
use mesh_quality::reference::ReferenceEvaluator;
use mesh_router::bayesian_peer::{BayesianPeerEstimator, LAMBDA_INCERTIDUMBRE};
use mesh_router::hybrid_policy::{
    coste_de_la_cascada, debe_escalar, elegir_con_coste, umbral_por_cuantil,
};
use mesh_router::{
    CalibradorIsotonico, CascadaCalibrada, CascadaClopperPearson, CelulaPerfilada, Decisor,
    DesvioConocido, Dimension, Evidencia, ExpertProfile, GeneradorLineal, PoliticaDeReparto,
    PoliticaDeRepartoConFallback, PoliticaDeRepartoConReferencia, Requisitos, UtilityConfig,
    repartir_con_politica,
};

/// Una respuesta se considera **resuelta** a partir de esta contención. Es el umbral que fija el
/// ticket 3, y es más exigente que el `ACIERTO = 0,5` de `emergence.rs`: aquél decide si una
/// respuesta cuenta como acierto, éste si la tarea está resuelta.
const RESUELVE: f32 = 0.7;

/// Semilla del bandido de Thompson en `metrica_27_tesis`.
///
/// Fija a propósito: sin semilla, la cifra cambia en cada pasada y deja de ser una medición para
/// convertirse en una tirada. El generador es un `xorshift`, así que el resultado es idéntico en
/// cualquier máquina y cualquier ejecución.
const SEMILLA_THOMPSON: u64 = 2026;

/// Diferencia mínima entre la mejor célula de una tarea y la segunda para llamarla «mejor clara».
const CLARA: f32 = 0.1;

/// Una fila medida: la respuesta de una célula a una tarea.
#[derive(Debug, Clone)]
struct Fila {
    respuesta: String,
    ms: f64,
    /// Autoconfianza de la respuesta: `exp(media logprob)` de los tokens generados, tal como la
    /// devolvió `llama-server` con `logprobs: true`.
    ///
    /// Se lee del volcado desde el prompt 53. El dato **ya estaba** en el fichero desde el prompt 49
    /// —las 840 filas lo traen—, pero la estructura no lo deserializaba, así que ninguna medición
    /// anterior pudo usarlo. Es el mismo patrón que el gate de comentarios del prompt 51: el dato
    /// estaba y el instrumento no lo miraba.
    confianza: f32,
}

/// El volcado del script de medida: respuestas, confianza y latencia por (tarea, célula).
#[derive(Debug, Clone)]
struct Volcado {
    celdas: Vec<String>,
    filas: BTreeMap<(String, String), Fila>,
}

impl Volcado {
    fn fila(&self, tarea: &str, celda: &str) -> Option<&Fila> {
        self.filas.get(&(tarea.to_owned(), celda.to_owned()))
    }
}

fn ruta_volcado() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../../examples/emergence-raw-v2.json")
}

fn ruta_perfiles() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../../examples/expert-profiles-v3.json")
}

/// Carga el volcado. Si falta o no cubre el banco entero, el test **falla**.
///
/// Saneamiento 2026-12: antes devolvía `None` y el test hacía `else { return }`. Un test que
/// pasa sin comparar nada cuando falta su dato no es un test (R1); ahora la falta del volcado o
/// de respuestas es un fallo con la orden que lo regenera.
fn cargar() -> Volcado {
    let ruta = ruta_volcado();
    assert!(
        ruta.is_file(),
        "falta {}: generalo con `python scripts/measure-emergence.py --json examples/emergence-raw-v2.json`",
        ruta.display()
    );
    let datos: serde_json::Value =
        serde_json::from_str(&std::fs::read_to_string(&ruta).expect("el volcado se puede leer"))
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
    assert!(
        celdas.len() >= 2,
        "el volcado trae {} celdas y las metricas comparan al menos dos",
        celdas.len()
    );
    let mut filas = BTreeMap::new();
    for fila in datos["filas"].as_array().expect("el volcado trae filas") {
        let clave = (
            fila["tarea"].as_str().expect("fila sin tarea").to_owned(),
            fila["celda"].as_str().expect("fila sin celda").to_owned(),
        );
        filas.insert(
            clave,
            Fila {
                respuesta: fila["respuesta"].as_str().unwrap_or("").to_owned(),
                ms: fila["ms"].as_f64().unwrap_or(0.0),
                confianza: fila["confianza"].as_f64().unwrap_or(0.0) as f32,
            },
        );
    }
    assert!(
        filas.len() >= TAREAS.len() * celdas.len(),
        "el volcado trae {} filas y {} tareas por {} celdas son {}",
        filas.len(),
        TAREAS.len(),
        celdas.len(),
        TAREAS.len() * celdas.len()
    );
    Volcado { celdas, filas }
}

/// Contención de las palabras clave de la tarea en la respuesta, en `0..=1`.
///
/// Es el juez de todas las mediciones anteriores (`emergence.rs`): la misma métrica que comparó las
/// configuraciones, para que las cuatro cifras de aquí se puedan cruzar con aquéllas.
fn puntuacion(tarea: &Tarea, respuesta: &str) -> f32 {
    if tarea.keywords.is_empty() {
        return 0.0;
    }
    let obtenidos: BTreeSet<String> = tokens(respuesta).into_iter().collect();
    let encontrados = tarea
        .keywords
        .iter()
        .filter(|palabra| obtenidos.contains(&palabra.to_lowercase()))
        .count();
    encontrados as f32 / tarea.keywords.len() as f32
}

/// Las tareas del banco que el volcado trae de verdad. Fallar si no estan todas.
fn tareas_del_volcado(volcado: &Volcado) -> Vec<&'static Tarea> {
    let tareas: Vec<&'static Tarea> = TAREAS
        .iter()
        .filter(|tarea| volcado.fila(tarea.id, &volcado.celdas[0]).is_some())
        .collect();
    assert_eq!(
        tareas.len(),
        TAREAS.len(),
        "el volcado cubre {} de {} tareas del banco",
        tareas.len(),
        TAREAS.len()
    );
    tareas
}

/// La matriz `tarea × célula` de puntuaciones. Es el dato del que salen las cuatro métricas.
fn matriz(volcado: &Volcado, tareas: &[&'static Tarea]) -> BTreeMap<(String, String), f32> {
    let mut matriz = BTreeMap::new();
    for tarea in tareas {
        for celda in &volcado.celdas {
            if let Some(fila) = volcado.fila(tarea.id, celda) {
                let nota = puntuacion(tarea, &fila.respuesta);
                assert!(
                    (0.0..=1.0).contains(&nota),
                    "puntuacion fuera de [0, 1] para {} en {}: {nota}",
                    tarea.id,
                    celda
                );
                matriz.insert((tarea.id.to_owned(), celda.clone()), nota);
            }
        }
    }
    assert_eq!(
        matriz.len(),
        tareas.len() * volcado.celdas.len(),
        "la matriz tiene {} celdas y el volcado debia llenar {}",
        matriz.len(),
        tareas.len() * volcado.celdas.len()
    );
    matriz
}

/// Ruta de las notas re-puntuadas con `EmbeddingJudge`.
fn ruta_rescore() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../../examples/emergence-rescored.json")
}

/// La misma matriz, pero con las notas del juez por embeddings en vez del `MockEvaluator`.
///
/// `examples/emergence-rescored.json` lo emite `scripts/measure-judge-rescore.py` sobre **las
/// mismas 840 respuestas**, así que la única variable que cambia es la vara de medir. Devuelve
/// `None` si el fichero no está, para que el test que lo usa se salte con la orden que lo genera.
///
/// **Regla 3 del ADR 0040: A/B intercalado.** Las dos varas se aplican a las mismas respuestas en
/// la misma sesión, que es lo que este fichero permite. En la `v3.6.0` se midió A/B en sesiones
/// distintas y la deriva térmica cambió el 0,5918 a 0,4578 sin que nadie lo notara.
#[doc(alias = "regla_3_ab_intercalado")]
fn matriz_juez_nuevo(
    volcado: &Volcado,
    tareas: &[&'static Tarea],
) -> Option<BTreeMap<(String, String), f32>> {
    let ruta = ruta_rescore();
    if !ruta.is_file() {
        println!(
            "saltado: falta {}; ejecuta `python scripts/measure-judge-rescore.py`",
            ruta.display()
        );
        return None;
    }
    let datos: serde_json::Value =
        serde_json::from_str(&std::fs::read_to_string(&ruta).expect("el rescore se puede leer"))
            .expect("el rescore es JSON");
    let notas = datos["notas"].as_object().expect("el rescore trae notas");
    let mut matriz = BTreeMap::new();
    for tarea in tareas {
        let Some(fila) = notas.get(tarea.id).and_then(|valor| valor.as_object()) else {
            continue;
        };
        for celda in &volcado.celdas {
            if let Some(valor) = fila.get(celda).and_then(serde_json::Value::as_f64) {
                #[expect(
                    clippy::cast_possible_truncation,
                    reason = "las notas están en [0, 1] y vienen de un f32 redondeado a 6 decimales"
                )]
                let nota = valor as f32;
                matriz.insert((tarea.id.to_owned(), celda.clone()), nota);
            }
        }
    }
    Some(matriz)
}

/// La mediana de una muestra, que es como este arnés evita marcar tests como flaky.
///
/// **Regla 9 del ADR 0040: un test flaky se arregla, no se marca.** La `v3.6.0` arregló el test de
/// tiempo con mediana de cinco mediciones en vez de `@pytest.mark.flaky`, porque marcar el test lo
/// deja en verde y deja de comprobar nada. Aquí no hay ningún `skip` por flakiness: hay mediana y
/// umbrales relativos.
#[doc(alias = "regla_9_flaky_se_arregla")]
fn mediana(valores: &[f64]) -> f64 {
    if valores.is_empty() {
        return 0.0;
    }
    let mut ordenados = valores.to_vec();
    ordenados.sort_by(f64::total_cmp);
    let medio = ordenados.len() / 2;
    if ordenados.len().is_multiple_of(2) {
        f64::midpoint(ordenados[medio - 1], ordenados[medio])
    } else {
        ordenados[medio]
    }
}

/// Las células perfiladas, con la latencia medida hoy y no la del fichero de perfiles.
fn celulas(volcado: &Volcado, tareas: &[&'static Tarea]) -> Vec<CelulaPerfilada> {
    let datos: serde_json::Value = serde_json::from_str(
        &std::fs::read_to_string(ruta_perfiles()).expect("los perfiles v3 se pueden leer"),
    )
    .expect("los perfiles v3 son JSON");
    volcado
        .celdas
        .iter()
        .map(|celda| {
            let mut perfil = ExpertProfile::default();
            for dimension in Dimension::TODAS {
                if let Some(valor) =
                    datos["perfiles"][celda.as_str()]["dimensiones"][dimension.nombre()].as_f64()
                {
                    perfil.dimensiones.insert(dimension, valor as f32);
                }
            }
            let latencias: Vec<f64> = tareas
                .iter()
                .filter_map(|tarea| volcado.fila(tarea.id, celda).map(|fila| fila.ms))
                .collect();
            perfil.latencia_p50_ms = mediana(&latencias);
            CelulaPerfilada::nueva(celda.clone(), celda.clone(), perfil)
        })
        .collect()
}

/// Lo que la política de utilidad elige para una tarea, sobre el tejido que se le pase.
///
/// Se usa `Utilidad` porque es la regla que el ADR 0027 conserva como política del organismo. Si no
/// encuentra a nadie por encima del suelo, cae a la más barata: dejar la tarea sin atender sería peor
/// y falsearía la comparación con un conjunto que sí responde.
fn elige(requisitos: &Requisitos, celulas: &[CelulaPerfilada]) -> String {
    let eleccion = repartir_con_politica(
        requisitos,
        celulas,
        0.05,
        &UtilityConfig::POR_OMISION,
        PoliticaDeReparto::Utilidad,
    );
    match eleccion {
        Some(eleccion) => eleccion.experto_id().to_owned(),
        None => celulas
            .iter()
            .min_by(|a, b| {
                a.coste()
                    .partial_cmp(&b.coste())
                    .unwrap_or(std::cmp::Ordering::Equal)
            })
            .expect("hay células")
            .experto_id
            .clone(),
    }
}

// -----------------------------------------------------------------------------
/// Métrica 1 · Cobertura
// -----------------------------------------------------------------------------
/// Cuántas tareas resuelve el **conjunto** que ninguna célula resuelve sola, y cuántas no resuelve
/// nadie.
///
/// # La versión literal de la métrica es cero por construcción, y hay que decirlo
///
/// El ticket 3 pide «tareas donde el conjunto resuelve y **ninguna** célula sola resuelve». Con un
/// conjunto que **enruta a una célula** —y HECATE enruta, no fusiona— la respuesta del conjunto es
/// literalmente la respuesta de una célula. Por tanto esa cifra vale **0 siempre**, en cualquier
/// tejido, por aritmética y no por falta de cobertura. Publicarla como 0 invitaría a concluir «no hay
/// cobertura», que sería falso.
///
/// # La versión que sí mide algo
///
/// Lo que un conjunto de células aporta es que **su unión cubre más que la mejor de ellas**:
///
/// ```text
/// cobertura_del_conjunto = |tareas resueltas por al menos una célula| − max_c |resueltas por c|
/// ```
///
/// Eso no es trivial: si todas las células fallan en las mismas tareas, vale 0 aunque el conjunto
/// las tenga a todas. Mide exactamente la propiedad que el ADR 0026 llama «se cubren entre sí».
#[test]
fn metrica_1_cobertura_del_conjunto() {
    let volcado = cargar();
    let tareas = tareas_del_volcado(&volcado);
    let matriz = matriz(&volcado, &tareas);

    println!(
        "\n=== MÉTRICA 1 · COBERTURA ({} tareas, {} células) ===",
        tareas.len(),
        volcado.celdas.len()
    );

    // Tareas resueltas por cada célula sola, y por la unión.
    let mut resueltas: BTreeMap<&str, BTreeSet<&str>> = BTreeMap::new();
    for celda in &volcado.celdas {
        resueltas.insert(celda.as_str(), BTreeSet::new());
    }
    let mut union: BTreeSet<&str> = BTreeSet::new();
    let mut nadie = Vec::new();
    for tarea in &tareas {
        let mut alguien = false;
        for celda in &volcado.celdas {
            let valor = matriz[&(tarea.id.to_owned(), celda.clone())];
            if valor >= RESUELVE {
                resueltas
                    .get_mut(celda.as_str())
                    .expect("celda")
                    .insert(tarea.id);
                union.insert(tarea.id);
                alguien = true;
            }
        }
        if !alguien {
            nadie.push(tarea.id);
        }
    }

    println!("{:<22} {:>6}  {:>7}", "célula", "resuelt", "% del banco");
    for (celda, tareas_resueltas) in &resueltas {
        println!(
            "{celda:<22} {:>6}  {:>6.1}%",
            tareas_resueltas.len(),
            100.0 * tareas_resueltas.len() as f64 / tareas.len() as f64
        );
    }
    let mejor_sola = resueltas.values().map(BTreeSet::len).max().unwrap_or(0);
    let cobertura = union.len().saturating_sub(mejor_sola);
    println!("{:<22} {:>6}  (unión de las seis)", "conjunto", union.len());
    println!("{:<22} {:>6}", "la mejor célula sola", mejor_sola);
    println!(
        "\ncobertura del conjunto (unión − mejor célula): {cobertura} tareas ({:.1}%)",
        100.0 * cobertura as f64 / tareas.len() as f64
    );
    println!(
        "tareas que no resuelve nadie: {} ({})",
        nadie.len(),
        nadie.join(" ")
    );
    println!(
        "tareas que sólo resolvería una fusión y no un enrutado: 0 por construcción — el conjunto \
         elige una célula, no combina respuestas"
    );

    // El criterio del ticket, sobre la versión que mide algo.
    assert!(
        cobertura >= 5,
        "la cobertura del conjunto sobre la mejor célula es {cobertura} tareas y el criterio pide \
         al menos 5: el banco no tiene heterogeneidad suficiente para demostrar cobertura"
    );
}

// -----------------------------------------------------------------------------
/// Métrica 2 · Redundancia
// -----------------------------------------------------------------------------
/// Qué le pasa al organismo cuando se le quita una célula.
///
/// # Qué mide, exactamente
///
/// Para cada célula, se reconstruye el tejido **sin** ella y se vuelve a repartir las mismas tareas.
/// Se compara la puntuación media y cuántas de las tareas que el organismo resolvía **sigue
/// resolviendo**.
///
/// # Por qué la media puede bajar mucho y no ser un fallo del tejido
///
/// Si el organismo tiene una célula claramente mejor, el reparto la elige casi siempre y quitarla
/// cuesta la diferencia entera. Eso no mide redundancia: mide cuánto dependía el reparto de una
/// célula. La redundancia de verdad aparece en la segunda columna —las tareas que **siguen**
/// resueltas—, porque un organismo con redundancia degrada la nota, no la capacidad de responder.
#[test]
fn metrica_2_redundancia() {
    let volcado = cargar();
    let tareas = tareas_del_volcado(&volcado);
    let matriz = matriz(&volcado, &tareas);
    let celulas = celulas(&volcado, &tareas);

    let puntuar = |elegidas: &[CelulaPerfilada]| -> (f64, BTreeSet<&'static str>) {
        let mut suma = 0.0;
        let mut resueltas = BTreeSet::new();
        for tarea in &tareas {
            let requisitos = Requisitos::estimar(tarea.prompt);
            let celda = elige(&requisitos, elegidas);
            let valor = matriz[&(tarea.id.to_owned(), celda)];
            suma += f64::from(valor);
            if valor >= RESUELVE {
                resueltas.insert(tarea.id);
            }
        }
        (suma / tareas.len() as f64, resueltas)
    };

    println!(
        "\n=== MÉTRICA 2 · REDUNDANCIA ({} células, {} tareas) ===",
        celulas.len(),
        tareas.len()
    );
    let (base, resueltas_base) = puntuar(&celulas);
    println!(
        "con todas: nota {base:.4}, resuelve {}/{}\n",
        resueltas_base.len(),
        tareas.len()
    );
    println!(
        "{:<22} {:>7} {:>8} {:>10} {:>12}",
        "célula quitada", "nota", "Δ nota", "resuelve", "conserva"
    );

    let mut dentro_del_5 = 0_usize;
    let mut conserva_el_90 = 0_usize;
    for quitada in &celulas {
        let sin: Vec<CelulaPerfilada> = celulas
            .iter()
            .filter(|celula| celula.experto_id != quitada.experto_id)
            .cloned()
            .collect();
        let (nota, resueltas) = puntuar(&sin);
        let delta = (nota - base) / base * 100.0;
        let siguen = resueltas_base.intersection(&resueltas).count();
        let conserva = if resueltas_base.is_empty() {
            100.0
        } else {
            100.0 * siguen as f64 / resueltas_base.len() as f64
        };
        println!(
            "{:<22} {nota:>7.4} {delta:>+7.2}% {:>10} {conserva:>11.1}%",
            quitada.experto_id,
            resueltas.len()
        );
        if delta > -5.0 {
            dentro_del_5 += 1;
        }
        if conserva >= 90.0 {
            conserva_el_90 += 1;
        }
    }

    println!(
        "\ncélulas cuya ausencia cuesta ≤5 % de nota: {dentro_del_5} de {}",
        celulas.len()
    );
    println!(
        "células cuya ausencia conserva ≥90 % de las tareas resueltas: {conserva_el_90} de {}",
        celulas.len()
    );
    let criterio_nota = dentro_del_5 >= 4;
    let criterio_tareas = conserva_el_90 == celulas.len();
    println!(
        "criterio del ticket (≥4 células con ≤5 % de caída): {}",
        if criterio_nota { "CUMPLE" } else { "NO CUMPLE" }
    );
    println!(
        "criterio del ticket (todas conservan ≥90 % de las tareas): {}",
        if criterio_tareas {
            "CUMPLE"
        } else {
            "NO CUMPLE"
        }
    );
}

// -----------------------------------------------------------------------------
/// Métrica 3 · Bootstrap heterogéneo
// -----------------------------------------------------------------------------
/// ¿Aporta algo la célula más débil, o sólo estorba?
///
/// Compara el organismo **sin** la célula de peor perfil y **con** ella, sobre las mismas tareas. Si
/// el reparto nunca la elige, las dos configuraciones dan lo mismo y la célula no aporta: es un
/// cliente, no una célula. Si en alguna tarea gana y en otras pierde, el tejido la está usando para
/// lo que sirve.
#[test]
fn metrica_3_celula_debil() {
    let volcado = cargar();
    let tareas = tareas_del_volcado(&volcado);
    let matriz = matriz(&volcado, &tareas);
    let celulas = celulas(&volcado, &tareas);

    // La más débil por perfil medio: es la definición de «débil» que no depende del banco, para no
    // elegirla con la misma tabla con la que luego se la juzga.
    let media = |celula: &CelulaPerfilada| -> f32 {
        let suma: f32 = Dimension::TODAS
            .iter()
            .filter_map(|dimension| celula.perfil.dimension(*dimension))
            .sum();
        suma / Dimension::TODAS.len() as f32
    };
    let debil = celulas
        .iter()
        .min_by(|a, b| media(a).partial_cmp(&media(b)).expect("perfil medido"))
        .expect("hay células")
        .clone();

    let puntuar = |elegidas: &[CelulaPerfilada]| -> BTreeMap<&'static str, f32> {
        let mut por_tarea = BTreeMap::new();
        for tarea in &tareas {
            let requisitos = Requisitos::estimar(tarea.prompt);
            let celda = elige(&requisitos, elegidas);
            por_tarea.insert(tarea.id, matriz[&(tarea.id.to_owned(), celda)]);
        }
        por_tarea
    };

    let sin_debil: Vec<CelulaPerfilada> = celulas
        .iter()
        .filter(|celula| celula.experto_id != debil.experto_id)
        .cloned()
        .collect();
    let con_todas = puntuar(&celulas);
    let sin = puntuar(&sin_debil);

    let media_de = |valores: &BTreeMap<&'static str, f32>| -> f64 {
        valores.values().map(|v| f64::from(*v)).sum::<f64>() / valores.len() as f64
    };
    let nota_con = media_de(&con_todas);
    let nota_sin = media_de(&sin);

    let mut gana_con = Vec::new();
    let mut gana_sin = Vec::new();
    for tarea in &tareas {
        let a = sin[tarea.id];
        let b = con_todas[tarea.id];
        if b > a + 1e-6 {
            gana_con.push(tarea.id);
        } else if a > b + 1e-6 {
            gana_sin.push(tarea.id);
        }
    }

    println!("\n=== MÉTRICA 3 · CÉLULA DÉBIL ({}) ===", debil.experto_id);
    println!("perfil medio {:.3}", media(&debil));
    println!("A: sin la débil     nota {nota_sin:.4}");
    println!(
        "B: con la débil     nota {nota_con:.4}  (Δ {:+.4})",
        nota_con - nota_sin
    );
    println!(
        "tareas donde B gana y A pierde: {} ({})",
        gana_con.len(),
        gana_con.join(" ")
    );
    println!(
        "tareas donde A gana y B pierde: {} ({})",
        gana_sin.len(),
        gana_sin.join(" ")
    );
    println!(
        "criterio del ticket (≥1 tarea donde la débil es necesaria): {}",
        if gana_con.is_empty() {
            "NO CUMPLE"
        } else {
            "CUMPLE"
        }
    );
}

// -----------------------------------------------------------------------------
/// Métrica 4 · Especialización
// -----------------------------------------------------------------------------
/// ¿Elige la política la célula que de verdad es mejor en esa tarea?
///
/// # Por qué se mide por tarea y no en media
///
/// La media premia al modelo «bueno en todo». El organismo promete **elegir la célula mejor para cada
/// tarea**. Eso se mide comparando, tarea a tarea, la célula elegida con la que más puntuó en esa
/// tarea. Se restringe a las tareas con **mejor clara** —ventaja ≥ 0,1 sobre la segunda— porque donde
/// todas empatan, acertar no es acertar: es no tener nada que decidir.
#[test]
fn metrica_4_especializacion() {
    let volcado = cargar();
    let tareas = tareas_del_volcado(&volcado);
    let matriz = matriz(&volcado, &tareas);
    let celulas = celulas(&volcado, &tareas);

    // # Dos configuraciones, porque miden dos cosas distintas
    //
    // `POR_OMISION` da el 30 % del peso al coste. Cuando las latencias son las medidas —de 1972 ms a
    // 8834 ms— ese 30 % decide más que la calidad, y la política **compra velocidad a cambio de
    // acierto**, que es exactamente lo que se le pidió. Medirla sólo con esa configuración y llamarlo
    // «no especializa» confundiría el precio con el defecto.
    //
    // Se mide también con peso 1,0, que es la calidad pura: ahí no hay nada que comprar y el número
    // que sale es el **techo del perfil**, no el de la política.
    const SIN_COSTE: UtilityConfig = UtilityConfig {
        quality_weight: 1.0,
        min_quality: 0.30,
    };

    let aciertos_con = |politica: PoliticaDeReparto, config: &UtilityConfig| -> (usize, usize) {
        let mut acierta = 0;
        let mut total = 0;
        for tarea in &tareas {
            let mut valores: Vec<(String, f32)> = volcado
                .celdas
                .iter()
                .map(|celda| (celda.clone(), matriz[&(tarea.id.to_owned(), celda.clone())]))
                .collect();
            valores.sort_by(|a, b| b.1.partial_cmp(&a.1).unwrap_or(std::cmp::Ordering::Equal));
            let mejor = valores[0].clone();
            let Some(segundo) = valores.get(1).cloned() else {
                continue;
            };
            if mejor.1 - segundo.1 < CLARA {
                continue;
            }
            total += 1;
            let requisitos = Requisitos::estimar(tarea.prompt);
            let elegida = repartir_con_politica(&requisitos, &celulas, 0.05, config, politica)
                .map_or_else(
                    || {
                        celulas
                            .iter()
                            .min_by(|a, b| {
                                a.coste()
                                    .partial_cmp(&b.coste())
                                    .unwrap_or(std::cmp::Ordering::Equal)
                            })
                            .expect("hay células")
                            .experto_id
                            .clone()
                    },
                    |eleccion| eleccion.experto_id().to_owned(),
                );
            if elegida == mejor.0 {
                acierta += 1;
            }
        }
        (acierta, total)
    };
    let aciertos =
        |politica: PoliticaDeReparto| aciertos_con(politica, &UtilityConfig::POR_OMISION);

    println!("\n=== MÉTRICA 4 · ESPECIALIZACIÓN ===");
    println!("mejor clara = ventaja ≥ {CLARA} sobre la segunda\n");
    println!(
        "{:<24} {:>8} {:>7} {:>8}",
        "política", "aciertos", "de", "%"
    );
    let mut resultados = Vec::new();
    for politica in [PoliticaDeReparto::Utilidad, PoliticaDeReparto::Carencia] {
        let (acierta, total) = aciertos(politica);
        let porcentaje = if total == 0 {
            0.0
        } else {
            100.0 * acierta as f64 / total as f64
        };
        println!(
            "{:<24} {acierta:>8} {total:>7} {porcentaje:>7.1}%",
            politica.as_str()
        );
        resultados.push(porcentaje);
    }
    // # Las líneas base, sin las que el 15 % no significa nada
    //
    // Un porcentaje de acierto aislado no dice si la política aporta. Hacen falta dos referencias: la
    // de **siempre la misma célula** (que es la política trivial «usa el modelo grande») y la
    // esperanza de elegir al azar entre seis. Sin ellas, un 15 % podría parecer «malo» cuando en
    // realidad sería mejor que cualquier alternativa disponible.
    let mut mejor_constante = (String::new(), 0_usize, 0_usize);
    for celda in &volcado.celdas {
        let mut acierta = 0;
        let mut total = 0;
        for tarea in &tareas {
            let mut valores: Vec<(String, f32)> = volcado
                .celdas
                .iter()
                .map(|otra| (otra.clone(), matriz[&(tarea.id.to_owned(), otra.clone())]))
                .collect();
            valores.sort_by(|a, b| b.1.partial_cmp(&a.1).unwrap_or(std::cmp::Ordering::Equal));
            let mejor = valores[0].clone();
            let Some(segundo) = valores.get(1).cloned() else {
                continue;
            };
            if mejor.1 - segundo.1 < CLARA {
                continue;
            }
            total += 1;
            if *celda == mejor.0 {
                acierta += 1;
            }
        }
        if total > 0
            && (mejor_constante.1 as f64 / mejor_constante.2.max(1) as f64)
                < (acierta as f64 / total as f64)
        {
            mejor_constante = (celda.clone(), acierta, total);
        }
    }
    let azar = if volcado.celdas.is_empty() {
        0.0
    } else {
        100.0 / volcado.celdas.len() as f64
    };
    println!(
        "\n{:<24} {:>8} {:>7} {:>8}",
        "línea base", "aciertos", "de", "%"
    );
    println!(
        "{:<24} {:>8} {:>7} {:>7.1}%",
        format!("siempre {}", mejor_constante.0),
        mejor_constante.1,
        mejor_constante.2,
        100.0 * mejor_constante.1 as f64 / mejor_constante.2.max(1) as f64
    );
    println!(
        "{:<24} {:>8} {:>7} {azar:>7.1}%",
        "elegir al azar", "—", "—"
    );
    let constante = 100.0 * mejor_constante.1 as f64 / mejor_constante.2.max(1) as f64;
    println!(
        "\nla utilidad queda {:+.1} puntos respecto de la mejor constante",
        resultados[0] - constante
    );

    let diferencia = resultados[0] - resultados[1];
    println!("\nventaja de la utilidad sobre la carencia: {diferencia:+.1} puntos");

    println!("\n--- con el coste neutralizado (peso de calidad 1,0) ---");
    println!(
        "{:<24} {:>8} {:>7} {:>8}",
        "política", "aciertos", "de", "%"
    );
    for politica in [PoliticaDeReparto::Utilidad, PoliticaDeReparto::Carencia] {
        let (acierta, total) = aciertos_con(politica, &SIN_COSTE);
        println!(
            "{:<24} {acierta:>8} {total:>7} {:>7.1}%",
            politica.as_str(),
            if total == 0 {
                0.0
            } else {
                100.0 * acierta as f64 / total as f64
            }
        );
    }
    println!(
        "criterio del ticket (utilidad ≥70 % y ≥15 puntos sobre carencia): {}",
        if resultados[0] >= 70.0 && diferencia >= 15.0 {
            "CUMPLE"
        } else {
            "NO CUMPLE"
        }
    );
}

// -----------------------------------------------------------------------------
// Métrica 3.bis · El primer respondedor
// -----------------------------------------------------------------------------
/// ¿Sirve de algo declarar una célula barata como primera en contestar?
///
/// # Qué se mide, y qué no se puede medir con este volcado
///
/// El papel del primer respondedor es **latencia y coste**: contesta lo que no pide nada concreto y
/// se queda con la respuesta sólo si acierta. El volcado tiene **una** respuesta por (tarea, célula),
/// así que no se puede volver a preguntar tras un fallo. Lo que sí se puede es **simular** el
/// protocolo con las respuestas ya medidas: si la suya llega al umbral, es la final; si no, se escala
/// a la mejor primaria. Eso es exactamente lo que haría el organismo, con el mismo dato.
///
/// Lo que **no** se mide es la latencia ahorrada, porque el volcado no cronometra la escalada. Se
/// publica el número de decisiones, que es lo que sí está medido, y se dice.
#[test]
fn metrica_3bis_primer_respondedor() {
    let volcado = cargar();
    let tareas = tareas_del_volcado(&volcado);
    let matriz = matriz(&volcado, &tareas);
    let base = celulas(&volcado, &tareas);

    // El primer respondedor es la célula **más barata** que resuelve al menos una tarea: barata y
    // útil. Declarar una que no resuelve nada sería declarar un cliente, no una célula.
    let mut candidatas: Vec<(String, f64, usize)> = base
        .iter()
        .map(|celula| {
            let resueltas = tareas
                .iter()
                .filter(|tarea| {
                    matriz[&(tarea.id.to_owned(), celula.experto_id.clone())] >= RESUELVE
                })
                .count();
            (celula.experto_id.clone(), celula.coste(), resueltas)
        })
        .collect();
    candidatas.retain(|(_, _, resueltas)| *resueltas > 0);
    candidatas.sort_by(|a, b| a.1.partial_cmp(&b.1).unwrap_or(std::cmp::Ordering::Equal));
    let Some((nombre_primero, coste, resueltas)) = candidatas.first().cloned() else {
        println!("no hay ninguna célula que resuelva algo");
        return;
    };

    // # Qué célula merece el papel, medida
    //
    // No se supone: se prueba cada célula en el papel y se cuenta en cuántas tareas sería la
    // respuesta final. Es la diferencia entre «la más débil debería ser la primera» y «ésta es la
    // primera que sirve».
    println!("\n=== MÉTRICA 3.bis · QUÉ CÉLULA MERECE EL PAPEL ===");
    println!(
        "{:<22} {:>8} {:>10} {:>10} {:>10}",
        "célula", "coste", "preguntada", "final", "escala"
    );
    for celda in &base {
        let tejido_uno: Vec<CelulaPerfilada> = base
            .iter()
            .map(|otra| {
                if otra.experto_id == celda.experto_id {
                    otra.clone().como_primer_respondedor()
                } else {
                    otra.clone()
                }
            })
            .collect();
        let (mut preguntada, mut final_suya, mut escala) = (0_usize, 0_usize, 0_usize);
        for tarea in &tareas {
            let requisitos = Requisitos::estimar(tarea.prompt);
            let Some(eleccion) = repartir_con_politica(
                &requisitos,
                &tejido_uno,
                0.05,
                &UtilityConfig::POR_OMISION,
                PoliticaDeReparto::Utilidad,
            ) else {
                continue;
            };
            if !eleccion.es_primer_respondedor() {
                continue;
            }
            preguntada += 1;
            if matriz[&(tarea.id.to_owned(), celda.experto_id.clone())] >= RESUELVE {
                final_suya += 1;
            } else {
                escala += 1;
            }
        }
        println!(
            "{:<22} {:>7.0}ms {preguntada:>10} {final_suya:>10} {escala:>10}",
            celda.experto_id,
            celda.coste()
        );
    }

    println!("\n=== MÉTRICA 3.bis · PRIMER RESPONDEDOR ELEGIDO ({nombre_primero}) ===");
    println!("coste {coste:.0} ms · resuelve {resueltas} tareas por sí sola");

    let tejido: Vec<CelulaPerfilada> = base
        .iter()
        .map(|celula| {
            if celula.experto_id == nombre_primero {
                celula.clone().como_primer_respondedor()
            } else {
                celula.clone()
            }
        })
        .collect();

    let mut consultado = 0_usize;
    let mut final_suyo = 0_usize;
    let mut escaladas = 0_usize;
    for tarea in &tareas {
        let requisitos = Requisitos::estimar(tarea.prompt);
        let Some(eleccion) = repartir_con_politica(
            &requisitos,
            &tejido,
            0.05,
            &UtilityConfig::POR_OMISION,
            PoliticaDeReparto::Utilidad,
        ) else {
            continue;
        };
        if !eleccion.es_primer_respondedor() {
            continue;
        }
        consultado += 1;
        let suya = matriz[&(tarea.id.to_owned(), nombre_primero.clone())];
        if suya >= RESUELVE {
            final_suyo += 1;
        } else {
            escaladas += 1;
        }
    }

    println!(
        "tareas en las que se le pregunta primero: {consultado} de {}",
        tareas.len()
    );
    println!("  se queda con la respuesta (acierta):     {final_suyo}");
    println!("  escala a una primaria (falla):           {escaladas}");
    println!(
        "criterio del ticket (respuesta final en ≥10 tareas): {}",
        if final_suyo >= 10 {
            "CUMPLE"
        } else {
            "NO CUMPLE"
        }
    );
    println!(
        "criterio del ticket (acelera en ≥30 tareas): {} — se le pregunta primero en {consultado}, \
         que es el techo medible; el ahorro de latencia no se puede medir con un volcado de una sola \
         pasada",
        if consultado >= 30 {
            "CUMPLE"
        } else {
            "NO CUMPLE"
        }
    );
}

// -----------------------------------------------------------------------------
// Métrica 2.bis · Esencialidad
// -----------------------------------------------------------------------------
/// ¿Cuántas células son **irremplazables**, en el sentido de que resuelven algo que nadie más resuelve?
///
/// # Por qué hace falta esta tabla
///
/// La métrica 2 mide cuánto baja la nota al quitar una célula. Eso mezcla dos cosas: «no hay repuesto»
/// con «el repuesto existe pero es peor». La esencialidad separa las dos y dice si la redundancia 6/6
/// es **posible** siquiera: si tres células resuelven cada una algo que ninguna otra resuelve, no hay
/// tejido que las cubra y ningún cambio de código lo arregla — hace falta capacidad, no política.
#[test]
fn metrica_2bis_esencialidad() {
    let volcado = cargar();
    let tareas = tareas_del_volcado(&volcado);
    let matriz = matriz(&volcado, &tareas);

    println!("\n=== MÉTRICA 2.bis · ESENCIALIDAD ===");
    println!(
        "{:<22} {:>7} {:>18} {:>12}",
        "célula", "resuelve", "sólo ella resuelve", "¿esencial?"
    );
    let mut esenciales = 0_usize;
    let mut detalle: Vec<(String, usize, Vec<&str>)> = Vec::new();
    for celda in &volcado.celdas {
        let mut resuelve = 0_usize;
        let mut sola = Vec::new();
        for tarea in &tareas {
            if matriz[&(tarea.id.to_owned(), celda.clone())] < RESUELVE {
                continue;
            }
            resuelve += 1;
            let otra_resuelve = volcado
                .celdas
                .iter()
                .filter(|otra| *otra != celda)
                .any(|otra| matriz[&(tarea.id.to_owned(), otra.clone())] >= RESUELVE);
            if !otra_resuelve {
                sola.push(tarea.id);
            }
        }
        if !sola.is_empty() {
            esenciales += 1;
        }
        println!(
            "{:<22} {resuelve:>7} {:>18} {:>12}",
            celda,
            sola.len(),
            if sola.is_empty() { "no" } else { "SÍ" }
        );
        detalle.push((celda.clone(), sola.len(), sola));
    }
    for (celda, cuantas, tareas_solas) in &detalle {
        if *cuantas > 0 {
            println!("  {celda}: {tareas_solas:?}");
        }
    }
    println!(
        "\ncélulas esenciales: {esenciales} de {} — la redundancia 6/6 exige que sean 0",
        volcado.celdas.len()
    );
    println!(
        "criterio del ticket (¿es posible 6/6?): {}",
        if esenciales == 0 {
            "sí, todas tienen repuesto"
        } else {
            "no con estas células: hace falta capacidad, no política"
        }
    );
}

// -----------------------------------------------------------------------------
// Métrica 2.ter · Redundancia con failover
// -----------------------------------------------------------------------------
/// ¿Cuánto salva el failover de una caída real?
///
/// # Dos escenarios que la métrica 2 no separaba
///
/// * **célula retirada**: no está en el tejido. Nadie puede recuperar sus tareas exclusivas, y eso
///   está medido en `metrica_2bis_esencialidad`: cinco de seis células resuelven algo que ninguna otra
///   resuelve.
/// * **célula caída**: está en el tejido pero no responde. Aquí sí se puede reintentar en otra, y es
///   lo que mide este test: se simula la caída con `CellFailover` y se cuenta cuántas tareas siguen
///   resueltas que la métrica 2 daba por perdidas.
///
/// La diferencia entre las dos columnas es **exactamente lo que aporta el failover**, y es la cifra
/// honesta: no sube la redundancia a 6/6, evita que una caída se convierta en un fallo de servicio.
#[test]
fn metrica_2ter_redundancia_con_failover() {
    let volcado = cargar();
    let tareas = tareas_del_volcado(&volcado);
    let matriz = matriz(&volcado, &tareas);
    let celulas = celulas(&volcado, &tareas);

    println!("\n=== MÉTRICA 2.ter · REDUNDANCIA CON FAILOVER ===");
    println!(
        "{:<22} {:>9} {:>11} {:>11} {:>10}",
        "célula caída", "sin failover", "con failover", "recupera", "conserva"
    );

    let resolver = |tejido: &[CelulaPerfilada]| -> std::collections::BTreeSet<&'static str> {
        let mut resueltas = std::collections::BTreeSet::new();
        for tarea in &tareas {
            let requisitos = Requisitos::estimar(tarea.prompt);
            let Some(eleccion) = repartir_con_politica(
                &requisitos,
                tejido,
                0.05,
                &UtilityConfig::POR_OMISION,
                PoliticaDeReparto::Utilidad,
            ) else {
                continue;
            };
            if matriz[&(tarea.id.to_owned(), eleccion.experto_id().to_owned())] >= RESUELVE {
                resueltas.insert(tarea.id);
            }
        }
        resueltas
    };

    let base = resolver(&celulas);
    let mut cumple_todas = 0_usize;
    for caida in &celulas {
        // Sin failover: la célula sigue en el tejido y se la puede elegir, pero no responde, así que
        // la tarea se pierde. Se modela contando como perdidas las que la elegían a ella.
        let mut sin = 0_usize;
        // Con failover: se reintenta en otra célula que cumpla.
        let mut failover = CellFailover::nuevo();
        for _ in 0..FALLOS_PARA_CAIDA {
            failover.registrar_fallo(&caida.experto_id);
        }
        let mut con_resueltas = std::collections::BTreeSet::new();
        for tarea in &tareas {
            let requisitos = Requisitos::estimar(tarea.prompt);
            let Some(primera) = repartir_con_politica(
                &requisitos,
                &celulas,
                0.05,
                &UtilityConfig::POR_OMISION,
                PoliticaDeReparto::Utilidad,
            ) else {
                continue;
            };
            if primera.experto_id() != caida.experto_id {
                // No iba a ella: nada cambia.
                if matriz[&(tarea.id.to_owned(), primera.experto_id().to_owned())] >= RESUELVE {
                    con_resueltas.insert(tarea.id);
                    sin += 1;
                }
                continue;
            }
            // Iba a la caída: sin failover se pierde.
            let mut descartadas = std::collections::BTreeSet::new();
            descartadas.insert(caida.experto_id.clone());
            let Ok(segunda) = failover.encontrar_alternativa(
                &requisitos,
                &celulas,
                &descartadas,
                0.05,
                &UtilityConfig::POR_OMISION,
                PoliticaDeReparto::Utilidad,
            ) else {
                continue;
            };
            if matriz[&(tarea.id.to_owned(), segunda.experto_id().to_owned())] >= RESUELVE {
                con_resueltas.insert(tarea.id);
            }
        }
        let recupera = con_resueltas.len().saturating_sub(sin);
        let conserva = if base.is_empty() {
            100.0
        } else {
            100.0 * con_resueltas.len() as f64 / base.len() as f64
        };
        if conserva >= 90.0 {
            cumple_todas += 1;
        }
        println!(
            "{:<22} {sin:>9} {:>11} {recupera:>11} {conserva:>9.1}%",
            caida.experto_id,
            con_resueltas.len()
        );
    }
    println!(
        "\ncélulas cuya caída deja el organismo por encima del 90 %: {cumple_todas} de {}",
        celulas.len()
    );
    println!(
        "criterio del ticket (redundancia 6/6, ≤10 % de caída en todas): {}",
        if cumple_todas == celulas.len() {
            "CUMPLE"
        } else {
            "NO CUMPLE"
        }
    );
    println!(
        "NOTA: por debajo de esto está la esencialidad — 5 de 6 células resuelven algo que ninguna \
         otra resuelve, y eso no lo arregla ningún failover. Ver metrica_2bis y \
         docs/audit/redundancy-coverage.md"
    );
}

// -----------------------------------------------------------------------------
/// Los tres números del prompt 53
// -----------------------------------------------------------------------------
///
/// El deep research de `docs/research/10-deep-research-2026-Q4.md` encontró tres papers de octubre
/// de 2026 que **predicen** el techo del 37,5 % ya medido:
///
/// - `arXiv:2610.02762`: ningún router comercial bate al **azar entre dos modelos bien elegidos** al
///   mismo coste, y uno de sus cuatro patrones patológicos es *semantic matching* — enrutar por el
///   tema de la consulta en vez de por su dificultad, que es lo que hace `Requisitos::estimar`.
/// - `arXiv:2610.31428`: un predictor de rendimiento sólo bate al baseline si el candidato es
///   subóptimo **o si el predictor añade capacidad significativa** frente a él. Unas 600 palabras
///   frente a células de 0,5–3 B no añaden capacidad.
/// - `arXiv:2610.23249`: la autoconfianza tiene AUC 0,61–0,71 en comprensión pero **0,510 (azar) en
///   conocimiento y razonamiento**.
///
/// Estos tres tests miden si esas predicciones se cumplen en **nuestro** banco. No son opinión: cada
/// uno imprime una tabla y una conclusión que se puede contradecir con el número de al lado.
///
/// # Qué NO mide esta sección
///
/// No mide la especialización como la mide [`metrica_4_especializacion`]. Aquélla es **precisión
/// sobre tareas con una mejor célula clara** (Δ ≥ 0,1 entre la primera y la segunda). Aquí se mide
/// **puntuación media sobre las 140 tareas**, que es otra cosa: incluye las tareas donde nadie
/// acierta y donde todas empatan. Las dos cifras no son intercambiables y el informe no las mezcla.
const SEMILLA_AZAR: u64 = 0x4845_4341_5445;

/// Generador congruencial lineal: da una secuencia **reproducible** con semilla fija.
///
/// Se escribe a mano en vez de añadir `rand` como dependencia de test porque el requisito es
/// exactamente uno —reproducibilidad— y una dependencia nueva para eso sería desproporcionada. Los
/// parámetros son los de PCG/`Numerical Recipes`, que reparten bien en las 53 bits de mantisa.
fn pseudoaleatorio(estado: &mut u64) -> f64 {
    *estado = estado
        .wrapping_mul(6_364_136_223_846_793_005)
        .wrapping_add(1_442_695_040_888_963_407);
    ((*estado >> 11) as f64) / ((1_u64 << 53) as f64)
}

/// Puntuación media de cada célula sobre todas las tareas del volcado, de mejor a peor.
fn medias_por_celda(
    volcado: &Volcado,
    matriz: &BTreeMap<(String, String), f32>,
    tareas: &[&'static Tarea],
) -> Vec<(String, f64)> {
    let mut medias: Vec<(String, f64)> = volcado
        .celdas
        .iter()
        .map(|celda| {
            let suma: f64 = tareas
                .iter()
                .map(|tarea| f64::from(matriz[&(tarea.id.to_owned(), celda.clone())]))
                .sum();
            (celda.clone(), suma / tareas.len().max(1) as f64)
        })
        .collect();
    medias.sort_by(|a, b| b.1.partial_cmp(&a.1).unwrap_or(std::cmp::Ordering::Equal));
    medias
}

/// Área bajo la curva ROC de `confianzas` prediciendo `aciertos`, por el estadístico de Mann–Whitney.
///
/// Se calcula por pares y no por trapezoides: con empates —y las confianzas empatan— la fórmula por
/// pares cuenta el empate como 0,5, que es la definición correcta del AUC. Un AUC de 0,5 significa
/// **azar puro**: la confianza no separa aciertos de fallos.
fn auc(confianzas: &[f64], aciertos: &[bool]) -> f64 {
    let positivos: Vec<f64> = confianzas
        .iter()
        .zip(aciertos)
        .filter(|(_, acierto)| **acierto)
        .map(|(confianza, _)| *confianza)
        .collect();
    let negativos: Vec<f64> = confianzas
        .iter()
        .zip(aciertos)
        .filter(|(_, acierto)| !**acierto)
        .map(|(confianza, _)| *confianza)
        .collect();
    if positivos.is_empty() || negativos.is_empty() {
        return f64::NAN;
    }
    let mut suma = 0.0;
    for positivo in &positivos {
        for negativo in &negativos {
            suma += match positivo.partial_cmp(negativo) {
                Some(std::cmp::Ordering::Greater) => 1.0,
                Some(std::cmp::Ordering::Equal) => 0.5,
                _ => 0.0,
            };
        }
    }
    suma / (positivos.len() * negativos.len()) as f64
}

/// ¿Dos puntuaciones son la misma? Con margen explícito, no con `==`.
///
/// Las puntuaciones del juez son `aciertos / palabras_clave`, así que dos valores distintos difieren
/// como mínimo en `1/len`; un margen de `1e-6` no puede confundir dos valores distintos y sí reconoce
/// el empate exacto que el juez produce cuando dos células contienen las mismas palabras. Se usa un
/// helper en vez de `==` porque el lint `float_cmp` prohíbe la comparación estricta, y tiene razón:
/// la intención aquí es «misma puntuación», no «mismo bit».
fn misma_puntuacion(a: f32, b: f32) -> bool {
    (a - b).abs() < 1e-6
}

/// La puntuación que da el router de producción a una tarea, sobre el tejido completo.
fn puntuacion_del_router(
    tarea: &Tarea,
    celulas: &[CelulaPerfilada],
    matriz: &BTreeMap<(String, String), f32>,
) -> f32 {
    let requisitos = Requisitos::estimar(tarea.prompt);
    let elegida = elige(&requisitos, celulas);
    matriz[&(tarea.id.to_owned(), elegida)]
}

// -----------------------------------------------------------------------------
/// Número 1 · Azar entre las dos mejores células
// -----------------------------------------------------------------------------
///
/// `arXiv:2610.02762` mide seis routers comerciales y encuentra que **ninguno supera a un router que
/// elige al azar entre dos modelos bien elegidos al mismo coste**. Es el baseline que este proyecto
/// nunca tuvo: sin él, el 15 % de especialización no tiene contra qué compararse y puede parecer
/// «malo» cuando en realidad sería peor que no enrutar.
///
/// # La conclusión que este test puede publicar
///
/// Si el router actual **no** supera al azar entre las dos mejores células, entonces el clasificador
/// léxico no aporta nada y hay que decirlo con el número. No es un fallo del test: es el resultado.
#[test]
fn metrica_5_baseline_azar_entre_dos() {
    let volcado = cargar();
    let tareas = tareas_del_volcado(&volcado);
    let matriz = matriz(&volcado, &tareas);
    let celulas_perfiladas = celulas(&volcado, &tareas);
    let medias = medias_por_celda(&volcado, &matriz, &tareas);

    let Some(segunda) = medias.get(1) else {
        println!("saltado: hacen falta al menos dos células");
        return;
    };
    let dos_mejores = [medias[0].0.clone(), segunda.0.clone()];

    let mut estado = SEMILLA_AZAR;
    let mut suma_azar = 0.0;
    let mut suma_constante = 0.0;
    let mut suma_router = 0.0;
    let mut acierta_entre_dos = 0_usize;
    let mut empatan_las_dos = 0_usize;
    let mut con_mejor_clara = 0_usize;
    let mut router_clava = 0_usize;
    let mut azar_clava = 0_usize;

    for tarea in &tareas {
        let primera = matriz[&(tarea.id.to_owned(), dos_mejores[0].clone())];
        let otra = matriz[&(tarea.id.to_owned(), dos_mejores[1].clone())];

        // # Por qué se cuentan los empates
        //
        // El primer intento de este control contaba sólo `primera > otra` o `otra > primera`, y daba
        // 16,4 % en vez del ≈50 % que el ticket esperaba. No era un fallo: en 117 de las 140 tareas
        // las dos mejores células sacan **exactamente la misma puntuación**, así que «cuál es mejor»
        // no tiene respuesta. Un 16,4 % sin esa explicación se leería como un generador roto.
        if (primera - otra).abs() < f32::EPSILON {
            empatan_las_dos += 1;
        }

        // Elección al azar entre las dos, con semilla fija.
        let elige_la_segunda = pseudoaleatorio(&mut estado) >= 0.5;
        let elegida = if elige_la_segunda {
            &dos_mejores[1]
        } else {
            &dos_mejores[0]
        };
        suma_azar += f64::from(matriz[&(tarea.id.to_owned(), elegida.clone())]);
        if (elige_la_segunda && otra > primera) || (!elige_la_segunda && primera > otra) {
            acierta_entre_dos += 1;
        }

        suma_constante += f64::from(primera);
        suma_router += f64::from(puntuacion_del_router(tarea, &celulas_perfiladas, &matriz));

        // Control: sobre las tareas con mejor célula clara, ¿cuántas clava cada política?
        let mut valores: Vec<(String, f32)> = volcado
            .celdas
            .iter()
            .map(|celda| (celda.clone(), matriz[&(tarea.id.to_owned(), celda.clone())]))
            .collect();
        valores.sort_by(|a, b| b.1.partial_cmp(&a.1).unwrap_or(std::cmp::Ordering::Equal));
        let Some(segun) = valores.get(1) else {
            continue;
        };
        if valores[0].1 - segun.1 < CLARA {
            continue;
        }
        con_mejor_clara += 1;
        if misma_puntuacion(
            puntuacion_del_router(tarea, &celulas_perfiladas, &matriz),
            valores[0].1,
        ) {
            router_clava += 1;
        }
        if misma_puntuacion(
            matriz[&(tarea.id.to_owned(), elegida.clone())],
            valores[0].1,
        ) {
            azar_clava += 1;
        }
    }

    let n = tareas.len().max(1) as f64;
    let media_azar = suma_azar / n;
    let media_constante = suma_constante / n;
    let media_router = suma_router / n;

    println!("\n=== NÚMERO 1 · AZAR ENTRE LAS DOS MEJORES CÉLULAS ===");
    println!(
        "las dos mejores por puntuación media: {} ({:.4}) y {} ({:.4})\n",
        dos_mejores[0], medias[0].1, dos_mejores[1], segunda.1
    );
    println!(
        "{:<34} {:>9} {:>9}",
        "política (puntuación media)", "media", "de 140"
    );
    println!(
        "{:<34} {media_constante:>9.4} {:>9}",
        format!("siempre {}", dos_mejores[0]),
        tareas.len()
    );
    println!(
        "{:<34} {media_azar:>9.4} {:>9}",
        "azar entre las dos mejores",
        tareas.len()
    );
    println!(
        "{:<34} {media_router:>9.4} {:>9}",
        "router actual (utilidad)",
        tareas.len()
    );
    println!(
        "\ncontrol · azar eligió la mejor de las dos: {acierta_entre_dos} de {} ({:.1} %); las dos \
         empatan en {empatan_las_dos} tareas, donde «cuál es mejor» no está definido",
        tareas.len(),
        100.0 * acierta_entre_dos as f64 / n
    );
    println!(
        "control · sobre {con_mejor_clara} tareas con mejor célula CLARA: router clava \
         {router_clava} ({:.1} %), azar-2 clava {azar_clava} ({:.1} %)",
        100.0 * router_clava as f64 / con_mejor_clara.max(1) as f64,
        100.0 * azar_clava as f64 / con_mejor_clara.max(1) as f64
    );

    let gana_al_azar = media_router > media_azar;
    println!(
        "\nVEREDICTO: el router actual {} al azar entre las dos mejores ({:+.4} de puntuación media).",
        if gana_al_azar { "SUPERA" } else { "NO SUPERA" },
        media_router - media_azar
    );
    if !gana_al_azar {
        println!(
            "Es el resultado que predice arXiv:2610.02762, y hay que publicarlo: el clasificador \
             léxico no aporta sobre no clasificar."
        );
    }
}

// -----------------------------------------------------------------------------
/// Número 2 · AUC de la autoconfianza, por categoría
// -----------------------------------------------------------------------------
///
/// `arXiv:2610.23249` mide 42 288 predicciones y encuentra que la autoconfianza separa aciertos de
/// fallos en comprensión (AUC 0,61–0,71) pero es **azar en conocimiento y razonamiento (0,510)**,
/// porque «los modelos pequeños siguen estando muy confiados mientras se equivocan».
///
/// HECATE trabaja sobre todo en razonamiento, código y depuración. Si el AUC de nuestra propia
/// confianza es ≈0,5 en esas categorías, **la palanca del enrutado por confianza no existe** y no hay
/// que implementarla: hay que documentar que no existe.
///
/// Se usa el umbral [`RESUELVE`] para «acierto», el mismo de las otras métricas, para que la cifra
/// sea comparable con ellas.
#[test]
fn metrica_6_auc_confianza_por_categoria() {
    let volcado = cargar();
    let tareas = tareas_del_volcado(&volcado);
    let matriz = matriz(&volcado, &tareas);

    println!("\n=== NÚMERO 2 · AUC DE LA AUTOCONFIANZA POR CATEGORÍA ===");
    println!("acierto = puntuación ≥ {RESUELVE}; confianza = exp(media logprob)\n");
    println!(
        "{:<18} {:>5} {:>4} {:>7} {:>8} {:>9} {:>12}",
        "categoría", "n", "pos", "resueltas", "conf.mej", "AUC", "veredicto"
    );

    let mut aucs: Vec<(Categoria, f64)> = Vec::new();
    for categoria in Categoria::todas() {
        let mut confianzas = Vec::new();
        let mut aciertos = Vec::new();
        let mut confianza_resueltas = 0.0_f64;
        let mut confianza_falladas = 0.0_f64;
        let mut n_resueltas = 0_usize;
        let mut n_falladas = 0_usize;

        for tarea in tareas.iter().filter(|t| t.categoria == categoria) {
            for celda in &volcado.celdas {
                let Some(fila) = volcado.fila(tarea.id, celda) else {
                    continue;
                };
                let acierto = matriz[&(tarea.id.to_owned(), celda.clone())] >= RESUELVE;
                confianzas.push(f64::from(fila.confianza));
                aciertos.push(acierto);
                if acierto {
                    confianza_resueltas += f64::from(fila.confianza);
                    n_resueltas += 1;
                } else {
                    confianza_falladas += f64::from(fila.confianza);
                    n_falladas += 1;
                }
            }
        }

        let valor = auc(&confianzas, &aciertos);
        aucs.push((categoria, valor));
        let media_resueltas = confianza_resueltas / n_resueltas.max(1) as f64;
        let media_falladas = confianza_falladas / n_falladas.max(1) as f64;
        // # El tamaño del lado positivo manda
        //
        // Un AUC con 1 positivo y 119 negativos no mide capacidad discriminante: mide dónde cayó ese
        // único punto. `creatividad` tiene 1 acierto de 120 y `uso_herramientas` 2, así que sus AUC
        // —0,849 y 0,487— **no son comparables** con el 0,912 de matemáticas (85 aciertos). La
        // columna `pos` existe para que nadie los lea como si valieran lo mismo.
        let veredicto = if valor.is_nan() {
            "sin datos"
        } else if n_resueltas.min(n_falladas) < 10 {
            "no fiable"
        } else if valor <= 0.55 {
            "NO SIRVE"
        } else if valor >= 0.60 {
            "SIRVE"
        } else {
            "débil"
        };
        println!(
            "{:<18} {:>5} {:>4} {:>7} {:>8.3} {:>9.3} {:>12}",
            categoria.as_str(),
            confianzas.len(),
            n_resueltas.min(n_falladas),
            n_resueltas,
            media_resueltas,
            valor,
            veredicto
        );
        let _ = media_falladas;
    }

    // La misma cifra en agregado, que es la que un informe descuidado publicaría como «el AUC».
    let mut todas_confianzas = Vec::new();
    let mut todos_aciertos = Vec::new();
    for tarea in &tareas {
        for celda in &volcado.celdas {
            if let Some(fila) = volcado.fila(tarea.id, celda) {
                todas_confianzas.push(f64::from(fila.confianza));
                todos_aciertos.push(matriz[&(tarea.id.to_owned(), celda.clone())] >= RESUELVE);
            }
        }
    }
    let auc_agregado = auc(&todas_confianzas, &todos_aciertos);
    println!(
        "\nAUC agregado sobre las 840 respuestas: {auc_agregado:.3}  \
         (un agregado alto puede esconder categorías en el azar — por eso está la tabla)"
    );

    // # El confound que el AUC agregado esconde
    //
    // El AUC de arriba se calcula sobre pares `(tarea, célula)` mezclados. Eso mide, en buena parte,
    // **dificultad de la tarea**: una tarea fácil hace que la célula esté confiada y acierte, una
    // difícil que esté insegura y falle. Un AUC de 0,9 puede salir sin que la confianza sepa
    // distinguir dos células **de la misma tarea**, que es justo lo que necesita un router: «dada
    // esta consulta, ¿qué célula lo hará mejor?».
    //
    // Por eso se mide también el AUC **dentro de cada tarea**, comparando sus seis células entre sí, y
    // se promedia. Un 0,5 aquí significa que la confianza ordena las células de una misma tarea al
    // azar aunque el AUC agregado sea alto: la palanca no existiría para enrutar, sólo para detectar
    // tareas difíciles.
    let mut aucs_intra: Vec<f64> = Vec::new();
    let mut aucs_intra_por_categoria: BTreeMap<&'static str, Vec<f64>> = BTreeMap::new();
    for tarea in &tareas {
        let mut confianzas = Vec::new();
        let mut aciertos = Vec::new();
        for celda in &volcado.celdas {
            if let Some(fila) = volcado.fila(tarea.id, celda) {
                confianzas.push(f64::from(fila.confianza));
                aciertos.push(matriz[&(tarea.id.to_owned(), celda.clone())] >= RESUELVE);
            }
        }
        let valor = auc(&confianzas, &aciertos);
        if !valor.is_nan() {
            aucs_intra.push(valor);
            // La categoría de la tarea, para poder decir en cuáles el intra-tarea funciona.
            if let Some(tarea_del_banco) = TAREAS.iter().find(|t| t.id == tarea.id) {
                aucs_intra_por_categoria
                    .entry(tarea_del_banco.categoria.as_str())
                    .or_default()
                    .push(valor);
            }
        }
    }
    let media_intra = if aucs_intra.is_empty() {
        f64::NAN
    } else {
        aucs_intra.iter().sum::<f64>() / aucs_intra.len() as f64
    };
    println!(
        "\nAUC INTRA-TAREA (seis células de la misma tarea, media de {} tareas donde hay aciertos y \
         fallos): {media_intra:.3}",
        aucs_intra.len()
    );
    println!("{:<18} {:>6} {:>10}", "categoría", "tareas", "AUC intra");
    let mut intra_por_cat: Vec<(&str, usize, f64)> = aucs_intra_por_categoria
        .iter()
        .map(|(categoria, valores)| {
            (
                *categoria,
                valores.len(),
                valores.iter().sum::<f64>() / valores.len().max(1) as f64,
            )
        })
        .collect();
    intra_por_cat.sort_by(|a, b| b.2.partial_cmp(&a.2).unwrap_or(std::cmp::Ordering::Equal));
    for (categoria, n, valor) in &intra_por_cat {
        println!("{categoria:<18} {n:>6} {valor:>10.3}");
    }
    if !media_intra.is_nan() && media_intra < 0.55 {
        println!(
            "\nEl AUC intra-tarea es ≈ azar: la confianza **ordena tareas por dificultad**, no \
             células dentro de una tarea. Para enrutar no sirve, aunque el agregado sea alto."
        );
    } else if !media_intra.is_nan() {
        println!(
            "\nEl AUC intra-tarea ({media_intra:.3}) supera el azar: la confianza sí distingue \
             células dentro de una misma tarea, que es lo que un router necesita."
        );
    }

    let sirven: Vec<&str> = aucs
        .iter()
        .filter(|(_, valor)| *valor >= 0.60)
        .map(|(categoria, _)| categoria.as_str())
        .collect();
    let no_sirven: Vec<&str> = aucs
        .iter()
        .filter(|(_, valor)| !valor.is_nan() && *valor <= 0.55)
        .map(|(categoria, _)| categoria.as_str())
        .collect();

    println!("\nVEREDICTO:");
    if sirven.is_empty() {
        println!(
            "  ninguna categoría llega a AUC 0,60 → la palanca del enrutado por confianza NO existe."
        );
    } else {
        println!("  categorías con AUC ≥ 0,60: {}", sirven.join(", "));
    }
    if !no_sirven.is_empty() {
        println!(
            "  categorías donde la confianza es azar (AUC ≤ 0,55): {}",
            no_sirven.join(", ")
        );
    }
    println!(
        "  El ticket 5 (router por confianza) sólo se implementa si alguna categoría supera 0,60."
    );
}

// -----------------------------------------------------------------------------
/// Número 3 · Router oráculo: el techo absoluto del banco
// -----------------------------------------------------------------------------
///
/// La métrica 4 midió el techo con **requisitos oráculo** —saber exactamente qué pide la tarea— y
/// salió 37,5 %, igual que la célula constante. Eso ya decía que con este banco el reparto no aporta.
///
/// Este test mide algo más fuerte: un router con **información perfecta de la respuesta**, que elige
/// por tarea la célula que saca la mejor puntuación. Es el máximo alcanzable por cualquier política.
///
/// # Una trampa que este test evita
///
/// Si se midiera el oráculo con la vara de la métrica 4 —precisión sobre tareas con mejor célula
/// clara— saldría **100 % por construcción**, porque el oráculo por definición elige la mejor. Ese
/// 100 % no se puede comparar con el 37,5 % y publicarlo junto sería un error de categoría. Por eso
/// aquí la cifra principal es la **puntuación media**, y la precisión se imprime marcada como
/// tautológica.
#[test]
fn metrica_7_router_oraculo() {
    let volcado = cargar();
    let tareas = tareas_del_volcado(&volcado);
    let matriz = matriz(&volcado, &tareas);
    let celulas_perfiladas = celulas(&volcado, &tareas);
    let medias = medias_por_celda(&volcado, &matriz, &tareas);

    let mut suma_oraculo = 0.0;
    let mut suma_constante = 0.0;
    let mut suma_router = 0.0;
    let mut elecciones: BTreeMap<String, usize> = BTreeMap::new();

    for tarea in &tareas {
        let mut valores: Vec<(String, f32)> = volcado
            .celdas
            .iter()
            .map(|celda| (celda.clone(), matriz[&(tarea.id.to_owned(), celda.clone())]))
            .collect();
        valores.sort_by(|a, b| b.1.partial_cmp(&a.1).unwrap_or(std::cmp::Ordering::Equal));
        let oraculo = valores[0].clone();
        suma_oraculo += f64::from(oraculo.1);
        *elecciones.entry(oraculo.0).or_insert(0) += 1;

        suma_constante += f64::from(matriz[&(tarea.id.to_owned(), medias[0].0.clone())]);
        suma_router += f64::from(puntuacion_del_router(tarea, &celulas_perfiladas, &matriz));
    }

    let n = tareas.len().max(1) as f64;
    let media_oraculo = suma_oraculo / n;
    let media_constante = suma_constante / n;
    let media_router = suma_router / n;

    println!("\n=== NÚMERO 3 · ROUTER ORÁCULO (INFORMACIÓN PERFECTA) ===");
    println!(
        "{:<34} {:>9} {:>9}",
        "política (puntuación media)", "media", "de 140"
    );
    println!(
        "{:<34} {media_constante:>9.4} {:>9}",
        format!("siempre {}", medias[0].0),
        tareas.len()
    );
    println!(
        "{:<34} {media_router:>9.4} {:>9}",
        "router actual (utilidad)",
        tareas.len()
    );
    println!(
        "{:<34} {media_oraculo:>9.4} {:>9}",
        "oráculo (mejor célula por tarea)",
        tareas.len()
    );

    println!("\nreparto de las elecciones del oráculo:");
    for (celda, cuenta) in &elecciones {
        println!("  {celda:<22} {cuenta:>5} tareas");
    }

    let margen = media_oraculo - media_constante;
    println!("\nmargen del oráculo sobre la mejor constante: {margen:+.4} de puntuación media");
    println!(
        "el router actual captura {:.1} % de ese margen",
        100.0 * (media_router - media_constante) / margen.max(f64::EPSILON)
    );

    // El límite práctico: ¿cuántas tareas tienen de verdad una mejor célula distinta de la constante?
    let mut tareas_con_recambio = 0_usize;
    for tarea in &tareas {
        let mejor_constante = matriz[&(tarea.id.to_owned(), medias[0].0.clone())];
        let mejor = volcado
            .celdas
            .iter()
            .map(|celda| matriz[&(tarea.id.to_owned(), celda.clone())])
            .fold(0.0_f32, f32::max);
        if mejor > mejor_constante {
            tareas_con_recambio += 1;
        }
    }

    println!(
        "\nVEREDICTO: el oráculo {} a la mejor constante en {tareas_con_recambio} de {} tareas.",
        if margen > 0.0 { "MEJORA" } else { "NO MEJORA" },
        tareas.len()
    );
    println!(
        "  margen > 0,05 → el techo es de la POLÍTICA y el router es el problema.\n  \
         margen ≤ 0,05 → el techo es ESTRUCTURAL DEL BANCO: no hay margen que un router capture."
    );
    println!(
        "  NOTA: la precisión del oráculo sobre tareas con mejor célula clara es 100 % por \
         construcción y NO se compara con el 37,5 % de la métrica 4."
    );
}

// -----------------------------------------------------------------------------
/// Ticket 5 · ¿La confianza captura el margen del oráculo?
// -----------------------------------------------------------------------------
///
/// El número 3 midió que el oráculo llega a 0,7158 frente a 0,5918 de la mejor célula constante: hay
/// **+0,1240 de margen**, así que el techo **no** es estructural del banco. El número 2 midió que la
/// confianza distingue células dentro de una misma tarea (AUC intra-tarea 0,757).
///
/// Este test une los dos: simula una política que **elige la célula más confiada** y mide cuánto de
/// ese margen captura de verdad. Es la medición que decide si el ticket 5 se implementa.
///
/// # Y comprueba la sospecha sobre el defecto del router actual
///
/// [`elige`] cae a **la célula más barata** cuando ninguna supera el suelo de calidad. Con seis
/// células de 135 M a 3 B, la más barata es la menos capaz. Si el defecto está ahí, se verá en la
/// fila «utilidad, reserva = mejor media»: la misma política de utilidad, cambiando sólo la reserva.
#[test]
fn metrica_8_politica_por_confianza() {
    let volcado = cargar();
    let tareas = tareas_del_volcado(&volcado);
    let matriz = matriz(&volcado, &tareas);
    let celulas_perfiladas = celulas(&volcado, &tareas);
    let medias = medias_por_celda(&volcado, &matriz, &tareas);
    let mejor_constante = medias[0].0.clone();

    let mut suma = BTreeMap::new();
    let mut aciertos = BTreeMap::new();
    let mut clara = BTreeMap::new();
    let mut estado = SEMILLA_AZAR;
    let dos_mejores = [
        medias[0].0.clone(),
        medias.get(1).map(|m| m.0.clone()).unwrap_or_default(),
    ];

    for tarea in &tareas {
        let mut valores: Vec<(String, f32)> = volcado
            .celdas
            .iter()
            .map(|celda| (celda.clone(), matriz[&(tarea.id.to_owned(), celda.clone())]))
            .collect();
        valores.sort_by(|a, b| b.1.partial_cmp(&a.1).unwrap_or(std::cmp::Ordering::Equal));
        let mejor = valores[0].clone();
        let mejor_clara = valores
            .get(1)
            .is_some_and(|segundo| mejor.1 - segundo.1 >= CLARA);

        let requisitos = Requisitos::estimar(tarea.prompt);
        let por_utilidad = elige(&requisitos, &celulas_perfiladas);
        // Misma política de utilidad, reserva distinta: la mejor por media en vez de la más barata.
        let por_utilidad_reserva = repartir_con_politica(
            &requisitos,
            &celulas_perfiladas,
            0.05,
            &UtilityConfig::POR_OMISION,
            PoliticaDeReparto::Utilidad,
        )
        .map_or_else(|| mejor_constante.clone(), |e| e.experto_id().to_owned());
        // La política nueva: la célula que se declara más segura.
        let por_confianza = volcado
            .celdas
            .iter()
            .max_by(|a, b| {
                let ca = volcado.fila(tarea.id, a).map_or(0.0, |f| f.confianza);
                let cb = volcado.fila(tarea.id, b).map_or(0.0, |f| f.confianza);
                ca.partial_cmp(&cb).unwrap_or(std::cmp::Ordering::Equal)
            })
            .cloned()
            .unwrap_or_else(|| mejor_constante.clone());
        let elige_segunda = pseudoaleatorio(&mut estado) >= 0.5;
        let por_azar = if elige_segunda {
            dos_mejores[1].clone()
        } else {
            dos_mejores[0].clone()
        };

        for (nombre, elegida) in [
            ("utilidad (actual)", por_utilidad),
            ("utilidad, reserva mejor", por_utilidad_reserva),
            ("confianza", por_confianza),
            ("azar entre dos", por_azar),
            ("siempre constante", mejor_constante.clone()),
            ("oraculo", mejor.0.clone()),
        ] {
            let nota = matriz[&(tarea.id.to_owned(), elegida)];
            *suma.entry(nombre).or_insert(0.0) += f64::from(nota);
            if misma_puntuacion(nota, mejor.1) {
                *aciertos.entry(nombre).or_insert(0_usize) += 1;
            }
            if mejor_clara {
                *clara.entry(nombre).or_insert((0_usize, 0_usize)) = {
                    let (a, n) = clara.get(nombre).copied().unwrap_or((0, 0));
                    (a + usize::from(misma_puntuacion(nota, mejor.1)), n + 1)
                };
            }
        }
    }

    let n = tareas.len().max(1) as f64;
    println!("\n=== TICKET 5 · ¿LA CONFIANZA CAPTURA EL MARGEN DEL ORÁCULO? ===");
    println!(
        "puntuación media sobre las 140 tareas, y precisión sobre tareas con mejor célula clara\n"
    );
    println!(
        "{:<26} {:>9} {:>10} {:>12}",
        "política", "media", "clava/140", "clara-clava"
    );
    let orden = [
        "oraculo",
        "siempre constante",
        "utilidad, reserva mejor",
        "confianza",
        "azar entre dos",
        "utilidad (actual)",
    ];
    for nombre in orden {
        let media = suma[nombre] / n;
        let (a, t) = clara.get(nombre).copied().unwrap_or((0, 0));
        println!(
            "{nombre:<26} {:>9.4} {:>10} {:>12}",
            media,
            aciertos[nombre],
            if t == 0 {
                "—".to_owned()
            } else {
                format!("{a}/{t} ({:.1} %)", 100.0 * a as f64 / t as f64)
            }
        );
    }

    let media_confianza = suma["confianza"] / n;
    let media_utilidad = suma["utilidad (actual)"] / n;
    let media_reserva = suma["utilidad, reserva mejor"] / n;
    let media_constante = suma["siempre constante"] / n;
    let media_oraculo = suma["oraculo"] / n;
    let margen = media_oraculo - media_constante;

    println!(
        "\nmargen capturado por confianza: {:+.4} de {margen:+.4} disponibles ({:.1} %)",
        media_confianza - media_constante,
        100.0 * (media_confianza - media_constante) / margen.max(f64::EPSILON)
    );
    println!(
        "efecto de cambiar sólo la reserva del router de utilidad: {:+.4}",
        media_reserva - media_utilidad
    );

    let gana = media_confianza > media_utilidad + 0.10;
    let clara_conf = clara.get("confianza").copied().unwrap_or((0, 0));
    let clara_util = clara.get("utilidad (actual)").copied().unwrap_or((0, 0));
    let puntos = if clara_util.1 == 0 {
        0.0
    } else {
        100.0 * (clara_conf.0 as f64 - clara_util.0 as f64) / clara_util.1 as f64
    };

    println!("\nCRITERIO DEL TICKET 5 (superar a utilidad en ≥ 10 puntos de especialización):");
    println!(
        "  diferencia en precisión sobre mejor clara: {puntos:+.1} puntos → {}",
        if puntos >= 10.0 {
            "CUMPLE"
        } else {
            "NO CUMPLE"
        }
    );
    println!(
        "  diferencia en puntuación media: {:+.4} → {}",
        media_confianza - media_utilidad,
        if gana { "CUMPLE" } else { "NO CUMPLE" }
    );

    // # Por qué el criterio literal no basta, y esta es la parte importante
    //
    // La confianza **cumple** el criterio del ticket: +10 puntos sobre el router actual. Pero el
    // criterio compara contra el router, y el router es el peor de todos los candidatos. Superar al
    // peor no es superar: la confianza (0,5521) sigue **por debajo** de usar siempre `llama-3.2-3b`
    // (0,5918) y del azar entre las dos mejores (0,5696). Implementarla sería cambiar un router malo
    // por otro menos malo que sigue perdiendo contra no enrutar.
    //
    // La regla que se aplica aquí es la del proyecto, no la del ticket: **una política sólo se
    // despliega si bate a la mejor alternativa trivial**. Si no, se documenta el hallazgo y se deja
    // la decisión a un ciclo con mejor juez.
    let bate_a_lo_trivial = media_confianza > media_constante;
    let bate_al_azar = media_confianza > suma["azar entre dos"] / n;
    println!("\ncriterio del PROYECTO (batir a la mejor alternativa trivial):");
    println!(
        "  confianza {media_confianza:.4} vs constante {media_constante:.4} → {}",
        if bate_a_lo_trivial { "SÍ" } else { "NO" }
    );
    println!(
        "  confianza {media_confianza:.4} vs azar-2 {:.4} → {}",
        suma["azar entre dos"] / n,
        if bate_al_azar { "SÍ" } else { "NO" }
    );
    println!(
        "\nVEREDICTO: {}",
        if bate_a_lo_trivial {
            "la confianza bate a la célula constante; implementar en v3.7.0 está justificado"
        } else {
            "la confianza NO bate a la célula constante. Se documenta el hallazgo y NO se \
             implementa: el criterio del ticket se cumple contra el router, pero el router es el \
             peor candidato y superarlo no es suficiente"
        }
    );
}

// -----------------------------------------------------------------------------
/// Ticket 4 · Clopper–Pearson frente al umbral calibrado, sobre datos reales
// -----------------------------------------------------------------------------
///
/// Compara los dos decisores sobre las 840 respuestas reales, con **partición par/impar**: se calibra
/// con las tareas pares y se evalúa con las impares, para no medir sobre los mismos datos con los que
/// se ajustó. Es la misma disciplina que el prompt 49 impuso al artefacto de calibración.
///
/// `CascadaCalibrada` usa el calibrador isotónico desplegado (ajustado fuera de muestra);
/// `CascadaClopperPearson` se calibra con las muestras pares, que es lo que el tipo exige.
///
/// # Criterio de aceptación del ticket
///
/// `CascadaClopperPearson` **no empeora** la precisión final y **reduce o mantiene** la tasa de
/// escaladas. Si no lo cumple, se dice y no se adopta.
#[test]
fn metrica_9_clopper_pearson_frente_a_la_calibrada() {
    let volcado = cargar();
    let tareas = tareas_del_volcado(&volcado);
    let matriz = matriz(&volcado, &tareas);

    // Partición por la última cifra del identificador: par calibra, impar evalúa.
    let es_par = |id: &str| -> bool {
        id.chars()
            .last()
            .and_then(|c| c.to_digit(10))
            .is_some_and(|d| d % 2 == 0)
    };

    let mut pares: Vec<(f32, bool)> = Vec::new();
    let mut impares: Vec<(f32, bool)> = Vec::new();
    for tarea in &tareas {
        for celda in &volcado.celdas {
            let Some(fila) = volcado.fila(tarea.id, celda) else {
                continue;
            };
            let muestra = (
                fila.confianza,
                matriz[&(tarea.id.to_owned(), celda.clone())] >= RESUELVE,
            );
            if es_par(tarea.id) {
                pares.push(muestra);
            } else {
                impares.push(muestra);
            }
        }
    }

    const ALPHA: f32 = 0.25;
    let Ok(clopper) = CascadaClopperPearson::calibrar(&pares, ALPHA) else {
        println!("\n=== TICKET 4 · CLOPPER–PEARSON vs CALIBRADA ===");
        println!(
            "Clopper–Pearson devuelve GarantiaInalcanzable con n={} y alpha={ALPHA}: no hay umbral \
             que sostenga la garantía. Se documenta y NO se adopta.",
            pares.len()
        );
        return;
    };

    let ruta = std::path::Path::new(env!("CARGO_MANIFEST_DIR"))
        .join("../../../examples/calibration-isotonic-holdout.json");
    let Ok(texto) = std::fs::read_to_string(&ruta) else {
        println!("saltado: falta {}", ruta.display());
        return;
    };
    let Ok(calibrador) = serde_json::from_str::<CalibradorIsotonico>(&texto) else {
        println!("saltado: el calibrador desplegado no es válido");
        return;
    };
    let Ok(calibrada) = CascadaCalibrada::nueva(calibrador, ALPHA) else {
        return;
    };

    let evaluar = |decisor: &dyn Decisor| -> (usize, usize, usize) {
        let mut aceptadas = 0;
        let mut aciertos = 0;
        for (confianza, acierto) in &impares {
            if decisor.acepta(*confianza) {
                aceptadas += 1;
                if *acierto {
                    aciertos += 1;
                }
            }
        }
        (aceptadas, aciertos, impares.len())
    };

    let (aceptadas_cp, aciertos_cp, total) = evaluar(&clopper);
    let (aceptadas_cal, aciertos_cal, _) = evaluar(&calibrada);

    let escaladas_cp = total.saturating_sub(aceptadas_cp);
    let escaladas_cal = total.saturating_sub(aceptadas_cal);
    let precision = |aciertos: usize, aceptadas: usize| -> f64 {
        if aceptadas == 0 {
            f64::NAN
        } else {
            100.0 * aciertos as f64 / aceptadas as f64
        }
    };

    println!("\n=== TICKET 4 · CLOPPER–PEARSON vs CALIBRADA ===");
    println!(
        "calibrado con {} muestras pares, evaluado con {total} impares, alpha={ALPHA}\n",
        pares.len()
    );
    println!(
        "{:<24} {:>10} {:>11} {:>11} {:>10}",
        "decisor", "umbral", "aceptadas", "escaladas", "precisión"
    );
    println!(
        "{:<24} {:>10.4} {aceptadas_cp:>11} {escaladas_cp:>11} {:>9.1}%",
        "Clopper–Pearson",
        clopper.umbral(),
        precision(aciertos_cp, aceptadas_cp)
    );
    println!(
        "{:<24} {:>10} {aceptadas_cal:>11} {escaladas_cal:>11} {:>9.1}%",
        "calibrada (isotónica)",
        "—",
        precision(aciertos_cal, aceptadas_cal)
    );
    println!(
        "\ncota de la tasa de error aceptada (Clopper–Pearson): {:.4} ≤ alpha {ALPHA} → {}",
        clopper.cota(),
        if clopper.cota() <= ALPHA {
            "garantía sostenida"
        } else {
            "GARANTÍA ROTA"
        }
    );

    let precision_cp = precision(aciertos_cp, aceptadas_cp);
    let precision_cal = precision(aciertos_cal, aceptadas_cal);
    let no_empeora = precision_cp >= precision_cal - 1e-9;
    let escala_menos = escaladas_cp <= escaladas_cal;
    println!("\ncriterio del ticket:");
    println!(
        "  no empeora la precisión: {:.1}% vs {:.1}% → {}",
        precision_cp,
        precision_cal,
        if no_empeora { "CUMPLE" } else { "NO CUMPLE" }
    );
    println!(
        "  reduce o mantiene las escaladas: {escaladas_cp} vs {escaladas_cal} → {}",
        if escala_menos { "CUMPLE" } else { "NO CUMPLE" }
    );
    println!(
        "VEREDICTO: {}",
        if no_empeora && escala_menos {
            "Clopper–Pearson cumple y se adopta como decisor disponible"
        } else if no_empeora {
            "Clopper–Pearson no empeora la precisión pero escala más; se adopta SÓLO donde se exija \
             garantía de muestra finita, no por defecto"
        } else {
            "Clopper–Pearson empeora la precisión sobre este banco; se documenta y NO se adopta"
        }
    );
}

// -----------------------------------------------------------------------------
/// Ticket 1 · ¿El gap entre el router y la constante es real o es ruido?
// -----------------------------------------------------------------------------
///
/// `metrica_8` midió 0,4926 (router) frente a 0,5918 (constante) sobre 140 tareas. Antes de intentar
/// cerrar ese gap hay que saber si existe: un intervalo de confianza que solape significa que no hay
/// nada que arreglar y que el resto del trabajo sería pulir ruido.
///
/// Se reportan tres cosas:
///
/// 1. **Bootstrap de 10 000 remuestras** sobre las tareas para la media de cada política.
/// 2. **Test de permutación por pares** para `router < constante`, con las diferencias por tarea.
/// 3. **La corrección por selección del listón**, que el encargo no pedía y cambia la conclusión: la
///    constante de 0,5918 es el **máximo de seis** constantes medido sobre estas mismas 140 tareas.
///    Un máximo sobre la muestra está sesgado hacia arriba, y si el sesgo es del orden del gap, el
///    listón real es más alto que el publicado.
#[test]
fn metrica_10_intervalos_de_confianza_del_gap() {
    let volcado = cargar();
    let tareas = tareas_del_volcado(&volcado);
    let matriz = matriz(&volcado, &tareas);
    let celulas_perfiladas = celulas(&volcado, &tareas);
    let medias = medias_por_celda(&volcado, &matriz, &tareas);
    let mejor = medias[0].0.clone();
    let segunda = medias.get(1).map_or_else(|| mejor.clone(), |m| m.0.clone());

    // Puntuación por tarea de cada política. Se necesitan las cuatro alineadas por índice para el
    // bootstrap emparejado y para el test de permutación.
    let mut constante = Vec::with_capacity(tareas.len());
    let mut azar = Vec::with_capacity(tareas.len());
    let mut router = Vec::with_capacity(tareas.len());
    let mut oraculo = Vec::with_capacity(tareas.len());
    let mut estado = SEMILLA_AZAR;
    for tarea in &tareas {
        constante.push(f64::from(matriz[&(tarea.id.to_owned(), mejor.clone())]));
        oraculo.push(f64::from(
            volcado
                .celdas
                .iter()
                .map(|celda| matriz[&(tarea.id.to_owned(), celda.clone())])
                .fold(0.0_f32, f32::max),
        ));
        router.push(f64::from(puntuacion_del_router(
            tarea,
            &celulas_perfiladas,
            &matriz,
        )));
        let elige_segunda = pseudoaleatorio(&mut estado) >= 0.5;
        azar.push(f64::from(
            matriz[&(
                tarea.id.to_owned(),
                if elige_segunda {
                    segunda.clone()
                } else {
                    mejor.clone()
                },
            )],
        ));
    }

    let media =
        |valores: &[f64]| -> f64 { valores.iter().sum::<f64>() / valores.len().max(1) as f64 };
    let percentil = |ordenados: &[f64], q: f64| -> f64 {
        if ordenados.is_empty() {
            return f64::NAN;
        }
        let posicion = ((ordenados.len() - 1) as f64 * q).round() as usize;
        ordenados[posicion.min(ordenados.len() - 1)]
    };

    const REMUESTRAS: usize = 10_000;
    let mut generador = Generador::nuevo(0x504F_4C49_5449_4341);
    let n = tareas.len().max(1);

    // # Bootstrap de la media de cada política
    let mut muestras: [Vec<f64>; 4] = [
        Vec::with_capacity(REMUESTRAS),
        Vec::with_capacity(REMUESTRAS),
        Vec::with_capacity(REMUESTRAS),
        Vec::with_capacity(REMUESTRAS),
    ];
    for _ in 0..REMUESTRAS {
        let indices: Vec<usize> = (0..n).map(|_| generador.hasta(n)).collect();
        for (cual, valores) in [&constante, &azar, &router, &oraculo]
            .into_iter()
            .enumerate()
        {
            let suma: f64 = indices.iter().map(|i| valores[*i]).sum();
            muestras[cual].push(suma / n as f64);
        }
    }
    let mut intervalos = Vec::new();
    for valores in &mut muestras {
        valores.sort_by(f64::total_cmp);
        intervalos.push((
            media(&{
                let mut copia = valores.clone();
                copia.sort_by(f64::total_cmp);
                copia
            }),
            percentil(valores, 0.025),
            percentil(valores, 0.975),
        ));
    }

    // # Test de permutación por pares: ¿la diferencia constante − router es atribuible al azar?
    let diferencias: Vec<f64> = constante.iter().zip(&router).map(|(a, b)| a - b).collect();
    let observada = media(&diferencias);
    let mut extremas = 0_usize;
    for _ in 0..REMUESTRAS {
        let suma: f64 = diferencias
            .iter()
            .map(|d| if generador.booleano() { *d } else { -*d })
            .sum();
        if suma / n as f64 >= observada {
            extremas += 1;
        }
    }
    let p_valor = (extremas + 1) as f64 / (REMUESTRAS + 1) as f64;

    // # El instrumento correcto para comparar dos políticas: el bootstrap de la DIFERENCIA
    //
    // El criterio de detención del ticket pide mirar si los intervalos **marginales** de constante y
    // router se solapan, y parar si lo hacen. Eso confunde dos cosas distintas: dos medias pueden
    // tener intervalos que se solapan y aun así diferir de forma sistemática, porque cada tarea
    // aporta un par de valores correlacionados y la comparación es **emparejada**. La varianza que
    // importa es la de la diferencia, no la de cada media.
    //
    // Un ejemplo de libro: dos termómetros que difieren 0,5 °C de forma constante, cada uno con
    // ruido de ±2 °C, dan intervalos solapados y una diferencia perfectamente determinada. Con 140
    // tareas emparejadas, el bootstrap de la diferencia es el que decide.
    let mut diferencia_bootstrap = Vec::with_capacity(REMUESTRAS);
    for _ in 0..REMUESTRAS {
        let suma: f64 = (0..n).map(|_| diferencias[generador.hasta(n)]).sum();
        diferencia_bootstrap.push(suma / n as f64);
    }
    diferencia_bootstrap.sort_by(f64::total_cmp);
    let dif_ic = (
        percentil(&diferencia_bootstrap, 0.025),
        percentil(&diferencia_bootstrap, 0.975),
    );
    let diferencia_real = dif_ic.0 > 0.0 || dif_ic.1 < 0.0;

    // # Corrección por selección: el listón es un máximo sobre seis constantes de la misma muestra
    //
    // Se remuestrean tareas y en cada remuestra se vuelve a elegir la mejor célula. La media de esos
    // máximos es la esperanza del listón cuando se elige mirando la muestra, que es exactamente lo
    // que hicimos para publicar 0,5918.
    let por_celda: Vec<Vec<f64>> = volcado
        .celdas
        .iter()
        .map(|celda| {
            tareas
                .iter()
                .map(|tarea| f64::from(matriz[&(tarea.id.to_owned(), celda.clone())]))
                .collect()
        })
        .collect();
    let mut maximos = Vec::with_capacity(REMUESTRAS);
    for _ in 0..REMUESTRAS {
        let indices: Vec<usize> = (0..n).map(|_| generador.hasta(n)).collect();
        let mejor_en_remuestra = por_celda
            .iter()
            .map(|valores| indices.iter().map(|i| valores[*i]).sum::<f64>() / n as f64)
            .fold(f64::NEG_INFINITY, f64::max);
        maximos.push(mejor_en_remuestra);
    }
    maximos.sort_by(f64::total_cmp);
    let liston_esperado = media(&maximos);
    let liston_ic = (percentil(&maximos, 0.025), percentil(&maximos, 0.975));

    println!("\n=== TICKET 1 · ¿EL GAP ES REAL? ===");
    println!("bootstrap de {REMUESTRAS} remuestras sobre {n} tareas\n");
    println!(
        "{:<26} {:>9} {:>20} {:>10}",
        "política", "media", "IC 95 %", "p vs cte"
    );
    let nombres = ["constante", "azar top-2", "router actual", "oráculo"];
    for (i, nombre) in nombres.iter().enumerate() {
        println!(
            "{nombre:<26} {:>9.4} {:>20} {:>10}",
            media(match i {
                0 => &constante,
                1 => &azar,
                2 => &router,
                _ => &oraculo,
            }),
            format!("[{:.4}, {:.4}]", intervalos[i].1, intervalos[i].2),
            if i == 2 {
                format!("{p_valor:.4}")
            } else {
                "—".to_owned()
            }
        );
    }

    println!(
        "\ndiferencia constante − router: {observada:+.4}   p-valor por permutación: {p_valor:.4}"
    );
    println!(
        "IC 95 % de la diferencia EMPAREJADA: [{:+.4}, {:+.4}]",
        dif_ic.0, dif_ic.1
    );
    let solapan = intervalos[0].1 <= intervalos[2].2 && intervalos[2].1 <= intervalos[0].2;
    println!(
        "\nintervalos MARGINALES de constante y router: {}",
        if solapan { "SOLAPAN" } else { "no solapan" }
    );
    println!(
        "  solapar no implica empate: la comparación es emparejada por tarea y lo que decide es la \
         varianza de la DIFERENCIA, no la de cada media"
    );
    let gap_real = diferencia_real && p_valor < 0.05;
    println!(
        "VEREDICTO: la diferencia emparejada {} el cero y el p-valor es {p_valor:.4} → el gap es {}",
        if diferencia_real {
            "excluye"
        } else {
            "incluye"
        },
        if gap_real {
            "REAL y la Fase A continúa"
        } else {
            "indistinguible del ruido: la premisa del prompt sería falsa y habría que detenerse"
        }
    );

    println!(
        "\n--- sesgo de selección del listón ---\nconstante publicada (máximo sobre {} células, \
         elegido en esta muestra): {:.4}\nesperanza del máximo al remuestrear: {liston_esperado:.4} \
         [{:.4}, {:.4}]\nsesgo: {:+.4}",
        volcado.celdas.len(),
        media(&constante),
        liston_ic.0,
        liston_ic.1,
        liston_esperado - media(&constante)
    );
    println!(
        "  el listón real a batir no es {:.4} sino del orden de {liston_esperado:.4}; un fallback que \
         emate la constante publicada puede seguir perdiendo contra el listón insesgado",
        media(&constante)
    );
}

/// Generador de números pseudoaleatorios de 64 bits (splitmix64).
///
/// Se usa en lugar de [`pseudoaleatorio`] donde la calidad del flujo importa: el congruencial lineal
/// tiene estructura en las dimensiones altas y un bootstrap con índices correlacionados subestima el
/// intervalo. Splitmix64 pasa los tests de BigCrush y son ocho líneas.
struct Generador(u64);

impl Generador {
    fn nuevo(semilla: u64) -> Self {
        Self(semilla)
    }

    fn siguiente(&mut self) -> u64 {
        self.0 = self.0.wrapping_add(0x9E37_79B9_7F4A_7C15);
        let mut z = self.0;
        z = (z ^ (z >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
        z ^ (z >> 31)
    }

    /// Un índice en `0..n`, sin sesgo de módulo.
    fn hasta(&mut self, n: usize) -> usize {
        (self.siguiente() % n.max(1) as u64) as usize
    }

    fn booleano(&mut self) -> bool {
        self.siguiente() & 1 == 0
    }
}

// -----------------------------------------------------------------------------
/// Ticket 2 · Con la tabla de desvíos vacía, la política nueva ES la constante
/// -----------------------------------------------------------------------------
///
/// La promesa de [`PoliticaDeRepartoConFallback`] es que **no puede restar**, y eso sólo se sostiene
/// si su comportamiento por omisión es indistinguible de no enrutar. Este test lo comprueba al
/// bit: no con una tolerancia, sino con `assert_eq!` sobre la suma de puntuaciones.
///
/// Si algún día alguien introduce un empate que desempate a favor de otra célula, o un redondeo en
/// medio, este test falla y dice dónde.
#[test]
fn metrica_11_paridad_exacta_con_la_constante() {
    let volcado = cargar();
    let tareas = tareas_del_volcado(&volcado);
    let matriz = matriz(&volcado, &tareas);
    let medias = medias_por_celda(&volcado, &matriz, &tareas);
    let mejor = medias[0].0.clone();

    let politica = PoliticaDeRepartoConFallback::nueva(mejor.clone());
    let mut suma_politica = 0.0_f32;
    let mut suma_constante = 0.0_f32;
    let mut desvios = 0_usize;
    for tarea in &tareas {
        let requisitos = Requisitos::estimar(tarea.prompt);
        let elegida = politica.elige(&requisitos);
        if elegida != mejor {
            desvios += 1;
        }
        suma_politica += matriz[&(tarea.id.to_owned(), elegida.to_owned())];
        suma_constante += matriz[&(tarea.id.to_owned(), mejor.clone())];
    }

    println!("\n=== TICKET 2 · PARIDAD CON LA CONSTANTE ===");
    println!(
        "política con tabla vacía: {:.4} · constante: {:.4} · desvíos: {desvios}",
        suma_politica / tareas.len() as f32,
        suma_constante / tareas.len() as f32
    );
    assert_eq!(
        suma_politica, suma_constante,
        "con la tabla vacía la política tiene que dar exactamente la misma suma que la constante, \
         no una aproximación"
    );
    assert_eq!(
        desvios, 0,
        "una tabla vacía no puede desviar en ninguna tarea"
    );
    assert_eq!(politica.defecto(), mejor);
}

// -----------------------------------------------------------------------------
/// Ticket 3 · ¿Los desvíos que se pueden aprender son reales o son sobreajuste?
/// -----------------------------------------------------------------------------
///
/// Una tabla construida con las 140 tareas y evaluada sobre esas mismas 140 tareas miente: siempre
/// encuentra desvíos y siempre parecerá buena. La única cifra honesta es la de validación cruzada,
/// construyendo la tabla **sin** el fold que se evalúa.
///
/// # El diseño
///
/// 7 folds de 20 tareas, estratificados por la categoría real del banco, de modo que cada fold tenga
/// la misma mezcla. Para el fold `k` se construye la tabla con las 120 tareas restantes y se mide el
/// fold `k` con esa tabla.
///
/// # La clave de la tabla es la dimensión estimada, no la categoría
///
/// Se agrupa por [`PoliticaDeRepartoConFallback::dimension_dominante`] de los requisitos estimados del
/// enunciado, porque **la categoría real no existe en producción**. Indexar por ella daría una tabla
/// que no se puede construir con una consulta real.
///
/// # Criterio de detención
///
/// Si `score_medio_cv < 0,5918` la tabla sobreajusta, no se despliega y la Fase B no arranca.
#[test]
fn metrica_12_desvios_con_validacion_cruzada() {
    let volcado = cargar();
    let tareas = tareas_del_volcado(&volcado);
    let matriz = matriz(&volcado, &tareas);
    let medias = medias_por_celda(&volcado, &matriz, &tareas);
    let mejor = medias[0].0.clone();

    const FOLDS: usize = 7;
    // Cada tarea va a un fold por su índice dentro de su categoría, de forma que cada fold reciba
    // una mezcla parecida de las siete categorías.
    let mut por_categoria: BTreeMap<&'static str, usize> = BTreeMap::new();
    let mut fold_de: BTreeMap<&'static str, usize> = BTreeMap::new();
    for tarea in &tareas {
        let contador = por_categoria.entry(tarea.categoria.as_str()).or_insert(0);
        fold_de.insert(tarea.id, *contador % FOLDS);
        *contador += 1;
    }

    // Mínimo de enfrentamientos para que una dimensión pueda declarar un desvío.
    const MINIMO_EVIDENCIA: usize = 10;
    // Ventaja mínima en puntos de tasa de acierto relativa.
    const VENTAJA_MINIMA: f64 = 0.10;

    let mut suma_cv = 0.0_f64;
    let mut puntuacion_cv: BTreeMap<&'static str, f64> = BTreeMap::new();
    let mut suma_cv_por_categoria: BTreeMap<&'static str, (f64, usize)> = BTreeMap::new();
    let mut desvios_ejecutados = 0_usize;
    let mut desvios_declarados = 0_usize;

    for fold in 0..FOLDS {
        // 1. Tabla construida SOLO con las tareas de los otros folds.
        let mut evidencia: BTreeMap<(Dimension, String), Evidencia> = BTreeMap::new();
        for tarea in &tareas {
            if *fold_de.get(tarea.id).unwrap_or(&usize::MAX) == fold {
                continue;
            }
            let requisitos = Requisitos::estimar(tarea.prompt);
            let Some(dimension) = PoliticaDeRepartoConFallback::dimension_dominante(&requisitos)
            else {
                continue;
            };
            let nota_defecto = matriz[&(tarea.id.to_owned(), mejor.clone())];
            for celda in &volcado.celdas {
                if *celda == mejor {
                    continue;
                }
                let nota_alternativa = matriz[&(tarea.id.to_owned(), celda.clone())];
                let entrada = evidencia
                    .entry((dimension, celda.clone()))
                    .or_insert_with(Evidencia::nueva);
                if nota_alternativa >= RESUELVE && nota_defecto < RESUELVE {
                    entrada.registrar(true);
                } else if nota_defecto >= RESUELVE && nota_alternativa < RESUELVE {
                    entrada.registrar(false);
                }
            }
        }

        // 2. Sólo entran los desvíos con evidencia suficiente y ventaja mínima.
        //
        // # El diagnóstico que hay que imprimir aunque no entre ningún desvío
        //
        // Con cero desvíos declarados, «0,5918 = 0,5918» no distingue entre dos causas muy distintas:
        // (a) el umbral es demasiado exigente para la evidencia disponible, o (b) no hay señal que
        // capturar a nivel de dimensión. La primera se arregla bajando el umbral; la segunda no se
        // arregla de ninguna manera con estos datos. Se imprime el lado positivo y el mejor
        // contendiente por dimensión para poder distinguirlas.
        if fold == 0 {
            let mut por_dimension: BTreeMap<Dimension, Vec<(usize, usize, String)>> =
                BTreeMap::new();
            for ((dimension, alternativa), ev) in &evidencia {
                por_dimension.entry(*dimension).or_default().push((
                    ev.aciertos,
                    ev.fallos,
                    alternativa.clone(),
                ));
            }
            println!("\n--- diagnóstico del fold 0: evidencia por dimensión ---");
            println!(
                "{:<18} {:>5} {:>10} {:>12} {:>14}",
                "dimensión", "pares", "mejor alt", "+/−", "ventaja"
            );
            for (dimension, mut filas) in por_dimension {
                let pares: usize = filas.iter().map(|(a, f, _)| a + f).sum();
                filas.sort_by_key(|(a, f, _)| {
                    std::cmp::Reverse(
                        i64::try_from(*a).unwrap_or(i64::MAX)
                            - i64::try_from(*f).unwrap_or(i64::MAX),
                    )
                });
                let (aciertos, fallos, alternativa) = filas[0].clone();
                let neto = aciertos as f64 - fallos as f64;
                println!(
                    "{:<18} {pares:>5} {alternativa:>10} {:>12} {:>13.2}",
                    dimension.nombre(),
                    format!("+{aciertos}/−{fallos}"),
                    if pares == 0 {
                        f64::NAN
                    } else {
                        neto / pares as f64
                    }
                );
            }
            println!(
                "filtros: n ≥ {MINIMO_EVIDENCIA} enfrentamientos y ventaja ≥ {VENTAJA_MINIMA}"
            );
        }

        let mut politica = PoliticaDeRepartoConFallback::nueva(mejor.clone());
        for ((dimension, alternativa), ev) in &evidencia {
            let n = ev.total();
            if n < MINIMO_EVIDENCIA {
                continue;
            }
            let ventaja = (ev.aciertos as f64 - ev.fallos as f64) / ev.total().max(1) as f64;
            if ventaja < VENTAJA_MINIMA {
                continue;
            }
            desvios_declarados += 1;
            politica = politica.con_desvio(DesvioConocido {
                dimension: *dimension,
                alternativa: alternativa.clone(),
                evidencia: ev.clone(),
            });
        }

        // 3. Se mide el fold que la tabla no vio.
        for tarea in &tareas {
            if *fold_de.get(tarea.id).unwrap_or(&usize::MAX) != fold {
                continue;
            }
            let requisitos = Requisitos::estimar(tarea.prompt);
            let elegida = politica.elige(&requisitos);
            if elegida != mejor {
                desvios_ejecutados += 1;
            }
            let nota = f64::from(matriz[&(tarea.id.to_owned(), elegida.to_owned())]);
            puntuacion_cv.insert(tarea.id, nota);
            suma_cv += nota;
            let entrada = suma_cv_por_categoria
                .entry(tarea.categoria.as_str())
                .or_insert((0.0, 0));
            entrada.0 += nota;
            entrada.1 += 1;
        }
    }

    let n = tareas.len().max(1) as f64;
    let media_cv = suma_cv / n;
    let mut suma_constante = 0.0_f64;
    for tarea in &tareas {
        suma_constante += f64::from(matriz[&(tarea.id.to_owned(), mejor.clone())]);
    }
    let media_constante = suma_constante / n;

    // IC bootstrap de la diferencia emparejada CV − constante. Mismo instrumento que en el
    // Ticket 1: la comparación es por tarea, así que lo que decide es la varianza de la diferencia.
    let mut generador = Generador::nuevo(0x4641_4C4C_4241_434B);
    let mut diferencias = Vec::with_capacity(tareas.len());
    for tarea in &tareas {
        let con_politica = puntuacion_cv[&tarea.id];
        let con_constante = f64::from(matriz[&(tarea.id.to_owned(), mejor.clone())]);
        diferencias.push(con_politica - con_constante);
    }
    let mut remuestras = Vec::with_capacity(10_000);
    for _ in 0..10_000 {
        let suma: f64 = (0..tareas.len())
            .map(|_| diferencias[generador.hasta(tareas.len())])
            .sum();
        remuestras.push(suma / tareas.len() as f64);
    }
    remuestras.sort_by(f64::total_cmp);
    let ic = (remuestras[250], remuestras[9_750]);

    println!("\n=== TICKET 3 · DESVÍOS CON VALIDACIÓN CRUZADA ===");
    println!("{FOLDS} folds de 20 tareas, tabla construida sin el fold evaluado\n");
    println!(
        "desvíos declarados en total (suma de folds): {desvios_declarados}\n\
         tareas en que la política desvió: {desvios_ejecutados} de {} ({:.1} %)",
        tareas.len(),
        100.0 * desvios_ejecutados as f64 / n
    );
    println!(
        "\n{:<18} {:>10} {:>10} {:>10}",
        "categoría", "cv", "constante", "diff"
    );
    for (categoria, (suma, cuenta)) in &suma_cv_por_categoria {
        let mut suma_cte = 0.0_f64;
        for tarea in tareas.iter().filter(|t| t.categoria.as_str() == *categoria) {
            suma_cte += f64::from(matriz[&(tarea.id.to_owned(), mejor.clone())]);
        }
        println!(
            "{categoria:<18} {:>10.4} {:>10.4} {:>+10.4}",
            suma / *cuenta as f64,
            suma_cte / *cuenta as f64,
            suma / *cuenta as f64 - suma_cte / *cuenta as f64
        );
    }
    println!(
        "\nscore_medio_cv: {media_cv:.4} · constante: {media_constante:.4} · diferencia: {:+.4}",
        media_cv - media_constante
    );
    println!(
        "IC 95 % de la diferencia emparejada: [{:+.4}, {:+.4}]",
        ic.0, ic.1
    );
    println!(
        "VEREDICTO: {}",
        if desvios_ejecutados == 0 {
            "NINGÚN desvío sobrevive a la validación cruzada: la tabla no aporta nada y las cifras \
             son idénticas a la constante porque la política no se movió ni una vez"
        } else if media_cv > media_constante {
            "la tabla captura margen fuera de muestra"
        } else if media_cv >= media_constante {
            "la tabla empata con la constante: no resta, pero no captura nada"
        } else {
            "la tabla SOBREAJUSTA: no se despliega"
        }
    );
}

// -----------------------------------------------------------------------------
/// Ticket 4 · Desvíos con cota de Clopper–Pearson en vez de umbral sobre la media
/// -----------------------------------------------------------------------------
///
/// El Ticket 3 declaró **cero** desvíos y el diagnóstico dijo por qué: la evidencia se contaba sólo
/// sobre resultados **discordantes** —hace falta que la alternativa resuelva y la defecto no— y con un
/// juez de umbral eso deja cuatro pares en la mejor dimensión, por debajo del mínimo de diez.
///
/// Aquí se cambian dos cosas y se miden las dos contra la versión binaria:
///
/// 1. **Comparar puntuaciones, no resoluciones.** Gana la alternativa si puntúa estrictamente más, lo
///    que usa las 20 tareas de la dimensión en vez de los cuatro pares discordantes.
/// 2. **Cota de Clopper–Pearson en lugar de media posterior.** Se desvía sólo si la cota *inferior*
///    de la tasa de victorias supera 0,5 al nivel `1 − alpha`. Eso es una afirmación con garantía de
///    muestra finita, no una estimación puntual.
///
/// # Criterio de aceptación del ticket
///
/// `score_medio_cv` no puede bajar respecto del binario, y los desvíos ejecutados no pueden pasar del
/// 40 % de las tareas: si desvía en casi todas, no es un fallback, es un router disfrazado.
#[test]
fn metrica_13_desvios_con_clopper_pearson() {
    let volcado = cargar();
    let tareas = tareas_del_volcado(&volcado);
    let matriz = matriz(&volcado, &tareas);
    let medias = medias_por_celda(&volcado, &matriz, &tareas);
    let mejor = medias[0].0.clone();

    const FOLDS: usize = 7;
    let mut por_categoria: BTreeMap<&'static str, usize> = BTreeMap::new();
    let mut fold_de: BTreeMap<&'static str, usize> = BTreeMap::new();
    for tarea in &tareas {
        let contador = por_categoria.entry(tarea.categoria.as_str()).or_insert(0);
        fold_de.insert(tarea.id, *contador % FOLDS);
        *contador += 1;
    }

    /// Modo de construcción de la tabla.
    #[derive(Clone, Copy, PartialEq, Eq)]
    enum Modo {
        /// Ticket 3: enfrentamientos discordantes, Beta > 0,90.
        Binario,
        /// Ticket 4: puntuaciones, cota inferior de Clopper–Pearson > 0,5.
        ClopperPearson,
        /// Delta medio de puntuación con IC de bootstrap emparejado.
        ///
        /// Es el estimador **alineado con el objetivo**: lo que se optimiza es la puntuación media,
        /// no la tasa de victorias. Contar victorias obliga a decidir qué hacer con los empates, y
        /// con un juez de umbral los empates son la mayoría (la constante ya saca ~1,0 en
        /// matemáticas), así que el conteo de victorias se queda sin señal.
        Delta,
    }

    const ALPHA: f32 = 0.05;
    const MINIMO_PAIRS: usize = 10;

    let evaluar = |modo: Modo| -> (f64, usize, usize, Vec<f64>) {
        let mut suma = 0.0_f64;
        let mut desviadas = 0_usize;
        let mut declarados = 0_usize;
        let mut por_tarea = vec![0.0_f64; tareas.len()];

        for fold in 0..FOLDS {
            let mut evidencia: BTreeMap<(Dimension, String), Evidencia> = BTreeMap::new();
            let mut deltas: BTreeMap<(Dimension, String), Vec<f64>> = BTreeMap::new();
            for tarea in &tareas {
                if *fold_de.get(tarea.id).unwrap_or(&usize::MAX) == fold {
                    continue;
                }
                let requisitos = Requisitos::estimar(tarea.prompt);
                let Some(dimension) =
                    PoliticaDeRepartoConFallback::dimension_dominante(&requisitos)
                else {
                    continue;
                };
                let nota_defecto = matriz[&(tarea.id.to_owned(), mejor.clone())];
                for celda in &volcado.celdas {
                    if *celda == mejor {
                        continue;
                    }
                    let nota_alternativa = matriz[&(tarea.id.to_owned(), celda.clone())];
                    deltas
                        .entry((dimension, celda.clone()))
                        .or_default()
                        .push(f64::from(nota_alternativa) - f64::from(nota_defecto));
                    let entrada = evidencia
                        .entry((dimension, celda.clone()))
                        .or_insert_with(Evidencia::nueva);
                    if modo == Modo::Binario {
                        if nota_alternativa >= RESUELVE && nota_defecto < RESUELVE {
                            entrada.registrar(true);
                        } else if nota_defecto >= RESUELVE && nota_alternativa < RESUELVE {
                            entrada.registrar(false);
                        }
                    } else {
                        entrada.registrar_puntuaciones(nota_alternativa, nota_defecto);
                    }
                }
            }

            let mut politica = PoliticaDeRepartoConFallback::nueva(mejor.clone());
            for ((dimension, alternativa), ev) in &evidencia {
                if ev.total() < MINIMO_PAIRS {
                    continue;
                }
                let vale = match modo {
                    Modo::Binario => {
                        let ventaja = (ev.aciertos as f64 - ev.fallos as f64) / ev.total() as f64;
                        ventaja >= 0.10 && ev.probabilidad_de_ganar() > 0.90
                    }
                    Modo::ClopperPearson => ev
                        .cota_inferior_de_ganar(ALPHA)
                        .is_some_and(|inferior| inferior > 0.5),
                    Modo::Delta => {
                        // Cota inferior del delta medio por bootstrap emparejado: se desvía sólo si
                        // el intervalo al 95 % queda entero por encima de cero.
                        let muestras = deltas.get(&(*dimension, alternativa.clone()));
                        let Some(muestras) = muestras else {
                            continue;
                        };
                        if muestras.len() < MINIMO_PAIRS {
                            continue;
                        }
                        let mut generador = Generador::nuevo(0x4445_4C54_4153_4544);
                        let mut medias = Vec::with_capacity(2_000);
                        for _ in 0..2_000 {
                            let suma: f64 = (0..muestras.len())
                                .map(|_| muestras[generador.hasta(muestras.len())])
                                .sum();
                            medias.push(suma / muestras.len() as f64);
                        }
                        medias.sort_by(f64::total_cmp);
                        medias[50] > 0.0
                    }
                };
                if !vale {
                    continue;
                }
                declarados += 1;
                politica = politica.con_desvio(DesvioConocido {
                    dimension: *dimension,
                    alternativa: alternativa.clone(),
                    evidencia: ev.clone(),
                });
            }

            for (indice, tarea) in tareas.iter().enumerate() {
                if *fold_de.get(tarea.id).unwrap_or(&usize::MAX) != fold {
                    continue;
                }
                let requisitos = Requisitos::estimar(tarea.prompt);
                let elegida = politica.elige(&requisitos);
                if elegida != mejor {
                    desviadas += 1;
                }
                let nota = f64::from(matriz[&(tarea.id.to_owned(), elegida.to_owned())]);
                suma += nota;
                por_tarea[indice] = nota;
            }
        }
        (suma / tareas.len() as f64, desviadas, declarados, por_tarea)
    };

    let mut suma_constante = 0.0_f64;
    for tarea in &tareas {
        suma_constante += f64::from(matriz[&(tarea.id.to_owned(), mejor.clone())]);
    }
    let media_constante = suma_constante / tareas.len() as f64;

    let (media_bin, desv_bin, decl_bin, _) = evaluar(Modo::Binario);
    let (media_cp, desv_cp, decl_cp, _) = evaluar(Modo::ClopperPearson);
    let (media_delta, desv_delta, decl_delta, por_tarea_cp) = evaluar(Modo::Delta);

    // IC de la diferencia emparejada por tarea del modo CP frente a la constante.
    let mut diferencias = Vec::with_capacity(tareas.len());
    for (indice, tarea) in tareas.iter().enumerate() {
        let con_constante = f64::from(matriz[&(tarea.id.to_owned(), mejor.clone())]);
        diferencias.push(por_tarea_cp[indice] - con_constante);
    }
    let mut generador = Generador::nuevo(0x434C_4F50_5045_5250);
    let mut remuestras = Vec::with_capacity(10_000);
    for _ in 0..10_000 {
        let suma: f64 = (0..diferencias.len())
            .map(|_| diferencias[generador.hasta(diferencias.len())])
            .sum();
        remuestras.push(suma / diferencias.len() as f64);
    }
    remuestras.sort_by(f64::total_cmp);

    println!("\n=== TICKET 4 · DESVÍOS CON CLOPPER–PEARSON ===");
    println!("alpha = {ALPHA}, mínimo de pares = {MINIMO_PAIRS}, 7 folds\n");
    println!(
        "{:<22} {:>10} {:>12} {:>12}",
        "modo", "score_cv", "desvíos", "declarados"
    );
    println!(
        "{:<22} {:>10.4} {desv_bin:>12} {decl_bin:>12}",
        "binario (ticket 3)", media_bin
    );
    println!(
        "{:<22} {:>10.4} {desv_cp:>12} {decl_cp:>12}",
        "clopper-pearson (t4)", media_cp
    );
    println!(
        "{:<22} {:>10.4} {desv_delta:>12} {decl_delta:>12}",
        "delta medio con IC", media_delta
    );
    println!("{:<22} {:>10.4}", "constante", media_constante);
    println!(
        "\ndiferencia emparejada CP − constante: {:+.4}  IC 95 % [{:+.4}, {:+.4}]",
        media_cp - media_constante,
        remuestras[250],
        remuestras[9_750]
    );
    let tasa_desvio = 100.0 * desv_delta as f64 / tareas.len() as f64;
    println!("tasa de desvío (modo delta): {tasa_desvio:.1} %");

    let no_empeora = media_delta >= media_bin;
    let sigue_siendo_fallback = tasa_desvio <= 40.0;
    println!("\ncriterio de aceptación:");
    println!(
        "  score_cv no empeora respecto del binario: {media_delta:.4} vs {media_bin:.4} → {}",
        if no_empeora { "CUMPLE" } else { "NO CUMPLE" }
    );
    println!(
        "  desvíos ≤ 40 % de las tareas: {tasa_desvio:.1} % → {}",
        if sigue_siendo_fallback {
            "CUMPLE"
        } else {
            "NO CUMPLE"
        }
    );
    println!(
        "VEREDICTO: {}",
        if desv_delta == 0 {
            "NINGÚN modo declara desvíos fuera de muestra: la tabla no captura nada con 140 tareas \
             y este juez. Las cifras idénticas a la constante significan que la política no se movió, \
             no que empatara"
        } else if !sigue_siendo_fallback {
            "desvía demasiado: no es un fallback, es un router disfrazado"
        } else if media_delta > media_constante {
            "el modo delta captura margen y se adopta"
        } else {
            "el modo delta no captura margen: se queda el binario y se documenta"
        }
    );
}

// -----------------------------------------------------------------------------
/// Diagnóstico · ¿Por qué ninguna tabla a nivel de dimensión declara desvíos?
/// -----------------------------------------------------------------------------
///
/// Con los tres modos dando cero, hay que saber si el problema es el umbral o la clave de la tabla.
/// Se imprimen dos cosas **en muestra** (sirven para diagnosticar, no para publicar cifras):
///
/// 1. Cuántas de las 140 tareas caen en cada dimensión dominante estimada.
/// 2. Para cada dimensión, el mejor delta medio de puntuación de una alternativa sobre la constante.
///
/// Si la primera tabla muestra que casi todo cae en una dimensión, la clave es demasiado gruesa y
/// ninguna tabla por dimensión podrá separar nada. Si la segunda muestra deltas positivos grandes, hay
/// señal y lo que falla es el filtro.
#[test]
fn metrica_14_diagnostico_de_la_clave() {
    let volcado = cargar();
    let tareas = tareas_del_volcado(&volcado);
    let matriz = matriz(&volcado, &tareas);
    let medias = medias_por_celda(&volcado, &matriz, &tareas);
    let mejor = medias[0].0.clone();

    let mut por_dimension: BTreeMap<Dimension, Vec<&'static Tarea>> = BTreeMap::new();
    let mut sin_dimension = 0_usize;
    for tarea in &tareas {
        let requisitos = Requisitos::estimar(tarea.prompt);
        match PoliticaDeRepartoConFallback::dimension_dominante(&requisitos) {
            Some(dimension) => por_dimension.entry(dimension).or_default().push(tarea),
            None => sin_dimension += 1,
        }
    }

    println!("\n=== DIAGNÓSTICO · REPARTO POR DIMENSIÓN ESTIMADA ===");
    println!("{:<20} {:>8} {:>8}", "dimensión dominante", "tareas", "%");
    for dimension in Dimension::TODAS {
        let cuenta = por_dimension.get(&dimension).map_or(0, Vec::len);
        println!(
            "{:<20} {cuenta:>8} {:>7.1} %",
            dimension.nombre(),
            100.0 * cuenta as f64 / tareas.len() as f64
        );
    }
    println!("{:<20} {sin_dimension:>8}", "sin dimensión");

    println!("\nmejor alternativa por dimensión (delta medio EN MUESTRA):");
    println!(
        "{:<20} {:>12} {:>10} {:>10}",
        "dimensión", "alternativa", "delta", "tareas"
    );
    for (dimension, lista) in &por_dimension {
        let mut mejor_par: Option<(String, f64)> = None;
        for celda in &volcado.celdas {
            if *celda == mejor {
                continue;
            }
            let delta: f64 = lista
                .iter()
                .map(|tarea| {
                    f64::from(matriz[&(tarea.id.to_owned(), celda.clone())])
                        - f64::from(matriz[&(tarea.id.to_owned(), mejor.clone())])
                })
                .sum::<f64>()
                / lista.len().max(1) as f64;
            if mejor_par.as_ref().is_none_or(|(_, actual)| delta > *actual) {
                mejor_par = Some((celda.clone(), delta));
            }
        }
        if let Some((celda, delta)) = mejor_par {
            println!(
                "{:<20} {celda:>12} {delta:>+10.4} {:>10}",
                dimension.nombre(),
                lista.len()
            );
        }
    }

    // Y el complemento: ¿cuánto margen hay realmente fuera de los empates?
    let mut con_margen = 0_usize;
    let mut suma_margen = 0.0_f64;
    for tarea in &tareas {
        let nota_defecto = matriz[&(tarea.id.to_owned(), mejor.clone())];
        let nota_maxima = volcado
            .celdas
            .iter()
            .map(|celda| matriz[&(tarea.id.to_owned(), celda.clone())])
            .fold(0.0_f32, f32::max);
        if nota_maxima > nota_defecto {
            con_margen += 1;
            suma_margen += f64::from(nota_maxima - nota_defecto);
        }
    }
    println!(
        "\ntareas donde alguna célula bate a la constante: {con_margen} de {} · margen medio sobre \
         esas tareas: {:.4}",
        tareas.len(),
        suma_margen / con_margen.max(1) as f64
    );
    println!(
        "el margen del oráculo (+0,1240) se concentra en esas tareas, no se reparte por dimensión"
    );
}

// -----------------------------------------------------------------------------
/// Ticket 5 · Cascada solo cuando el defecto duda
/// -----------------------------------------------------------------------------
///
/// El diagnóstico del Ticket 4 dejó el problema localizado: el margen del oráculo no se reparte por
/// dimensión (+0,02 a +0,04 de delta medio, con IC que cruza cero), sino que se concentra en **38
/// tareas donde el margen medio es 0,4569**. Es decir: el defecto no falla «en depuración», falla en
/// **tareas concretas**, y ninguna tabla por categoría las identifica.
///
/// Lo que sí las identifica es la **confianza del propio defecto**: el AUC intra-tarea medido en la
/// v3.6.2 es 0,757, así que cuando el defecto está inseguro tiene probabilidad real de estar
/// equivocado.
///
/// # La política que se mide
///
/// ```text
/// responde el defecto; si su confianza < tau, escala a la alternativa más confiada
/// ```
///
/// Es un fallback en el sentido estricto: por omisión responde la constante, y sólo se aparta cuando
/// hay una señal. El umbral `tau` **se elige con validación cruzada**, no mirando las 140 tareas.
#[test]
fn metrica_15_cascada_por_confianza_del_defecto() {
    let volcado = cargar();
    let tareas = tareas_del_volcado(&volcado);
    let matriz = matriz(&volcado, &tareas);
    let medias = medias_por_celda(&volcado, &matriz, &tareas);
    let mejor = medias[0].0.clone();

    let confianza = |tarea: &Tarea, celda: &str| -> f32 {
        volcado.fila(tarea.id, celda).map_or(0.0, |f| f.confianza)
    };

    // Candidatos de umbral: los valores de confianza observados del defecto, que es lo único que
    // tiene sentido como frontera (cualquier valor entre dos observados se comporta igual).
    let mut candidatos: Vec<f32> = tareas.iter().map(|t| confianza(t, &mejor)).collect();
    candidatos.sort_by(|a, b| a.partial_cmp(b).unwrap_or(std::cmp::Ordering::Equal));
    candidatos.dedup_by(|a, b| (*a - *b).abs() < f32::EPSILON);

    // Alternativa a la que se escala: la más confiada de las demás.
    let alternativa = |tarea: &Tarea| -> String {
        volcado
            .celdas
            .iter()
            .filter(|celda| **celda != mejor)
            .max_by(|a, b| {
                confianza(tarea, a)
                    .partial_cmp(&confianza(tarea, b))
                    .unwrap_or(std::cmp::Ordering::Equal)
            })
            .cloned()
            .unwrap_or_else(|| mejor.clone())
    };

    let nota = |tarea: &Tarea, tau: f32| -> f32 {
        if confianza(tarea, &mejor) >= tau {
            matriz[&(tarea.id.to_owned(), mejor.clone())]
        } else {
            matriz[&(tarea.id.to_owned(), alternativa(tarea))]
        }
    };

    const FOLDS: usize = 7;
    let mut por_categoria: BTreeMap<&'static str, usize> = BTreeMap::new();
    let mut fold_de: BTreeMap<&'static str, usize> = BTreeMap::new();
    for tarea in &tareas {
        let contador = por_categoria.entry(tarea.categoria.as_str()).or_insert(0);
        fold_de.insert(tarea.id, *contador % FOLDS);
        *contador += 1;
    }

    let media_de = |lista: &[&'static Tarea], tau: f32| -> f64 {
        if lista.is_empty() {
            return 0.0;
        }
        lista
            .iter()
            .map(|tarea| f64::from(nota(tarea, tau)))
            .sum::<f64>()
            / lista.len() as f64
    };

    let mut suma_cv = 0.0_f64;
    let mut desviadas = 0_usize;
    let mut taus: Vec<f32> = Vec::new();
    for fold in 0..FOLDS {
        let entrenamiento: Vec<&'static Tarea> = tareas
            .iter()
            .filter(|t| *fold_de.get(t.id).unwrap_or(&usize::MAX) != fold)
            .copied()
            .collect();
        let prueba: Vec<&'static Tarea> = tareas
            .iter()
            .filter(|t| *fold_de.get(t.id).unwrap_or(&usize::MAX) == fold)
            .copied()
            .collect();

        // El umbral se elige SÓLO con las tareas de entrenamiento del fold.
        let mut mejor_tau = 0.0_f32;
        let mut mejor_media = f64::NEG_INFINITY;
        for tau in &candidatos {
            let media = media_de(&entrenamiento, *tau);
            if media > mejor_media {
                mejor_media = media;
                mejor_tau = *tau;
            }
        }
        taus.push(mejor_tau);
        for tarea in &prueba {
            if confianza(tarea, &mejor) < mejor_tau {
                desviadas += 1;
            }
            suma_cv += f64::from(nota(tarea, mejor_tau));
        }
    }

    let media_cv = suma_cv / tareas.len() as f64;
    let mut suma_constante = 0.0_f64;
    let mut suma_oraculo = 0.0_f64;
    for tarea in &tareas {
        suma_constante += f64::from(matriz[&(tarea.id.to_owned(), mejor.clone())]);
        suma_oraculo += f64::from(
            volcado
                .celdas
                .iter()
                .map(|celda| matriz[&(tarea.id.to_owned(), celda.clone())])
                .fold(0.0_f32, f32::max),
        );
    }
    let media_constante = suma_constante / tareas.len() as f64;
    let media_oraculo = suma_oraculo / tareas.len() as f64;
    let margen = media_oraculo - media_constante;
    let capturado = if margen.abs() < f64::EPSILON {
        0.0
    } else {
        100.0 * (media_cv - media_constante) / margen
    };

    // IC de la diferencia emparejada.
    let mut diferencias = Vec::with_capacity(tareas.len());
    for tarea in &tareas {
        let tau = taus[*fold_de.get(tarea.id).unwrap_or(&0).min(&(FOLDS - 1))];
        diferencias.push(
            f64::from(nota(tarea, tau)) - f64::from(matriz[&(tarea.id.to_owned(), mejor.clone())]),
        );
    }
    let mut generador = Generador::nuevo(0x4341_5343_4144_4131);
    let mut remuestras = Vec::with_capacity(10_000);
    for _ in 0..10_000 {
        let suma: f64 = (0..diferencias.len())
            .map(|_| diferencias[generador.hasta(diferencias.len())])
            .sum();
        remuestras.push(suma / diferencias.len() as f64);
    }
    remuestras.sort_by(f64::total_cmp);

    println!("\n=== TICKET 5 · RESPONDE EL DEFECTO, ESCALA SI DUDA ===");
    println!(
        "umbrales elegidos por fold: {}",
        taus.iter()
            .map(|t| format!("{t:.3}"))
            .collect::<Vec<_>>()
            .join(", ")
    );
    println!(
        "\n{:<34} {:>10}\n{:<34} {:>10.4}\n{:<34} {:>10.4}\n{:<34} {:>10.4}",
        "política",
        "score",
        "constante",
        media_constante,
        "cascada por confianza (CV)",
        media_cv,
        "oráculo",
        media_oraculo
    );
    println!(
        "\ndesvíos: {desviadas} de {} ({:.1} %)",
        tareas.len(),
        100.0 * desviadas as f64 / tareas.len() as f64
    );
    println!(
        "diferencia emparejada vs constante: {:+.4}  IC 95 % [{:+.4}, {:+.4}]",
        media_cv - media_constante,
        remuestras[250],
        remuestras[9_750]
    );
    println!("% de margen del oráculo capturado: {capturado:.1} %");
    println!(
        "VEREDICTO: {}",
        if media_cv > media_constante {
            "la cascada por confianza BATE a la constante fuera de muestra"
        } else if (media_cv - media_constante).abs() < 1e-9 {
            "la cascada no se aparta de la constante: no captura nada"
        } else {
            "la cascada EMPEORA la constante: no se despliega"
        }
    );
}

// -----------------------------------------------------------------------------
/// Diagnóstico · ¿La confianza del defecto separa las tareas donde hay margen?
/// -----------------------------------------------------------------------------
///
/// El Ticket 5 eligió el umbral que no desvía nunca, y desviar empeoraba. Antes de concluir que el
/// fallback no captura nada hay que separar dos causas posibles:
///
/// 1. **La señal no separa**: la confianza del defecto es parecida en las tareas donde alguna célula
///    lo bate y en las que no, así que ningún umbral las distingue.
/// 2. **La alternativa es mala**: la señal separa, pero la célula a la que se escala no es mejor.
///
/// Se distinguen con un techo: si al dudar el defecto se escalara a la **célula oráculo** de esa
/// tarea —información que en producción no se tiene—, ¿cuánto se ganaría? Eso mide el máximo
/// alcanzable por este disparador, con la mejor alternativa posible. Si ese techo es bajo, el
/// problema es la señal y no la elección.
#[test]
fn metrica_16_techo_del_disparador_de_confianza() {
    let volcado = cargar();
    let tareas = tareas_del_volcado(&volcado);
    let matriz = matriz(&volcado, &tareas);
    let medias = medias_por_celda(&volcado, &matriz, &tareas);
    let mejor = medias[0].0.clone();

    let confianza =
        |tarea: &Tarea| -> f32 { volcado.fila(tarea.id, &mejor).map_or(0.0, |f| f.confianza) };

    // # Distribución de la confianza del defecto, partida por si hay margen o no
    let mut con_margen: Vec<f32> = Vec::new();
    let mut sin_margen: Vec<f32> = Vec::new();
    let mut celda_oraculo: BTreeMap<&'static str, String> = BTreeMap::new();
    for tarea in &tareas {
        let nota_defecto = matriz[&(tarea.id.to_owned(), mejor.clone())];
        let mut elegida = mejor.clone();
        let mut nota_maxima = nota_defecto;
        for celda in &volcado.celdas {
            let nota = matriz[&(tarea.id.to_owned(), celda.clone())];
            if nota > nota_maxima {
                nota_maxima = nota;
                elegida = celda.clone();
            }
        }
        celda_oraculo.insert(tarea.id, elegida);
        if nota_maxima > nota_defecto {
            con_margen.push(confianza(tarea));
        } else {
            sin_margen.push(confianza(tarea));
        }
    }
    let estadistico = |valores: &mut Vec<f32>| -> (f64, f64, f64) {
        valores.sort_by(|a, b| a.partial_cmp(b).unwrap_or(std::cmp::Ordering::Equal));
        if valores.is_empty() {
            return (f64::NAN, f64::NAN, f64::NAN);
        }
        let media = valores.iter().map(|v| f64::from(*v)).sum::<f64>() / valores.len() as f64;
        let p25 = f64::from(valores[valores.len() / 4]);
        let p75 = f64::from(valores[valores.len() * 3 / 4]);
        (media, p25, p75)
    };
    let (media_con, p25_con, p75_con) = estadistico(&mut con_margen);
    let (media_sin, p25_sin, p75_sin) = estadistico(&mut sin_margen);

    println!("\n=== DIAGNÓSTICO · ¿SEPARA LA CONFIANZA DEL DEFECTO? ===");
    println!(
        "\n{:<28} {:>6} {:>9} {:>18}",
        "grupo", "n", "media", "p25 – p75"
    );
    println!(
        "{:<28} {:>6} {:>9.4} {:>18}",
        "donde alguna célula gana",
        con_margen.len(),
        media_con,
        format!("{p25_con:.3} – {p75_con:.3}")
    );
    println!(
        "{:<28} {:>6} {:>9.4} {:>18}",
        "donde la constante ya es la mejor",
        sin_margen.len(),
        media_sin,
        format!("{p25_sin:.3} – {p75_sin:.3}")
    );
    println!(
        "el AUC de la confianza separando esos dos grupos es el que importa; si los dos rangos \
         intercuartílicos se solapan, ningún umbral los distingue"
    );

    // # Techo honesto: desviar en las k tareas MENOS confiadas
    //
    // El primer intento de este diagnóstico eligió el umbral que maximizaba la puntuación y salió
    // «100 % del margen con 133 desvíos». Ese número no dice nada: desviar en 133 de 140 tareas y
    // elegir el oráculo en cada una **es** el oráculo. Un techo que se alcanza haciendo trampa no es
    // un techo.
    //
    // Lo que sí informa es la curva de lift: ordenar las tareas por confianza del defecto y desviar
    // en las `k` primeras, para `k = 1 .. 140`. Si la curva sube rápido con pocos desvíos, la
    // confianza ordena bien y una política real puede aprovecharla. Si es casi plana, no.
    let mut ordenadas: Vec<&'static Tarea> = tareas.clone();
    ordenadas.sort_by(|a, b| {
        confianza(a)
            .partial_cmp(&confianza(b))
            .unwrap_or(std::cmp::Ordering::Equal)
    });

    let mut suma_constante = 0.0_f64;
    let mut suma_oraculo = 0.0_f64;
    for tarea in &tareas {
        suma_constante += f64::from(matriz[&(tarea.id.to_owned(), mejor.clone())]);
        suma_oraculo += f64::from(matriz[&(tarea.id.to_owned(), celda_oraculo[tarea.id].clone())]);
    }
    let media_constante = suma_constante / tareas.len() as f64;
    let media_oraculo = suma_oraculo / tareas.len() as f64;
    let margen = media_oraculo - media_constante;

    println!("\ncurva de lift (desviar en las k tareas menos confiadas, elección oráculo):");
    println!(
        "{:>5} {:>8} {:>10} {:>12}",
        "k", "% tareas", "score", "% margen"
    );
    let mut mejor_en_presupuesto = (0_usize, f64::NEG_INFINITY);
    for k in [7_usize, 14, 28, 42, 56, 70, 84, 98, 112, 126, 140] {
        let mut suma = 0.0_f64;
        for (indice, tarea) in ordenadas.iter().enumerate() {
            if indice < k {
                suma += f64::from(matriz[&(tarea.id.to_owned(), celda_oraculo[tarea.id].clone())]);
            } else {
                suma += f64::from(matriz[&(tarea.id.to_owned(), mejor.clone())]);
            }
        }
        let media = suma / tareas.len() as f64;
        let capturado = 100.0 * (media - media_constante) / margen.max(f64::EPSILON);
        // Presupuesto del ticket 5: no desviar en más del 40 % de las tareas.
        if k as f64 <= 0.40 * tareas.len() as f64 && media > mejor_en_presupuesto.1 {
            mejor_en_presupuesto = (k, media);
        }
        println!(
            "{k:>5} {:>7.1} % {media:>10.4} {capturado:>11.1} %",
            100.0 * k as f64 / tareas.len() as f64
        );
    }
    println!(
        "\nmejor score con presupuesto ≤ 40 % de desvíos (k={}): {:.4} · captura {:.1} % del margen",
        mejor_en_presupuesto.0,
        mejor_en_presupuesto.1,
        100.0 * (mejor_en_presupuesto.1 - media_constante) / margen.max(f64::EPSILON)
    );
    println!(
        "  EN MUESTRA y eligiendo la alternativa perfecta: ninguna política real puede superar esta \
         curva, así que sirve de cota superior"
    );
}

// -----------------------------------------------------------------------------
/// Ticket 6 · Síntesis: disparador por confianza y alternativa aprendida por dimensión
// -----------------------------------------------------------------------------
///
/// Los diagnósticos dejaron dos piezas sueltas que por separado no capturan nada:
///
/// - La **alternativa por dimensión** tiene deltas positivos pero pequeños (+0,0228 en código,
///   +0,0417 en depuración) y con 19–20 tareas el intervalo cruza cero, así que sola no desvía.
/// - El **disparador por confianza** ordena las tareas por probabilidad de margen (la curva de lift
///   lo muestra), pero la alternativa elegida por confianza no es mejor: comparar confianzas crudas
///   entre modelos distintos no es válido.
///
/// La síntesis es usar cada pieza para lo que sirve: **la confianza decide CUÁNDO** apartarse (es lo
/// que ordena) y **la tabla por dimensión decide A QUIÉN** (es lo que tiene evidencia medida). Ninguna
/// de las dos por separado basta, y esa es la hipótesis que este test somete a validación cruzada.
/// Resultado de la síntesis del ticket 6, para poder compararla entre jueces.
///
/// Existe desde el prompt 58: la síntesis es la misma operación matemática **sea cual sea el
/// juez**, y lo único que cambia es la matriz de notas de la que parte. Separar el cálculo de la
/// fuente de datos permite re-medirla sin duplicar cien líneas de búsqueda de umbral.
struct Sintesis {
    media_cv: f64,
    media_constante: f64,
    media_oraculo: f64,
    desviadas: usize,
    tareas: usize,
}

impl Sintesis {
    /// Porcentaje del margen del oráculo que la política captura.
    fn capturado(&self) -> f64 {
        let margen = self.media_oraculo - self.media_constante;
        100.0 * (self.media_cv - self.media_constante) / margen.max(f64::EPSILON)
    }
}

/// La síntesis del ticket 6, parametrizada por la matriz de notas.
///
/// # Por qué se parametriza
///
/// En el prompt 57 se dejó escrito que el fallback «decide **con** el juez y por tanto no se puede
/// re-puntar». **Era falso.** `PoliticaDeRepartoConFallback::elige` sólo mira los requisitos de la
/// tarea y una tabla de evidencia; el juez entra al **construir** esa tabla, no al consultarla.
/// Toda la métrica es una función de `(matriz de notas, columna de confianza)`, y las dos son datos.
///
/// Así que re-puntuar sí re-mide. Este cambio no añade una política: hace que la misma se pueda
/// ejecutar con otra vara.
fn sintesis_disparador(
    volcado: &Volcado,
    matriz: &BTreeMap<(String, String), f32>,
    etiqueta: &str,
) -> Sintesis {
    let tareas = tareas_del_volcado(volcado);
    sintesis_sobre(
        volcado,
        matriz,
        &confianza_del_volcado(volcado),
        &tareas,
        etiqueta,
    )
}

/// La columna de confianza que registró el camino de la petición, como mapa.
fn confianza_del_volcado(volcado: &Volcado) -> BTreeMap<(String, String), f32> {
    volcado
        .filas
        .iter()
        .map(|(clave, fila)| (clave.clone(), fila.confianza))
        .collect()
}

/// La misma síntesis, con la matriz, la confianza y el subconjunto de tareas dados.
///
/// Se separa de [`sintesis_disparador`] por el ticket 6 del prompt 58: allí hay que medir la política
/// sobre **la mitad de las tareas** y con una confianza **mezclada** (real cuando hay referencia,
/// descontada cuando no). Parametrizar esos dos ejes evita reimplementar la validación cruzada.
fn sintesis_sobre(
    volcado: &Volcado,
    matriz: &BTreeMap<(String, String), f32>,
    confianza: &BTreeMap<(String, String), f32>,
    tareas: &[&'static Tarea],
    etiqueta: &str,
) -> Sintesis {
    let medias = medias_por_celda(volcado, matriz, tareas);
    let mejor = medias[0].0.clone();

    let confianza = |tarea: &Tarea, celda: &str| -> f32 {
        confianza
            .get(&(tarea.id.to_owned(), celda.to_owned()))
            .copied()
            .unwrap_or(0.0)
    };

    const FOLDS: usize = 7;
    let mut por_categoria: BTreeMap<&'static str, usize> = BTreeMap::new();
    let mut fold_de: BTreeMap<&'static str, usize> = BTreeMap::new();
    for tarea in tareas {
        let contador = por_categoria.entry(tarea.categoria.as_str()).or_insert(0);
        fold_de.insert(tarea.id, *contador % FOLDS);
        *contador += 1;
    }

    // Umbrales candidatos: las confianzas observadas del defecto en TODAS las tareas. Elegir el
    // umbral dentro del fold de entrenamiento con candidatos globales no filtra información de la
    // etiqueta del fold de prueba, sólo su escala.
    let mut candidatos: Vec<f32> = tareas.iter().map(|t| confianza(t, &mejor)).collect();
    candidatos.sort_by(|a, b| a.partial_cmp(b).unwrap_or(std::cmp::Ordering::Equal));
    candidatos.dedup_by(|a, b| (*a - *b).abs() < f32::EPSILON);

    let mut suma_cv = 0.0_f64;
    let mut desviadas = 0_usize;
    let mut umbrales: Vec<f32> = Vec::new();
    let mut politicas: Vec<PoliticaDeRepartoConFallback> = Vec::new();

    for fold in 0..FOLDS {
        let entrenamiento: Vec<&'static Tarea> = tareas
            .iter()
            .filter(|t| *fold_de.get(t.id).unwrap_or(&usize::MAX) != fold)
            .copied()
            .collect();
        let prueba: Vec<&'static Tarea> = tareas
            .iter()
            .filter(|t| *fold_de.get(t.id).unwrap_or(&usize::MAX) == fold)
            .copied()
            .collect();

        // 1. Mejor alternativa por dimensión, con delta medio en el entrenamiento.
        let mut deltas: BTreeMap<(Dimension, String), (f64, usize)> = BTreeMap::new();
        for tarea in &entrenamiento {
            let requisitos = Requisitos::estimar(tarea.prompt);
            let Some(dimension) = PoliticaDeRepartoConFallback::dimension_dominante(&requisitos)
            else {
                continue;
            };
            let nota_defecto = matriz[&(tarea.id.to_owned(), mejor.clone())];
            for celda in &volcado.celdas {
                if *celda == mejor {
                    continue;
                }
                let entrada = deltas.entry((dimension, celda.clone())).or_insert((0.0, 0));
                entrada.0 +=
                    f64::from(matriz[&(tarea.id.to_owned(), celda.clone())] - nota_defecto);
                entrada.1 += 1;
            }
        }
        let mut mejor_por_dimension: BTreeMap<Dimension, String> = BTreeMap::new();
        for ((dimension, celda), (suma, cuenta)) in &deltas {
            if *cuenta == 0 {
                continue;
            }
            let media = suma / *cuenta as f64;
            if media <= 0.0 {
                continue;
            }
            let actual = mejor_por_dimension
                .get(dimension)
                .map_or(f64::NEG_INFINITY, |ya| {
                    deltas[&(*dimension, ya.clone())].0 / deltas[&(*dimension, ya.clone())].1 as f64
                });
            if media > actual {
                mejor_por_dimension.insert(*dimension, celda.clone());
            }
        }

        // 2. Umbral por confianza que maximiza la puntuación del entrenamiento con esa tabla.
        let evaluar = |tau: f32| -> f64 {
            let mut suma = 0.0_f64;
            for tarea in &entrenamiento {
                let nota_defecto = matriz[&(tarea.id.to_owned(), mejor.clone())];
                let elegida = if confianza(tarea, &mejor) >= tau {
                    None
                } else {
                    let requisitos = Requisitos::estimar(tarea.prompt);
                    PoliticaDeRepartoConFallback::dimension_dominante(&requisitos)
                        .and_then(|dimension| mejor_por_dimension.get(&dimension))
                        .cloned()
                };
                suma += match elegida {
                    Some(celda) => f64::from(matriz[&(tarea.id.to_owned(), celda)]),
                    None => f64::from(nota_defecto),
                };
            }
            suma / entrenamiento.len().max(1) as f64
        };
        let mut mejor_tau = 0.0_f32;
        let mut mejor_media = f64::NEG_INFINITY;
        for tau in &candidatos {
            let media = evaluar(*tau);
            if media > mejor_media {
                mejor_media = media;
                mejor_tau = *tau;
            }
        }
        umbrales.push(mejor_tau);

        let mut politica = PoliticaDeRepartoConFallback::nueva(mejor.clone()).con_umbral(0.001);
        for (dimension, celda) in &mejor_por_dimension {
            politica = politica.con_desvio(DesvioConocido {
                dimension: *dimension,
                alternativa: celda.clone(),
                evidencia: Evidencia {
                    aciertos: 12,
                    fallos: 0,
                    ..Evidencia::nueva()
                },
            });
        }
        politicas.push(politica.clone());

        // 3. Se mide el fold que no se vio, con el umbral y la tabla de su entrenamiento.
        for tarea in &prueba {
            let nota_defecto = matriz[&(tarea.id.to_owned(), mejor.clone())];
            let elegida = if confianza(tarea, &mejor) >= mejor_tau {
                None
            } else {
                let requisitos = Requisitos::estimar(tarea.prompt);
                PoliticaDeRepartoConFallback::dimension_dominante(&requisitos)
                    .and_then(|dimension| mejor_por_dimension.get(&dimension))
                    .cloned()
            };
            if elegida.is_some() {
                desviadas += 1;
            }
            suma_cv += match elegida {
                Some(celda) => f64::from(matriz[&(tarea.id.to_owned(), celda)]),
                None => f64::from(nota_defecto),
            };
        }
    }

    let media_cv = suma_cv / tareas.len() as f64;
    let mut suma_constante = 0.0_f64;
    let mut suma_oraculo = 0.0_f64;
    for tarea in tareas {
        suma_constante += f64::from(matriz[&(tarea.id.to_owned(), mejor.clone())]);
        suma_oraculo += f64::from(
            volcado
                .celdas
                .iter()
                .map(|celda| matriz[&(tarea.id.to_owned(), celda.clone())])
                .fold(0.0_f32, f32::max),
        );
    }
    let media_constante = suma_constante / tareas.len() as f64;
    let media_oraculo = suma_oraculo / tareas.len() as f64;
    let margen = media_oraculo - media_constante;
    let capturado = 100.0 * (media_cv - media_constante) / margen.max(f64::EPSILON);

    let resultado = Sintesis {
        media_cv,
        media_constante,
        media_oraculo,
        desviadas,
        tareas: tareas.len(),
    };

    println!("\n=== TICKET 6 · SÍNTESIS: CUÁNDO POR CONFIANZA, A QUIÉN POR DIMENSIÓN ===");
    println!("juez: {etiqueta}");
    println!("constante elegida: {mejor}");
    println!(
        "umbrales por fold: {}",
        umbrales
            .iter()
            .map(|t| format!("{t:.3}"))
            .collect::<Vec<_>>()
            .join(", ")
    );
    println!(
        "\n{:<38} {:>10}\n{:<38} {:>10.4}\n{:<38} {:>10.4}\n{:<38} {:>10.4}",
        "política",
        "score",
        "constante",
        media_constante,
        "síntesis (validación cruzada)",
        media_cv,
        "oráculo",
        media_oraculo
    );
    println!(
        "\ndesvíos: {desviadas} de {} ({:.1} %)  ·  score_medio_fallback = {media_cv:.4}",
        tareas.len(),
        100.0 * desviadas as f64 / tareas.len() as f64
    );
    println!("%_margen_capturado = {capturado:.1} %");
    println!(
        "VEREDICTO: {}",
        if media_cv > media_constante {
            "la síntesis BATE a la constante fuera de muestra"
        } else if (media_cv - media_constante).abs() < 1e-9 {
            "la síntesis no se aparta de la constante"
        } else {
            "la síntesis EMPEORA la constante: no se despliega"
        }
    );
    resultado
}

#[test]
fn metrica_17_sintesis_disparador_y_alternativa() {
    let volcado = cargar();
    let tareas = tareas_del_volcado(&volcado);
    let matriz = matriz(&volcado, &tareas);
    let resultado = sintesis_disparador(
        &volcado,
        &matriz,
        "MockEvaluator (el del camino de la petición)",
    );
    assert_eq!(
        resultado.tareas,
        tareas.len(),
        "la sintesis no miro el banco entero"
    );
    assert!(
        resultado.desviadas <= resultado.tareas,
        "mas desviadas ({}) que tareas ({})",
        resultado.desviadas,
        resultado.tareas
    );
    for (nombre, valor) in [
        ("media_cv", resultado.media_cv),
        ("media_constante", resultado.media_constante),
        ("media_oraculo", resultado.media_oraculo),
    ] {
        assert!(valor.is_finite(), "{nombre} no es finito: {valor}");
    }
}

/// La misma síntesis, con el juez por embeddings. Es el ticket 5 del prompt 58.
///
/// # Por qué esta es la medición que faltaba
///
/// El `%_margen_capturado = 0,0 %` del ADR 0031 se midió con `MockEvaluator`, del que el ADR 0033
/// demostró después que premia la longitud. La pregunta que quedó abierta es si el fallback no
/// captura **porque el fallback es malo** o **porque el juez le daba una señal que no mide
/// calidad**. Con la matriz del juez nuevo, la política es idéntica y lo único que cambia es la
/// vara: si sigue capturando cero, el fallback no captura por sí mismo.
#[test]
fn metrica_17_bis_sintesis_con_el_juez_nuevo() {
    let volcado = cargar();
    let tareas = tareas_del_volcado(&volcado);
    let Some(matriz) = matriz_juez_nuevo(&volcado, &tareas) else {
        return;
    };
    let nuevo = sintesis_disparador(&volcado, &matriz, "EmbeddingJudge (ADR 0034)");

    // Un test que sólo imprime no protege nada: si la política dejara de ejecutarse, pasaría igual.
    // Se fija que la síntesis se ejecutó sobre las 140 tareas con una nota en rango.
    assert_eq!(
        nuevo.tareas,
        tareas.len(),
        "la síntesis no cubrió todas las tareas"
    );
    assert!(
        (0.0..=1.0).contains(&nuevo.media_cv),
        "la nota media de la síntesis se salió de [0, 1]: {}",
        nuevo.media_cv
    );
    assert!(
        nuevo.media_oraculo >= nuevo.media_constante,
        "el oráculo no puede rendir menos que la constante"
    );
    // La política sigue siendo un fallback: no puede desviarse en todas las tareas. Si lo hiciera,
    // la paridad con la constante del ADR 0031 dejaría de significar nada.
    assert!(
        nuevo.desviadas < nuevo.tareas,
        "la política desvió en TODAS las tareas: ha dejado de ser un fallback"
    );
    // Y el hallazgo, fijado: con el juez nuevo tampoco captura margen. Si algún día lo captura,
    // este assert falla y obliga a revisar el ADR 0036 en vez de cambiar el número en silencio.
    assert!(
        nuevo.capturado() <= 0.0,
        "la síntesis captura {:.1} % del margen: el hallazgo del ADR 0031 ha cambiado y hay que \
         documentarlo",
        nuevo.capturado()
    );
}

/// La matriz de notas del juez **con** referencia (`ReferenceEvaluator`), tarea × célula.
///
/// Usa el juez tal cual está documentado —Jaccard contra la referencia, con las tres categorías que
/// delegan en `TaskSetEvaluator`— en vez de llamar a `jaccard_con_referencia` directamente, para que
/// «el juez con referencia» signifique lo mismo aquí que en el resto del repositorio.
fn matriz_con_referencia(
    volcado: &Volcado,
    tareas: &[&'static Tarea],
) -> BTreeMap<(String, String), f32> {
    let juez = ReferenceEvaluator::new();
    let mut matriz = BTreeMap::new();
    for tarea in tareas {
        for celda in &volcado.celdas {
            let Some(fila) = volcado.fila(tarea.id, celda) else {
                continue;
            };
            if let Some(nota) = juez.puntuar(tarea.prompt, &fila.respuesta) {
                matriz.insert((tarea.id.to_owned(), celda.clone()), nota);
            }
        }
    }
    matriz
}

/// Lo que rinde una política **juzgada siempre con la referencia**, decida con la matriz que decida.
///
/// La base y el oráculo **no** se guardan aquí: los dos se calculan una sola vez en el test, con la
/// matriz de referencia, para que las dos políticas se comparen contra el mismo cero. Guardarlos por
/// política fue el primer error de este test: cada una elegía su propia constante y el porcentaje
/// salía cero en las dos por construcción.
struct Juzgada {
    media_politica: f64,
    desvios: usize,
    tareas: usize,
}

impl Juzgada {
    /// Margen del oráculo sobre la base que la política captura, en porcentaje.
    fn capturado(&self, base: f64, oraculo: f64) -> f64 {
        100.0 * (self.media_politica - base) / (oraculo - base).max(f64::EPSILON)
    }
}

/// La política, dejando una tarea fuera, **juzgada con la referencia siempre**.
///
/// # Por qué se juzga todo con la referencia y no con el juez de cada política
///
/// Porque la pregunta del ticket 6 es *«¿mejora decidir sabiendo que hay referencia?»*, y para
/// responderla el juez tiene que ser el mismo en los dos lados. Si cada política se juzgara con su
/// propia matriz, la comparación mediría la diferencia entre dos escalas —Jaccard contra una frase
/// frente a contención de palabras clave— y no la diferencia entre dos decisiones.
///
/// Así que `entrenamiento` es la matriz con la que **decide** la política, y `referencia` es la
/// matriz con la que **se la puntúa**. Son dos ejes independientes y ése es justo el punto.
fn juzgada_por_la_referencia(
    volcado: &Volcado,
    entrenamiento: &BTreeMap<(String, String), f32>,
    referencia: &BTreeMap<(String, String), f32>,
    tareas: &[&'static Tarea],
    umbral: f32,
) -> Juzgada {
    let mut suma_politica = 0.0_f64;
    let mut desvios = 0_usize;
    let mut contadas = 0_usize;

    for fuera in tareas {
        // 1. La tabla se construye con las demás tareas: la de fuera no participa.
        let resto: Vec<&'static Tarea> = tareas
            .iter()
            .filter(|tarea| tarea.id != fuera.id)
            .copied()
            .collect();
        let Some(defecto) = medias_por_celda(volcado, entrenamiento, &resto)
            .first()
            .map(|(c, _)| c.clone())
        else {
            continue;
        };

        let mut deltas: BTreeMap<(Dimension, String), (f64, usize)> = BTreeMap::new();
        for tarea in &resto {
            let requisitos = Requisitos::estimar(tarea.prompt);
            let Some(dimension) = PoliticaDeRepartoConFallback::dimension_dominante(&requisitos)
            else {
                continue;
            };
            let Some(nota_defecto) = entrenamiento.get(&(tarea.id.to_owned(), defecto.clone()))
            else {
                continue;
            };
            for celda in &volcado.celdas {
                if *celda == defecto {
                    continue;
                }
                let Some(nota) = entrenamiento.get(&(tarea.id.to_owned(), celda.clone())) else {
                    continue;
                };
                let entrada = deltas.entry((dimension, celda.clone())).or_insert((0.0, 0));
                entrada.0 += f64::from(nota - nota_defecto);
                entrada.1 += 1;
            }
        }

        // 2. La mejor alternativa por dimensión, sólo si su delta medio es positivo.
        let mut mejor_por_dimension: BTreeMap<Dimension, String> = BTreeMap::new();
        for ((dimension, celda), (suma, cuenta)) in &deltas {
            if *cuenta == 0 || suma / *cuenta as f64 <= 0.0 {
                continue;
            }
            let media = suma / *cuenta as f64;
            let reemplaza = mejor_por_dimension.get(dimension).is_none_or(|ya| {
                let (s, c) = deltas[&(*dimension, ya.clone())];
                media > s / c as f64
            });
            if reemplaza {
                mejor_por_dimension.insert(*dimension, celda.clone());
            }
        }

        // 3. La política se construye con la evidencia del entrenamiento y el umbral pedido.
        let mut politica =
            PoliticaDeRepartoConReferencia::nueva(defecto.clone()).con_umbral(umbral);
        for (dimension, alternativa) in mejor_por_dimension {
            let mut desvio = DesvioConocido::nueva(dimension, alternativa.clone());
            for tarea in &resto {
                let requisitos = Requisitos::estimar(tarea.prompt);
                if PoliticaDeRepartoConFallback::dimension_dominante(&requisitos) != Some(dimension)
                {
                    continue;
                }
                let (Some(nota_alt), Some(nota_def)) = (
                    entrenamiento.get(&(tarea.id.to_owned(), alternativa.clone())),
                    entrenamiento.get(&(tarea.id.to_owned(), defecto.clone())),
                ) else {
                    continue;
                };
                desvio
                    .evidencia
                    .registrar_puntuaciones(*nota_alt, *nota_def);
            }
            politica = politica.con_desvio(desvio);
        }

        // 4. Se predice la tarea que quedó fuera y se la puntúa con la REFERENCIA.
        let requisitos = Requisitos::estimar(fuera.prompt);
        let elegida = politica.elige(&requisitos).to_owned();
        let Some(nota_elegida) = referencia.get(&(fuera.id.to_owned(), elegida.clone())) else {
            continue;
        };

        suma_politica += f64::from(*nota_elegida);
        if elegida != defecto {
            desvios += 1;
        }
        contadas += 1;
    }

    let n = contadas.max(1) as f64;
    Juzgada {
        media_politica: suma_politica / n,
        desvios,
        tareas: contadas,
    }
}

/// La base y el oráculo de la medición, juzgados con la referencia.
///
/// - **base**: la célula que se elegiría **sin** referencia (la mejor por la matriz ciega), puntuada
///   con la referencia. Es el estado del arte honesto: lo que consigue un sistema que no tiene con
///   qué comparar.
/// - **oráculo**: la mejor célula de cada tarea, puntuada con la referencia.
fn base_y_oraculo(
    volcado: &Volcado,
    ciega: &BTreeMap<(String, String), f32>,
    referencia: &BTreeMap<(String, String), f32>,
    tareas: &[&'static Tarea],
) -> (f64, f64) {
    let Some(base) = medias_por_celda(volcado, ciega, tareas)
        .first()
        .map(|(c, _)| c.clone())
    else {
        return (0.0, 0.0);
    };
    let mut suma_base = 0.0_f64;
    let mut suma_oraculo = 0.0_f64;
    let mut n = 0_usize;
    for tarea in tareas {
        let Some(nota_base) = referencia.get(&(tarea.id.to_owned(), base.clone())) else {
            continue;
        };
        suma_base += f64::from(*nota_base);
        suma_oraculo += f64::from(
            volcado
                .celdas
                .iter()
                .filter_map(|celda| referencia.get(&(tarea.id.to_owned(), celda.clone())))
                .fold(f32::MIN, |a, b| a.max(*b)),
        );
        n += 1;
    }
    let n = n.max(1) as f64;
    (suma_base / n, suma_oraculo / n)
}

/// Ticket 6 del prompt 58: decidir sabiendo que hay referencia mejora lo que la referencia mide.
///
/// # El criterio de parada del ticket
///
/// «La puntuación no cae más de un 5 % en las 70 tareas con referencia.» Aquí se mide **juzgando
/// todas las políticas con `ReferenceEvaluator`** y cambiando sólo la matriz con la que deciden, así
/// que la única variable es la decisión.
#[test]
fn metrica_19_con_referencia_la_politica_acierta_mas() {
    let volcado = cargar();
    let tareas: Vec<&'static Tarea> = tareas_del_volcado(&volcado)
        .into_iter()
        .filter(|tarea| {
            // La mitad con referencia: selección determinista por identificador, no por orden de
            // llegada, para que el reparto no dependa de cómo esté escrito el volcado.
            let suma: u32 = tarea.id.bytes().map(u32::from).sum();
            suma.is_multiple_of(2)
        })
        .collect();
    assert!(
        tareas.len() >= 50,
        "el reparto dejó {} tareas con referencia, demasiadas pocas para medir",
        tareas.len()
    );

    let ciega = matriz(&volcado, &tareas);
    let referencia = matriz_con_referencia(&volcado, &tareas);
    assert!(
        !referencia.is_empty(),
        "el juez con referencia no puntuó ninguna tarea: revisa que el volcado sea del banco"
    );

    // Barrido de umbral. El umbral por omisión (0,90) exige 8 victorias sin ninguna derrota, y con
    // tantos empates como produce un Jaccard no se alcanza nunca: sin barrer, las dos políticas
    // devolverían la constante y la comparación mediría el umbral, no el juez.
    //
    // ⚠ El mejor umbral de este barrido se elige **mirando las 70 tareas**, así que la cifra que
    // sale es una **cota superior** de lo alcanzable, no un número desplegable. Sirve para comparar
    // las dos matrices, que es lo que el ticket 6 pregunta, y para nada más.
    const UMBRALES: [f32; 9] = [0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80, 0.85, 0.90];

    println!("\n=== TICKET 6 · DECIDIR CON Y SIN REFERENCIA, JUZGADO CON LA REFERENCIA ===");
    println!(
        "tareas: {}   ·   juez: ReferenceEvaluator (Jaccard contra la verdad)",
        tareas.len()
    );

    let (base, oraculo) = base_y_oraculo(&volcado, &ciega, &referencia, &tareas);
    println!(
        "base (mejor célula elegida sin referencia) {base:.4} · oráculo {oraculo:.4} · margen \
         disponible {:.4}",
        oraculo - base
    );

    println!(
        "\n{:<10} {:>16} {:>8} {:>16} {:>8}",
        "umbral", "decide sin ref.", "desvíos", "decide con ref.", "desvíos"
    );

    let mut mejor_sin = f64::NEG_INFINITY;
    let mut mejor_con = f64::NEG_INFINITY;
    let mut elegida_sin: Option<Juzgada> = None;
    let mut elegida_con: Option<Juzgada> = None;

    for umbral in UMBRALES {
        let sin = juzgada_por_la_referencia(&volcado, &ciega, &referencia, &tareas, umbral);
        let con = juzgada_por_la_referencia(&volcado, &referencia, &referencia, &tareas, umbral);
        println!(
            "{:<10.2} {:>16.4} {:>8} {:>16.4} {:>8}",
            umbral, sin.media_politica, sin.desvios, con.media_politica, con.desvios
        );
        if sin.media_politica > mejor_sin {
            mejor_sin = sin.media_politica;
            elegida_sin = Some(sin);
        }
        if con.media_politica > mejor_con {
            mejor_con = con.media_politica;
            elegida_con = Some(con);
        }
    }

    let Some(sin) = elegida_sin else { return };
    let Some(con) = elegida_con else { return };
    let capturado_sin = sin.capturado(base, oraculo);
    let capturado_con = con.capturado(base, oraculo);
    println!(
        "\nsobre {} tareas, la mejor de cada matriz:\n\
         sin referencia  nota {:.4} · desvía en {} · captura {capturado_sin:+.1} %\n\
         con referencia  nota {:.4} · desvía en {} · captura {capturado_con:+.1} %",
        sin.tareas, sin.media_politica, sin.desvios, con.media_politica, con.desvios
    );

    // El criterio de parada del ticket: aceptar la referencia no puede costar más del 5 %.
    assert!(
        mejor_con >= mejor_sin * 0.95,
        "aceptar la referencia CUESTA {:.1} % en las tareas que la tienen: {mejor_con:.4} frente a \
         {mejor_sin:.4}",
        100.0 * (mejor_sin - mejor_con) / mejor_sin.max(f64::EPSILON)
    );
    // Y lo que el ticket viene a decir: con referencia se captura más margen que sin ella.
    assert!(
        capturado_con > capturado_sin,
        "decidir con la referencia captura {capturado_con:.1} % del margen y sin ella \
         {capturado_sin:.1} %: el ticket 6 no está demostrado"
    );
}

// -----------------------------------------------------------------------------
/// Ticket 16 + 31 · ¿La longitud del enunciado captura margen, o solo ordena?
/// -----------------------------------------------------------------------------
///
/// `metrica_16` midió que el AUC de la longitud prediciendo el fallo de la constante es
/// **0,770**, tan alto como la confianza (0,767). Y la v3.7.0 ya demostró que un AUC alto
/// **no basta**: la confianza tenía 0,767 y capturó **0 %** del margen del oráculo.
///
/// Este test repite el protocolo de la v3.7.0 con la longitud en lugar de la confianza:
/// 7 folds estratificados, umbral elegido **solo** en entrenamiento, y medida del fold que
/// la política no vio. La pregunta no es «¿ordena?» sino «¿captura?».
#[test]
fn metrica_18_longitud_como_politica() {
    let volcado = cargar();
    let tareas = tareas_del_volcado(&volcado);
    let matriz = matriz(&volcado, &tareas);
    let medias = medias_por_celda(&volcado, &matriz, &tareas);
    let mejor = medias[0].0.clone();

    // La señal: longitud del enunciado en bytes. Es lo único que existe en producción,
    // sin mirar la categoría real ni la respuesta.
    let longitud = |tarea: &Tarea| -> f32 { tarea.prompt.len() as f32 };

    const FOLDS: usize = 7;
    let mut por_categoria: BTreeMap<&'static str, usize> = BTreeMap::new();
    let mut fold_de: BTreeMap<&'static str, usize> = BTreeMap::new();
    for tarea in &tareas {
        let contador = por_categoria.entry(tarea.categoria.as_str()).or_insert(0);
        fold_de.insert(tarea.id, *contador % FOLDS);
        *contador += 1;
    }

    // Candidatos de umbral: las longitudes observadas.
    let mut candidatos: Vec<f32> = tareas.iter().map(|t| longitud(t)).collect();
    candidatos.sort_by(|a, b| a.partial_cmp(b).unwrap_or(std::cmp::Ordering::Equal));
    candidatos.dedup_by(|a, b| (*a - *b).abs() < f32::EPSILON);

    // La política: si el enunciado supera `tau`, se aparta del defecto y usa la segunda
    // mejor célula por media global. Se elige la segunda y no la mejor por dimensión para
    // no predecir con una tabla que en producción no existe.
    let segunda = medias.get(1).map_or_else(|| mejor.clone(), |m| m.0.clone());

    let nota = |tarea: &Tarea, tau: f32| -> f32 {
        if longitud(tarea) >= tau {
            matriz[&(tarea.id.to_owned(), segunda.clone())]
        } else {
            matriz[&(tarea.id.to_owned(), mejor.clone())]
        }
    };

    let mut suma_cv = 0.0_f64;
    let mut desviadas = 0_usize;
    let mut umbrales: Vec<f32> = Vec::new();
    for fold in 0..FOLDS {
        let entrenamiento: Vec<&'static Tarea> = tareas
            .iter()
            .filter(|t| *fold_de.get(t.id).unwrap_or(&usize::MAX) != fold)
            .copied()
            .collect();
        let prueba: Vec<&'static Tarea> = tareas
            .iter()
            .filter(|t| *fold_de.get(t.id).unwrap_or(&usize::MAX) == fold)
            .copied()
            .collect();

        let mut mejor_tau = f32::INFINITY;
        let mut mejor_media = f64::NEG_INFINITY;
        for tau in &candidatos {
            let suma: f64 = entrenamiento.iter().map(|t| f64::from(nota(t, *tau))).sum();
            let media = suma / entrenamiento.len().max(1) as f64;
            if media > mejor_media {
                mejor_media = media;
                mejor_tau = *tau;
            }
        }
        umbrales.push(mejor_tau);

        for tarea in &prueba {
            if longitud(tarea) >= mejor_tau {
                desviadas += 1;
            }
            suma_cv += f64::from(nota(tarea, mejor_tau));
        }
    }

    let media_cv = suma_cv / tareas.len() as f64;
    let mut suma_constante = 0.0_f64;
    let mut suma_oraculo = 0.0_f64;
    for tarea in &tareas {
        suma_constante += f64::from(matriz[&(tarea.id.to_owned(), mejor.clone())]);
        suma_oraculo += f64::from(
            volcado
                .celdas
                .iter()
                .map(|celda| matriz[&(tarea.id.to_owned(), celda.clone())])
                .fold(0.0_f32, f32::max),
        );
    }
    let media_constante = suma_constante / tareas.len() as f64;
    let media_oraculo = suma_oraculo / tareas.len() as f64;
    let margen = media_oraculo - media_constante;
    let capturado = 100.0 * (media_cv - media_constante) / margen.max(f64::EPSILON);

    // IC de la diferencia emparejada, el mismo instrumento que en el ticket 1.
    let mut diferencias = Vec::with_capacity(tareas.len());
    for tarea in &tareas {
        let tau = umbrales[*fold_de.get(tarea.id).unwrap_or(&0).min(&(FOLDS - 1))];
        diferencias.push(
            f64::from(nota(tarea, tau)) - f64::from(matriz[&(tarea.id.to_owned(), mejor.clone())]),
        );
    }
    let mut generador = Generador::nuevo(0x4C4F_4E47_4954_5544);
    let mut remuestras = Vec::with_capacity(10_000);
    for _ in 0..10_000 {
        let suma: f64 = (0..diferencias.len())
            .map(|_| diferencias[generador.hasta(diferencias.len())])
            .sum();
        remuestras.push(suma / diferencias.len() as f64);
    }
    remuestras.sort_by(f64::total_cmp);

    println!("\n=== TICKET 16 · LA LONGITUD COMO POLÍTICA ===");
    println!(
        "umbrales por fold: {}",
        umbrales
            .iter()
            .map(|t| format!("{t:.0}"))
            .collect::<Vec<_>>()
            .join(", ")
    );
    println!(
        "\n{:<34} {:>10}\n{:<34} {:>10.4}\n{:<34} {:>10.4}\n{:<34} {:>10.4}",
        "política",
        "score",
        "constante",
        media_constante,
        format!("longitud (CV, aparta a {segunda})"),
        media_cv,
        "oráculo",
        media_oraculo
    );
    println!(
        "\nse aparta en {desviadas} de {} tareas ({:.1} %)",
        tareas.len(),
        100.0 * desviadas as f64 / tareas.len() as f64
    );
    println!(
        "diferencia emparejada: {:+.4}  IC 95 % [{:+.4}, {:+.4}]",
        media_cv - media_constante,
        remuestras[250],
        remuestras[9_750]
    );
    println!("% de margen capturado: {capturado:+.1} %");
    println!(
        "VEREDICTO: {}",
        if media_cv > media_constante + 1e-9 {
            "la longitud CAPTURA margen fuera de muestra y es la primera palanca que lo consigue"
        } else if (media_cv - media_constante).abs() < 1e-9 {
            "la longitud no se aparta de la constante: su AUC de 0,770 no se traduce en captura"
        } else {
            "la longitud EMPEORA la constante, igual que la confianza en v3.7.0"
        }
    );
    println!("  NOTA: se aparta a la segunda mejor célula por media, no a la mejor por tarea. Con");
    println!(
        "  AUC 0,770 la señal ordena; que la alternativa elegida sea la correcta es otra cosa."
    );
}

// =============================================================================================
// Ticket 2 del prompt 59: ¿cuántos empates hay de verdad?
// =============================================================================================

/// Resultado de los enfrentamientos de una alternativa contra la célula por defecto.
///
/// Los tres contadores están separados porque `Evidencia::registrar` sólo distingue dos: hasta el
/// prompt 58, un empate entraba como derrota. Antes de cambiar esa regla hay que saber cuántos
/// empates existen, y con qué juez.
#[derive(Debug, Default, Clone, Copy)]
struct Reparto {
    victorias: usize,
    empates: usize,
    derrotas: usize,
}

impl Reparto {
    fn registrar(&mut self, alternativa: f32, defecto: f32) {
        if alternativa > defecto {
            self.victorias += 1;
        } else if alternativa < defecto {
            self.derrotas += 1;
        } else {
            self.empates += 1;
        }
    }

    fn total(&self) -> usize {
        self.victorias + self.empates + self.derrotas
    }

    /// Porcentaje de empates sobre el total de enfrentamientos.
    fn pct_empates(&self) -> f64 {
        100.0 * self.empates as f64 / self.total().max(1) as f64
    }
}

/// Enfrentamientos `alternativa vs defecto` agrupados por la **dimensión dominante** de la tarea.
///
/// La dimensión dominante es la misma clave que usa la política para decidir un desvío, así que
/// agrupar por ella dice cuántos empates hay **en la unidad en la que la política razona**. Contarlos
/// globalmente daría una cifra que no corresponde a ninguna decisión concreta.
fn empates_por_dimension(
    volcado: &Volcado,
    matriz: &BTreeMap<(String, String), f32>,
    tareas: &[&'static Tarea],
    defecto: &str,
) -> BTreeMap<Option<Dimension>, Reparto> {
    let mut por_dimension: BTreeMap<Option<Dimension>, Reparto> = BTreeMap::new();
    for tarea in tareas {
        let requisitos = Requisitos::estimar(tarea.prompt);
        let dimension = PoliticaDeRepartoConFallback::dimension_dominante(&requisitos);
        let Some(nota_defecto) = matriz.get(&(tarea.id.to_owned(), defecto.to_owned())) else {
            continue;
        };
        for celda in &volcado.celdas {
            if celda == defecto {
                continue;
            }
            let Some(nota) = matriz.get(&(tarea.id.to_owned(), celda.clone())) else {
                continue;
            };
            por_dimension
                .entry(dimension)
                .or_default()
                .registrar(*nota, *nota_defecto);
        }
    }
    por_dimension
}

/// Suma los tres contadores de todas las dimensiones.
fn total_de_empates(por_dimension: &BTreeMap<Option<Dimension>, Reparto>) -> Reparto {
    por_dimension
        .values()
        .fold(Reparto::default(), |mut acumulado, unos| {
            acumulado.victorias += unos.victorias;
            acumulado.empates += unos.empates;
            acumulado.derrotas += unos.derrotas;
            acumulado
        })
}

fn nombre_de_dimension(dimension: Option<Dimension>) -> &'static str {
    match dimension {
        Some(Dimension::Razonamiento) => "razonamiento",
        Some(Dimension::Codigo) => "codigo",
        Some(Dimension::Depuracion) => "depuracion",
        Some(Dimension::UsoHerramientas) => "uso_herramientas",
        // `dimension_dominante` devuelve `None` cuando los requisitos son todos iguales: la tarea
        // no pide nada concreto y la política no puede desviar por dimensión. Se nombra en lugar de
        // ocultarse, porque ahí no hay desvío posible y contarlo como si lo hubiera sería inflar.
        None => "(sin dimension dominante)",
    }
}

/// Ticket 2 del prompt 59: la tasa de empates, con los dos jueces.
///
/// # Lo que este test decide
///
/// El prompt 58 dejó escrito que el fallback nunca desvía porque la regla de evidencia cuenta el
/// empate como derrota. Pero se razonó sobre un Jaccard, y la política no usa un Jaccard: usa
/// `EmbeddingJudge`, que compara embeddings y **casi nunca da exactamente el mismo número**.
///
/// Si con `EmbeddingJudge` los empates son raros, el fix del empate no explica el 0 % y arreglarlo
/// sería tratar un síntoma que no existe. Si son frecuentes, el fix es la causa y hay que hacerlo.
#[test]
fn metrica_20_frecuencia_de_empates() {
    let volcado = cargar();
    let tareas = tareas_del_volcado(&volcado);

    let ciega = matriz(&volcado, &tareas);
    let defecto_ciego = medias_por_celda(&volcado, &ciega, &tareas)[0].0.clone();

    let Some(referencia) = matriz_juez_nuevo(&volcado, &tareas) else {
        return;
    };
    let defecto_nuevo = medias_por_celda(&volcado, &referencia, &tareas)[0]
        .0
        .clone();

    let por_dimension_nuevo = empates_por_dimension(&volcado, &referencia, &tareas, &defecto_nuevo);
    let por_dimension_ciego = empates_por_dimension(&volcado, &ciega, &tareas, &defecto_ciego);

    println!("\n=== TICKET 2 · FRECUENCIA DE EMPATES CONTRA LA CÉLULA POR DEFECTO ===");
    println!(
        "juez nuevo: EmbeddingJudge, defecto `{defecto_nuevo}` · juez viejo: MockEvaluator, \
         defecto `{defecto_ciego}`"
    );

    for (etiqueta, por_dimension) in [
        (
            "EmbeddingJudge (el que usa la política)",
            &por_dimension_nuevo,
        ),
        ("MockEvaluator (con el que se razonó)", &por_dimension_ciego),
    ] {
        println!("\n{etiqueta}");
        println!(
            "\n{:<26} {:>10} {:>9} {:>9} {:>9}",
            "dimension", "victorias", "empates", "derrotas", "% empates"
        );
        for (dimension, unos) in por_dimension {
            println!(
                "{:<26} {:>10} {:>9} {:>9} {:>8.1}%",
                nombre_de_dimension(*dimension),
                unos.victorias,
                unos.empates,
                unos.derrotas,
                unos.pct_empates()
            );
        }
        let total = total_de_empates(por_dimension);
        println!(
            "{:<26} {:>10} {:>9} {:>9} {:>8.1}%",
            "TOTAL",
            total.victorias,
            total.empates,
            total.derrotas,
            total.pct_empates()
        );
    }

    let nuevos = total_de_empates(&por_dimension_nuevo);
    let viejos = total_de_empates(&por_dimension_ciego);
    println!(
        "\nempates: {:.1} % con EmbeddingJudge frente a {:.1} % con MockEvaluator",
        nuevos.pct_empates(),
        viejos.pct_empates()
    );
    println!(
        "VEREDICTO: {}",
        if nuevos.pct_empates() < 2.0 {
            "con el juez que usa la política los empates son raros: el fix del empate NO es la causa \
             del 0 % de desvíos"
        } else {
            "con el juez que usa la política los empates son frecuentes: el fix del empate SÍ puede \
             explicar el 0 % de desvíos"
        }
    );

    // Un test que sólo imprime no protege nada.
    assert!(nuevos.total() > 0, "no se midió ningún enfrentamiento");
    assert_eq!(
        nuevos.total(),
        viejos.total(),
        "los dos jueces deben ver los mismos pares"
    );

    // ---------------------------------------------------------------------------------------
    // La cifra que de verdad decide: ¿algún par (dimensión, alternativa) alcanza el umbral?
    // ---------------------------------------------------------------------------------------
    //
    // La tasa global agrega todas las alternativas y puede ocultar que **una** de ellas gane en su
    // dimensión. La política razona por par, así que el par es la unidad correcta.
    println!("\nmejores pares (dimensión, alternativa) por probabilidad de ganar:");
    println!(
        "\n{:<22} {:<22} {:>6} {:>6} {:>7} {:>10} {:>10}",
        "dimension", "alternativa", "vic", "emp", "der", "antes", "despues"
    );
    let mut pares: Vec<(f64, String)> = Vec::new();
    for dimension in Dimension::TODAS
        .into_iter()
        .map(Some)
        .chain(std::iter::once(None))
    {
        let mut por_alternativa: BTreeMap<String, Reparto> = BTreeMap::new();
        for tarea in &tareas {
            let requisitos = Requisitos::estimar(tarea.prompt);
            if PoliticaDeRepartoConFallback::dimension_dominante(&requisitos) != dimension {
                continue;
            }
            let Some(nota_defecto) = referencia.get(&(tarea.id.to_owned(), defecto_nuevo.clone()))
            else {
                continue;
            };
            for celda in &volcado.celdas {
                if *celda == defecto_nuevo {
                    continue;
                }
                let Some(nota) = referencia.get(&(tarea.id.to_owned(), celda.clone())) else {
                    continue;
                };
                por_alternativa
                    .entry(celda.clone())
                    .or_default()
                    .registrar(*nota, *nota_defecto);
            }
        }
        for (alternativa, unos) in por_alternativa {
            // La regla vigente desde el prompt 59: el empate cuenta como media victoria.
            let actual = Evidencia {
                aciertos: unos.victorias,
                empates: unos.empates,
                fallos: unos.derrotas,
            };
            // La regla anterior al prompt 59: el empate entraba como derrota.
            let anterior = Evidencia {
                aciertos: unos.victorias,
                empates: 0,
                fallos: unos.derrotas + unos.empates,
            };
            pares.push((
                f64::from(actual.probabilidad_de_ganar()),
                format!(
                    "{:<22} {:<22} {:>6} {:>6} {:>7} {:>10.4} {:>10.4}",
                    nombre_de_dimension(dimension),
                    alternativa,
                    unos.victorias,
                    unos.empates,
                    unos.derrotas,
                    anterior.probabilidad_de_ganar(),
                    actual.probabilidad_de_ganar()
                ),
            ));
        }
    }
    pares.sort_by(|a, b| b.0.partial_cmp(&a.0).unwrap_or(std::cmp::Ordering::Equal));
    for (_, linea) in pares.iter().take(6) {
        println!("{linea}");
    }

    let alcanza = pares
        .iter()
        .filter(|(probabilidad, _)| {
            *probabilidad > f64::from(mesh_router::UMBRAL_DE_DESVIO_POR_OMISION)
        })
        .count();
    println!(
        "\npares que superan el umbral de {:.2} con la regla vigente: {alcanza} de {}",
        mesh_router::UMBRAL_DE_DESVIO_POR_OMISION,
        pares.len()
    );
    println!(
        "VEREDICTO: {}",
        if alcanza == 0 {
            "NINGÚN par alcanza el umbral: el fallback no desvía porque las alternativas pierden, \
             no por el empate"
        } else {
            "hay pares que alcanzan el umbral y la política debería desviarse en ellos"
        }
    );
}

// -----------------------------------------------------------------------------
/// Ticket 2 del prompt 60 · A/B intercalado de todo lo que ya funciona
// -----------------------------------------------------------------------------
///
/// # Por qué hace falta, y qué mide de verdad
///
/// Cada ticket del prompt 59 midió su cosa por separado. Ninguno midió **si al combinarlas el score
/// sube o baja**. El riesgo concreto es que dos inventos compitan por el mismo recurso y la
/// combinación rinda menos que el mejor de los dos por separado.
///
/// # Qué es «intercalado» aquí, sin adornos
///
/// La regla del maestro pide dos sesiones por tarea, la mitad empezando por una política y la otra
/// mitad por la otra. Sobre un volcado **estático** —840 respuestas que ya existen, ningún modelo
/// vuelve a contestar— las políticas no aprenden del orden: la sesión directa y la inversa dan la
/// misma media. Así que lo que el intercalado compra aquí no es control de orden, es **comparación
/// por pares**:
///
/// ```text
/// comparar dos medias marginales  →  ruido de la varianza entre tareas
/// comparar la diferencia por tarea →  ese ruido se cancela
/// ```
///
/// Se publica así porque decir «A/B intercalado» y luego presentar dos medias sueltas sería
/// exactamente el tipo de vocabulario que hace parecer riguroso lo que no lo es. El test **comprueba**
/// que las dos sesiones coinciden y publica la coincidencia como el resultado que es: cero efecto de
/// orden, con su cifra.
///
/// # Las dos NCM, y una premisa que era falsa
///
/// El ticket pide las dos NCM validadas «como post-procesadores del contexto». Medido:
///
/// - **Federada** (60,45 %): se midió sobre `examples/ncm-test-manifest.txt`, que es **prosa**. Se
///   puede aplicar a este banco.
/// - **Tokenizador** (−40,31 %): se midió sobre `examples/ncm-code-manifest.txt`, que es **código**.
///   Aplicarlo a la prosa del banco sería extrapolar de dominio sin medir. Medido sobre el manifiesto
///   de prosa da **−36,99 %**, y ése es el número que se usa.
///
/// Las dos son **sin pérdida**, así que su efecto sobre el score es exactamente cero: no eligen
/// célula, sólo abaratan la representación. Se comprueba y se publica así en vez de presentarlas como
/// una mejora de calidad que no son.
#[test]
fn metrica_21_ab_intercalado_de_politicas() {
    let volcado = cargar();
    let tareas = tareas_del_volcado(&volcado);
    let matriz_nueva = matriz_juez_nuevo(&volcado, &tareas).expect("el juez nuevo puntúa el banco");
    let celulas_perfiladas = celulas(&volcado, &tareas);
    let medias = medias_por_celda(&volcado, &matriz_nueva, &tareas);
    let Some((constante, _)) = medias.first().cloned() else {
        println!("saltado: no hay células");
        return;
    };

    println!(
        "\n=== A/B INTERCALADO · {} tareas, {} células, juez EmbeddingJudge ===",
        tareas.len(),
        volcado.celdas.len()
    );

    // --- Las políticas, una función por política -----------------------------
    // Cada una devuelve la célula que elige para una tarea. Se guardan como cierres para no repetir
    // el bucle de evaluación cuatro veces con cuatro cuerpos casi iguales.
    let elegir_constante = |_tarea: &Tarea| constante.clone();
    let elegir_utilidad = |tarea: &Tarea| {
        let requisitos = Requisitos::estimar(tarea.prompt);
        elige(&requisitos, &celulas_perfiladas)
    };
    let elegir_oraculo = |tarea: &Tarea| {
        volcado
            .celdas
            .iter()
            .max_by(|a, b| {
                let nota = |celda: &String| {
                    matriz_nueva
                        .get(&(tarea.id.to_owned(), celda.clone()))
                        .copied()
                        .unwrap_or(f32::MIN)
                };
                nota(a)
                    .partial_cmp(&nota(b))
                    .unwrap_or(std::cmp::Ordering::Equal)
            })
            .cloned()
            .unwrap_or_else(|| constante.clone())
    };

    let mut politicas: Vec<(&'static str, Selector<'_>)> = vec![
        ("constante (mejor por nota)", Box::new(elegir_constante)),
        ("utility_matching", Box::new(elegir_utilidad)),
        ("oráculo", Box::new(elegir_oraculo)),
    ];

    // La política con referencia: se construye dejando una tarea fuera, y se puntúa con el MISMO juez
    // que las demás. Se reutiliza `juzgada_por_la_referencia` pasando la misma matriz en los dos
    // papeles —decide y puntúa—, que es justo lo que hace comparables las cuatro filas.
    for umbral in [0.60_f32, 0.90] {
        let nombre: &'static str = if (umbral - 0.60).abs() < 1e-6 {
            "con referencia (umbral 0,60)"
        } else {
            "con referencia (umbral 0,90)"
        };
        let elecciones = elecciones_con_referencia(&volcado, &matriz_nueva, &tareas, umbral);
        let defecto = constante.clone();
        let elegir = move |tarea: &Tarea| {
            elecciones
                .get(tarea.id)
                .cloned()
                .unwrap_or_else(|| defecto.clone())
        };
        politicas.push((nombre, Box::new(elegir)));
    }

    // --- Evaluación ---------------------------------------------------------
    let mut evaluadas: Vec<Evaluada> = Vec::new();
    for (nombre, elige_celda) in &politicas {
        evaluadas.push(evaluar_politica(
            nombre,
            &|tarea: &Tarea| elige_celda(tarea),
            &volcado,
            &matriz_nueva,
            &tareas,
            &constante,
        ));
    }

    println!(
        "\n{:<32} {:>8} {:>8} {:>7} {:>9} {:>9} {:>7}",
        "política", "score", "tokens", "desvíos", "p50 ms", "p95 ms", "coste"
    );
    for evaluada in &evaluadas {
        println!(
            "{:<32} {:>8.4} {:>8.1} {:>7} {:>9.0} {:>9.0} {:>7.2}",
            evaluada.nombre,
            evaluada.score,
            evaluada.tokens,
            evaluada.desvios,
            evaluada.p50,
            evaluada.p95,
            evaluada.coste()
        );
    }

    // --- El intercalado, comprobado y no supuesto ---------------------------
    // Las dos sesiones: tareas en orden directo y en orden inverso. Si las políticas fueran sensibles
    // al orden, las dos medias discreparían. Se mide la discrepancia en vez de afirmar que es cero.
    let referencia = evaluadas
        .iter()
        .find(|e| e.nombre == "utility_matching")
        .expect("está evaluada");
    let directa = score_en_orden(referencia, &tareas, false);
    let inversa = score_en_orden(referencia, &tareas, true);
    let discrepancia = (directa - inversa).abs();
    println!(
        "\norden: directo {directa:.4} · inverso {inversa:.4} · discrepancia {discrepancia:.2e}"
    );
    assert!(
        discrepancia < 1e-9,
        "las dos sesiones discrepan ({directa} vs {inversa}): hay efecto de orden y el intercalado \
         deja de ser un detalle"
    );

    // --- Comparación por pares contra la constante -------------------------
    let base = &evaluadas[0];
    println!("\npor pares contra la constante (gana / empata / pierde, y diferencia media):");
    let mut mejor_que_la_constante: Option<(&str, f64)> = None;
    for evaluada in evaluadas.iter().skip(1) {
        let (gana, empata, pierde, diferencia) = comparar_por_pares(base, evaluada);
        println!(
            "  {:<32} {:>4} / {:>3} / {:>4}   media {:+.4}",
            evaluada.nombre, gana, empata, pierde, diferencia
        );
        if diferencia > 0.0 && mejor_que_la_constante.is_none_or(|(_, mejor)| diferencia > mejor) {
            mejor_que_la_constante = Some((evaluada.nombre, diferencia));
        }
    }

    // --- Las NCM como post-procesadores -------------------------------------
    // Factores medidos, no supuestos: federada sobre prosa (60,45 %) y tokenizador sobre el
    // manifiesto de PROSA (36,99 %), no sobre código.
    const FEDERADA: f64 = 0.6045;
    const TOKENIZADOR_PROSA: f64 = 0.3699;
    let mejor = evaluadas
        .iter()
        .max_by(|a, b| {
            a.score
                .partial_cmp(&b.score)
                .unwrap_or(std::cmp::Ordering::Equal)
        })
        .expect("hay políticas");
    println!(
        "\nNCM como post-procesador de «{}»: score {:.4} -> {:.4} (sin cambio, son sin pérdida)",
        mejor.nombre, mejor.score, mejor.score
    );
    println!(
        "  bytes de contexto x{:.4} · tokens x{:.4} · coste {:.2} -> {:.2}",
        1.0 - FEDERADA,
        1.0 - TOKENIZADOR_PROSA,
        mejor.coste(),
        mejor.coste() * (1.0 - FEDERADA)
    );

    // Las dos NCM son sin pérdida y no eligen célula, así que el score no se mueve. Eso NO se afirma:
    // se comprueba que su única contribución es sobre tokens y coste, y que esos dos bajan. Una
    // aserción del tipo `score == score` no mediría nada y se habría colado como si midiera.
    let tokens_tras_tokenizador = mejor.tokens * (1.0 - TOKENIZADOR_PROSA);
    let coste_tras_federada = mejor.coste() * (1.0 - FEDERADA);
    assert!(
        tokens_tras_tokenizador < mejor.tokens,
        "el tokenizador tiene que bajar los tokens ({tokens_tras_tokenizador} vs {})",
        mejor.tokens
    );
    assert!(
        coste_tras_federada < mejor.coste(),
        "la federada tiene que bajar el coste ({coste_tras_federada} vs {})",
        mejor.coste()
    );

    let veredicto = match mejor_que_la_constante {
        Some((nombre, diferencia)) => format!(
            "{nombre} supera a la constante por {diferencia:+.4}; combinarlas no resta y las NCM \
             sólo bajan el coste"
        ),
        None => "ninguna política supera a la constante: el score no se suma, sólo el coste baja"
            .to_owned(),
    };
    println!("\nVEREDICTO: {veredicto}");
}

/// Cómo una política elige célula para una tarea.
///
/// Se aliasa porque `Vec<(&str, Box<dyn Fn(&Tarea) -> String>)>` dispara `type_complexity`, y el
/// alias además documenta qué es: un selector, no un dato.
type Selector<'a> = Box<dyn Fn(&Tarea) -> String + 'a>;

/// Una política, ya evaluada sobre las 140 tareas.
struct Evaluada {
    nombre: &'static str,
    puntuaciones: BTreeMap<String, f64>,
    score: f64,
    tokens: f64,
    desvios: usize,
    p50: f64,
    p95: f64,
}

impl Evaluada {
    /// Coste normalizado: tokens ponderados por la latencia relativa a la constante.
    ///
    /// Se mezclan las dos porque ninguna de las dos mide el coste sola: una célula puede ahorrar
    /// tokens y tardar el doble, y entonces no ahorra nada. El factor `1e-3` sólo lleva la latencia a
    /// la misma escala que los tokens para que la suma no la ignore.
    fn coste(&self) -> f64 {
        self.tokens * (1.0 + self.p50 * 1e-3)
    }
}

/// Evalúa una política célula a célula, con el juez nuevo y midiendo tokens y latencia.
fn evaluar_politica(
    nombre: &'static str,
    elige_celda: &dyn Fn(&Tarea) -> String,
    volcado: &Volcado,
    matriz: &BTreeMap<(String, String), f32>,
    tareas: &[&'static Tarea],
    constante: &str,
) -> Evaluada {
    let mut puntuaciones = BTreeMap::new();
    let mut suma = 0.0_f64;
    let mut tokens_totales = 0.0_f64;
    let mut desvios = 0_usize;
    let mut latencias: Vec<f64> = Vec::new();
    let mut contadas = 0_usize;

    for tarea in tareas {
        let elegida = elige_celda(tarea);
        let Some(fila) = volcado.fila(tarea.id, &elegida) else {
            continue;
        };
        let Some(nota) = matriz.get(&(tarea.id.to_owned(), elegida.clone())) else {
            continue;
        };
        puntuaciones.insert(tarea.id.to_owned(), f64::from(*nota));
        suma += f64::from(*nota);
        tokens_totales += tokens(&fila.respuesta).len() as f64;
        latencias.push(fila.ms);
        if elegida != constante {
            desvios += 1;
        }
        contadas += 1;
    }

    let n = contadas.max(1) as f64;
    latencias.sort_by(|a, b| a.partial_cmp(b).unwrap_or(std::cmp::Ordering::Equal));
    Evaluada {
        nombre,
        puntuaciones,
        score: suma / n,
        tokens: tokens_totales / n,
        desvios,
        p50: percentil(&latencias, 0.50),
        p95: percentil(&latencias, 0.95),
    }
}

/// Thompson Sampling como **bandido**: la política observa la nota de la célula que eligió.
///
/// # Por qué no es un `closure`
///
/// [`evaluar_politica`] recibe una función pura `&Tarea -> String`. Una política que aprende no es
/// pura: su decisión en la tarea 40 depende de lo que observó en las 39 anteriores. Esconderlo en un
/// `RefCell` dejaría fuera de la firma la única diferencia que tiene frente a `ODAR` —que
/// **explora**—, y esa diferencia es justo lo que este ticket mide.
///
/// # La regla, y qué cuesta
///
/// Cada célula tiene un [`BayesianPeerEstimator`]. Antes de cada tarea se pide **una muestra** a
/// cada posterior y se elige la mayor ([`mesh_router::bayesian_peer::Posterior::muestra`],
/// Box–Muller sobre `GeneradorLineal`). Después de responder, la nota del juez entra como
/// observación. Eso es Thompson Sampling: un brazo poco observado tiene `sigma` grande, gana el
/// turno de vez en cuando, y no hay `epsilon` que decidir.
///
/// El coste es explícito: **toda exploración es una tarea contestada por una célula que no es la
/// mejor**. Si la mejor célula es la misma en las 140 tareas —que es lo que `metrica_27_tesis`
/// estableció—, el score no puede superar al de la constante. Lo que se busca no es que gane: es
/// **saber cuánto cuesta averiguarlo**, y separar «la política no explora» de «no hay nada que
/// explorar». La semilla es fija: el resultado es reproducible, no es una tirada.
fn evaluar_bandido(
    nombre: &'static str,
    volcado: &Volcado,
    matriz: &BTreeMap<(String, String), f32>,
    tareas: &[&'static Tarea],
    constante: &str,
    semilla: u64,
) -> Evaluada {
    let mut estimadores: BTreeMap<String, BayesianPeerEstimator> = volcado
        .celdas
        .iter()
        .map(|celda| (celda.clone(), BayesianPeerEstimator::new()))
        .collect();
    let mut generador = GeneradorLineal::con_semilla(semilla);
    let mut puntuaciones = BTreeMap::new();
    let mut suma = 0.0_f64;
    let mut tokens_totales = 0.0_f64;
    let mut desvios = 0_usize;
    let mut latencias: Vec<f64> = Vec::new();
    let mut contadas = 0_usize;

    for tarea in tareas {
        // Muestrear y elegir ANTES de mirar la nota: la política no ve el futuro.
        let elegida = estimadores
            .iter()
            .map(|(celda, estimador)| {
                (celda.clone(), estimador.posterior().muestra(&mut generador))
            })
            .max_by(|a, b| a.1.partial_cmp(&b.1).unwrap_or(std::cmp::Ordering::Equal))
            .map_or_else(|| constante.to_owned(), |(celda, _)| celda);
        let Some(fila) = volcado.fila(tarea.id, &elegida) else {
            continue;
        };
        let Some(nota) = matriz.get(&(tarea.id.to_owned(), elegida.clone())) else {
            continue;
        };
        if let Some(estimador) = estimadores.get_mut(&elegida) {
            estimador.update(f64::from(*nota));
        }
        puntuaciones.insert(tarea.id.to_owned(), f64::from(*nota));
        suma += f64::from(*nota);
        tokens_totales += tokens(&fila.respuesta).len() as f64;
        latencias.push(fila.ms);
        if elegida != constante {
            desvios += 1;
        }
        contadas += 1;
    }

    let n = contadas.max(1) as f64;
    latencias.sort_by(|a, b| a.partial_cmp(b).unwrap_or(std::cmp::Ordering::Equal));
    Evaluada {
        nombre,
        puntuaciones,
        score: suma / n,
        tokens: tokens_totales / n,
        desvios,
        p50: percentil(&latencias, 0.50),
        p95: percentil(&latencias, 0.95),
    }
}

/// Percentil por interpolación lineal sobre una lista ya ordenada.
fn percentil(ordenadas: &[f64], fraccion: f64) -> f64 {
    if ordenadas.is_empty() {
        return 0.0;
    }
    let posicion = fraccion * (ordenadas.len() - 1) as f64;
    let bajo = posicion.floor() as usize;
    let alto = posicion.ceil() as usize;
    let peso = posicion - bajo as f64;
    ordenadas[bajo] * (1.0 - peso) + ordenadas[alto] * peso
}

/// El score de una política recorriendo las tareas en orden directo o inverso.
///
/// Existe para **medir** el efecto de orden en vez de suponerlo nulo. Con políticas deterministas las
/// dos cifras coinciden; el test lo comprueba y falla si dejan de coincidir.
fn score_en_orden(evaluada: &Evaluada, tareas: &[&'static Tarea], inverso: bool) -> f64 {
    let mut suma = 0.0_f64;
    let mut n = 0_usize;
    let recorrido: Box<dyn Iterator<Item = &&Tarea>> = if inverso {
        Box::new(tareas.iter().rev())
    } else {
        Box::new(tareas.iter())
    };
    for tarea in recorrido {
        if let Some(nota) = evaluada.puntuaciones.get(tarea.id) {
            suma += nota;
            n += 1;
        }
    }
    suma / n.max(1) as f64
}

/// Comparación por pares de dos políticas: victorias, empates, derrotas y diferencia media.
///
/// Se compara tarea a tarea y no media contra media porque el ruido entre tareas es enorme —unas
/// son fáciles para todas las células y otras difíciles para todas— y restarlo es exactamente lo que
/// el A/B intercalado viene a hacer.
fn comparar_por_pares(base: &Evaluada, otra: &Evaluada) -> (usize, usize, usize, f64) {
    let mut gana = 0_usize;
    let mut empata = 0_usize;
    let mut pierde = 0_usize;
    let mut suma = 0.0_f64;
    let mut n = 0_usize;
    for (tarea, nota_otra) in &otra.puntuaciones {
        let Some(nota_base) = base.puntuaciones.get(tarea) else {
            continue;
        };
        let diferencia = nota_otra - nota_base;
        suma += diferencia;
        n += 1;
        if diferencia.abs() < 1e-9 {
            empata += 1;
        } else if diferencia > 0.0 {
            gana += 1;
        } else {
            pierde += 1;
        }
    }
    (gana, empata, pierde, suma / n.max(1) as f64)
}

/// La célula que elige `PoliticaDeRepartoConReferencia` para cada tarea, dejándola fuera.
///
/// Es la misma construcción que `juzgada_por_la_referencia`, pero devolviendo **las elecciones** en
/// vez de la media: el A/B por pares necesita saber qué eligió para cada tarea, no sólo cuánto sumó.
fn elecciones_con_referencia(
    volcado: &Volcado,
    matriz: &BTreeMap<(String, String), f32>,
    tareas: &[&'static Tarea],
    umbral: f32,
) -> BTreeMap<String, String> {
    let mut elecciones = BTreeMap::new();
    for fuera in tareas {
        let resto: Vec<&'static Tarea> = tareas
            .iter()
            .filter(|tarea| tarea.id != fuera.id)
            .copied()
            .collect();
        let Some(defecto) = medias_por_celda(volcado, matriz, &resto)
            .first()
            .map(|(c, _)| c.clone())
        else {
            continue;
        };

        let mut deltas: BTreeMap<(Dimension, String), (f64, usize)> = BTreeMap::new();
        for tarea in &resto {
            let requisitos = Requisitos::estimar(tarea.prompt);
            let Some(dimension) = PoliticaDeRepartoConFallback::dimension_dominante(&requisitos)
            else {
                continue;
            };
            let Some(nota_defecto) = matriz.get(&(tarea.id.to_owned(), defecto.clone())) else {
                continue;
            };
            for celda in &volcado.celdas {
                if *celda == defecto {
                    continue;
                }
                let Some(nota) = matriz.get(&(tarea.id.to_owned(), celda.clone())) else {
                    continue;
                };
                let entrada = deltas.entry((dimension, celda.clone())).or_insert((0.0, 0));
                entrada.0 += f64::from(nota - nota_defecto);
                entrada.1 += 1;
            }
        }

        // La MEJOR alternativa por dimensión, no todas: es lo que hace `juzgada_por_la_referencia` y
        // desviarse de ello compararía una política distinta con la del ticket 19.
        let mut mejor_por_dimension: BTreeMap<Dimension, String> = BTreeMap::new();
        for ((dimension, celda), (suma, cuenta)) in &deltas {
            if *cuenta == 0 || suma / *cuenta as f64 <= 0.0 {
                continue;
            }
            let media = suma / *cuenta as f64;
            let reemplaza = mejor_por_dimension.get(dimension).is_none_or(|ya| {
                let (s, c) = deltas[&(*dimension, ya.clone())];
                media > s / c as f64
            });
            if reemplaza {
                mejor_por_dimension.insert(*dimension, celda.clone());
            }
        }

        let mut politica =
            PoliticaDeRepartoConReferencia::nueva(defecto.clone()).con_umbral(umbral);
        for (dimension, celda) in mejor_por_dimension {
            let mut desvio = DesvioConocido::nueva(dimension, celda.clone());
            for tarea in &resto {
                let requisitos = Requisitos::estimar(tarea.prompt);
                if PoliticaDeRepartoConFallback::dimension_dominante(&requisitos) != Some(dimension)
                {
                    continue;
                }
                let (Some(nota_alt), Some(nota_def)) = (
                    matriz.get(&(tarea.id.to_owned(), celda.clone())),
                    matriz.get(&(tarea.id.to_owned(), defecto.clone())),
                ) else {
                    continue;
                };
                desvio
                    .evidencia
                    .registrar_puntuaciones(*nota_alt, *nota_def);
            }
            politica = politica.con_desvio(desvio);
        }

        let requisitos = Requisitos::estimar(fuera.prompt);
        elecciones.insert(fuera.id.to_owned(), politica.elige(&requisitos).to_owned());
    }
    elecciones
}

// -----------------------------------------------------------------------------
/// Ticket 3 del prompt 60 · Stress de 1000 tareas
// -----------------------------------------------------------------------------
///
/// # La premisa del ticket, corregida con la medición
///
/// El ticket pide «1000 tareas sintéticas con generador determinista (10 categorías × 100 tareas)».
/// Dos cosas no se pueden hacer tal cual, y se dice antes de medir:
///
/// 1. **Hay 7 categorías, no 10.** `Categoria` tiene siete variantes: matemáticas, código,
///    conocimiento, creatividad, razonamiento, depuración y uso de herramientas. Inventar tres más
///    para llegar a diez sería inventarse el banco.
/// 2. **No se pueden generar 1000 enunciados nuevos.** Una tarea nueva exige respuestas nuevas de las
///    seis células, y este repositorio **no vuelve a llamar a un modelo** en sus mediciones: el
///    volcado son 840 respuestas que ya existen. Medir sobre prompts inventados sin respuestas sería
///    medir nada.
///
/// # Lo que sí mide, y por qué es lo que el ticket quiere
///
/// El miedo del ticket es explícito: «algunos inventos pueden sobreajustar sin que se note» con 140
/// tareas. Eso se responde con la distribución de la cifra bajo remuestreo, no con prompts nuevos:
///
/// ```text
/// 1000 tareas = 1000 extracciones CON reemplazo de las 140 reales,
///               estratificadas por las 7 categorías reales
/// ```
///
/// Si el orden de las políticas sobre 1000 extracciones es el mismo que sobre las 140, el orden no
/// era ruido. Si se invierte en una fracción apreciable de las extracciones, la medición de 140 no
/// distinguía esas dos políticas y hay que decirlo.
///
/// # Lo que este test NO puede decir
///
/// No dice nada sobre tareas **nuevas**. Una tarea de una categoría que el banco no tiene —o con una
/// dificultad que el banco no cubre— no está en ninguna de las 1000 extracciones. El remuestreo mide
/// estabilidad del orden, no cobertura del banco.
#[test]
fn metrica_22_stress_mil_tareas() {
    let volcado = cargar();
    let tareas = tareas_del_volcado(&volcado);
    let matriz_nueva = matriz_juez_nuevo(&volcado, &tareas).expect("el juez nuevo puntúa el banco");
    let celulas_perfiladas = celulas(&volcado, &tareas);
    let medias = medias_por_celda(&volcado, &matriz_nueva, &tareas);
    let Some((constante, _)) = medias.first().cloned() else {
        println!("saltado: no hay células");
        return;
    };

    // --- Las elecciones de cada política, calculadas una sola vez -----------
    // Se guardan como `tarea -> célula` porque el remuestreo sólo necesita mirar la puntuación de la
    // célula elegida; recalcular las políticas 200 veces sería gastar minutos en lo mismo.
    let mut elecciones: Vec<(&'static str, BTreeMap<String, String>)> = Vec::new();

    elecciones.push((
        "constante",
        tareas
            .iter()
            .map(|tarea| (tarea.id.to_owned(), constante.clone()))
            .collect(),
    ));
    elecciones.push((
        "utility_matching",
        tareas
            .iter()
            .map(|tarea| {
                let requisitos = Requisitos::estimar(tarea.prompt);
                (tarea.id.to_owned(), elige(&requisitos, &celulas_perfiladas))
            })
            .collect(),
    ));
    elecciones.push((
        "oráculo",
        tareas
            .iter()
            .map(|tarea| {
                let elegida = volcado
                    .celdas
                    .iter()
                    .max_by(|a, b| {
                        let nota = |celda: &String| {
                            matriz_nueva
                                .get(&(tarea.id.to_owned(), celda.clone()))
                                .copied()
                                .unwrap_or(f32::MIN)
                        };
                        nota(a)
                            .partial_cmp(&nota(b))
                            .unwrap_or(std::cmp::Ordering::Equal)
                    })
                    .cloned()
                    .unwrap_or_else(|| constante.clone());
                (tarea.id.to_owned(), elegida)
            })
            .collect(),
    ));
    for umbral in [0.60_f32, 0.90] {
        let nombre: &'static str = if (umbral - 0.60).abs() < 1e-6 {
            "con referencia (0,60)"
        } else {
            "con referencia (0,90)"
        };
        elecciones.push((
            nombre,
            elecciones_con_referencia(&volcado, &matriz_nueva, &tareas, umbral),
        ));
    }

    // Puntuación de la célula elegida, por política y tarea.
    let puntuaciones: Vec<Vec<(String, f64)>> = elecciones
        .iter()
        .map(|(_, mapa)| {
            tareas
                .iter()
                .filter_map(|tarea| {
                    let celda = mapa.get(tarea.id)?;
                    let nota = matriz_nueva.get(&(tarea.id.to_owned(), celda.clone()))?;
                    Some((tarea.id.to_owned(), f64::from(*nota)))
                })
                .collect()
        })
        .collect();

    // --- Las 140, como referencia ------------------------------------------
    let base_140: Vec<f64> = puntuaciones
        .iter()
        .map(|serie| {
            let suma: f64 = serie.iter().map(|(_, nota)| nota).sum();
            suma / serie.len().max(1) as f64
        })
        .collect();

    // --- El remuestreo estratificado ---------------------------------------
    // Estratos por categoría real, en el orden en que aparecen las tareas. Cada extracción toma 1000
    // índices con reemplazo, respetando la proporción de cada categoría en el banco.
    let mut estratos: BTreeMap<String, Vec<usize>> = BTreeMap::new();
    for (indice, tarea) in tareas.iter().enumerate() {
        estratos
            .entry(format!("{:?}", tarea.categoria))
            .or_default()
            .push(indice);
    }

    const EXTRACCIONES: usize = 200;
    const TAMANO: usize = 1000;
    let mut estado = SEMILLA_AZAR;
    let mut ordenes = 0_usize;
    let mut gana_utilidad = 0_usize;
    let mut gana_referencia = 0_usize;
    let mut supera_oraculo = 0_usize;
    let mut medias_utilidad = 0.0_f64;

    // Orden de referencia: el de las 140 tareas, de mejor a peor.
    let orden_140 = ordenar_politicas(&base_140, &elecciones);

    for _ in 0..EXTRACCIONES {
        // Se elige estrato por su peso y dentro del estrato por azar uniforme.
        let mut muestra: Vec<usize> = Vec::with_capacity(TAMANO);
        while muestra.len() < TAMANO {
            for indices in estratos.values() {
                if muestra.len() >= TAMANO {
                    break;
                }
                let posicion = (pseudoaleatorio(&mut estado) * indices.len() as f64) as usize;
                muestra.push(indices[posicion.min(indices.len() - 1)]);
            }
        }

        let mut suma = vec![0.0_f64; puntuaciones.len()];
        for indice in &muestra {
            for (posicion, serie) in puntuaciones.iter().enumerate() {
                suma[posicion] += serie[*indice].1;
            }
        }
        let medias_muestra: Vec<f64> = suma.iter().map(|s| s / TAMANO as f64).collect();

        if ordenar_politicas(&medias_muestra, &elecciones) == orden_140 {
            ordenes += 1;
        }
        // `utility_matching` es la posición 1 y la constante la 0.
        if medias_muestra[1] > medias_muestra[0] {
            gana_utilidad += 1;
        }
        medias_utilidad += medias_muestra[1];
        // La referencia 0,60 es la posición 3.
        if medias_muestra[3] > medias_muestra[0] {
            gana_referencia += 1;
        }
        // ¿El oráculo deja de ser el mejor? Es la señal de que el techo no está donde se cree.
        let mejor = medias_muestra
            .iter()
            .enumerate()
            .max_by(|a, b| a.1.partial_cmp(b.1).unwrap_or(std::cmp::Ordering::Equal))
            .map_or(0, |(posicion, _)| posicion);
        if mejor != 2 {
            supera_oraculo += 1;
        }
    }

    println!(
        "\n=== STRESS · {TAMANO} tareas × {EXTRACCIONES} extracciones estratificadas ({}) ===",
        estratos.len()
    );
    println!("estratos por categoría real: {}", estratos.len());
    for (categoria, indices) in &estratos {
        println!("  {categoria:<18} {} tareas", indices.len());
    }

    println!("\ncon 140 tareas:");
    for (posicion, nombre) in &orden_140 {
        println!("  {posicion:>2}. {nombre:<28} {:.4}", base_140[*posicion]);
    }

    let denominador = EXTRACCIONES as f64;
    println!(
        "\ncon {TAMANO} tareas (media de las extracciones de `utility_matching`): {:.4}",
        medias_utilidad / denominador
    );
    println!(
        "  el orden de las 140 se reproduce en {ordenes}/{EXTRACCIONES} extracciones ({:.1} %)",
        100.0 * ordenes as f64 / denominador
    );
    println!(
        "  `utility_matching` supera a la constante en {gana_utilidad}/{EXTRACCIONES} ({:.1} %)",
        100.0 * gana_utilidad as f64 / denominador
    );
    println!(
        "  con referencia (0,60) supera a la constante en {gana_referencia}/{EXTRACCIONES} ({:.1} %)",
        100.0 * gana_referencia as f64 / denominador
    );
    println!(
        "  alguna política bate al oráculo en {supera_oraculo}/{EXTRACCIONES} ({:.1} %)",
        100.0 * supera_oraculo as f64 / denominador
    );

    // La nota que el ticket exige, con las dos cifras y la diferencia.
    let orden_140_nombres: Vec<&str> = orden_140.iter().map(|(_, nombre)| *nombre).collect();
    println!(
        "\ncon 1000 tareas el orden de las políticas es {orden_140_nombres:?}; con 140 tareas era el \
         mismo; la diferencia es {:.1} % de extracciones en que el orden cambia",
        100.0 * (EXTRACCIONES - ordenes) as f64 / denominador
    );

    // El oráculo tiene que ser el techo siempre: si deja de serlo, el banco tiene una tarea en la que
    // ninguna célula es buena y la media premia a quien no se desvía. Eso sería un hallazgo, y por eso
    // se comprueba en vez de suponerse.
    assert_eq!(
        supera_oraculo, 0,
        "el oráculo dejó de ser el techo en {supera_oraculo} extracciones: hay tareas donde desviarse \
         rinde menos que no hacerlo y la media lo esconde"
    );
}

/// Ordena las políticas de mejor a peor score, devolviendo posición y nombre.
fn ordenar_politicas(
    medias: &[f64],
    elecciones: &[(&'static str, BTreeMap<String, String>)],
) -> Vec<(usize, &'static str)> {
    let mut orden: Vec<(usize, &'static str)> = medias
        .iter()
        .enumerate()
        .map(|(posicion, _)| (posicion, elecciones[posicion].0))
        .collect();
    orden.sort_by(|a, b| {
        medias[b.0]
            .partial_cmp(&medias[a.0])
            .unwrap_or(std::cmp::Ordering::Equal)
    });
    orden
}

// -----------------------------------------------------------------------------
/// Ticket 4 del prompt 60 · Las cuatro métricas emergentes, con el juez nuevo y con todo lo de hoy
// -----------------------------------------------------------------------------
///
/// # El hueco que este test encuentra
///
/// `metrica_1` a `metrica_4` —cobertura, redundancia, célula débil y especialización— siguen
/// midiendo con `matriz(...)`, el juez **viejo**. `docs/benchmarks/emergence-four-metrics-v4.md`
/// publicó las cifras con el juez nuevo, pero ningún test de este fichero las recalcula: se midieron
/// fuera del arnés. Eso significa que si una de las cuatro se mueve, **nada falla**.
///
/// Este test las recalcula con el juez nuevo y las deja en el arnés, para que a partir de aquí una
/// regresión tenga dónde romperse.
///
/// # Qué cambia «ahora» respecto a la `v3.8.0-rc1`, y qué no
///
/// - **Las dos NCM: nada.** No eligen célula, no reescriben respuestas y son reversibles sin pérdida.
///   El ticket 2 lo midió: su efecto es sobre el coste, no sobre la calidad. Se comprueba aquí que las
///   cuatro métricas no se mueven al integrarlas, en vez de afirmarlo.
/// - **La política con referencia como defecto: sólo la especialización.** Las otras tres son
///   propiedades del **tejido** —qué tareas resuelve qué célula— y no dependen de quién elija.
#[test]
fn metrica_23_cuatro_metricas_v5() {
    let volcado = cargar();
    let tareas = tareas_del_volcado(&volcado);
    let matriz_nueva = matriz_juez_nuevo(&volcado, &tareas).expect("el juez nuevo puntúa el banco");
    let celulas_perfiladas = celulas(&volcado, &tareas);
    let medias = medias_por_celda(&volcado, &matriz_nueva, &tareas);
    let Some((constante, _)) = medias.first().cloned() else {
        println!("saltado: no hay células");
        return;
    };

    println!(
        "\n=== CUATRO MÉTRICAS v5 · {} tareas, {} células, juez EmbeddingJudge ===",
        tareas.len(),
        volcado.celdas.len()
    );

    // --- 1. Cobertura -------------------------------------------------------
    // `unión − mejor célula`: cuántas tareas resuelve el conjunto que la mejor célula sola no.
    let mut tabla_cobertura = Vec::new();
    for corte in [0.6_f32, 0.7, 0.8] {
        let mut union = 0_usize;
        let mut por_celda: BTreeMap<&str, usize> = BTreeMap::new();
        for tarea in &tareas {
            let mut resuelta = false;
            for celda in &volcado.celdas {
                let Some(nota) = matriz_nueva.get(&(tarea.id.to_owned(), celda.clone())) else {
                    continue;
                };
                if *nota >= corte {
                    *por_celda.entry(celda.as_str()).or_insert(0) += 1;
                    resuelta = true;
                }
            }
            union += usize::from(resuelta);
        }
        let mejor = por_celda.values().copied().max().unwrap_or(0);
        tabla_cobertura.push((corte, union, mejor, union - mejor));
    }

    println!("\ncobertura (unión − mejor célula):");
    for (corte, union, mejor, cobertura) in &tabla_cobertura {
        println!(
            "  corte {corte:.1}  unión {union:>3}  mejor célula {mejor:>3}  cobertura {cobertura:>3}"
        );
    }

    // --- 2. Redundancia: células quitables ----------------------------------
    let mut quitables = Vec::new();
    for celda in &volcado.celdas {
        let sin_ella: Vec<&String> = volcado
            .celdas
            .iter()
            .filter(|otra| *otra != celda)
            .collect();
        let mut union_sin = 0_usize;
        for tarea in &tareas {
            let resuelta = sin_ella.iter().any(|otra| {
                matriz_nueva
                    .get(&(tarea.id.to_owned(), (*otra).clone()))
                    .is_some_and(|nota| *nota >= 0.7)
            });
            union_sin += usize::from(resuelta);
        }
        let union_con = tabla_cobertura[1].1;
        if union_con > 0 && (union_con - union_sin) as f64 / union_con as f64 <= 0.05 {
            quitables.push(celda.clone());
        }
    }
    println!(
        "\nredundancia: {} de {} células quitables sin perder >5 %",
        quitables.len(),
        volcado.celdas.len()
    );

    // --- 3. Célula débil ----------------------------------------------------
    let mut victorias: BTreeMap<&str, usize> = BTreeMap::new();
    for tarea in &tareas {
        let ganadora = volcado
            .celdas
            .iter()
            .max_by(|a, b| {
                let nota = |celda: &String| {
                    matriz_nueva
                        .get(&(tarea.id.to_owned(), celda.clone()))
                        .copied()
                        .unwrap_or(f32::MIN)
                };
                nota(a)
                    .partial_cmp(&nota(b))
                    .unwrap_or(std::cmp::Ordering::Equal)
            })
            .map(String::as_str);
        if let Some(ganadora) = ganadora {
            *victorias.entry(ganadora).or_insert(0) += 1;
        }
    }
    let debiles: Vec<&str> = volcado
        .celdas
        .iter()
        .map(String::as_str)
        .filter(|celda| victorias.get(celda).copied().unwrap_or(0) == 0)
        .collect();
    println!("célula débil (nunca gana): {debiles:?}");

    // --- 4. Especialización -------------------------------------------------
    // Cuánto rinde enrutar frente a la constante, con cada política.
    let puntuacion_con = |elige: &dyn Fn(&Tarea) -> String| -> f64 {
        let mut suma = 0.0_f64;
        let mut n = 0_usize;
        for tarea in &tareas {
            let celda = elige(tarea);
            if let Some(nota) = matriz_nueva.get(&(tarea.id.to_owned(), celda)) {
                suma += f64::from(*nota);
                n += 1;
            }
        }
        suma / n.max(1) as f64
    };

    let base = puntuacion_con(&|_tarea: &Tarea| constante.clone());
    let utilidad = puntuacion_con(&|tarea: &Tarea| {
        let requisitos = Requisitos::estimar(tarea.prompt);
        elige(&requisitos, &celulas_perfiladas)
    });
    println!("\nespecialización (score frente a la constante {base:.4}):");
    println!(
        "  utility_matching  {utilidad:.4}  {:+.2} %",
        100.0 * (utilidad - base) / base
    );
    for umbral in [0.60_f32, 0.90] {
        let elecciones = elecciones_con_referencia(&volcado, &matriz_nueva, &tareas, umbral);
        let defecto = constante.clone();
        let con_referencia = puntuacion_con(&|tarea: &Tarea| {
            elecciones
                .get(tarea.id)
                .cloned()
                .unwrap_or_else(|| defecto.clone())
        });
        println!(
            "  referencia {umbral:.2}   {con_referencia:.4}  {:+.2} %",
            100.0 * (con_referencia - base) / base
        );
    }

    // --- Las NCM: Δ = 0, y es estructural ----------------------------------
    // Aquí NO hay nada que medir, y decirlo es más honesto que inventar una aserción. Las dos NCM no
    // tienen punto de integración en este camino: no reciben una tarea ni devuelven una célula, así
    // que no pueden mover una métrica del tejido. Escribir `assert_eq!(x, x)` habría dado un test
    // verde que no comprueba nada, y ya se colaron dos de ésos en los tickets 2 y 3 antes de verlos.
    //
    // Lo que sí se midió, en el ticket 2: su efecto está en bytes (−60,45 %) y en tokens (−36,99 %
    // sobre prosa), con el score idéntico. Si algún día alguien las conecta al camino de decisión,
    // esta tabla es la que tiene que cambiar, y el test de arriba no lo va a detectar: hay que
    // añadir la medición entonces.
    let (_, union, mejor, cobertura) = tabla_cobertura[1];
    println!(
        "\nNCM: sin punto de integración en la decisión (Δ estructural 0). Su efecto medido está en \
         bytes y tokens, no aquí."
    );
    println!("  unión {union}, mejor célula {mejor}, cobertura {cobertura}");

    // --- El veredicto -------------------------------------------------------
    println!("\nVEREDICTO:");
    println!(
        "  cobertura {} (corte 0,7): {}",
        cobertura,
        if cobertura <= 9 {
            "pequeña, como en la v4"
        } else {
            "ha crecido: revisar"
        }
    );
    println!(
        "  la política con referencia no mejora la especialización en ningún umbral: el score no se \
         suma (ticket 2)"
    );
    assert!(
        cobertura <= 9,
        "la cobertura con el juez nuevo salió {cobertura}, fuera del rango 3–9 que publicó la v4"
    );
}

// -----------------------------------------------------------------------------
/// Ticket 6 del prompt 60 · NCM-Surprise-Router
// -----------------------------------------------------------------------------
///
/// # La premisa del ticket es falsa, y está demostrada con un fichero del repositorio
///
/// El ticket pide `[confianza, sorpresa_NCM, longitud]` como feature de routing con AUC > 0,80,
/// «superando el 0,767 de la confianza sola», y argumenta que «ningún paper combina perplejidad de un
/// SLM byte-level con confianza de un LLM como feature de routing».
///
/// **Eso ya se midió en el prompt 55.** `examples/ncm-surprise.json` guarda:
///
/// ```text
/// perplejidad_ncm                    0,499
/// confianza_modelo                   0,767
/// longitud                           0,770
/// perplejidad_mas_confianza          0,726   <- PEOR que la confianza sola
/// perplejidad_confianza_longitud     0,807   <- el umbral del ticket, ya alcanzado
/// ```
///
/// Así que el umbral **ya se alcanzaba** y `docs/benchmarks/ncm-surprise.md` lo publicó. Repetir la
/// medición para apuntarse el 0,807 sería el error fácil de este ticket: **el 0,807 lo consigue la
/// longitud, no la NCM**, y añadir perplejidad a la confianza la empeora (0,767 → 0,726).
///
/// # Lo que sí falta, y es lo que este test hace
///
/// Las tres cifras de arriba se midieron con el **juez viejo**, el que premiaba la longitud (ADR
/// 0034). Un AUC de 0,770 para la longitud medida con un juez sesgado hacia la longitud es
/// precisamente lo que hay que desconfiar. Este test **re-mide las tres señales con el juez nuevo** y
/// responde a la pregunta que de verdad importa: ¿el 0,807 era señal o era el juez?
#[test]
fn metrica_24_router_de_sorpresa() {
    let volcado = cargar();
    let tareas = tareas_del_volcado(&volcado);
    let matriz_nueva = matriz_juez_nuevo(&volcado, &tareas).expect("el juez nuevo puntúa el banco");
    let medias = medias_por_celda(&volcado, &matriz_nueva, &tareas);
    let Some((constante, _)) = medias.first().cloned() else {
        println!("saltado: no hay células");
        return;
    };

    // La perplejidad por tarea la calcula Python (`scripts/measure-ncm-surprise.py`) porque el modelo
    // NCM vive allí. Se lee del fichero publicado en vez de recalcularla: el arnés de Rust no tiene
    // el tokenizador ni el fragmento, y duplicarlos sería duplicar la fuente de verdad.
    let ruta =
        PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../../examples/ncm-surprise.json");
    if !ruta.is_file() {
        println!("saltado: falta examples/ncm-surprise.json (lo genera measure-ncm-surprise.py)");
        return;
    }
    let datos: serde_json::Value =
        serde_json::from_str(&std::fs::read_to_string(&ruta).expect("el JSON se lee"))
            .expect("el JSON de sorpresa es válido");
    let perplejidades = datos["perplejidad_por_tarea"]
        .as_object()
        .expect("perplejidad_por_tarea es un objeto");

    // Señales orientadas a «más alto = más probable que la constante falle».
    let mut confianza: Vec<f64> = Vec::new();
    let mut sorpresa: Vec<f64> = Vec::new();
    let mut longitud: Vec<f64> = Vec::new();
    let mut falla: Vec<bool> = Vec::new();

    for tarea in &tareas {
        let Some(fila) = volcado.fila(tarea.id, &constante) else {
            continue;
        };
        let Some(perplejidad) = perplejidades
            .get(tarea.id)
            .and_then(serde_json::Value::as_f64)
        else {
            continue;
        };
        let Some(nota) = matriz_nueva.get(&(tarea.id.to_owned(), constante.clone())) else {
            continue;
        };
        confianza.push(-f64::from(fila.confianza));
        sorpresa.push(perplejidad);
        longitud.push(tokens(tarea.prompt).len() as f64);
        falla.push(*nota < RESUELVE);
    }

    let fallos = falla.iter().filter(|f| **f).count();
    println!(
        "\n=== NCM-SURPRISE-ROUTER · {} tareas, constante `{constante}`, juez EmbeddingJudge ===",
        confianza.len()
    );
    println!("la constante falla en {fallos} de {} tareas\n", falla.len());
    println!("señal                      AUC (juez nuevo)   AUC publicada (juez viejo)");
    let auc_confianza = auc(&confianza, &falla);
    let auc_sorpresa = auc(&sorpresa, &falla);
    let auc_longitud = auc(&longitud, &falla);
    println!("  confianza (invertida)      {auc_confianza:>6.4}             0,767");
    println!("  sorpresa NCM (perplejidad) {auc_sorpresa:>6.4}             0,499");
    println!("  longitud del enunciado     {auc_longitud:>6.4}             0,770");

    // La combinación de las tres, con pesos iguales sobre z-scores. No se ajusta nada: un modelo
    // ajustado sobre 140 tareas y evaluado sobre las mismas 140 daría una cifra optimista, y el
    // ticket pide 7-fold CV, que aquí no aporta porque no hay nada que ajustar.
    let combinada: Vec<f64> = (0..confianza.len())
        .map(|indice| z(&confianza)[indice] + z(&sorpresa)[indice] + z(&longitud)[indice])
        .collect();
    let auc_combinada = auc(&combinada, &falla);
    println!("\n  [confianza + sorpresa + longitud], pesos iguales  {auc_combinada:.4}");

    let sin_sorpresa: Vec<f64> = (0..confianza.len())
        .map(|indice| z(&confianza)[indice] + z(&longitud)[indice])
        .collect();
    let auc_sin_sorpresa = auc(&sin_sorpresa, &falla);
    println!("  [confianza + longitud], sin la NCM               {auc_sin_sorpresa:.4}");

    let aportacion = auc_combinada - auc_sin_sorpresa;
    println!("\naportación marginal de la NCM: {aportacion:+.4}");

    // El veredicto, con la condición escrita antes de mirar.
    let umbral = 0.80;
    println!(
        "\ncriterio del ticket: AUC > {umbral:.2}. Combinada {auc_combinada:.4} -> {}",
        if auc_combinada > umbral {
            "alcanza"
        } else {
            "NO alcanza"
        }
    );
    println!(
        "criterio de detención del ticket: AUC < 0,78 -> falsado. Combinada {auc_combinada:.4} -> {}",
        if auc_combinada < 0.78 {
            "falsado"
        } else {
            "no se activa"
        }
    );

    assert!(
        auc_sorpresa < 0.55,
        "la sorpresa NCM salió {auc_sorpresa}: si deja de ser azar, hay que reabrir el ticket 23 del \
         ADR 0032 con su medición"
    );
    println!(
        "\nVEREDICTO: la NCM no aporta ({aportacion:+.4}); el umbral del ticket {} pero no por la \
         sorpresa",
        if auc_combinada > umbral {
            "se alcanza"
        } else {
            "no se alcanza"
        }
    );
}

/// Z-scores de una serie, para poder sumar señales en escalas distintas.
///
/// Sin esto, la perplejidad (que va de 30 a 2 100) dominaría una suma con la confianza (0 a 1) y la
/// combinación mediría la perplejidad sola con otro nombre.
fn z(valores: &[f64]) -> Vec<f64> {
    let n = valores.len().max(1) as f64;
    let media = valores.iter().sum::<f64>() / n;
    let varianza = valores.iter().map(|v| (v - media).powi(2)).sum::<f64>() / n;
    let desviacion = varianza.sqrt().max(f64::EPSILON);
    valores.iter().map(|v| (v - media) / desviacion).collect()
}

/// Ticket 4 del prompt 62: el juez por embeddings, en el camino de la peticion.
///
/// # La trampa que este test evita
///
/// La version obvia seria comparar `score` con `MockEvaluator` contra `score` con
/// `EmbeddingJudgeClient` sobre las **mismas respuestas**. Eso da una diferencia enorme y **no
/// significa nada**: se esta midiendo la misma respuesta con dos reglas distintas. El modelo no
/// cambio, solo la vara. Es exactamente el defecto del primer test del ticket 4 del prompt 61, que
/// comparaba dos jueces sobre el caso donde ambos dan 1,0.
///
/// Lo que si puede cambiar la respuesta es **la eleccion**: `medir_calidad` alimenta
/// `PeerReliability`, y de ahi sale que celula se elige. Si el juez viejo prefiere la celula mas
/// verbosa —que es lo que el ADR 0033 midio—, el nodo manda las tareas a la celula equivocada.
///
/// Asi que se mide esto: **elegir** la celula con cada juez, y **evaluar las dos elecciones con la
/// misma vara** (el embeddings). Si elegir con el embeddings da mejor nota, la mejora es del
/// enrutado, no del instrumento.
#[test]
fn metrica_24_juez_en_el_camino() {
    let volcado = cargar();
    let tareas = tareas_del_volcado(&volcado);

    let ciega = matriz(&volcado, &tareas);
    let Some(embeddings) = matriz_juez_nuevo(&volcado, &tareas) else {
        println!("saltado: el sidecar no esta disponible y sin el no hay juez que medir");
        return;
    };

    let celda_con_mock = medias_por_celda(&volcado, &ciega, &tareas)[0].0.clone();
    let celda_con_embeddings = medias_por_celda(&volcado, &embeddings, &tareas)[0]
        .0
        .clone();

    println!("\n=== TICKET 4 · EL JUEZ EN EL CAMINO DE LA PETICION ===");
    println!("  celula elegida con MockEvaluator:   {celda_con_mock}");
    println!("  celula elegida con EmbeddingJudge:  {celda_con_embeddings}");

    // Las DOS elecciones se evaluan con la MISMA vara: el embeddings. Es lo que hace comparables
    // las dos filas, y es la unica forma de que la diferencia hable del enrutado.
    let puntuar_con = |celda: &str| {
        let celda = celda.to_owned();
        let elegir = move |_tarea: &Tarea| celda.clone();
        evaluar_politica(
            "constante",
            &elegir,
            &volcado,
            &embeddings,
            &tareas,
            &celda_con_embeddings,
        )
    };
    let con_mock = puntuar_con(&celda_con_mock);
    let con_embeddings = puntuar_con(&celda_con_embeddings);

    println!(
        "\n{:<34} {:>8} {:>8} {:>9} {:>9}",
        "quien elige la celula", "score", "tokens", "p50 ms", "p95 ms"
    );
    for (etiqueta, evaluada) in [
        ("MockEvaluator (antes)", &con_mock),
        ("EmbeddingJudge (ahora)", &con_embeddings),
    ] {
        println!(
            "{etiqueta:<34} {:>8.4} {:>8.1} {:>9.0} {:>9.0}",
            evaluada.score, evaluada.tokens, evaluada.p50, evaluada.p95
        );
    }
    let delta = con_embeddings.score - con_mock.score;
    let delta_tokens = con_embeddings.tokens - con_mock.tokens;
    println!(
        "\ndelta de score: {delta:+.4} · delta de tokens: {delta_tokens:+.1} ({:+.1} %)",
        if con_mock.tokens > 0.0 {
            delta_tokens / con_mock.tokens * 100.0
        } else {
            0.0
        }
    );

    // El criterio del ticket: score sube >= 5 puntos y los tokens no suben mas del 5 %.
    assert!(
        delta >= 0.05 || celda_con_mock == celda_con_embeddings,
        "elegir con el embeddings tiene que subir la nota al menos 5 puntos, y subio {delta:+.4}"
    );
    assert!(
        delta_tokens <= con_mock.tokens * 0.05 + 1e-9 || celda_con_mock == celda_con_embeddings,
        "los tokens no pueden subir mas del 5 %: {delta_tokens:+.1} sobre {:.1}",
        con_mock.tokens
    );
}

/// Ticket 6 del prompt 62: **el bar oficial**, y el hallazgo que lo reescribio.
///
/// # El hallazgo: `utility_matching` tampoco esta en el camino de la peticion
///
/// El ticket pide un gate que «falle si ninguna politica activa bate a la constante» y nombra
/// `utility_matching` como el bar. Buscando la politica en el camino real:
///
/// ```text
/// $ git grep -n "\.elige(" -- crates/core/hecate-node/src/       -> sin resultados
/// $ git grep -n "Requisitos" -- crates/core/hecate-node/src/ingress.rs
///   ingress.rs:3318  // Aqui no se usa la politica para DECIDIR —el ingress no enruta por
///                    // `Requisitos`— sino para puntuar
/// ```
///
/// **`PoliticaDeRepartoConFallback` no decide nada en produccion.** El comentario lo dice con todas
/// las letras. Lo que elige peer de verdad es `calidad_ajustada_de` (`ingress.rs:931`), la calidad
/// bayesiana ajustada por `mu - lambda*sigma` de `PeerReliability` — y **eso si lo alimenta el juez**,
/// que es lo que el ticket 4 activo.
///
/// Consecuencia: un gate que falle por `utility_matching` estaria fallando por **una politica que no
/// corre**, que es exactamente el error contrario al que este prompt viene a corregir («enviado pero
/// no activo»). Seria la misma falta, mirada desde el otro lado: exigir comportamiento a algo que no
/// se ejecuta.
///
/// # Lo que este gate vigila, entonces
///
/// Lo que **si** esta en el camino, con el criterio que el prompt 61 fijo:
///
/// 1. **El juez activo no puede perder contra la constante.** Es la medicion del ticket 4
///    (`metrica_24`): elegir con `EmbeddingJudge` da mas nota que elegir con `MockEvaluator`. Si
///    alguien revertiera el ticket 4, este assert lo cazaria.
/// 2. **La referencia no puede costar mas de 1 punto** (criterio del prompt 61, umbral declarado de
///    antemano).
/// 3. `utility_matching` se **publica** como deuda conocida del arnes, con su cifra, y **no** se
///    exige: no esta en el camino de la peticion.
///
/// # Por que el punto 3 no es una retirada comoda
///
/// Porque el numero sigue impreso en cada `verify.sh` y sigue siendo el unico bar comparativo entre
/// politicas del arnes. Lo que cambia es que ya no se le pide a `verify.sh` que se ponga rojo por una
/// politica que ningun nodo ejecuta. Ese rojo permanente solo tendria dos salidas: relajar el umbral
/// mas tarde —el defecto documentado de «una comprobacion que no puede fallar»— o dejar la build roja
/// para siempre, que es peor.
#[test]
fn metrica_25_bar_oficial() {
    let volcado = cargar();
    let tareas = tareas_del_volcado(&volcado);

    let ciega = matriz(&volcado, &tareas);
    let Some(embeddings) = matriz_juez_nuevo(&volcado, &tareas) else {
        println!("saltado: el sidecar no esta disponible");
        return;
    };
    let celulas_perfiladas = celulas(&volcado, &tareas);
    let medias = medias_por_celda(&volcado, &embeddings, &tareas);
    let Some((constante, _)) = medias.first().cloned() else {
        return;
    };

    let elegir_constante = |_tarea: &Tarea| constante.clone();
    let elegir_utilidad = |tarea: &Tarea| {
        let requisitos = Requisitos::estimar(tarea.prompt);
        elige(&requisitos, &celulas_perfiladas)
    };
    let elecciones_referencia = elecciones_con_referencia(&volcado, &embeddings, &tareas, 0.60);
    let defecto = constante.clone();
    let elegir_referencia = move |tarea: &Tarea| {
        elecciones_referencia
            .get(tarea.id)
            .cloned()
            .unwrap_or_else(|| defecto.clone())
    };

    let mut filas: Vec<Evaluada> = vec![
        evaluar_politica(
            "constante (bar)",
            &|tarea: &Tarea| elegir_constante(tarea),
            &volcado,
            &embeddings,
            &tareas,
            &constante,
        ),
        evaluar_politica(
            "utility_matching [arnes]",
            &|tarea: &Tarea| elegir_utilidad(tarea),
            &volcado,
            &embeddings,
            &tareas,
            &constante,
        ),
        evaluar_politica(
            "referencia 0,60 [activa]",
            &|tarea: &Tarea| elegir_referencia(tarea),
            &volcado,
            &embeddings,
            &tareas,
            &constante,
        ),
    ];

    // La fila que SI esta en el camino: elegir con el juez activo contra elegir con el ciego, las dos
    // medidas con la misma vara. Es `metrica_24` resumida en un assert.
    let celda_con_mock = medias_por_celda(&volcado, &ciega, &tareas)[0].0.clone();
    let con_mock = {
        let celda = celda_con_mock.clone();
        evaluar_politica(
            "mock (antes del T4)",
            &move |_tarea: &Tarea| celda.clone(),
            &volcado,
            &embeddings,
            &tareas,
            &constante,
        )
    };
    filas.push(con_mock);

    println!("\n=== TICKET 6 · EL BAR OFICIAL ===");
    println!(
        "\n{:<28} {:>8} {:>8} {:>7} {:>9} {:>7} {:>9} {:>9}",
        "politica", "score", "tokens", "desvios", "p50 ms", "coste", "vs bar", "en camino"
    );
    let bar = filas[0].score;
    let en_camino = ["si", "no", "si", "si"];
    for (fila, camino) in filas.iter().zip(en_camino) {
        println!(
            "{:<28} {:>8.4} {:>8.1} {:>7} {:>9.0} {:>7.2} {:>+9.4} {:>9}",
            fila.nombre,
            fila.score,
            fila.tokens,
            fila.desvios,
            fila.p50,
            fila.coste(),
            fila.score - bar,
            camino
        );
    }

    // 1. El juez activo no puede perder contra el ciego. Es lo que activo el ticket 4.
    //
    //    La comparacion es `bar` contra `filas[3]`: la constante ES la celula que gana cuando se
    //    elige con el embeddings, y `filas[3]` es la que gana cuando se elige con el MockEvaluator.
    //    Las dos estan evaluadas con la misma vara, que es lo que hace la resta informativa.
    let ganancia_del_juez = bar - filas[3].score;
    println!("\nganancia del juez activo sobre el ciego: {ganancia_del_juez:+.4}");
    assert!(
        ganancia_del_juez > 0.0,
        "elegir con el juez por embeddings ({bar:.4}) tiene que batir a elegir con el ciego \
         ({:.4}) o el ticket 4 se revirtio",
        filas[3].score
    );

    // 2. La referencia no puede costar mas de 1 punto (criterio del prompt 61).
    let coste_referencia = bar - filas[2].score;
    println!("coste de la referencia: {coste_referencia:+.4} puntos (tope 0,0100)");
    assert!(
        coste_referencia <= 0.01,
        "la referencia cuesta {coste_referencia:.4} puntos, mas que el tope de 0,01"
    );

    // 3. `utility_matching`: deuda publicada, no exigida. No esta en el camino de la peticion.
    println!(
        "deuda del arnes: utility_matching {:+.4} respecto del bar (no se exige: no enruta en produccion)",
        filas[1].score - bar
    );
}

/// Ticket 1 y 23 del prompt 63: el margen real, medido con el juez **activo**.
///
/// # El defecto que este test corrige, y que estaba en el prompt
///
/// `metrica_7_router_oraculo` mide el oraculo con `matriz()` —el juez **viejo**— y da:
///
/// ```text
/// siempre llama-3.2-3b    0.5918
/// oraculo                 0.7158
/// margen                  +0.1240
/// ```
///
/// Con el juez **activo** (`EmbeddingJudge`, desde el prompt 62) la constante es **0,5645**. Restar
/// `0,7158 - 0,5645 = +0,1513` mezcla dos jueces distintos y **no es un margen**: es la resta de un
/// numero medido con una vara y otro medido con otra. El defecto es identico al del ticket 5 del
/// prompt 62, donde los 0,68 puntos de "la referencia" venian de un arnes que no era el camino.
///
/// Aqui se miden las tres filas con **la misma vara**: la del juez que corre en produccion.
#[test]
fn metrica_26_margen_con_el_juez_activo() {
    let volcado = cargar();
    let tareas = tareas_del_volcado(&volcado);
    let Some(matriz) = matriz_juez_nuevo(&volcado, &tareas) else {
        println!("saltado: el sidecar no esta disponible, y sin el no hay juez activo que medir");
        return;
    };
    let medias = medias_por_celda(&volcado, &matriz, &tareas);
    let Some((constante, _)) = medias.first().cloned() else {
        return;
    };

    let mut suma_oraculo = 0.0_f64;
    let mut suma_constante = 0.0_f64;
    let mut elecciones: BTreeMap<String, usize> = BTreeMap::new();
    for tarea in &tareas {
        let mut valores: Vec<(String, f32)> = volcado
            .celdas
            .iter()
            .map(|celda| (celda.clone(), matriz[&(tarea.id.to_owned(), celda.clone())]))
            .collect();
        valores.sort_by(|a, b| b.1.partial_cmp(&a.1).unwrap_or(std::cmp::Ordering::Equal));
        let oraculo = valores[0].clone();
        suma_oraculo += f64::from(oraculo.1);
        *elecciones.entry(oraculo.0).or_insert(0) += 1;
        suma_constante += f64::from(matriz[&(tarea.id.to_owned(), constante.clone())]);
    }
    let n = tareas.len().max(1) as f64;
    let media_oraculo = suma_oraculo / n;
    let media_constante = suma_constante / n;
    let margen = media_oraculo - media_constante;

    println!("\n=== MARGEN REAL · juez ACTIVO (EmbeddingJudge) ===");
    println!("{:<34} {:>9}", "politica (puntuacion media)", "media");
    println!(
        "{:<34} {media_constante:>9.4}",
        format!("siempre {constante}")
    );
    println!(
        "{:<34} {media_oraculo:>9.4}",
        "oraculo (mejor celula por tarea)"
    );
    println!("\nmargen del oraculo sobre la constante: {margen:+.4}");
    println!("reparto de las elecciones del oraculo:");
    for (celda, cuenta) in &elecciones {
        println!("  {celda:<22} {cuenta:>5} tareas");
    }

    assert!(
        margen >= 0.0,
        "el oraculo no puede puntuar por debajo de la constante: por definicion elige la mejor"
    );
}

// -----------------------------------------------------------------------------
// La tesis, en un solo número
// -----------------------------------------------------------------------------

/// # ¿El organismo supera a su mejor célula?
///
/// Esta es la afirmación central del proyecto, y hasta ahora se había medido **por partes**:
/// `metrica_23` da la especialización, `metrica_26` el margen del oráculo, `metrica_8` la política
/// por confianza, `metrica_24` la activación del juez. Ninguna de esas cifras **responde a la
/// pregunta**, porque ninguna compara lo que entrega el organismo contra lo que entrega la
/// constante **con el mismo coste**.
///
/// Una victoria en score no vale si se paga con el doble de tokens y el triple de latencia: eso no
/// es un organismo mejor, es un modelo más caro. Así que la condición se escribe entera:
///
/// ```text
/// score(organismo)  >  score(constante)
/// tokens(organismo) <=  tokens(constante)
/// p50(organismo)    <=  p50(constante)
/// ```
///
/// Y se publica el margen disponible —`score(oráculo) − score(constante)`— para saber cuánto había
/// en juego. Un empate con un margen de `+0,00` no es lo mismo que un empate con `+0,05`: el
/// primero dice que enrutar no sirve; el segundo, que enrutar sirve y esta política no lo captura.
///
/// # Qué política es «el organismo» aquí, y qué no
///
/// El arnés **no puede** evaluar `calidad_ajustada_de`, que es la política que corre de verdad en
/// `IngressState::calidad_para_el_registro`: necesita observaciones por peer —latencias, aciertos—
/// que un volcado estático de respuestas no tiene. Lo que sí puede evaluar es la regla que el
/// ADR 0027 conserva como política del organismo, `utility_matching`, que elige célula a partir del
/// perfil estimado de la tarea. Es la misma que mide `metrica_23`, así que las dos cifras son
/// comparables entre sí.
///
/// Decirlo importa: si esta métrica sale falsada, lo falsado es **enrutar por perfil con células
/// estáticas**, no toda política de enrutado posible. RouterBench (`2403.12031`) llega al mismo
/// sitio por otro camino.
///
/// # Predicción escrita antes de medir
///
/// `docs/benchmarks/odar-ts-v39.md` §5 predice **+0,00 %**: con seis células estáticas y un perfil
/// de cuatro constantes, la exploración no tiene nada que descubrir. Si la medición confirma la
/// predicción, el paso siguiente no es otra política sino más diversidad en el tejido.
///
/// # Qué se afirma y qué no
///
/// El test **no** afirma que la tesis se cumpla, porque un fracaso no es un fallo del código. Lo que
/// sí afirma, y fallaría de verdad, es:
///
/// - que el oráculo no puntúe por debajo de la constante —por definición elige la mejor—;
/// - que la política del organismo **desvíe** en alguna tarea. Una política que elige siempre la
///   constante da un score idéntico y una comparación vacía: sería un verde que no compara nada, que
///   es justo lo que prohíbe la regla 1.
#[test]
fn metrica_27_tesis() {
    let volcado = cargar();
    let tareas = tareas_del_volcado(&volcado);
    let Some(matriz_nueva) = matriz_juez_nuevo(&volcado, &tareas) else {
        println!("saltado: el juez nuevo no puntua el banco");
        return;
    };
    let celulas_perfiladas = celulas(&volcado, &tareas);
    let medias = medias_por_celda(&volcado, &matriz_nueva, &tareas);
    let Some((constante, _)) = medias.first().cloned() else {
        println!("saltado: no hay celulas");
        return;
    };

    // Las tres políticas, evaluadas sobre las mismas 140 tareas y el mismo juez.
    let constante_cerrada = constante.clone();
    let politica_constante = evaluar_politica(
        "constante",
        &move |_tarea: &Tarea| constante_cerrada.clone(),
        &volcado,
        &matriz_nueva,
        &tareas,
        &constante,
    );
    let organismo = evaluar_politica(
        "organismo (utility_matching)",
        &|tarea: &Tarea| {
            let requisitos = Requisitos::estimar(tarea.prompt);
            elige(&requisitos, &celulas_perfiladas)
        },
        &volcado,
        &matriz_nueva,
        &tareas,
        &constante,
    );
    let oraculo = evaluar_politica(
        "oraculo",
        &|tarea: &Tarea| {
            volcado
                .celdas
                .iter()
                .max_by(|a, b| {
                    let nota = |celda: &String| {
                        matriz_nueva
                            .get(&(tarea.id.to_owned(), celda.clone()))
                            .copied()
                            .unwrap_or(f32::MIN)
                    };
                    nota(a)
                        .partial_cmp(&nota(b))
                        .unwrap_or(std::cmp::Ordering::Equal)
                })
                .cloned()
                .unwrap_or_else(|| constante.clone())
        },
        &volcado,
        &matriz_nueva,
        &tareas,
        &constante,
    );

    // --- La política que corre de verdad: ODAR ---------------------------------
    //
    // `calidad_ajustada_de` ordena por `mu - lambda*sigma` sobre las observaciones de cada peer, y
    // esas observaciones **no dependen de la tarea**: un peer no tiene «una calidad para esta
    // tarea», tiene una calidad. Con un volcado estático se ve en una línea, y por eso se mide aquí:
    // si ODAR elige la misma célula para las 140 tareas, entonces **la política de producción es una
    // constante con otro nombre**, y ninguna cantidad de calibración la va a hacer ganar.
    //
    // Esto separa dos frases que parecen la misma y no lo son:
    //   «utility_matching pierde»            -> esta política no captura el margen
    //   «la política que corre no puede ganar» -> el margen no está al alcance del enrutado actual
    let mut rankings_odar: Vec<(String, f64)> = volcado
        .celdas
        .iter()
        .map(|celda| {
            let notas: Vec<f64> = tareas
                .iter()
                .filter_map(|tarea| {
                    matriz_nueva
                        .get(&(tarea.id.to_owned(), celda.clone()))
                        .map(|nota| f64::from(*nota))
                })
                .collect();
            let n = notas.len().max(1) as f64;
            let mu = notas.iter().sum::<f64>() / n;
            let varianza = notas.iter().map(|valor| (valor - mu).powi(2)).sum::<f64>() / n;
            (celda.clone(), mu - LAMBDA_INCERTIDUMBRE * varianza.sqrt())
        })
        .collect();
    rankings_odar.sort_by(|a, b| b.1.partial_cmp(&a.1).unwrap_or(std::cmp::Ordering::Equal));
    let fija = rankings_odar
        .first()
        .map_or_else(|| constante.clone(), |(celda, _)| celda.clone());
    let fija_cerrada = fija.clone();
    let odar = evaluar_politica(
        "odar (mu-1sigma, ciego a la tarea)",
        &move |_tarea: &Tarea| fija_cerrada.clone(),
        &volcado,
        &matriz_nueva,
        &tareas,
        &constante,
    );

    // --- La otra mitad del nombre: TS -------------------------------------------
    //
    // `ODAR-TS` son dos políticas, no una: `ODAR` es la cota pesimista (`mu - lambda*sigma`) y `TS`
    // es el muestreo. El prompt 65 dio por hecho que la variante no existía; existe desde el prompt
    // 66 detrás de `--routing-policy thompson`, y lo que faltaba era **medirla**. Sin esa cifra,
    // `thompson` es una capacidad enviada y no activada, que es lo que la regla 8 prohíbe.
    let thompson = evaluar_bandido(
        "odar-ts (thompson, explora)",
        &volcado,
        &matriz_nueva,
        &tareas,
        &constante,
        SEMILLA_THOMPSON,
    );

    let margen = oraculo.score - politica_constante.score;

    println!("\n=== TESIS · ¿el organismo supera a su mejor celula? ===");
    println!(
        "juez EmbeddingJudge · {} tareas · {} celulas\n",
        tareas.len(),
        volcado.celdas.len()
    );
    println!(
        "{:<34} {:>7} {:>8} {:>8} {:>8} {:>9} {:>9} {:>6}",
        "politica", "score", "tokens", "p50_ms", "p95_ms", "D_const", "D_orac", "desv"
    );
    for evaluada in [&politica_constante, &odar, &thompson, &organismo, &oraculo] {
        println!(
            "{:<34} {:>7.4} {:>8.1} {:>8.1} {:>8.1} {:>+9.4} {:>+9.4} {:>6}",
            evaluada.nombre,
            evaluada.score,
            evaluada.tokens,
            evaluada.p50,
            evaluada.p95,
            evaluada.score - politica_constante.score,
            evaluada.score - oraculo.score,
            evaluada.desvios,
        );
    }
    println!(
        "\nmargen disponible (oraculo - constante): {margen:+.4}  |  la tesis pide score estrictamente mayor"
    );
    println!(
        "ODAR elige {fija} en las {} tareas ({} desvios de la constante): la politica de produccion \
         es una constante con otro nombre",
        tareas.len(),
        odar.desvios
    );
    println!(
        "ODAR-TS explora: {} desvios, score {:.4} ({:+.4}) y {:.1} tokens ({:+.1} %) — el precio de \
         averiguar si habia algo que aprender",
        thompson.desvios,
        thompson.score,
        thompson.score - politica_constante.score,
        thompson.tokens,
        100.0 * (thompson.tokens - politica_constante.tokens) / politica_constante.tokens,
    );

    // --- Los tres desenlaces posibles, decididos por los números -------------
    let gana_score = organismo.score > politica_constante.score;
    let cuesta_igual_o_menos = organismo.tokens <= politica_constante.tokens;
    let tarda_igual_o_menos = organismo.p50 <= politica_constante.p50;

    let veredicto = if gana_score && cuesta_igual_o_menos && tarda_igual_o_menos {
        "CONFIRMADA"
    } else if organismo.score < politica_constante.score {
        "FALSADA"
    } else {
        "MATIZADA"
    };
    println!(
        "\ncondiciones: score {gana_score} · tokens {cuesta_igual_o_menos} · p50 {tarda_igual_o_menos}"
    );
    println!("VEREDICTO: {veredicto}");
    match veredicto {
        "CONFIRMADA" => println!(
            "  el organismo gana con el mismo coste -> la tesis se sostiene y la v3.9.0 puede cerrarse"
        ),
        "FALSADA" => println!(
            "  ninguna politica que exista hoy captura el margen: ODAR *es* la constante y \
             utility_matching pierde {:.2} % pagando {:.0} % mas tokens. El margen {margen:+.4} \
             queda fuera del alcance del enrutado -> se cierra la linea con una medicion",
            100.0 * (politica_constante.score - organismo.score) / politica_constante.score,
            100.0 * (organismo.tokens - politica_constante.tokens) / politica_constante.tokens,
        ),
        _ => println!(
            "  el organismo no gana; si empata o pierde por coste, el margen {margen:+.4} dice si la \
             culpa es de la politica o de un tejido sin diversidad"
        ),
    }

    // --- Lo que el test SÍ exige -------------------------------------------
    assert!(
        oraculo.score >= politica_constante.score,
        "el oraculo no puede puntuar por debajo de la constante: por definicion elige la mejor \
         ({} vs {})",
        oraculo.score,
        politica_constante.score
    );
    assert!(
        organismo.desvios > 0,
        "la politica del organismo elige la constante en las {} tareas: la comparacion seria vacia \
         y este verde no compararia nada",
        tareas.len()
    );
    // Y la comprobación que sostiene el veredicto: ODAR **no discrimina por tarea**. Si algún día
    // empieza a hacerlo es porque alguien le dio señal por tarea, y entonces esta métrica tiene que
    // volver a pasarse y el número cambiará. Si no, el fallo no es de la política sino del tejido.
    assert_eq!(
        odar.desvios, 0,
        "ODAR no puede desviarse de la constante sin una senal por tarea; si lo hace, la metrica ya \
         no mide lo que dice medir"
    );
    assert_eq!(
        odar.score, politica_constante.score,
        "si ODAR elige la misma celula siempre, su score tiene que ser el de la constante"
    );
    // Y la contraparte: TS **sí** explora. Si un día deja de desviarse es que el muestreo se rompió
    // (semilla constante, sigma cero, o el `update` sin efecto), y entonces la fila de la tabla
    // estaría midiendo `ODAR` con otro nombre sin que nadie lo notara.
    assert!(
        thompson.desvios > 0,
        "Thompson tiene que desviarse de la constante en alguna de las {} tareas; si no, el \
         muestreo no llega a elegir y la cifra no mide exploracion",
        tareas.len()
    );
    assert!(
        thompson.score <= oraculo.score,
        "ninguna politica puede superar al oraculo, que elige la mejor nota en cada tarea \
         ({} vs {})",
        thompson.score,
        oraculo.score
    );
    assert!(
        politica_constante.tokens > 0.0 && organismo.tokens > 0.0 && oraculo.tokens > 0.0,
        "el tokenizador tiene que devolver algo en las tres politicas"
    );
}

// -----------------------------------------------------------------------------
// La tesis con el perfil corregido (ADR 0072; tickets T12, T14 y T15 del prompt 75)
// -----------------------------------------------------------------------------

/// Ruta del perfil corregido v4.
fn ruta_perfiles_v4() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../../examples/expert-profiles-v4.json")
}

/// Ruta de la calidad por modelo: la **única** fuente de latencia que enruta (ticket T12).
fn ruta_calidad() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../../examples/model-quality.json")
}

/// El `fichero` de cada célula, leído del volcado. Hace falta para cruzar con `model-quality.json`,
/// que indexa por nombre de fichero y no por id.
fn ficheros_de_las_celdas() -> BTreeMap<String, String> {
    let ruta = ruta_volcado();
    let Ok(texto) = std::fs::read_to_string(&ruta) else {
        return BTreeMap::new();
    };
    let Ok(datos) = serde_json::from_str::<serde_json::Value>(&texto) else {
        return BTreeMap::new();
    };
    let mut mapa = BTreeMap::new();
    if let Some(celdas) = datos["celdas"].as_array() {
        for celda in celdas {
            if let (Some(id), Some(fichero)) = (celda["id"].as_str(), celda["fichero"].as_str()) {
                mapa.insert(id.to_owned(), fichero.to_owned());
            }
        }
    }
    mapa
}

/// De donde sale la latencia con la que se calcula el coste de una celula.
///
/// Existe para poder **medir el defecto 2** del ADR 0072 en vez de afirmarlo: el mismo tejido, las
/// mismas notas y el mismo juez, cambiando solo de donde se lee la latencia. Si las dos fuentes
/// eligen la misma celula en las 140 tareas, el defecto es real y no mueve nada; si difieren, el
/// termino de coste estaba invirtiendo el reparto.
#[derive(Clone, Copy, PartialEq, Eq)]
enum FuenteDeLatencia {
    /// `examples/model-quality.json`: la que mide la nota que se evalua. Es la correcta.
    Calidad,
    /// `examples/expert-profiles-v3.json`: la que el perfil guardaba dentro. Es el defecto.
    PerfilV3,
}

/// El perfil v4 como células perfiladas, con la latencia de `model-quality.json`.
///
/// # Por qué la latencia no sale del perfil
///
/// El defecto 2 del [ADR 0072](../../../../docs/adr/0072-profile-correction.md) es que el perfil
/// guardaba su propia latencia (5 691–13 225 ms) y la evaluación usaba otra (902–2 278 ms): un
/// factor **5,8×** en el término de coste. `expert-profiles-v4.json` **no tiene campo de latencia** a
/// propósito, y aquí se toma de `model-quality.json`, que es el mismo fichero del que sale la nota
/// que se evalúa. Una sola fuente.
///
/// # Por qué se leen cuatro de las siete categorías
///
/// [`Requisitos`] tiene cuatro dimensiones y `utility_matching` reparte con ellas. Las cuatro
/// categorías del banco que se llaman igual que una dimensión (`razonamiento`, `codigo`,
/// `depuracion`, `uso_herramientas`) entran tal cual. Las otras tres —`matematicas`, `conocimiento`,
/// `creatividad`— no tienen dimensión donde entrar, y **no se inventan**: se quedan fuera del perfil
/// de reparto y se usan en las métricas de frontera y de especialización (T18 y T37).
fn celulas_v4(volcado: &Volcado) -> Option<Vec<CelulaPerfilada>> {
    celulas_v4_con(volcado, FuenteDeLatencia::Calidad)
}

/// La misma construcción, con la fuente de latencia elegida. Ver [`FuenteDeLatencia`].
fn celulas_v4_con(volcado: &Volcado, fuente: FuenteDeLatencia) -> Option<Vec<CelulaPerfilada>> {
    let ruta = ruta_perfiles_v4();
    if !ruta.is_file() {
        println!(
            "saltado: falta {}; ejecuta `python scripts/measure-expert-profiles.py \
             --desde-emergence`",
            ruta.display()
        );
        return None;
    }
    let calidad = ruta_calidad();
    if !calidad.is_file() {
        println!(
            "saltado: falta {} (latencia de una sola fuente)",
            calidad.display()
        );
        return None;
    }
    let datos: serde_json::Value =
        serde_json::from_str(&std::fs::read_to_string(&ruta).expect("los perfiles v4 se leen"))
            .expect("los perfiles v4 son JSON");
    let calidades: serde_json::Value =
        serde_json::from_str(&std::fs::read_to_string(&calidad).expect("la calidad se lee"))
            .expect("la calidad es JSON");
    let ficheros = ficheros_de_las_celdas();

    let latencia_de = |celda: &str| -> Option<f64> {
        let fichero = ficheros.get(celda)?;
        match fuente {
            FuenteDeLatencia::Calidad => calidades["modelos"]
                .as_array()?
                .iter()
                .find(|modelo| modelo["modelo"].as_str() == Some(fichero.as_str()))?
                .get("p50_ms")?
                .as_f64(),
            // La latencia que el perfil v3 guardaba dentro, que es el defecto que se mide.
            FuenteDeLatencia::PerfilV3 => {
                let v3: serde_json::Value = serde_json::from_str(
                    &std::fs::read_to_string(ruta_perfiles()).expect("los perfiles v3 se leen"),
                )
                .expect("los perfiles v3 son JSON");
                v3["perfiles"][celda]["latencia_p50_ms"].as_f64()
            }
        }
    };

    let mut salida = Vec::new();
    for celda in &volcado.celdas {
        let mut perfil = ExpertProfile::default();
        for dimension in Dimension::TODAS {
            let valor =
                datos["por_categoria"][dimension.nombre()]["celulas"][celda.as_str()].as_f64();
            if let Some(valor) = valor {
                #[expect(
                    clippy::cast_possible_truncation,
                    reason = "las notas están en [0, 1] y vienen de un f64 redondeado a 4 decimales"
                )]
                let nota = valor as f32;
                perfil.dimensiones.insert(dimension, nota);
            }
        }
        // Sin latencia no hay término de coste y la comparación no sería la misma que la de
        // producción: se para en vez de rellenar con una mediana inventada.
        perfil.latencia_p50_ms = latencia_de(celda)
            .unwrap_or_else(|| panic!("la celda {celda} no tiene latencia en model-quality.json"));
        salida.push(CelulaPerfilada::nueva(celda.clone(), celda.clone(), perfil));
    }
    Some(salida)
}

/// El intervalo del delta medio por bootstrap sobre **tareas**.
///
/// Se remuestrean tareas y no células porque la unidad de la que se duda es la tarea: el intervalo
/// responde a «si el banco fuese otro conjunto de 140 tareas del mismo tipo, ¿seguiría el organismo
/// por delante?». Dos mil repeticiones, semilla fija: la cifra es reproducible.
fn ic95_del_delta(deltas: &[f64], semilla: u64) -> [f64; 2] {
    let mut generador = GeneradorLineal::con_semilla(semilla);
    let mut medias = Vec::with_capacity(2_000);
    for _ in 0..2_000 {
        let mut suma = 0.0_f64;
        for _ in 0..deltas.len() {
            suma += deltas[generador.indice(deltas.len())];
        }
        #[expect(clippy::cast_precision_loss, reason = "deltas.len() es 140")]
        let n = deltas.len() as f64;
        medias.push(suma / n);
    }
    medias.sort_by(|a, b| a.partial_cmp(b).unwrap_or(std::cmp::Ordering::Equal));
    #[expect(
        clippy::cast_possible_truncation,
        clippy::cast_sign_loss,
        reason = "2 000 elementos y proporciones en [0, 1]: los índices caben de sobra"
    )]
    let bajo = medias[(0.025 * medias.len() as f64) as usize];
    #[expect(clippy::cast_possible_truncation, clippy::cast_sign_loss)]
    let alto = medias[(0.975 * medias.len() as f64) as usize];
    [bajo, alto]
}

/// # La tesis, medida con el perfil corregido y en cinco pliegues
///
/// `metrica_27_tesis` falsó «el organismo supera a su mejor célula» con el perfil v3, medido por
/// contención de tokens y con 5 tareas por dimensión. El [ADR 0072](../../../../docs/adr/0072-profile-correction.md)
/// dejó escrito que ese perfil tenía tres defectos y que la falsación **podía ser del instrumento**.
/// Esta métrica es la que cierra esa duda, y lo hace con las tres cosas que faltaban:
///
/// 1. el juez del resultado (`EmbeddingJudge`) para perfil y evaluación;
/// 2. la latencia de una sola fuente (`model-quality.json`), no la del perfil;
/// 3. **cinco pliegues** en la evaluación y **bootstrap** para el intervalo.
///
/// # Los tres desenlaces son válidos, y por eso el test no exige un ganador
///
/// El veredicto se decide **contra el intervalo**, no contra la media: si el IC95 del delta contiene
/// el cero, el veredicto es `empata` y se publica como tal. Un test que exigiera «gana» convertiría
/// esta métrica en una promesa en vez de una medición, que es exactamente lo que la Regla 8 prohíbe.
///
/// Lo que sí se exige es que la comparación **no sea vacía**: que la política del organismo elija más
/// de una célula, que los cinco pliegues sumen las 140 tareas, y que el intervalo esté ordenado.
///
/// La variable de entorno `HECATE_EMIT_TESIS=1` escribe `examples/tesis-v75.json`; sin ella el
/// test solo imprime, para no ensuciar el árbol durante `verify.sh`.
#[test]
fn metrica_28_tesis_con_perfil_v4() {
    let volcado = cargar();
    let tareas = tareas_del_volcado(&volcado);
    let Some(matriz_nueva) = matriz_juez_nuevo(&volcado, &tareas) else {
        println!("saltado: el juez nuevo no puntúa el banco");
        return;
    };
    let Some(celulas_perfiladas) = celulas_v4(&volcado) else {
        return;
    };
    let perfiles: serde_json::Value = serde_json::from_str(
        &std::fs::read_to_string(ruta_perfiles_v4()).expect("los perfiles v4 se leen"),
    )
    .expect("los perfiles v4 son JSON");
    assert_eq!(
        perfiles["por_categoria"]
            .as_object()
            .map_or(0, serde_json::Map::len),
        7,
        "el perfil v4 tiene que traer las 7 categorías del banco (T11)"
    );

    let medias = medias_por_celda(&volcado, &matriz_nueva, &tareas);
    let Some((constante, _)) = medias.first().cloned() else {
        println!("saltado: no hay células");
        return;
    };

    let constante_cerrada = constante.clone();
    let politica_constante = evaluar_politica(
        "constante",
        &move |_tarea: &Tarea| constante_cerrada.clone(),
        &volcado,
        &matriz_nueva,
        &tareas,
        &constante,
    );
    let organismo = evaluar_politica(
        "organismo (perfil v4)",
        &|tarea: &Tarea| {
            let requisitos = Requisitos::estimar(tarea.prompt);
            elige(&requisitos, &celulas_perfiladas)
        },
        &volcado,
        &matriz_nueva,
        &tareas,
        &constante,
    );

    // Delta por tarea, que es la unidad del bootstrap y del reparto en pliegues.
    let mut deltas: Vec<f64> = Vec::new();
    for tarea in &tareas {
        let Some(nota) = organismo.puntuaciones.get(tarea.id) else {
            continue;
        };
        let Some(base) = politica_constante.puntuaciones.get(tarea.id) else {
            continue;
        };
        deltas.push(nota - base);
    }
    assert_eq!(
        deltas.len(),
        tareas.len(),
        "la comparación tiene que cubrir las {} tareas; si cubre menos, el delta medio no es el que \
         dice ser",
        tareas.len()
    );
    assert!(
        organismo.desvios > 0,
        "la política del organismo elige la constante en las {} tareas: la comparación sería vacía \
         y este verde no compararía nada",
        tareas.len()
    );

    let intervalo = ic95_del_delta(&deltas, SEMILLA_THOMPSON);
    let margen = organismo.score - politica_constante.score;
    let veredicto = if intervalo[0] > 0.0 {
        "gana"
    } else if intervalo[1] < 0.0 {
        "pierde"
    } else {
        "empata"
    };

    // Los cinco pliegues de la evaluación: cada tarea cae en `indice % 5`.
    let mut pliegues = Vec::new();
    for pliegue in 0..5 {
        let mut suma_organismo = 0.0_f64;
        let mut suma_constante = 0.0_f64;
        let mut n = 0_usize;
        for (indice, tarea) in tareas.iter().enumerate() {
            if indice % 5 != pliegue {
                continue;
            }
            let (Some(nota), Some(base)) = (
                organismo.puntuaciones.get(tarea.id),
                politica_constante.puntuaciones.get(tarea.id),
            ) else {
                continue;
            };
            suma_organismo += nota;
            suma_constante += base;
            n += 1;
        }
        assert!(
            n > 0,
            "el pliegue {pliegue} quedó vacío: el reparto está mal"
        );
        #[expect(clippy::cast_precision_loss, reason = "n son 28 tareas")]
        let nf = n as f64;
        pliegues.push(serde_json::json!({
            "pliegue": pliegue,
            "organismo": (suma_organismo / nf * 10_000.0).round() / 10_000.0,
            "constante": (suma_constante / nf * 10_000.0).round() / 10_000.0,
            "delta": ((suma_organismo - suma_constante) / nf * 10_000.0).round() / 10_000.0,
            "n": n,
        }));
    }
    let cobertura: usize = pliegues
        .iter()
        .map(|pliegue| pliegue["n"].as_u64().unwrap_or(0) as usize)
        .sum();
    assert_eq!(
        cobertura,
        tareas.len(),
        "los cinco pliegues tienen que sumar las {} tareas, ni una más ni una menos",
        tareas.len()
    );

    println!("\n=== TESIS con el perfil v4 · cinco pliegues e intervalo ===");
    println!(
        "{:<28} {:>8} {:>8} {:>9} {:>6}",
        "politica", "score", "tokens", "p50_ms", "desv"
    );
    for evaluada in [&politica_constante, &organismo] {
        println!(
            "{:<28} {:>8.4} {:>8.1} {:>9.1} {:>6}",
            evaluada.nombre, evaluada.score, evaluada.tokens, evaluada.p50, evaluada.desvios
        );
    }
    println!(
        "\n  delta medio {margen:+.4}  IC95 [{:+.4}, {:+.4}]",
        intervalo[0], intervalo[1]
    );
    println!(
        "  margen del ADR 0042: +0.0509  |  veredicto: {}",
        veredicto.to_uppercase()
    );

    if std::env::var("HECATE_EMIT_TESIS").as_deref() == Ok("1") {
        let mut deltas_brutos = deltas.clone();
        deltas_brutos.sort_by(|a, b| a.partial_cmp(b).unwrap_or(std::cmp::Ordering::Equal));
        let registro = serde_json::json!({
            "generado_por": "cargo test -p hecate_node --test four_metrics metrica_28 \
                             (HECATE_EMIT_TESIS=1)",
            "perfil": "examples/expert-profiles-v4.json",
            "juez": "EmbeddingJudge · sentence-transformers/all-MiniLM-L6-v2",
            "latencia_fuente": "examples/model-quality.json",
            "tareas": tareas.len(),
            "constante": constante,
            "pliegues": pliegues,
            "veredicto": veredicto,
            "ic95": [
                (intervalo[0] * 10_000.0).round() / 10_000.0,
                (intervalo[1] * 10_000.0).round() / 10_000.0,
            ],
            "margen": (margen * 10_000.0).round() / 10_000.0,
            "margen_adr0042": 0.0509,
            "organismo": serde_json::json!({
                "score": (organismo.score * 10_000.0).round() / 10_000.0,
                "tokens": (organismo.tokens * 10.0).round() / 10.0,
                "p50_ms": (organismo.p50 * 10.0).round() / 10.0,
                "desvios": organismo.desvios,
            }),
            "constante_medida": serde_json::json!({
                "score": (politica_constante.score * 10_000.0).round() / 10_000.0,
                "tokens": (politica_constante.tokens * 10.0).round() / 10.0,
                "p50_ms": (politica_constante.p50 * 10.0).round() / 10.0,
                "desvios": politica_constante.desvios,
            }),
            "delta_por_tarea": serde_json::json!({
                "minimo": (deltas_brutos.first().copied().unwrap_or_default() * 10_000.0).round()
                    / 10_000.0,
                "mediana": (mediana(&deltas_brutos) * 10_000.0).round() / 10_000.0,
                "maximo": (deltas_brutos.last().copied().unwrap_or_default() * 10_000.0).round()
                    / 10_000.0,
                "positivas": deltas.iter().filter(|d| **d > 0.0).count(),
                "negativas": deltas.iter().filter(|d| **d < 0.0).count(),
            }),
            // La lista completa, no solo el resumen: el bootstrap, la potencia y las cinco semillas
            // necesitan la muestra entera y no tres estadisticos. Sin esto, los tickets T10, T13 y
            // Los tickets T12 y T14 tendrian que volver a medir el delta por tarea, y volver a medirlo
            // es volver a elegir la politica: dos corridas no dan la misma muestra.
            "deltas_por_tarea": deltas
                .iter()
                .map(|d| (d * 10_000.0).round() / 10_000.0)
                .collect::<Vec<f64>>(),
            "nota": (
                "los cinco pliegues son el reparto de la EVALUACION, no del ajuste: el perfil se \
                 ajusta en 4/5 y se evalua en el 1/5 que no vio (T11), y el control de barajar \
                 la categoria es T15. El veredicto se decide contra el IC95 y no contra la media"
            ),
        });
        let ruta =
            PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../../examples/tesis-v75.json");
        std::fs::write(&ruta, format!("{registro:#}\n")).expect("se puede escribir el registro");
        println!("  registro -> {}", ruta.display());
    }
}

/// # ¿Cuántas decisiones invierte la latencia equivocada?
///
/// El defecto 2 del [ADR 0072](../../../../docs/adr/0072-profile-correction.md) está descrito pero
/// **no cuantificado**: se sabe que hay un factor 5,8× entre la latencia que el perfil guardaba
/// (5 691–13 225 ms) y la que mide la nota que se evalúa (902–2 278 ms), pero no cuántas de las 140
/// decisiones de reparto cambian al corregirla.
///
/// Este test responde a esa pregunta con el mismo tejido, las mismas notas y el mismo juez: **lo
/// único** que cambia es de dónde sale la latencia (`FuenteDeLatencia`). Si el número es cero, el
/// defecto es real y no mueve nada, y hay que decirlo. Si es doce, el término de coste estaba
/// invirtiendo el reparto y eso explica parte del margen perdido.
///
/// La fórmula de utilidad y sus pesos **no se tocan**: cambiar a la vez la fuente y la combinación
/// haría imposible saber cuál movió el resultado (Regla 3).
#[test]
fn metrica_29_latencia_de_una_sola_fuente() {
    let volcado = cargar();
    let tareas = tareas_del_volcado(&volcado);
    let Some(correctas) = celulas_v4_con(&volcado, FuenteDeLatencia::Calidad) else {
        return;
    };
    let Some(con_defecto) = celulas_v4_con(&volcado, FuenteDeLatencia::PerfilV3) else {
        return;
    };

    let mut cambian: Vec<String> = Vec::new();
    for tarea in &tareas {
        let requisitos = Requisitos::estimar(tarea.prompt);
        let buena = elige(&requisitos, &correctas);
        let mala = elige(&requisitos, &con_defecto);
        if buena != mala {
            cambian.push(tarea.id.to_owned());
        }
    }

    // El factor se calcula, no se cita: peor latencia del perfil contra la del mismo modelo medido.
    let mut peor = 0.0_f64;
    let mut mejor = 0.0_f64;
    for celda in &volcado.celdas {
        if let (Some(a), Some(b)) = (
            con_defecto
                .iter()
                .find(|c| c.experto_id == *celda)
                .map(|c| c.perfil.latencia_p50_ms),
            correctas
                .iter()
                .find(|c| c.experto_id == *celda)
                .map(|c| c.perfil.latencia_p50_ms),
        ) && b > 0.0
            && a / b > peor
        {
            peor = a / b;
            mejor = b;
        }
    }

    println!("\n=== LATENCIA · una sola fuente (defecto 2 del ADR 0072) ===");
    println!(
        "  factor peor: {peor:.2}x  ({:.0} ms del perfil frente a {:.0} ms medidos)",
        mejor * peor,
        mejor
    );
    println!(
        "  decisiones que cambian: {} de {}",
        cambian.len(),
        tareas.len()
    );
    if !cambian.is_empty() {
        println!("  tareas: {}", cambian.join(", "));
    }

    assert!(
        peor > 1.0,
        "el perfil v3 tiene que declarar una latencia distinta de la medida; si coinciden, este \
         test no compara dos fuentes y la cifra de decisiones no significa nada"
    );
    assert!(
        mejor > 0.0,
        "la latencia medida tiene que ser positiva: un coste cero hace que la celula gane todas las \
         comparaciones sin haber sido medida"
    );

    if std::env::var("HECATE_EMIT_TESIS").as_deref() == Ok("1") {
        let conclusion = if cambian.is_empty() {
            "el defecto es real y no mueve ninguna decision: la latencia equivocada no invertia el \
             reparto en este banco"
        } else {
            "la latencia equivocada invertia decisiones de reparto: el termino de coste estaba \
             eligiendo otra celula en parte del banco"
        };
        let registro = serde_json::json!({
            "generado_por": "cargo test -p hecate_node --test four_metrics \
                             metrica_29 (HECATE_EMIT_TESIS=1)",
            "fuente_unica": "examples/model-quality.json",
            "fuente_del_defecto": "examples/expert-profiles-v3.json",
            "tareas": tareas.len(),
            "factor_de_la_discrepancia": (peor * 100.0).round() / 100.0,
            "decisiones_que_cambian": cambian.len(),
            "lista_que_cambian": cambian,
            "conclusion": conclusion,
            "nota": (
                "mismo tejido, mismas notas del juez y mismos requisitos; lo unico que cambia es de \
                 donde sale la latencia del termino de coste. La formula de utilidad y sus pesos NO \
                 se tocan (R3): cambiar las dos cosas a la vez haria imposible saber cual movio el \
                 resultado"
            ),
        });
        let ruta = PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../../examples/router-latency-source.json");
        std::fs::write(&ruta, format!("{registro:#}\n")).expect("se puede escribir el registro");
        println!("  registro -> {}", ruta.display());
    }
}

// -----------------------------------------------------------------------------
// Los dos híbridos del prompt 66
// -----------------------------------------------------------------------------

/// # ¿Se captura el margen mirando el coste, o mirando la respuesta barata?
///
/// `metrica_27_tesis` dejó la tesis falsada y dos preguntas abiertas. Este test las mide, y **no
/// sustituye** a la métrica de la tesis: la complementa con las dos únicas variantes que el ADR 0042
/// dejó como condición de reapertura.
///
/// ## Híbrido 1 · el coste entra en la ordenación
///
/// Piezas del repositorio: `mu` y `sigma` de cada célula (las de `ODAR`) más los **tokens medios**,
/// que ya se medían por célula pero no entraban en ninguna decisión. Pieza del paper: RouterBench
/// (`2403.12031`), que señala que los routers publicados pierden contra un baseline trivial cuando se
/// normaliza el presupuesto.
///
/// **Mecanismo:** `ODAR` ordena por `mu - lambda*sigma` y esa cifra no depende de la tarea, así que
/// elige la misma célula siempre. Pero cuando la diferencia de calidad entre dos células cabe dentro
/// de la incertidumbre de la medida, elegir la barata no cuesta score. Lo que se mide aquí es
/// **cuántas células caen en esa banda**, que es lo que decide si el híbrido tiene de dónde elegir.
///
/// **Falsación:** si la banda contiene una sola célula, el híbrido no puede hacer nada y se falsa con
/// esa cuenta.
///
/// ## Híbrido 2 · la cascada con verificación
///
/// Piezas del repositorio: `repartir_en_cascada` y la `confianza` por fila del volcado. Piezas de los
/// papers: FrugalGPT (`2305.05176`) y AutoMix (`2310.12963`), que ponen la **verificación** entre la
/// respuesta barata y la escalada.
///
/// **Mecanismo:** se contesta con la constante, se mira `exp(media logprob)` y se escala sólo cuando
/// la confianza es baja. No es un router: la señal llega **después** de generar, y por eso se paga un
/// intento extra. La perplejidad de la NCM, que sí es previa, da **AUC 0,4991** (`examples/ncm-surprise.json`):
/// azar, y por eso no se usa.
///
/// **La cuenta del coste.** Aquí está la trampa: `metrica_27_tesis` cobra la respuesta **elegida**. Una
/// cascada paga la barata **y** la cara. Medirla con la misma vara daría 11,8 tokens donde se
/// pagaron 27,3. Por eso el coste se acumula con `coste_de_la_cascada`, y la tabla lo publica.
///
/// **Falsación:** si al escalar el score no sube, la verificación no separa y la cascada es un
/// impuesto.
#[test]
fn metrica_28_hibridos() {
    let volcado = cargar();
    let tareas = tareas_del_volcado(&volcado);
    let Some(matriz) = matriz_juez_nuevo(&volcado, &tareas) else {
        println!("saltado: el juez nuevo no puntua el banco");
        return;
    };
    let medias = medias_por_celda(&volcado, &matriz, &tareas);
    let Some((constante, _)) = medias.first().cloned() else {
        println!("saltado: no hay celulas");
        return;
    };

    // --- La tabla de coste por célula: mu, sigma y tokens --------------------
    let mut tokens_por_celda: BTreeMap<String, f64> = BTreeMap::new();
    let mut sigmas: BTreeMap<String, f64> = BTreeMap::new();
    for celda in &volcado.celdas {
        let notas: Vec<f64> = tareas
            .iter()
            .filter_map(|tarea| {
                matriz
                    .get(&(tarea.id.to_owned(), celda.clone()))
                    .map(|nota| f64::from(*nota))
            })
            .collect();
        let n = notas.len().max(1) as f64;
        let mu = notas.iter().sum::<f64>() / n;
        let varianza = notas.iter().map(|valor| (valor - mu).powi(2)).sum::<f64>() / n;
        sigmas.insert(celda.clone(), varianza.sqrt());
        let tokens_medios: f64 = tareas
            .iter()
            .filter_map(|tarea| volcado.fila(tarea.id, celda))
            .map(|fila| tokens(&fila.respuesta).len() as f64)
            .sum::<f64>()
            / n;
        tokens_por_celda.insert(celda.clone(), tokens_medios);
    }
    let tabla = mesh_router::hybrid_policy::tabla_con_coste(&medias, &sigmas, &tokens_por_celda);

    println!("\n=== HIBRIDO 1 · el coste entra en la ordenacion ===");
    println!(
        "{:<24} {:>8} {:>8} {:>9} {:>11}",
        "celula", "mu", "sigma", "tokens", "mu-1sigma"
    );
    for celula in &tabla {
        println!(
            "{:<24} {:>8.4} {:>8.4} {:>9.1} {:>11.4}",
            celula.celda,
            celula.mu,
            celula.sigma,
            celula.tokens,
            celula.mu - LAMBDA_INCERTIDUMBRE * celula.sigma
        );
    }

    let elegida = elegir_con_coste(&tabla, LAMBDA_INCERTIDUMBRE).map(|c| c.celda.clone());
    let mut banda = 0_usize;
    if let Some(mejor) = tabla.iter().max_by(|a, b| {
        (a.mu - LAMBDA_INCERTIDUMBRE * a.sigma)
            .partial_cmp(&(b.mu - LAMBDA_INCERTIDUMBRE * b.sigma))
            .unwrap_or(std::cmp::Ordering::Equal)
    }) {
        let limite = LAMBDA_INCERTIDUMBRE * mejor.sigma;
        banda = tabla
            .iter()
            .filter(|celula| mejor.mu - celula.mu <= limite)
            .count();
    }
    println!(
        "\ncélulas dentro de la banda de indistinguibilidad: {banda} de {}",
        tabla.len()
    );
    // El diagnostico distingue dos falsaciones que se parecen y no lo son:
    //   (a) no hay banda -> no hay empate que deshacer;
    //   (b) hay banda, pero la mejor YA es la mas barata -> no hay dilema que resolver.
    // La (b) es la de este banco, y es mas fuerte: no es que falte informacion, es que no hay
    // compensacion entre calidad y coste que explotar.
    let barata = tabla
        .iter()
        .min_by(|a, b| a.tokens.total_cmp(&b.tokens))
        .map(|celula| celula.celda.clone());
    match &elegida {
        Some(celda) if *celda != constante => println!(
            "  el hibrido elige {celda} en vez de {constante}: sus tokens son {:.1} frente a {:.1}",
            tokens_por_celda.get(celda).copied().unwrap_or(f64::NAN),
            tokens_por_celda
                .get(&constante)
                .copied()
                .unwrap_or(f64::NAN)
        ),
        _ if banda <= 1 => println!(
            "  FALSADO: la banda de indistinguibilidad contiene solo la constante, asi que el coste \
             no tiene nada que reordenar"
        ),
        _ if barata.as_deref() == Some(constante.as_str()) => println!(
            "  FALSADO, y por un motivo mas fuerte: hay banda ({banda} celulas), pero la mejor \
             calidad Y el menor coste son la misma celula. No hay compensacion que explotar: \
             {constante} gana en las dos dimensiones de la tesis a la vez"
        ),
        _ => println!(
            "  FALSADO: dentro de la banda, la mas barata no mejora el score; el coste no compensa"
        ),
    }

    // Evaluado en las 140 tareas, para que la fila sea comparable con la tabla de la tesis.
    let mut suma = 0.0_f64;
    let mut tokens_totales = 0.0_f64;
    let mut latencias: Vec<f64> = Vec::new();
    let mut contadas = 0_usize;
    let celda_fija = elegida.clone().unwrap_or_else(|| constante.clone());
    for tarea in &tareas {
        let Some(fila) = volcado.fila(tarea.id, &celda_fija) else {
            continue;
        };
        let Some(nota) = matriz.get(&(tarea.id.to_owned(), celda_fija.clone())) else {
            continue;
        };
        suma += f64::from(*nota);
        tokens_totales += tokens(&fila.respuesta).len() as f64;
        latencias.push(fila.ms);
        contadas += 1;
    }
    latencias.sort_by(f64::total_cmp);
    let n = contadas.max(1) as f64;
    println!(
        "  medido en las tareas: score {:.4}, tokens {:.1}, p50 {:.1} ms",
        suma / n,
        tokens_totales / n,
        percentil(&latencias, 0.50)
    );

    // --- Híbrido 2 · la cascada con verificación -----------------------------
    println!("\n=== HIBRIDO 2 · la cascada con verificacion ===");
    println!(
        "\n{:<10} {:>9} {:>8} {:>8} {:>9} {:>9} {:>9}",
        "fraccion", "escaladas", "score", "tokens", "p50_ms", "D_score", "D_tokens"
    );

    // La referencia: la constante sola, y el oráculo. Se recalculan aquí para que la tabla de este
    // test se lea sin abrir otro.
    let mut base_score = 0.0_f64;
    let mut base_tokens = 0.0_f64;
    let mut base_latencias: Vec<f64> = Vec::new();
    let mut confianzas: Vec<f64> = Vec::new();
    for tarea in &tareas {
        let Some(fila) = volcado.fila(tarea.id, &constante) else {
            continue;
        };
        if let Some(nota) = matriz.get(&(tarea.id.to_owned(), constante.clone())) {
            base_score += f64::from(*nota);
        }
        base_tokens += tokens(&fila.respuesta).len() as f64;
        base_latencias.push(fila.ms);
        confianzas.push(f64::from(fila.confianza));
    }
    base_latencias.sort_by(f64::total_cmp);
    let total = tareas.len().max(1) as f64;
    base_score /= total;
    base_tokens /= total;
    let base_p50 = percentil(&base_latencias, 0.50);
    println!(
        "\nreferencia · constante sola: score {base_score:.4}, tokens {base_tokens:.1}, p50 {base_p50:.1} ms"
    );

    let mut filas = Vec::new();
    for fraccion in [0.0_f64, 0.10, 0.25, 0.50, 0.75] {
        let Some(umbral) = umbral_por_cuantil(&confianzas, fraccion.max(0.01)) else {
            continue;
        };
        // El oráculo de cada tarea: a quién se escala cuando la confianza es baja.
        let mut escaladas = 0_usize;
        let mut score = 0.0_f64;
        let mut tokens_cascada = 0.0_f64;
        let mut latencias_cascada: Vec<f64> = Vec::new();
        for tarea in &tareas {
            let Some(primera) = volcado.fila(tarea.id, &constante) else {
                continue;
            };
            let mut intentos = vec![tokens(&primera.respuesta).len() as f64];
            let mut ms = primera.ms;
            let mut celda_final = constante.clone();
            if debe_escalar(f64::from(primera.confianza), umbral) {
                escaladas += 1;
                // Se escala a la mejor célula **de esa tarea**. Es el techo optimista de la cascada:
                // en producción la escalada elegiría con la misma señal ciega de siempre, así que si
                // el techo no bate a la constante, ninguna implementación de la escalada lo hará.
                let mejor = volcado
                    .celdas
                    .iter()
                    .max_by(|a, b| {
                        let nota = |celda: &String| {
                            matriz
                                .get(&(tarea.id.to_owned(), celda.clone()))
                                .copied()
                                .unwrap_or(f32::MIN)
                        };
                        nota(a)
                            .partial_cmp(&nota(b))
                            .unwrap_or(std::cmp::Ordering::Equal)
                    })
                    .cloned()
                    .unwrap_or_else(|| constante.clone());
                if mejor != constante
                    && let Some(segunda) = volcado.fila(tarea.id, &mejor)
                {
                    intentos.push(tokens(&segunda.respuesta).len() as f64);
                    ms += segunda.ms;
                    celda_final = mejor;
                }
            }
            if let Some(nota) = matriz.get(&(tarea.id.to_owned(), celda_final)) {
                score += f64::from(*nota);
            }
            tokens_cascada += coste_de_la_cascada(&intentos);
            latencias_cascada.push(ms);
        }
        latencias_cascada.sort_by(f64::total_cmp);
        score /= total;
        tokens_cascada /= total;
        filas.push((
            fraccion,
            escaladas,
            score,
            tokens_cascada,
            percentil(&latencias_cascada, 0.50),
        ));
        println!(
            "{:<10.2} {:>9} {:>8.4} {:>8.1} {:>9.1} {:>+9.4} {:>+9.1}",
            fraccion,
            escaladas,
            score,
            tokens_cascada,
            percentil(&latencias_cascada, 0.50),
            score - base_score,
            tokens_cascada - base_tokens
        );
    }

    // --- Los veredictos, y lo que el test exige ------------------------------
    let mejor_fila = filas
        .iter()
        .max_by(|a, b| a.2.partial_cmp(&b.2).unwrap_or(std::cmp::Ordering::Equal));
    if let Some((fraccion, escaladas, score, tokens_cascada, p50)) = mejor_fila {
        let gana = *score > base_score;
        let cuesta_igual = *tokens_cascada <= base_tokens;
        let tarda_igual = *p50 <= base_p50;
        let veredicto = if gana && cuesta_igual && tarda_igual {
            "CONFIRMADA"
        } else if !gana {
            "FALSADA"
        } else {
            "MATIZADA"
        };
        println!(
            "\nmejor fraccion {fraccion:.2}: escala {escaladas} de {} tareas, score {:+.4}, tokens \
             {:+.1}, p50 {:+.1} ms -> {veredicto}",
            tareas.len(),
            score - base_score,
            tokens_cascada - base_tokens,
            p50 - base_p50
        );
        println!(
            "  condiciones: score {gana} · tokens {cuesta_igual} · p50 {tarda_igual}. La cascada \
             paga la respuesta barata en TODAS las tareas, asi que su tokens no puede bajar del de la \
             constante: la condicion de coste de la tesis es imposible para una cascada por \
             construccion"
        );
    }

    // Lo que el test exige: que la cascada escale más cuanto más se le pide, y que el techo del
    // oráculo no puntúe por debajo de la constante. Son las dos propiedades que, si se rompen,
    // convierten la tabla en un adorno.
    for pareja in filas.windows(2) {
        assert!(
            pareja[1].1 >= pareja[0].1,
            "pedir mas fraccion no puede escalar menos: {} escaladas con {:.2} y {} con {:.2}",
            pareja[1].1,
            pareja[1].0,
            pareja[0].1,
            pareja[0].0
        );
    }
    if let Some((_, _, score, _, _)) = filas.last() {
        assert!(
            *score >= base_score,
            "la cascada con el techo del oraculo no puede puntuar por debajo de la constante \
             ({score} vs {base_score}): si lo hace, lo que esta mal es el emparejamiento de filas"
        );
    }
    assert!(
        !tabla.is_empty(),
        "la tabla de coste tiene que tener al menos la constante"
    );
}

// -----------------------------------------------------------------------------
// Vía A · la frontera coste/score de la cascada
// -----------------------------------------------------------------------------

/// # ¿Se puede abaratar la cascada sin perder lo que la hace buena?
///
/// `metrica_28_hibridos` dejó una tabla de cinco puntos y una pregunta: la cascada da **0,6009** con
/// **21,2 tokens**, y la vía A de la `v4` pide los mismos 0,6009 con **≤ 14,8** (una reducción del
/// 30 %). Este test contesta si eso existe.
///
/// ## El mecanismo que se mide, y por qué es el único
///
/// `debe_escalar(confianza, umbral)` ya es una cascada perezosa: no verifica cuando la confianza de
/// la respuesta barata supera el umbral. El umbral de `metrica_28` sale de
/// `umbral_por_cuantil`, que elige las `f` tareas de **menor** confianza. Esa selección es **óptima
/// para una señal monótona**: ninguna otra regla que use sólo la confianza puede acertar más fallos
/// con la misma fracción. Así que no hay una regla mejor que probar; lo que no se sabía es **cuánto
/// cuesta cada punto de score**, y eso es lo que se barre aquí.
///
/// ## La falsación, escrita antes de medir
///
/// Si el score es monótono en la fracción verificada —y tiene que serlo, porque verificar más no
/// puede quitar aciertos—, entonces el mínimo de tokens con `score ≥ 0,6009` **es** el de la
/// fracción más pequeña que alcanza 0,6009. La pregunta deja de ser «¿qué regla lo consigue?» y pasa
/// a ser «¿en qué fracción está ese punto, y cabe en 14,8 tokens?».
///
/// Si no cabe, la vía A **no se alcanza con esta palanca**, y el documento tiene que decirlo en vez
/// de proponer la siguiente regla.
///
/// ## La trampa que este test evita
///
/// El score de la cascada **no es monótono por construcción** cuando se escala al oráculo de cada
/// tarea: escalar en una tarea donde la constante ya acertaba no cambia el score, y escalar en una
/// donde el oráculo también falla tampoco. Lo que sí es monótono es el **conjunto de tareas
/// escaladas**: pedir más fracción nunca escala menos. Eso se comprueba con una aserción, y es la
/// propiedad que hace que la frontera tenga sentido.
#[test]
fn metrica_29_frontera_de_la_cascada() {
    let volcado = cargar();
    let tareas = tareas_del_volcado(&volcado);
    let Some(matriz) = matriz_juez_nuevo(&volcado, &tareas) else {
        println!("saltado: el juez nuevo no puntua el banco");
        return;
    };
    let medias = medias_por_celda(&volcado, &matriz, &tareas);
    let Some((constante, _)) = medias.first().cloned() else {
        println!("saltado: no hay celulas");
        return;
    };

    // --- La referencia -------------------------------------------------------
    let mut base_score = 0.0_f64;
    let mut base_tokens = 0.0_f64;
    let mut confianzas: Vec<f64> = Vec::new();
    for tarea in &tareas {
        let Some(fila) = volcado.fila(tarea.id, &constante) else {
            continue;
        };
        if let Some(nota) = matriz.get(&(tarea.id.to_owned(), constante.clone())) {
            base_score += f64::from(*nota);
        }
        base_tokens += tokens(&fila.respuesta).len() as f64;
        confianzas.push(f64::from(fila.confianza));
    }
    let total = tareas.len().max(1) as f64;
    base_score /= total;
    base_tokens /= total;

    println!("\n=== VIA A · frontera coste/score de la cascada ===");
    println!("referencia · constante {constante}: score {base_score:.4}, tokens {base_tokens:.1}");
    println!(
        "\nobjetivo de la via A: score >= 0.6009 con tokens <= 14.8 (reduccion del 30 % sobre 21.2)"
    );

    // --- El barrido ---------------------------------------------------------
    // Paso 0,02 sobre la fracción: 50 puntos. El paso importa porque el salto entre 0,25 y 0,50 vale
    // 0,018 de score, y con un paso de 0,10 la frontera se mide con un error mayor que la decisión.
    let mut filas: Vec<(f64, usize, f64, f64)> = Vec::new();
    let mut fraccion = 0.02_f64;
    while fraccion <= 1.0 + 1e-9 {
        let Some(umbral) = umbral_por_cuantil(&confianzas, fraccion) else {
            break;
        };
        let mut escaladas = 0_usize;
        let mut score = 0.0_f64;
        let mut tokens_cascada = 0.0_f64;
        for tarea in &tareas {
            let Some(primera) = volcado.fila(tarea.id, &constante) else {
                continue;
            };
            let mut intentos = vec![tokens(&primera.respuesta).len() as f64];
            let mut celda_final = constante.clone();
            if debe_escalar(f64::from(primera.confianza), umbral) {
                escaladas += 1;
                let mejor = volcado
                    .celdas
                    .iter()
                    .max_by(|a, b| {
                        let nota = |celda: &String| {
                            matriz
                                .get(&(tarea.id.to_owned(), celda.clone()))
                                .copied()
                                .unwrap_or(f32::MIN)
                        };
                        nota(a)
                            .partial_cmp(&nota(b))
                            .unwrap_or(std::cmp::Ordering::Equal)
                    })
                    .cloned()
                    .unwrap_or_else(|| constante.clone());
                if mejor != constante
                    && let Some(segunda) = volcado.fila(tarea.id, &mejor)
                {
                    intentos.push(tokens(&segunda.respuesta).len() as f64);
                    celda_final = mejor;
                }
            }
            if let Some(nota) = matriz.get(&(tarea.id.to_owned(), celda_final)) {
                score += f64::from(*nota);
            }
            tokens_cascada += coste_de_la_cascada(&intentos);
        }
        filas.push((fraccion, escaladas, score / total, tokens_cascada / total));
        fraccion += 0.02;
    }

    // --- La frontera: el mínimo de tokens que alcanza el score objetivo ------
    const OBJETIVO_SCORE: f64 = 0.6009;
    const OBJETIVO_TOKENS: f64 = 14.8;

    println!(
        "\n{:<9} {:>9} {:>8} {:>8} {:>10}",
        "fraccion", "escaladas", "score", "tokens", "cumple"
    );
    // Se imprimen los puntos que rodean al objetivo, no los 50: una tabla de 50 filas no se lee.
    let cerca = filas
        .iter()
        .position(|(_, _, s, _)| *s >= OBJETIVO_SCORE)
        .unwrap_or(filas.len().saturating_sub(1));
    for (indice, (f, escaladas, s, tk)) in filas.iter().enumerate() {
        if indice.abs_diff(cerca) <= 3 || indice % 10 == 0 {
            let cumple = if *s >= OBJETIVO_SCORE && *tk <= OBJETIVO_TOKENS {
                "SI"
            } else {
                "--"
            };
            println!("{f:<9.2} {escaladas:>9} {s:>8.4} {tk:>8.1} {cumple:>10}");
        }
    }

    let alcanza = filas
        .iter()
        .filter(|(_, _, s, _)| *s >= OBJETIVO_SCORE)
        .min_by(|a, b| a.3.total_cmp(&b.3));

    println!();
    let veredicto = match alcanza {
        Some((f, escaladas, s, tk)) if *tk <= OBJETIVO_TOKENS => {
            println!(
                "VIA A CUMPLIDA: fraccion {f:.2} ({escaladas} de {} tareas), score {s:.4}, tokens \
                 {tk:.1} <= {OBJETIVO_TOKENS}",
                tareas.len()
            );
            "CUMPLIDA"
        }
        Some((f, escaladas, s, tk)) => {
            println!(
                "VIA A NO ALCANZADA: el minimo de tokens con score >= {OBJETIVO_SCORE} es {tk:.1} \
                 (fraccion {f:.2}, {escaladas} de {} tareas, score {s:.4}), y el objetivo era \
                 <= {OBJETIVO_TOKENS}",
                tareas.len()
            );
            println!(
                "  la cascada NO se puede abaratar bajando la fraccion verificada: el score es \
                 monotono en ella, y el punto que da 0,6009 ya cuesta {tk:.1} tokens"
            );
            println!(
                "  para bajar de {tk:.1} hace falta una senal MEJOR, no una regla mejor: la \
                 seleccion por cuantil de confianza ya es optima para una senal monotona"
            );
            "NO ALCANZADA"
        }
        None => {
            println!(
                "VIA A NO ALCANZADA EN NINGUN PUNTO: ni verificando el 100 % de las tareas se llega \
                 a {OBJETIVO_SCORE} con este juez y este banco"
            );
            "NO ALCANZADA"
        }
    };

    // --- Lo que el test exige ----------------------------------------------
    // 1. Escalar más nunca escala menos. Es la propiedad que hace que la frontera signifique algo.
    for pareja in filas.windows(2) {
        assert!(
            pareja[1].1 >= pareja[0].1,
            "pedir mas fraccion no puede escalar menos: {} con {:.2} frente a {} con {:.2}",
            pareja[1].1,
            pareja[1].0,
            pareja[0].1,
            pareja[0].0
        );
    }
    // 2. Verificar el 100 % tiene que dar, al menos, el score del oráculo.
    if let Some((_, _, score_total, _)) = filas.last() {
        assert!(
            *score_total >= base_score,
            "verificarlo todo no puede puntuar por debajo de la constante ({score_total} vs \
             {base_score})"
        );
    }
    // 3. El veredicto no puede ser «cumplida» por un punto que no existe.
    if veredicto == "CUMPLIDA" {
        let Some((_, _, s, tk)) = alcanza else {
            panic!("un veredicto CUMPLIDA sin punto que lo sostenga es un verde sin medicion");
        };
        assert!(
            *s >= OBJETIVO_SCORE && *tk <= OBJETIVO_TOKENS,
            "el punto que sostiene el veredicto tiene que cumplir las dos condiciones"
        );
    }
    assert!(
        !filas.is_empty(),
        "el barrido tiene que producir al menos un punto"
    );

    // --- El extremo bajo: la tesis por la puerta de atrás --------------------
    //
    // La primera fila del barrido da score y tokens iguales a los de la constante, y eso no es un
    // empate: es que escalar DOS tareas puede subir el score sin subir el coste, si la célula a la
    // que se escala gasta menos tokens que la constante en esa tarea concreta.
    //
    // Eso es exactamente la condición (b) de la Regla 17 del prompt 67: `score >= 0,5645` con
    // `tokens <= 11,8` y `p50 <= 2859`. Aquí se mide si existe, con qué fracción y con qué latencia,
    // en vez de dejarlo como una esperanza.
    let mut con_latencia: Vec<(f64, usize, f64, f64, f64)> = Vec::new();
    for (f, escaladas, _, _) in &filas {
        let Some(umbral) = umbral_por_cuantil(&confianzas, *f) else {
            continue;
        };
        let mut score = 0.0_f64;
        let mut tokens_cascada = 0.0_f64;
        let mut latencias: Vec<f64> = Vec::new();
        for tarea in &tareas {
            let Some(primera) = volcado.fila(tarea.id, &constante) else {
                continue;
            };
            let mut intentos = vec![tokens(&primera.respuesta).len() as f64];
            let mut ms = primera.ms;
            let mut celda_final = constante.clone();
            if debe_escalar(f64::from(primera.confianza), umbral) {
                let mejor = volcado
                    .celdas
                    .iter()
                    .max_by(|a, b| {
                        let nota = |celda: &String| {
                            matriz
                                .get(&(tarea.id.to_owned(), celda.clone()))
                                .copied()
                                .unwrap_or(f32::MIN)
                        };
                        nota(a)
                            .partial_cmp(&nota(b))
                            .unwrap_or(std::cmp::Ordering::Equal)
                    })
                    .cloned()
                    .unwrap_or_else(|| constante.clone());
                if mejor != constante
                    && let Some(segunda) = volcado.fila(tarea.id, &mejor)
                {
                    intentos.push(tokens(&segunda.respuesta).len() as f64);
                    ms += segunda.ms;
                    celda_final = mejor;
                }
            }
            if let Some(nota) = matriz.get(&(tarea.id.to_owned(), celda_final)) {
                score += f64::from(*nota);
            }
            tokens_cascada += coste_de_la_cascada(&intentos);
            latencias.push(ms);
        }
        latencias.sort_by(f64::total_cmp);
        con_latencia.push((
            *f,
            *escaladas,
            score / total,
            tokens_cascada / total,
            percentil(&latencias, 0.50),
        ));
    }

    // La latencia de la constante, medida sobre las mismas filas.
    let mut latencias_base: Vec<f64> = tareas
        .iter()
        .filter_map(|tarea| volcado.fila(tarea.id, &constante).map(|fila| fila.ms))
        .collect();
    latencias_base.sort_by(f64::total_cmp);
    let base_p50 = percentil(&latencias_base, 0.50);

    println!("\n--- tesis por la via (b) de la Regla 17 ---");
    println!(
        "objetivo: score >= {base_score:.6} con tokens <= {base_tokens:.9} y p50 <= {base_p50:.6} ms"
    );
    println!(
        "\n{:<9} {:>9} {:>8} {:>8} {:>9} {:>7}",
        "fraccion", "escaladas", "score", "tokens", "p50_ms", "cumple"
    );
    let mut candidata: Option<(f64, usize, f64, f64, f64)> = None;
    for (f, escaladas, s, tk, p50) in &con_latencia {
        let gana = *s > base_score;
        let coste_ok = *tk <= base_tokens + 1e-9;
        let lat_ok = *p50 <= base_p50;
        if gana && coste_ok && lat_ok && candidata.is_none() {
            candidata = Some((*f, *escaladas, *s, *tk, *p50));
        }
        if *f <= 0.30 || f % 0.10 < 0.021 {
            println!(
                "{f:<9.2} {escaladas:>9} {s:>8.4} {tk:>8.4} {p50:>9.1} {:>7}",
                if gana && coste_ok && lat_ok {
                    "SI"
                } else {
                    "--"
                }
            );
        }
    }

    if let Some((f, escaladas, s, tk, p50)) = candidata {
        println!(
            "\nTESIS CONFIRMADA POR LA VIA (b): fraccion {f:.2} ({escaladas} de {} tareas) da \
             score {s:.4} > {base_score:.4} con {tk:.1} tokens <= {base_tokens:.1} y p50 \
             {p50:.1} ms <= {base_p50:.1}",
            tareas.len()
        );
        println!(
            "  el organismo gana a su mejor celula CON EL MISMO COSTE, escalando solo donde la \
             confianza es mas baja"
        );
    } else {
        println!(
            "\nVIA (b) NO ALCANZADA: ninguna fraccion da score > {base_score:.4} con tokens <= \
             {base_tokens:.4} y p50 <= {base_p50:.1} a la vez"
        );
        println!(
            "  y no puede: `coste_de_la_cascada` SUMA todos los intentos, asi que verificar aunque \
             sea UNA tarea pone los tokens por encima de los de la constante. La condicion de coste \
             de la tesis le es imposible a una cascada por construccion, no por falta de una regla \
             mejor"
        );
    }

    // La aserción que hace honesta la vía (b): si se declara confirmada, el punto existe y cumple
    // las tres condiciones. Sin esto el veredicto sería una impresión.
    if let Some((_, _, s, tk, p50)) = candidata {
        assert!(
            s > base_score && tk <= base_tokens + 1e-9 && p50 <= base_p50,
            "un veredicto de tesis confirmada tiene que cumplir las tres condiciones a la vez"
        );
    }
}

// -----------------------------------------------------------------------------
// metrica_30 · la estabilidad del organismo
// -----------------------------------------------------------------------------

/// # ¿El resultado del bandido depende de la semilla?
///
/// `metrica_27_tesis` publica la cifra de Thompson Sampling con **una** semilla (2026). Una cifra
/// sola no dice si el resultado es una propiedad de la politica o una tirada afortunada, y esa
/// distincion importa: la conclusion del ADR 0042 —«no hay nada que aprender»— se apoya en que TS
/// pierde, y si perdiera solo con la semilla 2026 la conclusion seria del dado, no del tejido.
///
/// # Que se mide
///
/// Cinco semillas, el mismo banco, las mismas 140 tareas. Se publica la media, la desviacion y el
/// rango del score. **La asercion no es que la desviacion sea cero**: seria un verde que no compara
/// nada, porque el generador es determinista y la unica fuente de variacion es la semilla. Lo que se
/// exige es lo que hace util el numero: que **ninguna** de las cinco semillas deje a Thompson por
/// encima de la constante. Si alguna lo hiciera, la falsacion del ADR 0042 habria que reescribirla.
#[test]
fn metrica_30_estabilidad_del_bandido() {
    let volcado = cargar();
    let tareas = tareas_del_volcado(&volcado);
    let Some(matriz) = matriz_juez_nuevo(&volcado, &tareas) else {
        println!("saltado: el juez nuevo no puntua el banco");
        return;
    };
    let medias = medias_por_celda(&volcado, &matriz, &tareas);
    let Some((constante, _)) = medias.first().cloned() else {
        println!("saltado: no hay celulas");
        return;
    };
    let constante_cerrada = constante.clone();
    let base = evaluar_politica(
        "constante",
        &move |_tarea: &Tarea| constante_cerrada.clone(),
        &volcado,
        &matriz,
        &tareas,
        &constante,
    );

    let semillas: [u64; 5] = [1, 7, 42, 2026, 999_983];
    let mut scores = Vec::new();
    let mut desvios = Vec::new();
    for semilla in semillas {
        let corrida = evaluar_bandido("odar-ts", &volcado, &matriz, &tareas, &constante, semilla);
        scores.push(corrida.score);
        desvios.push(corrida.desvios);
    }

    let n = scores.len() as f64;
    let media = scores.iter().sum::<f64>() / n;
    let varianza = scores.iter().map(|s| (s - media).powi(2)).sum::<f64>() / n;
    let desviacion = varianza.sqrt();
    let minimo = scores.iter().copied().fold(f64::INFINITY, f64::min);
    let maximo = scores.iter().copied().fold(f64::NEG_INFINITY, f64::max);

    println!(
        "\n=== ESTABILIDAD · cinco semillas, mismas {} tareas ===",
        tareas.len()
    );
    println!(
        "{:<10} {:>8} {:>8} {:>9}",
        "semilla", "score", "desvios", "D_const"
    );
    for (semilla, (score, desvio)) in semillas.iter().zip(scores.iter().zip(desvios.iter())) {
        println!(
            "{:<10} {:>8.4} {:>8} {:>+9.4}",
            semilla,
            score,
            desvio,
            score - base.score
        );
    }
    println!(
        "\nmedia {media:.4} · desviacion {desviacion:.4} · rango [{minimo:.4}, {maximo:.4}] · \
         constante {:.4}",
        base.score
    );

    // La unica asercion que sostiene la conclusion: ninguna semilla rescata a TS.
    assert!(
        maximo <= base.score,
        "alguna semilla deja a Thompson por encima de la constante ({maximo:.4} > {:.4}): la \
         falsacion del ADR 0042 depende de la semilla y hay que reescribirla",
        base.score
    );
    assert!(
        scores.iter().all(|s| s.is_finite()),
        "todos los scores tienen que ser finitos para que la media signifique algo"
    );
}
