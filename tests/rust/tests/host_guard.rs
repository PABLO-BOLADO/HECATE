//! Regresiones del guardián de host con la política del ADR 0002.
//!
//! # El defecto que estas pruebas cierran
//!
//! El guardián medía **una** carga: el uso de CPU del sistema. Con esa cifra sola no puede
//! distinguir dos situaciones que exigen decisiones distintas:
//!
//! * el usuario está trabajando y el sistema va al 80 % → hay que ceder;
//! * **la propia IA local** acapara un núcleo y el sistema va al 20 % → también hay que
//!   ceder, pero el guardián no lo veía.
//!
//! La segunda es la que producía el fallo: un nodo con 16 núcleos podía servir con el
//! proceso clavado al 90 % de uno solo, porque el porcentaje del sistema es una media y una
//! media esconde el acaparamiento. La política pasa a mirar el sistema **y** el proceso, con
//! umbrales distintos para cada uno.
//!
//! Ver `docs/adr/0002-host-guarantee.md`.

#![allow(clippy::unwrap_used, clippy::expect_used, clippy::panic)]
// El punto medio entre los dos umbrales de memoria se calcula aquí sobre constantes de
// política que están en `[0, 1]`: no hay desbordamiento posible y `f64::midpoint` no está
// disponible con la MSRV del proyecto.
#![allow(clippy::manual_midpoint)]

use mesh_orchestrator::{
    DEFAULT_CPU_THRESHOLD, DEFAULT_MEMORY_PAUSE_THRESHOLD, DEFAULT_MEMORY_THRESHOLD,
    DEFAULT_PAUSE_THRESHOLD, DEFAULT_PROCESS_CPU_THRESHOLD, HostMetrics, HostResourceGuard,
    ThrottleAction,
};

/// Muestra con las cuatro señales del ADR 0002.
fn sample(system_cpu: f64, system_ram: f64, process_cpu: f64) -> HostMetrics {
    HostMetrics::new(system_cpu, system_ram).with_process(process_cpu, 0.0)
}

#[test]
fn a_process_that_hogs_the_cpu_degrades_even_on_an_idle_host() {
    // La regresión central del ADR 0002: sistema tranquilo, proceso acaparando.
    // Antes: `Continue` (el sistema iba al 20 %). Después: `Downgrade`.
    let guard = HostResourceGuard::default();
    let action = guard.evaluate(&sample(0.20, 0.30, DEFAULT_PROCESS_CPU_THRESHOLD + 0.15));

    assert_eq!(action.kind(), "downgrade", "{}", action.reason());
    assert!(
        action.reason().contains("proceso"),
        "el motivo debe decir que el que acapara es este proceso: {}",
        action.reason()
    );
    assert!(!action.stops_service(), "degradar no es detener");
}

#[test]
fn the_process_signal_alone_never_pauses_the_node() {
    // Un proceso que se acapara a sí mismo se corrige degradando; detener el servicio sería
    // una reacción desproporcionada al problema que el propio guardián puede resolver.
    let guard = HostResourceGuard::default();
    let action = guard.evaluate(&sample(0.10, 0.20, 1.0));
    assert_eq!(action.kind(), "downgrade", "{}", action.reason());
    assert!(!action.stops_service());
}

#[test]
fn system_cpu_pauses_above_its_own_threshold_and_degrades_below_it() {
    let guard = HostResourceGuard::default();

    // Justo en el umbral no se pausa: los umbrales son estrictos (`>`), y un host que toca
    // el 85 % exacto entra en degradación, no en pausa.
    let at_threshold = guard.evaluate(&sample(DEFAULT_PAUSE_THRESHOLD, 0.20, 0.0));
    assert_eq!(
        at_threshold.kind(),
        "downgrade",
        "{}",
        at_threshold.reason()
    );

    let above = guard.evaluate(&sample(DEFAULT_PAUSE_THRESHOLD + 0.01, 0.20, 0.0));
    assert_eq!(above.kind(), "pause", "{}", above.reason());
}

