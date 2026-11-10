# Acta de la fase 2 · `calidad_del_banco` con el juez vigente (T19–T28)

- **Ronda**: 90
- **Fase**: 2 de 8
- **Tickets**: 10 (T19–T28), todos `cerrado`
- **Estimado**: 7 h · **Real**: 2,0 h
- **Generaciones nuevas**: **0** (R124)

## Lo que se hizo

Re-medir el ítem con el instrumento que R84 exige desde el ADR 0113. **840 respuestas re-puntuadas,
ningún modelo arrancado.**

## Los artefactos

| ticket | estado | artefacto | qué es |
| --- | --- | --- | --- |
| **T19** · el instrumento declarado | `cerrado` | [`instrumento-calidad-v90.md`](instrumento-calidad-v90.md) | los tres componentes, sus pesos y por qué `puntuar_tanda` |
| **T20** · re-puntuar 840 respuestas | `cerrado` | [`measure-calidad-v90.py`](../../scripts/measure-calidad-v90.py) | 0 generaciones, 140 tareas × 6 células |
| **T21** · la nota por célula y por tarea | `cerrado` | [`notas-v90.json`](../../examples/notas-v90.json) | 140 tareas × 6 células, con la ganadora y su coste en tokens |
| **T22** · la política activa, antes y después | `cerrado` | [`politica-activa-v90.md`](politica-activa-v90.md) | por qué el ítem lee `qwen2.5-3b` y no la mejor |
| **T23** · contraste de P1 | `cerrado` | [`contraste-p1-v90.md`](contraste-p1-v90.md) | **P1 falsada**: la nota baja |
| **T24** · el A/B de los dos jueces | `cerrado` | [`ab-jueces-v90.md`](ab-jueces-v90.md) | intercalado sobre las mismas respuestas |
| **T25** · ¿cambia el orden? | `cerrado` | [`orden-celulas-v90.md`](orden-celulas-v90.md) | 4 de 6 puestos cambian; `llama-3.2-3b` pasa a primero |
| **T26** · ¿y si la nota baja? | `cerrado` | [`nota-que-baja-v90.md`](nota-que-baja-v90.md) | baja, y se publica la bajada (R11) |
| **T27** · el artefacto con los dos deltas | `cerrado` | [`calidad-v90.json`](../../examples/calidad-v90.json) | `delta_instrumento` −0,038 · `delta_sistema` 0,0 |
| **T28** · consolidar | `cerrado` | [`fase-2-closures-v90.md`](fase-2-closures-v90.md) | este acta |

Las notas agregadas por célula y categoría se leen además en
[`notas-v90.md`](notas-v90.md), que explica el volcado; el artefacto formal de T21 es el JSON.

## El resultado que decide la ronda, y va en contra de la premisa

| | nota | puntos |
| --- | ---: | ---: |
| con el instrumento retirado (lo que la fórmula usaba) | 0,5645 | — |
| con el instrumento vigente | **0,5265** | **−0,152** |

**La nota baja. P1 se falsa por los dos lados:** no llega a 0,62 y cruza el criterio de falsación de
0,60.

**El §0.3 del prompt adelantaba +0,0759.** El signo real es el contrario (−0,0380), y la causa está
medida: el `0,6404` del enunciado sale de `pool-v81.json`, que midió **50 tareas** —`matematicas` 20 +
`codigo` 20 + `conocimiento` 10, **3 de 7 categorías**— **y además sin calibración**, porque
`measure-specialist-v81.py` llama a `puntuar_una`. La caída de 50 a 140 es de ~0,15 en cinco de seis
células, y quitar la calibración vale otros +0,1514 sobre esta célula: **no es muestreo, son dos
reducciones de la misma magnitud en la misma dirección.**

| la misma célula, el mismo juez | tareas | calibración | nota |
| --- | ---: | --- | ---: |
| `puntuar_una` (como `measure-specialist-v81.py`) | 50 | no | 0,6384 |
| `puntuar_tanda` sobre la muestra parcial | 50 | sí | 0,6946 |
| `puntuar_tanda` sobre el banco entero — **el ítem** | 140 | sí | **0,5265** |

Restan **+0,0020** entre el `0,6384` reproducido y el `0,6404` declarado, compatibles con un volcado
de respuestas anterior al actual.

## Lo que la fase encontró y el enunciado no traía

### 1 · Los dos jueces no coinciden en nada: κ = 0,0149

Sobre las **mismas 840 respuestas**, el juez de embeddings y el de tres componentes:

| medición | valor |
| --- | ---: |
| coinciden en qué célula gana | **32 de 140** (0,2286) |
| **κ de Cohen** | **0,0149** — acuerdo a nivel de azar |
| Pearson de las notas | 0,4887 — moderado |
| tareas donde cambia la ganadora | **108 de 140** |

