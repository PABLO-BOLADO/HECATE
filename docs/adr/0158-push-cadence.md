# ADR 0158 · Push por fase con preflight por commit

- **Estado**: aceptado
- **Fecha**: 2026-11-08
- **Ronda**: 88
- **Reglas**: R127, R4, R109, R110

## Contexto

R4 dice «un ticket, un commit, un push». El hook `pre-push` ejecuta la puerta completa: **99 pasos,
25–45 min** con compilación de Rust en frío.

Con 60 tickets por ronda:

$$60 \times 25\text{–}45\ \text{min} = \mathbf{25\text{–}45\ \text{h}}$$

**de espera por ronda**, sin contar el trabajo. La ronda 87 se pasó más tiempo esperando la puerta que
escribiendo código. Y un proceso que impide trabajar se abandona: la respuesta natural es empujar
menos, o empujar sin mirar.

R109 dice que **el push es la puerta** y R110 que un `EXIT=0` solo cuenta con el último paso en verde.
Ninguna de las dos cambia. Lo que cambia es **cuándo** se empuja.

## Opciones consideradas

| opción | motivo del descarte |
| --- | --- |
| **A** · seguir con un push por ticket | 25–45 h de espera por ronda. Es el cuello real de las próximas cinco rondas |
| **B** · saltar pasos en el push | debilita la puerta: R110 lo prohíbe y el paso saltado es siempre el que hacía falta |
| **C** · cachear el resultado de la puerta por commit | un verde cacheado sobre otro árbol es el defecto que R122 cierra |
| **D** · **commit por ticket + preflight rápido + un push por fase** | **elegida** |

## La decisión

Cinco condiciones, y ninguna toca el contenido de la puerta:

1. **Commit atómico por ticket**, con su mensaje del *porqué* y pathspec explícito. Sigue siendo uno
   por ticket.
2. **`scripts/preflight.sh` antes de cada commit**: `ruff check .`, `ruff format --check .`,
   `cargo fmt --all -- --check`, `check-rules.py`, `check_metrics.py`, `audit-tickets.py`. **< 90 s**.
   Si falla, **no se commitea**.
3. **Un push por fase**, desde el worktree (R122), con la puerta completa.
4. **`scripts/check-fase.py <fase>` antes del push de la fase**: cada ticket de la fase tiene su
   artefacto **en la ruta pedida**. Una fase con un ticket sin artefacto no se empuja.
5. **El tag de release sigue exigiendo puerta completa sobre árbol limpio** (R2, R110).

### Lo que se pierde, y se dice

**El bisecado de un fallo por ticket.** Con un push por fase, un rojo en el push de la fase no dice
cuál de los ~10 commits lo rompió; hay que bisecar a mano.

Se compensa con:

| mecanismo | qué cubre |
| --- | --- |
| `preflight.sh` (< 90 s) | todo lo que falla rápido: lint, formato, métricas, huérfanos |
| `check-fase.py` | que ningún ticket declare cerrado sin artefacto |
| El bisecado manual, con 10 commits por fase | 4–5 bisecados por ronda como mucho |

**Un fallo que el preflight no ve y que la puerta sí** (un test de integración, un test de Rust lento)
aparece una vez por fase en vez de una vez por ticket. El coste de encontrarlo sube; el de buscarlo
baja 60×.

### Lo que se gana

| | antes | después |
| --- | ---: | ---: |
| esperas por ronda | 60 | **6** |
| horas de espera | 25–45 h | **3–5 h** |
| trabajo durante la puerta | bloqueado | **libre** (R122) |

## Consecuencias

- `scripts/preflight.sh` con **su autoprueba**: un `ruff` roto tiene que abortar en < 90 s con el
  mensaje correcto. Un preflight que no sabe fallar es un `sleep 90`.
- `docs/operations/cadencia-v88.md` con la tabla de las 6 fases y sus timestamps reales.
- `check-rules.py --solo-cadencia-push` (paso 105) comprueba que el preflight existe, que declara sus
  seis comandos, y que el documento de cadencia tiene las seis fases con hora de push.
- **R4 cambia de cadencia, no de exigencia**: el commit sigue siendo atómico y el push sigue siendo la
  puerta. Lo que se retira es «un push por ticket», que nunca fue una garantía sino un coste.

## Por qué esto no es «ir más rápido bajando el listón»

El listón son **los mismos 105 pasos**. Lo que cambia es cuántas veces se pagan y sobre qué árbol:

| | antes | después |
| --- | --- | --- |
| pasos | 99 | **105** (más, no menos) |
| árbol verificado | el de trabajo, móvil | **el commit, inmóvil** (R122) |
| veces por ronda | 60 | 6 |

**Se paga menos veces una garantía mejor.** Si la propuesta hubiera sido «saltarse los tests lentos en
el push», sería lo contrario y se habría descartado — que es exactamente lo que hace R127 §2 con
`HECATE_FAST=1`: permitido en local, **prohibido en el push**, y `verify.sh` aborta si las dos
variables están puestas a la vez.
