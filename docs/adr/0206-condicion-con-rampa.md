# ADR 0206 · R162 · La condición de un ítem se escribe con la rampa medida, no con el margen

- **Estado**: aceptado
- **Fecha**: 2026-11-13
- **Ronda**: 94
- **Reglas**: R162 (nueva), R116, R123, R133, R11, R121
- **Enmienda a**: [ADR 0165](0165-condition-derivation.md) (con errata, no se reescribe) y
  [ADR 0159](0159-release-decision.md) (que nombró el ítem)

## Contexto

El [ADR 0165](0165-condition-derivation.md) ya demostró que la condición `0,029 → 0,53` era
**aritméticamente imposible**: `0,53 / (k/4)` exige una base mayor que 1 para `k = 1` y `k = 2`, y la
base es `tejido_resuelve / tareas ≤ 1`. La ronda 89 publicó la errata y dejó escrito que la condición
correcta exigía **3 de 4 bancos con 44/61** o **4 de 4 con 33/61**.

**Lo que faltaba era la otra mitad del problema.** El ADR 0165 arregló la *aritmética* de la
condición; no arregló el *instrumento* que produce la base. La base salía de `acierta()`, y esta
ronda ha medido qué mide `acierta()`.

## 1 · El comparador publicado no puede leer una respuesta compuesta

En la tarea `X-002` la respuesta compuesta que produce el tejido es:

> «En Rust, se declara una constante con la palabra clave `const` antes de la definición del valor.
> Por ejemplo: `const MY_CONSTANT: i32 = 42;`. Júpiter es el planeta más grande del sistema solar.»

**Resuelve la tarea**: están las dos piezas, en prosa y con la sintaxis correcta. Y los tres
comparadores léxicos dicen que no:

| comparador | qué mide | `X-002` | sobre 61 tareas |
| --- | --- | :---: | ---: |
| **`A_publicado`** | la última cifra coincide | **no** | **8** |
| **`B_contencion`** | la referencia entera aparece literal | **no** | **0** |
| **`C_compuesto`** | todas las piezas literales + final correcto | **no** | **0** |

**Un comparador léxico no puede medir una respuesta parafraseada**, y el tejido **parafrasea**: es
lo que hace un tejido al componer. Los tres fallan por la misma causa, así que tener tres no es tener
uno (R123). Además, **25 de 61** tareas del volcado de la ronda 89 y **29 de 61** del de la 93 **no
tienen ni una sola pieza literal presente**: no es que el comparador sea estricto, es que compara
texto contra texto.

## 2 · El instrumento que sí puede, y ya estaba pagado

El banco trae la medición **semántica** hecha con `EmbeddingJudge · sentence-transformers/all-MiniLM-L6-v2`:

| campo del banco | qué es |
| --- | --- |
| `nota_tejido` | la nota de la respuesta compuesta, por similitud semántica |
| `mejor_celula_sola` | la nota de la mejor célula sola sobre la misma tarea |
| `celula_sola_puede` | si **una** célula sola resuelve la tarea (R116: esas no miden composición) |

$$\text{resuelta} = \big(\text{nota\_tejido} \ge 0{,}70\big) \;\wedge\; \big(\text{nota\_tejido} > \text{mejor\_celula\_sola}\big) \;\wedge\; \neg\,\text{celula\_sola\_puede}$$

| instrumento | resueltas | base |
| --- | ---: | ---: |
| léxico publicado (`acierta()`) | **7 de 61** | 0,114754 |
| **semántico** (el del banco) | **1 de 61** | **0,016393** |

**El ítem estaba sobrevalorado 7 veces** y se publica la bajada (R11). No es un cambio de vara para
que la cifra suba: es la varita que había, que medía acuerdo de cifras en vez de composición.

## 3 · La rampa con el instrumento válido, y la condición que se escribe (T65)

$$\text{valor} = \text{base} \times \frac{\text{confirman}}{4}, \qquad \text{peso } 0{,}04 \;\Rightarrow\; \text{1 punto de estado} = 4 \text{ de capacidad}$$

| `k` | factor | valor | aporta (puntos) |
| ---: | ---: | ---: | ---: |
| 1 (hoy) | 0,25 | **0,004098** | **0,0164** |
| 2 | 0,50 | 0,008197 | 0,0328 |
| 3 | 0,75 | 0,012295 | 0,0492 |
| **4** | 1,00 | **0,016393** | **0,0656** |

