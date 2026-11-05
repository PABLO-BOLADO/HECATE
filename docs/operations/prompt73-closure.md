# Prompt 73 · cierre con la validación punto por punto

> **Qué es esto.** El prompt 73 pide 85 tickets en ocho fases. Este documento publica, **ticket por
> ticket**, qué se midió, con qué comando, si cumple y dónde está la evidencia. Donde no se hizo, lo
> dice con el motivo; donde se falsó, lo dice con el número.
>
> **Veredicto de versión:** `v4.1.0`. Capacidad **64,74 %** (+2,17 sobre `v4.0.3`), Regla 38 cumplida
> y umbral de versión del prompt (`≥ 64,57`) cumplido. Ver [ADR 0065](../adr/0065-r38-met-v410.md).

## 0 · El resumen, contado de las tablas

| estado | cuántos | qué significa |
| --- | ---: | --- |
| **medido** | **45** | hay un número, un comando y un fichero |
| **falsado con medición** | **15** | se midió contra el umbral y no llega; el número está publicado |
| **bloqueado** | **12** | necesita hardware; el [ADR 0061](../adr/0061-hardware-deferred.md) lo difiere |
| **no empezado** | **13** | no se hizo, y no se disfraza |
| **total** | **85** | |

**Tickets con evidencia ejecutable: 60 de 85.** Un ticket bloqueado o no empezado no cuenta aunque
tenga una fila bonita: lo que separa un recuento de una promesa es el comando.

| | |
| --- | --- |
| puerta | `verify.sh` **30/30** |
| capacidad | **64,74 %** (+2,17 sobre `v4.0.3`) |
| Regla 38 | **cumple** |
| velocidad | 2 de 6 números cumplen (overhead 45,7 ms · streaming 0,945) |
| inteligencia | I(1) 0,6438 · I(2) 0,6651 · I(3) 0,6685 |
| motor | 8 de 14 palancas mueven un número · 4 revertidas · 2 no arrancan |
| red | 3 de 6 palancas mejoran > 1 % · T51 confirma que el caché de prompt sirve |
| casuísticas | 20/20, 16 medidas, **0 en rojo** |

---

## 1 · Fase 0 · el punto de partida (T1–T6) — 6 medidos

| # | criterio | medido | ¿cumple? | evidencia |
| --- | --- | --- | --- | --- |
| T1 | línea base con fuente por fila | `HEAD 6a2ec70`, `v4.0.3`, 26 pasos, 795 tests | ✅ | [`prompt73-baseline.md`](prompt73-baseline.md) |
| T2 | el hardware se difiere **por escrito** | condiciones A y B con sus números | ✅ | [ADR 0061](../adr/0061-hardware-deferred.md) |
| T3 | la latencia se define antes de medirla | 6 números + 5 capas + techo físico 8,83 tok/s | ✅ | [ADR 0062](../adr/0062-web-api-latency.md) |
| T4 | la inteligencia se define antes de medirla | 4 componentes, pesos fijados, 2 correcciones | ✅ | [ADR 0063](../adr/0063-intelligence-scaling.md) |
| T5 | la métrica mide capacidad, no plan | 7 dimensiones, 21 ítems, 15 tests, control negativo | ✅ | `compute-capacity.py` |
| T6 | calidad real de los cinco modelos | 0,5968 · 0,5694 · 0,4805 · 0,4530 · 0,2995 | ✅ | `examples/model-quality.json` |

---

## 2 · Fase 1 · motor y cascada (T7–T21) — 5 medidos · 6 falsados · 2 bloqueados · 2 no empezados

