//! Tests de la exploración controlada del reparto.
//!
//! # Qué fija cada bloque
//!
//! 1. **El decaimiento** es monótono, tiene suelo y es reproducible con la misma semilla.
//! 2. **El invariante del ticket**: con `epsilon = 0` sale siempre la misma célula; con `epsilon >
//!    0` salen al menos tres distintas entre cien decisiones.
//! 3. **Las condiciones de borde que producirían números falsos**: una sola candidata no cuenta como
//!    exploración, la barata nunca se repite como «exploración», y sin candidatas no hay reparto.

use std::collections::BTreeSet;

use super::{
    CelulaPerfilada, Dimension, ExpertProfile, Explorador, GeneradorLineal, PoliticaDeExploracion,
    Requisitos, shortfall_matching,
};

/// Célula barata y buena en razonamiento.
fn barata() -> CelulaPerfilada {
    CelulaPerfilada::nueva(
        "barata",
        "qwen2.5-0.5b",
        ExpertProfile::nuevo(0.80, 0.30, 0.40, 0.50).con_recursos(100.0, 1.0),
    )
}

/// Célula media.
fn media() -> CelulaPerfilada {
    CelulaPerfilada::nueva(
        "media",
        "qwen2.5-coder-0.5b",
        ExpertProfile::nuevo(0.70, 0.60, 0.55, 0.60).con_recursos(200.0, 1.0),
    )
}

/// Célula cara y buena en todo.
fn cara() -> CelulaPerfilada {
    CelulaPerfilada::nueva(
        "cara",
        "qwen2.5-3b",
        ExpertProfile::nuevo(0.95, 0.90, 0.90, 0.90).con_recursos(400.0, 4.0),
    )
}

/// Las tres células.
fn tejido() -> Vec<CelulaPerfilada> {
    vec![barata(), media(), cara()]
}

/// Requisitos que cumplen las tres: solo razonamiento, y bajo.
fn requisitos_faciles() -> Requisitos {
    Requisitos::nuevos(&[(Dimension::Razonamiento, 0.30)])
}

/// Requisitos que solo cumple la cara.
fn requisitos_dificiles() -> Requisitos {
    Requisitos::nuevos(&[(Dimension::Razonamiento, 0.90)])
}

#[test]
fn el_epsilon_decae_de_forma_monotona_y_nunca_baja_del_suelo() {
    let politica = PoliticaDeExploracion::POR_OMISION;
    let mut anterior = politica.epsilon_inicial();
    assert!((anterior - 0.1).abs() < 1e-12, "arranca en el 10 %");

    for decisiones in 1..=200_u64 {
        let actual = politica.epsilon_tras(decisiones);
        assert!(
            actual <= anterior,
            "el epsilon no puede subir: {actual} > {anterior} en la decision {decisiones}"
        );
        anterior = actual;
    }

    // Mil decisiones ya dejarían el epsilon sin suelo en 4e-6; con suelo sigue en el 1 %.
    assert!((politica.epsilon_tras(1_000) - 0.01).abs() < 1e-12);
    assert!((politica.epsilon_tras(u64::MAX) - 0.01).abs() < 1e-12);
}

#[test]
fn sin_exploracion_el_reparto_es_el_de_siempre() {
    let mut explorador = Explorador::nuevo(PoliticaDeExploracion::NINGUNA, 7);
    let tejido = tejido();
    let requisitos = requisitos_faciles();
    let determinista = shortfall_matching(&requisitos, &tejido, 0.05).expect("hay reparto");

    for _ in 0..100 {
        let reparto = explorador
            .repartir(&requisitos, &tejido, 0.05)
            .expect("hay reparto");
        assert_eq!(reparto.reparto.elegida, determinista.elegida);
        assert!(!reparto.exploro);
        assert!(reparto.epsilon.abs() < 1e-12);
    }
    assert_eq!(explorador.exploraciones(), 0);
    assert!(explorador.tasa_observada().abs() < 1e-12);
}

