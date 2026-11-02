# Híbrido 2 · la cascada con verificación — **MATIZADA**

> Ticket 7 del prompt 66. Piezas del repositorio: `repartir_en_cascada` (desde `v3.6.2`) y la
> `confianza` por fila del volcado (`exp(media logprob)`, desde el prompt 53). Piezas de los papers:
> **FrugalGPT** `2305.05176` y **AutoMix** `2310.12963`, que ponen la **verificación** entre la
> respuesta barata y la escalada.
>
> Código: `crates/core/mesh-router/src/hybrid_policy.rs::{debe_escalar, umbral_por_cuantil,
> coste_de_la_cascada}`. Medición: `metrica_28_hibridos`.

## 1 · La hipótesis, escrita antes de medir

Un router necesita una señal **antes** de la respuesta. Este repositorio midió la única candidata que
el ADR 0042 nombró, y no sirve:

| señal | ¿antes de la respuesta? | AUC prediciendo dónde falla la constante |
| --- | :-: | ---: |
| `perplejidad_ncm` | **sí** | **0,4991** ← azar |
| `confianza_modelo` | no | **0,7670** |
| `longitud` | no | 0,7698 |

Fuente: `examples/ncm-surprise.json`, 140 tareas, 79 fallos de `llama-3.2-3b`.

**Hipótesis:** si la señal que discrimina (0,767) llega **después** de generar, entonces la forma
correcta no es elegir célula sino **decidir si volver a preguntar**. Se contesta con la constante, se
mira la confianza y se escala sólo cuando es baja.

**Mecanismo:** la confianza no es un sustituto del acierto —es una probabilidad—, pero ordena: las
respuestas de baja confianza fallan mucho más. Escalar ahí sube el score de las tareas que hoy fallan
sin tocar las que hoy aciertan.

**Umbral de éxito:** score > constante **con** tokens ≤ constante y p50 ≤ constante.

**Umbral de falsación:** que al escalar el score no suba.

## 2 · La tabla

`fraccion` es la porción del tráfico que se permite escalar; el umbral sale de su cuantil, no de una
cifra inventada. El escalado va **al oráculo de cada tarea**, que es el techo optimista: si el techo no
bate a la constante, ninguna elección real lo hará.

```
referencia · constante sola: score 0.5645, tokens 11.8, p50 2859.1 ms

fraccion   escaladas    score   tokens    p50_ms  D_score  D_tokens
0.00               1   0.5645     11.8    2859.1  +0.0000      +0.0
0.10              13   0.5708     14.0    2877.3  +0.0062      +2.2
0.25              34   0.5823     17.7    3030.2  +0.0177      +6.0
0.50              69   0.6009     21.2    3129.5  +0.0363      +9.4
0.75             104   0.6082     24.4    4020.1  +0.0437     +12.7
```

## 3 · El veredicto

**El score sube, y sube mucho:** con la fracción 0,50 llega a **0,6009**, que es el **71 % del
margen** del oráculo (0,6154) capturado con una señal que ya estaba en el dato. Con 0,75 sube a
**0,6082**, el **86 %** del margen.

Y aun así la tesis **no se confirma**, por una razón que no admite discusión:

> **Una cascada paga la respuesta barata en todas las tareas.** Su `tokens` no puede bajar del de la
> constante **por construcción**. La condición de coste de la tesis es imposible de cumplir para una
> cascada, haga lo que haga.

Por eso el veredicto es **MATIZADA** y no CONFIRMADA: `score true · tokens false · p50 false`.

## 4 · La cuenta que casi se publica mal

`metrica_27_tesis` cobra **los tokens de la respuesta elegida**. Si esta cascada se hubiera medido con
esa misma vara, su tabla diría `11,8 tokens` —el coste de la constante— cuando en realidad pagó
**21,2**. Habría sido la cifra más favorable y la más falsa de todo el proyecto.

Por eso el coste se acumula intento a intento con `coste_de_la_cascada`, que recibe **todos** los
intentos y no deja que un llamador se olvide de los intermedios. La latencia se acumula igual: se
suman los `ms` de cada intento.

Es el mismo defecto que el prompt 63 encontró al restar dos jueces distintos: un número correcto en el
numerador y equivocado en la unidad.

## 5 · Lo que este resultado sí cambia

Este es el primer mecanismo del proyecto que **mueve el score con una señal que existe**:

| mecanismo | score | captura del margen | coste |
| --- | ---: | ---: | --- |
| `utility_matching` | 0,5282 | **−71 %** (pierde) | +32 % tokens |
| `ODAR` / constante | 0,5645 | 0 % | — |
| **cascada + confianza (0,50)** | **0,6009** | **+71 %** | **+9,4 tokens** |
| oráculo | 0,6154 | 100 % | +4,7 tokens |

La cascada es **más cara que el oráculo** (21,2 frente a 16,5 tokens), y eso es exactamente lo que
se espera de ella: el oráculo sabe desde el principio a quién preguntar, la cascada lo averigua
gastando. Lo que sí hace, y ninguna política de enrutado consigue, es **batir el score de la
constante** — y por un camino que el proyecto no había probado: no eligiendo mejor, sino
**preguntando dos veces**.

La pregunta que abre no es «¿cómo abarato la cascada?» —una cascada paga dos veces por diseño— sino
**«¿existe un presupuesto en el que +0,036 de score valga +9,4 tokens?»**. Ésa es una decisión de
producto, no de física, y por eso este documento no la toma: publica las dos columnas y deja que se
elija con ellas delante.

## 6 · Lo que este híbrido NO dice

- **No dice que la tesis se confirme.** El score sube, el coste también. Las tres condiciones no se
  cumplen a la vez y no se van a cumplir con esta forma.
- **No está activo en `ingress`.** Se declara: `debe_escalar` y `umbral_por_cuantil` están probados,
  pero conectarlos al camino de la petición exige que el nodo reintente con otra célula, y eso cambia
  el contrato de `calidad_para_el_registro` (que elige **antes** de enviar). Sería un ticket propio,
  no una línea.
- **No usa el oráculo en producción.** La tabla escala al oráculo de cada tarea, que es el techo. En
  producción la escalada elegiría con `ODAR`, que es ciego a la tarea y devolvería la constante: el
  techo optimista y lo alcanzable están separados por exactamente el mismo problema de siempre.
  Decirlo importa, porque sin ello la tabla promete el 86 % del margen cuando el techo no es
  alcanzable con la señal actual.

## Reproducir

```bash
CARGO_TARGET_DIR=… cargo test -p hecate_node --test four_metrics metrica_28_hibridos -- --nocapture
```
