# ADR 0062 · La velocidad se mide con seis números, y dos de ellos tienen techo aritmético

- **Fecha:** 2026-11-04
- **Estado:** Aceptado
- **Implementa:** Regla 39 (velocidad como objetivo de primera clase) y Regla 44 (latencia por capa)
- **Relacionado:** [0040](0040-non-negotiable-rules.md), [0053](0053-route-b-falsified.md), [0061](0061-hardware-deferred.md)

## Contexto

«Más rápido» no es un objetivo: es una sensación. Hasta hoy el proyecto solo tenía un número de
latencia —`p50` 2 859 ms de extremo a extremo— y **ningún desglose**, así que no se sabía si esos
2 859 ms eran el modelo, la red, el router o la serialización. Sin desglose, cualquier «optimización»
es una apuesta que se cobra en releases.

Este ADR fija dos cosas:

1. **Los seis números** con los que se declara velocidad, y su umbral.
2. **Las cinco capas** en que se descompone la latencia, para que cada ticket diga qué capa ataca.

Y publica, desde el primer día, **el techo físico medido** de esos umbrales en este rig. No para
rebajarlos: para que el día que fallen se sepa que fallaron por aritmética y no por dejadez.

## Decisión 1 · Los seis números

| métrica | qué mide | umbral local | umbral 2 células |
| --- | --- | ---: | ---: |
| `TTFT` | p50 de petición a primer token | **< 150 ms** | < 300 ms |
| `E2E_100` | p50 de extremo a extremo, 100 tokens | **< 800 ms** | < 1 500 ms |
| `E2E_500` | p50 de extremo a extremo, 500 tokens | **< 3 000 ms** | < 5 000 ms |
| `Overhead HECATE` | lo que no es inferencia | **< 50 ms** | < 80 ms |
| `Throughput` | tokens/s agregados | **≥ 40 t/s** | ≥ 60 t/s |
| `Streaming_First` | primer chunk SSE | **< 200 ms** | < 300 ms |

Referencia externa con la que se comparan: GPT-4o-mini declara ~600 ms de TTFT y Claude ~800 ms. Un
sistema local tiene que ser **más rápido que la nube** o no hay razón para tenerlo en local; de ahí que
el umbral local sea la mitad de esos valores.

**Un ticket de velocidad sin estos seis números no cuenta** (R39). Y uno que los publique sin declarar
qué capa ataca tampoco (R44).

## Decisión 2 · Las cinco capas

```text
petición
   │
   ├── t_tokenizacion  prompt → ids                       < 10 ms
   ├── t_scheduling    cola + decisión de router          < 20 ms
   ├── t_red           envío + recepción                  <  5 ms local
   ├── t_inferencia    prefill + decode                   (dominante)
   └── t_postproceso   detokenize + serializar            < 15 ms

Overhead HECATE = t_tokenizacion + t_scheduling + t_red + t_postproceso   →  < 50 ms
```

La inferencia **no** entra en el overhead: es el trabajo útil. El overhead es lo que HECATE añade por
existir, y por eso tiene umbral propio. `scripts/measure-latency.py --breakdown` lo publica por capa.

## El techo físico, medido antes de prometer nada

Esto es lo que hace este ADR distinto de una lista de deseos. Los números salen de
`examples/model-inventory.json`, medidos con `llama-server` real el 2026-11-02:

| modelo | 10 tokens | tok/s | decode por token |
| --- | ---: | ---: | ---: |
| `qwen2.5-3b` (el primario) | 1 132,2 ms | **8,8** | **113,2 ms** |
| `llama-3.2-3b` | 1 064,7 ms | 9,4 | 106,4 ms |
| `qwen2.5-0.5b` | 486,7 ms | 20,5 | 48,8 ms |
| `smollm2-135m` | 399,5 ms | **25,0** | 40,0 ms |

**El `p50` de hoy, descompuesto:**

```text
decode de la tarea media   20,2 tok × 113,2 ms/tok = 2 287 ms   (80,0 %)
residual (prefill + overhead + cola)              =   572 ms   (20,0 %)
                                                  ─────────
p50 medido                                        = 2 859 ms
```

De aquí salen tres conclusiones que **cambian el plan**:

### 1 · `E2E_100` y `E2E_500` son inalcanzables en este rig, por aritmética

| métrica | lo que exige | el mejor modelo disponible | factor que falta |
| --- | ---: | ---: | ---: |
| `E2E_100` < 800 ms | **125 tok/s** | 25,0 tok/s (`smollm2-135m`) | **5,0×** |
| `E2E_500` < 3 s | **167 tok/s** | 25,0 tok/s | **6,7×** |

Con el primario (`qwen2.5-3b`), 100 tokens tardan **11 364 ms**, que es **14,2 veces** el umbral. No es
que falte optimizar: es que `qwen2.5-3b` genera 8,8 tok/s en esta CPU y ningún cambio de software sube
esa tasa 14 veces. Subirla exige otra máquina, y la otra máquina está diferida por el ADR 0061.

