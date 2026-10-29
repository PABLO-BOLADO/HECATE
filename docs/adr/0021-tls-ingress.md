# ADR 0021 · TLS en el ingress

- **Estado:** Aceptado
- **Fecha:** 2026-10-29
- **Fase:** `v3.1.0`
- **Cierra:** la mitad de seguridad de `docs/targets.md` §2.7

## Contexto

El prompt de un cliente viajaba en claro por la LAN. El token sólo cubría `POST /v1/gossip`; el
resto del ingress —`POST /v1/completions`, `GET /health`, `GET /v1/tap/export`— no tenía ni cifrado
ni autenticación. `docs/audit/network-security.md` lo había señalado y `docs/targets.md` §2.7 lo
tenía como el único hueco de seguridad del proyecto.

Hay tres hechos del árbol de dependencias que acotan la decisión:

1. `rustls 0.23.35` **ya está** en el espacio de trabajo: lo trae `quinn` para QUIC.
2. `rustls-pemfile 2.2.0` también, para leer certificados del servidor QUIC.
3. `hecate-node` **no** declaraba ninguno de los dos, y su ingress es un servidor HTTP/1.1 escrito
   a mano sobre TCP plano.

Es decir: el trabajo no era elegir pila TLS, era envolver un `TcpListener` con algo que ya estaba.

## Opciones consideradas

### A · No hacer nada y declarar que la LAN es de confianza

Es coherente y barato: el proyecto se despliega en una red doméstica, y un certificado
autofirmado añade fricción (hay que distribuirlo o desactivar la verificación).

**Por qué se rechaza.** Porque ya había una ruta que sale de la LAN de confianza: el ingress se
publica con `--gossip-host` y `--advertise-host`, y el descubrimiento está pensado para máquinas
distintas. Una frase en el README no impide que alguien mande un prompt por una red compartida, y
el coste de la alternativa resultó ser de dos dependencias que ya estaban descargadas.

### B · `openssl` con `tokio-openssl`

Es la opción con más ejemplos en internet.

**Por qué se rechaza.** Añadiría una **segunda** pila TLS, con su propio juego de versiones y sus
propios avisos de seguridad, para hacer lo mismo que `rustls` hace ya en este árbol. Además
`openssl` en Windows exige una instalación aparte, y el proyecto se compila con WinLibs sin
dependencias de sistema más allá del linker.

### C · `tokio-rustls` sobre el `TcpListener` existente — **elegida**

`tokio-rustls 0.26` aporta el envoltorio asíncrono sobre un `TcpStream` y nada más. El servidor
HTTP pasa a ser genérico sobre el flujo (`AsyncRead + AsyncWrite + Unpin`), así que el camino con
TLS y el camino sin TLS **comparten el mismo código de petición**: no hay una segunda copia de
`dispatch` que se pueda quedar sin el endpoint del tap o sin las anotaciones de calidad.

## Decisión

Se enciende TLS con dos banderas que van juntas o no van:

```
--tls-cert <path>   certificado PEM (hoja + cadena)
--tls-key <path>    clave privada PEM sin contraseña
```

- **Las dos o ninguna.** Un certificado sin clave no es una configuración a medias: es un error de
  tecleo. Arrancar en claro «porque faltaba una» sería lo peor de los dos mundos, porque el
  operador creería que el puerto está cifrado.
- **`--tls-cert` y `--tls-key` se cargan en el arranque**, no en la primera conexión. Un fichero
  que falta o una clave cifrada con contraseña tienen que verse al arrancar.
- **`/health` publica `tls_enabled`**. Un operador que no sabe si el puerto está cifrado es un
  operador que va a depurar el problema equivocado.
- **El plano de datos no cambia.** Las tramas entre workers siguen por TCP plano salvo que se elija
  `--transport quic`, que ya trae TLS 1.3. Son dos decisiones distintas y este ADR toma una.
- **No hay verificación de cliente.** El servidor no pide certificado al cliente: el proyecto no
  tiene una CA y montarla sería otro ADR. Lo que TLS resuelve aquí es confidencialidad en tránsito,
  no autenticación de quien llama.

### El cliente que habla HTTP plano contra el puerto TLS

Un cliente que manda `GET /health` a un puerto TLS no puede recibir un handshake. La tentación es
cerrar la conexión y ya; eso deja un «no responde» indistinguible de un nodo caído, que es
exactamente el fallo que costó una tarde en la `v2.3.0`.

Se mira el **primer byte**: un `ClientHello` de TLS empieza por `0x16`, y un `GET` o un `POST`
empiezan por letra. Si no es TLS, se contesta un `400` **en claro** diciendo que este puerto habla
TLS y cómo apagarlo. El cliente lee el motivo en su primer `read`.

Hay un detalle que sólo apareció al probarlo: cerrar un socket con datos sin leer provoca un **RST**
en Windows, y el RST descarta lo que se acaba de escribir, de modo que el cliente pierde el `400`.
El servidor vacía la entrada antes de contestar y cierra con `shutdown`. El fallo era intermitente,
que es la peor clase de fallo, y está en el código con su motivo escrito al lado.

## Consecuencias

### Qué mejora

- El prompt de un cliente y la respuesta del modelo viajan cifrados. Es el hueco de
  `targets.md` §2.7.
- Un cliente mal configurado recibe un motivo en vez de un cierre.
- El camino con y sin TLS es **el mismo código** después del `accept`, así que una función nueva
  del ingress no puede olvidarse de uno de los dos.

### Qué empeora

- Dos dependencias más en `hecate-node`. `rustls` ya estaba descargada; `tokio-rustls` es pequeña.
- El arranque puede fallar por un certificado mal puesto, y ese fallo ocurre **antes** de escuchar.
  Es deliberado: es el momento en que el operador lo ve.
- Un certificado autofirmado obliga a quien llama a añadirlo como raíz de confianza o a desactivar
  la verificación. Se documenta en vez de esconderlo.

### Qué queda abierto

- **Autenticación de cliente.** TLS sin verificación de cliente no dice quién llama. El token de
  `POST /v1/gossip` sigue siendo la única autenticación del ingress, y cubre una sola ruta.
- **Rotación de certificados.** Se leen al arrancar y no se recargan. Rotar exige reiniciar el
  nodo.

### Condición de reapertura

Este ADR se revisa si el proyecto sale del despliegue de una sola máquina o de una LAN doméstica:
en cuanto haya un nombre de dominio público, un certificado autofirmado deja de ser aceptable y
hace falta ACME (`rustls-acme` o un proxy delante). También si aparece un cliente que no pueda
añadir una CA: entonces la discusión pasa a ser autenticación mutua y no sólo cifrado.

## Referencias

- `crates/core/hecate-node/src/tls.rs` — carga del certificado y la clave, con el porqué de cada
  mensaje de error.
- `crates/core/hecate-node/src/ingress.rs` — `serve_with_tls`, el byte `0x16` y el `400` en claro.
- `crates/core/hecate-node/tests/tls.rs` — cuatro pruebas con un nodo y un cliente TLS reales.
- [ADR 0008](0008-transport.md) y [ADR 0009](0009-transport-decision.md) — el transporte del plano
  de datos, que es una decisión distinta.
- [`docs/targets.md`](../targets.md) §2.7.
