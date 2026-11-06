# Inteligencia colectiva v78: el efecto no se reproduce, y esta vez se sabe por qué no

- **Fecha:** 2026-11-06
- **Regla:** R68 · [ADR 0091](../../adr/0091-objective-v3.md) · [ADR 0093](../../adr/0093-independent-validation-bank.md)
- **Reproducir:** `bash scripts/measure-round78.sh` y `python scripts/compose-ab.py`
- **Artefactos:** [`collective-intelligence-v78.json`](../../../examples/collective-intelligence-v78.json),
  [`-val.json`](../../../examples/collective-intelligence-v78-val.json),
  [`-p1.json`](../../../examples/collective-intelligence-v78-p1.json)

## 0 · El título es la conclusión, y está en negrita

**El efecto de la ronda 77 no se reproduce. Otra vez. Y esta vez con una tercera medición
independiente que lo confirma.**

| banco | formulación | tareas | tejido | mejor célula | `p` | control máx |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| ampliado 77 | P1 | 61 | **7** | 0 | 0,0078 | 3 |
| validación 77 | P1 | 49 | **1** | 0 | **0,5000** | **1** (empata) |
| ampliado 78 | P1 | 61 | **7** | 0 | 0,0078 | 3 |
| **validación 78** | **P1** | 49 | **1** | 0 | **0,5000** | **1** (empata) |
| ampliado 78 | P2 | 76 | **11** | 0 | 0,00049 | 3 |
| **validación 78** | **P2** | 68 | **0** | 0 | **1,0000** | **0** |

**Las tres filas de validación dicen lo mismo: cero o uno.** Y las dos de P1 en validación son
**idénticas** a las de la ronda 77 —misma cifra, mismo `p`, mismo control— porque el banco está
congelado y la única diferencia es la formulación.

## 1 · La predicción de la ronda 77, cumplida al pie de la letra

El [ADR 0093](../../adr/0093-independent-validation-bank.md) se escribió con esta frase: *un banco
construido buscando un efecto lo encuentra con más facilidad de la que luego tiene.* La ronda 78 le
añade una segunda formulación (**P2**) que **sube el efecto en el banco ampliado**: 7 → 11, con
`p` de 0,0078 a **0,00049**.

**Y en el banco independiente, P2 da CERO de 68.** No uno: **cero**. Con `p = 1,0000` y un control
negativo que también da 0.

**Subir el efecto en el banco donde se busca y perderlo entero en el banco donde se comprueba es la
definición operativa de sobreajuste al banco.** Y aquí está medido dos veces, con dos formulaciones y
tres bancos.

## 2 · El motivo, medido: P2 cambia el denominador

En la comparación pareada (mismas 61 tareas):

| | P1 | P2 pareado |
| --- | ---: | ---: |
| `score` | **0,4590** | 0,4061 |
| resueltas ≥ 0,60 | **7** | **6** |
| cobertura ≥ 0,70 | **1** | 0 |

**P2 es peor sobre las mismas tareas.** Las 11 que resuelve en su banco de 76 incluyen tareas que P1
no tiene, no tareas que P1 falla. **La mejora era el banco creciendo, no la fórmula componiendo
mejor.**

Esto es el hallazgo metodológico de la ronda y vale más que el resultado: **un número que sube al
cambiar de banco no es un número que sube.**

## 3 · La doble naturaleza, por dimensión (R62)

Cada dimensión declara lo que aporta el **intersticio** —la unión de células distintas— y lo que
aporta la **suma** —la misma célula en los dos pasos—. Sobre el banco ampliado con P1:

| dimensión | intersticio (tejido) | suma (multipotencial) | delta | quién gana |
| --- | ---: | ---: | ---: | --- |
| techo de tarea (`score` medio) | **0,4590** | 0,4190 | **+0,0400** | **intersticio** |
| cobertura (≥ 0,60) | **7 de 61** | 0 de 61 | **+7** | **intersticio** |
| banda dura (≥ 0,70) | **1 de 61** | 0 de 61 | **+1** | **intersticio** |
| `p` de la prueba de signos | **0,0078** | — | — | **intersticio** |
| resueltas sobre las mismas tareas (P2) | 6 | — | — | intersticio |

**El intersticio gana en las cinco dimensiones del banco ampliado.** Y en el banco independiente:

| dimensión | intersticio | suma | delta | quién gana |
| --- | ---: | ---: | ---: | --- |
| `score` medio | **0,3909** | 0,3923 | **−0,0014** | **suma** |
| cobertura (≥ 0,60) | **1 de 49** | 0 de 49 | **+1** | intersticio |
| banda dura (≥ 0,70) | 0 de 49 | 0 de 49 | **0** | empate |
| `p` | **0,5000** | — | — | **no concluyente** |

