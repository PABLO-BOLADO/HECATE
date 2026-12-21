# Vía B · paralelismo real — **no medida**, con el motivo y el primer paso

> Tickets 14–19 del prompt 67. La vía B pide `score ≥ 0,5645` con `p50 ≤ 1430 ms` (la mitad de la
> constante). No se ha medido, y este documento dice por qué y cuál es el primer paso —que **no
> cuesta dinero**.

## 1 · El objetivo, y su problema de instrumento

```text
score(organismo) ≥ 0,5645   ·   latencia_p50 ≤ 1430 ms
```

Y aquí hay una trampa que conviene ver antes de gastar una sesión: **la latencia de este repositorio
está medida sobre respuestas guardadas**, no en vivo. `Fila.ms` es lo que tardó `llama-server` en
generar esa respuesta en su momento. Con un volcado estático, el `p50` es una propiedad **de las
respuestas**, no del reparto entre nodos.

Eso significa que un experimento de paralelismo sobre `emergence-raw-v2.json` **no puede** demostrar
una mejora de latencia: no hay dos nodos generando nada. Para medir la vía B hace falta tráfico real,
y para tráfico real hace falta un backend vivo.

Es la primera vez que el proyecto necesita medir algo **que su instrumento principal no puede ver**, y
por eso se escribe antes de intentarlo.

## 2 · Lo que se intentó, y su resultado

| ticket | qué pedía | qué pasó |
| --- | --- | --- |
| T14 | Docker real, o dos procesos locales | **no ejecutado en esta sesión** |
| T15 | prefill en A, decode en B | **no ejecutado**: sin dos nodos |
| T16 | batch repartido | **no ejecutado** |
| T17 | pipeline paralelo | **no ejecutado** |
| T18 | medir la vía B completa | **no ejecutado** |
| T19 | coste-beneficio de las placas | escrito en [`hardware-acquisition-v40.md`](../operations/hardware-acquisition-v40.md) |

**Ninguno se ha cerrado con «no aplica».** Se cierran con «no intentado», que es distinto y peor: un
«no aplica» dice que el ticket no servía; un «no intentado» dice que la sesión no llegó.

## 3 · El primer paso, que no necesita dinero

El ticket 14 daba dos salidas: Docker, o **dos procesos locales con `--listen` distintos**. La segunda
ya es posible hoy:

```bash
hecate-node serve --node-id a --model m1 --layers 4 \
  --listen 127.0.0.1:18001 --ingress 127.0.0.1:18002 --mock-backend
hecate-node serve --node-id b --model m2 --layers 4 \
  --listen 127.0.0.1:18003 --ingress 127.0.0.1:18004 --mock-backend
```

Dos procesos, dos ingresos, descubrimiento entre ellos. **No es Docker, y no es ARM64, pero son dos
nodos reales en la misma máquina**, que es lo que la vía B necesita para empezar. Su límite hay que
decirlo: comparten CPU y memoria, así que un `p50` ganado ahí puede ser paralelismo de planificador y
no de hardware.

## 4 · Lo que la vía B hereda hecho

| pieza | estado | dónde |
| --- | --- | --- |
| Splitwise (phase splitting) | **implementado** desde `v3.6.0`, ADR 0003 | `mesh-scheduler/src/partition.rs` |
| descarte de células caídas | implementado | `CellFailover`, `metrica_2ter` |
| descubrimiento entre nodos | implementado | `mesh-discovery` |
| emulador de red | existe | `mesh-net-emulator` — **laboratorio, no hardware** (Regla 15) |

La infraestructura de la vía B está escrita y **nunca se ha ejercitado con dos procesos**. Ése es el
ticket que falta, y es de horas, no de dinero.

## 5 · Lo que este documento NO dice

- **No dice que la vía B vaya a funcionar.** Una cascada que paga dos respuestas repartidas entre dos
  nodos sigue pagando dos respuestas; el paralelismo baja latencia, no tokens.
- **No dice que la latencia actual sea mala.** 2859 ms de p50 con un volcado de `llama-server` en esta
  máquina es lo que es; compararlo con 1430 ms es un objetivo de diseño, no una regresión.
- **No cuenta el emulador como hardware.** Sería el fallo que la Regla 15 prohíbe y el que el prompt 62
  pagó caro.
