# ADR 0011 · TensorRT-LLM: no entra, y el motivo no es técnico

- **Estado:** aceptado
- **Fecha:** 2026-10-27
- **Fase:** 8 del roadmap (`v1.3.0`)

## Contexto

El roadmap dejó `TensorRT-LLM` como evaluación pendiente desde `v1.0.0`. La promesa era compararlo
con `vLLM` en el nodo con GPU grande. Ninguna de las dos piezas existe en este entorno:

| Requisito | Estado real |
| --- | --- |
| `TensorRT-LLM` instalado | no |
| `vLLM` instalado | no |
| Nodo con GPU grande (Geekom, 2× RTX 3080) | **sin acceso** |
| GPU local | RTX PRO 500 Laptop, **6 GB** |

TensorRT-LLM compila un motor **por modelo y por GPU**. En 6 GB no hay modelo que justifique esa
compilación: el cuello de botella es la memoria, no la velocidad del kernel. Compararlo con `vLLM`
en el único equipo disponible mediría cuál de los dos gestiona peor la escasez de VRAM, que no es
la pregunta.

## Opciones consideradas

| Opción | Coste | Por qué se descarta o se elige |
| --- | --- | --- |
| **A · Instalar TensorRT-LLM y medir en la GPU de 6 GB** | 1–2 semanas de setup, compilación por modelo | se descarta: el resultado no se trasladaría al hardware donde importa, y en 6 GB ambos motores fallan igual |
| **B · Declarar `vLLM` como backend GPU por defecto y no evaluar TensorRT** | renunciar a la comparación | **se elige** |
| **C · Retirar `Vllm` del selector** | perder el backend que sí encaja con el perfil de GPU grande | se descarta: el selector lo elige por VRAM y esa política es correcta |

## Decisión

**`TensorRT-LLM` no entra en el proyecto.** `vLLM` sigue siendo el backend para nodos con VRAM
suficiente, elegido por `backend_selector` con el umbral `VLLM_VRAM_THRESHOLD_GB = 12.0`.

La condición para reabrirlo:

> Se evaluará `TensorRT-LLM` cuando exista un nodo con ≥ 24 GB de VRAM accesible, y la comparación
> se hará con el mismo modelo y el mismo *prompt* en los dos motores, midiendo TPOT y VRAM.

## Consecuencias

- **Mejora:** el selector no gana una rama que no se puede probar. Las tres clases de nodo siguen
  produciendo tres motores, y `Mock` cubre el caso sin motor.
- **Empeora:** si el hardware objetivo real resulta ser un servidor NVIDIA grande, la decisión
  tendrá que revertirse y el trabajo de integración empezará de cero. Es un riesgo asumido.
- **Queda abierto:** la comparación completa. Ni instalado, ni medido, ni con hardware.

## Nota sobre por qué este ADR existe

Podría haberse dejado como «pendiente» en el roadmap, que es lo que estaba. Se escribe como ADR
porque una lista de pendientes no dice **qué haría falta** para cerrar el pendiente, y un ADR sí:
un nodo de 24 GB y dos motores instalados. Eso es accionable; «evaluar TensorRT-LLM» no lo es.
