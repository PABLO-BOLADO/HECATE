# Inteligencia colectiva · ronda 77 — **la banda 0,60 aguanta, y mejor**

- **Regla:** R57 (banco compuesto), R59 (veredicto sí o no), R61 (roles heterogéneos),
  **R62 (doble naturaleza)**, **R63 (dos bandas)**.
- **Artefactos:** `examples/composite-bank-v77.json` (61 tareas),
  `examples/collective-intelligence-v77.json`, `examples/negative-control-collective-v77.json`.
- **Reproducir:** `python scripts/measure-collective-intelligence.py --por-par 6 --sufijo v77`

## 0 · La respuesta, antes que nada

| | ronda 76 (40 tareas) | **ronda 77 (61 tareas)** |
| --- | --- | --- |
| tejido resuelve | 6 de 40 | **7 de 61** |
| mejor célula resuelve | 0 de 40 | **0 de 61** |
| solo el tejido | 6 | **7** |
| `p` (pares discordantes) | 0,0156 | **0,0078** |

**La banda 0,60 sigue confirmada, con más tareas y con un `p` mejor.** El resultado de la ronda 76
no era sobreajuste al tamaño del banco: al pasar de 40 a 61 tareas la ventaja **crece** en términos
absolutos (6 → 7) y la significancia **mejora** (0,0156 → 0,0078), porque los pares discordantes
siguen cayendo todos del lado del tejido.

## 1 · El banco: 61 tareas compuestas de 84 candidatas

El banco de la ronda 76 se construyó con **4 tareas por par de categorías** y dio 40 tareas reales
tras descartar 16. Esta ronda declara **6 por par antes de medir** y construye **84 candidatas**,
de las que **61 son compuestas de verdad** y **23 se descartan** porque alguna célula sola las
resuelve con `score ≥ 0,60`.

**El criterio de compuesta no se ha tocado:** `requires ≥ 2` dimensiones, `≥ 2` pasos dependientes y
**ninguna célula sola** llega a 0,60 —medido, no supuesto—.

**Las 40 tareas de la ronda 76 están contenidas en estas 61**, no sustituidas: el banco crece por
los pares que antes no se agotaban, no por tareas nuevas inventadas. Eso hace comparables los dos
recuentos, y es la razón de que el 7 se pueda leer como «una más que antes» sin trampa.

## 2 · Las tres configuraciones, con la cifra delante

| configuración | score medio | resueltas (≥ 0,60) | cobertura (≥ 0,70) |
| --- | --- | --- | --- |
| **Specialist fijo** | **0,0000** | 0 de 61 | 0 |
| **Multipotencial** | 0,4190 | 0 de 61 | 0 |
| **Híbrido dinámico** | **0,4590** | **7 de 61** | **1** |

**El híbrido gana en las tres columnas.** La diferencia con la multipotencial es **+0,0400** de
score, y la que importa —resueltas— es **7 contra 0**.

### Por qué Specialist fijo marca 0,0000, y hay que decirlo

No es un error. `specialist` fijo solo admite células cuyo rol declarado sea `specialist`, y en este
pool **solo `qwen2.5-3b` lo es** (nichos: matemáticas y razonamiento). Cualquier paso cuya ganadora
sea multipotencial o de reserva **no tiene quién lo sirva**, y la tarea entera queda sin resolver.

Ese es exactamente el hallazgo, no un artefacto: **con un solo especialista en seis células, la
política «cada uno a lo suyo» no puede cubrir un banco que exige dos capacidades distintas por
tarea.** Un pool así necesita roles multipotenciales, y por eso el híbrido gana.

## 3 · La doble naturaleza del tejido (R62)

Cada dimensión declara cuánto viene del **intersticio** (lo que emerge de la coordinación) y cuánto
de la **suma** (lo que cada célula aporta). Los números salen del mismo volcado:

| dimensión | intersticio | suma | total |
| --- | --- | --- | --- |
| **Score** | +0,0400 sobre la multipotencial (0,4590 vs 0,4190): eso aporta **elegir el rol por paso** | 0,4190 de base, que es la mejor célula multipotencial sirviendo los dos pasos | **0,4590** |
| **Cobertura (≥ 0,60)** | **7 tareas** que ninguna célula resuelve sola | **0 tareas** resueltas por una célula sola | **7 de 61** |
| **Cobertura (≥ 0,70)** | **1 tarea** que ninguna célula alcanza | 0 | **1 de 61** |
| **Redundancia** | la reserva (4 de 6 células) sostiene el servicio si cae una activa | 2 células activas cubren los nichos declarados | 6 células, 4 en reserva |
| **Disponibilidad** | 5 transportes de primera y `health` por nodo | 1 nodo físico (`nodos_fisicos` = 0,333) | 5 de 5 transportes, 1 de 3 nodos |
| **Fiabilidad a fallo** | failover por `PeerReliability` (umbral 3, espera 30 s) | reserva activa: 4 células que no se usan salvo caída | no medida en este banco (**deuda declarada**) |

**La lectura que esta tabla permite y la ronda 75 no permitía:** la cobertura viene **entera del
intersticio** (7 y 0 frente a 0), y el score viene **casi entero de la suma** (0,4190 de 0,4590 son
de la célula multipotencial; solo 0,0400 son de componer). **Sin separar las dos columnas se habría
publicado que «el tejido aporta 0,4590»**, atribuyendo al intersticio un 91 % que es de la suma.

## 4 · Las dos bandas (R63)

| banda | tejido | mejor célula | `p` | significado | veredicto |
| --- | --- | --- | --- | --- | --- |
| **0,60** | **7 de 61** | 0 de 61 | **0,0078** | composición **básica**: el tejido resuelve lo que la célula no alcanza | **confirmada** |
| **0,70** | **1 de 61** | 0 de 61 | — | composición **robusta**: con calidad alta | **se ataca por causa en la fase 2** |

**La banda 0,70 ya no está en cero.** En el banco de 40 daba 0 de 40; en el de 61 da **1 de 61**. Es
una tarea, y una tarea no es un resultado —se publica como lo que es—, pero es **la primera vez que
el contador se mueve**, y la fase 2 (R66) tiene que decir si es señal o ruido.

## 5 · El control negativo

Barajando `requires` **20 veces** con semilla 76 fija:

| | valor |
| --- | --- |
| media de «solo el tejido» con etiquetas barajadas | **0,8** |
| máximo | **3** |
| real | **7** |

**El real está por encima del máximo de los 20 barajados.** El barajado mueve la elección de célula
por paso sin que las etiquetas digan la verdad sobre qué capacidad hace falta; que el real supere
al máximo de 20 intentos dice que la ganancia viene de que **las etiquetas dicen la verdad**, no del
azar de emparejar.

## 6 · Lo que este resultado **no** dice

1. **No dice que el tejido resuelva mucho.** 7 de 61 es el **11,5 %**. Es una ventaja real y
   pequeña, y presentarla de otra forma sería el defecto que la R59 prohíbe.
2. **No dice nada sobre la banda 0,70** más allá de que el contador se movió una vez. Eso lo
   resuelve la fase 2 y no este documento.
3. **No dice que la fiabilidad a fallo esté medida.** Es la tercera dimensión de R64 y en este banco
   **no se midió**: no se retiraron células para ver cuántas tareas sobreviven. Está declarado como
   deuda, no como cero.
4. **No dice que el pool sea bueno.** `qwen2.5-3b` es el único especialista, y eso hace que la
   política «cada uno a lo suyo» valga 0,0000. Un pool con más especialistas cambiaría las tres
   configuraciones a la vez.
