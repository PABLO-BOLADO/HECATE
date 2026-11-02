# Prompt 66 · T1 — Baseline: lo que hay, medido antes de tocar nada

> El prompt 66 decía que `verify.sh` podía estar en **23/23 o 24/24** y pedía confirmarlo. Se
> confirma: son **23**, y estaba en verde. Lo que **no** estaba en verde era el árbol: quedaban once
> ficheros sin commitear del ticket 3 del prompt 65, y el recuento de tests publicado era de antes de
> la implementación de Thompson Sampling.

## 1 · Las cinco puertas

| puerta | resultado |
| --- | --- |
| `bash scripts/count-tests.sh` | verde — recalcula `examples/metrics.json` |
| `python scripts/check_metrics.py` | **Cifras alineadas en STATUS, README, CITATION, CHANGELOG y roadmap.** |
| `python scripts/check_versions.py` | **Versión alineada…: 3.9.0-rc2** |
| `python scripts/check-rules.py` | **las 12 comprobaciones en verde** |
| `python scripts/check-release-gate.py` | **puerta de release en verde.** |
| `bash scripts/verify.sh` | **23/23 — TODO EN VERDE** |

## 2 · Los cuatro números

Medidos con `metrica_27_tesis` sobre `examples/emergence-raw-v2.json` (840 respuestas reales,
140 tareas, 6 células) y el juez **activo** (`EmbeddingJudge`), sin volver a llamar a ningún modelo:

| nombre | valor | de dónde sale |
| --- | ---: | --- |
| `constante` | **0,5645** | `qwen2.5-3b`, la mejor célula por media |
| `utility_matching` | **0,5282** | `metrica_21` / `metrica_23`: la política del ADR 0027 |
| `oráculo` | **0,6154** | `metrica_26` / `metrica_27`: la mejor célula **por tarea** |
| `organismo_actual` | **0,5645** | `metrica_27`: `ODAR`, la política que corre en producción |

Margen disponible: **+0,0509**. Y el dato que el baseline anterior no tenía: **`organismo_actual` es
literalmente igual a `constante`**, no «casi». `ODAR` elige `qwen2.5-3b` en las 140 tareas (0
desvíos) porque ordena por `mu − λσ`, que no depende de la tarea.

## 3 · Las capacidades activas

| capacidad | estado | evidencia |
| --- | --- | --- |
| juez por embeddings | **activo en el camino** | `metrica_24`: 0,5645 frente a 0,4578 del ciego |
| cascada conformal | **activa, opt-in** | `--cascade-conformal <α>`; `/v1/metrics` → `cascade_conformal: null` sin observaciones |
| Thompson Sampling | **implementado, apagado por omisión** | `--routing-policy thompson`; `/v1/metrics` → `routing_policy` |
| `ODAR` (`mu − λσ`) | **activo, y por omisión** | `calidad_ajustada_de` en `ingress.rs`; 0 desvíos en 140 tareas |
| NCM como compresor | cerrada (regla 6) | 2,717 bits/byte sobre los 16 documentos de `examples/ncm-test-manifest.txt` |
| tokenizador, isotónica, speculative | existen, fuera del camino | — |

## 4 · Las cifras publicadas

```console
$ bash scripts/count-tests.sh
  version               3.9.0-rc2
  next_version          3.9.0
  rust_tests            1303
  rust_tests_ignored    6
  rust_tests_run        1297
  python_tests          776
  verify_steps          23
  verify_steps_no_rust  15
  docs_count            246
  adr_count             40
  quality_bench_tasks   140
```

El prompt decía «1302 tests Rust + 776+ Python, 243 docs, 39 ADR». Las tres primeras difieren porque
el prompt 65 cerró después de escribir su propio enunciado: `metrica_27_tesis` añade 1 test de Rust,
los documentos del prompt 66 añaden 3 y el ADR 0042 es el número 40.

## 5 · Lo que el baseline encontró roto

Tres cosas, y las tres se arreglaron **antes** de tocar la tesis:

1. **Once ficheros sin commitear** del ticket 3 del prompt 65 (todo Thompson Sampling). El árbol no
   estaba limpio: la regla 5 se había incumplido y nadie lo miró.
2. **`examples/metrics.json` publicado con cifras viejas**: `rust_tests` decía 1302 con 1303
   definidos. Un `verify.sh` lanzado en ese estado habría fallado en el paso 15.
3. **El manifiesto congelado del corpus** pasó de 244 a 246 documentos al añadir los dos documentos
   de este prompt, y `test_el_entrenador_lee_el_manifiesto_fijo` falló con `assert 244 == 246`. **Es
   el gate funcionando**: añadir documentación no puede mover el conjunto de validación, y si lo
   mueve, alguien tiene que regenerar el split a mano y volver a medir. `build-corpus-split.py` lo
   regeneró con 206 / 24 / 16.

El primero de los tres es el que importa: se detectó porque el baseline se ejecutó **antes** de
codificar, no después.

## 6 · Lo que este baseline NO dice

- **No dice que la tesis esté viva.** Dice que el organismo **empata** con el 0,5645 de la constante,
  y `metrica_27_tesis` añade el matiz que faltaba: no es un empate afortunado, es que `ODAR` elige lo
  mismo.
- **No dice que las capacidades activas sirvan.** Tres de las cinco filas de §3 son mecanismos que
  existen y no han movido ningún score: Thompson Sampling es el caso claro.
- **No fija el resultado de T8.** Este documento se escribió antes de la medición; el veredicto está
  en [`thesis-v39.md`](../benchmarks/thesis-v39.md) y no se toca desde aquí.
