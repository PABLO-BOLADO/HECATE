//! Tests del reparto por utilidad.
//!
//! # Sobre las tolerancias
//!
//! Los perfiles son `f32` y el reparto calcula en `f64`, así que `0,80` llega como
//! `0,800000011920929` y las comparaciones usan `1e-6`. Con `1e-9` fallaban seis tests que el código
//! hacía bien: el error no era del reparto sino de una tolerancia que no correspondía al tipo de
//! partida.
//!
//!
//! # Qué fija cada bloque
//!
//! 1. **El invariante del ticket**: con `quality_weight = 0,8` gana la célula de calidad 0,80 aunque
//!    cueste el doble; con `quality_weight = 0,2` gana la de 0,40.
//! 2. **La ponderación por requisitos**: la calidad se mide en las dimensiones que la tarea pide, no
//!    en las cuatro, o un especialista quedaría castigado por no razonar en una tarea de código.
//! 3. **Las condiciones de borde que producirían números falsos**: suelo que rechaza, una sola
//!    candidata, costes idénticos, empates, y configuraciones fuera de rango.

use super::{
    Carencia, CelulaPerfilada, Dimension, Eleccion, ExpertProfile, PoliticaDeReparto, Requisitos,
    UtilityConfig, calidad_ponderada, repartir_con_politica, utility_matching,
};

/// Célula de calidad baja y barata: 0,40 en razonamiento, 10 ms.
fn barata() -> CelulaPerfilada {
    CelulaPerfilada::nueva(
        "barata",
        "qwen2.5-0.5b",
        ExpertProfile::nuevo(0.40, 0.40, 0.40, 0.40).con_recursos(10.0, 0.0),
    )
}

/// Célula de calidad alta y cara: 0,80 en razonamiento, 20 ms.
fn cara() -> CelulaPerfilada {
    CelulaPerfilada::nueva(
        "cara",
        "qwen2.5-3b",
        ExpertProfile::nuevo(0.80, 0.80, 0.80, 0.80).con_recursos(20.0, 0.0),
    )
}

/// Especialista: malo razonando, bueno en código, y barato.
fn especialista() -> CelulaPerfilada {
    CelulaPerfilada::nueva(
        "especialista",
        "smollm2-360m",
        ExpertProfile::nuevo(0.10, 0.75, 0.20, 0.30).con_recursos(15.0, 0.0),
    )
}

/// Requisitos de razonamiento con el 0,40 de `Requisitos::estimar`.
fn razonamiento() -> Requisitos {
    Requisitos::nuevos(&[(Dimension::Razonamiento, 0.40)])
}

/// Requisitos de código con el 0,40 de `Requisitos::estimar`.
fn codigo() -> Requisitos {
    Requisitos::nuevos(&[(Dimension::Codigo, 0.40)])
}

#[test]
fn con_peso_alto_gana_la_calidad_aunque_cueste_el_doble() {
    // El invariante que pide el ticket, con los mismos números: 0,40 a 10 ms frente a 0,80 a 20 ms.
    let tejido = vec![barata(), cara()];
    let config = UtilityConfig {
        quality_weight: 0.8,
        min_quality: 0.0,
    };
    let reparto = utility_matching(&razonamiento(), &tejido, &config).expect("hay reparto");

    assert_eq!(
        reparto.elegida.experto_id, "cara",
        "con peso 0,8 la calidad de 0,80 tiene que ganar a la de 0,40"
    );
    assert!((reparto.calidad - 0.80).abs() < 1e-6);
    // Comprobación de la aritmética publicada, no sólo del resultado.
    //   cara:     0,8 · 0,80 + 0,2 · 0,0 = 0,64
    //   barata:   0,8 · 0,40 + 0,2 · 1,0 = 0,52
    assert!(
        (reparto.puntuacion - 0.64).abs() < 1e-6,
        "{}",
        reparto.puntuacion
    );
}

