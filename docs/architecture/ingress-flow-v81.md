# El flujo de una petición con el bus dentro · R83

> **Reglas:** R77, R83 · [ADR 0108](../adr/0108-cell-communication.md),
> [ADR 0112](../adr/0112-cell-bus-in-ingress.md)
>
> Este documento existe porque el fallo de la ronda 80 no fue de código: fue de **mapa**. Las cinco
> capas estaban escritas y ninguna estaba en el dibujo del camino. Aquí está el dibujo.

## 1 · El camino antes de la ronda 81

```
POST /v1/completions
  └─ dispatch()                       ingress.rs
       └─ completions()               parseo del JSON
            └─ complete()             envoltorio de calidad
                 └─ complete_sin_puntuar()
                      ├─ resolve_skill(prompt)          heurística léxica
                      ├─ router.route(query)            elige expertos
                      ├─ forward_once()                 llama al backend
                      └─ agregar_por_*()                combina respuestas
```

**Cinco pasos, ninguno de los cuales coordina nada.** El router elige una célula, el ingress le pide
la respuesta y la devuelve. Si hay tres candidatas, se queda con la primera y cancela las demás.

Ese camino **es un router**. Y por eso el eje de capacidad midió 0 solo-tejido / 22 solo-router: no
había tejido que midiera, había un repartidor con cinco módulos de coordinación al lado.

## 2 · El camino con el bus dentro

```
POST /v1/completions
  └─ dispatch()
       └─ completions()
            └─ complete()                              ← capa 5 entra AQUÍ
                 ├─ complete_sin_puntuar()
                 │    ├─ sincronizar_bus(prompt)       ← capas 1, 2 y 3 entran AQUÍ
                 │    │    ├─ state_sync      publica estado de las células en la pizarra
                 │    │    ├─ hypothesis      anuncia qué explora esta célula
                 │    │    └─ shared_kv       recupera o publica el contexto de la tarea
                 │    ├─ resolve_skill(prompt)
                 │    ├─ router.route(query)
                 │    ├─ forward_once()
                 │    └─ agregar_por_voto()            ← capa 4 entra AQUÍ
                 │         └─ consensus_loop  vota ponderando por confianza
                 └─ revisar_capa5(prompt, respuesta)   ← capa 5
                      └─ self_correction   pide revisión si la confianza < 0,70
```

## 3 · Por qué cada capa va donde va, y no en otro sitio

| capa | punto | por qué **ahí** | qué pasaría en otro sitio |
| --- | --- | --- | --- |
| `state_sync` | antes de repartir | el reparto necesita saber qué células hay y con qué confianza | después de repartir, el estado llegaría tarde para decidir |
| `hypothesis_broadcast` | al elegir | el anuncio sirve para que otra no repita el camino | al final, la otra ya lo habría repetido |
| `shared_kv` | antes de inferir | el *prefill* es lo que se ahorra; después ya se pagó | al final, no ahorra nada |
| `consensus_loop` | al agregar | es el único punto donde coexisten las respuestas candidatas | antes, no hay nada que votar |
| `self_correction` | después de responder | necesita la respuesta y su confianza, que solo existen al final | antes, no hay nada que revisar |

**El orden no es una preferencia de estilo.** Una capa en el sitio equivocado se ejecuta y no sirve;
es exactamente el fallo que R83 prohíbe.

## 4 · Qué se publica, y dónde se ve

`GET /health` → `tissue.bus`:

```json
{
  "state_sync": 3,
  "hypothesis_broadcast": 3,
  "shared_kv": 3,
  "shared_kv_reused": 2,
  "consensus_loop": 0,
  "self_correction": 0,
  "cells_on_board": 1,
  "layers_run": 3,
  "missing_layer": "consensus_loop"
}
```

- **`layers_run`** es la cifra que R83 exige. En cero significa que el cableado se rompió.
- **`missing_layer`** dice **cuál** falta, que es lo único accionable de una tabla de cinco números.
- **`consensus_loop: 0`** en un nodo sin pares es correcto y se declara: no hay respuestas que votar.
  Un nodo que dijera `1` sin pares estaría mintiendo.
- **`cells_on_board`** distingue «la capa corre y no hay células» de «la capa no corre». Son dos
  fallos distintos y con un solo contador se leerían igual.

## 5 · El interruptor del A/B

`HECATE_BUS=0` apaga la capa síncrona sin recompilar. Es lo que permite el A/B **intercalado** de R3
y R48: las dos variantes en la misma sesión, alternando peticiones sobre el mismo proceso.

Sin el interruptor habría que compilar dos binarios y comparar entre compilaciones, y entonces la
diferencia podría venir del compilador en vez del bus.

**Por omisión va encendido.** Un flag apagado por defecto convertiría el cableado en una declaración,
que es el fallo que R83 corrige.

## 6 · Lo que este cableado **no** hace todavía

- **El consenso no se ejecuta en un nodo sin pares.** `consensus_loop` queda en 0 porque no hay
  respuestas que votar. En un tejido real, con dos o más células respondiendo, sí corre.
- **La autocorrección pide revisión pero no la aplica.** Cambiar la respuesta por lo que diga el
  revisor es una política nueva, y una política nueva exige su A/B. Hoy se cuenta; mañana se decide
  con la cifra.
- **El bus es in-process.** No hay transporte de red nuevo. El `IngressState` lo comparte entre las
  tareas del mismo proceso, que es lo que hace falta para un nodo. Llevarlo a la trama es trabajo del
  ADR 0108 §5 y no de esta ronda.
