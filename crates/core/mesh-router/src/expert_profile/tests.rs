//! Tests del perfil multidimensional y del reparto por carencia.

use super::{
    Carencia, CelulaPerfilada, Dimension, ExpertProfile, Requisitos, carencia, shortfall_matching,
};

/// Célula barata: razona bien, escribe mal.
fn generalista() -> CelulaPerfilada {
    CelulaPerfilada::nueva(
        "generalista",
        "qwen2.5-0.5b",
        ExpertProfile::nuevo(0.80, 0.30, 0.40, 0.50).con_recursos(120.0, 1.0),
    )
}

/// Célula media: escribe bien, razona peor.
fn programador() -> CelulaPerfilada {
    CelulaPerfilada::nueva(
        "programador",
        "qwen2.5-coder-0.5b",
        ExpertProfile::nuevo(0.45, 0.85, 0.70, 0.40).con_recursos(130.0, 1.0),
    )
}

/// Célula cara: buena en todo, el doble de lenta.
fn grande() -> CelulaPerfilada {
    CelulaPerfilada::nueva(
        "grande",
        "smollm2-360m-fp16",
        ExpertProfile::nuevo(0.90, 0.88, 0.85, 0.90).con_recursos(400.0, 4.0),
    )
}

// ---------------------------------------------------------------- el perfil

#[test]
fn un_perfil_sin_dimensiones_no_esta_completo() {
    let perfil = ExpertProfile::default();
    assert!(!perfil.esta_completo());
    assert_eq!(perfil.media(), None);
}

#[test]
fn un_perfil_con_las_cuatro_esta_completo() {
    assert!(generalista().perfil.esta_completo());
}

#[test]
fn una_dimension_sin_medir_no_es_un_cero() {
    // Con dos dimensiones puestas, las otras dos significan «no medidas», no «miden cero». Si
    // significaran cero, este perfil sería peor que uno que mide 0,1 y no es la misma afirmación.
    let mut perfil = ExpertProfile::nuevo(0.5, 0.5, 0.5, 0.5);
    perfil.dimensiones.remove(&Dimension::Depuracion);
    assert_eq!(perfil.dimension(Dimension::Depuracion), None);
    assert!(!perfil.esta_completo());
}

#[test]
fn la_media_solo_cuenta_lo_medido() {
    let mut perfil = ExpertProfile::nuevo(1.0, 1.0, 1.0, 1.0);
    perfil.dimensiones.remove(&Dimension::Codigo);
    perfil.dimensiones.remove(&Dimension::Depuracion);
    assert_eq!(perfil.media(), Some(1.0));
}

// ---------------------------------------------------------------- la carencia

#[test]
fn una_celula_sin_la_dimension_medida_no_cumple() {
    let mut perfil = ExpertProfile::nuevo(0.9, 0.9, 0.9, 0.9);
    perfil.dimensiones.remove(&Dimension::UsoHerramientas);
    let requisitos = Requisitos::nuevos(&[(Dimension::UsoHerramientas, 0.2)]);
    let motivo = carencia(&requisitos, &perfil, 0.0);
    assert_eq!(
        motivo,
        Some(Carencia::SinMedir {
            dimension: Dimension::UsoHerramientas
        })
    );
}

#[test]
fn por_debajo_del_minimo_mas_el_margen_no_cumple() {
    let requisitos = Requisitos::nuevos(&[(Dimension::Codigo, 0.60)]);
    // 0,54 + 0,05 = 0,59 < 0,60
    let perfil = ExpertProfile::nuevo(0.9, 0.54, 0.9, 0.9);
    assert!(matches!(
        carencia(&requisitos, &perfil, 0.05),
        Some(Carencia::NoCumple { .. })
    ));
}

