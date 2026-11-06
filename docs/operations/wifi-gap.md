# El hueco de `interfaces_de_primera`: 0,800 → 1,000 es un fichero, no un adaptador

> Ronda 76, ticket **T10**. Regla **R34** (interfaces ciudadanas de primera).
> Medición: `scripts/compute-capacity.py` → ítem `interfaces_de_primera`.

## 1 · Qué mide el ítem, exactamente

No cuenta apariciones de la palabra «wifi» en el árbol. Pide, para cada una de las **cinco**
interfaces que la R34 exige, un **fichero que implemente `TransportStream`**:

| interfaz | fichero exigido | ¿existía al abrir la ronda? |
| --- | --- | --- |
| `ethernet` | `transport.rs` | **sí** |
| `loopback` | `transport.rs` | **sí** |
| `movil` | `movil.rs` | **sí** (prompt 75) |
| `bluetooth` | `bluetooth.rs` | **sí** (prompt 75) |
| **`wifi`** | **`wifi.rs`** | **NO** |

`0,800` = **4 de 5**. El hueco es exactamente un fichero.

**Por qué la detección es por fichero y no por palabra:** la versión anterior de la métrica hacía un
`regex` sobre `bluetooth` y casaba con un comentario que decía «**No implementado**: sólo
declarado». Ese falso positivo contaba como presente una interfaz que no existía, y valía **3
puntos** de capacidad. La comprobación actual exige `impl TransportStream for` dentro del fichero.

## 2 · Lo que costaría cerrarlo, y lo que no

| camino | ¿cierra el hueco? | coste |
| --- | --- | --- |
| `wifi.rs` con segmentación propia y socket real | **sí** | **M · 4–8 h** |
| Añadir `Wifi` al enum y devolver `Unsupported` | **no** — lo pone en rojo la R1 | 0 |
| Copiar `bluetooth.rs` y cambiar el nombre | **sí, pero miente**: un WiFi con MTU de 14 bytes y ACK por notificación no es WiFi | 1 h y un defecto |
| Esperar a tener adaptador | **no** — y es el error que el ADR 0075 §10 ya declaró como falso | ∞ |

**El cuarto camino es el que hay que evitar y ya se cometió una vez.** En el prompt 75 se declaró
Bluetooth bloqueado «porque sin adaptador sería un stub», cuando el transporte móvil se había
implementado **sin módem** en la misma ronda. La lección quedó escrita en
[`0075-remaining-tickets-v75.md`](../adr/0075-remaining-tickets-v75.md) §10: si un ticket análogo se
hizo sin hardware, este también puede.

**WiFi tiene ventaja sobre los dos anteriores:** su MTU es **1 500 bytes**, el de Ethernet, porque
802.11 ya fragmenta debajo de IP. No hace falta negociar nada.

## 3 · El número, antes de escribir el código

La aritmética se declara **antes** de medir, que es la corrección de la R60: en el prompt 75 se
estimó el transporte Bluetooth en **+0,0070** puntos y aportó **+1,40**, un factor de error de 200
por confundir una fracción con puntos.

| | valor |
| --- | ---: |
| peso del ítem | 0,07 |
| salto | 0,800 → 1,000 = **1 de 5** = 0,20 |
| puntos de capacidad | 0,20 × 0,07 × 100 = **+1,40** |
| capacidad esperada | 73,16 + 1,40 = **74,56 %** |

**La cifra la produce `compute-capacity.py`, no esta línea.** Esto es la predicción; el número
publicado sale del script y se compara con ella en
[`interfaces-v76.md`](../benchmarks/interfaces-v76.md).
