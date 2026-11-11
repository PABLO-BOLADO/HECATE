# ADR 0181 · El techo estructural: la rampa de software se agota antes que R38

> **`superado_por` [`docs/operations/techo-v91.md`](../operations/techo-v91.md) (ronda 91, R147).**
> La tabla de márgenes de este ADR es la de la ronda 90. La ronda 91 la recalcula y **el techo sube
> +7,72 mientras la capacidad baja −6,39**: el techo crece porque el suelo baja, no porque el sistema
> pueda más. Este documento **no se reescribe** (R123); sigue siendo la fuente de lo que la ronda 90
> declaró.

- **Fecha:** 2026-11-10
- **Estado:** Aceptado · **`superado_por` `techo-v91.md`**
- **Ronda:** 90
- **Relacionado:** [0040](0040-non-negotiable-rules.md) (R38, R46), [0118](0118-capacity-4-axes.md),
  [0159](0159-release-decision.md), [0174](0174-no-retired-instrument.md), [0182](0182-release-decision.md)
- **Sustituye a:** nada. **No sustituye a R38.**

## Contexto

R38 exige **capacidad ≥ +2,00** para emitir un minor. La base es **68,92** y el objetivo **70,92**. La
ronda 90 cierra con **69,85**: **+0,93**. Faltan **1,07 puntos**.

R46 pide el ADR de techo estructural cuando la rampa de software no alcanza. Este es ese ADR. Y lo
primero que hay que dejar escrito es lo que **no** hace: **no mueve el umbral**.

## La cuenta de la ronda, con lo que movió y lo que no

| fase | lo que intentó | Δ aplicado | Δ medido y no aplicado |
| --- | --- | ---: | ---: |
| 1–3 | re-medir con los instrumentos correctos | **0,00** | −3,02 |
| 4 | el pool de 2 y la consulta adaptativa | **0,00** | — |
| 5 | recablear `cobertura_coste` con denominador que reproduce | **+0,92** | — |
| 6 | auditar fuentes, contrastar P6, publicar los ejes | **0,00** | — |
| | **base 68,92 → 69,85** | **+0,93** | |

**Las fases 1–3 midieron −3,02 y no lo cobraron.** Tres ítems estaban por encima de su valor real y al
medirlos bien dieron menos (`calidad_del_banco` 0,5645 → 0,5265, `latencia_p50` 0,5002 → 0,1472,
`tokens_por_tarea` 0,743 → 0,4921), pero **`examples/policies-ab-v39.json` no se ha tocado** y la
fórmula sigue leyendo los valores viejos: **7 de los 25 ítems, peso 0,25**, siguen alimentándose de un
instrumento retirado. Adoptarlos cuesta **−3,02** y se declina con el precio escrito en `V90-1`.

Es la distinción que hace este ADR defendible: una cosa es **medir** que la cifra está inflada y otra
**cobrar** la corrección. Cobrarla sin la ablación que R106 exige sería reemplazar un número cómodo por
otro número cómodo. La ronda elige el estado incómodo y lo publica: **la cifra sube 0,93 por un solo
concepto, y hay 0,25 de peso que se sabe mal medido y sigue en la cuenta.**

## Por qué la rampa de software se agota

Los cuatro márgenes grandes que quedan, con su naturaleza:

| ítem | margen | se paga con | ¿software? |
| --- | ---: | --- | :---: |
| `latencia_p50` | **+3,00** | bajar el `p50` de 9 717 a 1 430 ms | **no se sabe si es posible** |
| `capacidad_solo_tejido` | **+3,75** | ablación + ADR del método | sí, pero su evidencia da `p = 1,0` |
| `tareas_compuestas_resueltas` | **+3,88** | re-correr 4 bancos compuestos | **generaciones**, fuera de presupuesto |
| `nodos_fisicos` | **+3,33** | dos placas documentadas | **no: hardware** |

**Tres de los cuatro no son software puro:**

- `latencia_p50` no es una palanca de configuración: la ronda 90 midió que el motor es **15,4 % más
  rápido por token** que lo que decía el artefacto viejo, y aun así el `p50` **empeora** al medirlo con
  el protocolo de R139 (9 717 ms frente a 2 859). El estado bajó a 0,500 y no sube escribiendo código
  del plano de control.
- `capacidad_solo_tejido` tiene la mejora **medida y descartada**: con `sintesis_por_tipo` daría 0,500
  (+0,750), pero `p` pasa de 0,7266 a **1,0**. Cobrarla sería vender un número cuya evidencia
  desaparece.
- `tareas_compuestas_resueltas` exige volver a correr 4 bancos: son generaciones, y el presupuesto de
  la ronda se gastó en la fase 3.
- `nodos_fisicos` es **dinero**.

## La decisión

1. **R38 se queda en +2,00.** No se baja a +0,93, ni a +1,50, ni a nada. Un umbral que se mueve para
   que la cifra lo alcance deja de ser un umbral, y esta ronda no lo mueve.
2. **No se emite `v4.4.0`.** El release de la ronda es **`v4.3.8`** (ADR 0182), que es un patch con el
   backlog gestionado, tal y como R28 permite.
3. **Se declara el techo estructural en software**: con el presupuesto de generaciones de esta ronda y
   sin hardware nuevo, la cifra no alcanza R38. **El techo no es del sistema, es de la ronda.**
4. **Se nombra la salida con su precio**: las dos placas del ADR de hardware (T69–T72), **~$360** y
   **+3,33 puntos**, que llevarían a **73,18**. No se compran en esta ronda **y la recomendación es
   esperar**: la condición A del ADR 0061 está en 2 de 4 (capacidad 62,94 % frente a 80 %). La compra
   sólo entra por la condición B, que decide el titular.
5. **Se nombran las dos salidas de software que no cuestan dinero**: `V90-2` (+0,750, con su ablación) y
   `V90-1` (−0,154, por honestidad).

## Lo que este ADR **no** hace

- **No declara que el tejido sea un artefacto.** R82 lo prohíbe: la superioridad es por construcción; lo
  que se mide es cuánto se manifiesta, y lo medido es 0,375 en capacidad con `p = 0,7266`.
- **No retira la tesis.** El pool de 2 resuelve **63** tareas frente a **59** de la mejor célula sola, y
  gasta un **35,8 %** menos en el banco de cobertura. Eso sigue siendo cierto y sigue en pie.
- **No sube ningún peso ni redistribuye ninguno.** `coherencia` aporta 0 y su 0,03 no se reparte (R121).
- **No cierra la ronda.** La ronda cierra con su acta, su release y su backlog.

## Consecuencias

- **El siguiente minor sigue exigiendo +2,00 desde 68,92**, no desde 69,85. La base de R38 no se mueve
  al alza por un patch.
- **El backlog queda en 8 de 15**, con los cuatro de hardware y los cuatro de esta ronda.
- **La cifra 69,85 se publica en todos los documentos** que la citan, y `real-progress.md` la marca con
  su fecha.
- **La próxima ronda hereda tres cosas medidas y no cobradas**: `V90-1`, `V90-2` y `V90-3`. Ninguna es
  un hueco rellenado: las tres tienen su cifra y su condición.

## Verificación

```bash
.venv/Scripts/python.exe scripts/compute-capacity.py    # CAPACIDAD: 69.85
.venv/Scripts/python.exe scripts/check-rules.py         # R38 y R46 no se tocan
grep -n "R38" docs/adr/0040-non-negotiable-rules.md     # sigue en +2,00
```
