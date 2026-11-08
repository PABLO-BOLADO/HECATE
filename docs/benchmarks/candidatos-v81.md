# El candidato que no entró · `qwen2.5-coder-1.5b` falla R71

> **Cifra:** Δ **−0,0852** (exigido ≥ +0,02), `p` **0,7773** (exigido ≤ 0,05), tokens **×3,05**
> (exigido ≤ 1,5). **Falla las tres condiciones y no entra en el pool.**
>
> Fuente: `examples/pool-v81.json` · `scripts/measure-specialist-v81.py`

## 1 · Por qué se descargó

El pool tenía **un** `Specialist` visible con el juez de una componente, y R85 exige **dos con nichos
distintos**. Un modelo más grande parecía la forma obvia de conseguir el segundo.

| | |
| --- | --- |
| modelo | `qwen2.5-coder-1.5b-instruct-q4_k_m.gguf` |
| tamaño | **1 117 320 768 bytes** (1,04 GiB) |
| familia | la misma que `qwen2.5-coder-0.5b`, ya en el pool |

## 2 · El resultado de R71, condición por condición

| condición | umbral | medido | ¿cumple? |
| --- | --- | ---: | --- |
| delta de nota | ≥ **+0,02** | **−0,0852** | **no** |
| `p` del delta | ≤ **0,05** | **0,7773** | **no** |
| tokens | ≤ **1,5×** el mejor previo | **3,0491×** | **no** |

| | nota | tokens |
| --- | ---: | ---: |
| mejor previo (`llama-3.2-3b`) | **0,7270** | 2 068,5 |
| candidato | 0,6419 | **6 307** |
| delta | **−0,0852** | ×3,05 |

**Las tres a la vez.** R71 no acepta dos de tres, y aquí no se cumple ninguna.

## 3 · El detalle por nicho, que es peor que el total

| nicho | mejor | candidato | ¿gana? |
| --- | ---: | ---: | --- |
| matemáticas | `llama-3.2-3b` **0,7877** | 0,6450 | no |
| código | `llama-3.2-3b` **0,7324** | 0,6763 | no |
| conocimiento | `qwen2.5-3b` **0,6300** | 0,5667 | **no** |

**Nichos ganados: 0 de 3.** Y el de código —el que le da nombre al modelo— lo pierde contra un
modelo de 3B de propósito general: 0,6763 contra 0,7324.

Un `qwen2.5-coder-1.5b` que pierde en código no es un especialista: es un modelo más caro.

## 4 · Lo que este resultado **no** significa

- **No significa que el modelo sea malo.** Significa que en **este banco, con este juez y estas 50
  tareas**, no supera a lo que ya hay.
- **No significa que R71 esté mal calibrada.** Tres condiciones y un umbral de 0,02 es lo que
  impide meter un modelo porque suena mejor.
- **No significa que el pool se quede en uno.** Se queda en **dos** — y no por este candidato, sino
  porque el juez de tres componentes reveló que `qwen2.5-3b` ya tenía un nicho
  ([`pool-actual-v81.md`](pool-actual-v81.md)).

## 5 · La lección

Se descargó 1,04 GiB buscando el segundo `Specialist`, y el segundo `Specialist` **ya estaba en el
pool**: lo que faltaba era un juez que lo distinguiera.

Es el patrón que el proyecto ha pagado varias veces: **antes de añadir piezas, comprobar que el
instrumento ve las que hay.** Un juez insensible convierte «no lo veo» en «no existe», y la respuesta
natural —traer algo más grande— no arregla el instrumento, solo lo hace más caro.

El modelo se queda descargado y disponible. No entra en el pool.

## 6 · Cómo se reproduce

```bash
HC_SPECIALISTS=qwen2.5-coder-1.5b .venv/Scripts/python.exe scripts/measure-specialist-v81.py
jq '.r71, .nichos' examples/pool-v81.json
```
