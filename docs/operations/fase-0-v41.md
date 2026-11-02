# Por qué no se cerraron las fases 1, 2, 4 y 5 del prompt 72 en esta sesión

> Documento de honestidad, no de excusas. El prompt 72 pide **62 tickets en 7 fases** y declara la
> Fase 0 bloqueante. La Fase 0 está hecha; las demás no, y cada una tiene un motivo distinto que
> conviene separar.

## 1 · Lo que sí se cerró: Fase 0 completa (T1–T6)

| ticket | entregable | estado |
| --- | --- | --- |
| T1 | `docs/operations/progress-history.md` | **hecho**, con las cifras verificadas contra git |
| T2 | `docs/operations/progress-diagnosis.md` | **hecho**, con la aritmética del 1,00 exacto |
| T3 | `docs/architecture/capacity-metric.md` | **hecho**, 11 ítems, pesos y sensibilidad |
| T4 | `scripts/compute-capacity.py` + `capacity-report.md` | **hecho**, 62,57 % |
| T5 | `real-progress.md` migrado | **hecho**, conservando la cifra retirada |
| T6 | paso 26 en `verify.sh` | **hecho**, 26/26 y control negativo probado |

La Fase 0 era la que el prompt declaraba bloqueante, y la que ataca el problema real: **la métrica
media el plan, no la capacidad**. Con eso hecho, cualquier capacidad que se añada a partir de ahora
se ve en la cifra en vez de perderse.

## 2 · Fase 1 (transporte transversal, T7–T20): no cabe en una sesión

R34 pide que WiFi, Bluetooth, Ethernet y móvil sean ciudadanos de primera. Eso no es «añadir un
transport»: toca **discovery, routing, health, failover, scheduling y el protocolo**. Los 14 tickets
incluyen cuatro `Transport` nuevos, un tipo base con `serde`, detección en dos sistemas operativos y
un arnés de 8 comprobaciones.

Lo que se hizo, y es lo que la métrica nueva exige antes de tocar nada: **medir el estado**. El ítem
`interfaces_de_primera` vale **0,400 (2 de 5)** porque el script comprueba `impl TransportStream for`
en un fichero por interfaz. Ese 0,40 es la línea base del ticket T7 y no una estimación.

Lo que se descubrió al medirlo, y vale más que el ticket: `mesh-worker-net` **declara** Bluetooth en un
comentario que dice «**No implementado**: sólo declarado». La primera versión de la detección contaba
esa declaración como interfaz presente y regalaba **3 puntos** de capacidad. Ese falso positivo está
fijado con un test (`test_interfaces_cuenta_implementaciones_y_no_menciones`).

## 3 · Fase 2 (Jetson, T21–T30): depende de una acción física

La guía está escrita y es ejecutable: [`jetson-formateado.md`](jetson-formateado.md). Pero **formatear
una tarjeta microSD, arrancar la placa y darle una IP exige acceso físico**, y el agente no lo tiene.

La Regla 35 dice que el hardware disponible se usa, no se espera. Se cumple en lo que se puede cumplir:
la guía existe, el binario ARM64 ya está compilado (7 247 808 B, `e_machine = 0xb7`) y el script que
sube el ítem cuando llegue el `uname -a` ya funciona. Lo que **no** se hace es escribir una salida de
`uname -a` inventada: el cálculo la busca en el documento, y el test la vería.

## 4 · Fase 4 (motor, T39–T52): R36 prohíbe empezarla sin medición previa

R36 exige medir antes y después, y revertir si no mejora. Los 14 tickets son 14 pares de mediciones
sobre cuatro subsistemas (scheduler, router, discovery, health), cada par con su benchmark y su delta.
Eso son varios días de cómputo **sin competir con la puerta**: `cargo test` y los benchmarks no pueden
correr a la vez que `verify.sh` sin que los números se contaminen (ya pasó en el prompt 50: contención
de CPU convirtió 24 s en 872 s).

Empezarlo sin poder medir en limpio violaría exactamente la regla que lo define.

## 5 · Fase 5 (segunda laptop, T53–T56): el hardware no está

El propio prompt dice «disponible más adelante, sin fecha». No hay nada que hacer y la fase se cierra
como bloqueada, con el motivo que el prompt ya declara.

## 6 · Fase 3 (D1/D2/D3): parcialmente atacada

- **`D2`** (elegir secundario por nota): el script está escrito —
  `scripts/measure-model-quality.py`, mide los cinco modelos contra las 140 tareas con el mismo juez—,
  pero **ejecutarlo tarda ~40 minutos de inferencia** y no puede correr junto a la puerta. Queda
  listo para lanzarse en una sesión dedicada.
- **`D1`** (cascada ≤15 tokens), **`D3`** (escenarios de caída y RTO en dos placas): `D3` depende del
  Jetson; `D1` exige tocar `metrica_29` y re-medir, y es un ticket de un día entero.

## 7 · Lo que esto significa para el release

Con la Fase 0 hecha y las otras cinco no, **no corresponde `v4.1.0`**: la visión a corto plazo de ese
release exige el motor con tests multi-transporte y el Jetson midiendo. Lo que corresponde es un
release menor que publique la métrica nueva, y eso se decide en el ticket T61.

La cifra de capacidad **sube de 36,56 a 62,57**, pero esa subida **no es un avance del producto**: son
dos cantidades distintas midiendo cosas distintas. Publicarla como mejora sería el error que
`progress-diagnosis.md` denuncia. Lo que sí es un avance es que **por primera vez la cifra puede bajar
si algo se rompe**, y hay cuatro tests que lo demuestran.
