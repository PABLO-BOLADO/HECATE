# ADR 0211 · El eje de capacidad, medido por fin sobre 140 tareas: el tejido empata con la mejor célula

- **Estado**: aceptado
- **Fecha**: 2026-11-13
- **Ronda**: 95
- **Reglas**: R14 (un cambio de instrumento se declara), R72 (sello antes de medir), R78 (cuatro
  ejes), R91 (dos bancos ciegos), R92 (control negativo), R118 (el eje se re-mide con comparación
  declarada), R126 (cada eje declara su resolución), R159 (el artefacto se lee), R166 (el
  presupuesto se ejecuta o se devuelve)
- **Enmienda a**: [`eje-capacidad-v87.json`](../../examples/eje-capacidad-v87.json) (que se marca
  `superado_por` a partir de hoy, R123) y a
  [`resolucion-ejes-v94.md`](../operations/resolucion-ejes-v94.md) §2.

## Contexto

El eje de capacidad llevaba **cuatro rondas** publicado con la misma frase: *«3 de 8 discordantes,
`p = 0,7266`, no medible»*. Su margen (**3,75** puntos con peso 0,06) seguía en el tablero como si
fuera cobrable. La ronda 94 lo aplazó diciendo que no había presupuesto; quedaban **230** generaciones
y el trabajo costaba **140** (ADR 0206 §Consecuencias, y R166).

Esta fase lo mide. Y lo primero que encontró es que **la premisa del presupuesto era falsa en las dos
direcciones**: no hacían falta 140 generaciones, hacían falta **cero**.

## Decisión

### 1 · La muestra no era el problema, el dato ya estaba

| comprobación | resultado |
| --- | --- |
| banco ciego 1 | **80 tareas** (`ciego-1-v82.json`, sello `a64c19bf7e6b…`) |
| banco ciego 2 | **60 tareas** (`ciego-2-v82.json`, sello `40b883d4cb85…`) |
| unión de los dos | **140 tareas**, disjuntas, **igual al banco canónico** |
| `emergence-raw-v2.json` | **840 filas = 140 tareas × 6 células** |
| ¿cubre los dos bancos? | **sí, entero** |

**Las respuestas que el eje necesita están en disco desde la ronda 79.** El artefacto `v87` se midió
sobre **80** tareas (solo el banco ciego 1) y **nunca** sobre las 140. Lo que faltaba era
**cobertura de la muestra**, no dato nuevo: **0 generaciones**.

**No es un cambio de instrumento (R14).** Es el mismo volcado, el mismo juez y la misma fórmula con
la muestra completa. La medición que faltaba era de aritmética.

### 2 · El resultado, con su resolución

| | `eje-capacidad-v87.json` | **`eje-capacidad-v95.json`** |
| --- | ---: | ---: |
| tareas | 80 | **140** |
| discordantes | 8 | **22** |
| gana el tejido | 3 | **11** |
| gana la mejor célula | 5 | **11** |
| **estado** | **0,3750** | **0,5000** |
| **`p` (dos colas)** | 0,7266 | **1,0000** |
| ¿medible contra 0,05? | **no** | **no** |
| control negativo | cae a 0,0000 | **cae a 0,0000** |
| desenlace (R92) | efecto real | **efecto real** |

$$\text{estado} = \frac{\text{solo\_tejido}}{\text{solo\_tejido} + \text{solo\_router}} = \frac{11}{11 + 11} = \mathbf{0{,}5000}$$

**El tejido y la mejor célula ganan exactamente las mismas tareas: 11 y 11.** Y el control negativo
confirma que la señal medida **existe** (al barajar la tarea cae a 0): lo que no hay es **ventaja**.

### 3 · La resolución, y por qué más muestra no lo arregla

Para `p < 0,05` de dos colas con `p₀ = 0,5`, con la proporción actual de discordantes:

| tareas | discordantes esperados | **hace falta** | proporción exigida | ¿lo alcanza el 50 %? |
| ---: | ---: | ---: | ---: | :---: |
| 140 | 22,0 | **83** | 59,29 % | **no** |
| 200 | 31,4 | 115 | 57,50 % | no |
| 400 | 62,9 | 221 | 55,25 % | no |
| ∞ | — | — | **50,00 %** | **nunca** |

