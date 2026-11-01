# El fallback, re-medido con el juez nuevo: sigue sin capturar

> Ticket 5 del prompt 58. **`%_margen_capturado = −1,6 %`** con `EmbeddingJudge`, frente a **−6,0 %**
> con el juez viejo.

## Primero, una corrección: lo que dije en el prompt 57 era falso

En `docs/benchmarks/fallback-final-v2.md` (prompt 57, ticket 12) escribí:

> El fallback **decide con** el juez, así que re-puntuar las respuestas no re-evalúa la política.
> Re-medirlo exige ejecutar el juez dentro del arnés de Rust.

**Era falso, y se demostró leyendo el código.**

`PoliticaDeRepartoConFallback::elige()` sólo consulta:

- los **requisitos** estimados del enunciado (`Requisitos::estimar`),
- una **tabla de evidencia** `(dimensión, célula) → Evidencia`,
- un **umbral** aprendido en entrenamiento.

El juez entra al **construir** la tabla —`registrar_puntuaciones(alternativa, defecto)`— y al
evaluar el umbral, no al decidir. Toda la métrica es una función de
`(matriz de notas, columna de confianza)`, y las dos son datos.

Re-puntuar **sí** re-mide. La premisa que bloqueó el ticket 12 del prompt 57 la inventé yo, no la
impuso el código.

## El refactor que lo hace posible

`metrica_17` se extrajo a `sintesis_disparador(volcado, matriz, etiqueta) -> Sintesis`. No cambia
ni una línea de la lógica: cambia **de dónde viene la matriz**. Dos tests la invocan:

```rust
sintesis_disparador(&volcado, &matriz(&volcado, &tareas), "MockEvaluator ...")
sintesis_disparador(&volcado, &matriz_juez_nuevo(&volcado, &tareas)?, "EmbeddingJudge ...")
```

**La validación del refactor:** ejecutado con el juez viejo, reproduce **exactamente** lo publicado
en la v3.7.0 — constante 0,5918, síntesis 0,5843, `−6,0 %`. Si el refactor hubiera cambiado algo,
esos tres números habrían cambiado.

## Los dos resultados

| | Juez viejo (`MockEvaluator`) | Juez nuevo (`EmbeddingJudge`) |
| --- | ---: | ---: |
| Constante elegida | `llama-3.2-3b` | **`qwen2.5-3b`** |
| Nota de la constante | 0,5918 | 0,5645 |
| Síntesis (CV) | 0,5843 | 0,5637 |
| Oráculo | 0,7158 | 0,6154 |
| Desvíos | 22/140 (15,7 %) | **10/140 (7,1 %)** |
| **`%_margen_capturado`** | **−6,0 %** | **−1,6 %** |

### Lo que cambia

1. **La constante que elige el propio código cambia**: de `llama-3.2-3b` a `qwen2.5-3b`. No lo elige
   el ticket, lo elige `medias_por_celda` al ordenar por nota media. Coincide con el ticket 11 del
   prompt 57 por un camino independiente.
2. **Los desvíos se reducen a la mitad** (15,7 % → 7,1 %): la confianza del juez nuevo dispara menos
   escaladas.
3. **El daño baja de −6,0 % a −1,6 %** pero **sigue siendo negativo**.

### Lo que no cambia

**El fallback no captura margen.** Ni con el juez que premiaba la longitud ni con el que no. El
signo es el mismo y la conclusión sobrevive al cambio de vara:

> El fallback no falla por culpa del juez. Falla por sí mismo.

Ese es el hallazgo, y es lo que el ADR 0031 no podía distinguir.

## Por qué −1,6 % sigue siendo negativo

`%_margen_capturado = 100 · (síntesis − constante) / (oráculo − constante)`.

```text
(0,5637 − 0,5645) / (0,6154 − 0,5645) = −0,0008 / 0,0509 = −1,6 %
```

El margen disponible es **0,0509** —el que el ticket 11 calculó— y la síntesis se queda **0,0008 por
debajo** de la constante. Es decir: **el fallback pierde dinero**, aunque poco.

Con el juez viejo perdía 0,0075 sobre un margen inflado de 0,1240: el −6,0 % era un porcentaje
grande de un margen que no existía del todo. Con el juez nuevo el margen es real y la pérdida es
pequeña, pero el signo no cambia.

## Lo que este ticket **no** demuestra

- **No demuestra que el fallback sea inútil.** Demuestra que **no captura margen** con este banco,
  este juez y este protocolo de 7 folds. Puede seguir sirviendo para otra cosa: los desvíos caen de
  22 a 10, y reducir el número de escaladas es en sí un ahorro.
- **No demuestra que otro umbral lo arregle.** El umbral se elige por fold maximizando la nota de
  entrenamiento, que es el protocolo correcto; si el óptimo en entrenamiento no generaliza, eso es
  un hallazgo sobre el tamaño del banco, no sobre el umbral.
- **No toca la paridad exacta** del ADR 0031 (`assert_eq!` con la constante). Esa propiedad es del
  código y sigue cumpliéndose: con la tabla vacía, `elige()` devuelve el defecto.

## Reproducir

```bash
cargo test -p hecate_node --test four_metrics metrica_17 -- --nocapture
```

Los dos tests corren en el mismo binario y en el mismo proceso: la única diferencia entre sus dos
salidas es la matriz de notas.
