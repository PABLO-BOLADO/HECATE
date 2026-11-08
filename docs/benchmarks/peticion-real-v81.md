# Una petición real, capa por capa

> **Lo que este documento responde:** ¿qué hace el tejido **exactamente** entre que entra una
> petición HTTP y sale la respuesta, y qué capa del bus se ejecuta en cada punto?
>
> Fuente: `crates/core/hecate-node/src/ingress.rs` · [`integracion-http-v81.md`](integracion-http-v81.md)

## 1 · El recorrido

```mermaid
sequenceDiagram
  participant C as Cliente
  participant I as ingress.rs
  participant B as BusDelTejido
  participant P as Pool
  participant M as llama-server

  C->>I: POST /v1/chat/completions
  I->>B: sincronizar_estado()          [capa 1 · state_sync]
  Note over B: publica quién está vivo y con qué nota
  I->>P: elegir célula (router o self-consistency)
  I->>B: anunciar_hipotesis()          [capa 2 · hypothesis]
  Note over B: 28/28 · pero 0 reutilizadas
  I->>B: compartir_contexto()          [capa 3 · shared_kv]
  I->>M: completar(prompt recortado)
  M-->>I: texto + confianza
  alt confianza < 0,70 y hay revisor
    I->>B: pedir_revision()            [capa 5 · self_correction]
    Note over B: 0/28 en este banco: condiciones no dadas
  end
  Note over B: [capa 4 · consensus_loop] no se llama: no hay grupo
  I->>B: (informe) capas_ejecutadas = 3
  I-->>C: respuesta + uso
```

## 2 · Los puntos de llamada, con línea

| capa | método del bus | se llama desde |
| --- | --- | --- |
| 1 · `state_sync` | `sincronizar_estado` | `sincronizar_bus(&self, prompt)` al inicio de `complete()` |
| 2 · `hypothesis` | `anunciar_hipotesis` | tras elegir la célula, antes de la llamada al modelo |
| 3 · `shared_kv` | `compartir_contexto` / `recuperar_contexto` | antes y después de la llamada al modelo |
| 4 · `consensus_loop` | `consensuar_grupos` | **no se llama**: exige un grupo de ≥2 propuestas |
| 5 · `self_correction` | `pedir_revision` | en `complete()`, **antes** de `anotar_calidad` |

`revisar_capa5` va **antes** de `anotar_calidad` a propósito: si la nota se anota antes de la
revisión, la revisión no puede cambiarla y la capa sería decorativa.

## 3 · El interruptor

```
HECATE_BUS=0
```

Apaga las cinco capas de una vez y deja el resto del camino idéntico. Es lo que permite el A/B
intercalado y lo que prueba que lo medido lo produce el bus y no el binario.

`sincronizar_bus` respeta el interruptor **y** siempre incluye la célula local: un nodo que no se
incluye a sí mismo en la pizarra reporta `cells_on_board = 0` aunque esté sirviendo.

## 4 · Lo que el camino **no** hace, y es lo accionable

| capa | ejecuta | sirve |
| --- | --- | --- |
| `state_sync` | 28/28 | sí: la pizarra tiene 1 célula |
| `hypothesis` | 28/28 | no: 0 reutilizadas |
| `shared_kv` | 28/28 | no: 0 reutilizadas |
| `consensus_loop` | 0/28 | no hay grupo |
| `self_correction` | 0/28 | no hay revisor ni confianzas bajas |

**Tres capas corren, una sirve.** El cuello es la **concurrencia del pool**: con dos `Specialist`
sirviendo en paralelo sobre el mismo contexto hay algo que compartir, algo que consensuar y alguien
que revise. Con un `Specialist` y una petición a la vez, no.

Eso no se arregla cambiando el bus. Se arregla cambiando el pool, y por eso el cuello tiene nombre.

## 5 · Cómo se ve en una sola llamada

```bash
curl -s localhost:8080/health | jq '.tissue'
```

```json
{
  "bus": {
    "layers_run": 3, "missing_layer": "consensus_loop",
    "state_sync": 28, "hypothesis_broadcast": 28, "shared_kv": 28,
    "shared_kv_reused": 0, "consensus_loop": 0, "self_correction": 0,
    "cells_on_board": 1
  },
  "coherence": 0.5, "hypotheses_in_flight": 0
}
```
