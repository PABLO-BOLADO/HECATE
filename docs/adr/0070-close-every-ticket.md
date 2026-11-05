# ADR 0070 · R51: un ticket del prompt se cierra antes de terminar el prompt

- **Estado:** aceptado
- **Fecha:** 2026-11-05
- **Añade a:** [ADR 0040](0040-non-negotiable-rules.md) la regla **R51**.
- **Origen:** seis rondas seguidas dejando entre 15 y 30 tickets abiertos, con la cifra de capacidad
  sin subir.

## 1 · El patrón que esta regla prohíbe

| ronda | tickets abiertos | cerrados | capacidad al cerrar |
| --- | ---: | ---: | ---: |
| prompt 73 | 85 | 60 (71 %) | 64,74 % |
| prompt 74 | 49 | 13 explícitos, resto sin declarar | 70,28 % de definición, **64,74 % de sistema** |

La métrica **no subió** y la deuda **sí**. Ese es el patrón: abrir mucho, cerrar poco, y dejar el
cierre para una ronda que tampoco cierra. R51 lo corta.

## 2 · La regla

Al terminar un prompt, **el 100 % de sus tickets** está en uno de estos tres estados, y solo estos
tres:

| estado | qué exige | comprobable |
| --- | --- | --- |
| **`cerrado`** | artefacto (ruta o commit) **+** test **+** medición con cifra | sí |
| **`falsado`** | medición publicada con cifra; la hipótesis no se cumplió | sí |
| **`propuesta_con_ADR`** | ADR con **los cinco campos** | sí |

**Los cinco campos de `propuesta_con_ADR`**, sin los cuales el ticket no existe:

1. **Por qué no se cierra hoy** — con la cifra o la dependencia que lo impide.
2. **Solución concreta** — qué se hará, no «investigar».
3. **Coste estimado** — talla S/M/L **y** horas.
4. **Condición de desbloqueo** — qué tiene que ser cierto para poder hacerlo.
5. **Ticket siguiente** — el identificador que lo ejecutará.

**Estados prohibidos**, y el check los rechaza por nombre: `en_progreso`, `pendiente`,
`casi_hecho`, `parcial`, `bloqueado_sin_ADR`.

## 3 · Por qué «propuesta_con_ADR» no es una puerta trasera

Es la objeción obvia: si todo se puede cerrar como «propuesta», la regla no obliga a nada. La
diferencia es que **el ADR exige los cinco campos**, y el campo 5 —«ticket siguiente»— encadena la
deuda a una ronda concreta en vez de dejarla flotando. Un `propuesta_con_ADR` sin ticket siguiente
es deuda sin dueño, y el check lo rechaza.

Y hay un techo: si una ronda cierra **menos del 85 %** de sus tickets con `cerrado` o `falsado`, la
ronda siguiente **no puede abrir features** (R50). Las dos reglas juntas cierran el círculo.

## 4 · Comprobación

`python scripts/check-rules.py --solo-cierre` (paso 37 de `verify.sh`). Falla si:

- un ticket del prompt está en un estado prohibido;
- un `propuesta_con_ADR` no tiene su ADR;
- el ADR no declara los cinco campos (se buscan sus cinco encabezados).

El registro que lee es `examples/round-closure-v75.json`, con una fila por ticket.

## 5 · Lo que esta regla **no** hace

- No prohíbe abrir tickets: prohíbe **dejarlos abiertos**.
- No obliga a cerrar 51 tickets si 51 no son alcanzables: obliga a que los no alcanzables tengan
  ADR con plan. La diferencia entre «no llegué» y «no llegué y aquí está lo que falta» es toda la
  regla.
- No sustituye a R50: R50 mide el **porcentaje**, R51 mide el **estado de cada ticket**.
