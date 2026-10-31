//! Tests de la cascada conformal.

use super::*;
use crate::expert_profile::Dimension;

/// Construye una célula con perfil completo y un coste controlado por la latencia.
fn celula(
    id: &str,
    razonamiento: f32,
    codigo: f32,
    depuracion: f32,
    herramientas: f32,
    latencia: f64,
) -> CelulaPerfilada {
    CelulaPerfilada::nueva(
        id,
        format!("modelo-{id}"),
        crate::expert_profile::ExpertProfile::nuevo(razonamiento, codigo, depuracion, herramientas)
            .con_recursos(latencia, 1.0),
    )
}

fn requisitos_codigo() -> Requisitos {
    Requisitos::nuevos(&[(Dimension::Codigo, 0.40)])
}

/// Una cascada calibrada con confianzas repartidas de 0.05 a 1.00.
fn cascada_de_referencia() -> CascadaConformal {
    let correctas: Vec<f32> = (1..=100).map(|i| f32::from(i as u8) / 100.0).collect();
    CascadaConformal::calibrar(&correctas, 0.1)
        .unwrap_or_else(|error| panic!("la calibracion de referencia no deberia fallar: {error:?}"))
}

// ------------------------------------------------------------------ la premisa invertida

#[test]
fn el_umbral_cubre_la_cobertura_pedida_y_no_su_complemento() {
    // El encargo pedia el percentil 90 para alpha=0.1, que habria cubierto el 10 %. Este test fija la
    // direccion correcta: con 100 confianzas de 0.01 a 1.00, el umbral tiene que dejar pasar ~90.
    let cascada = cascada_de_referencia();
    let correctas: Vec<f32> = (1..=100).map(|i| f32::from(i as u8) / 100.0).collect();
    let aceptadas = correctas.iter().filter(|&&c| cascada.acepta(c)).count();
    assert_eq!(
        aceptadas, 90,
        "con alpha=0.1 tienen que pasar 90 de 100, no {aceptadas}"
    );
    assert!(
        cascada.umbral() < 0.5,
        "un umbral de {} seria el percentil 90, que es la premisa invertida",
        cascada.umbral()
    );
}

#[test]
fn el_nivel_lleva_la_correccion_de_muestra_finita() {
    // Sin el `(n + 1)` el nivel seria 0.9; con el es 0.909. La diferencia es la que hace que la
    // cobertura prometida sea alcanzable con 100 muestras.
    let cascada = cascada_de_referencia();
    assert!(
        (cascada.nivel() - 0.909).abs() < 0.001,
        "nivel {}",
        cascada.nivel()
    );
    assert_eq!(cascada.muestras(), 100);
}

#[test]
fn con_pocas_muestras_el_nivel_sube_al_maximo_y_lo_reconoce() {
    // Con 4 muestras y alpha=0.1 el nivel es ceil(5*0.9)/4 = 1.0: el cuantil es el maximo. Es la
    // correccion diciendo «con cuatro muestras no puedo prometer un 90 %».
    let cascada = CascadaConformal::calibrar(&[0.9, 0.8, 0.7, 0.6], 0.1)
        .unwrap_or_else(|e| panic!("no deberia fallar: {e:?}"));
    assert!((cascada.nivel() - 1.0).abs() < f32::EPSILON);
    assert!(
        (cascada.umbral() - 0.6).abs() < 0.001,
        "umbral {}",
        cascada.umbral()
    );
}

// ------------------------------------------------------------------ calibración

#[test]
fn sin_muestras_no_se_calibra() {
    let resultado = CascadaConformal::calibrar(&[], 0.1);
    assert_eq!(resultado, Err(ErrorCalibracion::SinMuestras));
}

#[test]
fn alpha_cero_no_vale() {
    // alpha=0 prometeria cobertura del 100 %, que ningun umbral puede dar: el máximo de las muestras
    // de calibracion no cubre la muestra siguiente.
    let resultado = CascadaConformal::calibrar(&[0.5], 0.0);
    assert!(matches!(
        resultado,
        Err(ErrorCalibracion::AlphaFueraDeRango { .. })
    ));
}

#[test]
fn alpha_uno_no_vale() {
    let resultado = CascadaConformal::calibrar(&[0.5], 1.0);
    assert!(matches!(
        resultado,
        Err(ErrorCalibracion::AlphaFueraDeRango { .. })
    ));
}

