# ADR 0218 · Las dos fuentes no estaban retiradas: la etiqueta era la que mentía

- **Estado:** Aceptado
- **Fecha:** 2026-11-14
- **Ronda:** 96 · fase 3 (T29–T40)
- **Reglas:** R84 (juez de tres componentes), R96, R123 (un concepto, una cifra), R126 (resolución
  declarada), R136 (ningún ítem se alimenta de un instrumento retirado), R138 (instrumento y sistema
  se separan), R145 (la regla se ejecuta en la ronda que la estrena), R165 (la fórmula efectiva
  viaja con la cifra), R169 (nueva)
- **Relacionado:** [0174](0174-no-retired-instrument.md) (los siete ítems declarados),
  [0190](0190-retired-instruments-charged.md) (los dos que se cobraron),
  [0113](0113-multi-component-judge.md) (el juez de tres componentes),
  [0217](0217-el-margen-en-estado.md) (la ronda que puso el bar en el código),
  [0206](0206-condicion-con-rampa.md) (la condición se deriva de la rampa),

## 1 · Qué se pidió

La fase 3 pedía re-medir `calidad_del_banco` y `tokens_por_tarea` con el juez de tres componentes
**incluida la calibración**, y publicarlas con `fuente_retirada: false` o con la bajada.

La predicción escrita antes de medir (P5) era:

> las dos fuentes re-medidas dan `fuente_retirada: false` y **al menos una** conserva **≥ 1,0** de
> margen.

## 2 · Lo que salió: no había nada retirado

La fórmula publicaba, para los dos ítems:

| ítem | `instrumento_de_la_fuente` publicado | `fuente` publicado |
| --- | --- | --- |
| `calidad_del_banco` | *juez de 1 componente (all-MiniLM-L6-v2, coseno, corte 0,7)* | `calidad-banco-v94-analisis.json` |
| `tokens_por_tarea` | *generacion original de la v3.6.0, NO repetida* | `calidad-banco-v94-analisis.json` |

Y el artefacto que la fórmula nombra en `fuente` lo produce `scripts/analiza-banco-v94.py`, donde
hay exactamente dos líneas que deciden:

```python
juez = TaskJudge()  # linea 190: el juez del ADR 0113, el vigente
veredicto = juez.puntuar_una(...)  # linea 63: sin `calibracion=`
```

**El juez de una componente de coseno no aparece en el camino que produce el 0,5082.** Y la
«generación original de la v3.6.0» tampoco: el 39,44 tok sale de las 140 tareas con el contrato v94
declarado.

Los dos textos no están desactualizados: **nunca se contrastaron con `fuente`**. Salen de
`PROCEDENCIA`, una tabla escrita a mano en `compute-capacity.py` que describe **dónde nació el ítem**
(rondas 57 y 51). `fuente` dice dónde lee hoy. Los dos campos viajan en el mismo JSON y nadie los
compara.

Es el patrón del ADR 0186 —*un control que existe y no gobierna*— con una etiqueta en lugar de un
número. Y pesa más que un número, porque `fuente_retirada` es **exactamente** lo que R136 mira: una
etiqueta falsa aquí hace que la regla vigile una excepción que ya no existe y deje de vigilar la
que sí.

## 3 · El componente que falta, y su medida

La calibración **no se puede añadir a ese artefacto**: es de tanda y exige confianzas declaradas por
tarea. El volcado del ítem (`calidad-banco-v94.json`, 280 generaciones) **no trae `confianza`**, y el
producto no la declara en la respuesta.

Sí se puede medir cuánto vale el componente, sobre el único volcado con confianzas y **sobre el
mismo número de tareas**:

| combinación | nota | Δ |
| --- | ---: | ---: |
| sin calibración (2 de 3, como el ítem) | 0,487012 | — |
| con calibración (3 de 3) | 0,526539 | **+0,039527** |

Fuente: `examples/emergence-raw-v2.json`, celda `qwen2.5-3b`, 140 tareas; publicado en
`examples/calidad-v90.json`.

**El signo se publica: el ítem está sub-declarado.** Un ítem conservador no es un ítem inflado, y
distinguirlo es la mitad del trabajo.

**Y no se cobra.** Cobrarlo exige cambiar de volcado, y eso cambia a la vez la política y el contrato
de generación: otro sistema (R14, R123). La ruta honesta es un contrato en el que el producto declare
confianza; eso es `propuesta_con_ADR`, no un número estimado (R124).

## 4 · La decisión

> **Se corrigen las dos etiquetas de `PROCEDENCIA`. `calidad_del_banco` y `tokens_por_tarea` pasan a
> `fuente_retirada: false`, con la ronda de medición que su `fuente` declara (94) y el instrumento
> que su productor ejecuta de verdad.**

| ítem | ronda antes | ronda ahora | instrumento ahora | valor | margen (puntos) |
| --- | ---: | ---: | --- | ---: | ---: |
| `calidad_del_banco` | 57 | **94** | TaskJudge, 2 de 3 (calibración repartida) | 0,5082 | 1,9672 |
| `tokens_por_tarea` | 51 | **94** | contrato v94 con `sha256` declarado, 140 tareas | 0,380325 | 1,859025 |

