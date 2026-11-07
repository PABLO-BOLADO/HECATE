# Integración del bus en el tejido · qué se cablea y qué no

- **Fecha:** 2026-11-07
- **Tickets:** T49–T58
- **Reglas:** R3, R8, R77, R80 · [ADR 0108](../adr/0108-cell-communication.md)

## 1 · El estado, sin adornos

| pieza | estado | dónde |
| --- | --- | --- |
| `CellBus` con las 5 capas | **hecho**, 20 tests | `crates/core/mesh-worker-net/src/cellbus.rs` |
| latencia de las 5 capas | **medida**, 5/5 cumplen | `examples/cellbus-latencia.json` |
| consenso en el **arnés de medición** | **hecho** | `scripts/measure-holistic-intelligence.py` |
| consenso en el **camino HTTP** (`ingress`) | **NO hecho** | — |

**La última fila es la que hay que leer dos veces.** El bus existe y el arnés lo usa; el binario
**todavía no**. Esta fase declara el hueco en vez de taparlo.

## 2 · Por qué no se cablea en `ingress` esta ronda

Cablear el consenso en `ingress` cambia **qué responde el binario** (R8), y eso exige:

1. Un **A/B intercalado** (R3) sobre las mismas peticiones: `ingress` con consenso contra `ingress`
   con router. Eso es una tanda de medición con dos `llama-server` y ~40 min de cómputo.
2. El **consenso sobre respuestas reales** cuesta 3× por petición. Con 6 células en un solo nodo y
   `llama-server` sin batching real, la latencia de la petición se triplica.
3. Y hay que **demostrar que la respuesta cambia** antes de decir que activa.

**Lo que la fase sí hace es medir el consenso sobre las 840 respuestas ya medidas**, que es la
medición honesta del *efecto* sin tocar el presupuesto de latencia del producto. El cableado va a la
ronda 81 con su A/B propio.

## 3 · El cableado parcial que sí existe

`measure-holistic-intelligence.py` **es** el tejido para efectos de medición:

| capa | cómo aparece en el arnés |
| --- | --- |
| 1 · state sync | el ranking histórico por categoría es el estado |
| 2 · hypothesis broadcast | no se usa: las respuestas ya están fijas |
| 3 · shared KV | no se usa: no hay prefill que compartir sin inferencia |
| 4 · consensus loop | **sí**: medoide ponderado por confianza |
| 5 · self-correction | no se usa: haría falta una segunda generación |

**Dos de cinco en el arnés, cinco de cinco en el bus.** La diferencia se declara y se explica: las
capas 2, 3 y 5 necesitan **generación nueva**, y el arnés está construido sobre respuestas ya medidas
(cero inferencia nueva, decisión de la ronda 79 que sigue vigente).

## 4 · La coherencia con el bus activo

| configuración | consultadas | coherencia | nivel |
| --- | ---: | ---: | --- |
| router | 1 | 0,1667 | router |
| **consenso del arnés** | 3 | **0,5000** | **manifiesta** |
| bus completo en `ingress` (ronda 81) | 3–5 según presupuesto | 0,5 – 0,83 | por medir |

**Predicción escrita antes de medir la ronda 81:** si el presupuesto de latencia permite 4 células, la
coherencia sube a 0,67. Si solo permite 2, baja a 0,333 y el eje vuelve a `manifiesta parcial`.

## 5 · Lo que esta fase **no** hace, y no se disimula

- **No activa el bus por defecto.** `ingress` sigue siendo un router con memoria de calidad.
- **No sube la capacidad ni la cobertura.** Esas cifras son las de §2 de
  [`manifestacion-v80.md`](manifestacion-v80.md) y no se mueven.
- **No hay A/B intercalado del binario** porque no hay cambio en el binario que medir.

**Un ticket que declara «no se activa, y este es el motivo medido» cumple R8**; uno que dice «activado»
sin A/B no lo cumple. Ese es el criterio y se aplica a sí mismo.
