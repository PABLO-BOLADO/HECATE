# Mil peticiones seguidas: la primera prueba de carga sostenida

- **Fecha:** 2026-10-29
- **Versión:** 3.3.0
- **Test:** `crates/core/hecate-node/tests/resource_leak.rs::mil_peticiones_seguidas_no_dejan_nada_abierto`
- **Máquina:** una, loopback, binario de depuración

## 1. Por qué este documento existe

El ingress abre **una conexión por petición** (`Connection: close`) y mantiene tres estructuras que
crecen con el uso: el registro de peticiones en vuelo, las 512 muestras de latencia de
`/v1/metrics` y, si está encendido, el archivo del tap. Hasta la `v3.3.0` el test más exigente
mandaba un puñado de peticiones. Una fuga de descriptores —o un registro que no se vacía— no habría
aparecido en ninguna prueba: habría aparecido en producción como un nodo que funciona una hora y
luego deja de aceptar conexiones.

## 2. Qué hace el test

1. Arranca **un** nodo con `--mock-backend`, `--no-guard` y `--no-discovery`.
2. Manda **1000 peticiones `POST /v1/completions` en serie**. En serie, no en paralelo: el objetivo
   es ver si algo se acumula, y la concurrencia mezclaría el efecto de la cola con el de la fuga.
3. Cada 100 peticiones consulta `GET /health` y exige `in_flight == 0`.
4. Cada 100 peticiones cuenta los **descriptores abiertos del proceso del servidor**.
5. Al final comprueba que `/v1/metrics` dice `requests_total = 1000`, que es la comprobación de que
   las mil peticiones pasaron de verdad por el punto donde se mide.

## 3. Lo medido

| Métrica | Valor |
| --- | --- |
| Peticiones | **1000**, en serie |
| Éxito | **1000/1000** |
| `in_flight` tras cada 100 | **0** en las diez comprobaciones |
| `requests_total` en `/v1/metrics` | **1000** |
| Descriptores al empezar | **167** |
| Descriptores en las diez muestras | **167, 167, 167, 167, 167, 167, 167, 167, 167, 167** |
| Duración del test | 3,57 s (incluye arrancar el proceso) |

**Los descriptores no se movieron ni uno.** Mil conexiones TCP aceptadas, servidas y cerradas sin
que el proceso retuviera ninguna. La serie es plana, no «casi plana»: 167 en la primera muestra y
167 en la décima.

## 4. Los dos criterios, y por qué hacen falta los dos

- **Crecimiento monótono = fuga.** Es el criterio del ticket: si el número sube en *todas y cada
  una* de las diez muestras, hay algo que no se cierra. Un proceso sano fluctúa; una fuga avanza.
- **Techo de cien descriptores.** El criterio anterior tiene un punto ciego: una fuga que sube y
  baja (abre dos, cierra uno) no es monótona. El techo la detecta si el saldo es grande. Cien de
  margen absorben el grupo de hilos y los buffers del sistema sin tapar una fuga real.

Ninguno de los dos es una prueba de corrección: son dos tamices con mallas distintas.

## 5. Lo que este documento NO afirma

- **No mide memoria.** `Get-Process` daría el RSS, y en Windows el RSS de un proceso de Tokio sube y
  baja con el asignador; sin un perfil de retención no se distingue una fuga de un asignador que no
  devuelve páginas. Publicar ese número invitaría a leerlo como si midiera algo.
- **No mide sostenido en el tiempo.** Mil peticiones en tres segundos y medio no son una hora de
  servicio. Lo que descarta son las fugas por petición, no las fugas por hora.
- **No mide una fuga lenta.** Una fuga de un descriptor cada millón de peticiones pasaría
  desapercibida. Se dice en vez de fingir cobertura.
- **No mide el motor.** El backend es `--mock-backend`: el coste del modelo no está en ninguna de
  estas cifras. Lo que se mide es el andamio HTTP del ingress.
- **No mide el cliente.** El test abre mil sockets desde su propio proceso y no los reutiliza; sus
  descriptores quedan en `TIME_WAIT` y su cuenta no dice nada del servidor, por eso no se publica.

## 6. Cómo se cuentan los descriptores

En **Windows**, `Get-Process -Id <pid>.HandleCount`. En **Linux**, contando las entradas de
`/proc/<pid>/fd`. Si no se puede leer por ninguna de las dos vías —un macOS sin `lsof`, por
ejemplo— el test **no falla**: comprueba `in_flight`, escribe en la salida que los descriptores no
se han medido y termina. Un test que falla porque no sabe mirar enseña a ignorarlo, y eso es peor
que no mirar.

## 7. Reproducir

```bash
cargo test -p hecate_node --test resource_leak -- --nocapture
```

```
fugas · 1000 peticiones · descriptores 167 → 167 (inicial 167) · serie [167, 167, 167, 167, 167, 167, 167, 167, 167, 167]
```
