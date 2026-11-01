# ADR 0034 · El juez oficial: `EmbeddingJudge` para medir, `MockEvaluator` para correr

- **Fecha:** 2026-11 (prompt 57)
- **Estado:** Aceptado
- **Sustituye a:** nada. **Cierra** el ADR 0033, que midió el defecto sin elegir sustituto.
- **Componentes afectados:** `crates/core/mesh-quality/src/quality.rs` (sin cambios),
  `python/hecate/runtime/embedding_judge.py` (nuevo), todos los benchmarks de calidad.

## Contexto

El ADR 0033 demostró que `MockEvaluator` puntúa `0,55·longitud + 0,45·cobertura_del_enunciado` y
que, con él, un loro que repite el enunciado gana a la respuesta correcta en las 140 tareas del
banco, con `R² = 0,9076` de longitud. Dejó explícito que **no se arreglaba el juez en ese ADR**
porque no había sustituto medido.

La fase 1 del prompt 57 construyó y midió cuatro candidatos.

## Decisión

1. **`EmbeddingJudge` es el juez oficial de medición.** Es el que usan los bancos, los benchmarks y
   los tests de calidad a partir de esta versión.
2. **`MockEvaluator` sigue siendo el juez del camino de la petición.** No por ser mejor, sino
   porque es **el único que puede ejecutarse** (ver §Consecuencia).
3. **`GradedJudge` y `MultiCriteriaJudge` no se adoptan.** Sus mediciones se conservan.

## La comparación que decide

| Juez | `R²` longitud | Loro gana | Castiga el relleno | Veredicto |
| --- | ---: | ---: | ---: | --- |
| `MockEvaluator` | 0,9076 | 140/140 | 0/140 | el defecto |
| `ReferenceEvaluator` | 0,0735 | 3/140 | no medido | ya era bueno; exige referencia |
| **`EmbeddingJudge`** | **0,0372** | **0/140** | **140/140** | **adoptado** |
| `GradedJudge` | 0,0010 | 0/140 | **0/140** (ciego) | falsado: el banco no es gradual |
| `MultiCriteriaJudge` | 0,0589 | 0/140 | 140/140 | falsado: no supera al embedding solo |

## Consecuencia · el bloqueo no era el juez

`MockEvaluator` es el **único** juez que no necesita una referencia:

| Juez | ¿Necesita referencia? |
| --- | --- |
| `MockEvaluator` | **no** |
| `ReferenceEvaluator` | sí (del banco) |
| `EmbeddingJudge` | sí |
| `GradedJudge` | sí |

Un prompt de usuario no está en el banco ni tiene referencia. Por tanto ningún juez nuevo puede
sustituir al viejo en el camino de la petición, por bueno que sea.

**Esto invalida la premisa con la que se abrió la fase 1:** no se trataba de «elegir un juez
mejor», sino de que **no hay con qué juzgar**. El `%_margen_capturado = 0,0 %` del ADR 0031 no se
debe a que el juez sea malo; se debe a que la política optimiza contra un número que no compara la
respuesta con nada.

## Coste

| Camino | Coste |
| --- | ---: |
| Sidecar con modelo cargado | **6,7 – 8,4 ms** por respuesta |
| Lote de 32 | 0,67 – 0,81 ms por elemento |
| `subprocess.run` por llamada | 6,851 s (**817× – 1134×** peor) |

El sidecar es viable; el subproceso ingenuo no. Queda documentado para que nadie lo intente.

## Condición de reapertura

Se reabre este ADR si ocurre **cualquiera** de estas tres cosas:

1. Aparece una forma de tener **referencia por petición**: respuesta de un modelo de confianza,
   consenso entre candidatos, o verificación humana. Sin eso, el juez del camino de la petición no
   puede cambiar.
2. Aparece un juez con mejor acuerdo **y** menos sesgo que `EmbeddingJudge`, medido con el mismo
   arnés (`scripts/measure-judge-agreement.py`).
3. `sentence-transformers` deja de estar disponible o `all-MiniLM-L6-v2` desaparece del Hub. En ese
   caso el juez de medición queda sin implementación y hay que volver a `ReferenceEvaluator`.

## Retrospectiva: los tres releases anteriores, releídos con el juez nuevo

| Release | Cifra publicada | ¿Sigue siendo válida? |
| --- | --- | --- |
| v3.6.0 | Techo de especialización 37,5 % | **MATIZADA** — era el techo de una política medida con un juez que premia longitud. El techo de la *política* sigue siendo un hecho; que fuera el del *banco* no está demostrado con este juez. |
| v3.6.2 | Router 0,4926 vs constante 0,5918, margen +0,1240 | **INVALIDADA como medida de calidad.** El cálculo es correcto; la vara premia longitud. Con `κ = −0,21` contra todos los demás jueces, ese margen mide acuerdo con el juez viejo, no calidad. |
| v3.6.2 | AUC intra-tarea 0,757 | **VÁLIDA como estadística**, inválida como prueba de que el router entiende la calidad. |
| v3.7.0 | `%_margen_capturado = 0,0 %` | **VÁLIDA y ahora explicada.** El fallback no captura margen porque el margen que persigue lo define un juez sin referencia. |
| v3.7.0 | Cascada Clopper-Pearson: umbral 0,9746, 17/420 | **VÁLIDA en el cálculo**, dependiente del juez que produjo las confianzas. |

**Ninguna cifra se retira.** Todas se conservan con su procedencia; lo que cambia es lo que se
puede afirmar con ellas. Esa distinción es la que este ADR deja escrita.

## Lo que este ADR no decide

- Qué sustituye a `MockEvaluator` en el camino de la petición. No hay candidato posible sin
  referencia, y por eso no se elige ninguno en falso.
- Si el techo de 37,5 % era del banco o de la política. Eso exige re-medir la Fase 2, que es el
  ticket 13.
