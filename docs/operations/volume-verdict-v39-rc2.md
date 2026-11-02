# Veredicto de volumen de la `v3.9.0-rc2`

> Ticket 10 del prompt 66. El criterio de salida del ticket pedía este documento y el tag. El
> documento está; el tag se emite después de volver a pasar `verify.sh`, que es lo que la `rc1` no
> hizo y le costó cuatro tests rojos en `main`.

## 1 · La decisión

| resultado de T8 | versión | ¿por qué? |
| --- | --- | --- |
| tesis confirmada | `v3.9.0` | la primera vez desde `v3.6.0` que la barra se movería |
| tesis no confirmada | `v3.9.0-rc2` | estado limpio, tesis pendiente |
| **tesis falsada** | **`v3.9.0-rc2`** | **es el caso** — y el release siguiente se reenfoca a `v4.0.0` sin enrutado |

`metrica_27_tesis` da **FALSADA**: `utility_matching` pierde 6,4 % pagando 32 % más tokens, y `ODAR`
elige la misma célula en las 140 tareas. El análisis completo está en
[`docs/benchmarks/thesis-v39.md`](../benchmarks/thesis-v39.md) y la decisión en el
[ADR 0042](../adr/0042-thesis-v39.md).

**No es `v3.9.0`.** La tesis no se demostró, y publicar un release final con la frase central sin
demostrar sería exactamente lo que las once reglas existen para impedir.

## 2 · Los 10 tickets

| # | ticket | estado | dónde |
| :-: | --- | --- | --- |
| 1 | Baseline y puertas | **hecho** | `prompt66-baseline.md`; 5 puertas verdes, `verify.sh` 23/23 |
| 2 | Estado de los 8 tickets del P65 | **hecho** | `prompt66-p65-gaps.md`; T2/T4/T6/T13-15 **no existen** |
| 3 | KV cache 2024-2025 | **hecho** | `docs/research/17-kv-cache-2024-2025.md`, 7/7 verificados |
| 4 | Heterogéneo 2024-2025 | **hecho** | `docs/research/18-heterogeneous-2024-2025.md`, 5/5, Splitwise intacto |
| 5 | Cascadas 2023-2025 | **hecho** | `docs/research/19-cascades-2023-2025.md`, 5/5 |
| 6 | Híbrido #1 | **falsado con medición** | `hybrid-1-v39.md`: la constante es la mejor **y** la más barata |
| 7 | Híbrido #2 | **matizado con medición** | `hybrid-2-v39.md`: +0,0437 de score, tokens imposibles |
| 8 | **La tesis** | **falsada** | `thesis-v39.md` + `metrica_27_tesis` |
| 9 | Progreso y ADR | **hecho** | 37,56 → **37,06**; `docs/adr/0042-thesis-v39.md` |
| 10 | Release | **este documento + tag** | `v3.9.0-rc2` |

**10 de 10.** Ninguno cerrado con «no aplica»: los cuatro que no produjeron una mejora produjeron una
**falsación con su cifra**, que es la otra salida que el prompt admite.

## 3 · Lo que la versión contiene, con su número

| pieza | cifra | dónde se mide |
| --- | --- | --- |
| `metrica_27_tesis` | constante 0,5645 · `utility_matching` 0,5282 · oráculo 0,6154 · **FALSADA** | `four_metrics.rs` |
| `metrica_28_hibridos` | híbrido 1 falsado · híbrido 2 **+0,0437** con **+12,7 tokens** | `four_metrics.rs` |
| `hybrid_policy` | 8 tests | `mesh-router` |
| juez por embeddings | **+0,1068 pts, −51,3 % tokens**, p50 4911→2859 ms | `metrica_24` |
| NCM | **2,717 bits/byte** frente a 3,493 de bz2, sobre los 16 documentos de `examples/ncm-test-manifest.txt` | `ncm-entropy-final-v2.md` |
| progreso real | **37,06 %** (antes 37,56) | `real-progress.md` |

## 4 · Los tickets que no se implementan, y por qué

El prompt 66 pregunta por los que quedan sin intentar. No hay ninguno de los 10, pero **hay cuatro de
prompts anteriores que se cierran aquí**:

| ticket heredado | por qué no se implementa |
| --- | --- |
| P65 T2 · Conformal Alignment | construye un router; el ADR 0042 cierra la línea |
| P65 T4 · R2-Pareto | ídem, y el híbrido 1 ya probó la variante con coste: falsada |
| P65 T6 · Early Exit | ídem |
| P65 T13-T15 · híbridos | ídem; los dos que sí se podían medir son T6 y T7 de este prompt |

Y uno que **no se cierra pero se bloquea**: P65 T5 (dificultad como *feature* del perfil). La señal
existe en Python (`perplejidad_ncm`) y su AUC es **0,4991**: añadirla al perfil sería añadir una
columna que no discrimina, y regenerar los perfiles de las 6 células para eso no se justifica.

## 5 · Lo que este release NO es

- **No es `v3.9.0`.** La tesis no se demostró.
- **No dice que el organismo no sirva.** Dice que **enrutar por perfil con células estáticas no bate
  a la constante**, y que el tejido tiene una célula dominante en las tres dimensiones.
- **No dice que el hardware esté desbloqueado.** Fase 2 al **0,0 %**, cuatro ceros medidos. Es el
  motivo por el que el release siguiente (`v4.0.0`) puede reenfocarse sin tocar el enrutado.
- **No cierra el proyecto.** Cierra una línea de trabajo, con una condición de reapertura escrita y
  comprobable: una señal por tarea que exista **antes** de la respuesta. De las tres candidatas, una
  ya está falsada (`perplejidad_ncm`, 0,4991) y dos siguen abiertas.
