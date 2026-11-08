# Cierre de la fase 0 · baseline, ADRs y diagnóstico

> Ronda 88. Ocho tickets: uno de baseline, seis de ADR y uno de gate.
> Horas estimadas: **S** en todos (≤4 h cada uno).

## Los ocho tickets

| ticket | estado | artefacto | est. h | real h | desvío |
| --- | --- | --- | ---: | ---: | ---: |
| **T1** · baseline y las cuatro predicciones | `cerrado` | [`prompt88-baseline.md`](prompt88-baseline.md) | 1,0 | 1,5 | +50 % |
| **T2** · ADR R122 | `cerrado` | [`0153-gate-in-worktree.md`](../adr/0153-gate-in-worktree.md) | 0,5 | 0,5 | 0 % |
| **T3** · ADR R123 | `cerrado` | [`0154-one-concept-one-number.md`](../adr/0154-one-concept-one-number.md) | 0,5 | 0,5 | 0 % |
| **T4** · ADR R124 | `cerrado` | [`0155-generation-budget.md`](../adr/0155-generation-budget.md) | 0,5 | 0,5 | 0 % |
| **T5** · ADR R125 | `cerrado` | [`0156-human-label.md`](../adr/0156-human-label.md) | 0,5 | 0,5 | 0 % |
| **T6** · ADR R126 | `cerrado` | [`0157-axis-resolution.md`](../adr/0157-axis-resolution.md) | 0,5 | 0,5 | 0 % |
| **T7** · ADR R127 | `cerrado` | [`0158-push-cadence.md`](../adr/0158-push-cadence.md) | 0,5 | 0,5 | 0 % |
| **T8** · seis checks y gate a 105 | `cerrado` | `check-rules.py` + `verify.sh` + `marcar-superados-v88.py` | 2,0 | 2,5 | +25 % |

**Total: 6,0 h estimadas, 7,0 reales (+17 %).** Sin desvío de 2×, así que ningún ticket pasa a
`propuesta_con_ADR` por R55.

## Los seis defectos, confirmados antes de tocar nada

| # | defecto | confirmación |
| --- | --- | --- |
| D1 | R38 no se paga con un paso de cada eje | Σ = **1,7910** < 2,00 |
| D2 | el eje de capacidad no puede probar lo que mueve | 3 de 8, **p = 0,7266** |
| D3 | dos cifras para la misma cobertura | 0,441031 vs 0,410737 = **0,1212 pts** |
| D4 | 360 generaciones sin correr | `medido: false` en dos artefactos |
| D5 | la versatilidad no la bloquea el hardware | 1 victoria = **+1,00 punto** |
| D6 | no existe la infraestructura de proceso | los cuatro scripts faltaban |

## Lo que se cerró de verdad, y lo que solo se declaró

| cerrado con medición | declarado con su comando |
| --- | --- |
| D1, D2, D5 (aritmética reproducible) | D4: 360 generaciones, comando en el baseline |
| D3: marcado `superado_por` y **comprobado** que la cifra no se mueve (68,92) | D6: los cuatro scripts, con su orden literal |
| | R122–R127: cinco de los seis checks declaran su hueco |

**R123 pasó de rojo a verde en esta fase**, no en la 5. El check se escribió, se comprobó que
**sabía fallar** (rojo con los dos artefactos sin marca) y luego se aplicó el arreglo mínimo:
`eje-cobertura-coste-v87.json` declara `superado_por: "eje-cobertura-v86.json"`.

Se adelantó a propósito. Un gate rojo durante 50 commits no protege nada: enseña a ignorar el rojo.
La parte de R123 que queda para la fase 5 es la otra mitad —que `compute-capacity.py --json` publique
`{artefacto, definicion, superados[]}`—, no la marca.

## El error que apareció escribiendo el ADR de la resolución

El primer cálculo de Σ tomó **1/N del banco** para los tres ejes:

| intento | Δestado de cobertura | Σ | resultado |
| --- | ---: | ---: | --- |
| 1º · 1/80 (tareas del banco) | 0,012500 | **1,80** | mal |
| 2º · 1/43 (resueltas) | 0,023256 | **1,84** | mal |
| **3º · estado/43** | **0,010256** | **1,79** | **bien** |

**Δestado no es 1/N cuando el estado es una razón.** Para capacidad el denominador *es* N; para
cobertura el denominador es otra magnitud y la razón escala con `estado/N`.

Importa porque la diferencia no es cosmética: con 0,09 por paso parecería que 11 pasos de cobertura
pagan R38; con 0,04 hacen falta 24. **El error ocurrió escribiendo el ADR que lo prohíbe**, y queda
anotado en el propio ADR 0157.

## Las cuatro predicciones, ya declaradas

Están en el baseline §4 y **no se han contrastado todavía**: P1 necesita `preflight.sh` (fase 1),
P2 y P3 necesitan las 240 generaciones (fase 2), P4 las 120 de creatividad (fase 3). Ninguna se
escribe después de ver el resultado.

## El gate

**105 pasos**, 99 con `SKIP_RUST=1`, 97 con `SKIP_PYTHON=1`, 86 con los dos. Los pasos 100–105 son
R122–R127.

Y la prohibición de R127 §2, comprobada:

```bash
HECATE_FAST=1 VERIFY_HOOK=1 bash scripts/verify.sh
# HECATE_FAST=1 no vale en el push: el hook ejecuta la puerta completa.
# exit 1
```

## Lo que esta fase NO hizo

- **No movió la capacidad.** La cifra sigue en **68,92** y se comprobó después de cada cambio.
- **No corrió ninguna generación.** Eso es la fase 2 y la fase 3, y tienen su presupuesto en R124.
- **No construyó `preflight.sh` ni `gate-worktree.sh`.** Son la fase 1 y los cinco checks que los
  esperan declaran el hueco **con su comando**, no con «pendiente».
