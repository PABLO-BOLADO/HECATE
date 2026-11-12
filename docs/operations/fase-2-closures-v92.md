# Fase 2 · cierre · el cableado de la instrucción en el binario

> **Ronda 92** · tickets **T18–T26** · 9 tickets · estimación 10,0 h · real 3,5 h
> Base `v4.3.9` (`bf546a7`) · fase 1 publicada en `5f1514d`

## 1 · Qué había, medido

La ronda 92 arrancó con una premisa escrita en el prompt: *«el banco manda una instrucción que el
producto no manda»*. La fase 1 la midió y era **cierta pero pequeña**, porque el defecto real es
anterior: el producto **no usaba plantilla de chat**. `llama_cpp.rs:77` mandaba

```json
{"prompt": "...", "n_predict": 64, "temperature": 0.0, "stream": false}
```

a `POST /completion`, que es un endpoint de **continuación de texto**. El modelo no estaba
recibiendo la orden de responder: estaba siguiendo escribiendo. La prueba, con el mismo modelo y la
misma tarea:

| # | camino | instrucción | tokens | ms | devuelve |
| --- | --- | --- | ---: | ---: | --- |
| A | `/completion` con `prompt` plano — **el producto** | ninguna | **96** (tope) | 4 971 | continuación **en bucle** |
| B | `/completion` con la instrucción **delante** | prepuesta | **96** (tope) | 5 166 | repite la última frase ×16 |
| C | `/v1/chat/completions` con `system`+`user` — **el banco** | mensaje de sistema | **6** | **633** | la respuesta correcta |

Los 62,12 tokens que la ronda 91 publicó como verbosidad eran el **97 % de un tope de 64**, no
verbosidad. Y el brazo B importa: **anteponer la instrucción al `prompt` empeora**, que es justo lo
que sugería el enunciado de T19. La medición manda sobre el enunciado.

## 2 · Qué se construyó

| ticket | estado | artefacto | qué cambia en el binario |
| --- | --- | --- | --- |
| **T18** | cerrado | `crates/core/hecate-node/src/ingress.rs` | `INSTRUCCION_SISTEMA` por `include_str!` del fichero canónico y su `sha256` declarado |
| **T19** | cerrado | `crates/core/hecate-node/src/ingress.rs` | `complete_locally` pide plantilla de chat pasando el mensaje de sistema |
| **T20** | cerrado | `crates/core/hecate-node/src/main.rs` | `--instruccion-sistema <texto>` y `--sin-instruccion`; juntas son un error |
| **T21** | cerrado | `crates/core/hecate-node/src/main.rs` | el defecto es la constante del contrato, no `None` |
| **T22** | cerrado | `crates/core/hecate-node/src/ingress.rs` | `/health` publica `generation: {mode, system, sha256, es_la_del_contrato}` |
| **T23** | cerrado | `crates/core/hecate-node/src/ingress.rs` | 3 tests unitarios: la huella, la composición y el camino por defecto |
| **T24** | cerrado | `crates/core/hecate-node/tests/instruccion_generacion.rs` | 3 tests que arrancan el binario contra un motor falso que registra ruta y cuerpo |
| **T25** | cerrado | `crates/core/hecate-node/tests/instruccion_generacion.rs` | 1 test negativo: las dos banderas impiden el arranque |
| **T26** | cerrado | `docs/operations/fase-2-closures-v92.md` | esta acta |

### El contrato único, en un solo sitio

```
examples/instruccion-sistema.txt   ← 34 bytes, sin salto final
        ├── scripts/measure-emergence.py   leer_instruccion()  (el arnés)
        └── crates/core/hecate-node/src/ingress.rs   include_str!  (el binario)
```

El `sha256` del texto es `ee21afed72064547c4176a394e250bdda94c4da2655eac173a3b031fab9670e2`.
**Exige el texto sin salto final**: un `\n` —lo que añade cualquier formateador de texto— da
`21025ce7…` y el valor publicado deja de reproducirse. Por eso el fichero se escribe sin salto y un
test lo comprueba en cada ejecución.

## 3 · Por qué el defecto es la constante y no `None`

`IngressConfig::new` pone `Some(INSTRUCCION_SISTEMA)`. La razón no es estética: **el defecto es lo
que corre quien no pasa ninguna bandera**, y esa es la mayoría de las ejecuciones — incluidas las
que produjeron las cifras publicadas. Un defecto `None` habría dejado el camino malo como camino por
omisión, que es exactamente lo que la ronda 92 viene a corregir.

`None` sigue existiendo, pero sólo se llega con `--sin-instruccion`, que tiene dos usos legítimos:
el A/B de R3 con el mismo binario, y reproducir las mediciones de las rondas anteriores. Un binario
sin instrucción no aparece por accidente.

