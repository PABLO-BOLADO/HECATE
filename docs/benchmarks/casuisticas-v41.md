# 20 casuísticas transversales medidas · `v4.1.x`

> **Qué es esto.** La Regla 43 pide veinte casuísticas. Este documento publica las veinte, con su
> procedencia declarada y su resultado. No hay una columna «esperado»: hay una columna «medido» y,
> cuando no se pudo medir, se dice qué haría falta.
>
> **Comando que lo produce**: `python scripts/test-casuisticas.py` → `examples/casuisticas.json`.
> **Registro**: 20 escenarios · **16 medidos** · 3 de perfil · 1 declarado no medible · **0 en rojo**.

## 1 · Cómo se inyectan las condiciones sin `netem`

`netem` exige `tc` en Linux y en esta máquina no hay Docker (ADR 0009 sigue sin cumplirse). Lo que
sí se puede hacer —y ya se hace en `docker/apply-netem.sh` en el lado Linux— es un **relé de
usuario** en Python que retiene, descarta o limita, con sockets reales y semilla fija:

| condición | cómo | sobre qué |
| --- | --- | --- |
| latencia | el relé duerme antes de reenviar | UDP y TCP |
| jitter | duerme `latencia ± jitter` uniforme, semilla `20261104` | UDP |
| pérdida | descarta el datagrama, misma semilla | **solo UDP** |
| bandwidth | perfil del medio, no medición | — |

**Por qué la pérdida se mide sobre UDP y no sobre TCP.** Un relé de usuario que descarta un segmento
bajo TCP no provoca la retransmisión que provoca `netem`: la pila no se entera y el descarte se
convierte en un `recv` que no llega. Medir «pérdida» así sería medir el relé. Sobre UDP no hay
retransmisión de la pila y el descarte se ve tal cual. Sobre TCP se mide latencia y concurrencia, y
así se declara en cada fila.

## 2 · Las veinte, una por una

### Red (13)

| # | escenario | procedencia | medido | umbral | ¿cumple? |
| --- | --- | --- | --- | --- | --- |
| 1 | `packet_loss_1pct` | medida | pérdida 2,0 % · p50 0,02 ms | \|medida − inyectada\| ≤ 0,035 | ✅ |
| 2 | `packet_loss_5pct` | medida | pérdida 7,5 % · p50 0,02 ms | idem | ✅ |
| 3 | `packet_loss_10pct` | medida | pérdida 13,0 % · p50 0,02 ms | idem | ✅ |
| 4 | `jitter_10ms` | medida | cola p95−p50 **9,22 ms** (esperado 9,0) | desvío ≤ 50 % | ✅ 2,4 % |
| 5 | `jitter_50ms` | medida | cola **47,35 ms** (esperado 45,0) | idem | ✅ 5,2 % |
| 6 | `jitter_200ms` | medida | cola **189,76 ms** (esperado 180,0) | idem | ✅ 5,4 % |
| 7 | `latencia_50ms` | medida | p50 **50,67 ms** | \|p50−inyectada\|/inyectada ≤ 30 % | ✅ 1,3 % |
| 8 | `latencia_200ms` | medida | p50 **200,69 ms** | idem | ✅ 0,3 % |
| 9 | `latencia_500ms` | medida | p50 **500,61 ms** | idem | ✅ 0,1 % |
| 10 | `bandwidth_1mbps` | **perfil** | 125 000 B/s | sin umbral | — |
| 11 | `bandwidth_10mbps` | **perfil** | 1 250 000 B/s | sin umbral | — |
| 12 | `bandwidth_100mbps` | **perfil** | 12 500 000 B/s | sin umbral | — |
| 13 | `desconexion_intermitente` | medida | 2 caídas · 2 fallos · 8 resueltas | ≥1 fallo y ≥1 resuelta | ✅ |

Los tres `bandwidth` quedan como **perfil**: limitar de verdad exige `tc`, y con un relé de usuario
se mediría el `sleep` del relé y no el medio. Se publica el número del perfil de
`mesh_proto::interfaces` y se declara que no se midió.

### Concurrencia (5)

