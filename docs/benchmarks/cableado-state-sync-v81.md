# Capa 1 · `state_sync` en el camino HTTP

> **Cifra:** **28** sincronizaciones de estado en **28** peticiones medidas. Antes de cablear el
> bus: **0**.
>
> Fuente: `examples/bus-overhead-v81.json` → `con_bus.bus_informe.state_sync`.

## Qué mide

Cuántas veces se ejecuta la capa 1 del bus (`sincronizar_estado`) cuando entra una petición por
`/v1/chat/completions`. Una ejecución cuenta **aunque no se acepte ningún estado**: el contador mide
**ejecuciones de la capa**, no estados aceptados. La diferencia importa y costó un error entero de
diagnóstico — ver §3.

## La cifra

| variante | `state_sync` | `cells_on_board` | peticiones |
| --- | ---: | ---: | ---: |
| `HECATE_BUS=1` | **28** | 1 | 28 |
| `HECATE_BUS=0` | **0** | 0 | 28 |

28 de 28: **una por petición, sin excepción**. Si el número fuera menor que el de peticiones, la capa
estaría en un camino que a veces no se recorre, y R83 lo prohíbe: un módulo que ningún camino llama
no es una capa.

## Por qué esta capa va primero

Sin `state_sync` las otras cuatro no tienen de dónde partir: `hypothesis` anuncia, `shared_kv`
comparte, `consensus_loop` agrega y `self_correction` revisa — todas sobre un estado que alguien
tuvo que publicar. Con `state_sync` a 0 las otras cuatro también dan 0, y es lo que se ve en la
columna `sin_bus` del artefacto.

## El error que costó un diagnóstico

La primera implementación incrementaba el contador **solo cuando se aceptaba un estado**. En un nodo
sin pares, ningún estado entraba, así que la capa leía **0** y «el bus no se ejecuta» era
indistinguible de «se ejecuta y no hay con quién». Lo cazó el test de extremo a extremo en su
**primera** corrida: comparaba cero antes y positivo después, y vio cero en los dos lados.

**La lección, que es general:** un contador que mide el *resultado* de una capa confunde «no corre»
con «corre y no encuentra nada». El contador mide **ejecuciones**; cuántas células hay en la pizarra
lo dice `cells_on_board`, que es otro campo y responde otra pregunta.

## Cómo se comprueba

```bash
.venv/Scripts/python.exe scripts/measure-bus-overhead.py   # escribe examples/bus-overhead-v81.json
cargo test -p hecate_node --test bus_cableado              # 4 tests de extremo a extremo
curl -s localhost:8080/health | jq .tissue.bus.layers
```
