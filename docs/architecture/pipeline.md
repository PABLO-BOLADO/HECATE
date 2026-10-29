# El pipeline por capas

> **Este documento empieza corrigiendo la premisa que lo motivó.** El ticket que lo encargó
> decía: «`plan_swarm` sabe repartir capas y `forward_levels` sabe ejecutarlas, pero **el
> ingress no los encadena**. Arrancar el binario da un enrutador, no un pipeline.» La segunda
> frase es **falsa**, y la evidencia está en el propio repositorio.

---

## 1. La corrección, con evidencia

El encadenamiento por capas **está implementado y funciona desde la `v0.4.0`**. Cuatro
piezas, todas en el árbol de `v2.4.0` (`ad50484`):

| Pieza | Dónde | Qué hace |
| --- | --- | --- |
| **El worker reenvía** | `crates/core/mesh-worker-net/src/worker.rs:727` | Tras ejecutar su fragmento consulta `routing[layer_end + 1]`. Si hay destino, **reenvía las activaciones** en una trama nueva y devuelve lo que conteste la cadena |
| **La tabla se construye desde el plan** | `crates/core/mesh-orchestrator/src/lib.rs:478` (`rewire`) | Recorre la ruta y escribe en cada nodo `tabla[segmento.last + 1] = dirección_del_siguiente` |
| **Hay entrada al pipeline** | `crates/core/mesh-orchestrator/src/lib.rs:744` (`Cluster::forward`) | Toma la cabeza de la ruta y le manda la primera trama con `next_layer = first_layer` |
| **La CLI ya lo permite** | `crates/core/hecate-node/src/main.rs:459` (`parse_route`) | `serve --layers 0-3 --route 4=host:port` configura el salto a mano. Documentado en la ayuda, línea 160 |

Y hay una prueba que lo demuestra desde antes de este documento:
`cluster_serves_a_full_pipeline` (`crates/core/mesh-orchestrator/src/lib.rs:903`) ejecuta un
plan de 12 capas sobre dos nodos y **exige** que la traza sea `["a", "b"]` — es decir, que la
petición haya atravesado los dos.

**Lo que no existía era la prueba a nivel de binario y este documento.** La afirmación de la
auditoría («el pipeline no está en el camino de servicio») era correcta en un sentido más
estrecho y este documento lo precisa: lo que falta no es el encadenamiento, es la
**traducción de texto a activaciones y de vuelta**, sin la cual solo puede usar el pipeline
un cliente que ya hable activaciones.

---

## 2. Cómo funciona de verdad

El pipeline no transporta texto. Transporta **activaciones**: una matriz `rows × cols` de
`float32` little-endian, sin cabecera ni relleno.

```mermaid
sequenceDiagram
    participant C as Cliente (habla activaciones)
    participant A as Nodo A (capas 0-3)
    participant B as Nodo B (capas 4-7)
    participant D as Nodo D (capas 8-11)

    C->>A: Frame{op:Forward, next_layer:0, rows, cols, payload}
    A->>A: forward_levels(0..=3) vía gRPC al plano de datos
    A->>B: Frame{op:Forward, next_layer:4, ...}
    B->>B: forward_levels(4..=7)
    B->>D: Frame{op:Forward, next_layer:8, ...}
    D->>D: forward_levels(8..=11)
    D-->>C: Frame{op:ForwardResult, last_layer:11, trace:[a,b,d]}
```

Tres detalles que importan y que el código respeta:

1. **La tabla se indexa por capa siguiente, no por nodo.** Un nodo puede aparecer dos veces en
   la cadena —cabeza replicada y cola— y aun así reenviar bien en cada tramo. Es la razón de
   `routing[layer_end + 1]` y está explicada en `rewire`.
2. **El último nodo lo sabe porque no tiene siguiente.** No hay un mensaje «fin de pipeline»:
   si `routing` no tiene entrada para la capa siguiente, el nodo devuelve `ForwardResult`. Es
   un criterio derivado de la tabla, no un flag que alguien pueda olvidar poner.
3. **La traza viaja en la cabecera y se mueve, no se copia.** `header.trace` se consume al
   reenviar. Con 12 capas y 4 nodos da igual; con 200 saltos, clonar una `Vec<String>` por
   salto es basura en el camino caliente.

---

## 3. Cómo se arranca hoy

Sin escribir una línea de código nuevo:

