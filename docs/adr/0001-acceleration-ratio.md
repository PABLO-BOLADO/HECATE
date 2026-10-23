# 0001. El ratio de aceleración distingue clase de acelerador y penaliza su ausencia

## Estado

Aceptado el 2026-10-24. Corrige el defecto 3 de [`docs/portability.md`](../portability.md).

## Contexto

`NodeCapabilityProfile::acceleration_ratio` devolvía `1.0` cuando el nodo no tenía GPU:

```rust
if self.gpu_vram_gb <= 0.0 {
    return 1.0;
}
1.0 + 11.0 * (self.gpu_vram_gb / (self.gpu_vram_gb + 8.0))
```

Ese `1.0` significaba «igual que una CPU», que es correcto como afirmación física y
**falso como comparación**, porque el número no se usaba contra una CPU sino contra el
**dispositivo de referencia del catálogo**, que sí tiene acelerador. La latencia de cada
variante del catálogo (`reference_latency_ms`) está declarada para esa referencia con GPU.
Al dividirla por un `speed` calculado con los GFLOPS de la CPU y un ratio de `1.0`, el
selector comparaba una latencia medida en GPU contra un rendimiento de CPU como si fueran la
misma clase de máquina.

El resultado, medido con `python scripts/simulate_portability.py`:

| Nodo | Acelerador | Memoria libre | Variante que recibía |
| --- | --- | --- | --- |
| Geekom A9 | 2× RTX 3080 | 48 GB | `ncm-chat-fp16` |
| ThinkPad T14 | NPU Intel, **sin GPU** | 48 GB | `ncm-chat-fp16` |
| ThinkPad antiguo | ninguno | 1,2 GB | `ncm-chat-ternary` |

El T14 recibía la misma variante que la máquina que tiene dos GPU discretas. No era un
fallo de portabilidad —`fp16` **cabe** en 48 GB de RAM y el nodo puede ejecutarla—, era un
fallo de política: con 0,9 de precisión y una huella de 7 GB, `fp16` en CPU es la peor
elección posible, y el selector no tenía forma de saberlo porque la única señal que recibía
decía «este nodo es tan rápido como una CPU», que es justo lo que ya sabía.

La restricción de partida: el plan asume un enjambre **heterogéneo**. Si el selector da el
mismo modelo a un portátil y a un servidor con dos GPU, la heterogeneidad no se aprovecha.

## Opciones consideradas

**A. Tres factores constantes por clase de acelerador.** `0.35` sin acelerador, `0.70` con
NPU, `1.00` con GPU. El ratio deja de responder «cuánto más rápido que una CPU» y pasa a
responder «qué fracción de la aceleración del dispositivo de referencia tiene este nodo».
Es una decisión, no una medición: se elige porque separa las tres clases sin inventar
precisión numérica que no tenemos. **Elegida.**

**B. Medir el GFLOPS real de GPU y NPU y derivar el ratio de ahí.** Sería lo correcto a
largo plazo y es lo que el propio código pide a gritos en su comentario («aproximación
declarada como tal y sustituible cuando se mida»). Descartada **para esta fase** por dos
motivos concretos: el perfilador no transporta hoy una medida de GPU (sólo `npu_tops`
declarado a mano), y de las tres máquinas del enjambre sólo una está accesible, así que la
cifra saldría de una máquina y se aplicaría a tres. Un número medido en un nodo y aplicado a
los demás es peor que un factor declarado, porque **parece** medido.

**C. Dejar el ratio en `1.0` y meter la penalización en el catálogo**, subiendo
`reference_latency_ms` de las variantes pesadas. Descartada porque el catálogo mide una
propiedad del **modelo**, no del **nodo**: ensuciarlo con la política de un nodo concreto
haría que la misma variante cambiara de latencia declarada según quién preguntara.

## Decisión

`acceleration_ratio()` devuelve la **fracción de aceleración del dispositivo de referencia**
que el nodo puede usar, con exactamente tres valores:

| Clase | Condición | Ratio |
| --- | --- | --- |
| GPU | `gpu_vram_gb > 0.0` | `1.00` |
| NPU | `gpu_vram_gb == 0.0 && npu_tops > 0.0` | `0.70` |
| CPU | ni GPU ni NPU | `0.35` |

Esa fracción alimenta dos cosas, y sólo dos:

**1. Un techo de cuantización.** Cada cuantización declara qué aceleración *exige* para ser
una elección razonable, y una variante sólo es admisible si el nodo alcanza esa demanda:

| Cuantización | Demanda | Admisible en |
| --- | --- | --- |
| `fp16` | `0.90` | GPU |
| `int8` | `0.50` | GPU, NPU |
| `int4` | `0.00` | todas |
| `ternary` | `0.00` | todas |

Con eso, la misma simulación da:

| Nodo | Antes | Después |
| --- | --- | --- |
| Geekom A9 (2× 3080) | `fp16` | `fp16` |
| ThinkPad T14 (NPU) | `fp16` | **`int8`** |
| ThinkPad antiguo (CPU, 8 GB) | `fp16` | **`int4`** |

Salida real de `python scripts/simulate_portability.py` después del cambio:

```text
nodo               tier   variante              huella GB  procedencia
------------------------------------------------------------------------
geekom-a9          high   ncm-chat-fp16              7.00     DECLARED
thinkpad-t14       mid    ncm-chat-int8              3.50     DECLARED
thinkpad-antiguo   low    ncm-chat-int4              2.19     DECLARED

variantes distintas asignadas: 3 de 3
OK: el selector distingue los tres perfiles
```

