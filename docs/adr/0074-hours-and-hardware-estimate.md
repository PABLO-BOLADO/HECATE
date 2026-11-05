# ADR 0074 · R55 y R56: horas declaradas por ticket y estimación de hardware que se revisa

- **Estado:** aceptado
- **Fecha:** 2026-11-05
- **Añade a:** [ADR 0040](0040-non-negotiable-rules.md) las reglas **R55** y **R56**.
- **Refuerza:** [ADR 0061](0061-hardware-deferred.md) (el hardware se aparca, no se simula).

## 1 · R55 · Las horas se declaran antes de abrir el ticket

Cada ticket declara **talla S/M/L y horas** **antes** de abrirse. Al cerrarlo se publican tres
columnas: `estimado_h | real_h | desvío_%`.

| talla | horas |
| --- | ---: |
| **S** | 1–2 |
| **M** | 4–8 |
| **L** | 16–24 |

**Si un ticket excede 2× su estimación**, no se arrastra en silencio: se cierra como
`propuesta_con_ADR` y se abre un ticket siguiente **con la nueva estimación**. La regla existe
porque la estimación que se equivoca dos veces ya no es una estimación, es una costumbre.

**Comprobación:** `python scripts/check-rules.py --solo-horas` (paso 40) falla si un ticket cerrado
en `examples/round-closure-v75.json` no declara `estimado_h`, `real_h` y `desvio_pct`.

## 2 · R56 · La estimación de hardware se publica al inicio y se revisa al final

`docs/operations/hardware-estimate.md` declara, al empezar cada ronda, cuánto trabajo queda hasta
tener hardware propio, con una fecha. **Al final de la ronda se revisa.** Si la revisión dice «queda
más que la ronda anterior», el release **no se emite** hasta explicar por qué.

La regla existe por un motivo concreto: seis rondas seguidas dijeron «el hardware está bloqueado» sin
decir **cuánto falta**, y una estimación que nunca se publica no se puede incumplir. Un bloqueo con
fecha es una decisión; un bloqueo indefinido es una forma de no decidir.

**Comprobación:** `python scripts/check-rules.py --solo-estimacion` (paso 41) falla si
`hardware-estimate.md` no declara la ronda en la que se actualizó.

## 3 · Las dos estimaciones actuales, y por qué son dos

La diferencia entre ellas **no es técnica, es de disciplina**:

| escenario | condición | semanas | meses |
| --- | --- | ---: | ---: |
| **R51 se respeta** | cada ronda cierra el 100 % de sus tickets | 16–23 | **4–6** |
| **patrón actual** | cada ronda deja 20–30 abiertos | 40–56 | **10–14** |

No son dos proyectos distintos: es el mismo trabajo, hecho de dos maneras. La tabla honesta está en
`docs/operations/hardware-estimate.md`, con una fila por fase y su fecha estimada.

## 4 · Lo que estas reglas **no** hacen

- **No** convierten una estimación en un compromiso. Una fecha estimada se puede incumplir; lo que no
  se puede es **no publicarla**.
- **No** desbloquean el hardware. Lo que hacen es que el bloqueo tenga tamaño y fecha, que es lo que
  el ADR 0061 pide desde el principio.