#[test]
fn con_peso_bajo_gana_la_barata_aunque_dé_la_mitad_de_calidad() {
    let tejido = vec![barata(), cara()];
    let config = UtilityConfig {
        quality_weight: 0.2,
        min_quality: 0.0,
    };
    let reparto = utility_matching(&razonamiento(), &tejido, &config).expect("hay reparto");

    assert_eq!(reparto.elegida.experto_id, "barata");
    //   barata: 0,2 · 0,40 + 0,8 · 1,0 = 0,88
    //   cara:   0,2 · 0,80 + 0,8 · 0,0 = 0,16
    assert!((reparto.puntuacion - 0.88).abs() < 1e-6);
    assert!((reparto.coste_normalizado - 1.0).abs() < 1e-6);
}

#[test]
fn peso_cero_reproduce_la_mas_barata() {
    // Es el contrato declarado: `quality_weight = 0` no mira la calidad. Si no fuera así, el parámetro
    // no significaría lo que la documentación dice.
    let tejido = vec![cara(), barata(), especialista()];
    let config = UtilityConfig {
        quality_weight: 0.0,
        min_quality: 0.0,
    };
    let reparto = utility_matching(&codigo(), &tejido, &config).expect("hay reparto");
    assert_eq!(
        reparto.elegida.experto_id, "barata",
        "10 ms es el menor coste"
    );
}

#[test]
fn peso_uno_elige_la_mejor_sin_mirar_el_coste() {
    let tejido = vec![barata(), cara()];
    let config = UtilityConfig {
        quality_weight: 1.0,
        min_quality: 0.0,
    };
    let reparto = utility_matching(&razonamiento(), &tejido, &config).expect("hay reparto");
    assert_eq!(reparto.elegida.experto_id, "cara");
    assert!((reparto.puntuacion - 0.80).abs() < 1e-6);
}

#[test]
fn la_calidad_se_mide_solo_en_las_dimensiones_que_la_tarea_pide() {
    // El especialista mide 0,75 en código y 0,10 en razonamiento. En una tarea de código tiene que
    // puntuar por su código, no por su media.
    let perfil = especialista().perfil;
    let en_codigo = calidad_ponderada(&codigo(), &perfil).expect("tiene código medido");
    let en_razonamiento =
        calidad_ponderada(&razonamiento(), &perfil).expect("tiene razonamiento medido");

    assert!(
        (en_codigo - 0.75).abs() < 1e-6,
        "en código vale 0,75: {en_codigo}"
    );
    assert!(
        (en_razonamiento - 0.10).abs() < 1e-6,
        "en razonamiento vale 0,10: {en_razonamiento}"
    );

    // Y el reparto en código lo elige frente a la cara, que es mejor en todo pero cuesta más y sólo
    // saca 0,80 donde él saca 0,75 con dos tercios del coste.
    let tejido = vec![especialista(), cara()];
    let config = UtilityConfig {
        quality_weight: 0.7,
        min_quality: 0.3,
    };
    let reparto = utility_matching(&codigo(), &tejido, &config).expect("hay reparto");
    assert_eq!(reparto.elegida.experto_id, "especialista");
}

#[test]
fn el_suelo_rechaza_y_dice_por_que() {
    // El especialista mide 0,10 en razonamiento: con suelo 0,30 no puede participar.
    let tejido = vec![especialista(), cara()];
    let config = UtilityConfig {
        quality_weight: 0.9,
        min_quality: 0.30,
    };
    let reparto = utility_matching(&razonamiento(), &tejido, &config).expect("la cara pasa");

    assert_eq!(reparto.elegida.experto_id, "cara");
    assert_eq!(reparto.descartes.len(), 1);
    let (nombre, motivo) = &reparto.descartes[0];
    assert_eq!(nombre, "especialista");
    match motivo {
        Carencia::NoCumple {
            dimension, medido, ..
        } => {
            assert_eq!(*dimension, Dimension::Razonamiento);
            assert!((f64::from(*medido) - 0.10).abs() < 1e-6);
        }
        otro @ Carencia::SinMedir { .. } => panic!("se esperaba NoCumple y fue {otro:?}"),
    }
}

#[test]
fn si_todas_quedan_bajo_el_suelo_no_hay_reparto() {
    let tejido = vec![especialista()];
    let config = UtilityConfig {
        quality_weight: 0.7,
        min_quality: 0.90,
    };
    assert!(utility_matching(&razonamiento(), &tejido, &config).is_none());
}