**Se medirán y se publicarán igual.** Un umbral que no se alcanza se publica con su cifra; lo que no se
hace es no medirlo (R15).

### 2 · `p50 < 500 ms` con la tarea media es inalcanzable **aunque el overhead fuera cero**

```text
20,2 tokens en 500 ms exige 40,4 tok/s de decode puro.
El máximo medido en esta máquina es 25,0 tok/s.
```

Con el overhead a **cero** —imposible, pero concedámoslo— el `p50` de `qwen2.5-3b` sería **2 287 ms**.
La Regla 39 pide 500 ms. **La diferencia es de 4,6× y no la cierra el software.**

Por tanto el gate «`p50` < 500 ms» de la Regla 39 **se evaluará y, con el catálogo actual, fallará**. Eso
no suspende la fase: la obliga a publicar la cifra y a declarar el techo, que es exactamente lo que
pasó con la vía B (ADR 0053: se predijo 23 %, se midió −4,7 % y se publicó).

### 3 · Lo que **sí** es alcanzable, y es mucho

Partiendo de 2 859 ms y de la descomposición de arriba, hay tres palancas reales:

| palanca | de dónde sale | ahorro | `p50` resultante |
| --- | --- | ---: | ---: |
| overhead 572 → 50 ms | T50–T56 (red, scheduler, serialización, tokenización) | −522 ms | **2 337 ms** |
| tokens 20,2 → 15 | `D1` / cascada (Fase 1) | −589 ms | **1 748 ms** |
| primario → `qwen2.5-0.5b` (48,8 ms/token) | `D2`, secundario por nota | −1 301 ms | **1 036 ms** |
| las tres a la vez | | | **≈ 780 ms** |

Con las tres, `p50` ≈ **780 ms**, que es **−73 %** y deja el sistema por debajo de los 800 ms que el
propio ADR pone como umbral de *una* petición de 100 tokens. Ese es el destino realista de la ronda, y
se declara aquí para que no se confunda con el destino imposible.

**Objetivo operativo de la ronda, por tanto:**

- `Overhead HECATE < 50 ms` — alcanzable, y es donde está el trabajo propio.
- `TTFT < 150 ms` y `Streaming_First < 200 ms` — alcanzables; dependen del prefill y del primer chunk.
- `Throughput ≥ 40 t/s` agregado — alcanzable con `--parallel` y el modelo pequeño (2 flujos de 20,5 t/s).
- `p50` **≤ 1 800 ms** con desglose declarado — el objetivo que el trabajo propio puede cumplir.
- `E2E_100`, `E2E_500` y `p50 < 500 ms` — **se miden y se publican; se declaran no alcanzables con este
  catálogo, con la aritmética de arriba como prueba.**

## Alternativas consideradas y descartadas

| alternativa | por qué no |
| --- | --- |
| **Bajar los umbrales para que pasen** | Es el defecto que retiró la métrica anterior (ADR 0059): un número que se ajusta a lo que se logró no mide nada |
| **Medir `E2E_100` con `smollm2-135m` y declararlo «el sistema»** | Sería elegir el modelo que hace pasar el umbral. La nota cae y el banco lo diría: es el sesgo que el juez viejo explotaba |
| **No medir `E2E_500` porque el producto no genera 500 tokens** | Cierto (la tarea media son 20,2 tokens), y por eso se anota: se mide para tener la cifra, y se declara que mide un caso que el producto no ejerce |
| **Extrapolar tok/s desde GFLOPS** | Predicción, no medición. La vía B se falsó exactamente así |

## Verificación

1. `scripts/measure-api-latency.py` produce `examples/api-latency.json` con los seis números y las
   cinco capas. **Con `llama-server` real**, no con mock (R22).
2. `verify.sh` paso 28 falla si el JSON no existe, si le falta alguno de los seis, o si trae
   `medido: false`.
3. `compute-capacity.py` lee ese JSON para la dimensión `velocidad`.
4. El ADR se enmienda —no se reescribe— el día que el catálogo de modelos cambie o el hardware entre
   por la condición B del ADR 0061.

## Consecuencias

- La dimensión `velocidad` de la métrica de capacidad empieza en **0** (el JSON no existe todavía), lo
  que **hará bajar la capacidad publicada** en T5. Se publica la bajada.
- `p50 < 500 ms` deja de ser un gate que se pueda cumplir y pasa a ser un gate que se documenta. El
  release de la ronda se decidirá con `p50 ≤ 1 800 ms` **y** overhead `< 50 ms` **y** las cifras
  absolutas publicadas, no con el umbral imposible.
- Cualquier ticket que diga «más rápido» sin los seis números y sin capa declarada no se cierra.
