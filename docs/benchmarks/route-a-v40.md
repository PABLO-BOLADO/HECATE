# Vía A · la frontera coste/score de la cascada — **NO ALCANZADA**

> Ticket 7 del prompt 67, con la medición de conjunto del ticket 13.
> Instrumento: `metrica_29_frontera_de_la_cascada`.
> Mecanismo: `mesh_router::hybrid_policy::{debe_escalar, umbral_por_cuantil, coste_de_la_cascada}`.

## 1 · Qué se preguntaba

`metrica_28_hibridos` dejó un punto: la cascada con verificación da **0,6009** con **21,2 tokens**. La
vía A de la `v4` pide **los mismos 0,6009 con ≤ 14,8** (una reducción del 30 %). La pregunta era si
esa reducción existe.

## 2 · El mecanismo que se midió, y por qué es el único

`debe_escalar(confianza, umbral)` **ya es** una cascada perezosa: no verifica cuando la confianza de
la respuesta barata supera el umbral. El umbral sale de `umbral_por_cuantil`, que selecciona las `f`
tareas de **menor** confianza.

> Esa selección es **óptima para una señal monótona**. Ninguna otra regla que use sólo la confianza
> puede acertar más fallos con la misma fracción.

Por eso el ticket no consistía en inventar otra regla —no la hay— sino en **barrer la fracción** y ver
cuánto cuesta cada punto de score. `metrica_29` barre 50 puntos entre 0,02 y 1,00, con paso 0,02.

## 3 · La tabla

```
referencia · constante qwen2.5-3b: score 0.5645, tokens 11.7571

fraccion  escaladas    score   tokens
0.02              2   0.5652    11.7714
0.10             13   0.5708    13.9857
0.12             16   0.5711    14.7786   <- aquí se llega a 14,8 tokens
0.22             30   0.5791    16.8000
0.42             58   0.5952    20.2000   <- aquí se llega a 20,2 tokens
0.46             64   0.6002    20.8000
0.48             67   0.6008    20.8000
0.50             70   0.6009    21.2000   <- el punto publicado en hybrid-2
0.52             72   0.6012    21.5000
0.62             86   0.6060    23.3000
0.92            128   0.6154    25.1000   <- el oráculo completo
```

## 4 · El veredicto, y son dos falsaciones distintas

### 4.1 Vía A tal como la escribe el prompt — **imposible**

> El mínimo de tokens con `score ≥ 0,6009` es **21,5** (fracción 0,52). El objetivo era **≤ 14,8**.

No es que falte una regla: el score es **monótono** en la fracción verificada, y el punto que da 0,6009
*ya* cuesta 21,5. Bajar de ahí exige **una señal mejor**, no una regla mejor.

Y también falla el objetivo débil del enunciado (`tokens ≤ 20,2`): con 20,8 tokens el score es
0,6008 — **una milésima por debajo**. Cabe en 20,2 tokens si se acepta 0,5952 (fracción 0,42), que es
medio punto menos de score. Ninguna de las dos cosas es el objetivo.

### 4.2 La tesis por la puerta de atrás (Regla 17 b) — **falla por 0,014 tokens**

La condición (b) pedía `score ≥ 0,5645` con `tokens ≤ 11,8` y `p50 ≤ 2859`. En la fracción 0,02:

| condición | valor | ¿cumple? |
| --- | ---: | :-: |
| `score > 0,5645` | **0,5652** | **sí** |
| `tokens ≤ 11,7571` | **11,7714** | **no**, por **0,0143** |
| `p50 ≤ 2859,1` | 2859,1 | sí |

**El organismo gana score con el mismo coste… salvo por catorce milésimas de token.** Y eso no es mala
suerte: es estructural. `coste_de_la_cascada` **suma todos los intentos**, así que verificar aunque sea
**una** tarea pone los tokens por encima de los de la constante. La condición de coste de la tesis le
es imposible a una cascada **por construcción**, no por falta de una regla mejor.

Es la misma frase que `hybrid-2-v39.md` escribió en el prompt 66, ahora con el número que la respalda:
no «no se ha conseguido», sino «no se puede, y aquí está el margen exacto por el que no».

## 5 · Qué sobrevive, y es más de lo que parece

| hallazgo | cifra | qué significa |
| --- | --- | --- |
| escalar 2 de 140 tareas sube el score | **+0,0007** con **+0,014 token** | el primer escalón es casi gratis; el problema es el resto de la escalera |
| el oráculo completo | 0,6154 | el techo real, y está a **+0,0509** de la constante |
| la cascada al 52 % | **0,6012** | **+0,0367**, el **72 % del margen** |
| coste de capturar el 72 % del margen | **+9,5 tokens** | **+80 % sobre la constante** |

La cascada sigue siendo lo único que bate a la constante en seis releases, y la Regla 16 la protege.
Lo que se cierra es la esperanza de que **abaratar la cascada por debajo de la constante** sea
cuestión de elegir mejor cuándo verificar.

## 6 · Las otras palancas del ticket, una línea cada una

El ticket 7 proponía cinco palancas. Tres no pueden funcionar y se dice antes de medirlas:

| palanca | veredicto | por qué |
| --- | --- | --- |
| verificación perezosa | **medida y falsada** | es lo que hace `debe_escalar`; la selección ya es óptima |
| early exit isotónico | **no aporta** | la isotónica es monótona: **reordena**, no cambia el conjunto elegido por el cuantil |
| batching de verificaciones | **no aplica a la vía A** | agrupa para bajar **latencia**, y los tokens no cambian |
| cache de verificaciones | **podría**, pero mide parecido | reutilizar el veredicto entre tareas con coseno ≥ 0,90 acierta sólo si «parecido» implica «mismo fallo», que es lo que la tesis falsó |
| muestreo probabilístico | **rompe la garantía** | verificar el 30 % al azar viola la cobertura de `CascadaConformal`, que es el único paper implementado con garantía |

La isotónica merece una frase porque parece una palanca y no lo es: `CalibradorIsotonico` es una
función **monótona no decreciente**, así que aplicarla a la confianza **no cambia el orden** de las
tareas. Un umbral sobre la confianza calibrada selecciona **exactamente** el mismo conjunto que un
umbral sobre la cruda, con el umbral desplazado. Cero ganancia, y se puede comprobar en el código sin
ejecutar nada.

## 7 · Qué haría falta para que la vía A existiera

No es una lista de deseos, es el enunciado del problema:

1. **Una señal con más AUC que la confianza (0,767).** Con la misma fracción verificada, acertar más
   fallos. Las candidatas están en el ADR 0042 §reapertura y una ya cayó (`perplejidad_ncm`, 0,4991).
2. **O un tejido donde la respuesta barata sea suficiente más veces.** Hoy la constante acierta
   61 de 140 (0,5645); la cascada no puede ahorrar donde ya acierta.
3. **O aceptar que la cascada cuesta y vender el score, no el ahorro.** Es una decisión de producto, y
   con estas dos columnas delante se puede tomar.

Ninguna de las tres es un ticket de este prompt, y por eso la vía A se publica **no alcanzada** en vez
de proponer la siguiente variante.

## Reproducir

```bash
CARGO_TARGET_DIR=… cargo test -p hecate_node --test four_metrics metrica_29 -- --nocapture
```

El test exige tres cosas que pueden fallar: que escalar más nunca escale menos, que verificar el 100 %
no puntúe por debajo de la constante, y que un veredicto «confirmada» venga sostenido por un punto que
cumpla las tres condiciones. **No** exige que la vía A se cumpla: un fracaso no es un fallo del código.
