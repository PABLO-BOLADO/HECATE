# ADR 0165 · R133 · La condición de un ítem se deriva ejecutando su fórmula

- **Estado**: aceptado
- **Fecha**: 2026-11-09
- **Ronda**: 89
- **Reglas**: R133 (nueva), R67, R103, R38
- **Enmienda a**: [ADR 0159](0159-release-decision.md) §Consecuencias (con errata, no se reescribe)

## Contexto

El ADR 0159, en su bloque de consecuencias, escribió:

> El ítem por el que se pretende llegar queda **nombrado**: `tareas_compuestas_resueltas`, margen
> **+3,89**, condición `0,029 → 0,53`. No está bloqueado por hardware ni por ninguna regla.

**La condición era aritméticamente imposible, y nadie la comprobó.** El ítem no vale su estado: vale

$$\text{valor} = \frac{\text{tejido\_resuelve}}{\text{tareas}} \times \frac{\text{confirman}}{4}$$

con `tejido_resuelve ≤ tareas`, es decir `base ≤ 1`. Con **1** banco confirmando (el caso de hoy) el
techo es `1 × 1/4 = 0,25`, y con **2** es `0,50`. **Ninguna base posible alcanza `0,53`.**

La condición se escribió **de memoria**. Es el mismo defecto que la ronda 88 encontró tres veces y
publicó como lección: *el campo `condicion` se escribe con la salida del comando, no con la
intención* ([ADR 0150](0150-errata-0141.md)).

## La tabla, generada ejecutando la función

`scripts/rampa-ticks.py` lee el peso del código, lee la base del primer banco declarado y resuelve
`base × (k/4) = 0,53` para los cuatro escenarios. Salida literal (`python scripts/rampa-ticks.py`):

```
banco base      examples/collective-intelligence-v78-p1.json
base actual     7/61 = 0.114754
bancos          4 declarados en BANCOS_COMPUESTOS
peso del item   0.04  (1 punto de estado = 4.0 puntos de capacidad)
objetivo        0.53

  k  fraccion  valor hoy  techo b=1  pts hoy  pts techo  base nec.  tareas  ?
  1    0.2500   0.028689     0.2500   0.1148     1.0000          -       -  IMPOSIBLE
  2    0.5000   0.057377     0.5000   0.2295     2.0000          -       -  IMPOSIBLE
  3    0.7500   0.086066     0.7500   0.3443     3.0000     0.7067      44  si
  4    1.0000   0.114754     1.0000   0.4590     4.0000     0.5300      33  si
```

| `k` bancos que confirman | valor con la base de hoy | **techo si `base = 1`** | puntos en el techo | base necesaria para 0,53 | tareas sobre 61 | ¿alcanzable? |
| ---: | ---: | ---: | ---: | ---: | ---: | --- |
| **1** (hoy) | 0,028689 | **0,25** | 1,00 | — | — | **NO** |
| **2** | 0,057377 | **0,50** | 2,00 | — | — | **NO** |
| **3** | 0,086066 | 0,75 | 3,00 | **0,7067** | **44** | sí |
| **4** | 0,114754 | 1,00 | 4,00 | **0,5300** | **33** | sí |

$$\text{base necesaria} = \frac{0{,}53}{k/4} = \frac{2{,}12}{k} \qquad \Rightarrow \qquad k=1: 2{,}12 \; ; \; k=2: 1{,}06 \; ; \; k=3: 0{,}7067 \; ; \; k=4: 0{,}53$$

**Las dos primeras filas son la prueba de la imposibilidad**: `2,12 > 1` y `1,06 > 1`, y la base no
puede pasar de 1 porque el tejido no puede resolver más tareas que las que tiene el banco.

## La errata, formal

| lo que el ADR 0159 dijo | lo que la función dice |
| --- | --- |
| condición `0,029 → 0,53` | **imposible con 1 o 2 bancos**: el techo es `0,25` y `0,50` |
| implica +2,00 puntos | los `+2,00` exigirían el techo de `k=2` con `base = 1`, que **no existe** |
| «no está bloqueado por ninguna regla» | está bloqueado **por su propia aritmética**, y eso es peor: una regla se reabre, una identidad no |

**La condición correcta, derivada:** llegar a `0,53` exige **3 de 4 bancos confirmando y `44/61`
tareas resueltas** (6,29× la base de hoy), o bien **4 de 4 y `33/61`** (4,71×).

Y los puntos que aporta cada escenario, con el peso real de `0,04`:

| escenario | valor del ítem | aporta (puntos) | Δ vs hoy |
| --- | ---: | ---: | ---: |
| hoy (1 de 4, base 7/61) | 0,0287 | 0,115 | — |
| techo con 2 de 4 y base 1 | 0,50 | 2,00 | **+1,885** |
| techo con 3 de 4 y base 1 | 0,75 | 3,00 | **+2,885** |
| techo con 4 de 4 y base 1 | 1,00 | 4,00 | **+3,885** |

## La tabla que el prompt 89 traía, y por qué no se copia

El §4.2 del prompt 89 publica una columna «puntos de capacidad» con los valores **3,00 / 1,80 / 0,90 /
0,00**. **No sale de la fórmula.** Ejecutada, la columna es **1,00 / 2,00 / 3,00 / 4,00**.

Un `3,00` aparece en la tabla del prompt en la fila `k=1` y en la generada en la fila `k=3`: parece un
desplazamiento de filas. **No se copia, se genera.** Que el propio prompt que ordena «derivar
ejecutando» traiga la columna tecleada a mano es la mejor demostración de que R133 hacía falta.

## Lo que R133 obliga a partir de ahora

1. **Toda condición del tipo «de X a Y da Z puntos» se calcula ejecutando la función del ítem.** La
   tabla de escenarios va en el ADR.
2. **Si la condición es inalcanzable con la ponderación vigente, se dice ANTES de planificar**, y se
   nombra qué otra cosa hace falta (más bancos que confirmen, o un ítem distinto).
3. **La errata se publica como ADR nuevo.** El documento fechado **no se reescribe** (R27).

## Consecuencias para la ronda 89

- **La ruta al ítem no es «subir el estado a 0,53».** Es **conseguir que 3 o 4 bancos confirmen**, y
  para eso hace falta que el efecto se reproduzca, que es la fase 4.
- **Si P4 falla (1 de 4)**, el ítem se queda con techo `0,25` y la ruta C se queda en **1,79**: R38
  tampoco se cumple. Está escrito en el baseline **antes** de trabajar.
- El objetivo `0,53` **se mantiene** como objetivo. Lo que cambia es que ahora se sabe **qué hace
  falta** para llegar, y que sin 3 bancos no se llega.

## Verificación

- `python scripts/rampa-ticks.py` reproduce la tabla de arriba **byte a byte**.
- `python scripts/rampa-ticks.py --json` escribe `examples/rampa-ticks-v89.json`.
- `check-rules.py --solo-condicion-derivada` exige el documento, el artefacto y que la tabla cite
  **44** y **33** como mínimos.