#[test]
fn con_una_sola_candidata_el_coste_no_resta_y_decide_la_calidad() {
    // Es la consecuencia de normalizar contra el conjunto que la documentación declara: con una sola
    // candidata, es a la vez la más barata y la más cara, así que el coste normalizado es 1,0.
    let tejido = vec![cara()];
    let config = UtilityConfig {
        quality_weight: 0.7,
        min_quality: 0.3,
    };
    let reparto = utility_matching(&razonamiento(), &tejido, &config).expect("hay reparto");

    assert_eq!(reparto.elegida.experto_id, "cara");
    assert!((reparto.coste_normalizado - 1.0).abs() < 1e-6);
    // 0,7 · 0,80 + 0,3 · 1,0 = 0,86
    assert!(
        (reparto.puntuacion - 0.86).abs() < 1e-6,
        "{}",
        reparto.puntuacion
    );
}

#[test]
fn con_costes_identicos_decide_la_calidad() {
    // Sin rango de coste no hay nada que normalizar; dar 0,0 a todas restaría lo mismo y el orden
    // dependería del término de calidad, que es lo correcto, pero el número publicado sería engañoso.
    let mut barata = barata();
    let mut cara = cara();
    barata.perfil.latencia_p50_ms = 50.0;
    cara.perfil.latencia_p50_ms = 50.0;
    let tejido = vec![barata, cara];

    for peso in [0.1, 0.5, 0.9] {
        let config = UtilityConfig {
            quality_weight: peso,
            min_quality: 0.0,
        };
        let reparto = utility_matching(&razonamiento(), &tejido, &config).expect("hay reparto");
        assert_eq!(
            reparto.elegida.experto_id, "cara",
            "con el mismo coste y peso {peso} tiene que ganar la de más calidad"
        );
        assert!((reparto.coste_normalizado - 1.0).abs() < 1e-6);
    }
}

#[test]
fn el_empate_se_resuelve_por_identificador_y_no_por_orden() {
    // Sin desempate estable, dos llamadas con el mismo conjunto en distinto orden darían resultados
    // distintos, y un informe no se podría reproducir.
    let a = CelulaPerfilada::nueva(
        "aaa",
        "m1",
        ExpertProfile::nuevo(0.60, 0.60, 0.60, 0.60).con_recursos(10.0, 0.0),
    );
    let b = CelulaPerfilada::nueva(
        "bbb",
        "m2",
        ExpertProfile::nuevo(0.60, 0.60, 0.60, 0.60).con_recursos(10.0, 0.0),
    );
    let config = UtilityConfig {
        quality_weight: 0.5,
        min_quality: 0.0,
    };

    let primero = utility_matching(&razonamiento(), &[a.clone(), b.clone()], &config)
        .expect("hay reparto")
        .elegida
        .experto_id;
    let segundo = utility_matching(&razonamiento(), &[b, a], &config)
        .expect("hay reparto")
        .elegida
        .experto_id;

    assert_eq!(primero, "aaa");
    assert_eq!(
        primero, segundo,
        "el orden de entrada no puede cambiar la elección"
    );
}

#[test]
fn una_configuracion_fuera_de_rango_no_reparte() {
    let tejido = vec![barata(), cara()];
    for config in [
        UtilityConfig {
            quality_weight: -0.1,
            min_quality: 0.0,
        },
        UtilityConfig {
            quality_weight: 1.1,
            min_quality: 0.0,
        },
        UtilityConfig {
            quality_weight: 0.5,
            min_quality: -0.1,
        },
        UtilityConfig {
            quality_weight: 0.5,
            min_quality: 1.5,
        },
    ] {
        assert!(!config.es_valida());
        assert!(
            utility_matching(&razonamiento(), &tejido, &config).is_none(),
            "una config fuera de rango no puede producir un reparto: {config:?}"
        );
    }
}

#[test]
fn sin_celulas_no_hay_reparto() {
    let config = UtilityConfig::POR_OMISION;
    assert!(utility_matching(&razonamiento(), &[], &config).is_none());
}

