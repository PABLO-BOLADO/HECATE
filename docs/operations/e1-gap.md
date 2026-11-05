# El hueco de `E1`, medido antes de escribirlo (T22)

> **T22 · Regla 34.** `interfaces_de_primera` estaba en **0,40** y es, de los ítems de la tabla, el
> de mayor peso recuperable (0,07) y el único que **solo depende de escribir software**.

## 1 · El estado de partida

```text
interfaces exigidas y su fichero:
  ethernet   transport.rs   SI
  loopback   transport.rs   SI
  wifi       wifi.rs        NO
  bluetooth  bluetooth.rs   NO
  movil      movil.rs       NO

presentes: ['ethernet', 'loopback'] (2/5)
estado del item: 0.40
peso del item: 0.07
```

## 2 · Cuánto vale cada transporte

| transportes de primera | estado | capacidad | ganancia |
| ---: | ---: | ---: | ---: |
| 2 (hoy) | 0,400 | 70,28 % | — |
| **3** | **0,600** | **71,68 %** | **+1,40** |
| 4 | 0,800 | 73,08 % | +2,80 |
| 5 | 1,000 | 74,48 % | +4,20 |

**Con un solo transporte nuevo se cruza el umbral de la R38** (+2,00 de sistema lo exige el ADR
0069; aquí se consiguen +1,40, que no bastan solos pero son el mayor bloque disponible). Los tres
transportes de radio de golpe darían +4,20, pero Wi-Fi y Bluetooth necesitan adaptador y el
[ADR 0061](../../adr/0061-hardware-deferred.md) los tiene aparcados.

## 3 · Qué se ha escrito, y qué no

| transporte | estado | por qué |
| --- | --- | --- |
| **móvil** | **motor real** (`movil.rs`) | no necesita adaptador especial: el enlace se puede ejercer sobre un socket, y el perfil móvil es una propiedad del **tamaño de datagrama y la pérdida**, no de la radio |
| bluetooth | pendiente | exige una pila GATT; escribirla sin adaptador sería escribir código que nadie puede ejecutar |
| wifi | pendiente | ya hay `udp.rs` y `quic.rs`; Wi-Fi no aporta un motor distinto, aporta un **medio**. El ítem lo cuenta como transporte porque la Regla 34 lo pide, pero no hay nada nuevo que escribir sin la tarjeta |

**La diferencia entre móvil y los otros dos es real y conviene decirla:** un enlace móvil obliga a
**segmentar y reensamblar**, porque su MTU útil es de 1 200 B y un `Frame` del motor puede pesar
cientos de kilobytes. Eso es lógica de transporte, no de radio, y por eso se puede escribir y probar
aquí. Wi-Fi y Bluetooth no añaden lógica: añaden medio.

## 4 · Lo que esto **no** significa

- **No** significa que HECATE hable por 4G. Significa que tiene un transporte que **segmenta a MTU
  móvil y confirma con `ACK`**, ejercido sobre un socket de bucle local. La radio no se ejerce y el
  motor lo declara con `MovilStream::radio_ejercida() == false` (Regla 10).
- **No** cierra `E1`. `E1` pide ≥ 0,60 y se alcanza; lo que no se alcanza es 1,00, y el bloque queda
  con su ADR para los dos transportes de radio.
