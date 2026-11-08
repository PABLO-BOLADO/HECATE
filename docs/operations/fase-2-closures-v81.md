# Cierre de la fase 2 · el pool, y lo que el instrumento ocultaba

> **Reglas:** R71, R76, R85 · [ADR 0105](../adr/0105-pool-specialists.md),
> [ADR 0114](../adr/0114-pool-two-specialists.md) · **Tickets:** T25 a T34 ·
> **Artefacto:** `examples/pool-v81.json`

## El resultado

**R85 se cumple: dos `Specialist` con nichos distintos.** Y no por añadir el candidato —que **no
entra**—, sino porque el juez de tres componentes revela un segundo nicho que el de una componente
aplanaba.

| `Specialist` | nichos | nota |
| --- | --- | ---: |
| `llama-3.2-3b` | matemáticas, código | 0,7270 |
| `qwen2.5-3b` | conocimiento | 0,6404 |

## El candidato que no entra, y por qué eso es el criterio funcionando

`qwen2.5-coder-1.5b-instruct` (GGUF `q4_k_m`, **1 117 MB**) descargado, cargado y verificado
(`llama-server` responde `status: ok`). **No entra**: no cumple **ninguna** de las tres condiciones de
R71.

| condición | medido | umbral | ¿cumple? |
| --- | ---: | ---: | --- |
| la nota sube | **−0,0852** | ≥ +0,02 | no |
| el `p` baja | 0,777 | < 0,05 | no |
| tokens ≤ +15 % | **×3,05** | ≤ ×1,15 | no |

**R71 existe para impedir que un modelo entre por su nombre o por su tamaño, y aquí ha impedido
exactamente eso.** Descargarlo era el ticket 27; medirlo era el 28, y el 28 dice que no.

## Los dos tickets falsados, y por qué

- **T29 · descargar un segundo candidato.** Se falsó: descargar un segundo sin haber aceptado el
  primero violaría R1 —un peso que no activa nada— y el primero ya no cumple.
- **T30 · contribución del segundo candidato.** Se falsó: no hay segundo candidato que medir.

**Los dos falsados son consecuencia del criterio, no de una falta de trabajo.** El pool quedó con dos
`Specialist` sin necesidad de añadir ninguno.

## La lección incómoda

La ronda 80 cerró la fase con `propuesta_con_ADR` y el motivo «no hay modelo candidato en disco». **Era
verdad y era incompleto**: tampoco se había medido el perfil con un instrumento que distinguiera
nichos. **Un cuello puede estar en el instrumento y parecer que está en el objeto.**

Ver [`pool-v81.md`](../benchmarks/pool-v81.md) §5.
