# Re-medición de los cuatro ejes con el juez corregido (R118)

> Artefacto: [`ejes-ciegos-v87.json`](../../examples/ejes-ciegos-v87.json) y
> [`control-negativo-v87.json`](../../examples/control-negativo-v87.json). El `v82` **no se toca**:
> es la fuente de la cifra publicada de `v4.3.4`.

## Los parámetros congelados

| parámetro | valor | por qué |
| --- | --- | --- |
| `seed` | **82** | el mismo banco, las mismas réplicas |
| `UMBRAL_RESUELTA` | **0,70** | cambiarlo cambia qué cuenta como resuelta |
| `CONSULTADAS` | **3** | la coordinación del tejido se midió consultando 3 |
| bancos | `ciego-1-v82.json` (80 tareas) y `ciego-2-v82.json` (60) | sellados en la ronda 82 |

Cambiar cualquiera de los cuatro convertiría la re-medición en una medición nueva, y entonces no se
podría restar.

## Los cuatro ejes, antes y después

| eje | `v82` (juez anterior) | `v87` (juez corregido) | Δ |
| --- | ---: | ---: | ---: |
| `capacidad_solo_tejido` | 0,444444 (4/9) | **0,375000 (3/8)** | **−0,069444** |
| `cobertura_coste` | 0,441031 | 0,441031 (no se re-mide, ver abajo) | 0 |
| `coherencia` | 0,375000 | **0,375000** | 0 |
| `versatilidad` | 0,000000 | **0,000000** | 0 |

**Un solo eje se movió, y bajó.** El juez corregido es más estricto: una tarea discordante más que
resolvía el tejido con el criterio viejo deja de resolverse con el criterio nuevo.

## Por qué `cobertura_coste` no se re-mide

`eje-cobertura-v86.json` es el único artefacto que lleva el **recableado del numerador a
`sintesis_por_tipo`** (R113, [ADR 0140](../adr/0140-projection-verified.md)). El artefacto genérico
que produciría `build-ejes-v82.py --salida=v87` para ese eje usa
`min(1, resueltas/1000 tok del tejido / del router)` sobre `seleccion`, que es justo lo que R113
sustituyó.

Recablearlo a `v87` **desharía R113 en silencio** y la cifra de cobertura subiría por haber empeorado
la medición. Ese artefacto ya se midió con el juez corregido: `build-eje-cobertura-v86.py` instancia
`TaskJudge()` y se ejecutó **después** del arreglo de la ronda 86.

Es la única excepción y está escrita en el código, junto a la línea que la aplica, para que nadie la
lea como un olvido.

## Los cuatro controles negativos, con el juez corregido

| eje | señal real | con el supuesto barajado | caída | desenlace de R75 |
| --- | ---: | ---: | ---: | --- |
| `capacidad` | 0,3750 | 0,0000 | **+0,3750** | `efecto real` |
| `cobertura_coste` | 0,4107 | 0,0000 | **+0,4107** | `efecto real` |
| `coherencia` | 0,3750 | **0,5208** | **−0,1458** | **`efecto real (negativo)`** |
| `versatilidad` | 0,0000 | 0,0000 | 0,0000 | `fragil` |

**El control de coherencia sigue saliendo en contra con el juez corregido.** La señal real (0,3750)
es peor que el azar (0,5208), igual que en la ronda 82 (0,3750 contra 0,5208). La retirada de R121 no
es un artefacto del juez viejo: se sostiene con el nuevo.

## Contraste de P1

La predicción, escrita en [`prompt87-baseline.md`](prompt87-baseline.md) §5 **antes** de medir:

> **P1** · el eje capacidad se queda en **0,4444 ± 0,0455** (±1 tarea de 9). Si sale ≤0,3333 o
> ≥0,5555, el juez **sí era** el cuello del eje.

| | valor |
| --- | ---: |
| predicho | 0,4444, banda **[0,3989 · 0,4899]** |
| medido | **0,3750** |
| posición | **fuera de la banda**, 0,0239 por debajo |
| umbral de falsación | 0,3333 |
| ¿alcanza el umbral? | **no** |

**El veredicto hay que escribirlo con las dos mitades, no con la que convenga:**

1. **La predicción falla.** El valor medido queda fuera de la banda declarada. No se redondea dentro
   ni se amplía la banda después.
2. **La causa que la falsación nombraba no se dispara.** El eje no bajó a ≤0,3333, así que el juez
   **no** era el cuello del eje capacidad: el cuello sigue donde la ronda 86 lo dejó. El juez era un
   cuello de **0,069 puntos de eje**, no el cuello.

Es decir: la predicción estaba **demasiado estrecha**, y decir «acerté» sería falso, pero decir «el
juez era el cuello» también. Lo que se aprende es que la re-medición mueve el eje **menos de una
tarea** y que la incertidumbre real de un eje de 8 tareas es mayor que la banda que se declaró.

## Contraste de P3

> **P3** · con 2 bancos componibles, **≥1 categoría** da `síntesis > selección`. 0 categorías → la
> composición se falsa con banco componible y el cuello pasa al pool.

**No contrastada**: los dos bancos existen y están auditados, pero la medición de composición exige
240 generaciones que esta ronda no corre
([`composicion-bancos-v87.json`](../../examples/composicion-bancos-v87.json)). Se declara como
`propuesta_con_ADR`, no como resultado. Una predicción sin medición no es una confirmación.