**Ningún valor se mueve.** La capacidad se queda en **69,27** y el delta es **+0,00**. Corregir una
procedencia no es ganar un punto, y leerlo como tal sería R123 con otro nombre.

## 5 · Lo que la corrección descubre, y es lo importante

Al quedar disponibles, los dos ítems entran en el tablero por su `margen_puntos`, y el tablero dice
algo que ninguna de las cinco rondas anteriores dijo:

| ítem disponible | margen (puntos) | condición |
| --- | ---: | --- |
| `nodos_fisicos` | 3,3333 | **comprar hardware** (condición B del ADR 0061, 360 USD) |
| `capacidad_solo_tejido` | 3,0000 | el tejido debe ganar 17 de los 22 discordantes (hoy 11) |
| **`calidad_del_banco`** | **1,9672** | **ninguna** |
| **`tokens_por_tarea`** | **1,8590** | **ninguna** |
| `tareas_compuestas_resueltas` | 0,0492 | techo 0,0656: no paga un minor ni siendo perfecto |

Lo que falta para R38 son **1,65** puntos. **Dos márgenes sin condición lo superan por sí solos**, y
llevaban tres rondas fuera del tablero porque una etiqueta escrita a mano decía que su instrumento
estaba retirado.

**La conclusión que se reabre (R158):** las rondas 88–94 nombraron `tareas_compuestas_resueltas` como
«el ítem del minor». Tenía 0,0492 puntos de margen. Mientras tanto el tablero escondía 1,9672 y
1,8590 sin condición. **El ítem nombrado no era el más pequeño por ser el único: era el único que
quedaba visible.** Esta conclusión se publica con su precio —ninguna cifra de la ronda sube— y se
declara superada.

## 6 · Lo que NO se hace

1. **No se mueve ningún valor.** Ni el 0,5082, ni el 0,380325, ni `META_TOKENS` (15,0), ni el corte
   de «resuelta» (0,70).
2. **No se estima la calibración.** No hay confianzas en el volcado del ítem y no se inventan.
3. **No se cobra el margen disponible como progreso.** Que el margen exista no es que se haya
   cobrado; el tablero lo dice en su propia lectura, ahora **derivada** y no escrita a mano.
4. **No se rebaja ningún umbral** para que la corrección parezca una mejora (R169.4).

## 7 · Un defecto encontrado por el camino, y arreglado en el mismo ADR

La frase que el tablero publicaba como `lectura` era texto fijo con dos números calculados dentro:

> «…el unico que los supera solo es `nodos_fisicos`, y exige comprar hardware.»

Al corregir las dos etiquetas esa frase **siguió diciendo lo mismo** mientras el propio artefacto
listaba tres ítems más por encima de 1,65. Habría viajado como lectura del tablero una afirmación que
el tablero desmiente tres filas más arriba.

Es el defecto de la ronda 95 —*un número que se mueve y una frase que no*— con prosa en lugar de
cifra. Ahora `lectura` se **construye** desde las filas: cuántos disponibles hay, cuáles superan por sí
solos lo que falta, y cuáles exigen condición. Una frase que no se recalcula no se puede distinguir
de una escrita a mano.

## 8 · R169, la regla que esta fase estrena

`scripts/check-rules.py --solo-ablacion-nombrada`, paso **147** de `verify.sh` (los cuatro números
pasan a **147 / 142 / 140 / 135**). Exige cuatro cosas:

1. Cinco estrategias, una de ellas la ablación, **en la misma sesión** (R3).
2. **Las siete categorías** en cada estrategia, con `n`, `tejido` y `router`: una tabla a medias se
   lee como convenga.
3. Si el tejido **no** gana, `causa_nombrada` es obligatoria y **«no aplica» no vale** (R169.3).
4. **`umbral_de_resuelta = 0,70`**: si alguien lo baja para que una estrategia pase, el paso se pone
   rojo. Es la única forma de que R169.4 gobierne y no sea una frase.

El rojo se demuestra: vaciar `causa_nombrada` y bajar el umbral a 0,60 tumba el paso, y se restaura.

## 9 · Qué queda pendiente, con nombre

- **Un contrato en el que el producto declare confianza por tarea**, que es lo único que permitiría
  cobrar el 20 % de calibración en el ítem. Sin ese contrato, el ítem se mide con dos de tres y se
  dice.
- **El techo de `calidad_del_banco` no es 1,0 en la práctica**: ningún sistema acierta las 140. Su
  margen de 1,9672 es el máximo teórico, y publicarlo como alcanzable sería el error de la ronda 95
  al revés. Se publica como margen, no como promesa.

## 10 · Cómo se comprueba

```bash
python scripts/formula-v96.py                            # el juicio, con 0 generaciones
python scripts/margenes-v96.py                           # el tablero, con la lectura derivada
python scripts/compute-capacity.py --json | grep fuente_retirada
python scripts/check-rules.py --solo-ablacion-nombrada   # R169
python scripts/check-rules.py --solo-margen-con-unidad   # R168, sigue verde
```
