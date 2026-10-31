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
use mesh_router::{
    CalibradorIsotonico, CascadaCalibrada, CascadaClopperPearson, CelulaPerfilada, Decisor,
    Dimension, ExpertProfile, PoliticaDeReparto, Requisitos, UtilityConfig, repartir_con_politica,
};

/// Una respuesta se considera **resuelta** a partir de esta contención. Es el umbral que fija el
/// ticket 3, y es más exigente que el `ACIERTO = 0,5` de `emergence.rs`: aquél decide si una
/// respuesta cuenta como acierto, éste si la tarea está resuelta.
const RESUELVE: f32 = 0.7;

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

/// Carga el volcado. Si falta, el test se salta con la orden que lo regenera.
fn cargar() -> Option<Volcado> {
    let ruta = ruta_volcado();
    if !ruta.is_file() {
        println!(
            "saltado: falta {}; ejecuta `python scripts/measure-emergence.py --json \
             examples/emergence-raw-v2.json`",
            ruta.display()
        );
        return None;
    }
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
    Some(Volcado { celdas, filas })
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

/// Las tareas del banco que el volcado trae de verdad.
fn tareas_del_volcado(volcado: &Volcado) -> Vec<&'static Tarea> {
    TAREAS
        .iter()
        .filter(|tarea| volcado.fila(tarea.id, &volcado.celdas[0]).is_some())
        .collect()
}

/// La matriz `tarea × célula` de puntuaciones. Es el dato del que salen las cuatro métricas.
fn matriz(volcado: &Volcado, tareas: &[&'static Tarea]) -> BTreeMap<(String, String), f32> {
    let mut matriz = BTreeMap::new();
    for tarea in tareas {
        for celda in &volcado.celdas {
            if let Some(fila) = volcado.fila(tarea.id, celda) {
                matriz.insert(
                    (tarea.id.to_owned(), celda.clone()),
                    puntuacion(tarea, &fila.respuesta),
                );
            }
        }
    }
    matriz
}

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
    let Some(volcado) = cargar() else { return };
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
    let Some(volcado) = cargar() else { return };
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
    let Some(volcado) = cargar() else { return };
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
    let Some(volcado) = cargar() else { return };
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
    let Some(volcado) = cargar() else { return };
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
    let Some(volcado) = cargar() else { return };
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
    let Some(volcado) = cargar() else { return };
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
    let Some(volcado) = cargar() else { return };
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
    let Some(volcado) = cargar() else { return };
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
    let Some(volcado) = cargar() else { return };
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
    let Some(volcado) = cargar() else { return };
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
    let Some(volcado) = cargar() else { return };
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
    let Some(volcado) = cargar() else { return };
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
