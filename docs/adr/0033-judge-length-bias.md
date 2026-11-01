# ADR 0033 · El juez que decide está construido sobre la señal que dice medir

- **Fecha:** 2026-11 (prompt 56)
- **Estado:** Aceptado
- **Sustituye a:** nada. **Cuantifica** lo que el ADR 0032 declaró sin medir.
- **Componentes afectados:** `crates/core/mesh-quality/src/quality.rs` (`MockEvaluator`),
  todo resultado de calidad y de enrutado publicado hasta la v3.7.0.

## Contexto

El ADR 0032 concluyó que el cuello de botella raíz del organismo era el juez de calidad, y que
mientras el juez estuviera sesgado, cualquier cifra de enrutado sería una medida del juez y no del
router. No lo cuantificó porque en ese momento no había forma.

Lo que sí estaba escrito, en el docstring del propio juez, es que sus pesos `0,55/0,45` **no
estaban medidos contra nada**.

## Decisión que se toma

Se mide el sesgo, se publica el número y se fija en un test de caracterización. **No se cambia el
juez en este ADR.** Cambiarlo sin un juez sustituto listo dejaría el camino de la petición sin
puntuador, y el repositorio prefiere un juez malo declarado a un hueco.

## La medición

Sobre las 140 tareas del banco, con la referencia que el propio banco declara:

| Experimento | Resultado |
| --- | --- |
| Un «loro» que repite el enunciado frente a la respuesta correcta | **Gana en 140 de 140** (100 %) |
| Margen medio a favor del loro | **0,9547** sobre 1,0 |
| Rellenar la referencia correcta con paja | Sube la nota en **140 de 140**; subida media **0,5191** |
| `Pearson(longitud, nota)` sobre 560 respuestas | **0,9527** |
| `R²` | **0,9076** |

Detalle en `docs/benchmarks/judge-length-bias.md`.

## Consecuencias

### 1. Los resultados de enrutado anteriores llevan asterisco

El margen del router sobre la constante (**+0,1240**, IC pareado `[+0,0496, +0,1504]`, p = 0,0001)
se midió con este juez. **No queda retirado** —el cálculo es correcto— pero deja de poder citarse
como prueba de que el enrutado entiende la calidad. Prueba que ordena mejor según una vara que
premia la longitud.

### 2. Explica un resultado que no tenía explicación

La longitud como política rinde 0,5781 (−11,0 % frente a la constante) y la confianza 0,5521
(−6,0 %), ambas peores que no hacer nada. Con un juez que es 90,8 % longitud, ninguna política
basada en contenido puede ganar: el juez no tiene señal con la que distinguirla. El ADR 0031
atribuyó ese fracaso al «límite del juez»; ahora tiene número.

### 3. El test de caracterización es la puerta

`el_loro_que_repite_el_enunciado_gana_a_la_referencia` fija `gana_loro == 140`. Es deliberado que
un test fije un defecto: cuando el juez se arregle, el test fallará y obligará a revisar este ADR.

## Lo que este ADR no decide

- **Qué juez lo sustituye.** Un juez por embeddings, graduado o multicriterio son candidatos; la
  elección exige medirlos con el mismo banco y **este mismo adversario**, y eso no está hecho.
- **Si el +0,1240 sobrevive.** Solo se sabrá remidiendo con el juez nuevo.
- **Si el banco es suficiente.** 140 tareas con referencia corta pueden favorecer a un juez
  orientado a longitud; con un juez nuevo habrá que comprobar que no es el banco el que sesga.

## Por qué se acepta sin arreglar

Porque un defecto medido y publicado es accionable, y un defecto intuido no lo es. La fase B
empieza aquí, con el número escrito, no con la sospecha.