#[test]
fn una_confianza_fuera_de_rango_no_calibra() {
    let resultado = CascadaConformal::calibrar(&[0.5, 1.5], 0.1);
    assert!(matches!(
        resultado,
        Err(ErrorCalibracion::ConfianzaInvalida { .. })
    ));
}

#[test]
fn una_confianza_negativa_no_calibra() {
    let resultado = CascadaConformal::calibrar(&[-0.1], 0.1);
    assert!(matches!(
        resultado,
        Err(ErrorCalibracion::ConfianzaInvalida { .. })
    ));
}

#[test]
fn nan_no_calibra() {
    // `NaN` no cumple `(0.0..=1.0).contains`, pero se comprueba aparte para que el motivo del error
    // sea el de confianza invalida y no el de rango, y para que el test lo fije.
    let resultado = CascadaConformal::calibrar(&[f32::NAN], 0.1);
    assert!(matches!(
        resultado,
        Err(ErrorCalibracion::ConfianzaInvalida { .. })
    ));
}

#[test]
fn un_alpha_mas_pequeno_baja_el_umbral_porque_exige_mas_cobertura() {
    // La intuición ingenua —«más estricto, umbral más alto»— está al revés, y este test lo fija
    // porque fue el error que se cometió al escribirlo la primera vez.
    //
    // El umbral es la confianza **mínima para aceptar**. Aceptar con menos confianza cubre más
    // respuestas correctas. Pedir menos error (`alpha` menor) exige cubrir más, y para eso hay que
    // **bajar** el umbral, no subirlo.
    let correctas: Vec<f32> = (1..=100).map(|i| f32::from(i as u8) / 100.0).collect();
    let laxa = CascadaConformal::calibrar(&correctas, 0.20).unwrap_or_else(|e| panic!("{e:?}"));
    let estricta = CascadaConformal::calibrar(&correctas, 0.05).unwrap_or_else(|e| panic!("{e:?}"));
    assert!(
        estricta.umbral() < laxa.umbral(),
        "estricta (alpha=0.05) deberia tener umbral MENOR que laxa (alpha=0.20); \
         estricta {} laxa {}",
        estricta.umbral(),
        laxa.umbral()
    );

    // Y la consecuencia que de verdad importa: la estricta cubre más.
    let cubiertas_laxa = correctas.iter().filter(|&&c| laxa.acepta(c)).count();
    let cubiertas_estricta = correctas.iter().filter(|&&c| estricta.acepta(c)).count();
    assert!(
        cubiertas_estricta > cubiertas_laxa,
        "estricta cubre {cubiertas_estricta} y laxa {cubiertas_laxa}"
    );
    assert!(cubiertas_laxa as f32 / 100.0 >= 0.80 - 0.01);
    assert!(cubiertas_estricta as f32 / 100.0 >= 0.95 - 0.01);
}

#[test]
fn la_cobertura_es_el_complemento_de_alpha() {
    let cascada = cascada_de_referencia();
    assert!((cascada.cobertura() - 0.9).abs() < f32::EPSILON);
    assert!((cascada.alpha() - 0.1).abs() < f32::EPSILON);
}

// ------------------------------------------------------------------ aceptar y deferir

#[test]
fn una_confianza_alta_se_acepta() {
    assert!(cascada_de_referencia().acepta(1.0));
}

#[test]
fn una_confianza_baja_se_defiere() {
    let cascada = cascada_de_referencia();
    assert!(cascada.deferir(0.0));
    assert!(!cascada.acepta(0.0));
}

#[test]
fn el_umbral_exacto_se_acepta() {
    // El umbral sale de una muestra, asi que una confianza igual a el esta dentro de la cobertura
    // por construccion. Comparar con `>` dejaria fuera esa muestra y la cobertura seria menor.
    let cascada = cascada_de_referencia();
    assert!(cascada.acepta(cascada.umbral()));
}

#[test]
fn aceptar_y_deferir_son_complementarios() {
    let cascada = cascada_de_referencia();
    for milesima in 0..=100 {
        let confianza = f32::from(milesima as u8) / 100.0;
        assert_ne!(cascada.acepta(confianza), cascada.deferir(confianza));
    }
}

// ------------------------------------------------------------------ la cascada

