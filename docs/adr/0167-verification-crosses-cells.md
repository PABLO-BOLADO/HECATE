# ADR 0167 · R95 aplicada · La verificación declara cuántas células usó

- **Estado**: aceptado
- **Fecha**: 2026-11-09
- **Ronda**: 89
- **Reglas**: R95, R101, R93, R82, R106

## Contexto

R95 dice, desde la ronda 76: **la agregación compone, no elige**; exige ≥2 respuestas de células
distintas. R101 es su reformulación y no añadió nada.

**El problema es que R95 no se comprobaba.** `agregacion.py` tiene seis estrategias y **cinco de las
seis pueden devolver la respuesta de una sola célula**:

| estrategia | ¿cuántas células usa? |
| --- | --- |
| `seleccion` | **1** por construcción |
| `consenso_numerico` | n, pero si todas coinciden la respuesta es de una |
| `consenso_textual` | idem |
| `union_corroborada` | n |
| `fusion_conclusion` | n |
| `sintesis_por_tipo` | n |
| `composicion_por_pasos` | n, pero **falsada** (R14) |

**Una «agregación» que devuelve la respuesta de una célula es un router más listo**, no un tejido.
El corolario del §1 lo dice: no cuenta como intersticio.

## La decisión

**Todo artefacto de agregación declara, por tarea, cuántas células usó.** Y la tabla de cierre tiene
**dos columnas obligatorias**:

| columna | qué cuenta |
| --- | --- |
| `resueltas_totales` | tareas resueltas por el método, sea con una célula o con varias |
| **`resueltas_con_2_o_mas_celulas`** | tareas resueltas **con ≥2 células distintas**: las que cuentan para R95 |

**`resueltas_con_2_o_mas_celulas` puede ser menor que `resueltas_totales`, y si lo es, se publica la
diferencia.** Esa diferencia es la medida de cuánto del resultado es tejido y cuánto es router.

## El campo, en el artefacto

`examples/verificacion-v89.json`, una fila por tarea:

```json
{
  "tarea": "m01",
  "metodo": "verificacion_cruzada",
  "celulas_usadas": 3,
  "corroboraciones": 2,
  "contradicciones": 0,
  "verifica_interno": true,
  "nota": 0.81,
  "resuelta": true
}
```

**`celulas_usadas` es un entero, no una media.** Una media oculta el caso que importa: 20 tareas con
`celulas_usadas = 1` y 20 con `celulas_usadas = 3` tienen media 2 y **cero intersticio en la mitad de
las tareas**.

## Las tres condiciones obligatorias del verificador

1. **`contradicciones == 0`** — ninguna otra célula dice lo contrario en un paso.
2. **`corroboraciones >= 1`** — **al menos otra célula confirma un paso**. Sin esto es selección con
   un filtro, y se llama `seleccion_fallback`, no verificación.
3. **`verifica_interno(A)`** — rango, unidades, sustitución en la ecuación, coherencia con las
   premisas. **Sin leer `referencia` ni `keywords`**: eso sería un oráculo.

## Las tres cosas prohibidas, y su comprobación

| prohibido | por qué | cómo se comprueba |
| --- | --- | --- |
| leer `referencia` de la tarea | sería un oráculo y el resultado no se transferiría | `git grep -c "referencia" python/hecate/runtime/verificador*.py` → **0**, con test que lo fija |
| leer `keywords` de la tarea | idem | idem |
| llamar intersticio a la respuesta de una célula | viola R95 | el artefacto publica `celulas_usadas` **por tarea**; `celulas_usadas == 1` **no suma** |

## Consecuencias

- El método nuevo **puede perder** contra el consenso y aun así ser el correcto: si resuelve lo mismo
  con 3 células que el consenso con 1, el intersticio no se manifiesta y se publica.
- `docs/benchmarks/verificacion-v89.md` lleva las dos columnas en **todas** sus tablas de cierre.
- `check-rules.py --solo-verificacion-celulas` exige: el artefacto con el campo por tarea, el
  documento con las dos columnas, y que la suma de `celulas_usadas > 1` se publique aparte.
- **El eje de coherencia puede moverse por primera vez** (R93: `supervivientes / consultadas`): la
  verificación **descarta**, y hasta ahora ningún método descartaba nada.

## Lo que no cambia

- **R82 sigue vigente**: no se juzga si el tejido es superior —es un teorema—, se mide cuánto se
  manifiesta.
- **R106 sigue vigente**: solo la ablación valida composición. Las tres ablaciones de la fase 2
  (sin verificador, con una sola célula, permutando candidatas) son obligatorias, y **si quitar el
  verificador no degrada, el verificador no hace nada**.