**En el banco independiente el intersticio pierde el `score` por 0,0014 y empata en la banda dura.**
Esa es la fragilidad, y va en el título del documento, en el abstract del paper y en la cifra que se
publica.

## 4 · Las dos bandas, con su recuento (R63)

| banda | banco ampliado | banco independiente | lectura |
| --- | ---: | ---: | --- |
| **0,60** (composición básica) | **7 de 61** · P2: 11 de 76 · P2 pareado: 6 de 61 | **1 de 49** · P2: **0 de 68** | **no se reproduce** |
| **0,70** (composición robusta) | **1 de 61** · máximo 0,7493 | **0 de 49** | **no se reproduce** |

**Las dos bandas fallan en el banco independiente, y las dos se publican.** Publicar solo la 0,60 del
banco ampliado sería elegir el banco que conviene; publicar solo la 0,70 sería elegir el umbral que
conviene. Las cuatro cifras están arriba.

## 5 · El control negativo, sin adornos

| banco | barajados | medio | máximo | real |
| --- | ---: | ---: | ---: | ---: |
| ampliado P1 | 20 | 0,80 | 3 | **7** |
| validación P1 | 20 | — | **1** | **1** |
| ampliado P2 | 20 | 1,25 | 3 | **11** |
| validación P2 | 20 | — | **0** | **0** |

**En los dos bancos de validación el barajado alcanza el valor real** —1 contra 1, y 0 contra 0—.
Cuando barajar las respuestas produce el mismo número que la política real, lo que se está midiendo
es **la forma del banco**, no la composición. Es la tercera condición de [ADR 0091](../../adr/0091-objective-v3.md)
y **falla**.

## 6 · Lo que esto obliga a cambiar en la fórmula

[R67](../../adr/0092-capacity-includes-composite.md) ya lo tenía previsto: si el efecto se confirma en
un banco y no en otro, **el valor del ítem se pondera por la fracción de bancos que confirman**.

| | valor |
| --- | ---: |
| `n_tejido / total` en el ampliado | 7 / 61 = **0,1148** |
| bancos que confirman (`p < 0,05`) | **1 de 2** |
| **valor del ítem `tareas_compuestas_resueltas` (peso 0,04)** | **0,0574** |

**El banco compuesto aporta 0,0023 puntos de capacidad de 0,04 posibles.** Es decir: todo el trabajo
de las rondas 77 y 78 en este frente vale **2,3 milésimas** en la barra que mide el producto.

**Y es lo correcto.** La ciencia dice que el efecto aparece en un banco y no en otro; una fórmula que
lo puntuara a tope estaría premiando un resultado que no se sostiene. La bajada de la capacidad
**no es un castigo a la ronda: es la ronda medida.**

## 7 · El veredicto, en las palabras de R59

> **¿Es HECATE un organismo cuya inteligencia colectiva supera a su mejor célula?**
>
> **No demostrado.** El efecto aparece en el banco ampliado (`7 de 61`, `p = 0,0078`), **no aparece
> en el banco independiente** (`1 de 49`, `p = 0,50`), y el control barajado **empata** con el valor
> real en el banco de validación. La formulación alternativa (P2) **empeora** sobre las mismas tareas
> y **desaparece** en validación.

**No es un «no» definitivo:** el efecto es positivo en el banco ampliado de forma consistente en dos
rondas y su `p` mejora. Es un **«no demostrado»**, que es el estado honesto de una hipótesis que
aparece donde se busca y no donde se comprueba.

## 8 · Qué haría falta para un «sí»

1. **Un banco independiente donde el efecto aparezca.** Hoy hay tres mediciones independientes y las
   tres dan cero o uno.
2. **Un control barajado que no empate** con el valor real en el banco de validación.
3. **Una palanca que mueva el `score` del tejido sin mover el banco.** P1 y P2 mueven una u otra cosa,
   nunca las dos a la vez.

Ninguna de las tres está conseguida, y **no se simula**.

## 9 · Lo que este informe NO dice

- **No dice que la ronda 77 estuviera mal.** Su cifra era correcta y su banco de validación también;
  lo que faltaba era la segunda formulación que aquí se prueba.
- **No dice que el tejido no sirva.** Dice que su ventaja no se ha demostrado reproducible.
- **No dice que el banco independiente sea el bueno y el ampliado el malo.** Los dos son bancos
  válidos; **el resultado es la discrepancia**, y publicar solo uno sería el fraude que este
  repositorio persigue.