#[test]
fn la_cascada_elige_la_barata_cuando_esta_segura() {
    let barata = celula("barata", 0.5, 0.5, 0.5, 0.5, 100.0);
    let cara = celula("cara", 0.9, 0.9, 0.9, 0.9, 5000.0);
    let cascada = cascada_de_referencia();
    let reparto = repartir_en_cascada(
        &requisitos_codigo(),
        &[barata, cara],
        &cascada,
        |_| Some(0.95),
        0.05,
    )
    .unwrap_or_else(|| panic!("las dos cumplen codigo >= 0.40"));
    assert_eq!(reparto.elegida.experto_id, "barata");
    assert!(!reparto.escalada);
    assert_eq!(reparto.saltadas(), 0);
}

#[test]
fn la_cascada_sube_cuando_la_barata_no_esta_segura() {
    let barata = celula("barata", 0.5, 0.5, 0.5, 0.5, 100.0);
    let cara = celula("cara", 0.9, 0.9, 0.9, 0.9, 5000.0);
    let cascada = cascada_de_referencia();
    // La barata no esta segura; la cara si.
    let reparto = repartir_en_cascada(
        &requisitos_codigo(),
        &[barata, cara],
        &cascada,
        |c| {
            if c.experto_id == "barata" {
                Some(0.02)
            } else {
                Some(0.99)
            }
        },
        0.05,
    )
    .unwrap_or_else(|| panic!("las dos cumplen"));
    assert_eq!(reparto.elegida.experto_id, "cara");
    assert!(reparto.escalada);
    assert_eq!(reparto.saltadas(), 1);
    assert_eq!(reparto.escalones[0].descartada, "barata");
    assert!((reparto.escalones[0].confianza - 0.02).abs() < 0.001);
}

#[test]
fn sin_ninguna_segura_se_devuelve_la_mas_capaz_en_vez_de_nada() {
    // Una cascada que se queda sin salida no es una cascada: es un rechazo. Se atiende con la que
    // mas puede y se marca como escalada para que el informe lo vea.
    let barata = celula("barata", 0.5, 0.5, 0.5, 0.5, 100.0);
    let cara = celula("cara", 0.9, 0.9, 0.9, 0.9, 5000.0);
    let cascada = cascada_de_referencia();
    let reparto = repartir_en_cascada(
        &requisitos_codigo(),
        &[barata, cara],
        &cascada,
        |_| Some(0.0),
        0.05,
    )
    .unwrap_or_else(|| panic!("las dos cumplen"));
    assert_eq!(reparto.elegida.experto_id, "cara");
    assert!(reparto.escalada);
    assert_eq!(reparto.saltadas(), 2);
}

#[test]
fn una_celula_que_no_cumple_no_entra_en_la_cascada() {
    // La cascada no puede saltarse el reparto por carencia: subir de celula no es subir de calidad si
    // la siguiente tampoco cumple el minimo.
    let floja = celula("floja", 0.9, 0.1, 0.9, 0.9, 100.0);
    let buena = celula("buena", 0.9, 0.9, 0.9, 0.9, 5000.0);
    let cascada = cascada_de_referencia();
    let reparto = repartir_en_cascada(
        &requisitos_codigo(),
        &[floja, buena],
        &cascada,
        |_| Some(1.0),
        0.05,
    )
    .unwrap_or_else(|| panic!("buena cumple codigo >= 0.40"));
    assert_eq!(reparto.elegida.experto_id, "buena");
}

#[test]
fn sin_ninguna_que_cumpla_no_hay_reparto() {
    let floja = celula("floja", 0.9, 0.1, 0.9, 0.9, 100.0);
    let resultado = repartir_en_cascada(
        &requisitos_codigo(),
        &[floja],
        &cascada_de_referencia(),
        |_| Some(1.0),
        0.05,
    );
    assert_eq!(resultado, None);
}

#[test]
fn una_confianza_desconocida_no_acepta_y_se_registra_como_cero() {
    // `None` es ausencia de dato, no un dato bajo. Se sube igual, pero el escalon guarda 0.0 para que
    // el informe no invente una confianza que nadie midio.
    let barata = celula("barata", 0.5, 0.5, 0.5, 0.5, 100.0);
    let cara = celula("cara", 0.9, 0.9, 0.9, 0.9, 5000.0);
    let reparto = repartir_en_cascada(
        &requisitos_codigo(),
        &[barata, cara],
        &cascada_de_referencia(),
        |c| {
            if c.experto_id == "barata" {
                None
            } else {
                Some(0.99)
            }
        },
        0.05,
    )
    .unwrap_or_else(|| panic!("las dos cumplen"));
    assert_eq!(reparto.elegida.experto_id, "cara");
    assert!((reparto.escalones[0].confianza - 0.0).abs() < f32::EPSILON);
}

