# ADR 0036 · El estado del organismo en la `v3.10.0`

> Lectura obligatoria antes de etiquetar cualquier release. Si este documento contradice a un
> informe de benchmarks, gana el informe y hay que corregir este documento.

- **Estado:** aceptado
- **Fecha:** 2026-11-XX
- **Sustituye a:** nada. Es el mapa de lo que los ADR 0031–0035 dejaron.
- **Puerta asociada:** `scripts/check-release-gate.py`, paso 20 de `verify.sh`.

---

## Las tres grietas estructurales, y cómo quedan cerradas

Tres releases seguidos se rompieron de la misma forma, y ninguna puerta lo veía. Cada grieta tiene
ahora un mecanismo que falla en `verify.sh` cuando se vuelve a abrir.

### 1. El corpus del NCM derivaba entre releases

**El síntoma.** La cifra del NCM es *bits por byte* sobre un conjunto de documentos. Añadir un
documento la cambia sin que nadie toque el codificador. Se midió **tres veces en un solo prompt**:
2,666 (13 documentos) → 2,678 (14) → 2,720 (16). Las tres cifras eran correctas y ninguna era
comparable con las otras.

**El cierre.** `examples/ncm-test-manifest.txt` congela 16 rutas y `particion_de()` pasa a ser la
única fuente de verdad del reparto: lo congelado es `test`, lo demás cae en `train` aunque su cubo
dijera otra cosa. Un documento nuevo **no puede** entrar en `test` salvo que alguien edite el
manifiesto a mano, y hay un test que lo comprueba barriendo todos los cubos.

**La puerta.** `scripts/check-release-gate.py` exige que todo documento que publique una cifra en
bits/byte cite el manifiesto o esté exento con una razón escrita. Encontró **seis** documentos sin
declaración y el ADR 0035 fuera del índice la primera vez que se ejecutó.

### 2. El sufijo de versión rompía el cálculo de la siguiente

**El síntoma.** `count-tests.sh` derivaba la versión siguiente con un `awk` que asumía `X.Y.0`, y
tenía un guardián `[[ "$NEXT_VERSION" =~ ^[0-9]+\.[0-9]+\.0$ ]]` que **no podía fallar** porque
actuaba sobre su propia salida. `-rc1` funcionaba por casualidad; `-rc.1` lo rompía. Y
`check_versions.py` no validaba el formato de la versión en ningún sitio.

**El cierre.** El cálculo separa `BASE_VERSION` de `SUFIJO` explícitamente, `check_versions.py`
valida el formato como primera comprobación, y 15 tests ejecutan el bloque real de bash extraído
del script.

**La puerta.** El paso 4 de `verify.sh` sigue siendo el que compara versiones; el paso 20 añade la
coherencia de lo publicado.

### 3. El juez no decía qué medía

**El síntoma.** `MockEvaluator` documentaba su fórmula y no su límite. Tres releases optimizaron
contra él creyendo que medía corrección, cuando mide plausibilidad.

**El cierre.** El tipo declara lo que mide, y `PoliticaDeRepartoConReferencia` impide que una nota
sin referencia se haga pasar por una con referencia.

**La puerta.** Tres tests de `judge_semantics.rs` fallan si la declaración desaparece.

## Lo que está medido y se puede citar

| Cifra | Valor | Dónde |
| --- | ---: | --- |
| Fidelidad del juez oficial (`EmbeddingJudge`) | `R² = 0,0372` | `docs/benchmarks/judge-embedding.md` |
| Loro que repite el enunciado | 0/140 con el juez nuevo · 140/140 con el viejo | ADR 0033 |
| Mejor célula constante | `qwen2.5-3b`, **0,5645** | `docs/benchmarks/policy-confidence-intervals-v2.md` |
| Margen real del oráculo | **0,0509** | ídem |
| Fallback con el juez viejo | **−6,0 %** del margen capturado | `docs/benchmarks/fallback-final-v3.md` |
| Fallback con el juez nuevo | **−1,6 %** | ídem |
| Política con referencia | **+49,9 %** del margen | `docs/benchmarks/fallback-con-referencia.md` |
| NCM sobre el manifiesto congelado | **2,720 bits/byte**, +22,2 % sobre bz2 | `docs/benchmarks/ncm-corpus-frozen.md` |
| Cobertura emergente | **+3 tareas** con el juez nuevo (era +17) | ADR 0035 |

## Lo que está abierto, y no se disimula

### El fallback no captura margen por sí mismo

Medido con los dos jueces, el signo no cambia. El `+49,9 %` de la política con referencia **no viene
de los desvíos**: con el umbral por omisión no desvía en ninguna de las 70 tareas medidas. Viene de
elegir qué célula es la constante con un instrumento que compara contra la respuesta correcta.

**Consecuencia que hay que decir en voz alta:** el mecanismo de desvío no ha demostrado aportar
nada en ningún escenario medido. No se retira porque la paridad exacta con la constante es una
propiedad probada y porque retirarlo sin sustituto dejaría el reparto en una constante fija.

### La regla de evidencia trata «no hay información» como «hay información en contra»

`Evidencia::registrar_puntuaciones` cuenta un empate como no-victoria. Con un juez tipo Jaccard, dos
células que fallan la tarea sacan las dos `0,0`, el empate abunda y la evidencia nunca alcanza el
mínimo de 8 victorias sin derrota que exige el umbral de 0,90. Efecto medido: **0 desvíos con la
matriz de referencia en las 70 tareas**.

No se arregla aquí porque cambiar el tratamiento del empate cambia el significado de toda la tabla
de evidencia del ADR 0031 y exige su propia medición. Queda como condición de reapertura.

### La NCM sigue siendo un compresor de bytes, no un motor de lenguaje

El ADR 0025 cerró esa puerta y nada de lo medido desde entonces la ha reabierto. Toda la línea de
trabajo de la NCM es compresión y predicción local.

## Condición de reapertura de este ADR

Se reabre si:

- Se cambia el tratamiento del empate en `Evidencia` y la política pasa a desviarse. Entonces hay
  que re-medir el `%_margen_capturado` con los dos jueces y actualizar esta tabla.
- Se regeneran las respuestas del banco, con lo que la matriz de notas cambia de orden y todas las
  cifras de la tabla de arriba dejan de ser comparables.
- Aparece una referencia por petición en producción, que es lo que haría desplegable la política con
  referencia en vez de una cota superior medida sobre el banco.