#[test]
fn un_perfil_sin_las_dimensiones_pedidas_no_se_puntua() {
    // Sin dato no se puede afirmar calidad. Devolver 0,0 lo confundiría con «mide cero», que es una
    // medida y no una ausencia.
    let sin_medir = CelulaPerfilada::nueva("vacia", "m", ExpertProfile::default());
    assert!(calidad_ponderada(&razonamiento(), &sin_medir.perfil).is_none());
    assert!(utility_matching(&razonamiento(), &[sin_medir], &UtilityConfig::POR_OMISION).is_none());
}

#[test]
fn la_configuracion_por_omision_es_la_que_dice_el_ticket() {
    let config = UtilityConfig::POR_OMISION;
    assert!((config.quality_weight - 0.7).abs() < f64::EPSILON);
    assert!((config.min_quality - 0.30).abs() < f64::EPSILON);
    assert!(config.es_valida());
}

#[test]
fn la_utilidad_distingue_donde_el_umbral_no_y_el_cruce_esta_medido() {
    // Es el motivo de existir del módulo, con los números del experimento real: la célula barata mide
    // 0,40 y la cara 0,80, y cuestan 1 997 ms y 2 867 ms.
    //
    // # Lo que hay que saber antes de citar este test
    //
    // Con **dos** candidatas, la normalización min-max da al coste el rango completo: a la barata le
    // da 1,0 y a la cara 0,0. Así que el término de coste pesa todo lo que puede pesar, y el cruce
    // sale en `w = 0,714`, no en el 0,70 que usa la configuración por omisión:
    //
    //   barata : 0,70 · 0,40 + 0,30 · 1,0 = 0,580
    //   cara   : 0,70 · 0,80 + 0,30 · 0,0 = 0,560   <- pierde por 0,02
    //
    // Es decir: **`UtilityConfig::POR_OMISION` NO cambia esta elección.** El test lo fija para que
    // nadie lea la tabla de `emergence-v3.md` creyendo que el 0,70 bastaba, y para que el umbral de
    // decisión esté en un sitio comprobable en lugar de en un comentario.
    let barata = CelulaPerfilada::nueva(
        "qwen2.5-0.5b",
        "qwen",
        ExpertProfile::nuevo(0.40, 0.58, 0.47, 0.80).con_recursos(1_997.0, 0.0),
    );
    let cara = CelulaPerfilada::nueva(
        "qwen2.5-3b",
        "qwen3b",
        ExpertProfile::nuevo(0.80, 0.68, 0.25, 0.70).con_recursos(2_867.0, 0.0),
    );
    let tejido = vec![barata, cara];

    // El reparto por carencia elige la barata porque las dos «cumplen» el 0,40.
    let por_carencia =
        super::super::shortfall_matching(&razonamiento(), &tejido, 0.05).expect("las dos cumplen");
    assert_eq!(por_carencia.elegida.experto_id, "qwen2.5-0.5b");

    // Con el peso por omisión (0,70) la utilidad **tampoco** cambia la elección: el coste normalizado
    // contra sólo dos candidatas pesa demasiado. Se declara en vez de ocultarlo.
    let por_omision = utility_matching(&razonamiento(), &tejido, &UtilityConfig::POR_OMISION)
        .expect("hay reparto");
    assert_eq!(
        por_omision.elegida.experto_id, "qwen2.5-0.5b",
        "con 0,70 el coste todavía gana: 0,580 frente a 0,560"
    );

    // Y por encima del cruce (0,714) sí cambia. Se comprueba el punto y no un valor redondo, porque
    // el número que importa es el cruce y no el que uno recuerde.
    let decisiva = UtilityConfig {
        quality_weight: 0.72,
        min_quality: 0.30,
    };
    let por_utilidad = utility_matching(&razonamiento(), &tejido, &decisiva).expect("hay reparto");
    assert_eq!(
        por_utilidad.elegida.experto_id, "qwen2.5-3b",
        "con 0,72 doblar la calidad ya compensa un 44 % más de coste"
    );
    assert!((por_utilidad.calidad - 0.80).abs() < 1e-6);
}

// # La politica como dato
//
// Estos tests cubren `PoliticaDeReparto` y `repartir_con_politica`. Lo que fijan es que la politica
// se lee de texto sin ambiguedad y que **las dos reglas dan respuestas distintas sobre el mismo
// tejido**: si dieran lo mismo, el ADR 0026 no tendria nada que decidir.

