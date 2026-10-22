# Modularidad: qué abstrae HECATE y qué no

> Este documento existe porque el diseño pide "modular, flexible y plástico, sin asumir
> hardware de antemano", y esa frase se puede cumplir de dos maneras: abstraiendo de verdad las
> diferencias, o escondiéndolas detrás de una interfaz que sólo funciona en un caso. Aquí se
> detalla qué de lo primero hay, y qué de lo segundo no.

## 1. La cadena de abstracción

```text
   hardware real  →  detección + benchmark  →  NodeCapabilityProfile
                                                      │
                                                      ▼
                                            selector de variantes
                                                      │
                                                      ▼
                                       ModelVariant (cuantización, anchura, profundidad)
                                                      │
                                                      ▼
                                       módulo PyTorch ejecutable en CPU o GPU
```

Cada eslabón tiene una propiedad que hace el sistema modular:

| Eslabón | Qué abstrae | Dónde |
| --- | --- | --- |
| Perfil | marca, modelo y generación del hardware | `mesh_profiler::capability` |
| Selector | la política de decisión, no el hardware | `mesh_scheduler::selector` |
| Variante | cuantización, anchura y profundidad | `mesh_scheduler::model_zoo` |
| Módulo | el dispositivo de ejecución (`torch` elige) | `hecate.model_zoo.layers` |

Nada del código de decisión menciona una marca ni un modelo de dispositivo. Un nodo nuevo se
integra aportando **números medidos**, y el sistema decide. No hay `if` por tipo de GPU en
ninguna parte del plano de control.

## 2. Lo que sí está abstraído

### 2.1 El hardware, mediante medición

Un nodo se describe con `{cpu_gflops, memory_bandwidth_gbps, gpu_vram_gb, npu_tops, disk_type,
network_latency_ms, current_load}`. No hay ninguna rama que pregunte "¿es NVIDIA?". La VRAM se
detecta con `nvidia-smi` y, si no hay ninguna tarjeta, vale cero con origen `Absent`.

### 2.2 El destino de ejecución

Los módulos de `hecate.model_zoo.layers` son PyTorch puro: no llaman a CUDA ni a Metal. El
dispositivo lo elige `torch` según dónde estén los tensores, y el módulo funciona igual en CPU
que en GPU. Eso es exactamente la idea de HAL que defiende UniOrch: un framework (PyTorch) que
mapea los backends de aceleración evita mantener código por fabricante.

`selector.py` incluye `synchronize_device()`, que sincroniza la GPU **sólo si existe**
(`torch.cuda.is_available()`), para no atribuir a la latencia del modelo el trabajo aún en
cola. No hay código específico de CUDA/RoCm/Metal en ninguna capa.

### 2.3 La cuantización

Una variante declara su cuantización como dato (`fp16`/`int8`/`int4`/`ternary`) y las cuatro
comparten interfaz. Añadir una quinta (por ejemplo `nf4`) implica: un valor en el enum, sus
bytes por peso, y su par `quantize`/`dequantize`. Nada más.

### 2.4 El plano de control frente al de datos

La frontera es un **contrato de datos**, no un RPC: el catálogo y el perfil viajan como JSON.
Eso permite que Python **reproduzca** la decisión de Rust y la compare en los tests. Si los dos
planos discreparan, se ve antes de que un usuario lo note.

## 3. Lo que no está, dicho claro

### 3.1 Malla QUIC sin plano de control

Cascadia propone que cada nodo ejecute el mismo binario estático y se una a una malla QUIC sin
coordinador central, lo que permite integrar nodos heterogéneos e intermitentes sin
configuración. **Eso no está implementado en HECATE.**

Lo que hay:

* Descubrimiento por mDNS (`mesh-discovery`), que sí permite que un nodo aparezca sin
  configuración manual en la misma red local.
* Transporte TCP con framing propio y sonda RDMA (`mesh-worker-net::transport`), con
  degradación visible.
* Un orquestador que decide, es decir, **sí hay plano de control**. No es una malla
  descentralizada.

Faltan las dos piezas que hacen Cascadia distinto: el transporte QUIC (exigiría `quinn` y una
dependencia criptográfica nativa) y la ausencia de coordinador.

### 3.2 Detección de aceleradores no NVIDIA

Una GPU AMD o Apple se perfila como "sin acelerador". Es conservador y funciona —el nodo pide
variantes para CPU— pero no es paridad. Añadir ROCm exige `rocm-smi` con su formato propio, y
Metal `ioreg`; ninguno se puede probar en esta máquina.

### 3.3 Backend de NPU

`npu_tops` se acepta **declarado** y participa en la puntuación de capacidad, pero no hay
ejecución en NPU: ningún `ModelVariant` sabe ejecutarse en ella. La NPU influye en qué variante
se elige (un nodo con NPU puntúa más alto) sin que exista un camino de ejecución que la use. Es
una incoherencia conocida: preferible a ignorar el dato, pero no es soporte real.

### 3.4 Estado de un nodo que llega tarde

Un nodo que se une a mitad de una conversación no recibe el contexto: el enrutamiento por
sesión (`route_session`, FNV-1a) es determinista y estable, pero no hay migración de sesión ni
traspaso de estado. Si el nodo que atendía una sesión cae, la sesión empieza de cero en otro.

## 4. Cómo se añade un nodo nuevo, hoy

1. Arranca el plano de datos: `.venv\Scripts\python.exe -m hecate.dataplane --node-id nuevo`.
2. Se perfila: `hecate-node profile --node-id nuevo --out nuevo.json`.
3. Se emite el descubrimiento con el perfil medido.
4. El selector elige variante **para ese nodo** con sus números; el planificador lo coloca en
   el enjambre.
5. El guardián vigila la carga desde ese momento.

No hay que editar configuración ni declarar el hardware a mano. Lo que sí hay que hacer es
**ejecutar el perfilado**: el sistema no adivina.

## 5. Estado real

| Semana | Entregable | Estado |
| --- | --- | --- |
| 4 | Integración end-to-end y benchmarks | ⚠️ integración de decisión completa en los dos planos y probada · ❌ benchmarks en hardware real y la garantía del 30 % no medidos |
| — | Malla QUIC sin coordinador | ❌ no implementada (hay mDNS + orquestador) |
| — | HAL multi-fabricante | ⚠️ PyTorch abstrae CPU/GPU, pero sólo se detecta NVIDIA |
| — | Ejecución en NPU | ❌ sólo participa en la puntuación |

## 6. Límites

* El catálogo y el perfil viajan por JSON: sirven para validar la decisión, no para
  sincronizar estado en tiempo real.
* Un nodo sin acelerador detectado pide variantes para CPU aunque tenga una GPU AMD.
* No hay migración de sesión entre nodos.
* La integración con el plano de datos gRPC existe para el pipeline NCM; la carga de variantes
  vive en el paquete `hecate.model_zoo` y todavía no está conectada al servicio gRPC.
