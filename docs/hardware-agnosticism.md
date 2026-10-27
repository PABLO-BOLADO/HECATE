# Agnosticismo de hardware

HECATE no asume GPU. No es una postura: es una consecuencia de cómo se detectan y se usan los
recursos. Este documento dice dónde está la frontera entre lo que el sistema **sabe** de una máquina
y lo que **supone**, porque un sistema que confunde las dos cosas funciona en el portátil de quien
lo escribió y falla en el resto.

## Qué se mide y qué se clasifica

- `mesh-profiler::detect` **mide**: núcleos, RAM, VRAM, GFLOP/s, ancho de banda, tipo de disco.
- `mesh-profiler::detect_hal` **clasifica**: convierte un perfil medido en una
  [`SiliconClass`](../crates/core/mesh-profiler/src/hal.rs) —GPU discreta, GPU integrada, NPU o CPU—.

La clasificación no vuelve a hablar con el driver. Si lo hiciera, habría dos respuestas posibles a
la misma pregunta y un día no coincidirían. Cambiar el umbral entre GPU dedicada e integrada
(`DISCRETE_VRAM_THRESHOLD_GB = 4.0`) no toca el código que mide.

## Las tres suposiciones, y por qué cada una está escrita

1. **La memoria exclusiva se puede usar entera; la compartida, a medias.** Una tarjeta con 16 GB
   declara 16 GB. Una GPU integrada declara memoria que también necesita el sistema operativo:
   reservarla entera es la forma más rápida de que el equipo empiece a paginar. La política vive en
   `HardwareAbstraction::usable_memory_gb`.
2. **El rendimiento efectivo sale de lo medido cuando existe.** Si el perfil trae GFLOP/s y una
   marca de tiempo de medida, se usa esa cifra; si no, se cae a la velocidad relativa de la clase
   (12× discreta, 6× NPU, 4× integrada, 1× CPU). La caída está declarada en el campo `measured`, no
   silenciada.
3. **Sin acelerador no hay acelerador.** Un nodo CPU no tiene un reparto de operadores que hacer:
   `decide` devuelve todo en CPU en lugar de devolver «todo acelerado» describiendo una máquina que
   no existe.

## Resultado negativo: repartir operadores no compensa

Se implementó `operator_split` para repartir matmul, operaciones elemento a elemento y atención
entre acelerador y CPU. El módulo prueba las ocho combinaciones y devuelve la más barata.

En todos los perfiles realistas, la más barata es **la uniforme**. La razón está en la aritmética:
una operación elemento a elemento tiene `seq/2` FLOPs por byte, prácticamente la misma intensidad
que el matmul; y el umbral de ancho de banda para que la CPU gane sale en torno a 0,2 GB/s, que no
existe. Para colmo, cada cambio de silicio cuesta una transferencia (`TRANSFER_MS_PER_GB`).

El módulo se queda, y el test que documenta el resultado negativo también
(`a_memory_bound_operator_does_not_gain_by_moving_to_the_cpu`). Un módulo que sólo sirve para
demostrar que no hacía falta es más útil que la ausencia del módulo: la próxima vez que alguien
piense en repartir por operador, encuentra la cuenta hecha.

**Consecuencia de diseño:** el reparto que HECATE hace de verdad es **por capas** (Halda) y **por
nodo** (el planificador), no por operador dentro de un nodo. Ese reparto sí mueve la aguja, porque
las capas son grandes y el número de fronteras es pequeño.

## Portabilidad del código, no solo del modelo

- **Rust** en los ocho crates del plano de control, sin `unsafe` (`unsafe_code = "forbid"`).
  Compila para Windows, Linux y macOS; el objetivo declarado es `x86_64-pc-windows-gnu` porque es
  el que se puede verificar aquí.
- **Python** sólo en las piezas que necesitan `torch`: telomerase, growth, caché KV y el módulo de
  hilos. Los números de esas piezas salen de tests con `hypothesis` y de mediciones sobre el
  intérprete real.
- **Ningún motor de inferencia se reescribe.** Se integran por `InferenceBackend`
  (`llama.cpp`, `vLLM`, `MLC`, `mock`), y el contrato se verifica contra servidores HTTP reales
  levantados en proceso. Instalar los motores de verdad sigue pendiente, y está declarado como no
  medido en [`docs/benchmarks/final.md`](benchmarks/final.md).

## Lo que falta para poder decirlo sin matices

| falta | por qué bloquea |
| --- | --- |
| Medir los seis perfiles | no hay acceso a las máquinas |
| Instalar `vLLM`, `llama.cpp` y `MLC` | el contrato está verificado, la integración no |
| Medir en una NPU real | el perfil de NPU es sintético |
| Validar el predictor contra hardware | los dos modelos comparten física; coincidir no es acertar |

La matriz con los seis perfiles y sus números está en
[`docs/portability-matrix.md`](portability-matrix.md).
