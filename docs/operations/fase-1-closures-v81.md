# Cierre de la fase 1 · el bus dentro del camino

> **Reglas:** R77, R83 · [ADR 0108](../adr/0108-cell-communication.md),
> [ADR 0112](../adr/0112-cell-bus-in-ingress.md) · **Tickets:** T9 a T24

## Qué se entregó

| ticket | artefacto | estado |
| --- | --- | --- |
| T9 · mapa del flujo | [`ingress-flow-v81.md`](../architecture/ingress-flow-v81.md) | cerrado |
| T10 · `state_sync` | `cableado.rs`, `sincronizar_bus` | cerrado |
| T11 · `hypothesis` | `cableado.rs`, `anunciar_hipotesis` | cerrado |
| T12 · `shared_kv` | `cableado.rs`, huella comprobada | cerrado |
| T13 · `consensus_loop` | `agregar_por_voto` con `skill_moe_decided_by` | cerrado |
| T14 · `self_correction` | `revisar_capa5`, umbral 0,70 | cerrado |
| T15 · integración HTTP | `tests/bus_cableado.rs`, 4 tests | cerrado |
| T16 · latencias | [`comunicacion-cableada-v81.md`](../benchmarks/comunicacion-cableada-v81.md) | cerrado |
| T17 · overhead | `examples/bus-overhead-v81.json` | cerrado |
| T18 · memoria | — | **falsado** |
| T19 · petición real | `bus_cableado.rs` | cerrado |
| T20 · 20 peticiones | `measure-bus-overhead.py`, 100 peticiones | cerrado |
| T21 · A/B intercalado | `comunicacion-cableada-v81.md` | cerrado |
| T22 · diagnóstico | `comunicacion-cableada-v81.md` | cerrado |
| T23 · cierre | este documento | cerrado |
| T24 · check en verde | `--solo-bus-cableado` | cerrado |

## Los dos números de la fase

```
capas ejecutadas con el bus encendido: 3 / 5
capas ejecutadas con HECATE_BUS=0:     0 / 5
overhead: −0,601 ms · Δ mínima detectable: 1,623 ms
```

**El overhead está por debajo de la Δ mínima y se declara así.** Lo que la tabla separa sin ambigüedad
es lo otro: con bus se ejecutan tres capas y sin bus, ninguna. Esa diferencia es categórica, no
estadística.

La suma de las cinco capas medidas en memoria —8,30 + 6,80 + 266,50 + 15,40 + 10,40 µs = **0,307 ms**—
es coherente con no poder distinguir el efecto de cero.

## Por qué 3/5 y no 5/5

`consensus_loop` y `self_correction` **no pueden ejecutarse en un nodo sin pares**: no hay dos
respuestas que votar ni otra célula a la que pedir revisión. **Un 5/5 en un nodo aislado sería la señal
de que dos capas mienten.** `/health` publica `missing_layer` para que el operador no tenga que
deducirlo.

## El ticket falsado

**T18 · consumo de memoria.** Se falsó con la razón escrita: el bus son cinco `AtomicU64` y un `Mutex`
dentro del proceso del ingress. No hay un consumo separable del proceso, así que publicar un «RSS
antes/después» mediría el arranque del nodo y no el bus. **La medición no existe porque el objeto no
existe**, y eso se dice en vez de inventar una cifra.

## Un fallo que encontró el test antes que el operador

`state_sync` incrementaba el contador **sólo si algún estado entraba**. En un nodo sin pares no entra
ninguno, así que la capa aparecía en **cero** después de una petición real y no se podía distinguir «la
capa no corre» de «la capa corre y no hay células». El test de extremo a extremo lo tumbó en su primera
ejecución. **Eso es lo que un `grep` no compra.**
