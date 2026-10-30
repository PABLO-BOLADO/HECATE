# Soak test: qué se mide y cómo se lee

Un test de carga responde *«cuánto tarda»*. Un **soak test** responde *«¿sigue tardando lo mismo
dentro de cuatro horas?»*. Son preguntas distintas y la segunda no se puede contestar con una
ejecución de 3,5 segundos.

Esta página documenta el instrumento (`scripts/soak-test.ps1`). **Las cuatro horas no se ejecutan
en una sesión de trabajo**: se lanzan a mano y el CSV se lee al día siguiente. Aquí no hay ninguna
cifra de soak porque todavía no se ha corrido — inventarla sería peor que no tenerla.

## Qué busca

| Síntoma | Dónde aparece | Qué significa |
| --- | --- | --- |
| RSS que crece sin techo | columna `rss_mb` | Fuga de memoria. La pendiente dice cuánto por petición |
| Descriptores que crecen | columna `handles` | Un socket por petición que no se cierra. Fuga clásica de un `serve` |
| `in_flight` que no vuelve a 0 | columna `in_flight` | Peticiones que no se liberan: el nodo se atasca poco a poco |
| p50/p95 que suben con el tiempo | `p50_ms`, `p95_ms` | Degradación. Con RSS estable apunta a contención, no a memoria |
| `errors` > 0 | columna `errors` | Ya no es un soak: es un fallo que hay que leer |

Un solo descriptor filtrado cada millón de peticiones pasaría desapercibido en el test de 1000. En
1440 peticiones tampoco, pero la **pendiente** sí: si `handles` sube 1 cada 200 muestras, con
`-Hours 24` el nodo se queda sin descriptores y el fallo aparece lejos de su causa.

## Cómo se lanza

```powershell
# La prueba completa: 1440 peticiones en 4 horas, una cada 10 s.
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/soak-test.ps1 -Hours 4

# Una smoke de dos minutos que valida el script sin esperar. 0,03 h ≈ 108 s.
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/soak-test.ps1 -Hours 0.03
```

Parámetros:

| Parámetro | Por omisión | Para qué |
| --- | --- | --- |
| `-Hours` | `4` | Duración total |
| `-IntervalSec` | `10` | Segundos entre peticiones |
| `-SampleEvery` | `100` | Cada cuántas peticiones se escribe una fila |
| `-Port` | `17080` | Puerto del ingress (no choca con el 17010 por omisión ni con los de los tests) |
| `-OutDir` | `target/soak` | Carpeta del CSV y del log del nodo |

**La carpeta por omisión vive fuera de OneDrive a propósito**, y el motivo está medido: la primera
versión deducía el destino con `Split-Path -Parent $repo`, que da el Escritorio — y el Escritorio
está *dentro* de OneDrive. El comentario decía «fuera» y el código escribía dentro; los ficheros
`soak-20261029-174211.*` aparecieron en `OneDrive\Escritorio\hecate-target\soak`. Ahora la ruta se
pregunta a `cargo metadata`, que es la que ya usa la compilación. La regla es una sola: **lo que se
regenera no se sincroniza**.

## El CSV, columna a columna

```
sample,timestamp,elapsed_s,requests,rss_mb,handles,in_flight,requests_total,p50_ms,p95_ms,max_ms,errors
```

| Columna | Origen | Cómo se lee |
| --- | --- | --- |
| `sample` | contador del script | Índice de fila |
| `timestamp` | reloj local | Para cruzar con el log del nodo |
| `elapsed_s` | segundos desde el arranque | El eje X de todas las gráficas |
| `requests` | contador del script | Peticiones enviadas hasta esa fila |
| `rss_mb` | `Get-Process` del nodo | **La columna clave.** Debe ser plana |
| `handles` | `Get-Process` del nodo | **La otra clave.** Debe ser plana |
| `in_flight` | `/v1/metrics` del nodo | Debe volver a 0 entre muestras |
| `requests_total` | `/v1/metrics` del nodo | Contador del propio servidor; sirve para detectar peticiones perdidas |
| `p50_ms` / `p95_ms` / `max_ms` | ventana de latencias del script | Si suben con `elapsed_s`, hay degradación |
| `errors` | contador del script | Cualquier valor > 0 invalida la prueba |

Las latencias son **del cliente**: incluyen la red local y el propio script. No son el número de
latencia del proyecto (para eso está `bench`); sirven como serie temporal para ver si **derivan**.

## Qué NO mide

Enumerado, porque un soak test invita a citarlo como si midiera más de lo que mide:

- **No mide calidad de respuesta.** El backend es simulado. Mide estabilidad del servidor, no del
  modelo.
- **No mide concurrencia.** Es una petición cada 10 s: un `in_flight` de 1 es lo esperado. Una fuga
  que solo aparece con 32 peticiones simultáneas no saldría aquí (para eso está el test de carga de
  1000 peticiones).
- **No mide hardware real.** Un `llama.cpp` con el modelo cargado tiene su propio consumo, que este
  script no ve: solo mira el proceso del nodo. La variante con motor real es la que pide el ticket,
  y hay que lanzarla con `--backend` apuntando al motor, no al mock.
- **No detecta un fallo que no ocurra en 4 horas.** Un soak de 24 h encuentra cosas que uno de 4 no.
- **No sobrevive a una suspensión del equipo.** Si la máquina se suspende, los `elapsed_s` se
  descuadran y la muestra deja de ser comparable. Por eso se lanza en una máquina que no se apaga.

## Estado de ejecución

| Qué | Estado |
| --- | --- |
| Instrumento (`scripts/soak-test.ps1`) | ✅ escrito y validado con una smoke corta |
| Documentación (esta página) | ✅ |
| Ejecución de 4 h con backend simulado | ⬜ **pendiente** — se lanza a mano |
| Ejecución de 4 h con motor real (`llama.cpp`) | ⬜ **pendiente** — requiere el motor y el modelo |

No hay resultados que citar. Cuando se corran, el CSV y su lectura van aquí con la fecha, la
máquina y la versión, porque un soak sin esas tres cosas no es reproducible.
