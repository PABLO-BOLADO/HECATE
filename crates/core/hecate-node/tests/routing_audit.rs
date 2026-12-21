//! Auditoría del reparto: por qué `utility_matching` elige peor que el azar.
//!
//! # Qué se audita, y por qué se audita antes de tocar código
//!
//! `docs/benchmarks/specialization.md` mide que la política de utilidad acierta la mejor célula de
//! cada tarea en el **15,0 %** de los casos con mejor clara, cuando el azar acertaría el 16,7 % y
//! usar siempre la misma célula acertaría el **37,5 %**. Eso es un hecho medido; **la causa no**.
//!
//! Hay tres causas posibles y llevan a correcciones opuestas:
//!
//! | Hipótesis | Si es la causa… | Corrección |
//! | --- | --- | --- |
//! | **A** · perfiles ruidosos | la calidad estimada no se parece a la real | perfiles con intervalo, o medirlos por tarea |
//! | **B** · requisitos mal predichos | la política pregunta por la dimensión equivocada | clasificador de requisitos |
//! | **C** · juez con varianza alta | no hay mejor célula que elegir | **cambiar el juez**, no el router |
//!
//! Implementar la corrección antes de saber cuál es la causa sería escribir código sobre una
//! suposición. Este fichero sólo mide; no corrige nada.
//!
//! # Datos
//!
//! `examples/emergence-raw-v2.json`: 840 respuestas reales de `llama-server`, 140 tareas × 6 células.
//! Y `examples/expert-profiles-v3.json`: los cuatro valores de perfil por célula que **consume** el
//! reparto. Ambas cosas son ciertas y ya están medidas; lo que se audita es si la segunda predice la
//! primera.

use std::collections::{BTreeMap, BTreeSet};
use std::path::PathBuf;

use mesh_quality::benchmark_quality::{Categoria, TAREAS, Tarea, tokens};
use mesh_router::expert_profile::CelulaPerfilada;
use mesh_router::{Dimension, ExpertProfile, Requisitos, UtilityConfig, utility_matching};

/// La categoría del banco que corresponde a cada dimensión del perfil.
///
/// Siete categorías y cuatro dimensiones: `matematicas`, `conocimiento` y `creatividad` no tienen
/// dimensión propia y caen en razonamiento, que es lo que el propio `Requisitos::estimar` supone
/// cuando no encuentra pistas. Se declara aquí para que el mapeo sea visible y no una coincidencia.
fn dimension_de(categoria: Categoria) -> Dimension {
    match categoria {
        Categoria::Codigo | Categoria::UsoHerramientas => {
            if categoria == Categoria::Codigo {
                Dimension::Codigo
            } else {
                Dimension::UsoHerramientas
            }
        }
        Categoria::Depuracion => Dimension::Depuracion,
        Categoria::Matematicas
        | Categoria::Conocimiento
        | Categoria::Creatividad
        | Categoria::Razonamiento => Dimension::Razonamiento,
    }
}

struct Fila {
    respuesta: String,
    ms: f64,
}

struct Volcado {
    celdas: Vec<String>,
    filas: BTreeMap<(String, String), Fila>,
}

fn ruta_volcado() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../../examples/emergence-raw-v2.json")
}

fn ruta_perfiles() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../../examples/expert-profiles-v3.json")
}