#[test]
fn con_exploracion_del_diez_por_ciento_salen_al_menos_tres_celulas_distintas() {
    // Es el invariante del ticket, y el motivo de existir del módulo: el router determinista elige la
    // misma célula siempre, y así no puede descubrir nada.
    let mut explorador = Explorador::nuevo(PoliticaDeExploracion::POR_OMISION, 20_261_031);
    let tejido = tejido();
    let requisitos = requisitos_faciles();

    let mut elegidas: BTreeSet<String> = BTreeSet::new();
    for _ in 0..100 {
        let reparto = explorador
            .repartir(&requisitos, &tejido, 0.05)
            .expect("hay reparto");
        elegidas.insert(reparto.reparto.elegida.experto_id);
    }

    assert!(
        elegidas.len() >= 3,
        "con tres candidatas y exploración tienen que salir las tres, y salieron {elegidas:?}"
    );
}

#[test]
fn la_tasa_observada_se_parece_al_epsilon_medio() {
    // No se exige igualdad exacta —es un muestreo—, sí que no esté desbocado. Con `epsilon` inicial
    // 0,1 y decaimiento rápido, la tasa de 2 000 decisiones queda muy por debajo del 10 %.
    let mut explorador = Explorador::nuevo(PoliticaDeExploracion::POR_OMISION, 99);
    let tejido = tejido();
    let requisitos = requisitos_faciles();

    for _ in 0..2_000 {
        let _ = explorador.repartir(&requisitos, &tejido, 0.05);
    }
    let tasa = explorador.tasa_observada();
    assert!(
        tasa > 0.0 && tasa < 0.10,
        "la tasa observada {tasa} tiene que ser positiva y menor que el epsilon inicial"
    );
    assert_eq!(explorador.decisiones(), 2_000);
}

#[test]
fn una_sola_candidata_no_cuenta_como_exploracion() {
    // Es la condición que produjo el número falso del ticket 11: «exploró» cuando eligió lo único que
    // había. Aquí se fija lo contrario.
    let mut explorador = Explorador::nuevo(PoliticaDeExploracion::POR_OMISION, 5);
    let tejido = vec![cara()];
    let requisitos = requisitos_faciles();

    for _ in 0..200 {
        let reparto = explorador
            .repartir(&requisitos, &tejido, 0.05)
            .expect("hay reparto");
        assert!(
            !reparto.exploro,
            "con una sola candidata no se puede explorar a ninguna parte"
        );
        assert_eq!(reparto.candidatas, 1);
        assert_eq!(reparto.reparto.elegida.experto_id, "cara");
    }
    assert_eq!(explorador.exploraciones(), 0);
}

#[test]
fn explorar_nunca_devuelve_la_mas_barata() {
    // Si la exploración pudiera devolver la misma célula que ya habría elegido, «exploró» no
    // significaría nada en el informe.
    let mut explorador = Explorador::nuevo(
        PoliticaDeExploracion {
            inicial: 1.0,
            minimo: 1.0,
            decaimiento: 1.0,
        },
        1,
    );
    let tejido = tejido();
    let requisitos = requisitos_faciles();
    let barata = shortfall_matching(&requisitos, &tejido, 0.05).expect("hay reparto");

    for _ in 0..100 {
        let reparto = explorador
            .repartir(&requisitos, &tejido, 0.05)
            .expect("hay reparto");
        assert!(reparto.exploro, "con epsilon 1 siempre explora");
        assert_ne!(
            reparto.reparto.elegida.experto_id,
            barata.elegida.experto_id
        );
    }
    assert_eq!(explorador.exploraciones(), 100);
    assert!((explorador.tasa_observada() - 1.0).abs() < 1e-12);
}