/// Celula con las cuatro dimensiones al mismo valor y un coste fijado por la latencia.
fn uniforme(id: &str, valor: f32, latencia: f64) -> CelulaPerfilada {
    CelulaPerfilada::nueva(
        id,
        id,
        ExpertProfile::nuevo(valor, valor, valor, valor).con_recursos(latencia, 0.0),
    )
}

#[test]
fn la_politica_se_lee_de_texto_y_admite_los_dos_nombres() {
    for (texto, esperada) in [
        ("carencia", PoliticaDeReparto::Carencia),
        ("shortfall", PoliticaDeReparto::Carencia),
        ("utilidad", PoliticaDeReparto::Utilidad),
        ("UTILITY", PoliticaDeReparto::Utilidad),
        ("  Carencia  ", PoliticaDeReparto::Carencia),
    ] {
        assert_eq!(
            PoliticaDeReparto::parse(texto).expect("nombre valido"),
            esperada,
            "«{texto}» deberia leerse como {esperada}"
        );
    }
}

#[test]
fn una_politica_inventada_se_rechaza_diciendo_cuales_valen() {
    let error = PoliticaDeReparto::parse("barata").expect_err("no es una politica");
    assert!(
        error.contains("carencia") && error.contains("utilidad"),
        "el error tiene que decir que opciones hay: {error}"
    );
}

#[test]
fn la_politica_va_y_vuelve_por_su_nombre() {
    for politica in [PoliticaDeReparto::Carencia, PoliticaDeReparto::Utilidad] {
        assert_eq!(
            PoliticaDeReparto::parse(politica.as_str()).expect("su propio nombre vale"),
            politica
        );
        assert_eq!(politica.to_string(), politica.as_str());
    }
}

#[test]
fn las_dos_politicas_discrepan_sobre_el_mismo_tejido() {
    // La barata cumple el minimo con 0,50 y es cuatro veces mas rapida; la cara llega a 0,90. Con un
    // peso alto de calidad la utilidad paga la latencia y la carencia no: esa discrepancia es la que
    // demuestra que la politica se aplica de verdad y no es decorativa.
    let celulas = vec![
        uniforme("barata", 0.50, 500.0),
        uniforme("cara", 0.90, 2000.0),
    ];
    let requisitos = Requisitos::nuevos(&[(Dimension::Razonamiento, 0.40)]);
    let config = UtilityConfig {
        quality_weight: 0.9,
        min_quality: 0.30,
    };

    let por_carencia = repartir_con_politica(
        &requisitos,
        &celulas,
        0.0,
        &config,
        PoliticaDeReparto::Carencia,
    )
    .expect("las dos cumplen");
    let por_utilidad = repartir_con_politica(
        &requisitos,
        &celulas,
        0.0,
        &config,
        PoliticaDeReparto::Utilidad,
    )
    .expect("las dos llegan al suelo");

    assert_eq!(por_carencia.politica(), PoliticaDeReparto::Carencia);
    assert_eq!(por_utilidad.politica(), PoliticaDeReparto::Utilidad);
    assert_eq!(
        por_carencia.experto_id(),
        "barata",
        "la carencia elige la mas barata"
    );
    assert_eq!(
        por_utilidad.experto_id(),
        "cara",
        "con peso 0,9 la utilidad paga la latencia"
    );
}

#[test]
fn la_utilidad_cae_a_la_carencia_cuando_nadie_llega_al_suelo() {
    // Un suelo de 0,99 hace que ninguna celula sea elegible por utilidad. La politica no puede dejar
    // la peticion sin atender: cae a la regla permisiva, y la caida queda visible en el resultado.
    let celulas = vec![
        uniforme("barata", 0.50, 500.0),
        uniforme("cara", 0.60, 2000.0),
    ];
    let requisitos = Requisitos::nuevos(&[(Dimension::Razonamiento, 0.40)]);
    let config = UtilityConfig {
        quality_weight: 0.7,
        min_quality: 0.99,
    };

    let eleccion = repartir_con_politica(
        &requisitos,
        &celulas,
        0.0,
        &config,
        PoliticaDeReparto::Utilidad,
    )
    .expect("la carencia sigue encontrando a alguien");
    assert_eq!(
        eleccion.politica(),
        PoliticaDeReparto::Carencia,
        "cuando la utilidad no encuentra a nadie, la caida tiene que ser visible en el resultado"
    );
    assert_eq!(eleccion.experto_id(), "barata");
}