/// Carga el volcado de respuestas. Si falta o no cubre el banco, el test **falla** (saneamiento
/// 2026-12: antes devolvía `None` y `auditoria_del_reparto` se saltaba en silencio).
fn cargar() -> Volcado {
    let ruta = ruta_volcado();
    assert!(
        ruta.is_file(),
        "falta {}: generalo con `python scripts/measure-emergence.py --json examples/emergence-raw-v2.json`",
        ruta.display()
    );
    let datos: serde_json::Value =
        serde_json::from_str(&std::fs::read_to_string(&ruta).expect("legible")).expect("JSON");
    let celdas: Vec<String> = datos["celdas"]
        .as_array()
        .expect("celdas")
        .iter()
        .map(|celda| celda["id"].as_str().expect("id").to_owned())
        .collect();
    assert!(
        celdas.len() >= 2,
        "el volcado trae {} celdas y la auditoria compara al menos dos",
        celdas.len()
    );
    let mut filas = BTreeMap::new();
    for fila in datos["filas"].as_array().expect("filas") {
        filas.insert(
            (
                fila["tarea"].as_str().expect("tarea").to_owned(),
                fila["celda"].as_str().expect("celda").to_owned(),
            ),
            Fila {
                respuesta: fila["respuesta"].as_str().unwrap_or("").to_owned(),
                ms: fila["ms"].as_f64().unwrap_or(0.0),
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

/// Contención de las palabras clave de la tarea, en `0..=1`. El juez de todas las mediciones.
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

fn tareas_del_volcado(volcado: &Volcado) -> Vec<&'static Tarea> {
    let tareas: Vec<&'static Tarea> = TAREAS
        .iter()
        .filter(|tarea| {
            volcado
                .filas
                .contains_key(&(tarea.id.to_owned(), volcado.celdas[0].clone()))
        })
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

/// Los perfiles tal y como los consume el reparto, más las células ya perfiladas.
fn perfiles() -> (BTreeMap<String, ExpertProfile>, Vec<CelulaPerfilada>) {
    let datos: serde_json::Value =
        serde_json::from_str(&std::fs::read_to_string(ruta_perfiles()).expect("perfiles legibles"))
            .expect("JSON");
    let mut mapa = BTreeMap::new();
    for (nombre, entrada) in datos["perfiles"].as_object().expect("perfiles") {
        let mut perfil = ExpertProfile::default();
        for dimension in Dimension::TODAS {
            if let Some(valor) = entrada["dimensiones"][dimension.nombre()].as_f64() {
                perfil.dimensiones.insert(dimension, valor as f32);
            }
        }
        // La latencia no participa en este audit: aquí se juzga la **calidad**, no el coste.
        perfil.latencia_p50_ms = 1.0;
        mapa.insert(nombre.clone(), perfil);
    }
    let celulas = mapa
        .iter()
        .map(|(nombre, perfil)| {
            CelulaPerfilada::nueva(nombre.clone(), nombre.clone(), perfil.clone())
        })
        .collect();
    (mapa, celulas)
}

/// Correlación de Pearson, devuelta como `None` si alguna serie es constante.
fn pearson(x: &[f64], y: &[f64]) -> Option<f64> {
    if x.len() < 2 || x.len() != y.len() {
        return None;
    }
    #[allow(clippy::cast_precision_loss)]
    let n = x.len() as f64;
    let media_x = x.iter().sum::<f64>() / n;
    let media_y = y.iter().sum::<f64>() / n;
    let mut covarianza = 0.0;
    let mut varianza_x = 0.0;
    let mut varianza_y = 0.0;
    for (a, b) in x.iter().zip(y) {
        covarianza += (a - media_x) * (b - media_y);
        varianza_x += (a - media_x).powi(2);
        varianza_y += (b - media_y).powi(2);
    }
    if varianza_x <= f64::EPSILON || varianza_y <= f64::EPSILON {
        return None;
    }
    Some(covarianza / (varianza_x.sqrt() * varianza_y.sqrt()))
}

/// Las células con la **latencia medida**, que es lo que consume el reparto de verdad.
fn celulas_con_latencia_real(
    volcado: &Volcado,
    tareas: &[&'static Tarea],
    perfiles: &BTreeMap<String, ExpertProfile>,
) -> Vec<CelulaPerfilada> {
    volcado
        .celdas
        .iter()
        .map(|celda| {
            let mut perfil = perfiles.get(celda).cloned().unwrap_or_default();
            let mut latencias: Vec<f64> = tareas
                .iter()
                .filter_map(|tarea| volcado.filas.get(&(tarea.id.to_owned(), celda.clone())))
                .filter_map(|_| None::<f64>)
                .collect();
            latencias.clear();
            perfil.latencia_p50_ms = latencia_mediana(volcado, tareas, celda);
            CelulaPerfilada::nueva(celda.clone(), celda.clone(), perfil)
        })
        .collect()
}

/// Mediana de los `ms` de una célula sobre las tareas, tomada del volcado.
fn latencia_mediana(volcado: &Volcado, tareas: &[&'static Tarea], celda: &str) -> f64 {
    let mut valores: Vec<f64> = tareas
        .iter()
        .filter_map(|tarea| volcado.filas.get(&(tarea.id.to_owned(), celda.to_owned())))
        .map(|fila| fila.ms)
        .collect();
    if valores.is_empty() {
        return 1.0;
    }
    valores.sort_by(f64::total_cmp);
    let medio = valores.len() / 2;
    if valores.len().is_multiple_of(2) {
        f64::midpoint(valores[medio - 1], valores[medio])
    } else {
        valores[medio]
    }
}

#[test]
fn auditoria_del_reparto() {
    let volcado = cargar();
    let tareas = tareas_del_volcado(&volcado);
    let (perfiles, celulas) = perfiles();

    // La matriz de puntuaciones reales, que es la verdad contra la que se audita.
    let mut real: BTreeMap<(String, String), f32> = BTreeMap::new();
    for tarea in &tareas {
        for celda in &volcado.celdas {
            if let Some(fila) = volcado.filas.get(&(tarea.id.to_owned(), celda.clone())) {
                real.insert(
                    (tarea.id.to_owned(), celda.clone()),
                    puntuacion(tarea, &fila.respuesta),
                );
            }
        }
    }

    println!(
        "\n=== AUDITORÍA DEL REPARTO ({} tareas, {} células) ===",
        tareas.len(),
        volcado.celdas.len()
    );

    // ---------------------------------------------------------------------
    // HIPÓTESIS A · ¿el perfil predice el rendimiento real?
    // ---------------------------------------------------------------------
    //
    // Se mide por dimensión, y de dos formas que responden a preguntas distintas:
    //
    // * **A1, correlación por tarea**: para las tareas de la dimensión `d`, ¿la célula con más
    //   `perfil[d]` saca más nota? Se calcula por tarea y se promedian las correlaciones.
    // * **A2, acierto de orden**: de las tareas de `d` donde hay mejor clara, ¿cuántas veces la
    //   célula de mayor `perfil[d]` **es** la mejor? Es la métrica que el reparto necesitaría.
    println!("\n--- HIPÓTESIS A · ¿el perfil predice el rendimiento real? ---");
    println!(
        "{:<16} {:>5} {:>12} {:>12} {:>10}",
        "dimensión", "tareas", "A1 corr", "A2 acierto", "azar"
    );
    let mut a1_todas = Vec::new();
    let mut a2_aciertos = 0_usize;
    let mut a2_total = 0_usize;
    for dimension in Dimension::TODAS {
        let del_grupo: Vec<&&Tarea> = tareas
            .iter()
            .filter(|tarea| dimension_de(tarea.categoria) == dimension)
            .collect();
        if del_grupo.is_empty() {
            continue;
        }
        let mut correlaciones = Vec::new();
        let mut acierta = 0_usize;
        let mut con_clara = 0_usize;
        for tarea in &del_grupo {
            let mut por_perfil: Vec<(String, f64)> = Vec::new();
            let mut por_real: Vec<(String, f64)> = Vec::new();
            for celda in &volcado.celdas {
                let clave = (tarea.id.to_owned(), celda.clone());
                let (Some(nota), Some(perfil)) = (
                    real.get(&clave),
                    perfiles.get(celda).and_then(|p| p.dimension(dimension)),
                ) else {
                    continue;
                };
                por_perfil.push((celda.clone(), f64::from(perfil)));
                por_real.push((celda.clone(), f64::from(*nota)));
            }
            if por_perfil.len() < 2 {
                continue;
            }
            let valores_perfil: Vec<f64> = por_perfil.iter().map(|(_, v)| *v).collect();
            let valores_real: Vec<f64> = por_real.iter().map(|(_, v)| *v).collect();
            if let Some(r) = pearson(&valores_perfil, &valores_real) {
                correlaciones.push(r);
                a1_todas.push(r);
            }
            // A2: ¿la de mayor perfil es la mejor de verdad?
            let mut orden_real = por_real.clone();
            orden_real.sort_by(|a, b| b.1.partial_cmp(&a.1).unwrap_or(std::cmp::Ordering::Equal));
            let mejor = orden_real[0].clone();
            let segundo = orden_real.get(1).cloned().unwrap_or((String::new(), 0.0));
            if mejor.1 - segundo.1 < 0.1 {
                continue; // sin mejor clara, no hay nada que acertar
            }
            con_clara += 1;
            let elegida_por_perfil = por_perfil
                .iter()
                .max_by(|a, b| a.1.partial_cmp(&b.1).unwrap_or(std::cmp::Ordering::Equal))
                .map(|(nombre, _)| nombre.clone())
                .unwrap_or_default();
            if elegida_por_perfil == mejor.0 {
                acierta += 1;
            }
        }
        let corr_media = if correlaciones.is_empty() {
            0.0
        } else {
            correlaciones.iter().sum::<f64>() / correlaciones.len() as f64
        };
        let porcentaje = if con_clara == 0 {
            0.0
        } else {
            100.0 * acierta as f64 / con_clara as f64
        };
        a2_aciertos += acierta;
        a2_total += con_clara;
        println!(
            "{:<16} {:>5} {corr_media:>12.3} {porcentaje:>11.1}% {:>9.1}%",
            dimension.nombre(),
            del_grupo.len(),
            100.0 / volcado.celdas.len() as f64
        );
    }
    let a1 = if a1_todas.is_empty() {
        0.0
    } else {
        a1_todas.iter().sum::<f64>() / a1_todas.len() as f64
    };
    let a2 = if a2_total == 0 {
        0.0
    } else {
        100.0 * a2_aciertos as f64 / a2_total as f64
    };
    println!(
        "\nA1 media: {a1:.3} (correlación perfil-real por tarea)   A2 global: {a2:.1}% \
         ({a2_aciertos} de {a2_total} con mejor clara)"
    );

    // ---------------------------------------------------------------------
    // HIPÓTESIS B · ¿`Requisitos::estimar` acierta la dimensión de la tarea?
    // ---------------------------------------------------------------------
    //
    // Se compara contra la categoría real del banco, que es la etiqueta humana. Se miden dos cosas
    // porque fallan en direcciones opuestas:
    //
    // * **B1, cobertura**: ¿la dimensión correcta **está** entre las exigidas? Si falta, la política
    //   no puede puntuar por ella y la decisión se toma a ciegas.
    // * **B2, exactitud**: ¿es la **única** exigida? Con cuatro dimensiones a 0,40 a la vez, la
    //   calidad ponderada es una media de cuatro números y el reparto pierde resolución.
    println!("\n--- HIPÓTESIS B · ¿`Requisitos::estimar` acierta la dimensión de la tarea? ---");
    println!(
        "{:<16} {:>5} {:>12} {:>12} {:>12}",
        "dimensión", "tareas", "B1 cubre", "B2 exacta", "medio exigidas"
    );
    let mut b1_aciertos = 0_usize;
    let mut b2_aciertos = 0_usize;
    let mut exigidas_total = 0_usize;
    for dimension in Dimension::TODAS {
        let del_grupo: Vec<&&Tarea> = tareas
            .iter()
            .filter(|tarea| dimension_de(tarea.categoria) == dimension)
            .collect();
        if del_grupo.is_empty() {
            continue;
        }
        let mut cubre = 0_usize;
        let mut exacta = 0_usize;
        let mut suma_exigidas = 0_usize;
        for tarea in &del_grupo {
            let requisitos = Requisitos::estimar(tarea.prompt);
            let exigidas: Vec<Dimension> = Dimension::TODAS
                .iter()
                .copied()
                .filter(|d| requisitos.minimos.contains_key(d))
                .collect();
            suma_exigidas += exigidas.len();
            if exigidas.contains(&dimension) {
                cubre += 1;
            }
            if exigidas.len() == 1 && exigidas[0] == dimension {
                exacta += 1;
            }
        }
        b1_aciertos += cubre;
        b2_aciertos += exacta;
        exigidas_total += suma_exigidas;
        #[allow(clippy::cast_precision_loss)]
        let n = del_grupo.len() as f64;
        #[allow(clippy::cast_precision_loss)]
        let suma = suma_exigidas as f64;
        println!(
            "{:<16} {:>5} {:>11.1}% {:>11.1}% {:>12.2}",
            dimension.nombre(),
            del_grupo.len(),
            100.0 * cubre as f64 / n,
            100.0 * exacta as f64 / n,
            suma / n
        );
    }
    #[allow(clippy::cast_precision_loss)]
    let total = tareas.len() as f64;
    let b1 = 100.0 * b1_aciertos as f64 / total;
    let b2 = 100.0 * b2_aciertos as f64 / total;
    #[allow(clippy::cast_precision_loss)]
    let medio = exigidas_total as f64 / total;
    println!(
        "\nB1 cobertura: {b1:.1}%   B2 exactitud: {b2:.1}%   dimensión media exigidas: {medio:.2} \
         de 4"
    );

    // ---------------------------------------------------------------------
    // HIPÓTESIS C · ¿el juez distingue entre células dentro de una tarea?
    // ---------------------------------------------------------------------
    //
    // Si la diferencia entre la mejor y la peor célula de una tarea es del orden del ruido del juez,
    // entonces **no hay mejor célula que elegir** y ninguna política puede acertar. El ruido del
    // juez por contención es `1 / nº de palabras clave`: cada palabra que aparece o falta mueve la
    // nota ese escalón, y por debajo de él dos respuestas son indistinguibles.
    println!("\n--- HIPÓTESIS C · ¿el juez distingue entre células? ---");
    let mut deltas = Vec::new();
    let mut ruido_medio = 0.0_f64;
    let mut indistinguibles = 0_usize;
    let mut con_mejor_clara = 0_usize;
    for tarea in &tareas {
        let mut valores: Vec<f32> = volcado
            .celdas
            .iter()
            .filter_map(|celda| real.get(&(tarea.id.to_owned(), celda.clone())).copied())
            .collect();
        if valores.len() < 2 {
            continue;
        }
        valores.sort_by(|a, b| b.partial_cmp(a).unwrap_or(std::cmp::Ordering::Equal));
        let delta = f64::from(valores[0] - valores[valores.len() - 1]);
        deltas.push(delta);
        #[allow(clippy::cast_precision_loss)]
        let ruido = if tarea.keywords.is_empty() {
            1.0
        } else {
            1.0 / tarea.keywords.len() as f64
        };
        ruido_medio += ruido;
        if delta <= ruido {
            indistinguibles += 1;
        }
        if delta >= 0.1 {
            con_mejor_clara += 1;
        }
    }
    let n = deltas.len().max(1);
    let delta_medio = deltas.iter().sum::<f64>() / n as f64;
    let mut ordenados = deltas.clone();
    ordenados.sort_by(f64::total_cmp);
    let delta_mediana = ordenados.get(ordenados.len() / 2).copied().unwrap_or(0.0);
    println!(
        "delta máx-mín por tarea: media {delta_medio:.3}, mediana {delta_mediana:.3}, \
         ruido del juez (1/keywords) medio {:.3}",
        ruido_medio / n as f64
    );
    println!(
        "tareas donde el delta NO supera el ruido del juez: {indistinguibles} de {n} ({:.1}%)",
        100.0 * indistinguibles as f64 / n as f64
    );
    println!(
        "tareas con mejor clara (delta ≥ 0,1): {con_mejor_clara} de {n} ({:.1}%)",
        100.0 * con_mejor_clara as f64 / n as f64
    );

    // ---------------------------------------------------------------------
    // El efecto real sobre `utility_matching`
    // ---------------------------------------------------------------------
    //
    // Una cosa es que el perfil prediga, y otra que la **política** lo aproveche. Aquí se mide
    // cuántas decisiones distintas toma la política sobre 140 tareas: si son cuatro, el reparto no
    // está mirando la tarea.
    println!("\n--- EFECTO SOBRE LA POLÍTICA ---");
    let mut elecciones: BTreeMap<String, usize> = BTreeMap::new();
    for tarea in &tareas {
        let requisitos = Requisitos::estimar(tarea.prompt);
        let elegida = utility_matching(&requisitos, &celulas, &UtilityConfig::POR_OMISION)
            .map_or_else(
                || "ninguna".to_owned(),
                |reparto| reparto.elegida.experto_id,
            );
        *elecciones.entry(elegida).or_insert(0) += 1;
    }
    println!(
        "elecciones distintas sobre {} tareas: {}",
        tareas.len(),
        elecciones.len()
    );
    for (celda, cuantas) in &elecciones {
        println!("  {celda:<22} {cuantas:>4} tareas");
    }

    // ---------------------------------------------------------------------
    // El TECHO: ¿cuánto se ganaría corrigiendo sólo los requisitos?
    // ---------------------------------------------------------------------
    //
    // Arreglar la hipótesis B es posible; arreglar la A no está en la mano del reparto, porque el
    // perfil son cuatro constantes por célula. Esta medición separa las dos:
    //
    // * **oráculo de requisitos**: se le da a la política la dimensión **real** de la tarea. Si con
    //   eso no llega al 70 %, corregir el vocabulario no basta y hay que decirlo antes de hacerlo.
    // * **oráculo de perfil**: además se elige por `perfil[dimensión real]` directamente, sin coste.
    //   Es el techo absoluto que permite un perfil de cuatro números.
    println!("\n--- EL TECHO · qué se gana corrigiendo los requisitos ---");
    let mut con_mejor_clara = 0_usize;
    let mut acierta_politica_real = 0_usize;
    let mut acierta_perfil_real = 0_usize;
    for tarea in &tareas {
        let mut orden: Vec<(String, f32)> = volcado
            .celdas
            .iter()
            .filter_map(|celda| {
                real.get(&(tarea.id.to_owned(), celda.clone()))
                    .map(|nota| (celda.clone(), *nota))
            })
            .collect();
        orden.sort_by(|a, b| b.1.partial_cmp(&a.1).unwrap_or(std::cmp::Ordering::Equal));
        let mejor = orden[0].clone();
        let Some(segundo) = orden.get(1).cloned() else {
            continue;
        };
        if mejor.1 - segundo.1 < 0.1 {
            continue; // la misma definición de «mejor clara» que la métrica 4
        }
        con_mejor_clara += 1;

        let dimension_real = dimension_de(tarea.categoria);
        let requisitos_reales = Requisitos::nuevos(&[(dimension_real, 0.40)]);
        if utility_matching(&requisitos_reales, &celulas, &UtilityConfig::POR_OMISION)
            .is_some_and(|reparto| reparto.elegida.experto_id == mejor.0)
        {
            acierta_politica_real += 1;
        }
        let por_perfil = volcado
            .celdas
            .iter()
            .filter_map(|celda| {
                perfiles
                    .get(celda)
                    .and_then(|p| p.dimension(dimension_real))
                    .map(|valor| (celda.clone(), valor))
            })
            .max_by(|a, b| a.1.partial_cmp(&b.1).unwrap_or(std::cmp::Ordering::Equal))
            .map(|(nombre, _)| nombre);
        if por_perfil.as_ref() == Some(&mejor.0) {
            acierta_perfil_real += 1;
        }
    }
    #[allow(clippy::cast_precision_loss)]
    let con_clara = con_mejor_clara as f64;
    let techo_politica = 100.0 * acierta_politica_real as f64 / con_clara;
    let techo_perfil = 100.0 * acierta_perfil_real as f64 / con_clara;
    println!("tareas con mejor clara: {con_mejor_clara}");
    println!(
        "con requisitos ORÁCULO, utilidad acierta: {acierta_politica_real} ({techo_politica:.1}%)"
    );
    println!(
        "eligiendo por perfil[dimensión real]:     {acierta_perfil_real} ({techo_perfil:.1}%)"
    );
    println!(
        "  -> el techo del perfil de cuatro números es {techo_perfil:.1}%, y el criterio pide 70%"
    );

    // # ¿Estorba el término de coste?
    //
    // `POR_OMISION` da un 30 % del peso al coste, y el coste normalizado contra el conjunto de cada
    // tarea puede darle la vuelta a una diferencia de calidad pequeña. Si con peso 1,0 la política
    // acierta mucho más, entonces parte del 15 % no era ignorancia del perfil sino el precio
    // empujando hacia la célula barata — y eso se arregla sin tocar los perfiles.
    println!("\n--- ¿estorba el coste? (con latencias REALES) ---");
    // La prueba anterior de esta sección usaba el tejido de la auditoría, que tiene la latencia
    // normalizada a 1,0 para todas las células. Con el coste idéntico, el término de coste no puede
    // influir **por construcción**, así que aquella medición no respondía a la pregunta. Aquí se
    // repite con las latencias medidas, que van de 1559 ms a 13225 ms.
    let celulas_reales = celulas_con_latencia_real(&volcado, &tareas, &perfiles);
    for celula in &celulas_reales {
        println!(
            "  {:<22} p50 {:.0} ms",
            celula.experto_id, celula.perfil.latencia_p50_ms
        );
    }
    for peso in [0.7_f64, 0.9, 1.0] {
        let config = UtilityConfig {
            quality_weight: peso,
            min_quality: 0.30,
        };
        let mut acierta = 0_usize;
        for tarea in &tareas {
            let mut orden: Vec<(String, f32)> = volcado
                .celdas
                .iter()
                .filter_map(|celda| {
                    real.get(&(tarea.id.to_owned(), celda.clone()))
                        .map(|nota| (celda.clone(), *nota))
                })
                .collect();
            orden.sort_by(|a, b| b.1.partial_cmp(&a.1).unwrap_or(std::cmp::Ordering::Equal));
            let mejor = orden[0].clone();
            let Some(segundo) = orden.get(1).cloned() else {
                continue;
            };
            if mejor.1 - segundo.1 < 0.1 {
                continue;
            }
            let requisitos = Requisitos::nuevos(&[(dimension_de(tarea.categoria), 0.40)]);
            if utility_matching(&requisitos, &celulas_reales, &config)
                .is_some_and(|reparto| reparto.elegida.experto_id == mejor.0)
            {
                acierta += 1;
            }
        }
        println!(
            "  peso de calidad {peso:.1}: {acierta} de {con_mejor_clara} ({:.1}%)",
            100.0 * acierta as f64 / con_clara
        );
    }

    println!("\n--- VEREDICTO DE LA AUDITORÍA ---");
    println!("  A · correlación perfil-real {a1:.3}, acierto de orden {a2:.1}%");
    println!("  B · cobertura {b1:.1}%, exactitud {b2:.1}%, {medio:.2} dimensiones por tarea");
    println!(
        "  C · {:.1}% de tareas indistinguibles para el juez, {:.1}% con mejor clara",
        100.0 * indistinguibles as f64 / n as f64,
        100.0 * con_mejor_clara as f64 / n as f64
    );

    // Invariantes de la auditoria (saneamiento 2026-12): el test tiene que poder fallar.
    assert_eq!(
        real.len(),
        tareas.len() * volcado.celdas.len(),
        "la matriz real tiene {} celdas y el volcado debia llenar {}",
        real.len(),
        tareas.len() * volcado.celdas.len()
    );
    assert!(
        indistinguibles <= n && con_mejor_clara <= n,
        "conteos fuera del banco: {indistinguibles} y {con_mejor_clara} de {n}"
    );
}