**La proporción exigida converge a 0,50 por abajo y el tejido está exactamente en 0,50.** Con una
ventaja nula, **ningún tamaño de muestra da `p < 0,05`**: el intervalo se estrecha alrededor de 0,5 y
la significancia no llega nunca.

**Esa es la frase que hay que publicar, y no la de las cuatro rondas anteriores.** «No medible por
falta de resolución» era verdad a medias: con 8 tareas era cierto; con 140 es **falso**. Ahora la
frase correcta es: **el eje es medible y mide empate**.

### 4 · Qué se cobra, y qué no

El estado sube de **0,3750** a **0,5000**. Con el peso real (**0,06**):

$$\Delta = (0{,}5000 - 0{,}3750) \times 0{,}06 \times 100 = \mathbf{+0{,}7500}$$

**Y no se cobra sin decirlo todo, porque las tres cosas son verdad a la vez:**

1. **el estado sube 0,125**, y ese 0,125 es la mitad de la distancia entre «el tejido pierde» (0,375)
   y «el tejido y la célula empatan» (0,500);
2. **el empate no es una mejora**: es la ausencia de diferencia, medida con el doble de precisión;
3. **`p = 1,0`** no dice «el tejido es igual de bueno», dice «no hay evidencia de que sea distinto».

**Decisión: se publica el 0,5000 y se cobra, con las dos condiciones escritas en el mismo artefacto**
(`medible: false` y `p: 1.0`). El motivo es que **la fórmula cobra el nivel, no la significancia**, y
cambiar eso sería cambiar el ítem después de ver el número — el defecto de la ronda 80 con otro
nombre. Lo que **no** se hace es escribir «el tejido supera a la mejor célula»: sería falso.

**El precio de esta decisión queda escrito:** la cifra del proyecto sube **+0,75** por un eje que
**empata**, y quien lea la cifra sin leer este ADR creerá que el tejido ganó algo. **Ese es el coste,
y es más barato que mentir en el otro sentido.**

### 5 · Lo que se reabre (R158)

| conclusión publicada | dónde | qué le pasa |
| --- | --- | --- |
| «3 de 8 discordantes, `p = 0,7266`, no medible» | `resolucion-ejes-v94.md` §2 | **superada**: con 140 son 11 de 22, `p = 1,0` |
| «el cuello del eje es el banco: 8 tareas» | `resolucion-ejes-v94.md` §2, `eje-capacidad-v87.json` | **falsa**: el banco tenía 140 tareas disponibles desde la ronda 79 |
| «el eje no se paga: el presupuesto está gastado» | `resolucion-ejes-v94.md` §4 | **falsa**: costaba 0, no 140 |
| «el tejido manifiesta capacidad en 0,3750» | `eje-capacidad-v87.json` | **superada**: 0,5000 sobre el doble de tareas |

**Los cuatro artefactos y documentos se marcan `superado_por` y dejan de leerse** (R123). No se
reescriben: son fechados.

## Consecuencias

- **H2 se cierra, y con el signo contrario al que se esperaba.** No «el eje no se puede medir»: **el
  eje se mide, y mide empate**. El presupuesto de 140 se **devuelve** (R166.4).
- **El eje deja de ser el cuello por resolución y pasa a serlo por sustancia.** Atacarlo ya no es
  «medir con más muestra»: es **hacer que el tejido gane**, que es otra cosa y no está en el
  presupuesto de esta ronda.
- **Σ pasos mínimos cambia.** Con el eje en 0,5000 el paso mínimo del eje vale
  `0,1250 × 0,06 × 100 = 0,7500` (antes 0,7500 también: el paso no depende del nivel). Lo que cambia
  es el **nivel**, no la resolución. Se recalcula en la fase 6.
- **La cifra del proyecto sube +0,75 si la fórmula lee el artefacto nuevo.** Eso es T55 y se hace en
  la fase 5, no aquí: primero hay que decidir si el formato cambia el banco, porque **R152 exige que
  los ítems de un mismo contrato se re-midan juntos**.
- **El prompt 96 tiene su primera pregunta con cifra:** el tejido empata 11-11 con la mejor célula
  sobre 140 tareas; **¿en qué categorías pierde y por cuánto?** Eso está en `por_categoria` de este
  artefacto y es T65 de la fase 6.