#[test]
fn sin_candidatas_no_hay_reparto_ni_se_cuenta_la_decision() {
    // El contador se incrementa **antes** de saber si hay reparto, y eso es deliberado: una decisión
    // que no pudo tomarse también es una decisión tomada, y no hacerlo así haría que el epsilon no
    // decayera en una racha de tareas imposibles.
    let mut explorador = Explorador::nuevo(PoliticaDeExploracion::POR_OMISION, 3);
    let tejido = tejido();
    // Con margen 0, el 1,00 no lo alcanza nadie: la mejor célula mide 0,95 en razonamiento. Con el
    // margen de 0,05 del resto de tests, `0,95 + 0,05 = 1,00 >= 1,00` sí cumpliría, y el test habría
    // medido lo contrario de lo que dice medir.
    let requisitos = Requisitos::nuevos(&[(Dimension::Razonamiento, 1.0)]);

    assert!(explorador.repartir(&requisitos, &tejido, 0.0).is_none());
    assert_eq!(explorador.decisiones(), 1);
    assert_eq!(explorador.exploraciones(), 0);
}

#[test]
fn el_reparto_explorado_audita_los_mismos_descartes_que_el_determinista() {
    let tejido = tejido();
    let requisitos = requisitos_dificiles();
    let determinista = shortfall_matching(&requisitos, &tejido, 0.05).expect("la cara cumple");

    let mut explorador = Explorador::nuevo(PoliticaDeExploracion::POR_OMISION, 11);
    let explorado = explorador
        .repartir(&requisitos, &tejido, 0.05)
        .expect("hay reparto");

    assert_eq!(explorado.reparto.descartes.len(), 2);
    assert_eq!(explorado.reparto.descartes, determinista.descartes);
    assert_eq!(
        explorado.reparto.elegida.experto_id,
        determinista.elegida.experto_id
    );
    assert!(!explorado.exploro, "con una candidata no hay exploración");
}

#[test]
fn la_misma_semilla_da_la_misma_secuencia() {
    // Sin esto el benchmark no sería reproducible y sus cifras no se podrían comprobar.
    let tejido = tejido();
    let requisitos = requisitos_faciles();

    let secuencia = |semilla: u64| {
        let mut explorador = Explorador::nuevo(PoliticaDeExploracion::POR_OMISION, semilla);
        (0..50)
            .map(|_| {
                explorador
                    .repartir(&requisitos, &tejido, 0.05)
                    .expect("hay reparto")
                    .reparto
                    .elegida
                    .experto_id
            })
            .collect::<Vec<String>>()
    };

    assert_eq!(secuencia(1_234), secuencia(1_234));
    assert_ne!(
        secuencia(1_234),
        secuencia(9_876),
        "dos semillas distintas tienen que dar secuencias distintas, o la semilla no sirve"
    );
}

#[test]
fn el_generador_nunca_se_queda_atascado_en_cero() {
    // Un `xorshift` con estado cero devuelve cero para siempre, y la exploración elegiría siempre el
    // primer índice. La semilla cero se sustituye.
    let mut generador = GeneradorLineal::con_semilla(0);
    let mut vistos: BTreeSet<u64> = BTreeSet::new();
    for _ in 0..50 {
        vistos.insert(generador.siguiente());
    }
    assert!(
        vistos.len() > 40,
        "el generador se repite: {} distintos",
        vistos.len()
    );
    assert!(!vistos.contains(&0), "no debe producir ceros constantes");
}

#[test]
fn el_real_del_generador_cae_en_el_intervalo_unitario() {
    let mut generador = GeneradorLineal::con_semilla(42);
    let mut minimo = 1.0_f64;
    let mut maximo = 0.0_f64;
    for _ in 0..10_000 {
        let valor = generador.siguiente_real();
        assert!((0.0..1.0).contains(&valor), "fuera de [0,1): {valor}");
        minimo = minimo.min(valor);
        maximo = maximo.max(valor);
    }
    // Sin esto, un generador que devolviera siempre 0,5 pasaría el bucle y no serviría.
    assert!(minimo < 0.01, "nunca dio un valor bajo: {minimo}");
    assert!(maximo > 0.99, "nunca dio un valor alto: {maximo}");
}

#[test]
fn el_indice_respeta_el_tope() {
    let mut generador = GeneradorLineal::con_semilla(8);
    for tope in 1..=10_usize {
        for _ in 0..100 {
            assert!(generador.indice(tope) < tope, "índice fuera de 0..{tope}");
        }
    }
    // El tope cero no debe provocar un pánico por módulo cero.
    assert_eq!(generador.indice(0), 0);
}