#[test]
fn justo_en_el_minimo_mas_el_margen_cumple() {
    let requisitos = Requisitos::nuevos(&[(Dimension::Codigo, 0.60)]);
    // 0,55 + 0,05 = 0,60, que no es menor que 0,60.
    let perfil = ExpertProfile::nuevo(0.9, 0.55, 0.9, 0.9);
    assert_eq!(carencia(&requisitos, &perfil, 0.05), None);
}

#[test]
fn una_dimension_que_la_tarea_no_exige_no_se_mira() {
    // El perfil no tiene código medido, pero la tarea sólo pide razonamiento.
    let mut perfil = ExpertProfile::nuevo(0.9, 0.9, 0.9, 0.9);
    perfil.dimensiones.remove(&Dimension::Codigo);
    let requisitos = Requisitos::nuevos(&[(Dimension::Razonamiento, 0.5)]);
    assert_eq!(carencia(&requisitos, &perfil, 0.0), None);
}

// ---------------------------------------------------------------- el reparto

#[test]
fn una_tarea_de_codigo_elige_a_la_celula_que_escribe_codigo() {
    // Es el test central del ticket: la media del generalista (0,50) es MAYOR que la del
    // programador (0,60)... no: 0,60 > 0,50. Se ordena por media y también sale el programador.
    // Para que el test muerda, la tarea pide código explícitamente y el generalista NO cumple.
    let requisitos = Requisitos::nuevos(&[(Dimension::Codigo, 0.70)]);
    let reparto = shortfall_matching(&requisitos, &[generalista(), programador(), grande()], 0.05)
        .expect("alguien tiene que cumplir");
    // Tanto programador como grande cumplen; gana el más barato.
    assert_eq!(reparto.elegida.experto_id, "programador");
}

#[test]
fn con_dos_que_cumplen_gana_la_mas_barata() {
    // programador (130 ms) y grande (400 ms) cumplen código ≥ 0,70.
    let requisitos = Requisitos::nuevos(&[(Dimension::Codigo, 0.70)]);
    let reparto = shortfall_matching(&requisitos, &[grande(), programador()], 0.05).unwrap();
    assert_eq!(reparto.elegida.experto_id, "programador");
    // Y el orden de entrada no cambia la decisión.
    let reparto_inverso =
        shortfall_matching(&requisitos, &[programador(), grande()], 0.05).unwrap();
    assert_eq!(reparto_inverso.elegida.experto_id, "programador");
}

#[test]
fn si_solo_cumple_la_cara_se_elige_la_cara() {
    let requisitos =
        Requisitos::nuevos(&[(Dimension::Codigo, 0.80), (Dimension::Razonamiento, 0.85)]);
    let reparto = shortfall_matching(&requisitos, &[generalista(), programador(), grande()], 0.05)
        .expect("grande es la única que cumple las dos");
    assert_eq!(reparto.elegida.experto_id, "grande");
    // Y las dos descartadas se nombran, para poder auditar la elección.
    assert_eq!(reparto.descartes.len(), 2);
}

#[test]
fn ordenar_por_media_elegiria_peor_que_por_carencia() {
    // Esta es la afirmación que justifica el módulo, medida: con la tarea pidiendo código, el orden
    // por media y el orden por carencia discrepan.
    let requisitos = Requisitos::nuevos(&[(Dimension::Codigo, 0.70)]);
    let celulas = [generalista(), programador(), grande()];

    // Orden por media: generalista 0,50 · programador 0,60 · grande 0,8825 → gana grande.
    let por_media = celulas
        .iter()
        .max_by(|a, b| {
            a.perfil
                .media()
                .unwrap()
                .partial_cmp(&b.perfil.media().unwrap())
                .unwrap()
        })
        .unwrap();
    assert_eq!(por_media.experto_id, "grande");

    // Orden por carencia: gana programador, que cumple y cuesta un tercio.
    let reparto = shortfall_matching(&requisitos, &celulas, 0.05).unwrap();
    assert_eq!(reparto.elegida.experto_id, "programador");
    assert!(reparto.elegida.coste() < por_media.coste());
}

