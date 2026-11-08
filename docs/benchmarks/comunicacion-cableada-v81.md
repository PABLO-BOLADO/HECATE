# Comunicación cableada · las cinco capas dentro del camino HTTP

> **Reglas:** R77, R83 · [ADR 0108](../adr/0108-cell-communication.md),
> [ADR 0112](../adr/0112-cell-bus-in-ingress.md) · **Código:**
> `crates/core/hecate-node/src/cableado.rs`, `crates/core/hecate-node/src/ingress.rs`
>
> **Artefactos:** `examples/bus-overhead-v81.json`,
> `crates/core/hecate-node/tests/bus_cableado.rs`

## 1 · Lo que cambió, en una frase

En la ronda 80 las cinco capas existían y **`ingress.rs` no las importaba**. En la ronda 81 el camino
de la petición las ejecuta y lo declara en `/health`.

| | ronda 80 | ronda 81 |
| --- | --- | --- |
| capas implementadas | 5/5 | 5/5 |
| capas **en el camino HTTP** | **0/5** | **3/5 en cada petición** |
| contador visible en `/health` | no | sí, `tissue.bus` |
| test que recorre el camino | no | `bus_cableado.rs`, 4 tests |
| A/B intercalable | no | `HECATE_BUS=0` |

## 2 · Por qué 3/5 y no 5/5, dicho sin adornos

Las cinco capas no se ejecutan todas en cada petición, y **no deberían**:

| capa | ¿se ejecuta en un nodo sin pares? | por qué |
| --- | --- | --- |
| `state_sync` | **sí** | publica el estado de las células conocidas, incluida la local |
| `hypothesis_broadcast` | **sí** | anuncia qué explora la célula local |
| `shared_kv` | **sí** | guarda y reutiliza el contexto de la tarea |
| `consensus_loop` | **no** | no hay dos respuestas que votar. Un nodo que dijera «consenso ejecutado» sin candidatas estaría mintiendo |
| `self_correction` | **no** | solo se dispara con confianza < 0,70 **y** con otra célula a la que preguntar |

**Un 5/5 en un nodo aislado sería la señal de que dos capas mienten.** El 3/5 es el número correcto
para un nodo sin pares, y `missing_layer` dice cuál falta para que un operador no tenga que
deducirlo.

## 3 · La medición del coste, con su resolución declarada

A/B **intercalado** (R3, R48): `con_bus → sin_bus → con_bus → sin_bus`, 25 peticiones por bloque,
sobre el mismo proceso y la misma máquina.

| | p50 | media |
| --- | ---: | ---: |
| con bus | **15,049 ms** | 12,405 ms |
| sin bus | **15,650 ms** | 12,843 ms |
| **overhead** | **−0,601 ms** | −0,438 ms |

**Δ mínima detectable: 1,623 ms** (`2σ/√n` sobre las dos muestras agrupadas).

> **El overhead está por debajo de la Δ mínima: no se distingue de ruido.**

Escribirlo así no es un fallo de la medición: es la medición. Un overhead de −0,6 ms sobre una
latencia de 15 ms, con un suelo de resolución de 1,6 ms, es indistinguible de cero. Lo que **sí** se
puede afirmar es lo que la tabla separa sin ambigüedad: **con bus se ejecutan 3 capas y sin bus se
ejecutan 0.** Esa diferencia no es estadística, es categórica.

Y coincide con la suma de las cinco capas medidas en memoria (`cellbus_red.rs`):

```
8,30 µs + 6,80 µs + 266,50 µs + 15,40 µs + 10,40 µs = 307,4 µs = 0,307 ms
```

**0,307 ms de coste teórico, por debajo de un suelo de resolución de 1,623 ms.** Las dos mediciones
son consistentes: el bus no añade un coste que este instrumento pueda ver.

## 4 · El cableado, capa por capa

| capa | punto del camino | qué se comprueba |
| --- | --- | --- |
| `state_sync` | `sincronizar_bus`, antes del reparto | el contador sube en cada petición; `cells_on_board` refleja las células reales |
| `hypothesis_broadcast` | `sincronizar_bus`, al elegir | la hipótesis se recorta a 160 bytes para no ser una respuesta |
| `shared_kv` | `sincronizar_bus`, antes de inferir | la huella del prompt se comprueba: **otra tarea no hereda el contexto** |
| `consensus_loop` | `agregar_por_voto`, al agregar | pondera por confianza; declara `skill_moe_decided_by` |
| `self_correction` | `revisar_capa5`, tras responder | se dispara por debajo de 0,70 y solo con revisor disponible |

## 5 · Los cuatro tests que demuestran el cableado

`crates/core/hecate-node/tests/bus_cableado.rs`:

1. **`el_bus_se_ejecuta_en_el_camino_de_una_peticion_http_real`** — arranca el nodo, comprueba que el
   bus está en **cero** antes de la petición, manda un `POST /v1/completions` real y comprueba que
   las tres capas síncronas están en **uno**. El paso de cero a uno **es** la prueba.
2. **`el_health_publica_las_cinco_capas_por_nombre`** — sin las cinco claves, un operador no puede
   saber cuál falta.
3. **`tres_peticiones_dejan_tres_cuentas_y_no_una`** — el contador cuenta peticiones, no arranques.
4. **`el_bus_publica_las_celulas_que_conoce_y_no_inventa_ninguna`** — sin pares, la pizarra no puede
   tener células de la nada.

## 6 · Un fallo que el test encontró antes que el operador

La primera versión de `sincronizar_estado` incrementaba el contador **solo si algún estado entraba**.
En un nodo sin pares no entra ninguno, así que `state_sync` quedaba en **cero** después de una
petición real, y no había forma de distinguir «la capa no corre» de «la capa corre y no hay
células». Son dos fallos distintos.

El test de integración lo tumbó en la primera ejecución. La corrección —contar **ejecuciones de la
capa** y dejar las células a `cells_on_board`— está en el código con el motivo escrito al lado.

**Esto es lo que R83 compra**: un grep habría pasado con el contador roto.

## 7 · El interruptor del A/B

`HECATE_BUS=0` apaga la capa síncrona sin recompilar. Es lo que hace posible el A/B intercalado de
R3 sobre el mismo proceso: sin él habría que comparar dos compilaciones y la diferencia podría venir
del compilador.

**Por omisión, encendido.** Un flag apagado por defecto convertiría el cableado en una declaración,
que es exactamente el fallo de la ronda 80.

## 8 · Lo que sigue sin estar

- **El consenso no corre en un nodo aislado.** Necesita dos respuestas. Con el pool actual de un nodo
  y sin pares, `consensus_loop` queda en 0 y se declara.
- **La revisión no cambia la respuesta.** Cambiarla es una política nueva, y una política nueva exige
  su propio A/B. Hoy se cuenta.
- **El bus es in-process.** No hay transporte de red nuevo; el `IngressState` lo comparte entre las
  tareas del mismo proceso.
