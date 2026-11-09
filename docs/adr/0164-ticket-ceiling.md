# ADR 0164 · R132 · El techo de tickets se declara antes de empezar

- **Estado**: aceptado
- **Fecha**: 2026-11-09
- **Ronda**: 89
- **Reglas**: R132 (nueva), R55, R32

## Contexto

Las rondas anteriores declararon **60 tickets por tradición**. No porque hicieran falta 60, sino
porque el prompt anterior tenía 60. La ronda 88 cerró con 60 tickets y el trabajo real habría cabido
en menos; otras rondas necesitaron más y no lo dijeron.

**El problema de un techo fijo es doble:** si es bajo, el trabajo sobra y se aparca en silencio; si es
alto, se rellena para llegar al número. **Un techo que no se declara no es un techo, es una costumbre.**

## La decisión

**R132.** Cuatro obligaciones:

1. El baseline declara **`tickets_declarados`** (entero) **y el reparto por fase**, sumando exacto.
2. **Techo duro 90.** Por encima, la ronda **se parte en dos con ADR**. Un prompt de 120 tickets no es
   una ronda: son dos y nadie lo dijo.
3. **Todos los declarados se cierran** en uno de los tres estados de R51. Un declarado que no se
   trabaja es un **fallo de la ronda**, no una omisión.
4. Añadir un ticket en marcha exige **declararlo en el ledger el mismo día** y cerrar otro (R32).

## Esta ronda

**`tickets_declarados: 74`.**

| fase | tickets | rango |
| --- | ---: | --- |
| 0 | 12 | T1–T12 |
| 1 | 9 | T13–T21 |
| 2 | 19 | T22–T40 |
| 3 | 11 | T41–T51 |
| 4 | 11 | T52–T62 |
| 5 | 12 | T63–T74 |
| **total** | **74** | |

$$12 + 9 + 19 + 11 + 11 + 12 = 74$$

**74 < 90**, así que no hay que partir la ronda. Y 74 no es una tradición: es el recuento de los
tickets que el §7 del prompt enumera, uno por uno, con su letra.

## Por qué 74 y no 60

Los 74 salen de tres bloques de trabajo que las rondas anteriores intentaron y no cupieron:

| bloque | tickets | por qué no cabía en 60 |
| --- | ---: | --- |
| la condición derivada con su fórmula (fase 1) | 9 | la ronda 88 la escribió de memoria y no la comprobó |
| la corrección mutua (fase 2) | 19 | nunca se implementó; 19 es el mínimo con dos bancos y tres ablaciones |
| la reproducción en 4 bancos (fase 4) | 11 | el ítem paga por `confirman/4` y solo 1 confirma |

## Verificación

`ledger.json`:

- `tickets_declarados` **==** suma de los tickets de las 8 fases **==** longitud de la lista `tickets`.
- `check-rules.py --solo-techo-tickets` comprueba las tres igualdades y que el número no pasa de 90.
- Si una fase se parte, hay un ADR que lo dice, no una nota al pie.

## Lo que se prohíbe

- **Añadir tickets para llegar a un número redondo.** 74 es una cuenta, no un objetivo.
- **Cerrar un declarado con `eliminado_con_ADR` para bajar la cifra.** Eliminar con ADR es legítimo
  (R27) pero el ADR tiene que decir por qué no se hace; no puede ser una forma de cerrar la ronda.
- **Cambiar el techo a mitad.** Si hiciera falta, ADR y ronda partida.
