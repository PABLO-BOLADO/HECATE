# ADR 0163 · R131 · Ninguna fase se salta y ninguna se cierra con trabajo abierto

- **Estado**: aceptado
- **Fecha**: 2026-11-09
- **Ronda**: 89
- **Reglas**: R131 (nueva), R51, R89, R129

## Contexto

**El defecto que cierra:** un agente cansado salta a la fase siguiente y deja la anterior a medias. El
acta dice «cerrada» porque nadie comprobó el orden. Y el acta no miente a propósito: miente porque
**nadie la compara con el ledger**.

En la ronda 88, `check-fase.py` comprobaba los artefactos de una fase, pero **nada comprobaba que las
fases se cerraran en orden**. Un acta con la fase 3 cerrada y la 2 a medias habría pasado.

## La decisión

**R131.** Cuatro obligaciones:

1. **Orden monótono.** No se abre la fase `N+1` mientras `N` tenga un ticket no cerrado.
2. **Un ticket `cerrado` sin artefacto en su ruta pedida no cuenta** (R89). Ya lo exige
   `check-fase.py`; R131 lo extiende al ledger.
3. **Si una fase se cierra con un hueco, el hueco va nombrado** con `propuesta_con_ADR` y
   `medido: false`. **No se borra la fila.** Borrar la fila es la forma silenciosa de bajar el techo.
4. **Prohibidos `en_progreso`, `pendiente`, `casi_hecho`, `parcial`, `bloqueado_sin_ADR`** como estado
   de un ticket. El estado es uno de tres: `cerrado` / `falsado` / `propuesta_con_adr` (R51).

## Por qué los cinco estados prohibidos

`casi_hecho` es un estado que no se puede comprobar. `parcial` es el que la ronda 84 usó para decir
«medido a medias» sin decirlo. `bloqueado_sin_ADR` es el que deja un ticket sin cierre para siempre
porque nadie escribió el ADR que lo aparca. Los tres son formas de **no cerrar** con apariencia de
trabajo.

El equivalente legal de los tres es **`propuesta_con_ADR` con sus cinco campos** (por qué, solución,
coste, condición de desbloqueo, ticket siguiente). La diferencia no es de vocabulario: es que el ADR
se puede leer y el `casi_hecho` no.

## Cómo se comprueba

`check-constancia.py --orden` recorre las fases en orden y falla si encuentra una fase `abierta`
**antes** de una `cerrado`. Además:

- una fase `cerrado` con algún ticket en estado distinto de los tres legales → rojo;
- una fase `cerrado` con `artefacto` vacío → rojo;
- `siguiente_fase` que salta una abierta → rojo.

**Test de la inversa:** un ledger con la fase 3 `cerrada` y un ticket `en_progreso` tiene que ser
rechazado. Sin ese test, el check no sabe fallar.

## Consecuencias

- El ledger tiene un campo `siguiente_fase` que **el script calcula**, no el agente. Un agente que
  escribe su propia siguiente fase puede saltarse una.
- `check-rules.py --solo-orden-fases` verifica que el checker existe, que prohíbe los cinco estados y
  que el ledger no los usa.
- El coste es cero y el beneficio es que la pregunta «¿por dónde voy?» tiene una respuesta que no
  depende de la memoria de nadie.
