# La política de fallback, re-evaluada: no se puede re-medir, y se dice por qué

> Ticket 12 del prompt 57. **No medido**, con la razón concreta y la condición para medirlo.
>
> ⚠ **CORREGIDO en el prompt 58 (ticket 5).** La razón que da este documento es **falsa**. El
> fallback **no** decide con el juez: `elige()` sólo consulta los requisitos y una tabla de
> evidencia, y el juez entra al **construir** esa tabla, no al consultarla. Re-puntuar **sí**
> re-mide, y ya está medido en `docs/benchmarks/fallback-final-v3.md`:
> **`%_margen_capturado = −1,6 %` con `EmbeddingJudge`** frente a −6,0 % con el juez viejo.
> Este documento se conserva como registro de lo que se afirmó y por qué era erróneo.

## Lo que el ticket pedía

Re-correr `metrica_17_sintesis_disparador_y_alternativa` con el juez nuevo, verificar la paridad
exacta (`assert_eq!`) y ver si `%_margen_capturado` cambia.

## Por qué no se puede

> **Esta sección es la que se demostró falsa en el prompt 58.** Se conserva tal cual para que el
> error quede visible. La corrección está en `fallback-final-v3.md`.

`PoliticaDeRepartoConFallback` **decide con las notas del juez**: se activa cuando la puntuación del
camino normal cae por debajo de un umbral. A diferencia de `utility_matching` —cuya selección solo
mira perfiles y requisitos— aquí el juez **forma parte de la decisión**.

Consecuencia: no basta con re-puntuar las respuestas ya generadas. Cambiar el juez cambia **qué
tareas disparan el fallback**, y por tanto cambia la política entera. Re-medirlo exige:

1. Ejecutar el juez nuevo **dentro del arnés de Rust**, en cada paso de la cascada.
2. Eso exige el **sidecar** (8 ms por llamada) o portar el embedding a Rust, que no existe.
3. Y antes, un artefacto que hoy no existe: el juez nuevo integrado en `four_metrics.rs`.

Ninguna de las tres cosas está hecha, y hacerlas a medias produciría un número que parece medido.

## Lo que sí se sabe, y es relevante

| Cifra del ADR 0031 | Valor publicado | Estado con el juez nuevo |
| --- | ---: | --- |
| Paridad exacta con la constante (`assert_eq!`) | cumple | **sigue cumpliéndose** — es una propiedad del código, no del juez |
| Desviaciones en los 4 modos | 0 | sin cambios por la misma razón |
| `%_margen_capturado` | **0,0 %** | **no re-medido** |
| Margen que existía para capturar | +0,1240 | **ahora 0,0509** (ticket 11) |

La paridad exacta **sigue siendo válida** y no hace falta re-medirla: es una igualdad de sumas que
no consulta al juez. Lo que no se puede sostener es el diagnóstico que la acompañaba.

## El dato que sí cambia el diagnóstico

El ADR 0031 concluyó: *«el fallback no captura porque el límite está en el juez»*. El ticket 11
permite afinarlo con dos números:

```text
margen que el fallback intentaba capturar  = 0,1240
margen que de verdad existe                = 0,0509
```

**El 0,0 % capturado ya no es solo culpa del juez: el margen que perseguía era 2,4 veces mayor que
el real.** Un fallback perfecto, con un juez perfecto, sobre este banco no podría haber capturado
más de 0,0509, y el número publicado se comparaba contra una línea base inflada por el mismo juez
sesgado que lo medía.

Esto **no absuelve al fallback**: sigue sin capturar nada de lo capturable. Pero cambia el
diagnóstico de «el juez es el único culpable» a «el objetivo estaba mal fijado y el mecanismo
tampoco lo alcanzaba».

## Veredicto

**No medido, y el motivo no es «no aplica».** La premisa que falla es: *«re-puntuar las respuestas
permite re-evaluar la política»*. Es falsa para el fallback, porque el fallback decide **con** el
juez y no **sobre** él.

> ⚠ **La premisa era verdadera; la afirmación sobre el código era falsa.** Re-puntuar sí permite
> re-evaluar la política, y así se hizo en el prompt 58 sin sidecar ni cambios de infraestructura:
> la matriz de notas de `examples/emergence-rescored.json` entra por parámetro en
> `sintesis_disparador`. Los tres pasos que este documento listaba como necesarios **no hicieron
> falta**. Resultado: −1,6 % en vez de −6,0 %.

Condición para medirlo, concreta y en orden:

1. Exportar el juez nuevo como sidecar HTTP con el modelo precargado (coste medido: 6,7–8,4 ms).
2. Sustituir la llamada a `MockEvaluator` por la llamada al sidecar en `four_metrics.rs`, detrás de
   una bandera para poder volver atrás.
3. Re-correr `metrica_17` y comparar contra las notas de `examples/emergence-rescored.json`, que ya
   están calculadas y congeladas.

El paso 3 es barato. Los pasos 1 y 2 son los que faltan, y son de infraestructura, no de criterio.

## Reproducir lo que sí está medido

```bash
.venv/Scripts/python.exe scripts/measure-judge-rescore.py
.venv/Scripts/python.exe scripts/measure-policy-rescore.py
cargo test -p hecate_node --test four_metrics
```
