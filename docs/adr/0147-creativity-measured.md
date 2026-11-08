# ADR 0147 · La creatividad se mide, y un cero del banco no es un cero del tejido

- **Estado**: aceptado
- **Fecha**: 2026-11-09
- **Ronda**: 87
- **Reglas**: R119, R91, R11

## Contexto

El ADR 0141 construyó y selló 20 tareas componibles para creatividad y dejó la medición como
propuesta con ADR. La condición que declaró —«el script existe y el banco está sellado»— era **falsa
en una de sus dos mitades**: el script no existía (defecto D3 de esta ronda).

Mientras no se mida, el eje de creatividad aporta **1 de 20** y no se sabe si ese 1 es del tejido o
del banco. Es exactamente la pregunta que el banco pretendía responder.

## Opciones consideradas

| opción | motivo del descarte |
| --- | --- |
| **A** · dejar el cero y declarar el eje bloqueado por medición | publica un cero sin saber de quién es |
| **B** · medir con el banco de la ronda 86 | tiene una sola pieza de referencia: no es componible |
| **C** · escribir el script y medir sobre el banco sellado `f5801659…` | **elegida** |

## La decisión

1. **Se escribe `scripts/measure-banco-creatividad.py`** como adaptador fino sobre
   `measure-emergence.py`: traduce `enunciado` → `prompt`, delega la generación y la puntuación, y no
   reimplementa nada. Un segundo camino de medición sería un segundo instrumento.
2. **Se verifica el sello antes de medir**: `f58016597cbff7ea4887e6b2fdd214abd8126f4ebe977ae6b4bb1e34b980bdc9`.
   Si no coincide, no se mide: el banco se tocó y la condición de ciego (R72) está rota.
3. **120 generaciones** (20 tareas × 6 métodos) con `--reanudar`, y el artefacto declara cuántas se
   reanudaron y cuántas son nuevas.
4. **Se publica el resultado que salga.** Si el tejido sigue en 1 de 20, el cero es del banco ya
   descartado y el cuello pasa al pool, con nombre. Si sube, la creatividad entra en la fórmula con
   su peso.

### La condición que este ADR deja cerrada

Un campo de condición que se escribe por lo que la propuesta *va a* producir no es una condición: es
una intención con formato de verificación. **La condición de un ADR se comprueba con el comando que
la comprueba, en el momento de escribirlo.** El ADR 0141 se corrige con una errata (ADR 0150), no se
reescribe.

## Consecuencias

- El artefacto es `examples/juez-auditoria-v87.json` para la parte de auditoría del juez y
  `examples/creatividad-v87.json` para la medición del eje.
- Si el eje sube por encima de 0, la ronda **no** lo celebra: la ronda 87 no busca capacidad.
- `measure-banco-creatividad-v86.py` **no se crea con ese nombre**: el prefijo `v86` en un script que
  se escribe en la ronda 87 sería una fecha falsa en el nombre de un fichero.