```bash
# Tres nodos, cada uno con su rango y el salto a la capa siguiente.
hecate-node serve --node-id a --listen 127.0.0.1:17010 --layers 0-3 \
  --data-plane http://127.0.0.1:50051 --route 4=127.0.0.1:17011

hecate-node serve --node-id b --listen 127.0.0.1:17011 --layers 4-7 \
  --data-plane http://127.0.0.1:50052 --route 8=127.0.0.1:17012

hecate-node serve --node-id d --listen 127.0.0.1:17012 --layers 8-11 \
  --data-plane http://127.0.0.1:50053
```

O con el orquestador, que además calcula los rangos y reescribe las tablas cuando un nodo cae:

```bash
hecate-node orchestrate --topology examples/swarm-live.json --serve
```

`orchestrate` es la forma recomendada porque `rewire()` recalcula la cadena en cada
transición de modo: si el nodo `b` cae, la ruta se recompone y `a` pasa a apuntar a quien
tenga la capa 4.

---

## 4. Lo que sí falta

Esta sección existe porque el documento que la auditoría pedía no puede terminar en «ya
estaba». Lo que no hay:

| Falta | Consecuencia | Dónde iría |
| --- | --- | --- |
| **Codificador texto → activaciones** | Un cliente HTTP con un prompt no puede usar el pipeline: `POST /v1/completions` del ingress manda texto a un backend LLM, no activaciones a la cabeza | `hecate-node/src/ingress.rs` |
| **Decodificador activaciones → texto** | La última respuesta del pipeline es una matriz de `f32`; nadie la convierte en algo legible | ídem, o el plano de datos |
| **Prueba a nivel de binario** | La cadena está probada dentro del orquestador (`lib.rs:903`), no arrancando procesos reales | `crates/core/hecate-node/tests/pipeline.rs` |
| **Este documento** | Ya existe | — |

El primero y el segundo son un solo problema y es el que decide si HECATE es un pipeline o un
enrutador: **mientras no haya traducción, el pipeline es un transporte de matrices que solo
sabe usar un cliente que ya hable matrices.**

Ese trabajo no está hecho, y no se declara hecho aquí.

---

## 5. La prueba que faltaba

`crates/core/hecate-node/tests/pipeline.rs` arranca **tres procesos `hecate-node serve`
reales**, cada uno con su rango de capas y su `--route`, apuntando cada uno a su propio plano
de datos. Después:

1. Manda una trama `Forward` a la cabeza por el cable real.
2. Exige que la traza sea `["a", "b", "d"]` — los tres nodos, en orden.
3. Exige que `last_layer` sea la última del pipeline.
4. Compara la salida contra la de **un solo nodo ejecutando las 12 capas** y exige que sean
   idénticas: repartir el modelo no puede cambiar el resultado.
5. Mide la latencia de las dos configuraciones y la publica, gane quien gane.

Los puntos 3 y 4 son los que convierten «parece que funciona» en una afirmación: sin la
comparación contra el monolito, una cadena que devuelve bytes del tamaño correcto pasaría la
prueba igual de bien que una que calcula lo que debe.

### Medido en este equipo (loopback, plano de datos simulado)

| Configuración | p50 de una petición |
| --- | --- |
| Pipeline de 3 saltos (4 + 4 + 4 capas) | **8,85 ms** |
| Nodo único con las 12 capas | **3,68 ms** |

**El pipeline es 2,4× más lento en loopback**, y es lo esperado: paga una ida y vuelta de red
por salto para ahorrarse cómputo que aquí no cuesta nada, porque el plano de datos es un mock
con latencia cero. La comparación que daría la ventaja al pipeline —un modelo que no cabe en
un nodo— no se puede hacer en esta máquina, y no se finge.

Lo que esta tabla **sí** demuestra es lo importante: repartir el modelo no cambió el
resultado (comparación byte a byte, punto 4) y la petición atravesó los tres nodos.

### La trampa que encontró el test

El primer intento falló con `nodo pausado: cede el host a su usuario (CPU del sistema 1.00 >
0.85)`. No era un fallo del pipeline: era el **guardián de host** del ADR 0002 haciendo su
trabajo, porque la máquina estaba compilando el workspace a la vez. Los tests arrancan los
nodos con `--no-guard`; el guardián tiene sus propias pruebas y no debe decidir si este test
pasa.