#[test]
fn sin_ninguna_celula_que_cumpla_no_hay_reparto() {
    let requisitos = Requisitos::nuevos(&[(Dimension::Codigo, 0.99)]);
    assert_eq!(
        shortfall_matching(&requisitos, &[generalista(), programador()], 0.05),
        None
    );
}

#[test]
fn sin_celulas_tampoco_hay_reparto() {
    let requisitos = Requisitos::nuevos(&[(Dimension::Razonamiento, 0.1)]);
    assert_eq!(shortfall_matching(&requisitos, &[], 0.05), None);
}

#[test]
fn los_descartes_dicen_por_que_no_se_eligio_cada_una() {
    let requisitos = Requisitos::nuevos(&[(Dimension::Codigo, 0.70)]);
    let reparto = shortfall_matching(&requisitos, &[generalista(), programador()], 0.05).unwrap();
    assert_eq!(reparto.descartes.len(), 1);
    let (quien, motivo) = &reparto.descartes[0];
    assert_eq!(quien, "generalista");
    assert!(matches!(
        motivo,
        Carencia::NoCumple {
            dimension: Dimension::Codigo,
            ..
        }
    ));
}

// ---------------------------------------------------------------- la estimación

#[test]
fn un_enunciado_de_codigo_pide_codigo() {
    let requisitos = Requisitos::estimar("Escribe una funcion en Python que sume dos listas");
    assert!(requisitos.minimo(Dimension::Codigo).is_some());
    assert_eq!(requisitos.minimo(Dimension::Depuracion), None);
}

#[test]
fn un_enunciado_de_error_pide_depuracion() {
    let requisitos = Requisitos::estimar("Por que falla este codigo con un error de indice?");
    assert!(requisitos.minimo(Dimension::Depuracion).is_some());
}

#[test]
fn un_enunciado_de_formato_pide_uso_de_herramientas() {
    let requisitos = Requisitos::estimar("Devuelve solo un JSON con las claves pedidas");
    assert!(requisitos.minimo(Dimension::UsoHerramientas).is_some());
}

#[test]
fn un_enunciado_neutro_pide_razonamiento_por_omision() {
    // Sin pistas no se puede afirmar nada de la tarea, así que se pide lo que menos se equivoca.
    let requisitos = Requisitos::estimar("Cuentame algo sobre el mar");
    assert_eq!(requisitos.minimo(Dimension::Razonamiento), Some(0.30));
    assert!(!requisitos.vacios());
}

#[test]
fn los_requisitos_nunca_son_vacios() {
    // Un requisito vacío haría que `shortfall_matching` eligiera la célula más barata sin mirar nada,
    // que es un reparto por precio disfrazado de reparto por capacidad.
    for enunciado in ["", "   ", "hola", "12345"] {
        assert!(!Requisitos::estimar(enunciado).vacios());
    }
}

// ---------------------------------------------------------------- el coste

#[test]
fn la_vram_entra_en_el_coste_aunque_la_latencia_empate() {
    let barata = CelulaPerfilada::nueva(
        "a",
        "m",
        ExpertProfile::nuevo(0.9, 0.9, 0.9, 0.9).con_recursos(100.0, 1.0),
    );
    let cara = CelulaPerfilada::nueva(
        "b",
        "m",
        ExpertProfile::nuevo(0.9, 0.9, 0.9, 0.9).con_recursos(100.0, 4.0),
    );
    assert!(barata.coste() < cara.coste());
}

#[test]
fn el_reparto_declara_el_margen_con_el_que_decidio() {
    // Sin el margen en el resultado, un informe no puede reproducir la elección.
    let requisitos = Requisitos::nuevos(&[(Dimension::Codigo, 0.70)]);
    let reparto = shortfall_matching(&requisitos, &[programador()], 0.05).unwrap();
    assert!((reparto.margen - 0.05).abs() < f32::EPSILON);
}
