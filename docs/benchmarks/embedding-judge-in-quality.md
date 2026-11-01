# El juez de embeddings dentro del crate que no puede tener dependencias

> Ticket 4 del prompt 61. **Cuarta capacidad en `main`.** Y el protocolo que la sostiene estaba
> mal, en un byte.

## La restricción que manda el diseño

`mesh-quality` no tiene una sola dependencia, y lo dice su propio `Cargo.toml`:

> «un crate de biblioteca que arrastrase `serde` para serializar cien tareas obligaría a compilarlo
> todo el que quiera reutilizar el trait.»

Eso descarta JSON-lines, descarta CBOR, descarta cualquier cosa que haya que sacar de crates.io. El
sidecar en Python y el cliente en Rust tienen que hablar un idioma que **ambos puedan implementar
con la biblioteca estándar**. La respuesta es un protocolo binario de longitud prefijada en
big-endian:

```text
peticion  := op:u8 [ n:u32 ( a:cadena b:cadena )*n ]
            cadena := len:u32 bytes-utf8
respuesta := estado:u8 longitud:u32 cuerpo       (longitud = bytes del cuerpo, SIEMPRE)
            estado 0 ok     cuerpo = n:u32 { nota:f64 }*n   (puntuar)
                            cuerpo = bytes-utf8             (listo)
            estado 1 error  cuerpo = bytes-utf8             (mensaje)
```

Cuarenta líneas de Rust, cuarenta de Python, cero dependencias nuevas en el crate.

## El bug que encontró el test

La primera versión del lado Python escribía esto:

```python
salida.write(struct.pack(">BI", ESTADO_OK, len(notas)))
```

Es decir: ponía **el número de notas** donde la cabecera dice **longitud del cuerpo**. Con una sola
nota el cliente leía `longitud = 1`, se quedaba un byte del `f64` y desalineaba todo lo que viniera
después. El síntoma no fue un error de protocolo: fue que todas las notas salían `0.0` y el test de
la paráfrasis falló con

```text
el embeddings gano en 0 de 4 casos
```

Arreglado mandando la longitud real en la cabecera y el conteo dentro del cuerpo. El comentario en
`escribir_notas` deja escrito por qué, porque el siguiente que lo lea va a tener la misma tentación.

**Esto es lo que el ticket compró:** un test que distingue. El mismo test, escrito de la forma
obvia, no habría detectado nada — ver la sección siguiente.

## La primera versión del test no probaba nada

El primer aceptáculo comparaba los dos jueces sobre el banco de tareas **usando la referencia como
respuesta**. En ese caso ambos devuelven `1.0`, la diferencia es `0.0000` y el test pasa sin haber
mirado nada. Se reescribió:

1. `el_protocolo_funciona_sobre_el_banco_entero` — 140 tareas, comprueba que no se cae y que las
   notas están en rango. Es un test de humo del protocolo, no de calidad.
2. `la_parafrasis_que_el_jaccard_pierde_y_el_embeddings_no` — el caso donde los dos jueces **sí**
   discrepan, que es lo único que justifica tener dos.

## Lo que mide el segundo test

```text
referencia                   respuesta               jaccard  embedding
el gato descansa             el felino duerme         0.2000     0.4029
4                            cuatro                   0.0000     0.2000
la capital de Francia        Paris                    0.0000     0.5244
suma dos y dos               2 + 2 = 4                0.0000     0.2649
```

**4 de 4.** El Jaccard de palabras no ve sinónimos (`gato`/`felino`), ni la equivalencia
número-palabra (`4`/`cuatro`), ni el conocimiento (`capital de Francia`/`Paris`), ni la aritmética
(`dos y dos`/`2 + 2 = 4`). El de embeddings ve las cuatro, con la entidad nombrada como el caso más
claro (`0.52`) y la aritmética como el más flojo (`0.26`, que sigue siendo infinitamente más que
cero).

## No es «mejor»: es otro

Conviene no leer la tabla de arriba como una victoria. En el banco de calidad completo, medido en el
prompt 60:

| juez | R² contra humano | kappa |
| --- | --- | --- |
| `ReferenceEvaluator` (Jaccard) | **0.0735** | 0.8733 |
| `EmbeddingJudge` | **0.0372** | — |

El de embeddings tiene **la mitad** de R². Y tiene sentido: el Jaccard es literal, y cuando la
referencia es una respuesta corta y canónica el literal acierta más que el semántico. Lo que el
embeddings aporta no es precisión media, es **cobertura de los casos donde el literal da cero**. Por
eso los dos conviven y por eso el cliente acepta caer al Jaccard.

## La caída, que es la mitad del diseño

Un sidecar es un proceso. Los procesos se caen. `EmbeddingJudgeClient` tiene tres estados y los
cuenta:

| estado | cuándo | qué hace `score` |
| --- | --- | --- |
| `Disponible` | arrancó y responde | embeddings |
| `NoArranco` | no hay `python` o no hay script | `ReferenceEvaluator`, contador `caidas` |
| `Caido` | respondió mal o murió a mitad | `ReferenceEvaluator`, contador `caidas` |

`sin_sidecar()` construye el juez directamente en `NoArranco`, que es lo que usan los tests y lo que
usaría un despliegue sin Python. El `Drop` de `Enlace` manda `OP_CERRAR` y luego mata el proceso,
para no dejar huérfanos.

## El sidecar que tumbo a la suite, y el limite que lo arreglo

`torch` toma todos los nucleos por defecto. La primera vez que el juez entro en `verify.sh` completo,
los tests de emulacion de red de `mesh-worker-net` --que miden latencia de reloj y tasa de entrega
sobre UDP con perdida inyectada-- se fueron a **872 s** y **29 de 40 respuestas**, cuando su propio
comentario dice «medido: 39 de 40 con 23,6 % de perdida y 24,3 s de reloj». El test no habia
empeorado: estaba compitiendo con un proceso Python cargando el modelo.

Aislado pasaba 13 de 13 en 45,84 s. La diferencia entre verde y rojo era **quien mas estaba corriendo**.

El arreglo es un limite de hilos en el arranque del sidecar (`OMP_NUM_THREADS`, `MKL_NUM_THREADS` y
`TOKENIZERS_PARALLELISM` en el cliente de Rust, repetidos con `setdefault` dentro del script para
quien lo arranque a mano). Y resulto que ademas es **mas rapido**:

| hilos del sidecar | notas del test de parafrasis | tiempo |
| --- | --- | --- |
| todos los nucleos | 0,4029 / 0,2000 / 0,5244 / 0,2649 | 14,09 s |
| uno | 0,4029 / 0,2000 / 0,5244 / 0,2649 | **6,71 s** |

Mismas notas, la mitad de tiempo. Para lotes pequeños el coste de repartir entre hilos supera lo que
se gana repartiendo. Un juez que se lleva la maquina entera mientras puntua es un juez que hace fallar
a los demas, y encima no gana nada.

## Lo que este ticket NO hace

**No cablea el juez en `ingress`.** El ticket entrega el cliente, no la decisión de usarlo. Hoy
`main.rs` inyecta el evaluador que le parece y este crate ofrece una alternativa más. El A/B del
ticket 5 dirá si conviene cambiar el que se inyecta; hasta entonces, lo que hay en `main` es un
cliente disponible, probado y con caída limpia, no un cambio de comportamiento.

Escribirlo así es más honesto que decir «integrado»: la capacidad está **enviada al código de
producción** (que es lo que pide la regla de envío), pero **no está activada por defecto**, y eso se
sabrá en el ticket 5.
