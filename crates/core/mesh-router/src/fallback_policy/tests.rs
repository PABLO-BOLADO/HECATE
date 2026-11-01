//! Tests de la política con fallback.

use super::*;

fn requisitos(dimension: Dimension, minimo: f32) -> Requisitos {
    Requisitos::nuevos(&[(dimension, minimo)])
}

fn desvio_con(
    dimension: Dimension,
    alternativa: &str,
    aciertos: usize,
    fallos: usize,
) -> DesvioConocido {
    let mut desvio = DesvioConocido::nueva(dimension, alternativa);
    for _ in 0..aciertos {
        desvio.evidencia.registrar(true);
    }
    for _ in 0..fallos {
        desvio.evidencia.registrar(false);
    }
    desvio
}

#[test]
fn la_probabilidad_posterior_coincide_con_los_casos_de_libro() {
    // Beta(1,1) es uniforme: P(>0,5) = 0,5.
    assert!((Evidencia::nueva().probabilidad_de_ganar() - 0.5).abs() < 1e-6);
    // Beta(3,1): P(>0,5) = 1 - 0,5^3 = 0,875.
    let tres_a_cero = Evidencia {
        aciertos: 2,
        fallos: 0,
    };
    assert!((tres_a_cero.probabilidad_de_ganar() - 0.875).abs() < 1e-6);
    // Simetría: intercambiar aciertos y fallos da el complementario.
    let simetrico = Evidencia {
        aciertos: 0,
        fallos: 2,
    };
    assert!(
        (tres_a_cero.probabilidad_de_ganar() + simetrico.probabilidad_de_ganar() - 1.0).abs()
            < 1e-6
    );
}

#[test]
fn la_probabilidad_crece_con_la_evidencia_y_no_se_queda_en_uno() {
    let mut anterior = 0.5;
    for aciertos in 0..20 {
        let evidencia = Evidencia {
            aciertos,
            fallos: 0,
        };
        let actual = evidencia.probabilidad_de_ganar();
        assert!(
            actual >= anterior,
            "la probabilidad no puede bajar con más victorias"
        );
        assert!(
            actual < 1.0,
            "con evidencia finita la posterior no llega a 1"
        );
        anterior = actual;
    }
}

#[test]
fn una_tabla_vacia_es_exactamente_la_constante() {
    let politica = PoliticaDeRepartoConFallback::nueva("llama-3.2-3b");
    for dimension in Dimension::TODAS {
        for minimo in [0.1_f32, 0.3, 0.5, 0.9] {
            let unos = requisitos(dimension, minimo);
            assert_eq!(
                politica.elige(&unos),
                "llama-3.2-3b",
                "sin desvíos la política tiene que devolver siempre la célula por defecto"
            );
        }
    }
    assert_eq!(
        politica.cuenta_desvios(&[requisitos(Dimension::Codigo, 0.9)]),
        0
    );
}

#[test]
fn un_desvio_sin_evidencia_no_se_aplica() {
    let politica = PoliticaDeRepartoConFallback::nueva("base")
        .con_desvio(DesvioConocido::nueva(Dimension::Codigo, "coder"));
    let unos = requisitos(Dimension::Codigo, 0.9);
    assert_eq!(
        politica.elige(&unos),
        "base",
        "una alternativa sin enfrentamientos no puede desplazar a la de defecto"
    );
}

#[test]
fn hacen_falta_varias_victorias_para_desviar() {
    // Con 8 victorias y 0 derrotas: P(Beta(9,1) > 0,5) = 1 - 2^-9 = 0,998 > 0,90.
    let decidida = PoliticaDeRepartoConFallback::nueva("base").con_desvio(desvio_con(
        Dimension::Codigo,
        "coder",
        8,
        0,
    ));
    assert_eq!(decidida.elige(&requisitos(Dimension::Codigo, 0.9)), "coder");

    // Con 2 victorias y 0 derrotas: P(Beta(3,1) > 0,5) = 0,875 < 0,90.
    let timida = PoliticaDeRepartoConFallback::nueva("base").con_desvio(desvio_con(
        Dimension::Codigo,
        "coder",
        2,
        0,
    ));
    assert_eq!(
        timida.elige(&requisitos(Dimension::Codigo, 0.9)),
        "base",
        "una racha de dos no es evidencia suficiente con el umbral por omisión"
    );
}

#[test]
fn una_derrota_encarece_el_desvio_pero_no_lo_imposibilita() {
    // 11 victorias y 1 derrota: P(Beta(12,2) > 0,5) = 0,9968.
    let con_una_derrota = PoliticaDeRepartoConFallback::nueva("base").con_desvio(desvio_con(
        Dimension::Codigo,
        "coder",
        11,
        1,
    ));
    assert_eq!(
        con_una_derrota.elige(&requisitos(Dimension::Codigo, 0.9)),
        "coder"
    );
    // 5 victorias y 5 derrotas no deciden: P(Beta(6,6) > 0,5) = 0,5.
    let empatada = PoliticaDeRepartoConFallback::nueva("base").con_desvio(desvio_con(
        Dimension::Codigo,
        "coder",
        5,
        5,
    ));
    assert_eq!(
        empatada.elige(&requisitos(Dimension::Codigo, 0.9)),
        "base",
        "con la evidencia empatada la política no tiene motivo para moverse"
    );
}