**La condición se escribe con la fila de 4 de 4, no con lo que haría falta para el minor:**

> `0,004098 → 0,016393` con **4 de 4 bancos confirmando**.

**Y el techo absoluto del ítem son 0,0656 puntos**, aunque el tejido resolviera las 61 tareas y los
cuatro bancos confirmaran. **No puede pagar un minor de +2,00 ni siendo perfecto.** Eso es lo que
R162 obliga a escribir: la `a` sale de la rampa, y si de ahí no sale un minor, se dice.

## 4 · El ítem que lo sustituye (T66)

| candidato | margen (puntos) | instrumento | ¿puede pagar +2,00 solo? |
| --- | ---: | --- | :---: |
| `tareas_compuestas_resueltas` | ~~3,885~~ → **0,0656** | semántico, 1 de 61 | **no** |
| `calidad_del_banco` | **1,9672** | banco de 140 tareas, juez de 3 componentes | **no** |
| `tokens_por_tarea` | **1,8590** | medido, meta 15 | **no** |
| `throughput` | 1,1728 | 5 corridas, agregado | **no** |
| `cobertura_de_categorias` | 0,2858 | 6 de 7, `creatividad` ilegible | **no** |
| `capacidad_solo_tejido` (eje) | 3,7500 | **sin resolución** (3 de 8, p = 0,7266) | **no** |
| `versatilidad` (eje) | 2,0000 | 0 de 5 categorías ganadas | **no** |

**Ningún ítem individual alcanza +2,00.** Con pesos de 0,04 y 0,06, el techo de un ítem son 4 ó 6
puntos, pero **solo si su estado llega a 1**, y ninguno de los medidos está cerca.

**Se nombra `calidad_del_banco`** como la palanca del minor, por dos razones:

1. **Tiene el mayor margen con instrumento válido** (1,9672 frente a 1,8590 del siguiente).
2. **Su medición es la más fresca y la más citable**: 140 tareas, juez de tres componentes, contrato
   sellado, y la nota **0,5082** medida en la fase 4 de esta misma ronda.

Su condición, escrita con la rampa de su propia fórmula (`estado = nota media`):

> `0,5082 → 1,0000` con nota media **1,0** sobre las 140 tareas. Techo: **1,9672 puntos**.

**Y no basta sola.** R38 pide +2,00 y el mayor techo medido son 1,9672: **hacen falta dos ítems**, o
un cambio de ponderación que no se hace en esta ronda. Es la misma conclusión a la que llegó el
[ADR 0157](../adr/0157-axis-resolution.md) por el otro camino: **Σ resoluciones 1,79 < 2,00**.

## 5 · Lo que R162 obliga a partir de ahora

1. **Toda condición `de → a` se escribe con la fila de 4 de 4 de una rampa ejecutada.** Si el ítem no
   tiene rampa, se calcula su tabla `confirmaciones → valor` antes de escribir la condición.
2. **La `a` no es el valor que haría falta para el minor.** Escribirla así es el defecto de la ronda
   87 y el del ADR 0159, y ha costado dos rondas.
3. **Si el techo de la rampa no paga un minor, se dice antes de planificar** y se nombra qué otra
   cosa hace falta (otro ítem, otro instrumento, otra ponderación).

## 6 · La errata, formal

| lo que el ADR 0159 dijo | lo que la medición dice |
| --- | --- |
| condición `0,029 → 0,53` | **`0,004098 → 0,016393`**: la base era 7× mayor de lo que es |
| margen **+3,89** | el margen de **estado** es 3,99, pero el de **puntos** es **0,0656** |
| «la palanca del minor» | **no puede pagar un minor ni siendo perfecta** |
| «no está bloqueado por hardware ni por ninguna regla» | está bloqueado por **su techo**, que es peor: una regla se reabre, un techo no |

## Verificación

- `python scripts/comparador-compuesto-v94.py` → tres comparadores sobre los dos volcados,
  `A = 8`, `B = 0`, `C = 0`; los tres discrepan.
- `python scripts/comparador-semantico-v94.py` → **1 de 61**, base **0,016393**.
- `python scripts/rampa-compuestas-v94.py` → la tabla de §3, con el techo en **0,0656** puntos.
- `check-rules.py --solo-condicion-rampa` (R162) exige que la `a` de la condición sea el valor de la
  fila de 4 de 4 del artefacto de la rampa.