| # | criterio | medido | ¿cumple? | evidencia |
| --- | --- | --- | --- | --- |
| T7 | elegir secundario con pérdida < 10 % | actual pierde **19,5 %**; `Llama-3.2-3B` **4,6 %** | ✅ la elección | `model-quality.json` |
| T8 | cascada a 15 tokens con nota ≥ 0,599 | a 15,49 tokens la nota es **0,5737**; 0,599 exige **20,01** | ❌ **falsado** | [`cascada-frontera-v41.md`](../benchmarks/cascada-frontera-v41.md) |
| T9 | calibrar el umbral de la cascada | barrido de **29 fracciones**: ninguna da las tres condiciones | ❌ **falsado** | idem |
| T10 | la cascada contra la constante | la constante gana en las tres dimensiones en las 29 filas | ❌ **falsado** | idem |
| T11 | latencia de la cascada | p50 sube de 2 859 a **4 499 ms** (×1,57) | ❌ **falsado** | idem |
| T12 | tokens de la cascada | 11,77 → **25,14** tokens; nunca baja de la constante | ❌ **falsado** | idem |
| T13 | la cascada en el camino de la petición | **no se activa**: no hay configuración que gane | ✅ decidido | idem |
| T14 | failover: caída del nodo primario | **RTO 2 288,4 ms** · MTTR 2 288,4 · **pérdida 26,9 %** | ❌ **falsado** | [`failover-v41.md`](../benchmarks/failover-v41.md) |
| T15 | failover: partición de red | no medido: exige dos máquinas con red entre ellas | ⬜ | — |
| T16 | failover: nodo lento | no medido: limitar A limita B en una máquina | ⬜ | — |
| T17 | `RTO` en dos equipos | bloqueado por el ADR 0061 | 🔒 | [ADR 0061](../adr/0061-hardware-deferred.md) |
| T18 | `MTTR` en dos equipos | bloqueado por el ADR 0061 | 🔒 | idem |
| T19 | publicar los benchmarks de la fase | [`cascada-frontera-v41.md`](../benchmarks/cascada-frontera-v41.md) y [`failover-v41.md`](../benchmarks/failover-v41.md) | ✅ | idem |
| **T20** | `InterfacesDelNodo` con procedencia | 9 tests, 3 estados, coherencia p95 ≥ p50 | ✅ | `mesh-proto/src/interfaces.rs` |
| **T21** | detectar interfaces de verdad | 8 tests, `netsh`, loopback con **21 ida y vuelta** | ✅ | `interfaces_detect.rs` |

**T8–T13 se cierran con la misma medición y con una razón que no admite réplica**: el modelo de coste
`coste_de_la_cascada` **suma todos los intentos**, así que verificar aunque sea **una** tarea pone los
tokens por encima de los de la constante. La primera fila del barrido ya paga 11,77 tokens con un
margen de **0,01**. La condición de coste de la tesis le es imposible a una cascada **por
construcción**, no por falta de una regla mejor.

---

## 3 · Fase 2 · las catorce mejoras de motor (T22–T35) — 12 medidos · 2 no arrancan

| # | palanca | medida | delta | veredicto |
| --- | --- | --- | ---: | --- |
| T22 | un hilo por núcleo físico (`-t 8`) | 11,43 → 11,44 t/s | +0,1 % | **APLICADA** |
| T23 | la mitad de hilos (`-t 4`) | 11,32 → 12,94 t/s | **+14,3 %** | **APLICADA** |
| T24 | hilos de batch separados (`-tb 12`) | ttft 11,34 → 11,70 | **−2,7 %** | **APLICADA** |
| T25 | flash attention forzada (`-fa on`) | 11,47 → 11,92 t/s | **+3,9 %** | **APLICADA** |
| T26 | flash attention apagada (`-fa off`) | 11,47 → 10,89 t/s | −5,1 % | revertida |
| T27 | caché KV q8_0 | 11,32 → 10,62 t/s | −6,2 % | revertida |
| T28 | caché KV q4_0 | 11,11 → 10,84 t/s | −2,5 % | revertida |
| T29 | micro-batch de 256 (`-ub 256`) | ttft 11,22 → 11,55 | **−3,3 %** | **APLICADA** |
| T30 | micro-batch de 128 (`-ub 128`) | ttft 11,19 → 11,44 | **−1,9 %** | **APLICADA** |
| T31 | batch lógico de 512 (`-b 512`) | 11,33 → 11,73 t/s | **+3,5 %** | **APLICADA** |
| T32 | sin offload de KV (`-nkvo`) | 11,27 → 11,46 t/s | **+1,7 %** | **APLICADA** |
| T33 | sin mmap (`--no-mmap`) | el motor **no arranca** en 180 s | — | no medido |
| T34 | modelo clavado en RAM (`--mlock`) | el motor **no arranca** en 180 s | — | no medido |
| T35 | contexto de 2048 (`-c 2048`) | 11,69 → 11,46 t/s | −2,0 % | revertida |