#[test]
fn el_orden_de_las_celulas_de_entrada_no_cambia_la_eleccion() {
    // Si el resultado dependiera del orden de la lista, el reparto no seria reproducible y dos nodos
    // con el mismo catalogo elegirian distinto.
    let barata = celula("barata", 0.5, 0.5, 0.5, 0.5, 100.0);
    let cara = celula("cara", 0.9, 0.9, 0.9, 0.9, 5000.0);
    let cascada = cascada_de_referencia();
    let confianza = |c: &CelulaPerfilada| {
        if c.experto_id == "barata" {
            Some(0.02)
        } else {
            Some(0.99)
        }
    };
    let directo = repartir_en_cascada(
        &requisitos_codigo(),
        &[barata.clone(), cara.clone()],
        &cascada,
        confianza,
        0.05,
    )
    .unwrap_or_else(|| panic!("las dos cumplen"));
    let inverso = repartir_en_cascada(
        &requisitos_codigo(),
        &[cara, barata],
        &cascada,
        confianza,
        0.05,
    )
    .unwrap_or_else(|| panic!("las dos cumplen"));
    assert_eq!(directo.elegida.experto_id, inverso.elegida.experto_id);
}

#[test]
fn tres_celulas_suben_escalones_en_orden_de_coste() {
    let c1 = celula("c1", 0.5, 0.5, 0.5, 0.5, 10.0);
    let c2 = celula("c2", 0.7, 0.7, 0.7, 0.7, 100.0);
    let c3 = celula("c3", 0.9, 0.9, 0.9, 0.9, 1000.0);
    let reparto = repartir_en_cascada(
        &requisitos_codigo(),
        &[c3, c1, c2],
        &cascada_de_referencia(),
        |c| match c.experto_id.as_str() {
            "c1" => Some(0.01),
            "c2" => Some(0.02),
            _ => Some(0.99),
        },
        0.05,
    )
    .unwrap_or_else(|| panic!("las tres cumplen"));
    assert_eq!(reparto.elegida.experto_id, "c3");
    assert_eq!(reparto.saltadas(), 2);
    assert_eq!(reparto.escalones[0].descartada, "c1");
    assert_eq!(reparto.escalones[1].descartada, "c2");
}

#[test]
fn la_cobertura_prometida_se_cumple_sobre_un_banco_que_cumple_la_hipotesis() {
    // La garantia conformal dice: si las correctas de produccion vienen de la misma distribucion que
    // la calibracion, al menos `1 - alpha` de ellas quedan por encima del umbral. Se comprueba sobre
    // una muestra distinta de la de calibracion, que es lo unico que la garantia promete.
    let calibracion: Vec<f32> = (1..=200).map(|i| f32::from(i as u8) / 200.0).collect();
    let cascada = CascadaConformal::calibrar(&calibracion, 0.1)
        .unwrap_or_else(|e| panic!("no deberia fallar: {e:?}"));
    // Misma rejilla desplazada media unidad: es otra muestra, no la misma.
    let produccion: Vec<f32> = (0..200)
        .map(|i| (f32::from(i as u8) + 0.5) / 200.0)
        .collect();
    let cubiertas = produccion.iter().filter(|&&c| cascada.acepta(c)).count();
    let cobertura = cubiertas as f32 / produccion.len() as f32;
    assert!(
        cobertura >= 0.85,
        "cobertura {cobertura} por debajo del 85 % con alpha=0.1 y 200 muestras"
    );
}

// # El artefacto real
//
// Los tests de arriba usan curvas inventadas para poder razonar sobre ellas. Estos dos cargan el
// fichero que de verdad se despliega (`examples/calibration-isotonic.json`, generado por
// `scripts/probe-calibration.py`) y comprueban dos cosas que un test con datos sinteticos no puede
// comprobar: que el JSON que escribe Python **se lee** en Rust, y que la curva que se despliega tiene
// el signo correcto sobre las confianzas que de verdad aparecen.

