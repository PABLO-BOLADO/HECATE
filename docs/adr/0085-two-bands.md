# ADR 0085 · La banda 0,60 y la banda 0,70 son dos preguntas distintas

- **Estado:** aceptado, **vinculante**.
- **Fecha:** 2026-11-06
- **Cumple:** R63 del prompt 77.
- **Verificación:** `python scripts/check-rules.py --solo-bandas`.

## 1 · El hecho que obliga a este ADR

La ronda 76 midió la inteligencia colectiva con **dos umbrales** y obtuvo **dos respuestas
distintas, las dos correctas**:

| banda | tejido | mejor célula | `p` | veredicto |
| --- | --- | --- | --- | --- |
| **0,60** | **6 de 40** | 0 de 40 | **0,0156** | **confirmada** |
| **0,70** | 0 de 40 | 0 de 40 | — | **falsada** |

Publicar solo la primera sería elegir el umbral que conviene. Publicar solo la segunda sería tirar
un resultado significativo. **Las dos se publican, y con su significado.**

## 2 · Qué pregunta cada banda

- **Banda 0,60 — composición básica.** «El tejido resuelve tareas que la célula no alcanza el
  umbral mínimo». Mide si la **composición ocurre**: si juntar dos capacidades produce una respuesta
  aceptable donde cada célula por separado no llega.
- **Banda 0,70 — composición robusta.** «El tejido resuelve, con calidad alta, tareas que la célula
  no alcanza». Mide si la composición ocurre **y además** con la calidad que el banco de calidad
  exige para contar una tarea como resuelta.

**No son la misma pregunta con distinto listón.** En la 0,60 basta con superar a la célula; en la
0,70 hay que superar a la célula **y** a un umbral absoluto. Un tejido puede componer y no llegar.

## 3 · El criterio, y por qué no es negociable

| banda | qué se exige en cada ronda |
| --- | --- |
| **0,60** | **debe** confirmarse con `p < 0,05`. Si falla, la R59 se invierte y se publica el fallo |
| **0,70** | **debe intentarse mejorar** con un ADR que declare qué se cambia y qué se espera. **No se re-mide igual** (R14): se mide con causa declarada |

Y la cláusula que impide que la 0,70 sea una petición eterna: **tras dos rondas consecutivas en 0,
se renegocia** (R46) a un umbral nuevo o se declara **fuera de alcance con este pool**, y se
documenta el cuello.

**Estado de la cuenta:** la 76 fue la **primera** ronda con 0 de 40 en la banda 0,70. La 77 es la
segunda. Si la 77 no la mueve con causa declarada, **la 0,70 se renegocia en la 78**, no se vuelve a
pedir.

## 4 · Lo que este ADR prohíbe

| salida prohibida | por qué |
| --- | --- |
| «el tejido resuelve 6 de 40» sin decir en qué banda | la cifra sin banda no dice si compone o no compone con calidad |
| «la banda 0,70 está cerca» | 0 de 40 no está cerca de nada; es cero |
| mover el umbral de 0,70 a 0,65 **sin** ADR de renegociación | es bajar el listón para que pase (R46 lo exige con techo medido y causa) |
| re-medir la 0,70 con el mismo banco y la misma política | R14: re-medir para ver si sale distinto no es medir |

## 5 · Verificación

`python scripts/check-rules.py --solo-bandas` falla si `collective-intelligence-v77.md` no declara
**las dos bandas con su cifra y su interpretación**. Y `--solo-veredicto` sigue exigiendo que el
veredicto sea **sí** o **no**, sin términos medios.