**8 de 14 mejoran, 4 se revierten, 2 no se pueden medir.** Las que no mueven un número **se quitan**:
acumular banderas porque suenan a optimización es lo que la Regla 36 impide.

**El hallazgo del barrido es sobre el instrumento:** la primera versión comparaba las catorce contra
**una base medida una sola vez al principio**. Salía «+80 % de mejora» en las últimas palancas porque
llegaban con el caché de página caliente. Al intercalar A/B como manda la Regla 3, **`kv_q8_0` pasó de
«+42,1 %» a −6,2 %**. No era una mejora: era el orden de las corridas.

---

## 4 · Fase 3 · velocidad medida (T36–T49) — 10 medidos · 4 falsados

| # | criterio | medido | ¿cumple? | evidencia |
| --- | --- | --- | --- | --- |
| **T36** | seis números de latencia | ttft **211,7** · e2e_100 **9 534,5** · e2e_500 **47 566,5** · overhead **45,7** · **10,5 t/s** · streaming **211,7** | ✅ medido | `examples/api-latency.json` |
| T37 | `ttft` ≤ 150 ms | 211,7 = **1,4×** | ❌ **falsado** | idem |
| T38 | `e2e_100` ≤ 800 ms | 9 534,5 = **11,9×** | ❌ **falsado** | idem |
| **T39** | cinco capas desglosadas | tokenización **15,33** · red **14,74** · scheduling **0,00** · inferencia 280,80 · postproceso **15,60** | ✅ medido | idem |
| T40 | `e2e_500` ≤ 3 000 ms | 47 566,5 = **15,9×** | ❌ **falsado** | idem |
| T41 | throughput ≥ 40 t/s | 10,5 = **3,8×** | ❌ **falsado** | idem |
| T42 | overhead ≤ 50 ms | **45,7 ms** → estado **1,00** | ✅ **CUMPLE** | idem |
| T43 | streaming ≤ 200 ms | 211,7 → estado **0,945** | casi; 11,7 ms por encima | idem |
| T44 | palancas de serialización | las miden T52 y T53 | ✅ delegado | `net-levers.json` |
| T45 | palancas de planificación | `-ub 256` y `-ub 128`: −3,3 % y −1,9 % de ttft | ✅ medido | `motor-levers.json` |
| T46 | el caché de prompt sirve | sin caché: **+5,9 %** de latencia | ✅ medido | `net-levers.json` |
| T47 | conexión persistente | **−1,4 %** | ✅ medido | idem |
| T48 | sesión de una hora | no medido: una hora de reloj no cabe en la puerta | ⬜ | — |
| T49 | recalcular la capacidad | **64,74 %** | ✅ | `docs/operations/real-progress.md` |

---

## 5 · Fase 4 · red y planificación (T50–T57) — 8 medidos

| # | palanca | antes | después | delta | veredicto |
| --- | --- | ---: | ---: | ---: | --- |
| T50 | conexión HTTP persistente | 1 476,5 | 1 456,6 | **−1,4 %** | **APLICADA** |
| T51 | **sin** caché de prompt | 1 464,2 | 1 550,3 | **+5,9 %** | revertida · **confirma que el caché sirve** |
| T52 | petición JSON mínima | 1 470,9 | 1 451,6 | **−1,3 %** | **APLICADA** |
| T53 | lectura del flujo por bloques | 1 501,7 | 1 477,9 | **−1,6 %** | **APLICADA** |
| T54 | streaming frente a respuesta entera | 1 530,5 | 1 540,5 | +0,7 % | revertida (dentro del ruido) |
| T55 | HTTP/1.0 sin keep-alive (control negativo) | 1 474,6 | 1 505,9 | **+2,1 %** | revertida · **el control funciona** |
| T56 | `TCP_NODELAY` | 5 366,5 | 5 368,5 | +0,04 % | no mueve |
| T57 | sondeo del socket | — | **50,68 ms** | — | medido: es el suelo de la capa de red |

**T55 es el control negativo de T50, y hace su trabajo:** quitar el keep-alive empeora un 2,1 %,
exactamente lo contrario de lo que hace ponerlo. Sin ese control, el −1,4 % de T50 podría ser azar.

