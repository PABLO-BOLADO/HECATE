# Capa 4 · `consensus_loop` — la capa que no corre

> **Cifra:** **0** ejecuciones del bucle de consenso en 28 peticiones. Es la **capa que falta**
> (`missing_layer = "consensus_loop"`).
>
> Fuente: `examples/bus-overhead-v81.json` → `con_bus.bus_informe.consensus_loop` y
> `con_bus.bus_informe.missing_layer`.

## Qué mide

Cuántas veces el tejido **itera** sobre las propuestas de las células hasta que se estabilizan, en
lugar de agregar una sola vez y devolver. Es la capa que separa *votar* de *consensuar*.

## La cifra

| variante | `consensus_loop` | `layers_run` | `missing_layer` |
| --- | ---: | ---: | --- |
| `HECATE_BUS=1` | **0** | **3 de 5** | `consensus_loop` |
| `HECATE_BUS=0` | **0** | **0 de 5** | `state_sync` |

## Por qué es 0, y por qué eso no es un fallo del bus

`consensuar_grupos` existe, está probada y no se llama en el camino de la petición porque **exige un
grupo**: dos o más células con propuestas sobre la misma tarea. Hoy el tejido consulta **3 células**
pero cada tarea se resuelve con una, así que no hay grupo que consensuar.

La capa no corre porque **no hay nada que consensuar**, no porque el cable esté mal. La diferencia
es diagnóstica: si el cable estuviera mal, `missing_layer` valdría lo mismo con y sin bus. Vale cero
distinto — `state_sync` sin bus, `consensus_loop` con bus — y eso prueba que el orden de ejecución
es real.

## La consecuencia sobre el eje de capacidad

Es el cuello que el eje de capacidad nombra con todas las letras:

> *«agregacion: el tejido consulta tres celulas y elige por acuerdo, pero no compone; el consenso no
> gana donde el router acierta»*

**3 de 5 capas con 0 de 5 en la variante de control** es el resultado de R83: el bus está **en el
camino**, y dos de sus cinco capas no tienen trabajo que hacer. El plan es darles trabajo —dos
células por tarea y una ronda de revisión— y volver a medir, no declarar la capa cumplida porque el
módulo exista.

## Cómo se comprueba

```bash
curl -s localhost:8080/health | jq .tissue.bus.consensus_loop, .tissue.bus.missing_layer
HECATE_BUS=0 cargo test -p hecate_node --test bus_cableado
```
