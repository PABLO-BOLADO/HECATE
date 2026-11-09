# ADR 0170 · La verificación cruzada existe, compone, y no mejora la resolución — todavía

- **Estado**: aceptado
- **Fecha**: 2026-11-09
- **Ronda**: 89
- **Reglas**: R95, R106, R75, R82, R14, R123, R126

## Contexto

La ronda 89 implementó la **quinta capacidad del intersticio**, la única que no existía: **corrección
mutua**. Las otras cuatro se habían implementado como votación, y votar **destruye** la respuesta
buena: la ronda 88 midió consenso de dos células en **0,5973** donde la mejor célula sola da **0,7446**,
un coste de **0,1473** (ADR 0166).

El método nuevo **no promedia**: descarta la candidata que las demás corrigen, y solo la acepta si otra
célula la confirma.

## Lo que se midió

Sobre **respuestas reales** de `examples/emergence-raw.json` (100 tareas × 3 células). **Cero
generaciones nuevas.**

| política | resueltas | células que sostienen |
| --- | ---: | --- |
| `seleccion` | **37** | 1 |
| `consenso_numerico` | 35 | n |
| **`verificacion_cruzada`** | **37** | 1 en 97 tareas, 3 en 3 |

| ablación | resueltas | degradación |
| --- | ---: | ---: |
| **`sin_verificador`** | **37** | **0** |
| `una_sola_celula` | 35 | +2 (mide el pool) |
| `permutando` (control) | 37 | 0 |

**`resueltas_totales` 37 · `resueltas_con_2_o_mas_celulas` 3 · diferencia 34.**

## La decisión

**Se adopta el mecanismo y no se adopta el método como palanca.**

Es una decisión en dos partes porque las dos cosas son distintas y confundirlas es lo que la ronda 88
hizo mal:

1. **El mecanismo entra en el código** y queda bajo control. Es la única estrategia del proyecto que
   **descarta**, y su control de oráculo (0 lecturas de la referencia) y su control de R95
   (`celulas_usadas == 1` nunca compone) están probados a la inversa.
2. **No se declara que mejore la resolución**, porque **la ablación que decide dice que no**: quitar el
   verificador deja 37 donde había 37. R106 es explícito —«si quitar el verificador no degrada, el
   verificador no hace nada»— y R75 no admite un cuarto veredicto. **Veredicto publicado: `fragil`.**

## Por qué el resultado negativo es el correcto y no un fallo de la implementación

Tres comprobaciones, en orden de fuerza:

1. **Donde hay material, funciona.** Las **3** tareas en que compone son las **3** correctas: **cero
   falsos positivos**. Un verificador laxo habría aceptado más y acertado menos.
2. **El límite está medido, no supuesto.** En **97 de 100** tareas, `celulas_contrastadas == 1`: **no
   hay una segunda célula que afirme un valor comparable**. Las respuestas son de texto libre. No se
   puede verificar lo que no está dicho.
3. **El límite es del pool, no del método.** El pool es de tres modelos de 0,5B y 360M. Su techo de
   acuerdo es bajo, y la fase 3 de esta misma ronda mide cuál arrastra.

**El error habría sido el contrario:** publicar «la verificación mejora» apoyándose en la ablación de
una sola célula (37 → 35). Esa fila mide el **pool** —el todo contiene a su mejor parte, que es la
mitad de «suma» del teorema— y atribuirla al intersticio sería cobrar dos veces la misma cosa.

## Las predicciones, contrastadas

| # | predicción | medido | veredicto |
| --- | --- | --- | --- |
| **P1** | verificación ≥ consenso + 0,05 en matemáticas | **18 vs 18 → Δ 0** (< +0,02) | **falsada** |
| **P2** | versatilidad 0,0000 → 0,5000 | **0,2 = 1 de 5** | **no cumplida** |
| **P3** | `tareas_compuestas_resueltas` ≥ 0,10 | fase 4 | pendiente |

**P1 falsada con Δ 0.** El método no empeora: **no mejora**. Es una diferencia real respecto de la
ronda 88, donde se concluyó «el cuello no está en cómo se agrega» **contra la tabla de al lado**. Ahora
la tabla dice: **verificar tampoco basta con este pool**.

## Consecuencias

- `docs/operations/verificador-protocolo-v89.md` fija las tres condiciones, el alcance por categoría y
  las tres cosas prohibidas.
- `examples/verificacion-v89.json` publica `celulas_usadas` **entero** y `celulas_contrastadas` **en
  columna aparte**. Ninguna media: una media oculta las 97 tareas sin contraste.
- **El eje de coherencia no vuelve a la fórmula.** La verificación descarta, pero la coherencia medida
  cambia de denominador (tareas del banco en vez de células consultadas) y **dos coberturas con
  denominadores distintos no son la misma cifra** (R123). Sigue retirada por R121.
- **La ronda 90 hereda una pregunta concreta y medible:** un pool donde dos células afirmen el mismo
  tipo de resultado. Eso es fase 3, y **no se compra hardware** para conseguirlo (R41).

## Lo que no cambia

- **R82 sigue vigente**: la superioridad es un teorema. Se mide **cuánto se manifiesta**, y hoy se
  manifiesta en 3 de 100 tareas.
- **R38 sigue en +2,00.** Nada de este ADR mueve un umbral, ni hacia arriba ni hacia abajo.
- **El método no se retira.** Un mecanismo probado que hoy no mueve la cifra se conserva y se declara;
  lo que se retira es la **afirmación** de que mejora, no el código.
- **No se re-mide la composición por pasos** (falsada dos veces, R14, R112). Esto es otra capacidad.
