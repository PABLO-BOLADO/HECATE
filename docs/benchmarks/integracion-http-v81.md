# La integración del bus en el camino HTTP · ronda 81

> **La cifra que resume esto:** **3 de 5 capas** se ejecutan en una petición real, y **0 de 5** con
> `HECATE_BUS=0`. El bus no es un módulo al lado: está **dentro** del camino.
>
> Fuente: `examples/bus-overhead-v81.json` · [ADR 0112](../adr/0112-cell-bus-in-ingress.md) (R83).

## 1 · El problema que esto resuelve

La ronda 80 entregó el `CellBus` con sus cinco capas y **15 tests de unidad**. Todos verdes. Y
ninguna capa se ejecutaba al servir una petición: el bus vivía en su módulo, probado, y
`ingress.rs` no lo llamaba.

Es el defecto que el prompt 62 pagó caro y que R83 convirtió en regla:

> **El bus cableado en `ingress` o no cuenta. Un módulo que ningún camino llama no es una capa.**

De ahí que la medida de esta ronda no sea «existe el bus» sino **cuántas veces se ejecuta cuando
entra una petición HTTP**.

## 2 · Qué se cableó, y dónde

| capa | método | punto de llamada | ejecuciones / 28 |
| --- | --- | --- | ---: |
| `state_sync` | `sincronizar_estado` | inicio de `complete()`, vía `sincronizar_bus` | **28** |
| `hypothesis` | `anunciar_hipotesis` | tras elegir célula | **28** |
| `shared_kv` | `compartir_contexto` | antes de la llamada al modelo | **28** |
| `consensus_loop` | `consensuar_grupos` | — | **0** |
| `self_correction` | `pedir_revision` | final de `complete()`, antes de `anotar_calidad` | **0** |

**Tres corren siempre; dos no tienen trabajo.** El detalle de cada una está en su documento:
[`state_sync`](cableado-state-sync-v81.md) · [`hypothesis`](cableado-hypothesis-v81.md) ·
[`shared_kv`](cableado-shared-kv-v81.md) · [`consensus_loop`](cableado-consensus-v81.md) ·
[`self_correction`](cableado-self-correction-v81.md).

## 3 · La prueba de que está en el camino

No es que compile. Es que el contador **se mueve con una petición real y vuelve a cero con el
interruptor**:

```rust
// tests/bus_cableado.rs
let antes = bus.informe().capas_ejecutadas();   // 0
// ... una petición HTTP de verdad ...
let despues = bus.informe().capas_ejecutadas(); // 3
assert!(despues > antes);
```

Y el control:

```bash
HECATE_BUS=0   # las cinco capas a 0, cells_on_board a 0
```

`HECATE_BUS=0` existe precisamente para esto: sin un interruptor no hay A/B intercalado, y sin A/B
no se puede decir que lo que se mide lo produce el bus.

## 4 · Lo que el `/health` publica

```json
{
  "tissue": {
    "bus": {
      "layers_run": 3,
      "missing_layer": "consensus_loop",
      "state_sync": 28, "hypothesis_broadcast": 28,
      "shared_kv": 28, "shared_kv_reused": 0,
      "consensus_loop": 0, "self_correction": 0,
      "cells_on_board": 1
    },
    "coherence": 0.5,
    "hypotheses_in_flight": 0
  }
}
```

`missing_layer` es el campo que hace accionable el resultado: nombra **cuál** falta, no cuántas.

> Detalle de implementación que costó una hora: el objeto `tissue.bus` se construye **fuera** del
> macro `json!` porque anidarlo dentro dispara el límite de recursión del macro en tiempo de
> compilación. Está en `bus_y_tejido()`.

## 5 · Lo que esto no prueba

- **No prueba que el bus mejore la respuesta.** Prueba que se ejecuta. La mejora se mide en el eje
  de capacidad, y allí la cifra es **4 de 16** con `p = 0,0768`.
- **No prueba que las cinco capas sirvan.** Tres sirven, dos no tienen trabajo, y las dos están
  nombradas como cuello con plan.
- **No cuesta latencia medible**: −0,601 ms de overhead con Δ mínima detectable de 1,623 ms. Se
  declara **indistinguible de ruido**, no «gratis» ([`overhead-cableado-v81.md`](overhead-cableado-v81.md)).
