# NCM federada en `mesh-worker-net`: el códec está en Rust, el modelo en Python

> Ticket 1 del prompt 61. **Primera capacidad validada que llega al código de producción.** Antes había
> un script que medía; ahora hay un módulo, un campo en la cabecera de la trama y tres tests de
> integración que hablan con el modelo real.

## La premisa del ticket que era falsa

El ticket pide:

> `FederatedEncoder::new(receptor_ncm: NcmModelRef)` — el nodo A predice con la NCM del receptor.

**`NcmModelRef` no existe y no puede existir sin portar la NCM.** Comprobado con `git grep`:

```text
$ git grep -il ncm -- crates/
(sin resultados: ninguna implementación NCM en Rust)
```

El fragmento es un transformer de PyTorch de 3 capas (`data/ncm-transformer-v1-d64.pt`, 2,78 MB) y el
tokenizador es BPE entrenado en Python (`data/ncm-tokenizer-v2/subword.json`, 4 096 símbolos). Portarlo
a Rust exigiría el tokenizador, las tres capas y el vocabulario: **no es integrar, es reescribir el
plano de datos en otro lenguaje.**

### La corrección, y por qué no es un rodeo

Se separa lo que es de quién:

| Pieza | Lenguaje | Por qué |
| --- | --- | --- |
| **El códec** (varint, rangos, cabecera, tramas) | **Rust** | Es aritmética sobre ids. No necesita el modelo. |
| **La predicción** (el orden del vocabulario) | **Python** | Ahí está el modelo, y ahí se queda. |

La frontera es un trait, [`PredictorNcm`], que el códec consulta y que nadie en este crate implementa.
`scripts/ncm_orden_sidecar.py` lo implementa del lado de Python por JSON-lines, y el test de integración
lo usa.

Esto no es un sustituto de juguete: el sidecar **carga el fragmento congelado de verdad** y devuelve el
orden real del vocabulario. El roundtrip que se mide abajo es el del modelo, no el de un stub.

## Lo que se envió a `main`

| Fichero | Qué añade |
| --- | --- |
| `crates/core/mesh-worker-net/src/ncm_federated.rs` | **nuevo**: `FederatedEncoder`, `FederatedDecoder`, `FederatedHeader`, `FederatedPayload`, `PredictorNcm`, `FederatedError`, varint LEB128. 15 tests. |
| `crates/core/mesh-worker-net/src/frame.rs` | campo `federated: Option<FederatedHeader>` en `HopHeader`, y **rechazo explícito** en el códec compacto. |
| `crates/core/mesh-worker-net/src/lib.rs` | registro del módulo. |
| `crates/core/mesh-worker-net/tests/federated_integration.rs` | **nuevo**: 3 tests de integración con el modelo real. |
| `scripts/ncm_orden_sidecar.py` | **nuevo**: el sidecar que sirve órdenes del fragmento. |

`git diff` toca `crates/core/mesh-worker-net/src/`, así que el ticket **cuenta** por la REGLA DE ENVÍO.

## La tabla, con el modelo real

24 posiciones por payload, vocabulario 4 096. La decodificación es autoregresiva —una petición al
sidecar por posición— y por eso el test usa 24 posiciones y no documentos enteros: la cifra sobre el
corpus completo ya está medida en `ncm-federated.md` (60,45 % sobre 16 documentos). Aquí se prueba **la
integración**.

| Tipo | Bytes de entrada | Ids | Residuo | Ids a 2 B | Ahorro | Roundtrip |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| json | 572 | 24 | **31 B** | 48 B | **35,4 %** | exacto |
| texto | 12 050 | 24 | **26 B** | 48 B | **45,8 %** | exacto |
| código | 23 542 | 24 | **30 B** | 48 B | **37,5 %** | exacto |

**Ahorro medio: 39,6 %. Roundtrip exacto en 3 de 3.**

Que el ahorro esté por debajo del 60,45 % del corpus completo tiene explicación y no es un defecto: el
residuo de una secuencia corta arrastra rangos altos en las primeras posiciones —el modelo no tiene
contexto— y la media de 24 posiciones pesa esas primeras más que un documento de 2 600.

## Las tres cosas que los tests comprueban, y por qué

1. **El roundtrip es exacto con el modelo real** — `el_residuo_de_rango_viaja_y_vuelve_identico_con_el_modelo_real`.
   Es el criterio de detención del ticket: si un solo byte se altera, no se envía.
2. **La cabecera viaja en la trama y un nodo viejo la ignora** — `la_cabecera_federada_viaja_en_la_trama_y_un_nodo_viejo_la_ignora`.
   El campo es `Option` con `serde(default)`, así que la federación es **negociable sin cambiar la
   versión del protocolo**. Un nodo antiguo recibe la trama, no ve el campo y trata el payload como
   crudo.
3. **El códec compacto rechaza la cabecera federada en vez de perderla** —
   `el_codec_compacto_rechaza_la_cabecera_federada_en_vez_de_perderla`.

## El límite que se documenta en vez de esconderse

**La federación funciona por el formato JSON, no por el compacto.** El bloque de `flags` del compacto
es un `u8` y sus ocho bits están ocupados (`REQUEST_ID`, `TRACE`, `NODE_ID`, `ERROR`, `METRICS`,
`LAYERS`, `AUTH`, `NEXT_HOP`). La cabecera federada necesitaría un noveno bit y, con él, un cambio de
formato que rompería a los nodos vivos.

`encode_compact` **devuelve error** si el payload está federado. Perder el campo en silencio sería el
peor resultado posible: el receptor trataría el residuo como payload crudo y devolvería basura sin
error. Es la misma regla que ese códec ya aplica a los campos que no caben.

El transporte real usa `frame.encode()` (JSON), así que la federación es usable hoy. El compacto queda
para cuando haya motivo para subir la versión del formato.

## El coste en CPU, sin medir todavía

La decodificación es **una pasada del modelo por posición**. Con el sidecar hablando JSON, 24 posiciones
tardan ~2 s en este equipo. Un documento de 2 600 posiciones serían minutos. Eso significa que:

- Para tramas pequeñas y medianas, la federación ahorra bytes y cuesta segundos.
- Para tramas grandes, el ahorro de bytes es real y el coste de tiempo puede no compensar.

**No se midió el tiempo de pared en un escenario realista**, y por eso no se afirma que compense en
producción: se afirma que el formato funciona, el roundtrip es exacto y el ahorro de bytes existe. El
siguiente paso natural es un KV cache en el sidecar para que la decodificación no recalcúle el prefijo
entero.

## Lo que queda abierto

- **El códec compacto.** Necesita un noveno bit de flags y una versión de formato.
- **La latencia.** El coste por posición está sin medir y sin optimizar.
- **El lado servidor.** `ingress.rs` no decide todavía *cuándo* federar. Este ticket entrega el
  mecanismo y la cabecera; la decisión de política (¿a partir de qué tamaño?) no está tomada ni
  medida.
