# La capacidad release a release · ronda 82

> **Por qué existe este documento.** El [ADR 0120](../adr/0120-r38-reformulated.md) §5 lo exige: para
> aplicar R90 —comparar la capacidad **contra el release donde cambió**— hace falta ver, de un
> vistazo, **cuándo** cambió la cifra y **con qué fórmula**. Sin la columna de la fórmula, dos cifras
> de releases distintos se comparan como si fueran la misma vara, y ahí es donde este proyecto ya se
> engañó dos veces.

## 1 · La tabla

Las cifras son **las que cada release publicó**, no una recalculación sobre los datos de hoy. La
columna `fórmula` cuenta los ítems de `PESOS` en `scripts/compute-capacity.py` en el tag
correspondiente, leídos con `git show <tag>:scripts/compute-capacity.py`.

| release | capacidad | fórmula | Δ vs release anterior | ¿es el release de cambio? |
| --- | ---: | ---: | ---: | --- |
| `v4.0.3` | 62,57 % | 11 ítems, 5 dimensiones | — | no |
| `v4.1.0` | **73,16 %** | 21 ítems | **+10,59** | **sí**: R38 cumplido con +2,88 contra `v4.0.5` |
| `v4.1.1` | 75,97 % | 21 ítems | +2,81 | **no**: los +2,81 son **renegociación de umbral** (ADR 0083), no sistema |
| `v4.1.2` | 75,52 % | 21 ítems | −0,45 | no |
| `v4.2.1` | **74,41 %** | 22 ítems | −1,11 | no: la ronda **retira una afirmación**, no entrega capacidad |
| `v4.3.0` | 74,41 % | 22 ítems | 0,00 | no: el instrumento mejora y la cifra **no se mueve** |
| `v4.3.1` | **70,38 %** | 25 ítems | **−4,03** | no: R38 **no cumple**, y por eso la versión es `.1` |

**Tres releases seguidos sin que la cifra suba** (`v4.2.1`, `v4.3.0`, `v4.3.1`) es exactamente la
condición que R90 añade para exigir el `.1` en lugar de estirar un `.0`.

## 2 · Qué compara R38 y qué no

R38 exige **+2,00** de capacidad contra el release donde la capacidad cambió. La única fila que
cumple esa condición es **`v4.1.0`** (+10,59 sobre `v4.0.3`, y +2,88 con su propio instrumento).

Pero `v4.1.0` mide con **21 ítems** y esta ronda con **25**. Restar 73,16 − 70,38 daría **−2,78** y
sería una cifra inventada: son dos varas distintas. R90 prohíbe exactamente eso.

**Lo que sí se puede restar** es la misma vara consigo misma. Y eso es lo que publica
[`examples/capacity-delta-v82.json`](../../examples/capacity-delta-v82.json):

| comparación | instrumento | capacidad | ¿comparable? |
| --- | --- | ---: | --- |
| `v4.3.0` → `v4.3.1` | el de `v4.3.0` (22 ítems) sobre el mismo sistema | 74,41 % → **70,38 %** | **sí**: mismo sistema, y el delta se declara como **de definición** |
| `v4.1.0` → `v4.3.1` | recalculado con los umbrales de `v4.1.0` | 64,74 % → **67,50 %** (`+2,76`) | sí, pero es la vara de `v4.1.0`, y **no** la de esta ronda |

La segunda fila es la que hizo cumplir R38 en `v4.2.1` y **no se puede reutilizar aquí**: se midió
sobre el sistema de la ronda 79, con la fórmula de 22 ítems. Reciclarla sería apuntarse un +2,76 que
esta ronda no ha vuelto a medir.

## 3 · El veredicto de esta ronda

**R38 no cumple.** El delta es **−4,03** contra el umbral de **+2,00**, y la versión emitida es
**`v4.3.1`**, no `v4.4.0`.

Y la bajada **se publica con su causa descompuesta**, porque una bajada sin causa es indistinguible
de un error:

| tramo | puntos | naturaleza |
| --- | ---: | --- |
| los cuatro ejes entran y aportan poco | +0,0547 | medición nueva sobre bancos ciegos |
| ítems a los que se les quita peso, a los precios de `v4.3.0` | −0,0951 | definición |
| **neto** | **−0,0404** | publicado como **−4,03** tras redondear la capacidad a dos decimales |

**Ninguno de los dos tramos es una mejora del sistema.** El primero mide lo que antes valía cero por
construcción; el segundo cambia cuánto pesa cada cosa. El sistema, medido con la vara de `v4.1.0`,
no ha empeorado — pero eso mismo ya se dijo en `v4.2.1` y **no se vuelve a usar como argumento aquí**.

## 4 · Cómo se comprueba

```bash
.venv/Scripts/python.exe scripts/compute-capacity.py            # 70,38 %
.venv/Scripts/python.exe scripts/check-rules.py --solo-r38-reformulada
.venv/Scripts/python.exe scripts/check-rules.py --solo-capacidad-4ejes
```

`--solo-r38-reformulada` **falla** si `examples/capacity-delta-v82.json` no declara `contra`,
`instrumento_cambio`, `delta`, `umbral` y `veredicto`; y falla si el veredicto es `no cumple` y la
versión emitida no termina en `.1`.

## 5 · Lo que este documento no hace

- **No recalcula el pasado.** Las cifras de `v4.0.3` a `v4.3.0` son las publicadas entonces; volver a
  pasarlas por la fórmula de hoy mezclaría dos preguntas.
- **No elige el release de comparación después de ver el número.** El release lo fija la regla
  (+2,00 de cambio de capacidad), y la regla se escribió en el ADR 0120 antes de medir.
- **No suaviza la lectura.** Tres releases sin subir, y el cuarto bajando 4,03. Eso es lo que hay.