#[test]
fn el_desvio_solo_aplica_a_su_dimension() {
    let politica = PoliticaDeRepartoConFallback::nueva("base").con_desvio(desvio_con(
        Dimension::Codigo,
        "coder",
        12,
        0,
    ));
    assert_eq!(politica.elige(&requisitos(Dimension::Codigo, 0.9)), "coder");
    assert_eq!(
        politica.elige(&requisitos(Dimension::Razonamiento, 0.9)),
        "base",
        "un desvío en código no puede dispararse en una tarea de razonamiento"
    );
}

#[test]
fn sin_requisitos_no_hay_desvio() {
    let politica = PoliticaDeRepartoConFallback::nueva("base").con_desvio(desvio_con(
        Dimension::Codigo,
        "coder",
        20,
        0,
    ));
    let vacios = Requisitos::nuevos(&[]);
    assert_eq!(
        PoliticaDeRepartoConFallback::dimension_dominante(&vacios),
        None
    );
    assert_eq!(politica.elige(&vacios), "base");
}

#[test]
fn gana_el_desvio_con_mas_evidencia_dentro_de_la_dimension() {
    let politica = PoliticaDeRepartoConFallback::nueva("base")
        .con_desvio(desvio_con(Dimension::Codigo, "justa", 9, 0))
        .con_desvio(desvio_con(Dimension::Codigo, "solida", 20, 0));
    assert_eq!(
        politica.elige(&requisitos(Dimension::Codigo, 0.9)),
        "solida",
        "entre dos desvíos válidos tiene que ganar el de más evidencia"
    );
}

#[test]
fn reemplazar_un_desvio_no_lo_duplica() {
    let politica = PoliticaDeRepartoConFallback::nueva("base")
        .con_desvio(desvio_con(Dimension::Codigo, "coder", 2, 0))
        .con_desvio(desvio_con(Dimension::Codigo, "coder", 12, 0));
    assert_eq!(politica.desvios().len(), 1);
    assert_eq!(politica.elige(&requisitos(Dimension::Codigo, 0.9)), "coder");
}

#[test]
fn el_umbral_se_rechaza_fuera_de_rango() {
    let base = || PoliticaDeRepartoConFallback::nueva("base");
    assert!((base().con_umbral(0.5).umbral() - 0.5).abs() < f32::EPSILON);
    assert!(
        (base().con_umbral(0.0).umbral() - UMBRAL_DE_DESVIO_POR_OMISION).abs() < f32::EPSILON,
        "un umbral de 0 desviaría siempre y no es un umbral"
    );
    assert!((base().con_umbral(1.0).umbral() - UMBRAL_DE_DESVIO_POR_OMISION).abs() < f32::EPSILON);
}

#[test]
fn la_dimension_dominante_es_la_del_minimo_mas_alto() {
    let unos = Requisitos::nuevos(&[
        (Dimension::Razonamiento, 0.1),
        (Dimension::Codigo, 0.9),
        (Dimension::Depuracion, 0.3),
    ]);
    assert_eq!(
        PoliticaDeRepartoConFallback::dimension_dominante(&unos),
        Some(Dimension::Codigo)
    );
}

#[test]
fn la_politica_se_serializa_y_vuelve_igual() {
    let politica = PoliticaDeRepartoConFallback::nueva("base").con_desvio(desvio_con(
        Dimension::Codigo,
        "coder",
        12,
        1,
    ));
    let texto = serde_json::to_string(&politica).expect("serializa");
    let vuelta: PoliticaDeRepartoConFallback = serde_json::from_str(&texto).expect("deserializa");
    assert_eq!(politica, vuelta);
}

// -----------------------------------------------------------------------------
// Ticket 7 - el gate de no-regresion, y la prueba de que el gate falla cuando debe
// -----------------------------------------------------------------------------

#[test]
fn el_gate_acepta_una_politica_que_empata_o_gana() {
    assert!(comprobar_router(0.5918, 0.5918).is_ok());
    assert!(comprobar_router(0.6500, 0.5918).is_ok());
    // Justo en el borde: 0,5818 = 0,5918 - 0,01 no es regresion (el margen es inclusivo).
    assert!(comprobar_router(0.5818, 0.5918).is_ok());
}

#[test]
fn el_gate_rechaza_el_router_de_la_v3_6_2() {
    // El caso real: 0,4926 frente a 0,5918.
    let resultado = comprobar_router(0.4926, 0.5918);
    assert!(
        resultado.is_err(),
        "el gate tiene que rechazar exactamente el router que v3.6.2 midio como regresivo"
    );
    let regresion = resultado.expect_err("es regresion");
    assert!((regresion.diferencia() + 0.0992).abs() < 1e-4);
}

#[test]
fn el_gate_rechaza_una_caida_de_mas_de_un_punto() {
    assert!(comprobar_router(0.5817, 0.5918).is_err());
    // La sintesis medida en el prompt 54: 0,5843 frente a 0,5918 = -0,0075, dentro del margen.
    assert!(
        comprobar_router(0.5843, 0.5918).is_ok(),
        "una caida de 0,0075 no es regresion por el margen de un punto; el gate no puede ser mas \
         estricto que su propio margen"
    );
}