Conviene leerlo con cuidado: el ThinkPad antiguo recibe `int4` y no `ternary` porque **cabe**.
Su `int4` ocupa 2,19 GB y el nodo tiene 8 GB de RAM; el ternario era forzado antes por el
mismo error que se está corrigiendo —se le daba el modelo del portátil de 4 GB—. Un nodo sin
acelerador y con 1,2 GB libres sigue cayendo a ternaria, y eso lo fija
`the_acceleration_ceiling_gives_each_machine_its_own_class`.

El descarte se reporta, no se esconde: `RejectReason::NeedsAcceleration` con la demanda y la
fracción disponible, en la misma lista `rejected` que ya explica los descartes por memoria,
latencia y precisión.

**2. Un factor en la predicción de latencia**, multiplicado por la ganancia de VRAM que ya
existía:

```text
speedup = accelerator_speedup() · acceleration_ratio()
accelerator_speedup = 1 + 11·VRAM/(VRAM+8)   si hay GPU, 1 en otro caso
```

Para un nodo con GPU el producto es el de siempre —`ratio = 1.0` no cambia nada, y la
ganancia por VRAM conserva su efecto ordenando dos GPU distintas—. Para un nodo sin GPU la
predicción empeora un 65 %, que es la penalización que faltaba. **La fórmula de VRAM no se
toca**: era correcta y sigue siéndolo, lo que faltaba era el otro factor.

### Dónde vive

El método está en `crates/core/mesh-profiler/src/capability.rs`, como método de
`NodeCapabilityProfile`, y **no** en `mesh-scheduler/src/selector.rs`. El enunciado de la
fase lo situaba en el selector; se implementa en el perfil por una razón de dependencias: el
selector ya depende del perfilador, y poner el ratio en el selector obligaría al perfilador a
depender del selector en cuanto otra pieza (el guardián, el planificador de capas) quisiera
la misma cifra. El techo de cuantización sí vive en el selector, porque ahí es donde se
decide, y la demanda por cuantización vive en `Quantization`, junto al resto de sus
propiedades. Lo que se mueve respecto al enunciado es la ubicación del método, no la regla.

## Consecuencias

**Mejora.** Un nodo sin acelerador deja de recibir la variante más pesada del catálogo por el
simple hecho de tener RAM. Las tres máquinas del enjambre reciben tres variantes distintas y
la diferencia se explica en el informe de la selección.

**Coste.** `fp16` deja de estar disponible en nodos sin GPU, incluso en uno con 64 GB de RAM
donde cabría. Es intencionado: caber no es servir. Quien quiera forzarlo tiene el catálogo y
la demanda por cuantización a la vista para argumentar el cambio en un ADR nuevo.

**Coste.** El `0.35` y el `0.70` son decisiones, no medidas. Están elegidos para separar tres
clases, no para predecir milisegundos. Cualquier lectura de `predicted_latency_ms` en un nodo
sin GPU hereda ese error, y el campo se sigue llamando «predicción» por eso.

**Abierto.** El `0.35` sólo se puede sustituir por una medida real cuando el perfilador
transporte GFLOPS de GPU y de NPU. Hoy no lo hace. La ruta está preparada: `acceleration_ratio`
es un único punto de cambio, y `predict_latency_ms` no sabe de qué clase es el nodo, sólo
consume el producto.

**Abierto.** AMD ROCm y Apple Silicon se siguen perfilando como «sin acelerador», así que
caen en el cubo de `0.35` y en el techo de `int4`. Es conservador y es honesto: un nodo que
no sabe que tiene acelerador es un nodo que no debe recibir `fp16` prometiéndole velocidad.

## Verificación

| Qué | Dónde |
| --- | --- |
| Los tres valores del ratio | `mesh-profiler` · `acceleration_ratio_has_three_classes` |
| La saturación de la ganancia por VRAM sigue viva | `mesh-profiler` · `accelerator_speedup_saturates_with_vram` |
| Cada máquina recibe su clase | `tests/rust/tests/acceleration_policy.rs` · `the_acceleration_ceiling_gives_each_machine_its_own_class` |
| Un nodo con GPU nunca recibe menos precisión que uno sin GPU | `tests/rust/tests/acceleration_policy.rs` · `a_gpu_node_never_gets_a_less_precise_variant_than_a_cpu_node` |
| El descarte por techo se explica al operador | `tests/rust/tests/acceleration_policy.rs` · `the_rejection_explains_the_acceleration_ceiling` |
| Un nodo sin acelerador nunca recibe una variante que lo exija | `tests/rust/tests/properties.rs` · `no_gpu_node_gets_accelerated_variant` |
| El techo es monótono en la aceleración | `tests/rust/tests/properties.rs` · `more_acceleration_never_shrinks_the_allowed_precision` |
| El ratio sólo toma tres valores | `tests/rust/tests/properties.rs` · `acceleration_ratio_only_takes_the_three_declared_values` |
| Rust y Python dan el mismo ratio para el mismo perfil | `tests/fixtures/acceleration-parity.json` · `tests/rust/tests/acceleration_parity.rs` y `tests/python/test_acceleration_parity.py` |
| La simulación de portabilidad ya distingue los tres perfiles | `python scripts/simulate_portability.py` |

### Sobre el nombre del test de regresión

El enunciado de la fase pedía un test llamado `no_gpu_node_gets_smaller_variant_than_gpu_node`.
Su lectura literal —«un nodo sin GPU nunca recibe una variante más pequeña que un nodo con
GPU»— afirma lo contrario de lo que decide este ADR: precisamente lo que se corrige es que el
nodo sin acelerador **baje** de cuantización. Un test con ese nombre y el contenido invertido
sería peor que no tenerlo, porque documentaría la política al revés. El invariante se fija
con su nombre real —`a_gpu_node_never_gets_a_less_precise_variant_than_a_cpu_node`— y con la
misma cobertura. Queda anotado aquí en lugar de corregirlo en silencio.
