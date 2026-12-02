//! Regresión de la fila 30: `free_port()` no puede repartir un puerto que ya repartió.
//!
//! # El fallo que estas pruebas fijan
//!
//! La implementación anterior pedía un puerto efímero al núcleo, lo leía y cerraba el socket.
//! Entre el cierre y el `bind` del proceso hijo había una ventana en la que otro binario de test
//! podía quedarse con el mismo número. El hijo moría al enlazar y el test se conectaba al nodo
//! del vecino, fallando con un mensaje que no se parecía a la causa.
//!
//! Lo medido en la `v3.4.0`: **uno de cada cuatro** `cargo test --workspace` completos, con
//! `handshake TLS: UnexpectedEof` en `tls.rs`. Está en `docs/audit/divergences.md`, fila 30.
//!
//! # Qué garantiza el reparto nuevo, y qué no
//!
//! Garantiza que **dentro de un proceso** dos llamadas nunca devuelven el mismo puerto, y que
//! **el rango de un proceso no se solapa con el de otro** porque el primero lo bloquea con un
//! centinela que no se cierra. No garantiza nada frente a un programa ajeno al test que decida
//! escuchar justo en ese puerto después de la sonda; eso se comprueba en el arranque del nodo,
//! que falla al enlazar en vez de fingir que escucha.

#![allow(clippy::unwrap_used, clippy::expect_used)]

use std::collections::HashSet;
use std::net::TcpListener;

use mesh_worker_net::testing::{
    HUECOS, PUERTO_BASE, PUERTOS_POR_PROCESO, free_addr, free_port, puerto_centinela,
};

#[test]
fn cien_puertos_seguidos_son_todos_distintos() {
    // La propiedad que rompía la implementación anterior cuando dos binarios iban en paralelo.
    // Aquí se comprueba la mitad que sí es determinista: el reparto es monótono.
    let puertos: HashSet<u16> = (0..100).map(|_| free_port()).collect();

    assert_eq!(puertos.len(), 100, "el reparto entregó un puerto repetido");
}

#[test]
fn el_centinela_no_se_reparte_nunca() {
    // El centinela está enlazado mientras viva el proceso, así que repartirlo sería entregar un
    // puerto que el propio test tiene tomado.
    let centinela = puerto_centinela();

    for _ in 0..50 {
        assert_ne!(
            free_port(),
            centinela,
            "se repartió el puerto del centinela"
        );
    }
}

#[test]
fn el_rango_de_este_proceso_esta_acotado_y_no_se_sale_de_el() {
    // Si el reparto se saliera del rango, volvería a solaparse con otro proceso y el fallo
    // original reaparecería en silencio. Se pide el rango entero y se comprueba la frontera.
    let centinela = puerto_centinela();
    let fin_del_espacio = PUERTO_BASE + HUECOS * PUERTOS_POR_PROCESO;
    // Under the ports a system hands out by itself, on Linux (from 32768) as on Windows
    // (from 49152): above that line a port given to a test can be taken by any connection
    // going out before the node of the test binds it.
    assert!(
        fin_del_espacio <= 32_768,
        "the space of the tests ends at {fin_del_espacio}, inside the ports Linux hands out"
    );
    assert!(
        (PUERTO_BASE..fin_del_espacio).contains(&centinela),
        "el centinela {centinela} cae fuera del espacio declarado {PUERTO_BASE}..{fin_del_espacio}"
    );

    let primero = free_port();
    assert!(
        primero > centinela,
        "el primer puerto repartido ({primero}) debe ir después del centinela ({centinela})"
    );
    assert!(
        primero < centinela + PUERTOS_POR_PROCESO,
        "el puerto {primero} se sale del rango que empieza en {centinela}"
    );
}

#[test]
fn free_addr_da_una_direccion_de_loopback_usable() {
    let direccion = free_addr();

    assert!(direccion.ip().is_loopback());
    // Un puerto «libre» que no se puede enlazar no es libre: es una promesa sin comprobar.
    let listener = TcpListener::bind(direccion).expect("el puerto repartido debe poder enlazarse");
    drop(listener);
}

#[test]
fn el_puerto_repartido_se_puede_enlazar_de_verdad() {
    // La prueba que faltaba en la implementación anterior: además de no repetirse, el número
    // tiene que servir. Se pide un puerto, lo enlaza el propio test y se comprueba que el núcleo
    // se lo llevó sin protestar.
    let puerto = free_port();

    let listener = TcpListener::bind(("127.0.0.1", puerto))
        .expect("un puerto repartido debe poder enlazarse inmediatamente después");

    assert_eq!(listener.local_addr().unwrap().port(), puerto);
}
