# ADR 0152 · Un puerto fijo dentro del rango efímero no es un puerto cerrado

- **Estado**: aceptado
- **Fecha**: 2026-11-09
- **Ronda**: 87
- **Reglas**: R9, R1

## Contexto

En la primera pasada del gate de esta ronda falló un test de Rust que no tiene nada que ver con lo
que la ronda cambia:

```text
un_anuncio_de_gossip_hace_que_el_router_conozca_al_par ... FAILED
assertion `left == right` failed
  left: 200
 right: 502
cuerpo: {"backend":"falso",…,"served_by":"par","text":"Hola",…}
```

El `200` no venía del código bajo prueba. Venía de **otro test**.

## La causa

El test anunciaba un par al puerto **65000** a pelo, con este razonamiento escrito en el propio
comentario:

> «Falla con 502 porque el puerto **65000 no existe**».

El puerto 65000 está dentro del **rango efímero de Windows, 49152–65535**. Una docena de tests del
mismo binario hacen `TcpListener::bind(("127.0.0.1", 0))` para levantar pares falsos, y el sistema
operativo puede asignarles **exactamente** 65000. Cuando coincidía:

1. el reenvío «a un puerto cerrado» conectaba con el par falso de **otro** test;
2. ese par contestaba `200` con su JSON de siempre (`"backend":"falso"`, `"text":"Hola"`);
3. el test recibía 200 donde esperaba 502.

El test no fallaba por el código de reenvío. Fallaba **porque otro test tenía su puerto**.

## Opciones consideradas

| opción | motivo del descarte |
| --- | --- |
| **A** · reintentar el test hasta que pase | convierte un fallo real en un fallo escondido; R9 lo prohíbe |
| **B** · marcarlo `#[ignore]` | idem: R9 dice que un test inestable **se arregla**, no se marca |
| **C** · subir el número a uno fuera del rango efímero | por encima de 65535 no hay puertos; por debajo de 49152 hace falta privilegio o choca con servicios reales. No existe un puerto fijo seguro |
| **D** · reservar un puerto y soltarlo antes de la petición (`puerto_sin_nadie()`) | deja la misma ventana: entre el `drop` y el reenvío, otro `bind(0)` puede llevarse el número |
| **E** · **retener** el puerto con un par que acepta y cierra sin hablar HTTP | **elegida** |

## La decisión

```rust
fn puerto_que_cierra_sin_hablar() -> u16 {
    let listener = std::net::TcpListener::bind(("127.0.0.1", 0)).expect("bind del par mudo");
    let puerto = listener.local_addr().expect("dirección del par mudo").port();
    std::thread::spawn(move || {
        for stream in listener.incoming() {
            drop(stream);
        }
    });
    puerto
}
```

Tres propiedades que lo hacen determinista:

| propiedad | qué garantiza |
| --- | --- |
| el puerto lo elige el SO y **este** test lo retiene | ningún otro test puede recibir ese número |
| se acepta y se cierra **sin escribir** | el cliente ve EOF antes de las cabeceras: el reenvío falla siempre |
| no se espera el `forward_timeout` de 60 s | el fallo es inmediato, el test tarda 0,23 s |

El puerto sigue ocupado hasta que el proceso de test termina. Es una fuga deliberada y acotada: el
proceso dura segundos y el sistema operativo lo recicla al salir.

## Verificación

```bash
cargo test -p hecate_node --test ingress     # 5 corridas seguidas
```

| corrida | resultado |
| --- | --- |
| 1 | 45 passed; 0 failed — 2,39 s |
| 2 | 45 passed; 0 failed — 2,38 s |
| 3 | 45 passed; 0 failed — 2,48 s |
| 4 | 45 passed; 0 failed — 2,29 s |
| 5 | 45 passed; 0 failed — 2,32 s |

## Consecuencias

- **R9 se cumple sin marcar nada**: el test no se salta, se arregla, y se demuestra con cinco
  corridas. Un `#[ignore]` habría dejado el fallo latente para quien lo reintrodujera.
- Los otros cuatro usos de `65000` en el mismo fichero **no se tocan**: solo ponen un número en un
  anuncio que nunca se marca, así que no hay carrera. La trampa está documentada en el helper para
  que nadie la reintroduzca copiando.
- La lección general: **«este puerto está cerrado» no se escribe, se construye.** Un número fijo
  dentro del rango efímero no está cerrado: está a la espera de que alguien lo reciba.