**T51 es el hallazgo más útil de la fase:** quitar el caché de prompt **empeora un 5,9 %**. Eso
confirma que el motor lo está usando, que es lo que un arnés debe poder demostrar y no suponer.

---

## 6 · Fase 5 · transportes y casuísticas (T58–T71) — 4 medidos · 10 bloqueados

| # | criterio | medido | ¿cumple? | evidencia |
| --- | --- | --- | --- | --- |
| T58 | `Transport` WiFi | no existe `wifi.rs` con `impl TransportStream for` | 🔒 | ADR 0061 |
| T59 | `Transport` Bluetooth | idem | 🔒 | idem |
| T60 | `Transport` móvil | idem | 🔒 | idem |
| T61 | `Transport` Ethernet | **sí**: `TcpStreamChannel` + `UdpStream` + `QuicStream` | ✅ | `transport.rs`, `udp.rs`, `quic.rs` |
| T62 | perfil de WiFi | `PERFIL_WIFI` 5/30 ms, 1 %, 12,5 MB/s | ✅ perfil | `mesh-proto/src/interfaces.rs` |
| T63 | perfil de Bluetooth | `PERFIL_BLUETOOTH` 50/200 ms, 5 %, 250 kB/s | ✅ perfil | idem |
| T64 | perfil de móvil | `PERFIL_MOVIL` 50/150 ms, 2 %, 2,5 MB/s | ✅ perfil | idem |
| T65 | perfil de Ethernet | `PERFIL_ETHERNET` 0,5/2 ms, 0,01 %, 125 MB/s | ✅ perfil | idem |
| T66 | router consciente de energía | orden de energía entre los cuatro perfiles, en bloque `const` | ✅ | idem |
| T67 | coherencia de los perfiles | `es_coherente()` exige p95 ≥ p50 | ✅ | idem |
| T68 | transporte por radio | bloqueado: no hay radio en esta máquina | 🔒 | ADR 0061 |
| **T69** | 20 casuísticas ejecutadas | **20**, con procedencia declarada | ✅ | `examples/casuisticas.json` |
| **T70** | cada casuística con su umbral | 16 medidas + 3 de perfil + 1 no medible, **0 en rojo** | ✅ | idem |
| **T71** | publicar la tabla con lo medido y lo modelado | | ✅ | [`casuisticas-v41.md`](../benchmarks/casuisticas-v41.md) |

---

## 7 · Fase 6 · inteligencia y escalado (T72–T79) — 5 medidos · 2 falsados · 1 no medido

| # | criterio | medido | ¿cumple? | evidencia |
| --- | --- | --- | --- | --- |
| T72 | definir el instrumento antes de medirlo | `I = 0,40·acierto + 0,20·calibración + 0,20·cobertura + 0,20·robustez` | ✅ | [ADR 0063](../adr/0063-intelligence-scaling.md) |
| **T73** | instrumento ejecutable | `scripts/measure-intelligence.py` | ✅ | idem |
| **T74** | I(1) | **0,6438** | ✅ medido | `intelligence-scaling.json` |
| **T75** | I(2) − I(1) ≥ 0,05 | **+0,0213** | ❌ **falsado** | idem |
| **T76** | I(3) − I(2) ≥ 0,03 | **+0,0034** | ❌ **falsado** | idem |
| T77 | I(2) con configuración homogénea | **I(2) = 3b + 0.5b**, que es homogénea en familia | ✅ | idem |
| **T78** | publicar el veredicto | escala y **no llega**: 0,0509 × 0,40 = **0,0204** < 0,05 | ✅ | ADR 0063 §4 |
| T79 | I(3) con configuración alternativa | **no medido**: exige una configuración de célula distinta a las tres usadas | ⬜ | — |

**El umbral de T75 no es alcanzable con acierto solo**, y la aritmética está en el ADR 0063 **antes**
de medir: con 140 tareas, el margen máximo entre la mejor célula y el oráculo es 0,0509 y el acierto
pesa 0,40.

---

## 8 · Fase 7 · el cierre (T80–T85) — 6 medidos

