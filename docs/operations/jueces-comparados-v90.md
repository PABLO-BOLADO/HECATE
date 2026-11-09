# Qué mide cada juez: embeddings contra tres componentes (T14)

- **Ronda**: 90 · **Fase**: 1 · **Reglas**: R84, R96, R102, R136

## El juez de una componente: `all-MiniLM-L6-v2`

```
puntuación = coseno(embeddings(respuesta), embeddings(referencia))
```

Un modelo de oraciones convierte cada texto en un vector de 384 dimensiones y se mide el coseno. Es
rápido, determinista y **no necesita generación**. Mide **cuánto se parecen dos textos**.

**Eso es acuerdo, no corrección.** Dos respuestas pueden tener el **mismo coseno** contra la referencia
y ser una correcta y la otra no. Y una respuesta correcta y breve puede parecerse poco a una referencia
en prosa.

## Primero, una corrección al enunciado de esta ronda

El §0.1 del prompt dice:

> «el ADR 0033 midió que un loro que repite el enunciado ganaba **140 de 140** tareas con él»

**Las cifras del loro no son de este juez.** El ADR 0033 lo declara en su cabecera:

> **Componentes afectados:** `crates/core/mesh-quality/src/quality.rs` (`MockEvaluator`)

Y el ADR 0034, que elige el sustituto, publica la comparación de los cuatro candidatos:

| juez | `R²` longitud | loro gana | castiga el relleno | veredicto |
| --- | ---: | ---: | ---: | --- |
| `MockEvaluator` | **0,9076** | **140/140** | 0/140 | el defecto |
| `ReferenceEvaluator` | 0,0735 | 3/140 | no medido | ya era bueno; exige referencia |
| **`EmbeddingJudge`** (`all-MiniLM-L6-v2`) | **0,0372** | **0/140** | **140/140** | **adoptado** |
| `GradedJudge` | 0,0010 | 0/140 | 0/140 | falsado: el banco no es gradual |
| `MultiCriteriaJudge` | 0,0589 | 0/140 | 140/140 | falsado: no supera al embedding solo |

### Qué significa, y por qué importa

| | enunciado | medido |
| --- | --- | --- |
| ¿el loro engaña al juez de embeddings? | **sí**, 140/140 | **no**, **0 de 140** |
| `R²` de longitud del juez de embeddings | 0,9076 | **0,0372** |
| ¿de quién son las 140 de 140? | del de embeddings | de **`MockEvaluator`** |

**El juez de embeddings fue el mejor de los cuatro y por eso se adoptó en la ronda 57.** El loro no lo
engañaba. `MockEvaluator` puntúa `0,55·longitud + 0,45·cobertura_del_enunciado` y **sigue corriendo en
el camino de la petición**, porque es el único de los cinco que no necesita una referencia.

**Publicarlo al revés habría sido describir un experimento que no se hizo.** Y es el tipo de error que
esta ronda persigue: una cifra correcta atribuida al componente equivocado.

## El juez vigente: tres componentes (R84, ADR 0113)

```
corrección    40 %   ¿la respuesta afirma lo que la referencia afirma?
razonamiento  40 %   ¿el paso que lleva a la conclusión se sostiene?
calibración   20 %   ¿la confianza declarada se corresponde con el acierto?
```

Vive en `python/hecate/runtime/task_judge.py` con sus tres módulos en
`task_judge_components/{correccion,razonamiento,calibracion}.py`. El ADR 0113 lo hace **vinculante** el
**2026-11-07** (ronda 82).

## La comparación que sí importa para esta ronda

Las notas de las seis células con cada juez, de `examples/policies-ab-v39.json` y
`examples/pool-v81.json`:

| célula | con embeddings | con 3 componentes | Δ |
| --- | ---: | ---: | ---: |
| `qwen2.5-3b` | **0,5645** | 0,6404 | +0,0759 |
| `llama-3.2-3b` | 0,4578 | **0,7270** | **+0,2692** |
| `qwen2.5-coder-0.5b` | 0,4109 | 0,5505 | +0,1396 |
| `qwen2.5-0.5b` | 0,4015 | 0,6159 | +0,2144 |
| `smollm2-360m` | 0,3748 | 0,5160 | +0,1412 |
| `smollm2-135m` | 0,2860 | 0,3523 | +0,0663 |

**Las seis suben.** El instrumento vigente no es más severo: es más fino. Detalle del orden en
[`orden-instrumentos-v90.md`](orden-instrumentos-v90.md).

## La frontera que este documento fija

| juez | mide | ¿necesita referencia? | ¿sirve para un ítem de la fórmula? |
| --- | --- | :---: | --- |
| `MockEvaluator` | longitud + cobertura del enunciado | **no** | **no**: `R² = 0,9076` es el defecto medido |
| `EmbeddingJudge` (coseno) | parecido entre textos | sí | **no**: retirado por R84/R96 |
| tres componentes | corrección + razonamiento + calibración | sí | **sí**, es el vigente |

## La lección, y es incómoda

**Un juez no se retira porque dé números bajos, ni porque un experimento lo humille. Se retira porque
mide otra cosa o porque se le pide más.**

El de coseno fue el mejor de su generación (0,0372 de `R²` de longitud, 0 de 140 loros), y aun así está
retirado: R84 le pide distinguir **corrección** de **acuerdo**, y el coseno no puede. **Eso no lo
convierte en un fraude retrospectivo; lo convierte en una fuente vieja.**

Y por eso el ítem no se arregla diciendo «el juez era malo». Se arregla **re-midiendo**, que es lo que
hace la fase 2, con el instrumento que las reglas ya exigían desde la ronda 82.
