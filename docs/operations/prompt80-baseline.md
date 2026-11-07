# Baseline de la ronda 80 · `v4.2.1` → `v4.3.0`

- **Fecha:** 2026-11-07
- **Ticket:** T1
- **Reglas:** R0, R2, R38, R51, R82
- **Reproducir:** los comandos de cada fila, en el orden en que aparecen

## 1 · Los ocho números

| # | cifra | valor | comando |
| --- | --- | ---: | --- |
| 1 | versión declarada | **`4.2.1`** | `git describe --tags` |
| 2 | commit publicado | **`3f5b6f9`** | `git rev-parse HEAD origin/main` |
| 3 | capacidad vigente | **74,41 %** | `python scripts/compute-capacity.py --quiet` |
| 4 | delta de sistema (R38) | **+2,76** | `python scripts/check-capacity-delta.py --json` |
| 5 | pasos de la puerta | **63** | `bash scripts/verify.sh` |
| 6 | tests Rust | **1374** (1368 por defecto) | `bash scripts/count-tests.sh` |
| 7 | tests Python | **829** | ídem |
| 8 | documentos / ADR | **462 / 104** | ídem |

`git status --porcelain` vacío antes de tocar nada (R5). `audit-tickets.py`: **151 tickets, 0
huérfanos, 4 abiertos con dueño**.

## 2 · El estado del arte del sistema, medido hoy

### 2.1 · Qué existe

| pieza | estado | dónde |
| --- | --- | --- |
| plano de control | 10 crates, Rust + Tokio | `crates/core/` |
| plano de datos | Python + PyTorch | `python/hecate/` |
| contrato | Protobuf, `DataPlane` + `Telomerase` | `proto/hecate.proto` |
| transportes | TCP, UDP, QUIC, WiFi, Bluetooth, móvil | `crates/core/mesh-worker-net/src/` |
| caché KV comprimida | cuantización por bloques, medida | `kv_cache.rs` |
| juez | `EmbeddingJudge` (all-MiniLM-L6-v2) | `python/hecate/runtime/embedding_judge.py` |
| bancos | 2 ciegos sellados + 7 heredados | `examples/banco-ciego-*-v79.json` |
| pool | 6 células, 840 respuestas medidas | `examples/emergence-raw-v2.json` |

### 2.2 · Qué **no** existe, y es lo que mide esta ronda

La búsqueda es literal y su resultado vacío es el hallazgo:

```bash
grep -rln 'hypothesis\|blackboard\|consensus\|state_sync\|Broadcast' crates/core/*/src/*.rs
# (sin resultados)
```

**Cero capas de comunicación entre células.** No hay `EstadoCelula`, no hay pizarra, no hay
consenso, no hay petición de revisión entre pares. El «tejido» que se mide en
`measure-collective-intelligence.py` es, literalmente, **una función de Python que compone
respuestas ya medidas** — un *job queue* con un router delante.

Eso no invalida lo medido; **explica por qué no se manifestó la superioridad por intersticio**: el
intersticio no estaba implementado.

## 3 · La pregunta de la ronda, y la que no se vuelve a hacer

**No se vuelve a medir** «¿el tejido acierta más en la misma tarea con el mismo umbral?». R58 lo
prohíbe y el resultado ya está publicado: `artefacto` con dos bancos ciegos
([ADR 0104](../adr/0104-fragile-or-artifact.md)).

**Se mide**, por primera vez, **cuánto de la superioridad se manifiesta en cuatro ejes**
([ADR 0111](../adr/0111-superiority-by-construction.md)):

| eje | métrica | parte de la superioridad |
| --- | --- | --- |
| capacidad | tareas que el tejido resuelve y ninguna célula con 5 muestras | intersticio |
| cobertura/coste | tareas resueltas por unidad de cómputo | suma |
| coherencia | cómputo utilizado / cómputo disponible | suma |
| versatilidad | categorías y formatos donde el tejido gana | suma |

## 4 · Predicción escrita antes de medir

**Es la parte del baseline que se puede falsar, y por eso se escribe.**

1. **Coherencia: `no manifiesta` hoy, y sin necesidad de medir.** Con 6 células y una sola elegida
   por tarea, `cómputo_utilizado / cómputo_disponible ≤ 1/6 = 0,167`, por debajo del 0,3 que R80
   marca como «es un router». **Predicción: 0,167.**
2. **Capacidad: `manifiesta parcial`.** El banco compuesto ya resuelve 3 de 50 y 1 de 59 con la
   célula en 0, pero el control negativo empata: la mitad del efecto no es atribuible.
3. **Cobertura/coste: `no manifiesta`.** Gastar 6× el cómputo para el mismo recuento es negativo por
   aritmética.
4. **Versatilidad: `manifiesta parcial`.** El pool cubre 7 categorías; la célula única cubre 5 de 7
   con el mismo umbral. Se espera **1 categoría** de diferencia, por debajo del umbral de 2.
5. **Tras implementar las 5 capas, la coherencia sube por encima de 0,3** porque el consenso y la
   autocorrección **obligan** a consultar a más de una célula. Predicción: **≥0,35**.

Si la medición contradice alguna, se publica la contradicción — no se ajusta la predicción.
