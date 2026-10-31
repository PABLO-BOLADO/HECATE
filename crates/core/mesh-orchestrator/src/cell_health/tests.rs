//! Tests de la salud de la célula.

use super::*;

fn metricas(cpu: f64, memoria: f64) -> HostMetrics {
    HostMetrics {
        cpu_utilization: cpu,
        memory_utilization: memoria,
        contention: 0.0,
        available_gb: 8.0,
        process_cpu: 0.0,
        process_ram: 0.0,
        sampled_unix_ms: 0,
    }
}

// ------------------------------------------------------------------ la traducción desde HostMetrics

#[test]
fn la_salud_se_construye_con_lo_que_ya_se_mide() {
    let salud = CellHealth::desde_host_metrics(&metricas(0.20, 0.40), 60);
    assert!((salud.cpu_load - 0.20).abs() < 0.001);
    assert!((salud.ram_free_pct - 0.60).abs() < 0.001);
    assert_eq!(salud.uptime_s, 60);
}

#[test]
fn los_sensores_que_faltan_quedan_en_none_y_no_se_inventan() {
    // `HostMetrics` no trae VRAM ni temperatura. Rellenarlas con un valor inventado seria el defecto
    // que este prompt persigue: un dato que parece medido y no lo esta.
    let salud = CellHealth::desde_host_metrics(&metricas(0.1, 0.1), 0);
    assert_eq!(salud.vram_free_pct, None);
    assert_eq!(salud.temperature_c, None);
}

#[test]
fn los_sensores_se_pueden_anadir_despues() {
    let salud =
        CellHealth::desde_host_metrics(&metricas(0.1, 0.1), 0).con_sensores(Some(0.5), Some(70.0));
    assert_eq!(salud.vram_free_pct, Some(0.5));
    assert_eq!(salud.temperature_c, Some(70.0));
}

#[test]
fn una_utilizacion_fuera_de_rango_se_acota() {
    // Un `HostMetrics` con cpu 1.5 por error no debe producir un score negativo.
    let salud = CellHealth::desde_host_metrics(&metricas(1.5, -0.5), 0);
    assert!(salud.cpu_load <= 1.0);
    assert!(salud.ram_free_pct <= 1.0);
    assert!((0.0..=1.0).contains(&salud.health_score()));
}

// ------------------------------------------------------------------ el score y los márgenes

#[test]
fn una_celula_sana_tiene_score_uno() {
    assert!((CellHealth::sana().health_score() - 1.0).abs() < 0.001);
}

#[test]
fn el_score_es_el_minimo_de_los_margenes_y_no_la_media() {
    // CPU libre al 100 % pero VRAM al 10 %: la media daria 0.55 y diria que esta medio bien. El
    // minimo dice 0.10, que es la verdad: no cabe el modelo.
    let salud = CellHealth::nuevo(0.0, 1.0, Some(0.10), Some(45.0), 0);
    assert!((salud.health_score() - 0.10).abs() < 0.001);
}

#[test]
fn la_cpu_al_mitad_da_score_medio() {
    let salud = CellHealth::nuevo(0.5, 1.0, Some(1.0), Some(45.0), 0);
    assert!((salud.health_score() - 0.5).abs() < 0.001);
}

#[test]
fn sin_sensores_de_vram_ni_temperatura_no_se_penaliza() {
    // Un portatil sin termometro no es una celula de segunda clase.
    let con = CellHealth::nuevo(0.2, 0.9, Some(1.0), Some(45.0), 0);
    let sin = CellHealth::nuevo(0.2, 0.9, None, None, 0);
    assert!((con.health_score() - sin.health_score()).abs() < 0.001);
}

#[test]
fn por_debajo_de_la_temperatura_de_degradacion_el_margen_es_uno() {
    // Un nodo a 40 C no es mejor que uno a 60 C: por debajo del umbral no se premia bajar mas.
    for temperatura in [30.0, 45.0, 60.0, 85.0] {
        let salud = CellHealth::nuevo(0.0, 1.0, Some(1.0), Some(temperatura), 0);
        assert!((salud.margen_de_temperatura() - 1.0).abs() < 0.001);
    }
}

#[test]
fn a_la_temperatura_critica_el_margen_es_cero() {
    let salud = CellHealth::nuevo(0.0, 1.0, Some(1.0), Some(TEMPERATURA_CRITICA_C), 0);
    assert!(salud.margen_de_temperatura() < 0.001);
}

#[test]
fn la_temperatura_degrada_de_forma_lineal_entre_los_dos_umbrales() {
    let medio = f32::midpoint(TEMPERATURA_DEGRADACION_C, TEMPERATURA_CRITICA_C);
    let salud = CellHealth::nuevo(0.0, 1.0, Some(1.0), Some(medio), 0);
    assert!(
        (salud.margen_de_temperatura() - 0.5).abs() < 0.01,
        "margen {}",
        salud.margen_de_temperatura()
    );
}

#[test]
fn la_temperatura_manda_sobre_la_cpu_libre() {
    // CPU perfecta y 94 C: el score lo fija el termico, que es lo que va a fallar.
    let salud = CellHealth::nuevo(0.0, 1.0, Some(1.0), Some(94.0), 0);
    assert!(salud.health_score() < 0.2, "score {}", salud.health_score());
}

