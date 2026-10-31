# `shortfall_matching` con heterogeneidad real: el perfil distingue, la regla no

> Ticket 3 del prompt 48. Instrumento: `scripts/measure-shortfall-heterogeneous.py`.
> Datos crudos: [`examples/shortfall-heterogeneous.json`](../../examples/shortfall-heterogeneous.json).
>
> Con los tres modelos sub-1B del prompt 47 el reparto elegía **la misma célula en 49 de 50 tareas**.
> Se atribuyó a que los modelos eran iguales. Con cinco células que van de 135 M a 3 B, el reparto
> elige **dos** de cinco. La heterogeneidad **no era** la única causa.

## 1. El resultado

| Célula | Veces elegida de 20 |
| --- | --- |
| `qwen2.5-coder-0.5b` | **15** |
| `qwen2.5-0.5b` | **5** |
| `qwen2.5-3b` | **0** |
| `smollm2-360m` | **0** |
| `smollm2-135m` | **0** |

**Dos modelos distintos, no tres.** El criterio de aceptación del ticket (≥ 3) **no se cumple**, y esta
vez no es por falta de heterogeneidad: la tabla de perfiles de
[`expert-profiles-v2.md`](expert-profiles-v2.md) tiene al 3B ganando razonamiento con 0,80 frente a
0,40, y al `smollm2-360m` ganando código con 0,72 frente a 0,59.

## 2. Por qué: la regla es un umbral de coste, no una regla de calidad

`shortfall_matching` elige **la más barata que cumple**. No la mejor. Y eso, con un umbral de 0,40,
significa que **0,40 y 0,80 son iguales a efectos de la decisión**:

```text
razonamiento: exige 0,40 con margen 0,05
  qwen2.5-0.5b   mide 0,40   cuesta  5 096 ms   <- cumple, y es la más barata
  qwen2.5-3b     mide 0,80   cuesta 12 748 ms   <- cumple, y es 2,5× más cara
```

Las dos cumplen, las dos son válidas, y gana la barata. **El 3B nunca se elige**, aunque dobla la
calidad en la única dimensión donde es el mejor, porque la regla no pregunta «cuánto mejor», pregunta
«¿llega?».

Lo mismo con `smollm2-360m`: gana código con 0,72 pero cuesta 2 074 ms frente a los 1 734 ms del
coder, así que pierde por 340 ms.

### Qué habría hecho falta para que ganara el 3B

| Regla | Qué elegiría en razonamiento |
| --- | --- |
| **Carencia con umbral** (la actual) | `qwen2.5-0.5b`, 0,40 a mitad de precio |
| Utilidad por coste (`calidad / coste`) | `qwen2.5-0.5b` (0,40/5096 = 7,8e-5 frente a 0,80/12748 = 6,3e-5) |
| **Satisfacción con techo** (`min(calidad, exigido)`) | **empate a 0,40**: la regla no tiene con qué desempatar |
| **Umbral más alto** (0,70) | `qwen2.5-3b`, y sólo él |

La cuarta fila es la interesante: **con un umbral de 0,70, el 3B se elegiría**. El 0,40 que usa
`Requisitos::estimar` está calibrado para que «casi todos cumplan», y eso es lo que aplana el tejido.

**Y esto no se toca en este prompt.** La regla de prioridad prohíbe reescribir el router, y cambiar
`shortfall_matching` para que gane el 3B sería elegir el resultado. Se documenta la medida y se deja la
palanca donde está.

## 3. La tercera causa, que no venía en el encargo

El prompt 48 listaba cuatro causas del resultado negativo del prompt 47:

1. modelos demasiado similares,
2. router determinista,
3. banco sin debugging ni tool use,
4. confianza que no separa.

**Hay una quinta, y es la que este ticket destapa: la regla de decisión es un umbral, y un umbral
colapsa la heterogeneidad.** Haber arreglado sólo las cuatro primeras habría dejado el reparto
eligiendo la misma célula barata con un tejido perfectamente heterogéneo, y el resultado negativo se
habría atribuido a la hipótesis cuando la causa era la regla.

Por eso el experimento del ticket 8 mide **cuatro** configuraciones y no tres: A (una célula), B
(reparto por carencia, que es esta regla), B+cascada y C (con ODAR, política del tejido y
exploración). Si C supera a B es porque una de esas tres piezas **rompe el umbral**, y eso es
exactamente lo que hay que medir.

## 4. Lo que estos números no dicen

1. **No dicen que el 3B sea inútil.** Dicen que esta regla no lo elige. La cascada sí puede elegirlo:
   si el barato no llega al umbral de confianza, sube, y el 3B es la única célula que puede atender
   razonamiento con calidad alta.
2. **El coste es sólo latencia.** La VRAM va a cero porque las cinco células corren en CPU y no se
   midió. Con VRAM real, el 3B sería **aún más caro** y perdería todavía más.
3. **Los perfiles son de cinco tareas por dimensión.** Un 0,40 puede ser dos de cinco tareas, y el
   0,80 cuatro de cinco. La diferencia es real pero no tiene precisión de laboratorio.
4. **No se ha medido qué habría pasado con otro umbral.** Se calcula a mano en §2 y se declara como
   cálculo, no como medida.

## 5. Estado del ticket

**Parcial, con la causa medida.** El criterio (≥ 3 modelos) no se cumple, y el motivo no es el que el
encargo suponía. Se cierra así en vez de subir el umbral hasta que salgan tres modelos, que sería
elegir el resultado midiendo.
