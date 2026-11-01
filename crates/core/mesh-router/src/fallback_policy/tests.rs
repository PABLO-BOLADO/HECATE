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
        ..Evidencia::nueva()
    };
    assert!((tres_a_cero.probabilidad_de_ganar() - 0.875).abs() < 1e-6);
    // Simetría: intercambiar aciertos y fallos da el complementario.
    let simetrico = Evidencia {
        aciertos: 0,
        fallos: 2,
        ..Evidencia::nueva()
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
            ..Evidencia::nueva()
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

// ---------------------------------------------------------------------------------------------
// Política con referencia (prompt 58, ticket 6)
// ---------------------------------------------------------------------------------------------

#[test]
fn una_nota_sin_referencia_no_puede_superar_el_techo() {
    // Se pide una confianza absurda y se recorta: el llamante no puede abrir una excepción.
    let nota = Nota::sin_referencia(0.9, 5.0);
    assert!(
        (nota.confianza() - CONFIANZA_SIN_REFERENCIA_MAXIMA).abs() < f32::EPSILON,
        "la confianza sin referencia se coló por encima del techo: {}",
        nota.confianza()
    );
    assert_eq!(nota.origen(), OrigenDeNota::SinReferencia);
}

#[test]
fn la_politica_no_deja_subir_la_confianza_sin_referencia_desde_fuera() {
    let politica =
        PoliticaDeRepartoConReferencia::nueva("qwen2.5-3b").con_confianza_sin_referencia(0.99);
    assert!(
        politica.confianza_sin_referencia() <= CONFIANZA_SIN_REFERENCIA_MAXIMA,
        "el constructor permitió saltarse el techo: {}",
        politica.confianza_sin_referencia()
    );
}

#[test]
fn una_confianza_no_finita_deja_el_valor_por_omision() {
    let politica =
        PoliticaDeRepartoConReferencia::nueva("a").con_confianza_sin_referencia(f32::NAN);
    assert!(
        (politica.confianza_sin_referencia() - CONFIANZA_SIN_REFERENCIA).abs() < f32::EPSILON,
        "NaN no debe cambiar la confianza por omisión, y quedó en {}",
        politica.confianza_sin_referencia()
    );
    // Y en la nota, NaN vale cero: no se puede heredar confianza de un número que no es un número.
    assert!(Nota::sin_referencia(0.5, f32::NAN).confianza().abs() < f32::EPSILON);
}

#[test]
fn con_referencia_la_confianza_es_plena_y_el_origen_lo_dice() {
    let politica = PoliticaDeRepartoConReferencia::nueva("a");
    let con = politica.puntuar(Some("Paris"), 0.71);
    assert_eq!(con.origen(), OrigenDeNota::Referencia);
    assert!((con.confianza() - CONFIANZA_CON_REFERENCIA).abs() < f32::EPSILON);
    assert!((con.valor() - 0.71).abs() < 1e-6);
    assert!(con.sirve_para_desviar());

    let sin = politica.puntuar(None, 0.71);
    assert_eq!(sin.origen(), OrigenDeNota::SinReferencia);
    assert!(!sin.sirve_para_desviar());
}

#[test]
fn el_techo_sin_referencia_queda_por_debajo_del_umbral_de_desvio() {
    // Es la invariante que impide que las dos ideas se contradigan: si una nota sin referencia
    // pudiera tener más confianza que el umbral que autoriza un desvío, `sirve_para_desviar`
    // diría una cosa y el umbral otra.
    //
    // Se comprueba en **tiempo de compilación**: las dos son constantes, así que no hay motivo
    // para esperar a la ejecución del test para saberlo. Si alguien sube el techo o baja el
    // umbral, el crate deja de compilar con un mensaje que explica por qué.
    const {
        assert!(
            CONFIANZA_SIN_REFERENCIA_MAXIMA < UMBRAL_DE_DESVIO_POR_OMISION,
            "el techo sin referencia no está por debajo del umbral de desvío"
        );
    };
}

#[test]
fn la_politica_con_referencia_elige_exactamente_igual_que_la_de_fallback() {
    // La referencia cambia la confianza de las notas, no la regla de decisión. Si estas dos
    // divergieran, una de las dos estaría mintiendo sobre lo que hace.
    let desvio = desvio_con(Dimension::Codigo, "smollm2-360m", 12, 0);
    let con = PoliticaDeRepartoConReferencia::nueva("qwen2.5-3b").con_desvio(desvio.clone());
    let sin = PoliticaDeRepartoConFallback::nueva("qwen2.5-3b").con_desvio(desvio);

    for dimension in Dimension::TODAS {
        for minimo in [0.0_f32, 0.25, 0.5, 0.75, 1.0] {
            let unos = requisitos(dimension, minimo);
            assert_eq!(
                con.elige(&unos),
                sin.elige(&unos),
                "divergen con {dimension:?} a {minimo}"
            );
        }
    }
}

#[test]
fn sin_desvios_la_politica_con_referencia_es_la_constante() {
    let politica = PoliticaDeRepartoConReferencia::nueva("qwen2.5-3b");
    for dimension in Dimension::TODAS {
        assert_eq!(politica.elige(&requisitos(dimension, 0.9)), "qwen2.5-3b");
    }
    assert_eq!(politica.defecto(), "qwen2.5-3b");
}

#[test]
fn el_valor_de_una_nota_se_recorta_a_cero_uno() {
    assert!(Nota::sin_referencia(-3.0, 0.1).valor().abs() < f32::EPSILON);
    assert!((Nota::sin_referencia(9.0, 0.1).valor() - 1.0).abs() < f32::EPSILON);
}

// ---------------------------------------------------------------------------------------------
// Ticket 3 del prompt 59: el empate cuenta como media victoria, y las dos implementaciones
// de la probabilidad tienen que coincidir.
// ---------------------------------------------------------------------------------------------

#[test]
fn sin_enfrentamientos_no_se_puede_declarar_nada() {
    let vacia = Evidencia::nueva();
    assert!(
        (vacia.probabilidad_de_ganar() - 0.5).abs() < 1e-6,
        "Beta(1,1) es uniforme"
    );
    assert_eq!(vacia.cota_inferior_de_ganar(0.05), None);
    assert_eq!(vacia.total(), 0);
    assert_eq!(vacia.discordantes(), 0);
}

#[test]
fn diez_empates_y_nada_mas_no_declaran_desvio() {
    // El caso que el ticket exige: Beta(6, 6) está centrada en 0,5, así que P(>0,5) = 0,5 y el
    // umbral de 0,90 no se alcanza ni de lejos. Un empate no es evidencia de nada.
    let solo_empates = Evidencia {
        aciertos: 0,
        empates: 10,
        fallos: 0,
    };
    assert!(
        (solo_empates.probabilidad_de_ganar() - 0.5).abs() < 1e-5,
        "10 empates dan P = {}, debería ser 0,5",
        solo_empates.probabilidad_de_ganar()
    );
    assert!(solo_empates.probabilidad_de_ganar() < UMBRAL_DE_DESVIO_POR_OMISION);
}

#[test]
fn diez_victorias_y_cinco_empates_si_declaran_desvio() {
    // Beta(13,5, 3,5): la alternativa gana diez veces y empata cinco. Con el tratamiento viejo
    // (empate = derrota) sería Beta(11, 6) = 0,94; con el nuevo es más contundente porque reparte
    // el empate, y en los dos casos supera el umbral. Lo que se fija es que el nuevo NO lo hunde.
    let unos = Evidencia {
        aciertos: 10,
        empates: 5,
        fallos: 0,
    };
    assert!(
        unos.probabilidad_de_ganar() > UMBRAL_DE_DESVIO_POR_OMISION,
        "P = {} no supera el umbral {}",
        unos.probabilidad_de_ganar(),
        UMBRAL_DE_DESVIO_POR_OMISION
    );
}

#[test]
fn el_tratamiento_viejo_hundia_estos_mismos_numeros() {
    // La demostración del defecto: 10 victorias y 5 empates contados como derrotas dan Beta(11,6),
    // que se queda por debajo del umbral. El mismo registro, dos veredictos opuestos.
    let viejo = Evidencia {
        aciertos: 10,
        empates: 0,
        fallos: 5,
    };
    let nuevo = Evidencia {
        aciertos: 10,
        empates: 5,
        fallos: 0,
    };
    assert!(
        viejo.probabilidad_de_ganar() < UMBRAL_DE_DESVIO_POR_OMISION,
        "el tratamiento viejo debería quedarse corto, y da {}",
        viejo.probabilidad_de_ganar()
    );
    assert!(
        nuevo.probabilidad_de_ganar() > viejo.probabilidad_de_ganar(),
        "el empate no puede pesar más que una derrota"
    );
}

#[test]
fn un_empate_no_infla_la_confianza_de_quien_va_perdiendo() {
    // La contrapartida, que es lo que impide que el fix abra falsos positivos: con más derrotas que
    // victorias, añadir empates no puede subir la probabilidad por encima del umbral.
    let perdiendo = Evidencia {
        aciertos: 3,
        empates: 20,
        fallos: 12,
    };
    assert!(
        perdiendo.probabilidad_de_ganar() < UMBRAL_DE_DESVIO_POR_OMISION,
        "P = {} con 3 victorias y 12 derrotas",
        perdiendo.probabilidad_de_ganar()
    );
    assert!(perdiendo.probabilidad_de_ganar() < 0.5);
}

#[test]
fn la_fraccion_continua_reproduce_la_identidad_binomial() {
    // Dos implementaciones independientes de la misma probabilidad. La identidad binomial sólo vale
    // para parámetros enteros; la fracción continua vale para cualquiera. Si discrepan donde las dos
    // son válidas, una de las dos está mal, y ésta es la única forma de saberlo.
    for aciertos in 0..12_usize {
        for fallos in 0..12_usize {
            let enteros = Evidencia {
                aciertos,
                empates: 0,
                fallos,
            };
            let por_identidad = enteros.probabilidad_de_ganar();
            let por_fraccion =
                1.0 - super::beta_regularizada(0.5, aciertos as f64 + 1.0, fallos as f64 + 1.0);
            assert!(
                (f64::from(por_identidad) - por_fraccion).abs() < 1e-6,
                "aciertos={aciertos} fallos={fallos}: identidad {por_identidad} frente a \
                 fracción {por_fraccion}"
            );
        }
    }
}

#[test]
fn la_beta_incompleta_acierta_en_los_casos_conocidos() {
    // Tres valores calculables a mano. Sin ellos, la fracción continua podría converger a cualquier
    // cosa y el test anterior seguiría pasando si la identidad binomial también estuviera mal.
    //
    // `I_x(a, b)` es la CDF de `Beta(a, b)`, no su cola: `Beta(3, 1)` tiene densidad `3x²` y CDF
    // `x³`, así que `I(3,1)` en ½ vale `0,125` y `I(1,3)` vale `0,875`.
    assert!((super::beta_regularizada(0.5, 1.0, 1.0) - 0.5).abs() < 1e-12);
    assert!((super::beta_regularizada(0.5, 3.0, 1.0) - 0.125).abs() < 1e-12);
    assert!((super::beta_regularizada(0.5, 1.0, 3.0) - 0.875).abs() < 1e-12);
    // Simetría: a y b intercambiados dan el complementario.
    for (a, b) in [(0.5_f64, 1.5_f64), (2.5, 1.5), (0.5, 0.5), (4.0, 0.5)] {
        let directo = super::beta_regularizada(0.5, a, b);
        let simetrico = super::beta_regularizada(0.5, b, a);
        assert!(
            (directo + simetrico - 1.0).abs() < 1e-10,
            "I(a={a}, b={b}) + I(b={b}, a={a}) = {}, debería ser 1",
            directo + simetrico
        );
    }
}

#[test]
fn los_empates_no_estrechan_la_cota_de_clopper_pearson() {
    // La cota es un contraste de signos: `n` son los discordantes. Si los empates entraran en `n`,
    // la cota se estrecharía con observaciones que no informan de la dirección.
    let con_empates = Evidencia {
        aciertos: 9,
        empates: 50,
        fallos: 1,
    };
    let sin_empates = Evidencia {
        aciertos: 9,
        empates: 0,
        fallos: 1,
    };
    assert_eq!(con_empates.discordantes(), sin_empates.discordantes());
    assert_eq!(
        con_empates.cota_inferior_de_ganar(0.05),
        sin_empates.cota_inferior_de_ganar(0.05)
    );
    assert_eq!(con_empates.total(), 60, "total sí cuenta los empates");
}

#[test]
fn los_tres_contadores_reproducen_el_adr_0031_sin_empates() {
    // El criterio de detención del ticket: con empates a cero, nada puede cambiar respecto de lo
    // que midió el ADR 0031. Se comprueba sobre la tabla que la política usa de verdad.
    for aciertos in 0..20_usize {
        for fallos in 0..20_usize {
            let viejo = Evidencia {
                aciertos,
                empates: 0,
                fallos,
            };
            let a = aciertos + 1;
            let b = fallos + 1;
            let identidad = super::binomial_cdf(a - 1, a + b - 1, 0.5) as f32;
            assert!(
                (viejo.probabilidad_de_ganar() - identidad).abs() < 1e-6,
                "({aciertos}, {fallos}) cambió sin empates"
            );
        }
    }
}

#[test]
fn una_evidencia_publicada_sin_empates_sigue_cargando() {
    // `serde(default)` sobre `empates` es lo que permite leer los volcados anteriores al prompt 59.
    // Sin él, `deny_unknown_fields` no estorba pero el campo ausente sí rompería.
    let json = r#"{"aciertos": 12, "fallos": 8}"#;
    let cargada: Evidencia = serde_json::from_str(json).expect("debe cargar sin empates");
    assert_eq!(cargada.aciertos, 12);
    assert_eq!(cargada.fallos, 8);
    assert_eq!(cargada.empates, 0);
}
