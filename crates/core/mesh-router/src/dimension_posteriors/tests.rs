//! Tests de la homeostasis por dimensión.

use super::{DimensionPosteriors, PESO_PREVIA, ordenar_por_dimension};
use crate::expert_profile::{Dimension, ExpertProfile};

/// Un perfil con las cuatro dimensiones repartidas de forma conocida.
fn perfil() -> ExpertProfile {
    ExpertProfile::nuevo(0.80, 0.30, 0.50, 0.60)
}

#[test]
fn sin_previa_ni_observaciones_no_hay_estimacion() {
    let estado = DimensionPosteriors::new();
    assert_eq!(estado.estimacion(Dimension::Codigo), None);
    assert_eq!(estado.lower_bound(Dimension::Codigo, 1.0), None);
    assert_eq!(estado.dimensiones(), Vec::<Dimension>::new());
}

#[test]
fn con_previa_pero_sin_observaciones_la_confianza_es_cero() {
    // El perfil es una creencia, no una evidencia: no puede dar confianza.
    let estado = DimensionPosteriors::con_previa(Some(perfil()));
    let estimacion = estado.estimacion(Dimension::Razonamiento).expect("hay previa");
    // El perfil es `f32` y la estimación `f64`, así que la comparación va con la tolerancia del
    // primero y no con la del segundo: `0.80f32` como `f64` es `0.800000011920929`.
    assert!((estimacion.mu - 0.80).abs() < 1e-6);
    assert_eq!(estimacion.confidence, 0.0);
    assert_eq!(estimacion.observaciones, 0);
    let previa = estimacion.previa.expect("la previa se publica");
    assert!((previa - 0.80).abs() < 1e-6, "y es la del perfil, no otra");
}

#[test]
fn una_dimension_sin_previa_ni_observaciones_sigue_siendo_none() {
    // El perfil sólo declara las cuatro, así que esto comprueba el caso de un perfil incompleto.
    let mut parcial = ExpertProfile::nuevo(0.5, 0.5, 0.5, 0.5);
    parcial.dimensiones.remove(&Dimension::UsoHerramientas);
    let estado = DimensionPosteriors::con_previa(Some(parcial));
    assert_eq!(estado.estimacion(Dimension::UsoHerramientas), None);
    assert!(estado.estimacion(Dimension::Codigo).is_some());
}

#[test]
fn las_observaciones_acaban_pesando_mas_que_la_previa() {
    // Es la razón de que `PESO_PREVIA` sea 3 y no 100: el perfil viene de otro banco.
    let mut estado = DimensionPosteriors::con_previa(Some(perfil()));
    for _ in 0..100 {
        estado.update(Dimension::Codigo, 0.90);
    }
    let estimacion = estado.estimacion(Dimension::Codigo).unwrap();
    // La media se va hacia 0,90 desde 0,30: con peso 3 y ~100 efectivas, queda por encima de 0,88.
    assert!(
        estimacion.mu > 0.85,
        "la media debe seguir a las observaciones, no a la previa: {}",
        estimacion.mu
    );
    assert!(estimacion.confidence > 0.9);
}

#[test]
fn el_perfil_se_usa_como_previa_y_no_se_ignora() {
    // Dos células con las mismas cero observaciones y perfiles distintos no pueden empatar.
    let buena = DimensionPosteriors::con_previa(Some(ExpertProfile::nuevo(0.9, 0.9, 0.9, 0.9)));
    let mala = DimensionPosteriors::con_previa(Some(ExpertProfile::nuevo(0.1, 0.1, 0.1, 0.1)));
    let a = buena.lower_bound(Dimension::Codigo, 0.0).unwrap();
    let b = mala.lower_bound(Dimension::Codigo, 0.0).unwrap();
    assert!(a > b);
}

#[test]
fn una_celula_se_degrada_solo_en_la_dimension_que_falla() {
    // LA PROPIEDAD EMERGENTE DEL ÓRGANO. Sin perfil por dimensión, una célula que empieza a fallar
    // en código pierde tráfico en todo. Con perfil + estimador por dimensión, pierde sólo código.
    let mut estado = DimensionPosteriors::con_previa(Some(perfil()));
    for _ in 0..200 {
        estado.update(Dimension::Codigo, 0.05); // se ha vuelto mala escribiendo
    }
    for _ in 0..200 {
        estado.update(Dimension::Razonamiento, 0.85); // sigue razonando
    }
    let codigo = estado.lower_bound(Dimension::Codigo, 1.0).unwrap();
    let razonamiento = estado.lower_bound(Dimension::Razonamiento, 1.0).unwrap();
    assert!(
        codigo < 0.2,
        "código debe haberse degradado: {codigo}"
    );
    assert!(
        razonamiento > 0.7,
        "razonamiento NO debe haberse degradado: {razonamiento}"
    );
}

#[test]
fn dos_dimensiones_no_se_contaminan() {
    let mut estado = DimensionPosteriors::new();
    for _ in 0..50 {
        estado.update(Dimension::Codigo, 1.0);
    }
    assert_eq!(estado.observaciones(Dimension::Codigo), 50);
    assert_eq!(estado.observaciones(Dimension::Razonamiento), 0);
    assert_eq!(estado.estimacion(Dimension::Razonamiento), None);
}

