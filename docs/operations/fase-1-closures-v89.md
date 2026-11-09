# Cierre de la fase 1 · la condición derivada con su fórmula

> Ronda 89. Nueve tickets: la fórmula leída del código, el generador de la rampa, la errata, el estado
> por banco, el diagnóstico, la rampa en puntos, las cuatro rutas, la ruta elegida y el acta.
>
> **Nueve cerrados, ninguno falsado, ninguno aplazado.**

## Los nueve tickets

| ticket | estado | artefacto | est. h | real h | desvío |
| --- | --- | --- | ---: | ---: | ---: |
| **T13** · la función del ítem, leída del código | `cerrado` | [`rampa-ticks-v89.md`](rampa-ticks-v89.md) | 0,75 | 0,5 | −33 % |
| **T14** · `scripts/rampa-ticks.py` | `cerrado` | [`rampa-ticks.py`](../../scripts/rampa-ticks.py) | 0,75 | 0,75 | 0 % |
| **T15** · la errata de la condición | `cerrado` | [`0165-condition-derivation.md`](../adr/0165-condition-derivation.md) | 0,50 | 0,5 | 0 % |
| **T16** · el estado del tejido por banco | `cerrado` | [`bancos-compuestos-v89.json`](../../examples/bancos-compuestos-v89.json) | 0,75 | 0,5 | −33 % |
| **T17** · por qué solo confirma uno | `cerrado` | [`rampa-ticks-v89.md`](rampa-ticks-v89.md) | 1,00 | 0,5 | −50 % |
| **T18** · la rampa realista, en puntos | `cerrado` | [`rampa-ticks-v89.json`](../../examples/rampa-ticks-v89.json) | 0,75 | 0,5 | −33 % |
| **T19** · las cuatro rutas a R38 | `cerrado` | [`rutas-r38-v89.md`](rutas-r38-v89.md) | 1,00 | 1,0 | 0 % |
| **T20** · la ruta elegida | `cerrado` | [`0168-ruta-v89.md`](../adr/0168-ruta-v89.md) | 0,75 | 0,5 | −33 % |
| **T21** · consolidar | `cerrado` | [`fase-1-closures-v89.md`](fase-1-closures-v89.md) | 0,75 | 0,25 | −67 % |

**Total: 7,00 h estimadas, 5,00 reales (−29 %).**

## Lo que se entrega

1. **La fórmula del ítem leída del código**, no de un documento: `valor = (tejido_resuelve/tareas) ×
   (confirman/4)`, con `base ≤ 1` por construcción.
2. **El generador de la rampa** (`scripts/rampa-ticks.py`), que lee el peso de `PESOS` y la base del
   primer banco declarado. **La tabla se genera: no hay una sola cifra tecleada.**
3. **La errata formal** de la condición del ADR 0159: `0,029 → 0,53` era imposible con 1 o 2 bancos.
   Exige **3/4 y 44/61** o **4/4 y 33/61**. El ADR 0159 **no se reescribe**.
4. **El estado de los cuatro bancos**: solo confirma el que se construyó buscando el efecto.
5. **Las cuatro rutas a R38, calculadas**, con C en **1,7910** y su condición declarada.
6. **La ruta elegida** (ADR 0168) y **la condición de fallo publicada antes de trabajar**.

## Los dos errores que el instrumento encontró al ejecutarse

### La ruta C salía inflada: 1,843 en vez de 1,791

**La primera ejecución de `rutas-r38-v89.py` dio `+1,8430`.**

La causa: la cobertura se calculó con `Δestado = 1/43` cuando **la cobertura es una razón entre dos
magnitudes distintas** (tareas resueltas por 1000 tokens del tejido / del router), así que un paso
mueve `estado/43` y no `1/43`.

| fórmula | Δestado | puntos | suma de la ruta C |
| --- | ---: | ---: | ---: |
| `1/43` (mal) | 0,023256 | 0,0930 | **+1,8430** (inflada) |
| `estado/43` (bien) | 0,010257 | **0,0410** | **+1,7910** |

**Es exactamente el error que la ronda 88 documentó** en `resolucion-ejes-v88.md` —«los dos intentos
equivocados subían la suma»— y **este script lo reprodujo**. La lección de R126 hay que aplicarla al
**escribir** el instrumento, no solo al leerlo. Lo encontró ejecutar el script y comparar con el
`Σ = 1,79` ya publicado.

### La latencia no llega con 0,82

El prompt 89 trae `latencia_p50 0,50 → 0,82 | +2,00`. Ejecutado da **`+1,92`**. Para `+2,00` hace
falta **0,8335**. La tabla publicada dice `0,8335`.

**Dos cifras del prompt 89 no salían de los pesos.** Es la tercera ronda seguida en que una tabla
escrita a mano no cuadra con la fórmula: por eso R133 existe.

## Lo que la fase 1 NO cierra, y se declara

| hueco | por qué sigue abierto | dónde |
| --- | --- | --- |
| que el efecto se reproduzca | es la fase 4; hoy confirma **1 de 4** | [`rampa-ticks-v89.md`](rampa-ticks-v89.md) §3 |
| la corrección mutua | es la fase 2 y no se ha empezado | — |
| el ítem a `k/4` con `k ≥ 3` | exige 6,29× la base del banco compuesto | [ADR 0165](../adr/0165-condition-derivation.md) |

## Procedencia

| dato | comando |
| --- | --- |
| la rampa | `python scripts/rampa-ticks.py` |
| los cuatro bancos | `python scripts/estado-tejido-v89.py` |
| las cuatro rutas | `python scripts/rutas-r38-v89.py` |
| los pesos y los estados | `python scripts/compute-capacity.py --json` |
