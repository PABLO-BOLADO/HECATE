# ADR 0184 · La verbosidad es una palanca, y se mide con la nota al lado (R143)

- **Fecha:** 2026-11-10
- **Estado:** Aceptado
- **Ronda:** 91
- **Reglas:** R143 (nueva), R106, R115, R42
- **Relacionado:** [0167](0167-verification-crosses-cells.md), [0183](0183-instrument-matches-product.md)

## Contexto

Cinco rondas han atacado el plano de control: el router (rondas 62–78), la agregación (83–85), la
verificación cruzada (89), el pool de 2 (90). Ninguna ha atacado que **una célula escriba 91 tokens
para responder `79`**, cuando el producto emite 20 y en 1 430 ms caben 10.

La ronda 90 midió la razón por la que nadie lo había atacado, y la midió **como si fuera un veredicto**:

| política | tokens/tarea | nota | calidad | tokens | neto |
| --- | ---: | ---: | ---: | ---: | ---: |
| hoy (`qwen2.5-3b` constante) | **20,21** | 0,5265 | — | — | — |
| pool de 2, entregar la ganadora | 37,62 | **0,6454** | +0,475 | **−1,031** | **−0,555** |

**Comprar calidad con tokens sale negativo.** Y el pool de 2 quedó falsado por eso (R14). Pero ese
número se calculó **en la dirección de gastar más**, y nadie ha medido la dirección de gastar menos.
El neto negativo del pool **no dice nada** sobre si acortar es rentable o no: son dos preguntas
distintas y sólo una se midió.

## La decisión

> **Toda intervención sobre los tokens de salida publica cuatro cifras juntas —`tokens_antes`,
> `tokens_despues`, `nota_antes`, `nota_despues`— y su neto en puntos. Sin la nota, no vale.**

### Las cuatro condiciones

1. **Las cuatro cifras, en el mismo artefacto.** `tokens_antes`, `tokens_despues`, `nota_antes`,
   `nota_despues`. Acortar perdiendo acierto no es una mejora y no puede presentarse como tal.
2. **El control es una ablación (R106)**, no una comparación entre rondas: la variante larga contra la
   corta **sobre las mismas tareas**, en el **mismo** proceso, con **la misma** semilla. Y una tercera
   variante —el formato corto **con** la instrucción de razonar— para separar «corto» de «sin pensar».
   Sin la tercera, un resultado plano no distingue *«acortar no sirve»* de *«acortar apaga el
   razonamiento y lo que ganamos en tokens lo perdemos en nota»*, que son dos conclusiones opuestas.
3. **El neto se publica como puntos**, no como adjetivos:

   ```
   Δpuntos = Δestado_latencia × 0,06 × 100
           + Δestado_tokens   × 0,03 × 100
           + Δnota            × peso_del_ítem_de_calidad × 100
   ```

4. **Si el neto es negativo, se publica el negativo y no se adopta.** Un trade que se decide con la
   cifra delante es una decisión; uno que se decide con la cifra del lado bueno es una preferencia.

### Por qué el neto tiene tres sumandos y no dos

Porque la latencia y los tokens **no son el mismo concepto aunque compartan la causa**.
`latencia_p50` mide el tiempo de una petición; `tokens_por_tarea` mide el gasto. Acortar mueve los dos,
y cada uno tiene su peso (0,06 y 0,03). Sumar sólo uno de los dos —lo que haría un documento apresurado—
infravalora la palanca **a la mitad**.

## Lo que este ADR **no** hace

- **No afirma que acortar funcione.** Es la hipótesis de la ronda (P1/P2) y puede falsarse.
- **No re-mide el pool de 2.** Está falsado y R14 lo protege. Esto es otra pregunta: la dirección de
  **gastar menos**, no la de gastar más.
- **No adopta un formato antes de medirlo.** El formato corto se diseña (T26), se mide (T27–T31) y se
  decide (T43).

## Consecuencias

- **`examples/verbosidad-v91.json`** con las tres variantes y las cuatro cifras.
- **`check-rules.py --solo-verbosidad-con-nota`** (paso 122): falla si falta alguna de las cuatro o si
  el neto no está calculado con los tres sumandos. Se prueba a la inversa con un artefacto sin
  `nota_despues`.
- **La fase 3 no puede adoptar nada sin la ablación de T33.** Si el neto sale negativo, se publica y el
  formato largo se queda, con el número al lado.

## Verificación

```bash
.venv/Scripts/python.exe -c "import json;d=json.load(open('examples/verbosidad-v91.json'));print({k:d[k] for k in ('tokens_antes','tokens_despues','nota_antes','nota_despues','puntos_netos')})"
.venv/Scripts/python.exe scripts/check-rules.py --solo-verbosidad-con-nota
```