// ------------------------------------------------------------------ los factores

#[test]
fn el_factor_de_calidad_es_el_score() {
    let salud = CellHealth::nuevo(0.4, 1.0, Some(1.0), Some(45.0), 0);
    assert!((salud.factor_de_calidad() - 0.6).abs() < 0.001);
}

#[test]
fn una_celula_critica_no_llega_a_cero() {
    // Con dos celulas igual de degradadas, un factor cero dejaria al router sin ninguna que elegir.
    let salud = CellHealth::nuevo(1.0, 0.0, Some(0.0), Some(99.0), 0);
    assert!((salud.factor_de_calidad() - SUELO_DEL_FACTOR).abs() < 0.001);
}

#[test]
fn el_factor_de_latencia_es_el_inverso_del_score() {
    let salud = CellHealth::nuevo(0.5, 1.0, Some(1.0), Some(45.0), 0);
    assert!((salud.factor_de_latencia() - 2.0).abs() < 0.01);
}

#[test]
fn el_factor_de_latencia_esta_acotado() {
    // Sin tope, una celula al 0.1 % daria 1000x y los calculos de coste desbordarian el sentido.
    let salud = CellHealth::nuevo(1.0, 0.0, Some(0.0), Some(99.0), 0);
    assert!(salud.factor_de_latencia() <= 20.0);
}

#[test]
fn una_celula_sana_no_multiplica_ni_su_calidad_ni_su_latencia() {
    let salud = CellHealth::sana();
    assert!((salud.factor_de_calidad() - 1.0).abs() < 0.001);
    assert!((salud.factor_de_latencia() - 1.0).abs() < 0.001);
}

// ------------------------------------------------------------------ la aritmética del ticket

#[test]
fn dos_celulas_identicas_con_salud_uno_y_medio_pesa_el_doble_la_sana() {
    // El ticket pedia que la sana se eligiera «~3x mas». Con multiplicacion lineal, mu * 1.0 frente a
    // mu * 0.5 da **exactamente 2x**, no 3x. Este test fija la aritmetica real: el 3x del encargo no
    // sale de multiplicar la calidad por la salud, y publicar un 3x seria inventarlo.
    let mu = 0.8;
    let sana = CellHealth::sana();
    let enferma = CellHealth::nuevo(0.5, 1.0, Some(1.0), Some(45.0), 0);

    let calidad_sana = mu * f64::from(sana.factor_de_calidad());
    let calidad_enferma = mu * f64::from(enferma.factor_de_calidad());
    let ratio = calidad_sana / calidad_enferma;

    assert!(
        (ratio - 2.0).abs() < 0.01,
        "el cociente es {ratio}, y el ticket pedia 3"
    );
}

#[test]
fn el_cociente_entre_una_sana_y_una_enferma_es_el_inverso_de_la_salud() {
    // La propiedad general que si se sostiene: con la misma mu, el cociente de calidades esperadas es
    // 1/salud. Es lo que hace que el orden del router refleje la salud sin inventar una escala.
    for salud in [0.25, 0.5, 0.75] {
        let celula = CellHealth::nuevo(1.0 - salud, 1.0, Some(1.0), Some(45.0), 0);
        let cociente = 1.0 / f64::from(celula.factor_de_calidad());
        assert!((cociente - f64::from(1.0 / salud)).abs() < 0.01);
    }
}

// ------------------------------------------------------------------ crítica y motivo

#[test]
fn una_celula_a_temperatura_critica_es_critica() {
    let salud = CellHealth::nuevo(0.0, 1.0, Some(1.0), Some(96.0), 0);
    assert!(salud.critica());
}

#[test]
fn una_celula_recien_arrancada_no_es_critica() {
    // Un nodo recien reiniciado esta frio de cache, no enfermo. Penalizar el uptime bajo haria que
    // perdiera trafico justo cuando esta mas libre.
    let salud = CellHealth::nuevo(0.0, 1.0, Some(1.0), Some(45.0), 0);
    assert!(!salud.critica());
}

#[test]
fn una_celula_saturada_de_cpu_se_reporta() {
    let salud = CellHealth::nuevo(0.95, 1.0, Some(1.0), Some(45.0), 0);
    assert!(salud.motivo().is_some());
    assert!(salud.motivo().unwrap_or_default().contains("cpu"));
}

#[test]
fn una_celula_con_la_vram_llena_se_reporta() {
    let salud = CellHealth::nuevo(0.1, 0.9, Some(0.05), Some(45.0), 0);
    assert!(salud.motivo().unwrap_or_default().contains("vram"));
}

#[test]
fn una_celula_sana_no_tiene_motivo() {
    assert_eq!(CellHealth::sana().motivo(), None);
}

#[test]
fn el_motivo_de_temperatura_gana_a_los_demas() {
    // Si hay 95 C y ademas la CPU esta alta, lo que importa es que puede no terminar.
    let salud = CellHealth::nuevo(0.95, 0.05, Some(0.05), Some(96.0), 0);
    assert!(salud.motivo().unwrap_or_default().contains("temperatura"));
}
