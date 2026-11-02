# ADR 0053 — La vía B se falsa con inferencia real, y B1/B3 atacan el cuello equivocado

- **Estado**: aceptado
- **Fecha**: 2026-11-02
- **Versión**: `v4.0.0` → `v4.1.0`
- **Cierra**: `B1` (splitwise), `B2` (batch), `B3` (pipeline), `B4` (medir vía B)
- **Medición**: [`route-b-real-v41.md`](../benchmarks/route-b-real-v41.md)

## Contexto

La vía B pedía `score ≥ 0,5645` con `p50 ≤ 1430 ms` con dos nodos. Se midió **por primera vez con
inferencia real** (`llama-server` 0.7.0-dev y el `qwen2.5-3b` de 2 104 932 768 B, el mismo que produjo
el 0,5645 del banco):

| configuración | p50 | p95 |
| --- | ---: | ---: |
| 1 nodo, 16 hilos | 2294 ms | 2410 ms |
| 2 nodos, 8+8 hilos | **2186 ms** | 2387 ms |
| Δ | **−4,7 %** (IC95 [−169, −23] ms) | −1,0 % |

La ganancia es **real** —el intervalo no cruza el cero— y es **cuatro veces menor** que el 30 % que la
vía pedía, y el p50 queda a **756 ms (+53 %)** del objetivo.

## Decisión

### 1 · `B4` se cierra falsado

`p50 = 2186 ms > 1430 ms`. No hace falta medir el score: con la condición de latencia incumplida, la
vía B no se cumple por mucho que el score subiera.

### 2 · `B2` (batch round-robin) se declara **medido**, no pendiente

El round-robin con dos en vuelo es exactamente lo que la medición ejecuta. Su resultado es el −4,7 %.

### 3 · `B1` (splitwise) y `B3` (pipeline) se **eliminan**: atacan el cuello equivocado

Los dos reparten **trabajo de CPU** entre los dos nodos. La medición demuestra que el cuello **no es la
CPU**:

> dos servidores con 8 hilos cada uno no superan a uno con 16 por más del 4,7 %, y consumen el doble de
> memoria. Si el cuello fuese la aritmética, repartirla habría dado cerca del doble; da un 5 %.

El recurso escaso es el **ancho de banda de memoria**: cada token generado recorre los 2,1 GB del
modelo, y dos instancias en la misma máquina comparten la misma DRAM. Repartir CPU sobre un cuello de
memoria da exactamente lo que se ha medido.

Por tanto `B1` y `B3` no se implementan. No es que sean difíciles: es que su hipótesis —«repartir el
cómputo baja el p50»— **está medida y es falsa en este hardware**.

### 4 · Lo que sí quedaría, y no es un ticket de este proyecto

La única forma de superar un cuello de **ancho de banda de memoria** es tener **más memoria con su
propio ancho de banda**: dos máquinas. Eso es la vía C, no la B.

## Consecuencias

- **Lo que se gana**: la vía B deja de ser un pendiente con nombre y pasa a ser una medición con
  cifra. Y el motivo del fallo está identificado (memoria, no CPU), que es lo que permite decidir qué
  hacer en vez de reintentar variantes.
- **Lo que se pierde**: la esperanza de que dos procesos en un portátil sean un clúster. Se pierde con
  número.
- **Riesgo asumido**: en dos máquinas reales la conclusión podría cambiar, porque ahí sí se duplica el
  ancho de banda. Se declara como condición de reapertura, y es lo que la vía C mide.

## Condición de reapertura

`B1` y `B3` vuelven **solo** si existen dos máquinas físicas y la medición de `B4` sobre ellas da un
p50 que supere el 1430 ms **sin** repartir cómputo. Con el cuello en memoria, repartir CPU no ayuda con
independencia de cuántas máquinas haya; lo que ayuda es tener dos.

En una sola máquina, el techo medido es **−4,7 %** y está publicado.