#[test]
fn system_ram_pauses_before_the_machine_swaps() {
    // La memoria tiene techo de pausa propio: llenar la RAM congela el escritorio, cosa que
    // llenar un núcleo no hace.
    let guard = HostResourceGuard::default();
    let above = guard.evaluate(&sample(0.10, DEFAULT_MEMORY_PAUSE_THRESHOLD + 0.01, 0.0));
    assert_eq!(above.kind(), "pause", "{}", above.reason());
    assert!(
        above.reason().contains("memoria"),
        "el motivo debe nombrar la memoria: {}",
        above.reason()
    );

    // Entre el umbral de degradación y el de pausa, sólo se degrada.
    let middle = (DEFAULT_MEMORY_THRESHOLD + DEFAULT_MEMORY_PAUSE_THRESHOLD) / 2.0;
    let below = guard.evaluate(&sample(0.10, middle, 0.0));
    assert_eq!(below.kind(), "downgrade", "{}", below.reason());
}

#[test]
fn the_default_thresholds_are_the_ones_the_adr_declares() {
    // Si alguien mueve un umbral para que un test de la garantía «pase», esto lo dice. No es
    // un test de comportamiento: es el contrato del ADR escrito en código.
    assert!((DEFAULT_CPU_THRESHOLD - 0.70).abs() < 1e-12);
    assert!((DEFAULT_PAUSE_THRESHOLD - 0.85).abs() < 1e-12);
    assert!((DEFAULT_MEMORY_THRESHOLD - 0.80).abs() < 1e-12);
    assert!((DEFAULT_MEMORY_PAUSE_THRESHOLD - 0.90).abs() < 1e-12);
    assert!((DEFAULT_PROCESS_CPU_THRESHOLD - 0.60).abs() < 1e-12);
    assert!(HostResourceGuard::default().validate().is_ok());
}

#[test]
fn the_process_threshold_can_be_disabled_to_restore_the_old_policy() {
    // Volver a la política de sólo-sistema tiene que ser una decisión explícita, no un
    // efecto colateral: con el umbral en 1,0 la señal de proceso no dispara nunca porque
    // `process_cpu` está acotado a `[0, 1]`.
    let guard = HostResourceGuard::default().with_process_cpu_threshold(1.0);
    assert_eq!(
        guard.evaluate(&sample(0.20, 0.30, 1.0)),
        ThrottleAction::Continue
    );
}

#[test]
fn an_idle_host_continues_with_every_signal_at_zero() {
    let guard = HostResourceGuard::default();
    assert_eq!(
        guard.evaluate(&HostMetrics::idle()),
        ThrottleAction::Continue
    );
    assert!((HostMetrics::idle().system_cpu()).abs() < 1e-12);
    assert!((HostMetrics::idle().system_ram()).abs() < 1e-12);
    assert!((HostMetrics::idle().process_cpu).abs() < 1e-12);
    assert!((HostMetrics::idle().process_ram).abs() < 1e-12);
}

#[test]
fn an_incoherent_memory_ladder_is_rejected() {
    // El techo de pausa de memoria tiene que estar por encima de su umbral de degradación,
    // por el mismo motivo que el de CPU.
    let guard = HostResourceGuard::default().with_memory_pause_threshold(0.50);
    assert!(
        guard.validate().is_err(),
        "0,50 no puede ser el techo de pausa con degradación en 0,80"
    );
}

#[test]
fn the_dual_guard_disagrees_with_the_old_single_signal_policy() {
    // La diferencia entre la política anterior y la del ADR 0002, sobre las muestras donde
    // importa. La política vieja se reconstruye aquí de forma explícita —umbrales antiguos,
    // sin techo de pausa de memoria y sin señal de proceso— para que la comparación sea
    // ejecutable y no una afirmación del documento.
    let old = HostResourceGuard::new(0.70, 0.80, 0.92, 0.10)
        .with_memory_pause_threshold(1.0)
        .with_process_cpu_threshold(1.0);
    let new = HostResourceGuard::default();

    let cases = [
        // Este proceso acapara un núcleo en un equipo de 16: la media del sistema no lo ve.
        (0.20, 0.30, 0.80),
        // Memoria entre el 90 % y el 92 %: la política vieja sólo degradaba.
        (0.10, 0.91, 0.00),
        // CPU del sistema entre 0,85 y 0,92: la vieja degradaba, la nueva pausa.
        (0.86, 0.20, 0.00),
    ];

    for (cpu, ram, process_cpu) in cases {
        let metrics = sample(cpu, ram, process_cpu);
        let before = old.evaluate(&metrics);
        let after = new.evaluate(&metrics);
        assert_ne!(
            before.kind(),
            after.kind(),
            "en ({cpu}, {ram}, {process_cpu}) las dos políticas deciden lo mismo ({}) y este caso \
             no demuestra el ADR 0002",
            before.kind()
        );
    }
}