**El juez viejo elige `qwen2.5-3b` en 64 tareas; el vigente, en 17.** «Retirado» se queda corto como
palabra: **el ítem estaba respondiendo otra pregunta.** Detalle en [`ab-jueces-v90.md`](ab-jueces-v90.md).

### 2 · La calibración es de tanda y cambia el número

`puntuar_una` sin calibración reparte su 20 % entre corrección y razonamiento y da **0,4870**. Con
`puntuar_tanda` y las confianzas declaradas da **0,5265**. Las 840 respuestas traen su `confianza`: no
usarla habría sido tirar un dato y publicar una nota que no es la del juez.

### 3 · La política activa pierde en 6 de 7 categorías

| categoría | mejor | nota |
| --- | --- | ---: |
| código · conocimiento · creatividad · depuración · matemáticas · uso de herramientas | **`llama-3.2-3b`** | 0,3593 – 0,7802 |
| razonamiento | `qwen2.5-3b` | 0,5650 |

**El sistema corre la célula que gana en una sola categoría.** Y `qwen2.5-3b` falla en razonamiento
(0,3634) mientras su corrección es la segunda mejor: el juez de coseno no podía ver esa diferencia.

### 4 · El margen de +1,74 que el enunciado contaba no existía

Era el margen de un número medido con el instrumento equivocado. Corregirlo **cuesta** 0,15 puntos.

## Lo que la fase NO hace, y por qué

**No cambia la política activa a `llama-3.2-3b`**, aunque subiría el ítem a 0,6180 (+0,37 puntos):

- es un cambio de **sistema**, y R138 exige publicarlo separado del cambio de instrumento;
- `llama-3.2-3b` gasta **41,3 tokens** frente a 20,2 y su `p50` es **4 910,7 ms** frente a 2 859,1:
  empeoraría dos ítems de eficiencia (0,09 de peso) y eso hay que medirlo;
- la política de la ronda es la **consulta adaptativa** (fase 4), no sustituir una constante por otra.

Queda anotado como la decisión que la fase 5 tiene delante, con su cifra a favor y su cifra en contra.

## La puerta

`scripts/measure-calidad-v90.py` es un paso declarado de la fase y se ejecuta en el preflight de la
fase 2. **No añade paso a `verify.sh`**: su artefacto lo lee `--solo-fuente-vigente`, y un paso que
ejecuta un script sin comparar nada sería un verde que no comprueba (R1).

## Los dos defectos que la puerta encontró, y ninguno estaba en el código nuevo

La puerta rechazó esta fase **dos veces**, por dos motivos distintos y los dos legítimos.

### 1 · El paso 4: dos tests del corpus en rojo

```
2 failed, 913 passed in 815.02s
  test_el_manifiesto_versionado_coincide_con_el_arbol
  test_el_entrenador_lee_el_manifiesto_fijo
```

El commit de la fase 1 (`f46fd74`) llevaba `examples/ncm-corpus-split.json` regenerado para 708
documentos. El commit siguiente —la corrección de R135— **añadió un `.md`** (el ADR 0179) y no volvió
a lanzar la cascada. Resultado: 709 documentos en el árbol y un split que decía 708.

El propio test lo dice: *«si esto falla, alguien añadió documentos sin regenerar el split»*. Tenía
razón, y el defecto no era del código: era de **orden de operaciones**. La cascada de cifras se lanza
*después del último `.md`*, y eso incluye los `.md` que se añaden en un commit de corrección. Cuesta
una corrida de 13,5 min de `pytest` descubrirlo.

### 2 · El paso 114: R135 en rojo (`f46fd74`)

Documentado en el [ADR 0179](../../docs/adr/0179-control-corregido-por-su-artefacto.md) y en el acta
de la fase 1. Se corrigió el control, no el tablero.

### Lo que los dos tienen en común

**Ninguno de los dos defectos estaba en el trabajo de la fase.** El código de medición era correcto a la
primera; lo que falló fue la contabilidad: un control que codificaba el enunciado (R135) y un artefacto
derivado que no se regeneró (el split). Es exactamente lo que la ronda 87 llamó *«un control que existe
y no gobierna»*, aplicado al andamio en vez de a la métrica.

Y el tercero, encontrado al arreglar el segundo: `check-rules.py` resolvía el ledger con la ruta de la
ronda **89**. Durante toda la ronda 90 los pasos 127 a 132 validaron el libro de la ronda anterior.
Está en el [ADR 0180](../../docs/adr/0180-per-round-controls.md).
