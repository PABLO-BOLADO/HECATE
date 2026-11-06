# ADR 0088 · La banda 0,70 se ataca la causa, no la repetición

- **Estado:** aceptado, **vinculante**.
- **Fecha:** 2026-11-06
- **Cumple:** R66 del prompt 77.
- **Verificación:** `python scripts/check-rules.py --solo-banda070-causa`.

## 1 · El problema que este ADR resuelve

La ronda 76 midió **0 de 40 en la banda 0,70** y lo publicó. Eso fue correcto: **R14 prohíbe
re-medir una hipótesis falsada** para ver si esta vez sale distinto. Pero fue **insuficiente**: no
dijo **por qué**.

> Publicar un cero sin la causa es honesto y no es ciencia. La ronda 77 tiene que **declarar la
> hipótesis de causa y probarla**.

## 2 · Las tres hipótesis, excluyentes y medibles

| # | hipótesis de causa | predicción medible | coste |
| --- | --- | --- | --- |
| **H1** | **el banco no es componible a 0,70** | con 5 tareas verificadas a mano como componibles a 0,70, el tejido resuelve ≥ 2 | **S** (2–4 h) |
| **H2** | **el pool no alcanza 0,70** | ninguna célula llega a 0,60 sola en esas 5 tareas → no se puede componer lo que no existe | **S** (1–2 h, ya medido en parte) |
| **H3** | **la coordinación no compone a 0,70** | el pool sí llega, el tejido sube de 0,60 a 0,65 pero no a 0,70 → techo de coordinación | **M** (4–8 h) |

**Se ejecuta la más barata primero** (H1), y el orden no es una preferencia: si el banco no contiene
tareas componibles a 0,70, medir el pool o la coordinación sobre ese banco **no puede dar
información**. Es el orden que dicta la lógica, no el que resulta cómodo.

## 3 · El procedimiento, con su criterio de parada

1. **Escribir las tres hipótesis con umbral** —hecho en §2, **antes** de medir.
2. **Ejecutar H1.** Si el tejido resuelve **≥ 2 de 5** a 0,70 → **la banda 0,70 no es cero
   estructural**: la causa era el banco, y se documenta.
3. **Si H1 falla, ejecutar H2.** Si ninguna célula llega a 0,60 sola en las 5 tareas → **el pool es
   el cuello** y se declara: no se puede componer lo que no existe.
4. **Si H2 no explica, ejecutar H3.** Si el pool alcanza y el tejido no compone, se revisa la
   política de composición (consenso, votación, delegación) y se mide el techo.
5. **Al final, una de dos:** la causa **identificada con cifra**, o `propuesta_con_ADR` con **lo que
   falta por probar**. No hay tercera salida.

## 4 · Qué significa cada desenlace

| desenlace | qué se publica | qué implica |
| --- | --- | --- |
| **H1 cierta** | «el banco no contenía tareas componibles a 0,70» | el cero de la 76 era del instrumento; se corrige el banco y se re-mide **con causa** |
| **H2 cierta** | «con 6 células de este tamaño no hay material para 0,70» | la 0,70 exige **más pool**, es decir hardware o modelos mayores: se documenta y se renegocia (R46) |
| **H3 cierta** | «la composición funciona hasta 0,65» | hay un **techo de coordinación** medido; se publica con la cifra y se renegocia el umbral a ese techo |
| **ninguna** | `propuesta_con_ADR` con los 5 campos | se declara lo que falta por probar y el ticket que lo haría |

**Ninguno de los cuatro es un fracaso.** Los tres primeros identifican un cuello; el cuarto dice con
precisión qué no se sabe. Lo que sí es un fracaso es volver a medir lo mismo y llamarlo ronda.

## 5 · Por qué esto no viola la R14

**R14 prohíbe re-medir una hipótesis falsada sin reabrir el ADR.** Este ADR **la reabre** y declara
qué cambia: la banda 0,70 se mide **con una causa declarada y un banco distinto** (5 tareas
verificadas a mano como componibles). Eso no es «ver si esta vez sale distinto»: es una formulación
distinta de la pregunta, exactamente como la ronda 76 hizo al pasar del banco de 140 al banco
compuesto.

**La diferencia es comprobable:** si la nueva medición usara el mismo banco y la misma política,
sería re-medir. No lo hace.

## 6 · Verificación

`python scripts/check-rules.py --solo-banda070-causa` falla si
`docs/benchmarks/banda-070-causa-v77.md` no contiene las **tres hipótesis** con su umbral y el
**resultado** de cada una.