#[test]
fn la_incertidumbre_descuenta_en_la_cota_inferior() {
    let mut estado = DimensionPosteriors::new();
    estado.update(Dimension::Codigo, 0.9);
    let estimacion = estado.estimacion(Dimension::Codigo).unwrap();
    // Con una sola observación hay mucha sigma, así que la cota está muy por debajo de la media.
    assert!(estimacion.lower_bound(3.0) < estimacion.mu);
    assert!(estimacion.sigma > 0.05);
}

#[test]
fn la_cota_inferior_no_es_negativa() {
    // Sin el recorte, una célula con mucha incertidumbre quedaría por debajo de una sin medir.
    let estimacion = super::Estimacion {
        mu: 0.1,
        sigma: 1.0,
        confidence: 0.1,
        observaciones: 1,
        previa: None,
    };
    assert_eq!(estimacion.lower_bound(3.0), 0.0);
}

#[test]
fn un_nan_no_envenena_la_dimension() {
    let mut estado = DimensionPosteriors::con_previa(Some(perfil()));
    estado.update(Dimension::Codigo, f64::NAN);
    estado.update(Dimension::Codigo, f64::INFINITY);
    let estimacion = estado.estimacion(Dimension::Codigo).unwrap();
    assert_eq!(estimacion.observaciones, 0);
    assert!((estimacion.mu - 0.30).abs() < 1e-6, "queda la previa");
}

#[test]
fn apagar_la_previa_deja_solo_las_observaciones() {
    let mut estado = DimensionPosteriors::con_previa(Some(perfil())).con_peso_previa(0.0);
    estado.update(Dimension::Codigo, 0.9);
    let estimacion = estado.estimacion(Dimension::Codigo).unwrap();
    assert!((estimacion.mu - 0.9).abs() < 1e-9);
}

#[test]
fn un_peso_de_previa_invalido_cae_al_valor_por_omision() {
    let estado = DimensionPosteriors::new().con_peso_previa(f64::NAN);
    assert!((estado_peso(&estado) - PESO_PREVIA).abs() < 1e-9);
}

/// Extrae el peso efectivo de la previa mezclando con una previa conocida.
///
/// No hay accesor público del peso porque nadie fuera de este módulo debería leerlo; el test lo
/// deduce del resultado, que es lo que de verdad importa.
fn estado_peso(estado: &DimensionPosteriors) -> f64 {
    let mut copia = estado
        .clone()
        .con_perfil(Some(ExpertProfile::nuevo(1.0, 1.0, 1.0, 1.0)));
    copia.update(Dimension::Codigo, 0.0);
    let estimacion = copia.estimacion(Dimension::Codigo).unwrap();
    // Con una observación de 0,0 y previa 1,0: mu = peso / (peso + 1) ⇒ peso = mu / (1 - mu).
    if estimacion.mu >= 1.0 {
        return f64::INFINITY;
    }
    estimacion.mu / (1.0 - estimacion.mu)
}

#[test]
fn ordenar_pone_delante_a_la_mejor_y_deja_las_sin_medir_al_final() {
    let mut buena = DimensionPosteriors::new();
    for _ in 0..100 {
        buena.update(Dimension::Codigo, 0.9);
    }
    let mut mala = DimensionPosteriors::new();
    for _ in 0..100 {
        mala.update(Dimension::Codigo, 0.2);
    }
    let sin_medir = DimensionPosteriors::new();

    let orden = ordenar_por_dimension(
        [
            ("mala", &mala),
            ("sin-medir", &sin_medir),
            ("buena", &buena),
        ],
        Dimension::Codigo,
        1.0,
    );
    assert_eq!(orden[0].0, "buena");
    assert_eq!(orden[1].0, "mala");
    assert_eq!(orden[2].0, "sin-medir");
    assert_eq!(orden[2].1, None);
}

#[test]
fn ordenar_por_la_dimension_correcta_cambia_el_orden() {
    // Dos células especializadas: una escribe, la otra razona. El orden depende del eje, que es
    // exactamente lo que el enrutado de un solo eje no podía expresar.
    let mut escribe = DimensionPosteriors::new();
    let mut razona = DimensionPosteriors::new();
    for _ in 0..100 {
        escribe.update(Dimension::Codigo, 0.9);
        escribe.update(Dimension::Razonamiento, 0.2);
        razona.update(Dimension::Codigo, 0.2);
        razona.update(Dimension::Razonamiento, 0.9);
    }
    let por_codigo = ordenar_por_dimension(
        [("escribe", &escribe), ("razona", &razona)],
        Dimension::Codigo,
        1.0,
    );
    let por_razonamiento = ordenar_por_dimension(
        [("escribe", &escribe), ("razona", &razona)],
        Dimension::Razonamiento,
        1.0,
    );
    assert_eq!(por_codigo[0].0, "escribe");
    assert_eq!(por_razonamiento[0].0, "razona");
}

#[test]
fn dimensiones_lista_las_que_tienen_algo_que_decir() {
    let mut estado = DimensionPosteriors::new();
    assert_eq!(estado.dimensiones(), Vec::<Dimension>::new());
    estado.update(Dimension::Depuracion, 0.5);
    assert_eq!(estado.dimensiones(), vec![Dimension::Depuracion]);
    let con_perfil = DimensionPosteriors::con_previa(Some(perfil()));
    assert_eq!(con_perfil.dimensiones().len(), 4);
}