#[test]
fn sin_ninguna_celula_que_cumpla_no_se_inventa_una_eleccion() {
    let celulas = vec![uniforme("mala", 0.10, 500.0)];
    let requisitos = Requisitos::nuevos(&[(Dimension::Razonamiento, 0.90)]);
    for politica in [PoliticaDeReparto::Carencia, PoliticaDeReparto::Utilidad] {
        assert!(
            repartir_con_politica(
                &requisitos,
                &celulas,
                0.0,
                &UtilityConfig::POR_OMISION,
                politica
            )
            .is_none(),
            "{politica} no puede devolver una celula que no cumple"
        );
    }
}

#[test]
fn la_eleccion_sobrevive_a_un_viaje_por_json() {
    let celulas = vec![uniforme("barata", 0.50, 500.0)];
    let requisitos = Requisitos::nuevos(&[(Dimension::Razonamiento, 0.40)]);
    let eleccion = repartir_con_politica(
        &requisitos,
        &celulas,
        0.0,
        &UtilityConfig::POR_OMISION,
        PoliticaDeReparto::Utilidad,
    )
    .expect("cumple");
    let texto = serde_json::to_string(&eleccion).expect("serializable");
    assert!(
        texto.contains("\"utilidad\""),
        "la etiqueta de la politica tiene que viajar: {texto}"
    );
    let recuperada: Eleccion = serde_json::from_str(&texto).expect("deserializable");
    assert_eq!(recuperada, eleccion);
}

// ---------------------------------------------------------------------------------------------
// Ticket 7 del prompt 58: la regla por utilidad está medida como regresiva, y por eso no es la
// de por omisión. Estos tests existen para que esa decisión no se pueda deshacer en silencio.
// ---------------------------------------------------------------------------------------------

#[test]
fn la_politica_por_omision_es_carencia_y_no_utilidad() {
    // La v3.6.2 midió que la utilidad RESTA 0,0992 (0,4926 frente a 0,5918). Si alguien cambia el
    // `#[default]` a `Utilidad`, el organismo vuelve a un reparto medido como regresivo sin que
    // ningún otro test se entere: este es el que se entera.
    assert_eq!(
        PoliticaDeReparto::default(),
        PoliticaDeReparto::Carencia,
        "la política por omisión pasó a ser la utilidad, que está medida como regresiva \
         (0,4926 frente a 0,5918, ADR 0025/0026)"
    );
}

#[test]
fn la_utilidad_se_pide_por_nombre_y_no_se_activa_sola() {
    // Opt-in explícito: quien la quiera tiene que escribirla. Y `parse` la sigue aceptando, porque
    // retirarla rompería el contrato de la línea de órdenes.
    assert_eq!(
        PoliticaDeReparto::parse("utilidad"),
        Ok(PoliticaDeReparto::Utilidad)
    );
    assert_eq!(
        PoliticaDeReparto::parse("carencia"),
        Ok(PoliticaDeReparto::Carencia)
    );
    // Y el nombre que se serializa no cambia: los informes viejos siguen siendo legibles.
    assert_eq!(PoliticaDeReparto::Utilidad.as_str(), "utilidad");
}

#[test]
fn la_documentacion_declara_que_la_utilidad_resta_y_cuanto() {
    // Un número que sólo vive en un informe se pierde. Este test lo ata al código que lo produce:
    // la advertencia tiene que estar donde se lee la decisión de usar la regla.
    let fuente = include_str!("../expert_profile.rs");
    for obligatorio in ["0,4926", "0,5918", "0,0992", "#[default]"] {
        assert!(
            fuente.contains(obligatorio),
            "la documentación de `utility_matching` dejó de mencionar «{obligatorio}»: la \
             medición que justifica su estado se ha perdido"
        );
    }
}
