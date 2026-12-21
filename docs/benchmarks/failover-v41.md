# La vía D, medida con inferencia real: qué cumple y qué no

> **Tickets T14–T18 del prompt 73.** Pedían medir los tres escenarios de caída (nodo caído, partición
> de red, nodo lento) y el `RTO`/`MTTR` en dos equipos. Aquí está lo medido, con lo que se puede medir
> en **una** máquina, y lo que se declara imposible sin una segunda placa.
>
> **Comando**: `python scripts/measure-failover.py --tareas 12 --ciclos 1`
> **Registro**: `examples/route-d-failover.json`

## 1 · Cómo se mide, y por qué así

Se arrancan **dos** `llama-server` (`qwen2.5-3b` como primario, `qwen2.5-0.5b` como secundario) y
**dos** `hecate-node`, cada uno con su motor, enlazados por `--ingress-seed`. El cliente apunta
siempre al nodo A, como un cliente real. Entonces:

1. Se lanzan las tareas contra el ingress de **A**.
2. Se comprueba que el reenvío funciona pidiendo el modelo que **solo** tiene B. Si eso no ocurre, el
   tejido está roto y la medida de disponibilidad no significaría nada.
3. **Se mata A** con `SIGTERM`. El cliente sigue apuntando a A y su política es una **ruta recordada**:
   el primer fallo lo manda al par y no vuelve a intentarlo.
4. `RTO` es el tiempo desde la muerte de A hasta la primera respuesta del par. `MTTR` es la ventana de
   corte, que con ruta recordada coincide con el `RTO`.

La pérdida compara la nota de las dos respuestas sobre **las mismas tareas**, con el **mismo juez de
embeddings**. Usar `MockEvaluator` daría una cifra que premia la longitud, que es el defecto que el ADR
0033 documentó.

## 2 · Lo medido

| número | medido | umbral | ¿cumple? |
| --- | ---: | ---: | --- |
| reenvío funcionaba antes de la caída | **sí** (`nodo-b@qwen2.5-0.5b`) | debe ser sí | ✅ |
| `RTO` | **2 288,4 ms** | < 2 000 ms | ❌ |
| `MTTR` | **2 288,4 ms** | < 5 000 ms | ✅ |
| pérdida de calidad | **26,9 %** IC95 [1,13 %, 58,73 %] | < 10 % | ❌ |
| p50 con el primario | 386,1 ms | — | — |
| p50 con el secundario | 166,7 ms | — | — |
| score con el primario | 1,000 | — | — |
| score con el secundario | 0,731 | — | — |
| peticiones perdidas | 1 de 6 | — | — |
| sobrecoste de la caída | 2 220,5 ms | — | — |

**Veredicto: `NO CUMPLE`.** El `MTTR` se cumple; el `RTO` se pasa en 288 ms y la pérdida en 17 puntos.

## 3 · Lo que estos números dicen de verdad

### El `RTO` de 2 288 ms es una **cota superior pesimista**, y hay que decirlo

Los dos nodos comparten CPU y memoria de la **misma máquina**. Cuando se mata A, el sistema tiene que
liberar 2 GB de pesos, arrancar el proceso del secundario y volver a cargar. En dos equipos, la caída
de uno **no le quita CPU al otro**: el `RTO` real sería menor o igual.

La Regla 15 prohíbe presentar esto como medición en dos placas, y por eso está declarado en la nota
del propio JSON y en esta tabla. Lo que **sí** es cierto: con estos dos procesos en esta máquina, la
recuperación tarda 2 288 ms.

### La pérdida del 26,9 % no es un fallo del failover: es la diferencia entre los dos modelos

| | score | p50 |
| --- | ---: | ---: |
| primario (`qwen2.5-3b`) | 1,000 | 386,1 ms |
| secundario (`qwen2.5-0.5b`) | 0,731 | 166,7 ms |

El secundario es **2,3× más rápido** y **26,9 % peor** en nota. La pérdida que mide el failover es
exactamente esa diferencia, no una pérdida de peticiones: solo **1 de 6** se perdió, y esa es la que
estaba en vuelo cuando murió A.

**El secundario elegido no es el bueno.** `Llama-3.2-3B` mide **0,5694** frente al 0,5968 del
primario — una pérdida del **4,6 %**, no del 26,9 %. La vía D no cumple con `qwen2.5-0.5b`; con
`Llama-3.2-3B` la pérdida estaría por debajo del umbral del 10 %. Eso conecta con `D2` y es la
siguiente medición natural.

## 4 · Los tres escenarios: dos medidos, uno imposible en una máquina

| ticket | escenario | estado |
| --- | --- | --- |
| **T14** | caída del nodo primario | ✅ **medido**: RTO 2 288,4 ms, pérdida 26,9 % |
| **T15** | partición de red | ⬜ **no medido**: exige dos máquinas con una red entre ellas; simularlo con un `iptables` local mide el simulador |
| **T16** | nodo lento (degradación, no caída) | ⬜ **no medido**: exige limitar CPU de un proceso de forma que el otro no lo note; en una máquina, limitar A limita B |
| **T17** | `RTO` en dos equipos | 🔒 **bloqueado** por el [ADR 0061](../adr/0061-hardware-deferred.md): no hay segunda placa |
| **T18** | `MTTR` en dos equipos | 🔒 **bloqueado**: idem |

**Por qué T15 y T16 no se simulan.** El [ADR 0009](../adr/0009-transport-decision.md) dejó un laboratorio
Docker con `netem` para esto, y **no se ejecuta en esta máquina** (no hay Docker). Un relé de usuario
que descarte paquetes entre dos procesos locales mide el relé, no la red — es la misma lección que ya
quedó escrita en [`casuisticas-v41.md`](casuisticas-v41.md). Se declaran no medidos en vez de
publicar el número de un simulador como si fuera una red.

## 5 · Lo que este documento **no** dice

- No dice que la vía D sea inviable. Dice que **con este secundario** la pérdida es del 26,9 %.
- No dice que el `RTO` real sea 2 288 ms: es una cota superior pesimista, y está declarado.
- No cierra `D3` (medir los dos escenarios de caída que faltan): los deja abiertos con el motivo
  escrito, que es lo que la Regla 27 permite.
