# La capacidad con los cuatro ejes · ronda 82

> **Cifra, una vez:** la capacidad medida con la fórmula de 25 ítems es **70,38 %**. Con la fórmula
> de 22 ítems del `v4.3.0` era **74,41 %**. **Baja 4,03 puntos** y el release es **`v4.3.1`**
> ([ADR 0120](../adr/0120-r38-reformulated.md)).
>
> Que baje no es un fallo del instrumento. Es que los cuatro ejes, **medidos sobre bancos ciegos**,
> valen poco, y los ítems a los que se les quita peso están altos. **Un instrumento más honesto baja
> la cifra cuando el sistema no cumple.**

## 1 · El reparto, ítem por ítem

Los 0,15 se toman **solo** de ítems que miden lo mismo o peor que el eje que entra. Nunca de los que
están bajos: eso sería elegir el instrumento después de ver el resultado.

| ítem | peso antiguo | peso nuevo | Δ | por qué |
| --- | ---: | ---: | ---: | --- |
| `acierto_del_banco` | 0,08 | **0,04** | −0,04 | el juez de una componente no distingue acuerdo de corrección ([ADR 0113](../adr/0113-multi-component-judge.md)) |
| `calidad_del_banco` | 0,06 | **0,04** | −0,02 | mide el mismo acierto, agregado |
| `tareas_resueltas` | 0,02 | **eliminado** | −0,02 | `cobertura_coste` lo contiene y lo corrige por unidad de cómputo (R79) |
| `tokens_por_tarea` | 0,06 | **0,03** | −0,03 | coste sin dividir por lo resuelto premia no trabajar |
| `tareas_compuestas_resueltas` | 0,04 | **0,02** | −0,02 | binaria; la coherencia lo mide de forma continua |
| `cobertura_de_categorias` | 0,04 | **0,02** | −0,02 | «categorías cubiertas» frente a «categorías ganadas» (R81) |
| **liberado** | | | **−0,15** | |

`tareas_resueltas` **se elimina del todo**, no se deja en 0,00: un ítem con peso cero sigue ocupando
una fila del desglose y da la impresión de que mide algo.

### Los cuatro que entran

| ítem | peso | qué mide |
| --- | ---: | --- |
| `capacidad_solo_tejido` | **0,06** | el intersticio: donde el tejido gana y la célula no |
| `cobertura_coste` | **0,04** | tareas por 1 000 tokens contra el router (R79) |
| `coherencia` | **0,03** | aprovechamiento: usadas / consultadas (R80) |
| `versatilidad` | **0,02** | categorías ganadas de las 2 exigidas (R81) |
| **total** | **0,15** | |

## 2 · El efecto

| | capacidad |
| --- | ---: |
| `v4.3.0` (22 ítems) | **74,41 %** |
| `v4.3.1` (25 ítems) | **70,38 %** |
| **delta** | **−4,03** |

### El desglose de los cuatro, medido sobre bancos ciegos

| eje | peso | estado | aporta | control negativo |
| --- | ---: | ---: | ---: | --- |
| capacidad | 0,06 | **0,4444** | 0,0267 | **`efecto real`** (0,4444 → 0,0000) |
| cobertura/coste | 0,04 | **0,4205** | 0,0168 | **`efecto real`** (0,4205 → 0,0000) |
| coherencia | 0,03 | **0,3750** | 0,0112 | **`efecto real (negativo)`** (0,3750 contra 0,5208 del azar) |
| versatilidad | 0,02 | **0,0000** | 0,0000 | `fragil` (no hay victorias que perder) |
| | | | **0,0547** | |

Los ítems recortados costaban **0,0951** a los precios de `v4.3.0`. El neto es
**0,0547 − 0,0951 = −0,0404**, que se publica como **−4,03 puntos** porque la capacidad final se
redondea a dos decimales.

| ítem | peso v81 | peso v82 | valor | coste |
| --- | ---: | ---: | ---: | ---: |
| `acierto_del_banco` | 0,08 | 0,02 | 0,645 | −0,0387 |
| `tokens_por_tarea` | 0,06 | 0,03 | 0,743 | −0,0223 |
| `cobertura_de_categorias` | 0,04 | 0,02 | 0,857 | −0,0172 |
| `calidad_del_banco` | 0,06 | 0,04 | 0,565 | −0,0113 |
| `tareas_resueltas` | 0,02 | eliminado | 0,279 | −0,0056 |
| **retirado** | **0,15** | | | **−0,0951** |

