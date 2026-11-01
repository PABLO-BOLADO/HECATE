# 12 · Inventario tecnológico

> **Recreado en el prompt 56.** El fichero no existía: los tickets 1–4 del prompt 55 lo pedían y
> nunca se escribieron. Este documento se reconstruye **a partir de los 33 ADR del repositorio y
> de las mediciones registradas en ellos**, no de memoria ni de volver a leer los papers.
>
> **Regla de la casa.** Un paper no justifica un cambio: identifica una palanca. La palanca se
> mide antes de comprarla. Por eso cada fila dice **qué se midió**, no qué promete la literatura.
>
> **Lo que este documento no es.** No es una lista de deseos. Cada fila existe porque hay una
> decisión registrada en `docs/adr/` o una medición en `docs/benchmarks/`.

## Cómo leer las columnas

| Columna | Significado |
| --- | --- |
| **Fuente** | El ADR o informe que contiene la decisión o la medición. |
| **Estado** | `implementado` · `medido-rechazado` · `medido-insuficiente` · `aplazado` · `bloqueado` |
| **`bloqueado_por`** | Vacío si no lo está. Si tiene valor, es **la razón concreta**, no «entorno». |

Estados, con criterio estricto:

- `implementado` — hay código en `main` y tests que lo cubren.
- `medido-rechazado` — se midió y **perdió**; no entra.
- `medido-insuficiente` — se midió, el número no alcanza para decidir, sigue abierto.
- `aplazado` — decisión explícita de no hacerlo ahora, con motivo escrito.
- `bloqueado` — no se puede hacer aquí, **y se demostró con las rutas probadas**.

## Inventario (36 filas)

