# Sharding de expertos y compresión de caché KV

## Qué es medido y qué no

| Dato | Naturaleza | Evidencia |
| --- | --- | --- |
| Estabilidad de la afinidad de sesión | **medido** | 300–500 sesiones, cambios de topología |
| Disrupción mínima al quitar un nodo | **medido** | sólo se mueven las sesiones del nodo retirado |
| Tronco replicado en el plan de referencia | **medido** | `moe_sharding::audit` sobre `MoEProfile::olmoe` |
| Factor de compresión de la caché KV | **medido** | se calcula sobre el búfer codificado, no con una fórmula |
| Error de reconstrucción | **medido** | RMSE y máximo absoluto sobre un vector de prueba |
| **Tráfico cero con OLMoE en dos contenedores** | **no medido** | sin Docker, sin pesos y sin dos máquinas |
| Calidad de generación con la KV cuantizada | **no medido** | requiere un modelo cargado y una evaluación |

La última fila es la importante: el criterio original de la fase pedía cargar OLMoE en dos nodos
y verificar cero bytes entre ellos con un contador de red. **Eso no se ha hecho.** Lo que se ha
verificado es la propiedad del reparto que hace posible ese cero.

## Las dos condiciones del tráfico cero

```text
  condición 1: tronco replicado en todos los nodos
      → el camino denso nunca necesita a otro nodo

  condición 2: la sesión se fija a un nodo (rendezvous)
      → la misma conversación no salta de máquina

  juntas: durante la decodificación no hay inferencia entre nodos
```

Una sola no basta, y por eso se prueban por separado: un plan con el tronco replicado pero sin
afinidad sigue saltando de nodo en cada turno de la conversación; una afinidad perfecta sin
tronco replicado obliga a pedir el tronco al vecino.

## Afinidad de sesión: módulo frente a *rendezvous*

| Operación | `hash % n` | *rendezvous* |
| --- | --- | --- |
| Quitar 1 nodo de 3 | ~2/3 de las sesiones se mueven | sólo las de ese nodo (~1/3) |
| Añadir 1 nodo a 3 | ~3/4 de las sesiones se mueven | sólo las que el nuevo nodo gana |
| Reparto equilibrado | sí | sí (verificado: todos los nodos reciben > 100 de 600) |

Medido sobre 500 sesiones con tres nodos: al quitar uno, `remove_node` devuelve exactamente las
sesiones que ese nodo tenía —el test compara el conjunto contra el recuento previo— y al añadir
uno, se mueven menos de la mitad.

## Compresión de la caché KV

| Magnitud | Valor |
| --- | --- |
| Bloque | 32 valores |
| Representación | 1 byte por valor + 4 bytes de escala |
| Bytes originales por bloque | 128 (`f32`) |
| Bytes codificados por bloque | 36 |
| **Factor de compresión** | **3,56×** |
| Error relativo del RMSE | **< 1 %** (el test falla si lo supera) |
| Error absoluto máximo | **< 0,01** en el vector de prueba |

El factor se calcula con `QuantizedKv::compression_ratio`, que usa el tamaño real del búfer
codificado. Si mañana se añade un codificador de entropía encima, la cifra sube y el mismo test
la comprueba: no hay un número escrito a mano en ningún sitio.

**Lo que no se implementa:** el codificador aritmético de *CacheGen*. Exige un modelo entrenado
sobre la distribución real de las cachés. Se documenta la ausencia en vez de etiquetar un
codificador genérico con ese nombre.

## Reproducirlo

```bash
cargo test -p mesh_router session_hash
cargo test -p mesh_worker-net kv_cache
cargo test -p mesh_scheduler moe_sharding
cargo test -p mesh_orchestrator --test zero_traffic
```

## Lo que este benchmark no demuestra

- **Que el tráfico sea cero con un modelo real.** Se demuestra que el nodo no tiene a quién
  pedir nada y que la sesión no se mueve. Un contador de red sobre OLMoE en dos contenedores es
  el experimento que falta, y necesita Docker.
- **Que la KV cuantizada no degrade la generación.** El error de reconstrucción es pequeño en
  norma, pero la relación entre ese error y la perplejidad depende del modelo.
- **Que el reparto de expertos sea el óptimo.** El planificador ya existía; esta fase añade su
  auditoría, no un planificador mejor.
