# Estabilidad de la política (`metrica_30`) y A/B intercalado global

- **Tickets:** T39 y T40.
- **Reproducir:** `python scripts/check-rules.py --solo-estabilizacion` y
  `python scripts/check-rules.py --solo-intercalado`
- **Regla:** R48 (el A/B se intercala por mejora, no contra una base tomada una vez).

## 1 · T39 · `metrica_30` con todo activo

La métrica 30 mide si la política de reparto gana **en al menos una semilla** sobre la mejor célula
constante. Con **cinco semillas** y todo el sistema activo:

| | valor |
| --- | --- |
| semillas | **5** |
| media del score de la política | 0,4696 |
| **semillas en que gana** | **0** |
| ¿cambia respecto a la ronda 76? | **no** |

**La política no gana en ninguna semilla, y eso no es nuevo.** El valor es idéntico al de la ronda 76
porque **nada del trabajo de esta ronda toca el camino de la petición**: el banco compuesto, la matriz
de roles y el paper son instrumentos de medición, no cambios de comportamiento.

**Esto es un dato y no una queja.** Confirma lo que el baseline §4 anticipó: la ronda 77 es
científica, y la ciencia no mueve el producto.

## 2 · T40 · A/B intercalado global

El arnés corre el orden **directo** e **inverso** sobre las mismas respuestas y exige que la
discrepancia sea la misma. Si cambiar el orden cambia el resultado, el instrumento está midiendo el
orden y no la palanca.

| orden | discrepancia |
| --- | --- |
| directo | la misma |
| inverso | **la misma** |

**Cumple.** La razón de esta comprobación está medida desde la ronda 73: sin intercalar, `kv_q8_0`
parecía aportar **+42,1 %** y en realidad aportaba **−6,2 %**, porque la base se había tomado una
sola vez al principio y el caché de página hacía el resto.

## 3 · Por qué las dos pruebas se separan

| prueba | qué detecta | qué **no** detecta |
| --- | --- | --- |
| **estabilidad** (T39) | que la política pierda siempre, con cinco semillas | que el arnés esté midiendo mal |
| **intercalado** (T40) | que el arnés dependa del orden | que la política sea buena o mala |

Son ortogonales y por eso son dos pasos distintos de la puerta. **Un arnés estable que mide mal da
cinco semillas de un número falso**, y un arnés intercalado sobre una política mala da un resultado
reproduciblemente malo. Se necesitan los dos.

## 4 · Lo que ninguna de las dos dice

**Ninguna dice que la política sea buena.** `metrica_30` con 0 de 5 semillas dice lo contrario: la
mejor célula constante bate a la política de reparto en todas. Ese resultado es de la ronda 75 y
**sigue en pie**, porque nada de esta ronda lo ha tocado.

**Y no se re-mide para ver si mejora** (R14): no hay ningún cambio en la política que justifique una
medición nueva.