| # | Tecnología | Fuente | Estado | Qué se midió / decidió | `bloqueado_por` |
| ---: | --- | --- | --- | --- | --- |
| 1 | Ratio de aceleración por clase de acelerador | ADR 0001 | implementado | Distingue clase de acelerador y penaliza su ausencia; ausencia ≠ acelerador genérico | — |
| 2 | Guardián de host (sistema + proceso) | ADR 0002 | implementado | Mide sistema y proceso, no solo uno | — |
| 3 | Halda: reparto de capas por tiempo | ADR 0003 | implementado | Reparte por **tiempo**, no por capacidad declarada | — |
| 4 | Federación de motores por nodo | ADR 0004 | implementado | La unidad de federación es el nodo, no el clúster | — |
| 5 | Afinidad de sesión + tronco replicado | ADR 0005 | implementado | El tráfico cero se trata como propiedad, no como ausencia de fallo | — |
| 6 | Telomerase: fusión de adaptadores | ADR 0006 | implementado | Se acepta o rechaza con informe; **no** con un promedio | — |
| 7 | Crecimiento por profundidad | ADR 0007 | implementado | Exige conexión residual y arranque en cero | — |
| 8 | Política de transporte QUIC | ADR 0008 | implementado | La **política** se implementa; QUIC no | — |
| 9 | QUIC como transporte | ADR 0009, 0013, 0015 | medido-rechazado | El bloqueo de cola que iba a resolver **nunca existió** en esta salida | — |
| 10 | Flujos múltiples de transporte | ADR 0014 | implementado | Implementado, opcional, **sin promesa de mejora** | — |
| 11 | Free-threading de CPython | ADR 0010 | aplazado | Se espera a que exista una razón **medida** | Falta carga que lo justifique |
| 12 | TensorRT-LLM | ADR 0011 | medido-rechazado | No entra, y el motivo **no es técnico** | — |
| 13 | Gossip firmado con ed25519 | ADR 0012 | implementado | Se firma con ed25519; se explica por qué **no** con HMAC | — |
| 14 | Códec de trama compacto | ADR 0017 | implementado | Para enlaces restringidos | — |
| 15 | Longitud de trama escrita por el transporte | ADR 0018 | implementado | El transporte escribe su propia longitud | — |
| 16 | Verificación de par + elección entre especialistas | ADR 0019 | implementado | Verificar al par **antes** de elegir especialista | — |
| 17 | Skill-MoE: reclutar `k` especialistas | ADR 0016 | implementado | Se reclutan `k` y se prefiere al que declara la skill | — |
| 18 | TLS en el ingress | ADR 0021 | implementado | Terminación TLS en el ingress | — |
| 19 | Reencaminar un salto del pipeline | ADR 0022 | implementado | Reencamina, o declara que no reencamina | — |
| 20 | Los cuatro modos de operación | ADR 0023 | medido-rechazado | Eran **tres estados y una transición**; el cuarto modo no existía | — |
| 21 | NCM como orquestador de LLMs | ADR 0024, 0025 | medido-rechazado | Pierde frente a un LLM en la tarea que se le pedía | — |
| 22 | NCM como compresor de bytes | ADR 0025, prompt 55 | **implementado** | **2,720 bits/byte** frente a bz2 3,496 = **+22,2 %**, fuera de muestra, roundtrip 16/16. Medido sobre el conjunto congelado en `examples/ncm-test-manifest.txt` | — |
| 23 | Codificador aritmético de rango (32 bits, E1/E2/E3) | prompt 55 | implementado | Tres intentos; dos predecesores documentados como fallidos | — |
| 24 | Ontología pluricelular | ADR 0026, 0026.bis, 0026.ter | medido-rechazado | Tres mediciones; la ontología se **revierte** | — |
| 25 | Error de categoría en la medición | ADR 0027 | implementado | Se detecta y se restaura el ADR 0026 | — |
| 26 | Medir calidad por tarea | ADR 0028 | **bloqueado por el juez** | El órgano que falta es medir calidad; hoy se mide con un juez sesgado | **Juez sin corregir (ADR 0032)** |
| 27 | Techo de la política de reparto | ADR 0029 | implementado | El techo (0,7158) es de la **política**, no del banco | — |
| 28 | Cascada conformal con Clopper-Pearson | ADR 0029, prompts 53–54 | implementado | Umbral 0,9746; acepta 17/420; precisión 76,5 % frente a 66,7 %; cota 0,2421 | — |
| 29 | Política de reparto con fallback | ADR 0031 | implementado | **0 desviaciones** en los 4 modos; síntesis 0,5843 (−6,0 %) | — |
| 30 | Captura de margen por el fallback | ADR 0031 | medido-rechazado | `%_margen_capturado = 0,0 %`; el fallback es código muerto (0,4926 idéntico) | — |
| 31 | Acceso a logits, estados ocultos y KV | prompt 56, `docs/operations/logit-access.md` | implementado | `(1,65,151936)` · 25 capas ocultas · 24 de KV · 24,0 KB/token | — |
| 32 | MLA (Multi-head Latent Attention) | prompt 56, `docs/benchmarks/mla-fp8.md` | medido-`[JUICIO]` | KV 5 120 B frente a 32 768 B de MHA = **84,4 % menos** | Calidad no medida: pesos aleatorios |
| 33 | FP8 (`float8_e4m3fn`) en el KV | prompt 56, `docs/benchmarks/mla-fp8.md` | medido-`[JUICIO]` | **75 % de ahorro**, error relativo medio **2,68 %**; escalar **empeora** | Cambio de decisión no medido |
| 34 | `bfloat16` como precisión de trabajo | prompt 56, `docs/benchmarks/logit-kv-integration.md` | implementado | 3,85× más rápido; residual de memoria 150 MB frente a 2140 MB | Fidelidad: logits se mueven hasta 0,1891 |
| 35 | Compresión del KV con NCM | prompt 56, ticket 26 | aplazado | — | Pendiente de medir |
| 36 | Juez de calidad (el `EmbeddingJudge` y compañía) | ADR 0032 | **bloqueado por decisión propia** | Es el cuello de botella raíz: todo resultado de enrutado depende de él | **Fase B sin hacer** |

## Las cinco conclusiones del inventario

1. **36 tecnologías tienen decisión registrada.** Ninguna está en «no aplica» sin medición.
2. **Solo dos están `bloqueado`**, y por motivos concretos y accionables: el juez (que depende de
   trabajo, no de entorno) y la compresión del KV (que depende de una medición pendiente).
3. **El único «bloqueado por entorno» de la historia** —los logits— **resultó ser falso**: era
   un bloqueo de transporte. Está documentado en `docs/operations/logit-access.md`.
4. **Cuatro tecnologías se midieron y perdieron**: QUIC, TensorRT-LLM, los cuatro modos, el NCM
   como orquestador, el fallback como capturador de margen. Perder está registrado, no borrado.
5. **El número más incómodo** sigue siendo el 0,0 % de margen capturado por la política de
   fallback: se construyó, se validó con paridad exacta, y **no captura nada**.

## Lo que este inventario no dice

No dice que las 36 cosas funcionen juntas. Cada fila tiene su propia medición; la composición de
las 36 no se ha medido, y el ADR 0032 es explícito en que el juez invalida cualquier conclusión
agregada de calidad mientras siga sesgado.

Esa frase existe para que nadie sume filas verdes y concluya que el organismo está sano.