## 4 · Las cuatro roturas que el test detecta

Un test que no puede fallar no demuestra activación (R8). Se rompió el código cuatro veces, y las
cuatro pusieron el test en rojo:

| rotura | resultado |
| --- | --- |
| `complete_locally` no pasa la instrucción | rojo |
| el adaptador de llama.cpp va siempre a `/completion` | rojo |
| `/health` publica la constante en vez de lo que se manda | rojo |
| `--sin-instruccion` se lee y no gobierna | rojo |

Y el `check-rules.py` también muerde. Tres roturas de R149 y dos de R150:

| rotura | resultado |
| --- | --- |
| un carácter de más en el fichero canónico | rojo |
| el `include_str!` desaparece del binario | rojo |
| el arnés vuelve al texto escrito a mano | rojo |
| una palanca se declara `cableada` sin test | rojo |
| una palanca se declara `cableada` con un test que no existe | rojo |

## 5 · Lo que **no** se cobra

La palanca `verbosidad_instruccion_sistema` pasa de `medida_no_cableada` a **`cableada`**, con su
test, y **`puntos_cobrados: 0.0`**.

Los 4,115 puntos de la ronda 91 **no se cobran aquí**. El cableado existe y está demostrado de
extremo a extremo, pero la capacidad se cobra cuando las fases 3 a 7 re-midan los tres ítems
afectados (`latencia_p50`, `tokens_por_tarea`, `throughput`) con el contrato nuevo (R152). Cobrar
aquí sería volver a publicar el número de la 91, que se midió **con el arnés** — el defecto del
prompt 62 con una instrucción en lugar de un módulo.

## 6 · El coste, declarado antes de medirlo

La fase 1 midió el coste en **entrada** y salió negativo:

| configuración | `prompt_tokens` |
| --- | ---: |
| sin mensaje de sistema | 59 |
| mensaje de sistema vacío | 43 |
| mensaje de sistema de 1 carácter | 44 |
| mensaje de sistema con la instrucción | **52** |

La instrucción ocupa **9** tokens pero **sustituye un mensaje de sistema por defecto de 16** que
Qwen inyecta por su cuenta: ahorra 7.

Pero el coste real es otro y **no está medido todavía**: pasar del dialecto de continuación al de
chat añade los tokens de plantilla del modelo —del orden de **43 por petición** según la medición de
la fase 1— y quita los `timings` de la respuesta, así que el reloj pasa a ponerlo quien llama. Eso
significa que **`latency_ms` deja de venir del motor** en el camino nuevo: el ingress ya lo medía por
su cuenta (`started.elapsed()`), así que la cifra publicada no cambia de dueño, pero el campo
`latency_ms` que devuelve el adaptador sí pasa a `None`. Es una diferencia de contrato y hay que
medirla en la fase 4, no suponerla.

## 7 · Lo que la fase deja anotado

- **`bench` no manda la instrucción.** El subcomando `bench` de `main.rs` construye sus propias
  `CompletionRequest::greedy` para medir latencia por etapas. No es el camino de servicio, y añadirle
  el mensaje de sistema cambiaría lo que mide. Queda como deuda con nombre para la fase 5, donde se
  decide si el protocolo del `bench` tiene que ser el mismo que el del producto (R153).
- **`MockBackend` ignora el mensaje de sistema.** Es correcto —no hace inferencia— pero significa que
  los 45 tests de `tests/ingress.rs` no distinguen los dos caminos. El que los distingue es
  `instruccion_generacion.rs`, que usa un motor HTTP de verdad.
- **El `sha256` se publica en `/health` pero no viaja en la petición.** El par remoto recibe el
  `prompt` y su propio `IngressState` pone la instrucción. Dos nodos con textos distintos se ven en
  sus `/health` respectivos, que es lo que permite detectarlo.

## 8 · Verificación

```bash
cargo test -p hecate_node --test instruccion_generacion          # 4 en verde, 0 ignorados
cargo test -p hecate_node --bin hecate-node la_instruccion_reproduce_su_huella
.venv/Scripts/python.exe scripts/check-rules.py --solo-contrato-unico
.venv/Scripts/python.exe scripts/check-rules.py --solo-adopcion-demostrada
.venv/Scripts/python.exe scripts/check-rules.py --solo-palanca-cableada
grep -rn '"role"' crates/core/mesh-worker-net/src/backend/      # "system" y "user"
```

Cifras al cerrar la fase: **ley 1420 tests de Rust** (1414 ejecutados, 6 ignorados) · 927 de Python ·
**132** pasos de puerta · **800** documentos · **187** ADR.
