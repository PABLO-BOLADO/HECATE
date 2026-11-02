# Veredicto de volumen — `v4.0.1`: 151 tickets cerrados y cero vías cumplidas

> Ticket 38 del prompt 70. Es la foto del release, con las dos mitades separadas: **lo que está
> cerrado** y **lo que sigue sin resolverse**. Ninguna de las dos se maquilla para que la otra parezca
> mejor.

## 1 · Las dos mitades

| | estado |
| --- | --- |
| **inventario** | **151 tickets, 0 huérfanos**, cada uno con un verificador ejecutado |
| **backlog** | **2 trabajos** (`C3`, `C4`), los dos pidiendo la misma placa |
| **vías** | **0 de 3**, con su cifra y su condición de reapertura |
| **release** | **`v4.0.1`** por la regla 31: inventario cerrado, ninguna vía cumplida |

## 2 · El inventario, que es lo que este prompt venía a hacer

| estado | tickets | qué los respalda |
| --- | ---: | --- |
| `cerrado` | **92** | una ruta, un ADR, un commit o una métrica que existe |
| `falsado` | **10** | una medición publicada con la cifra que refuta |
| `eliminado_con_ADR` | **45** | un ADR con su condición de reapertura |
| `abierto_con_dueno` | **4** | `C3` y `C4` en `backlog.md`, con fecha |
| `huerfano` | **0** | — |

**151, no 158.** Contados desde los títulos de los cinco prompts de origen: 32 + 16 + 10 + 31 + 32 =
121, más **30** del prompt 69. El enunciado sumaba 32 ahí y eran 30. La diferencia se publica en vez de
cuadrarse.

### Lo que cambió en este prompt

| antes | ahora |
| --- | --- |
| «cerrado» era una frase en un documento | **cada fila ejecuta una orden de shell y la 151 pasan** |
| el recuento dependía de la memoria de la sesión | **lo produce `build-ticket-inventory.py` desde la fuente** |
| nada impedía que un ticket se quedara sin estado | **el paso 25 de `verify.sh` falla con un solo huérfano** |
| el control negativo no existía | **cuatro verificadores falsos salen `huerfano`, probado** |

## 3 · Las tres vías

### Vía A · cerrada por dos caminos independientes

| prueba | cifra |
| --- | --- |
| la frontera de la cascada (`metrica_29`) | 0,6009 cuesta **21,5 tokens**; el objetivo era 14,8 |
| la señal previa (`measure-consroute-combined.py`) | **AUC 0,7671**, IC95 [0,6713, 0,8502] |

Y un hallazgo del ticket 21 que no estaba en el enunciado: la **confianza** sola da **0,7990**, mejor
que el estado oculto de 896 dimensiones, y **añadirle el estado oculto la hunde a 0,7671**. Más
característica no es más señal. Pero la confianza es **posterior**: solo existe después de generar, así
que sirve para verificar en una cascada, no para enrutar antes de pagar.

### Vía B · falsada con inferencia real

| configuración | p50 | p95 |
| --- | ---: | ---: |
| 1 nodo, 16 hilos | 2294,1 ms | 2410,0 ms |
| 2 nodos, 8 + 8 hilos | **2186,3 ms** | 2386,8 ms |

**−4,7 %, IC95 [−169, −23] ms, P(mejor) = 1,0.** La ganancia es real y es un séptimo de la que la vía
pedía. **2186 contra 1430: 756 ms de distancia.** La causa está medida: los dos nodos comparten CPU y
memoria, así que repartir hilos no añade cómputo. `B1` y `B3` atacaban el reparto de CPU cuando el
cuello es la memoria, y se eliminan con esa cifra (ADR 0053).

### Vía C · el bloqueo cambió de naturaleza

| antes (ADR 0046, cuatro prompts) | ahora (ADR 0054) |
| --- | --- |
| «falta `aarch64-linux-gnu-gcc`» | **compila con zig**; binario de 7 247 808 B, `e_machine = 0xb7` |
| el bloqueo era una dependencia C (`ring`) | el bloqueo es **una placa** |
| tres rutas abiertas, ninguna intentada | **dos rutas eliminadas**, una bloqueada, `C3`/`C4` con dueño |

## 4 · El porcentaje

**36,56 %**, otra vez sin moverse, y por la misma razón que en la `v4.0.0`: lo que se cerró era deuda,
no producto. Ninguna capacidad nueva entró en el camino de la petición en este prompt — el bandido de
Thompson ya estaba, y lo que se hizo fue **medirlo** (T9 del prompt 69) y ahora **comprobar que su
falsación no depende de la semilla** (`metrica_30`: rango [0,4331, 0,5154], ninguna semilla lo rescata).

## 5 · Lo que este veredicto no dice

- **No dice que el proyecto esté terminado.** Dice que su lista de tareas lo está: dos filas, y las dos
  son hardware.
- **No dice que las vías estén cerca.** La B necesita dos máquinas de verdad; la C necesita la placa
  que ya tiene binario; la A necesita una señal que no existe entre las que esta máquina puede obtener.
- **No dice que el backlog no vaya a crecer.** Dice que si crece por encima de quince el push se para
  (paso 24) y que si un ticket se queda sin evidencia también (paso 25).

## 6 · Lo que queda, en una frase

Toda la deuda del proyecto cabe en una: **una placa ARM64**. `C3` y `C4` son la misma compra. La vía B
necesitaría dos, y su cifra actual no la justifica ([`via-b-cost-benefit-v41.md`](via-b-cost-benefit-v41.md)).
