# Cierre de la ronda 87 · el instrumento dejó de mentir

> Baseline: [`prompt87-baseline.md`](prompt87-baseline.md) · Diagnóstico:
> [`diagnostico-instrumento-v87.md`](diagnostico-instrumento-v87.md) · Cifra:
> [`capacity-v87.md`](capacity-v87.md) · Release: [`ADR 0151`](../adr/0151-release-v83-5.md).

## La cifra

| | valor |
| --- | ---: |
| al empezar | **70,47** |
| al terminar | **68,92** |
| Δ | **−1,55** |
| release | **`v4.3.5`** (R38 exige +2,00) |

**La ronda no buscaba capacidad. La ronda buscaba que el instrumento dejara de mentir y que el banco
tuviera piezas**, y las dos cosas están hechas. Que la cifra baje es la prueba de que el instrumento
funcionaba mal.

## Las dos bajadas, descompuestas

| acto | regla | qué cambió | Δ |
| --- | --- | --- | ---: |
| 1 | **R121** | `coherencia` retirada: la fórmula ya lee `entra_en_la_formula` | **−1,125** |
| 2 | **R118** | `capacidad_solo_tejido` re-medida con el juez corregido (0,4444 → 0,3750) | **−0,417** |

## Los cinco defectos

| # | defecto | cómo se descubrió |
| --- | --- | --- |
| **D1** | la fórmula no leía el control negativo del eje | `grep -c entra_en_la_formula` → **0** |
| **D2** | el documento derivaba 0,09 con una tolerancia de 1,00 | `grep CAPACIDAD:` → 70.38 vs cálculo 70.47 |
| **D3** | el ADR 0141 declaró una condición falsa | `ls scripts/measure-banco-creatividad-v86.py` → no existe |
| **D4** | el sello del banco de creatividad **no se podía recalcular** | al verificar el sello: el sha256 no reproducía `f5801659…` |
| **D5** | un test esperaba `502` y recibía **`200`** de un par ajeno | el gate falló en el paso 10 |

**D4 y D5 no estaban en el enunciado.** Los dos son el mismo defecto con otra ropa: una afirmación
que nadie comprobaba.

## Las cuatro predicciones

| # | predicha | medida | veredicto |
| --- | --- | --- | --- |
| **P1** | 0,4444 ± 0,0455 | **0,3750** | **falla** la banda, **no** dispara la falsación (≤0,3333) |
| **P2** | 69,35 ± 0,01 | **69,345** | **confirmada** |
| **P3** | ≥1 categoría con síntesis > selección | — | **sin contrastar**: 240 generaciones fuera del presupuesto |
| **P4** | creatividad ≥0,60 en 3 ± 3 de 20 | — | **sin contrastar**: 120 generaciones fuera del presupuesto |

P1 se publica con **sus dos mitades**: la predicción falla por 0,0239 y la causa que nombraba no se
dispara. Decir «acerté» sería falso; decir «el juez era el cuello» también.

## Lo que se entrega

| artefacto | contenido |
| --- | --- |
| `banco-matematicas-v87.json` | 20 tareas, ≥3 piezas cada una, **0 no componibles**, sello `70886bcd…` |
| `banco-razonamiento-v87.json` | 20 tareas, ≥3 piezas cada una, **0 no componibles**, sello `f7323aca…` |
| `ejes-ciegos-v87.json` | los cuatro ejes re-medidos, seed 82, control con su caída mínima |
| `eje-*-v87.json` | tres ejes recableados; `cobertura_coste` se queda en `v86` (R113 manda) |
| `composicion-bancos-v87.json` | la medición de composición como `propuesta_con_ADR` |
| `juez-auditoria-v87.json` | la auditoría externa como `propuesta_con_ADR` |
| 9 ADRs (0144–0152) | seis reglas nuevas, una errata, el release y el test inestable |

## El gate

**99 pasos**, `93` con `SKIP_RUST=1`, `91` con `SKIP_PYTHON=1`, `80` con los dos. Los pasos 94–99 son
R116–R121.

## Los cinco huecos que quedan, con nombre

| hueco | cuello | por qué no se cierra aquí |
| --- | --- | --- |
| auditoría externa del juez | el juez | la etiqueta la pone una persona a ciegas; un agente no puede ocupar ese lugar |
| medición de composición | el banco / el método | 240 generaciones |
| medición de creatividad | el banco | 120 generaciones |
| calibración del juez (20 % de R84) | sin instrumento externo | — |
| versatilidad | el pool / hardware | un solo `Specialist`, hardware al 0 % |

**Ninguno se ha rellenado con un número.** Los cuatro primeros llevan `medido: false`, su motivo
escrito y una `propuesta_con_ADR` con los cinco campos de R51.

## Lo que no se ha hecho

- **No se ha movido ningún umbral.** R38 en +2,00 · ganancia por categoría en ≥3 con ≥+6 · correcta
  en 0,70.
- **No se ha reescrito ningún documento fechado.** Los `v82`, `v84` y `v86` siguen con el juez que
  los produjo declarado dentro; el ADR 0141 se corrige con errata.
- **No se ha marcado ningún test como inestable.** El que falló se arregló y se demostró con cinco
  corridas (R9).