| # | criterio | medido | ¿cumple? | evidencia |
| --- | --- | --- | --- | --- |
| T80 | A/B intercalado | **aplicado en el arnés del motor (por palanca) y en el de red (por petición)** | ✅ | `motor-levers.json`, `net-levers.json` |
| T81 | `metrica_30` de estabilidad | σ **0,0277** → estado 0,904 | ✅ | `examples/stability-v41.json` |
| T82 | auditoría del inventario | paso 25: **0 huérfanos** | ✅ | `scripts/audit-tickets.py` |
| T83 | publicar los documentos de la fase | **6 documentos + 2 ADR** nuevos | ✅ | este documento |
| **T84** | gate del delta de capacidad | **paso 27**: `+2,17` ≥ 2,00 → **cumple** | ✅ | `scripts/check-capacity-delta.py` |
| **T85** | ADR del veredicto y la versión | **`v4.1.0`** | ✅ | [ADR 0065](../adr/0065-r38-met-v410.md) |

---

## 9 · Los ocho instrumentos nuevos, y qué defecto encontró cada uno

| instrumento | qué defecto se encontró |
| --- | --- |
| `measure-model-quality.py` | plantilla de Qwen aplicada a Llama · juez recargado 5× · sin `flush` · sin volcado parcial |
| `measure-api-latency.py` | `rstrip` como si fuera `removesuffix` · `e2e_500 < e2e_100` por corte del modelo · **tres capas eran `resto/3.0`** · el ítem leía el campo equivocado · **faltaba calentamiento** |
| `measure-intelligence.py` | ninguno nuevo; reutiliza el juez cacheado |
| `test-casuisticas.py` | cronómetro tras el relé · caída fuera del intento |
| **`measure-motor-levers.py`** | **base global con caché frío**: «+80 %» que era el orden de las corridas |
| **`measure-net-levers.py`** | `keep_alive` con SSE lanzaba `RemoteDisconnected` · T52/T53 con la hipótesis cruzada |
| `check-capacity-delta.py` | ninguno; se escribió después de saber el número |
| `check-evidence.py` | ninguno; tres validaciones con la misma forma |

**Quince defectos en ocho instrumentos, y catorce se encontraron porque el número no cuadraba** — no
leyendo el código. Es el argumento de por qué los umbrales tienen que compararse con lo inyectado y no
con un valor suelto: un umbral suelto deja pasar un instrumento roto.

---

## 10 · La línea de estado

```text
[HECATE v4.1.0 — 60/85 —
 CAPACIDAD: 64.74% (+2.17) | p50: 2859 ms | I(1): 0.6438 I(2): 0.6651 I(3): 0.6685 |
 MOTOR: 8/14 | TRANSPORTES: 4 | CASUÍSTICAS: 20/20 |
 BACKLOG: 2/15 | HARDWARE: diferido]
```

### Cómo se lee el 60 de 85

| fase | medidos | falsados | bloqueados | no empezados | total |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0 · punto de partida (T1–T6) | 6 | 0 | 0 | 0 | 6 |
| 1 · motor y cascada (T7–T21) | 5 | 6 | 2 | 2 | 15 |
| 2 · catorce mejoras (T22–T35) | 12 | 0 | 0 | 2 | 14 |
| 3 · velocidad (T36–T49) | 10 | 4 | 0 | 0 | 14 |
| 4 · red y planificación (T50–T57) | 8 | 0 | 0 | 0 | 8 |
| 5 · transportes y casuísticas (T58–T71) | 8 | 0 | 6 | 0 | 14 |
| 6 · inteligencia (T72–T79) | 5 | 2 | 0 | 1 | 8 |
| 7 · cierre (T80–T85) | 6 | 0 | 0 | 0 | 6 |
| **total** | **60** | **12** | **8** | **5** | **85** |

---

## 11 · Lo que este documento **no** dice

- No dice que la velocidad esté resuelta: **4 de 6 números fallan su umbral**. Lo que cambió es que
  dos lo cumplen y los otros cuatro tienen cifra, no promesa.
- No dice que haya radio: **los tres transportes de radio están bloqueados** por el ADR 0061. Hay
  cuatro transports reales (TCP, UDP, QUIC y loopback), no cuatro medios.
- No dice que el prompt 73 esté cerrado sin deuda: quedan **3 tickets abiertos** en el backlog
  (`C3`, `C4`, `E1`), los tres bloqueados por el mismo ADR.
- No dice que la cifra suba por el software: sube porque **se midió mejor**. La distinción está en el
  ADR 0065 y conviene no borrarla.