/// Carga la curva que se despliega.
fn calibrador_desplegado() -> CalibradorIsotonico {
    let ruta = std::path::Path::new(env!("CARGO_MANIFEST_DIR"))
        .join("../../../examples/calibration-isotonic.json");
    let texto = std::fs::read_to_string(&ruta).unwrap_or_else(|error| {
        panic!(
            "no se pudo leer {}: {error}. Regeneralo con `python scripts/probe-calibration.py`",
            ruta.display()
        )
    });
    serde_json::from_str(&texto).unwrap_or_else(|error| {
        panic!("el artefacto desplegado no es un calibrador valido: {error}")
    })
}

#[test]
fn el_artefacto_desplegado_se_lee_en_rust_y_es_monotono() {
    let calibrador = calibrador_desplegado();
    assert!(
        calibrador.tramos() >= 2,
        "una curva con menos de dos tramos no transforma nada"
    );
    let mut anterior = f32::INFINITY;
    for paso in 0..=1000 {
        let confianza = paso as f32 / 1000.0;
        let actual = calibrador.probabilidad_de_error(confianza);
        assert!(
            actual <= anterior + 1e-6,
            "el artefacto desplegado no es monotono en {confianza}: {anterior} -> {actual}"
        );
        anterior = actual;
    }
}

#[test]
fn el_artefacto_calibrado_acepta_lo_seguro_y_difiere_lo_dudoso() {
    let calibrador = calibrador_desplegado();
    // alpha = 0,10 exige una probabilidad de error por debajo del 10 %.
    let cascada = CascadaCalibrada::nueva(calibrador, 0.10).expect("alpha valido");
    // Una confianza muy alta tiene que quedar por debajo del limite. El 0,995 no es arbitrario: con
    // `alpha = 0,10` el tramo mas exigente de la curva desplegada empieza en 0,9901, asi que 0,99 se
    // queda **por debajo** y P(error) todavia vale 0,2222. Ese detalle es justo el hallazgo que
    // documenta `el_alpha_alcanzable_lo_fija_el_mejor_tramo`.
    assert!(
        cascada.acepta(0.995),
        "una confianza de 0,995 con P(error) {} no puede diferirse",
        cascada.probabilidad_de_error(0.995)
    );
    // Una confianza baja, en cambio, si.
    assert!(
        cascada.deferir(0.30),
        "una confianza de 0,30 con P(error) {} no puede aceptarse",
        cascada.probabilidad_de_error(0.30)
    );
}

#[test]
fn el_alpha_alcanzable_lo_fija_el_mejor_tramo() {
    // # El hallazgo que este test fija
    //
    // Con `alpha = 0,10` la curva desplegada solo acepta confianzas por encima de 0,9901: por debajo
    // de ahi la probabilidad de error medida sigue siendo 0,2222. Es decir, **el alpha del 10 % es
    // inalcanzable para esta poblacion**, y una cascada que lo exigiera escalaria casi siempre.
    //
    // Eso explica el dano medido en la segunda oportunidad sin necesidad de suponer un error de
    // codigo: el umbral estaba por debajo del error real de todas las celulas, de modo que la cascada
    // subia tambien cuando la barata ya habia acertado. Lo que este test impide es volver a elegir un
    // alpha sin mirar cual es alcanzable.
    let calibrador = calibrador_desplegado();
    let minimo = (0..=1000)
        .map(|paso| calibrador.probabilidad_de_error(paso as f32 / 1000.0))
        .fold(f32::INFINITY, f32::min);
    let cascada = CascadaCalibrada::nueva(calibrador, minimo.max(1e-6)).expect("alpha");
    assert!(
        cascada.acepta(1.0),
        "con alpha igual al minimo alcanzable ({minimo}) la confianza maxima tiene que aceptarse"
    );
    let estricta = CascadaCalibrada::nueva(cascada.calibrador().clone(), 0.10).expect("alpha");
    assert!(
        estricta.probabilidad_de_error(0.95) > 0.10,
        "el hallazgo documentado es que 0,95 de confianza todavia erra mas del 10 %"
    );
}

#[test]
fn subir_alpha_solo_puede_aceptar_mas() {
    let calibrador = calibrador_desplegado();
    let estricta = CascadaCalibrada::nueva(calibrador.clone(), 0.05).expect("alpha");
    let laxa = CascadaCalibrada::nueva(calibrador, 0.40).expect("alpha");
    for paso in 0..=100 {
        let confianza = paso as f32 / 100.0;
        if estricta.acepta(confianza) {
            assert!(
                laxa.acepta(confianza),
                "con alpha 0,40 se acepta menos que con 0,05 en confianza {confianza}: la \
                 comparacion esta invertida"
            );
        }
    }
}
