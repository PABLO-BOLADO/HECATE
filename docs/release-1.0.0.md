# Release 1.0.0 · qué es cierto y qué queda pendiente

Este documento es el balance de la fase 7. No es un folleto: cada fila de la tabla se puede
comprobar con el comando que aparece al final, y lo que no se ha medido está en su propia sección
en vez de omitido.

## Lo que la release entrega

| Fase | Versión | Qué cambió | Cifra medida |
| --- | --- | --- | --- |
| 0 | `0.8.1` | una sola fuente para los números del proyecto | 8 sitios alineados |
| Residual | `0.8.2` | el guardián del host se cumple de verdad | cadena métrica→socket probada |
| 1 | `0.9.0` | reparto de capas por tiempo (Halda) | TPOT predicho **6,97×** y **9,77×** mejor; homogéneo **1,00×** |
| 2 | `0.10.0` | un motor de inferencia por nodo | aceptación especulativa **0,646–0,991**, desviación **0,009** frente a la teoría |
| 3 | `0.11.0` | tronco replicado y afinidad de sesión | KV **3,56×**; al quitar un nodo sólo se mueven sus sesiones |
| 4 | `0.12.0` | fusión de adaptadores medida | compatible **0,0 %** degradación y **44,5 %** mejora; opuesta **−87,6 %** y rechazada |
| 5 | `0.13.0` | crecer en profundidad sin olvidar | **0,0 %** olvido y **95,7 %** ganancia, 144 parámetros |
| 6 | `0.14.0` | transporte y KV | KV **3,556×** y **4,741×**, error 0,001–0,002; **QUIC no medido** |

## El selector, por perfil

La fase pedía que el selector asignara `vLLM`, `MLC` o `llama.cpp` según el perfil. Eso está
implementado y probado (`backend_selector::plan_backends`):

| Nodo | Perfil | Motor elegido |
| --- | --- | --- |
| `torre` | 24 GB VRAM | `vLLM` |
| `t54` / `t14` | sin VRAM, NPU | `MLC-LLM` |
| `viejo` | sin acelerador | `llama.cpp` |

`is_heterogeneous` devuelve `true` para ese conjunto y `false` para dos nodos idénticos.

## La garantía de latencia sigue sin cumplirse

**`2,31×` frente al objetivo de `2×`.** No se ha movido desde el ADR 0002, y no se va a
presentar como si lo hubiera hecho.

La causa raíz está escrita desde entonces y sigue siendo la misma: **el guardián cedía el nodo,
pero no cambiaba el reparto de capas**, que es lo que la latencia mide. La corrección de R1 en
`v0.8.2` hizo que la política **se cumpla**; no cambió el reparto. La fase 1 (Halda) sí cambia el
criterio del reparto, y su mejora es **predicha**, no medida sobre dos máquinas.

Cerrar esta cifra exige el experimento que este repositorio no puede hacer: dos máquinas reales y
un medidor de latencia extremo a extremo.

## Lo que no se ha medido, y por qué

| Pendiente | Bloqueo |
| --- | --- |
| Perfiles reales de los tres nodos | sin acceso de red a Geekom, T14 ni al ThinkPad antiguo |
| Laboratorio Docker | sin Docker en la máquina (recomprobado el 2026-10-23) |
| OLMoE en dos contenedores | sin Docker y sin pesos descargados |
| p50/p95 de QUIC | Rust no trae QUIC: exige `quinn` con su pila de TLS |
| `vLLM`, `llama.cpp`, `MLC` reales | no instalados; se verifica el contrato HTTP, no el motor |
| `TensorRT-LLM` frente a `vLLM` | no instalado, y el Geekom no es accesible |
| Calidad de generación con KV cuantizada | requiere un modelo de lenguaje cargado |
| Free-threading de Python | el intérprete es 3.14 estándar, no `3.14t` |

Cada fila tiene su explicación en el documento de su fase. Ninguna se ha sustituido por una
estimación.

## Cómo comprobar todo lo anterior

```bash
just check     # fmt, clippy, allows, ruff, mypy, tests, enlaces, laboratorio Docker estático
just audit     # versiones en 8 sitios, cifras, llms.txt, verify.sh completo
just versions  # los ocho sitios que muestran la versión
```

## Después de 1.0.0

- **`1.1.0`**: auditoría de cierre y tabla consolidada de benchmarks.
- **`1.2.0`**: portabilidad total (HAL, predictor de latencia, matriz de hardware).
- **`1.3.0`** sólo si se decide aceptar `quinn`: QUIC medido contra TCP.
- **`2.0.0`** cuando haya dos máquinas y se pueda cerrar la garantía de latencia con una medición.