| # | escenario | procedencia | medido | umbral | ¿cumple? |
| --- | --- | --- | --- | --- | --- |
| 14 | `concurrencia_1` | medida | p50 16,12 ms · p95 16,12 ms | p95 < 1500 ms | ✅ |
| 15 | `concurrencia_5` | medida | p50 0,43 ms · p95 13,35 ms | idem | ✅ |
| 16 | `concurrencia_10` | medida | p50 16,20 ms · p95 17,25 ms | idem | ✅ |
| 17 | `concurrencia_50` | medida | p50 16,00 ms · p95 17,34 ms | idem | ✅ |
| 18 | `burst_50_en_1s` | medida | p50 14,70 ms · p95 17,10 ms · 0 fallos | 0 fallos y p95 < 1500 | ✅ |

Las cinco miden **16 ms de p50 y 12–17 ms de p95 sea cual sea la concurrencia**, de 1 a 50. Eso no
es un techo de la red: es el coste de aceptar una conexión TCP en bucle local en este equipo. Se
publica con ese nombre para que nadie lo lea como «HECATE aguanta 50 concurrentes con 16 ms».

### Sesión (2)

| # | escenario | procedencia | medido | umbral | ¿cumple? |
| --- | --- | --- | --- | --- | --- |
| 19 | `sesion_1min` | medida | p50 inicio → p50 final: **deriva −14,63 %** | deriva ≤ +20 % | ✅ |
| 20 | `sesion_1h` | **no medible** | — | — | — |

La deriva es **negativa**: el final de la serie es más rápido que el principio, que es el efecto de
calentar la ruta y el caché del socket, no una mejora del sistema. Una hora de reloj no cabe en la
puerta: se declara y se dice que haría falta una medida aparte.

## 3 · Dos defectos del propio arnés, encontrados midiendo

Ninguno de los dos se vio leyendo el código. Los dos se vieron porque **el número no cuadraba con la
condición inyectada**, que es exactamente para lo que sirve exigir que el resultado se parezca a lo
inyectado en vez de pedir un umbral suelto.

### 3.1 · El cronómetro arrancaba después del relé

Primera pasada: `latencia_500ms` midió **0,20 ms**. El relé dormía 500 ms **antes** de
`inicio = time.perf_counter()`, así que la latencia inyectada quedaba fuera de la medición y el
escenario medía el viaje en bucle local. Un umbral del tipo «p50 < 1500 ms» lo habría dado por bueno.

Corregido moviendo el cronómetro antes del `sleep`, y **cambiado el umbral**: ahora se exige que el
p50 medido esté dentro del 30 % del inyectado. Con el umbral viejo, el defecto seguía pasando.

### 3.2 · La caída ocurría fuera del intento

`desconexion_intermitente` daba **0 fallos**: el arnés cerraba el listener, dormía, volvía a
escuchar y *después* intentaba conectar. La ventana de caída quedaba entre dos intentos y no dentro
de ninguno.

Corregido reservando el puerto con un socket ligado **sin** `listen()` durante los intentos 4 y 5:
el puerto sigue siendo nuestro, `connect` recibe `ECONNREFUSED` de inmediato y no depende de cuánto
tarde el sistema en soltar el puerto. El umbral exige ahora **al menos un fallo**, no «p50 bajo».

## 4 · Lo que este documento **no** dice

- No dice que la red de esta máquina sea buena: los 16 ms son coste de conexión local.
- No dice que HECATE aguante 50 concurrentes: mide el arnés, no el plano de control.
- No dice nada de banda: los tres escenarios de `bandwidth` son perfil, no medida.
- No dice nada de una hora de sesión: `sesion_1h` está declarado no medible.
- No sustituye a `netem`: un relé de usuario no reproduce el comportamiento del `qdisc` del kernel.

## 5 · Procedencia

| dato | fichero | comando |
| --- | --- | --- |
| las veinte filas | `examples/casuisticas.json` | `python scripts/test-casuisticas.py` |
| puerta | paso 30 de `scripts/verify.sh` | `python scripts/check-evidence.py casuisticas` |
| perfiles del medio | `crates/core/mesh-proto/src/interfaces.rs` | `cargo test -p mesh-proto interfaces` |
| por qué el hardware está diferido | [ADR 0061](../adr/0061-hardware-deferred.md) | — |
