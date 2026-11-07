# Auditoría del transporte · cinco caminos, ninguno lleva estado de célula

- **Fecha:** 2026-11-07
- **Ticket:** T7
- **Regla:** R77 · las cinco capas necesitan un transporte que las soporte

## 1 · Los transportes, con lo que cada uno sirve

| backend | estado | sirve para *state sync*? | por qué |
| --- | --- | --- | --- |
| **TCP** | implementado, por omisión | **sí, con matices** | `send/recv` de un flujo por mensaje; 8 bytes de longitud; sin difusión |
| **UDP** | implementado | **sí, el mejor** | 9 bytes de cabecera, MTU configurable, sin TLS; fragmentación propia |
| **QUIC** | implementado (`quinn`) | **sí** | un flujo bidi por petición sobre una conexión; evita el *handshake* |
| **WiFi** | implementado (`wifi.rs`) | sin medida en radio (R10) | el transporte existe; `radio_ejercida()` = `false` |
| **Bluetooth** | implementado (`bluetooth.rs`) | sin medida en radio | ídem |
| **Móvil** | implementado (`movil.rs`) | sin medida en radio | ídem |
| **RoCEv2** | **declarado, no disponible** | — | `libibverbs` no existe en esta máquina |

## 2 · Lo que falta en el transporte para R77

Las cinco capas tienen latencias objetivo distintas y **ninguna necesita un transporte nuevo**. Lo
que falta es una **forma de mensaje** para el estado:

| capa | latencia objetivo | qué exige del transporte | ¿lo tiene? |
| --- | ---: | --- | --- |
| state sync | <20 ms | difusión ligera y frecuente | **no hay primitiva de difusión** |
| hypothesis broadcast | <5 ms | lo mismo, más barato | **no** |
| shared KV | <50 ms | bloque binario grande | **sí**: `send/recv` de trama |
| consensus loop | <100 ms | ida y vuelta corta | **sí**: 8 ms medidos en loopback |
| self-correction | <200 ms | ida y vuelta con carga | **sí** |

**Tres de cinco capas no necesitan nada nuevo. Las dos de difusión necesitan un mensaje, no un
transporte.**

## 3 · La decisión de diseño

`CellBus` **no añade un transporte**. Usa el que ya está (`TransportConnector`) y añade **tipos de
mensaje**:

```
EstadoCelula      -> difusión, <20 ms
Hipotesis         -> difusión, <5 ms
ContextoCompartido-> bloque, <50 ms
Voto              -> ida y vuelta, <100 ms
PeticionRevision  -> ida y vuelta, <200 ms
```

Ventajas de no añadir transporte:

1. **Funciona en los seis.** Un nodo por Bluetooth puede usar el bus; uno por QUIC también. Si el bus
   exigiera UDP, los nodos móviles quedarían fuera.
2. **Se puede medir en loopback sin hardware** (R10: el hardware está al 0 %). Las latencias se miden
   entre tareas del mismo proceso, que es el **piso** del instrumento.
3. **No toca `proto/hecate.proto`.** El bus viaja en la trama del plano de control, que es un
   contrato JSON/compacto ya versionado. Añadir RPC exigiría regenerar stubs en dos lenguajes.

## 4 · Lo que el transporte **no** puede dar, y se dice

La difusión no es fiable sin un mecanismo de reconexión: UDP puede perder un `EstadoCelula` y nadie
se entera. **Decisión:** el estado es **idempotente y con marca de tiempo**, así que perder una
actualización **no** pierde información — la siguiente la sustituye. Eso es aceptable para estado y
**no** para un voto. Por eso el consenso va por un camino con confirmación y el estado no.

**No se implementa gossip**: R7 prohíbe routers nuevos y un protocolo de difusión es infraestructura,
no un router, pero el descubrimiento ya existe (`mesh-discovery`) y usarlo dos veces sería duplicar.
El bus reutiliza la lista de pares que ya publica el descubrimiento.
