# ADR 0174 · Ningún ítem de la fórmula se alimenta de un instrumento retirado (R136)

- **Estado**: aceptado
- **Fecha**: 2026-11-09
- **Ronda**: 90
- **Reglas**: R14, R84, R96, R102, R121, R136, R137, R138

## El defecto

`examples/policies-ab-v39.json` alimenta **tres** ítems de la fórmula de capacidad y su propia
cabecera declara dos instrumentos retirados:

```json
"juez": "sentence-transformers/all-MiniLM-L6-v2 (coseno, corte 0,7)",
"tiempos_y_tokens": "generacion original de v3.6.0, NO repetida",
```

| ítem | peso | estado | margen | campo del que lee |
| --- | ---: | ---: | ---: | --- |
| `calidad_del_banco` | 0,04 | 0,5645 | **+1,74** | `constante_qwen2.5-3b.nota` |
| `tokens_por_tarea` | 0,03 | 0,743 | **+0,77** | `constante_qwen2.5-3b.tokens` |
| `latencia_p50` | 0,06 | 0,500 | **+3,00** | `constante_qwen2.5-3b.p50_ms` |
| **total** | **0,13** | | **+5,51** | **un solo fichero** |

**El 13 % del peso de la fórmula y 5,51 puntos de margen dependen de un fichero medido con dos
instrumentos que el proyecto ya declaró insuficientes.**

### Y un segundo fichero con el mismo juez: el peso real es 0,25, no 0,13

Al auditar las 25 fuentes apareció `examples/intelligence-scaling.json`, que declara **el mismo juez
retirado** en su propio campo `juez` y alimenta **cuatro ítems más**:

| ítem | peso | estado | margen |
| --- | ---: | ---: | ---: |
| `acierto_del_banco` | 0,02 | 0,6449 | +0,71 |
| `calibracion` | 0,04 | 0,6701 | +1,32 |
| `cobertura_de_categorias` | 0,02 | 0,8571 | +0,29 |
| `robustez_en_dificil` | 0,04 | 0,5255 | +1,90 |

| artefacto | ítems | peso | margen |
| --- | ---: | ---: | ---: |
| `policies-ab-v39.json` | 3 | 0,13 | +5,51 |
| `intelligence-scaling.json` | 4 | 0,12 | +4,21 |
| **total** | **7** | **0,25** | **+9,72** |

**Un cuarto del peso de la fórmula se mide con el instrumento que el ADR 0033 declaró inservible.** El
enunciado de la ronda contaba tres ítems; la auditoría encontró siete. Se publica la cifra medida y no
la del enunciado (R11).

Los siete ítems con `fuente_retirada`: `calidad_del_banco`, `tokens_por_tarea`, `latencia_p50`,
`acierto_del_banco`, `calibracion`, `cobertura_de_categorias` y `robustez_en_dificil`.

### Por qué el juez de embeddings está retirado

R84 exige un juez de **tres componentes** —corrección 40 %, razonamiento 40 %, calibración 20 %—.
`all-MiniLM-L6-v2` mide **similitud de coseno** entre la respuesta y la referencia: eso es **acuerdo**,
no corrección. Dos respuestas pueden tener el mismo coseno contra la referencia y ser una correcta y
la otra no; una respuesta correcta y breve puede parecerse poco a una referencia en prosa.

#### Una corrección al enunciado de la ronda, con la fuente delante

El §0.1 del prompt atribuye a este juez las cifras del loro del ADR 0033 (**140 de 140**,
`R² = 0,9076`). **No son suyas.** El ADR 0033 declara en su cabecera qué componente midió:

> **Componentes afectados:** `crates/core/mesh-quality/src/quality.rs` (`MockEvaluator`)

Y el ADR 0034, que elige el sustituto, publica la tabla de los cuatro candidatos:

| juez | `R²` longitud | loro gana | veredicto |
| --- | ---: | ---: | --- |
| `MockEvaluator` | **0,9076** | **140/140** | el defecto |
| `ReferenceEvaluator` | 0,0735 | 3/140 | ya era bueno; exige referencia |
| **`EmbeddingJudge`** (`all-MiniLM-L6-v2`) | **0,0372** | **0/140** | **adoptado** |
| `GradedJudge` | 0,0010 | 0/140 | falsado |

**El juez de embeddings fue el mejor de los cuatro y por eso se adoptó.** El loro no lo engañaba:
ganaba **0 de 140** tareas. La cifra de 140 de 140 pertenece a `MockEvaluator`, que puntúa
`0,55·longitud + 0,45·cobertura_del_enunciado`, y es el que **sigue corriendo en el camino de la
petición** porque es el único que no necesita referencia.

**La retirada es por otra razón, y es una razón buena:** R84/R96 piden tres componentes y el coseno
tiene una. Un juez puede ser el mejor de su generación y quedarse corto ante un requisito nuevo.

#### Y esa es exactamente la lección que justifica R137

La ronda 57 **no hizo nada mal**: usó el mejor juez que había, y lo declaró en la cabecera del
artefacto. Lo que falló es que **nadie declaró la edad de esa medición**, y cinco rondas después
seguía alimentando 0,13 de peso sin que nada lo dijera.

| | ronda | fecha |
| --- | ---: | --- |
| el artefacto se sella (`a9cbd43`) | **57** | 2026-11-01 |
| R84 pide tres componentes (ADR 0113) | **82** | 2026-11-07 |
| la ronda actual | **90** | 2026-11-09 |

**Ocho rondas entre el requisito nuevo y la ronda que por fin mira de dónde lee la fórmula.** Los siete
ítems con `fuente_retirada` no estaban mal medidos: estaban **medidos hace demasiado y nadie lo sabía**.

### Por qué los tiempos están retirados

La cabecera dice literalmente **«NO repetida»**. Son la latencia y los tokens de la generación de la
`v3.6.0`: otro pool, otra política y otro juez. El ADR 0097 añade que **una sola corrida publica el
estado térmico, no la latencia**: once corridas idénticas dieron 188,8 → 239,6 ms, un **21,2 %** de
rango.

## La decisión

**R136 · Ningún ítem de la fórmula se alimenta de un instrumento retirado.**

1. Cada ítem declara **el instrumento con el que se midió su fuente** y **la ronda** en que se midió.
2. Si ese instrumento está retirado, el ítem se marca **`fuente_retirada: true`** y **no puede
   sostener una afirmación de mejora**.
3. El instrumento se compara con el vigente: hoy el vigente es el de **tres componentes** (R84/R96),
   así que toda fuente medida con una sola componente está retirada.
4. Un ítem puede quedarse con `fuente_retirada: true` **como hueco declarado** (`medido: false` +
   `propuesta_con_ADR`); entonces **no aporta y el peso no se redistribuye** (R121).

**Un ítem con `fuente_retirada: true` se re-mide antes de usarlo para cualquier decisión de release.**

## Verificación

- `compute-capacity.py --json` publica **`fuente_retirada`** por ítem.
- `check-rules.py --solo-fuente-vigente` falla si un ítem con `fuente_retirada: true` tiene peso
  > 0 y no hay un ADR que lo declare.
- **Autoprueba (R1):** marcar un ítem limpio como retirado en un árbol falso y exigir el rojo.

## Lo que este ADR NO decide

No decide **cómo** se re-mide cada ítem, ni con qué umbral se acepta la medición nueva. Eso son los
ADR 0176 (la frontera con R14) y 0177 (el protocolo de latencia). Este ADR solo cierra la puerta por
la que el instrumento retirado seguía alimentando la cifra.
