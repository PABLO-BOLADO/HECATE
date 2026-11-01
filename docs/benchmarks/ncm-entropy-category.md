# El modelo de entropía por categoría: +0,65 %, muy lejos del 10 %

> Ticket 5 del prompt 59. Hipótesis **falsada**. Sobre los 16 documentos de
> `examples/ncm-test-manifest.txt`, re-anclar la distribución de la NCM con las frecuencias de la
> categoría del documento mejora **0,65 %** en el mejor λ, no el 10 % que pedía el ticket.

## La tabla que el ticket pedía

`bits/byte` por categoría y por λ. Modelo único = λ 0.

| Categoría | Docs | Bytes | Masa de `train` | λ=0,00 | λ=0,02 | λ=0,05 | λ=0,10 | λ=0,20 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| decision | 4 | 39 125 | 159 011 | 2,719 | 2,710 | 2,706 | **2,705** | 2,714 |
| medicion | 8 | 59 845 | 283 469 | 2,712 | 2,702 | 2,695 | **2,693** | 2,702 |
| operacion | 3 | 17 560 | 78 945 | 2,879 | 2,863 | 2,854 | **2,850** | 2,855 |
| prosa | 1 | 7 132 | 85 356 | 2,593 | 2,588 | **2,587** | 2,589 | 2,607 |
| **TOTAL** | **16** | **123 662** | — | **2,717** | 2,721 | 2,715 | **2,713** | 2,722 |

| λ | Bytes | bits/byte | Δ frente al modelo único |
| ---: | ---: | ---: | ---: |
| 0,00 | 42 217 | 2,717 | — |
| 0,02 | 42 057 | 2,721 | +0,38 % |
| 0,05 | 41 966 | 2,715 | +0,59 % |
| **0,10** | **41 941** | **2,713** | **+0,65 %** |
| 0,20 | 42 079 | 2,722 | +0,33 % |

## El veredicto

**La hipótesis no se cumple.** La mejora máxima es **0,65 %**, dieciséis veces menor que el umbral
del 10 %.

Y hay algo peor que el tamaño de la mejora: **la curva tiene forma de joroba con el máximo en
λ = 0,10**. Eso significa que el prior por categoría aporta algo hasta un punto y a partir de ahí
**estorba**. Si la categoría fuera una señal real, la curva sería monótona hasta λ = 1 y el máximo
estaría en el extremo. Una joroba con máximo en 0,10 dice que la categoría aporta un 0,65 % de
información y el resto es ruido que diluye la señal del modelo.

## Por qué falla, y no es un fallo de implementación

La mezcla es correcta y está probada: identidad exacta en λ = 0, normalización, ningún símbolo a
cero, y `test` no entra en la estimación (hay tres tests para eso). El resultado es lo que cabe
esperar de los datos:

1. **La masa de `train` por categoría es enorme comparada con el test** (159 000 subpalabras para 4
   documentos de test). La distribución de la categoría está bien estimada — no es un problema de
   pocas muestras.
2. **Pero el modelo ya sabe lo que la categoría sabe.** El transformer se entrenó con estos mismos
   documentos. La frecuencia de subpalabras de «documentación técnica en castellano» ya está en sus
   pesos; repetírsela como prior sólo añade una constante que compite con el contexto.
3. **La categoría es una etiqueta de 4 valores para 16 documentos.** «decisión» agrupa un ADR, dos
   auditorías y un ADR más. Comparten registro, pero no tanto como para que su frecuencia de
   subpalabras añada algo sobre lo que el modelo ya captura del contexto.

## Lo que este resultado **no** dice

- **No dice que condicionar por categoría sea inútil en general.** Dice que **con este modelo ya
   entrenado sobre este corpus** no aporta. Un modelo entrenado con el corpus mezclado pero sin
  suficiente capacidad para representar los cuatro registros sí podría beneficiarse.
- **No dice que una categoría más fina no ayude.** Con 16 documentos de test y 4 categorías, el
  granular máximo está agotado; subdividir dejaría categorías de un documento, que es memorizar el
  test con otro nombre.
- **No invalida el modelo único.** Los 2,717 bits/byte del ticket 9 siguen siendo la cifra vigente y
  el prior por categoría no la mejora de forma que merezca el coste.

## La decisión

**Se queda el modelo único.** El código de `EntropyCoderCategory` se conserva en
`python/hecate/ncm_entropy/category.py` con sus 12 tests porque el resultado negativo es parte del
resultado: la siguiente persona que tenga la misma idea encontrará aquí que ya se midió y que dio
0,65 %.

## Reproducir

```bash
python scripts/measure-ncm-entropy-category.py --json examples/ncm-entropy-category.json
.venv/Scripts/python.exe -m pytest tests/python/test_ncm_category.py
```

El script tarda unos minutos: la codificación aritmética en Python puro es lenta y se ejecuta cinco
veces por documento (una por λ).
