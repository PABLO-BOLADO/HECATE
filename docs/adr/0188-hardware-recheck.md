# ADR 0188 · El hardware se re-decide con la cifra de esta ronda (R148)

- **Fecha:** 2026-11-10
- **Estado:** Aceptado
- **Ronda:** 91
- **Reglas:** R148 (nueva), R141, R41
- **Relacionado:** [0061](0061-hardware-deferred.md) (las cuatro condiciones),
  [0178](0178-hardware-decision.md) (la recomendación de la ronda 90: esperar)

## Contexto

El ADR 0178 recomendó **esperar** porque la condición A del ADR 0061 está en **2 de 4**:

| condición A (las cuatro a la vez) | exigido | hoy (ronda 90) | ¿cumple? |
| --- | ---: | ---: | :---: |
| **1** · capacidad, con los umbrales de `v4.1.0` | ≥ 80 % | **62,94 %** | **no** |
| **2** · motor con 14 mejoras medidas y `delta > 0` | 14 de 14 | **8 de 14** | **no** |
| **3** · 4 transportes con `interfaces_de_primera` | ≥ 0,60 | **1,000** | **sí** |
| **4** · cascada | ≤ 25,0 tok y nota ≥ 0,60 | **20,8 / 0,6002** | **sí** |

**La condición 1 está 1,80 puntos MÁS LEJOS que cuando se escribió el ADR** (64,74 → 62,94), porque la
ronda 87 bajó la cifra a propósito al hacer que el instrumento dejara de mentir. Comprar entonces habría
sido comprar contra la cerradura del propio ADR que gobierna la compra.

### El problema que este ADR cierra

Si la ronda 91 mueve la capacidad —y su tesis entera es que puede moverla hasta +5,89— entonces **la
condición 1 cambia y nadie lo diría**. El ADR 0178 se quedaría citándose con un 62,94 % que ya no es
cierto, y la recomendación de esperar seguiría publicada con la cifra del año anterior.

Es el defecto de R147 aplicado al hardware: **un documento de decisión calculado una vez y citado para
siempre**.

## La decisión

> **Al cerrar la ronda, se recalculan las cuatro partes de la condición A y se re-emite la recomendación
> con la cifra del día.**

### Las cuatro condiciones

1. **Las cuatro partes, cada una con su valor medido.** No «la condición A sigue sin cumplirse»: **cuál**
   falta y **cuánto** le falta.
2. **La recomendación se re-emite, una de tres** —comprar / no comprar / esperar— con su porqué y con
   **qué parte de la condición falta**. Un «depende» no es una recomendación.
3. **El coste y los puntos por dólar se recalculan** con el margen de esta ronda. Lo que hoy son $108 por
   punto no lo serán si el margen restante cambia.
4. **No se compra en esta ronda.** La decisión es del titular y esta ronda le da **el número actual**, no
   una autorización.

### Por qué la condición 1 se mide con los umbrales de `v4.1.0`

Porque es lo que dice el ADR 0061 y porque es la única forma de que la comparación signifique algo. Con
los umbrales vigentes la cifra es 69,85; con los de `v4.1.0` es 62,94. **Usar la favorable para decir
«estamos más cerca del 80 %» sería renegociar el requisito midiéndolo distinto**, que es el defecto del
ADR 0060 que la ronda 90 publicó y no repitió.

## Lo que este ADR **no** hace

- **No cambia las condiciones del ADR 0061.** Las cuatro siguen siendo cuatro y se exigen a la vez. Lo
  que se prohíbe es citarlas con valores viejos.
- **No compra.** Ni esta ronda ni la anterior; la condición B es del titular.
- **No afirma que la ronda 91 vaya a mover la condición 1.** Puede no moverse, y entonces la
  recomendación sigue siendo esperar con la misma cifra. Se publica igual, con la fecha nueva.

## Consecuencias

- **`docs/operations/hardware-decision-v91.md`**, que sustituye al `v90` con `superado_por` (R123).
- **`check-rules.py --solo-hardware-recalculado`** (paso 127): falla si el documento de hardware de la
  ronda vigente no lleva las cuatro partes con valor y una recomendación de las tres.
- **El `hardware-decision-v90.md`** se marca `superado_por: hardware-decision-v91.md` y deja de leerse.

## Verificación

```bash
.venv/Scripts/python.exe -c "import json;d=json.load(open('examples/condicion-a-v91.json'));print([(c['nombre'], c['valor'], c['exigido'], c['cumple']) for c in d['condiciones']])"
.venv/Scripts/python.exe scripts/check-rules.py --solo-hardware-recalculado
```