> **`tareas_compuestas_resueltas` no está en la tabla.** La primera versión lo bajó de 0,04 a 0,02
> y `verify.sh` paró en el paso 54: R67 (ADR 0092) le fija un suelo de 0,04. El 0,02 se tomó de
> `acierto_del_banco`, que mide 0,645, y por eso la cifra bajó otro **1,24** hasta 70,38. Un umbral
> no se ablanda para que una suma cierre.

## 3 · Por qué la capacidad es 0,4444 y no 4/80

De 80 tareas del banco ciego, solo **9** permiten comparar: el tejido gana **4**, el router gana
**5**. Las otras 71 las resuelven las dos, las fallan las dos, o no son del mismo tipo.

$$\text{capacidad} = \frac{4}{4 + 5} = 0{,}4444$$

Dividir por 80 daría 0,05 y diría que el tejido casi no acierta. Lo que el eje mide **no es cuánto
acierta**, es **cuánto acierta que la otra arquitectura no**. 0,5 es el empate, y la cifra está por
debajo.

## 4 · Los dos bancos, y por qué importan

| | banco 1 | banco 2 |
| --- | ---: | ---: |
| tareas | **80** | **60** |
| sello | `a64c19bf…` | `40b883d4…` |
| capacidad | **0,4444** (4/9) | **0,5714** (8/14) |
| `p` | 1,000 | 0,791 |

**Disjuntos: 0 tareas en común.** Los siete bancos anteriores eran superconjuntos (`40 ⊆ 61 ⊆ 76`),
así que «confirmar» era confirmar lo ya confirmado. Estos no comparten ni una tarea.

**El corpus es el mismo y se declara.** No hay un segundo corpus de 160 tareas en el proyecto. Lo
que hace independientes a estos dos bancos es la **disjunción**, no el origen.

**Ninguno cruza `p < 0,05`.** Los dos dan capacidad por encima del empate y la potencia no alcanza
para afirmarlo. Nivel: **`manifiesta parcial`**, con el cuello nombrado.

## 5 · El hallazgo incómodo: la coherencia está por debajo del azar

El control negativo de la coherencia dio el resultado que ningún documento quería:

$$\text{real} = 0{,}3750 \qquad \text{azar} = 0{,}5208$$

El tejido aprovecha **90 de 240** consultas. Elegir al azar cuántas aprovechar daría más.

Eso **no** es un artefacto del eje: es un eje que discrimina **en contra** del sistema. Se etiqueta
`efecto real (negativo)`, entra en la fórmula con su valor bajo, y el cuello se llama **agregación**:
se consultan tres células y se descarta lo que no es mayoritario.

## 6 · La suma de pesos

`compute-capacity.py` imprime la columna `peso` sumada al pie. **Vale 1,00 exacta.**

Fue esa columna la que delató un error real al escribir este cambio: el primer reparto liberaba
**0,17**, no 0,15, dejando la suma en **0,98**. Una fórmula cuyos pesos no suman 1 no es una
capacidad. `check-rules.py --solo-capacidad-4ejes` **falla** si se aparta de 1,00 en más de 0,005.

## 7 · Lo que este cambio no hace

- **No sube la capacidad.** La baja, y la bajada está declarada.
- **No cambia los umbrales** de ningún otro ítem.
- **No hace comparables 74,41 % y 70,38 %.** Son la misma realidad medida con dos varas.

## 8 · Cómo se reproduce

```bash
.venv/Scripts/python.exe scripts/build-blind-banks-v82.py     # sella los dos bancos
.venv/Scripts/python.exe scripts/measure-ejes-v82.py          # mide y controla
.venv/Scripts/python.exe scripts/build-ejes-v82.py            # cuatro artefactos
.venv/Scripts/python.exe scripts/compute-capacity.py          # 70,38 %
.venv/Scripts/python.exe scripts/check-rules.py --solo-capacidad-4ejes
.venv/Scripts/python.exe scripts/check-rules.py --solo-bancos-ciegos
.venv/Scripts/python.exe scripts/check-rules.py --solo-control-negativo
```
