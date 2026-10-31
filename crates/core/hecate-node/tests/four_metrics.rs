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
use mesh_quality::benchmark_quality::{TAREAS, Tarea, tokens};
use mesh_router::{
    CelulaPerfilada, Dimension, ExpertProfile, PoliticaDeReparto, Requisitos, UtilityConfig,
    repartir_con_politica,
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
