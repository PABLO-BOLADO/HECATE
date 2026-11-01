# El defecto del sidecar: la premisa era falsa, y el test que faltaba encontro dos cosas

> Ticket 1 del prompt 62. La premisa del ticket —«el bug sigue vivo en el cliente Rust»— es **falsa**:
> se cerro en `b17fa37`. Lo que faltaba era el test, y al escribirlo aparecieron **dos aserciones
> falsas del propio ticket**, no del codigo.

## La premisa, comprobada

El ticket pide verificar con `git grep` que el cliente sigue leyendo mal. Lo que hay:

```text
scripts/embedding_judge_sidecar.py:35
  respuesta := estado:u8 longitud:u32 cuerpo   (longitud = bytes del cuerpo, en todas)

scripts/embedding_judge_sidecar.py:155
  salida.write(struct.pack(">BI", ESTADO_OK, len(cuerpo)))    # longitud del CUERPO

crates/core/mesh-quality/src/embedding_judge_rpc.rs:207-216
  read_exact(&mut estado)          // u8
  read_exact(&mut longitud)        // u32
  let cuantos = u32::from_be_bytes(longitud)
  read_exact(&mut cuerpo)          // cuantos bytes
```

Los dos lados coinciden. El defecto existio —el sidecar mandaba `len(notas)` donde la cabecera dice
`len(cuerpo)`— y se corrigio en `b17fa37`, con el comentario en `escribir_notas` explicando por que.

**No habia nada que arreglar en el protocolo.** Inventar un cambio para «cumplir» el ticket habria
sido cambiar un contrato que funciona.

## Lo que si faltaba: el test de cuatro notas

El ticket pide cuatro pares (buena, mala, parafrasis, vacia) con cuatro notas distintas. Ese test no
existia. Ahora esta en `embedding_judge_rpc.rs::las_cuatro_notas_son_distintas_y_ordenadas` y mide:

```text
caso               nota  respuesta
buena            1.0000  "la capital de Francia es Paris"
mala             0.3760  "el elefante gris camina despacio por la sabana"
parafrasis       0.9902  "Paris es la capital de Francia"
vacia            0.0000  ""
```

Las cuatro distintas. La buena gana a la mala. La parafrasis no es cero.

## Las dos aserciones del ticket que no pueden pasar

El criterio de aceptacion dice «4 notas distintas, **todas en `(0, 1)`**». Eso es imposible, y el
motivo no es un fallo: son dos fronteras exactas del contrato.

### `buena = 1,0` exacto

Es la referencia contra si misma. El coseno de un vector consigo mismo es **1 por definicion**, no por
casualidad. El cliente lo recorta a `f32` y sale `1.0`. Pedir `< 1.0` es pedirle al coseno que deje
de ser el coseno.

### `vacia = 0,0` exacto, y es una decision escrita

`python/hecate/runtime/embedding_judge.py:113-119`:

> «Una respuesta vacia vale `0.0` sin llamar al modelo: un embedding de cadena vacia es ruido, y
> devolver lo que salga seria peor que devolver el cero que significa "no hay respuesta".»

No es un artefacto del protocolo: es el contrato. Y la primera version de mi test lo trato como
sospechoso, lo cual es el error contrario al que este repositorio ya pago una vez (un juez que
premiaba la brevedad con `1 − longitud` daba a la vacia la nota **maxima**).

### Por que no se relaja a `[0, 1]` y ya esta

Porque `0.0` esta dentro de `[0, 1]`, y entonces el test dejaria de cazar el defecto que existe para
cazar: **cuatro ceros**. Un desalineamiento de cabecera produce exactamente eso, y pasaria el
`assert!(0.0 <= nota && nota <= 1.0)`.

Lo que el test exige ahora:

| asercion | por que |
| --- | --- |
| `buena == 1,0` (±1e-6) | frontera del coseno, exacta |
| `vacia == 0,0` | contrato de «no hay respuesta», exacto |
| `mala` y `parafrasis` en `(0, 1)` estricto | aqui un `0,0` si seria el defecto |
| las cuatro distintas > 1e-4 | si dos coinciden, una lectura se comio a la otra |
| `buena > mala` | el unico orden que el juez promete |
| `parafrasis != 0` | lo que justifica tener este juez |

## El detalle que hace util el test

Un test de **un solo par** no puede detectar el desalineamiento: el primer par de un lote de uno pasa
aunque la cabecera este mal. Con cuatro pares, las notas se contaminan entre si y el defecto se ve.
Eso es lo que se compro.

## Criterio de salida

`crates/core/mesh-quality/src/embedding_judge_rpc.rs` con el test nuevo, en `main`, y este documento.
El protocolo no se toco porque no habia nada roto.
