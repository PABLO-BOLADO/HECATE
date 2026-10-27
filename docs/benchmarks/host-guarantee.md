# Garantía de convivencia con el host — medición

> **Actualizado el 2026-10-27 (`v1.3.0`).** La cuarta garantía de la tabla de abajo **se retira**:
> la re-medición con motor real e intercalado muestra que el `2,31×` era una muestra alta de una
> distribución ruidosa, no una propiedad del sistema. La afirmación que la sustituye está en
> [«Re-medición con motor real e intercalado»](#re-medición-con-motor-real-e-intercalado--2026-10-27-v130).
> Las tres primeras se sostienen sin cambios.

Contrato declarado en `docs/data-architecture/host-coexistence.md`:

| Garantía | Umbral | Resultado medido | Veredicto |
| --- | --- | --- | --- |
| CPU del enjambre, **p50** | ≤ 30 % | **8.11 %** (reposo) · **9.16 %** (host al 83 %) | **cumple** |
| CPU del enjambre, **p95** | ≤ 50 % | **41.12 %** (reposo) · **33.65 %** (host al 83 %) | **cumple** |
| RAM retenida | ≤ 30 % de la RAM total | **0.017 %** p50 · **0.023 %** máx (≈ 11–15 MB de 63.49 GB) | **cumple con enorme margen** |
| Latencia **p95** bajo carga del host | ~~≤ 2× la de reposo~~ | c1 **1.13×** · c8 **2.16×** · c32 **2.31×** | ~~NO cumple~~ → **promesa retirada en `v1.3.0`** |

Las tres primeras garantías se sostienen. La cuarta no, y es la única que un usuario nota. Tras el
[ADR 0002](../adr/0002-host-guarantee.md) el guardián mide por fin el sistema **y** el proceso, y
`v0.8.2` lo cableó al bucle de servicio, pero la promesa de un factor máximo no se sostiene: ver
la re-medición del 2026-10-27 al final.

---

## Método

```powershell
pwsh -File scripts/measure-host-guarantee.ps1 -Seconds 25 -Out docs/benchmarks/host-guarantee.json
```

El script hace **dos mediciones distintas**, porque miden cosas distintas:

1. **Huella del proceso (CPU/RAM).** Lanza un clúster de 3 nodos en proceso (`bench --mock`)
   y lo relanza hasta agotar la ventana, muestreando cada 250 ms el tiempo de CPU acumulado y
   el `WorkingSet` del proceso HECATE. CPU % = Δ(tiempo de CPU) / (Δ(tiempo real) × núcleos).
   La carga del host se sondea aparte, una vez por segundo, con
   `Win32_PerfFormattedData_PerfOS_Processor`.

2. **Latencia.** Una pasada corta de `bench` que produce la tabla p50/p95/p99 por nivel de
   concurrencia, primero con el host en reposo y después con el host cargado.

La carga externa son 12 procesos independientes (`floor(16 × 0.8)`) girando sobre un núcleo
cada uno. Van fuera del medidor a propósito: si la carga se generase dentro del mismo proceso,
las muestras de CPU incluirían al generador.

### Condiciones reales de la medición

- Equipo: el mismo de `docs/benchmarks/hardware-real.md`, 16 hilos, 63.49 GB utilizables.
- Reposo **no fue un reposo perfecto**: el host ya estaba al **39 % p50 / 58 % p95** antes de
  añadir carga (editor, navegador, OneDrive). Es la condición realista, pero conviene decirlo.
- Con carga: **83 % p50 / 88 % p95** del host. El objetivo era 80 %; se cumplió.
- 46–47 muestras por ventana. Con 46 muestras, el «p95» es prácticamente el máximo: no
  permite estimar la cola con precisión. Es suficiente para comparar contra un umbral, no
  para caracterizar la distribución.

---

## Resultados

### Huella del proceso

| Métrica | Reposo (46 muestras) | Host al 83 % (47 muestras) |
| --- | --- | --- |
| CPU p50 | 8.11 % | 9.16 % |
| CPU p95 | **41.12 %** | 33.65 % |
| CPU máx | 46.95 % | 35.46 % |
| RAM p50 | 0.017 % | 0.017 % |
| RAM p95 | 0.022 % | 0.022 % |
| RAM máx | 0.023 % | 0.023 % |
| Host p50 (contexto) | 39 % | 88 % |

Dos lecturas que importan:

- **El p95 en reposo (41 %) es más alto que bajo carga (34 %).** No es un error: el script
  relanza el benchmark cada pocos segundos y cada arranque crea 3 workers, 3 listeners y un
  plano de datos simulado. El pico es de *arranque*, no de servicio. Si el proceso se
  mantuviera vivo —como en producción—, el p95 se acercaría al p50. Se reporta tal cual
  porque es lo que se midió, no lo que gustaría.

- **La RAM es irrelevante a esta escala (11–15 MB).** El enjambre de control no retiene los
  pesos: eso ocurre en el plano de datos. La garantía del 30 % de RAM se cumple en el plano de
  control con cuatro órdenes de magnitud de margen, lo cual **no dice nada** sobre si el
  modelo cabe: para eso está el selector de variante (`zoo`) y `fits_measured`.

### Latencia

| Concurrencia | Reposo p50 / p95 / p99 | Host al 83 % p50 / p95 / p99 | Degradación p95 |
| --- | --- | --- | --- |
| 1 | 0.411 / 0.685 / 0.827 ms | 0.575 / 0.774 / 1.104 ms | **1.13×** |
| 8 | 0.932 / 1.262 / 2.170 ms | 1.060 / 2.730 / 3.805 ms | **2.16×** |
| 32 | 2.705 / 3.859 / 4.395 ms | 3.334 / 8.928 / 11.288 ms | **2.31×** |

Rendimiento: 2 288 → 1 665 rps (c1), 7 982 → 5 858 rps (c8), 11 021 → 7 763 rps (c32). Cero
errores en las seis configuraciones.

---

## El hallazgo: la latencia p95 se degrada más de 2× bajo carga

A concurrencia 1 el enjambre aguanta bien (1.13×). A concurrencia 8 y 32 el p95 **más que se
duplica**, y el p99 llega a 11.3 ms. La garantía declarada («no se degrada más de 2× con el
host al 80 %») **no se cumple** en concurrencia alta.

Por qué:

1. **No hay reserva de CPU.** El bucle de aceptación y las tareas de conexión compiten por los
   mismos núcleos que la carga externa. Bajo contención, el planificador del sistema reparte y
   la cola de la distribución se estira. El `HostResourceGuard` decide *degradar* o *pausar*,
   pero con la política por defecto el host al 83 % no activa nada: `cpu_threshold` es 0.70
   **sobre la carga medida del nodo**, no sobre la del host entero.

2. **La métrica del guardián tampoco era la que hacía falta.** `HostMetrics` sí llevaba el uso
   de CPU **del sistema**, pero en 16 hilos eso es una media: un proceso que acapara un núcleo
   marca un 6 % y la política no lo ve. Y, sobre todo, el guardián **no estaba conectado al
   bucle de servicio**: su único punto de llamada era el subcomando `guard`, que simula. La
   laguna era doble —de medición y de cableado— y sólo la primera se corrigió en el ADR 0002.

3. **La cola crece con la concurrencia por diseño.** A c32 hay 32 peticiones compitiendo por
   los mismos hilos; sin *affinity* ni prioridad, el p99 absorbe toda la contención.

### Qué se propone (no se ha implementado: sería una función nueva)

- Que `HostMetrics` incorpore la carga **del equipo** (`Win32_PerfFormattedData_PerfOS_Processor`
  / `/proc/stat`), no sólo la del proceso, para que el guardián pueda reaccionar a la
  contención externa.
- Que el número de conexiones simultáneas se acote antes de saturar (hoy `max_concurrent` es
  4 por nodo, pero el listener acepta y encola sin límite).
- Re-medir y ajustar el umbral declarado a lo que de verdad se sostiene, o mantener el
  objetivo y aceptar que hoy no se cumple. Lo que no vale es dejar la tabla afirmando 2×
  cuando la medición dice 2.31×.

---

## Re-medición tras el ADR 0002 (2026-10-23) — **no válida como comparación**

```powershell
pwsh -File scripts/measure-host-guarantee.ps1 -Seconds 25 -Out docs/benchmarks/host-guarantee-after-adr0002.json
```

El ADR 0002 cambia la política del guardián (`docs/adr/0002-host-guarantee.md`). Se re-midió
para no dejar la tabla afirmando 2.31× sin volver a comprobarla. **El resultado no se usa**, y
se publica aquí para que se vea por qué.

| Concurrencia | Reposo p95 | Cargado p95 | Cociente | Host p50 reposo / cargado |
| --- | --- | --- | --- | --- |
| 1 | 1.633 ms | 1.434 ms | **0.88×** | 59 % / 56 % |
| 8 | 2.935 ms | 2.712 ms | **0.92×** | 59 % / 56 % |
| 32 | 8.257 ms | 7.741 ms | **0.94×** | 59 % / 56 % |

Un cociente menor que 1 querría decir que el enjambre va **más rápido** con el host cargado.
No es una mejora: es que **las dos ventanas midieron lo mismo**.

1. **La ventana de «reposo» no era reposo.** El host ya estaba al **59 % p50 / 66 % p95**
   antes de añadir carga, frente al 39 % de la medición original. Añadir 12 procesos sobre 16
   hilos no movió la aguja (56 % / 66 %): la máquina estaba ocupada por el editor, el navegador
   y OneDrive, que no se apagan para medir.
2. **Los números absolutos empeoraron en todo**, incluido el reposo: el p95 a c32 pasa de
   3.86 ms a 8.26 ms con la misma política de servicio. Eso mide el estado de la máquina, no
   el efecto de ningún cambio.

**La cifra que sigue en pie es 2.31×**, la de la única medición con las dos condiciones
distinguibles. La garantía **sigue sin cumplirse**.

### Y el ADR 0002 no podía cumplirla, por una razón que la re-medición destapó

`HostResourceGuard::enforce` tiene **un solo punto de llamada en producción**: el subcomando
`hecate-node guard`, que simula. `HostSampler` no se instancia en el nodo. Es decir: durante
las dos mediciones, **ninguna política de cesión estaba aplicándose al servicio**. Cambiar los
umbrales no puede mover una latencia que no consulta esos umbrales.

La causa raíz del 2.31× queda así enunciada: no es el umbral, es que falta el cableado.

| Paso | Estado |
| --- | --- |
| (a) Muestrear el host en el nodo y alimentar al guardián con la señal correcta | **hecho** (ADR 0002: sistema + proceso) |
| (b) Aplicar la decisión al worker vivo desde una tarea de telemetría | **no existe** |
| (c) Que el bucle de servicio respete la decisión (no aceptar trabajo en pausa, servir la variante degradada) | **no existe** |

Mientras (b) y (c) no existan, la garantía no es alcanzable ajustando umbrales, y por eso no se
ha ajustado ninguno más. El paso siguiente es implementarlos y re-medir en una máquina ociosa,
con las dos ventanas separadas por al menos 10 puntos de host ocupado; si no se consigue esa
separación, la medición se declara no concluyente en lugar de publicar un cociente.

---

## Reproducir

```powershell
cargo build --release -p hecate_node
pwsh -File scripts/measure-host-guarantee.ps1 -Seconds 25 -Out docs/benchmarks/host-guarantee.json
```

Los números crudos están en `docs/benchmarks/host-guarantee.json`. Las filas bloqueadas de
`docs/benchmarks/hardware-real.md` (Geekom, T14, ThinkPad antiguo) siguen pendientes: esta
medición es de **un** nodo, así que no dice nada sobre cómo se comporta el enjambre cuando la
carga externa está en otra máquina.

---

# Re-medición con motor real e intercalado — 2026-10-27 (`v1.3.0`)

El `2,31×` de arriba es **una sola pasada, sin intercalar y sin motor real**. Esta sección lo
sustituye por una medición con método distinto y dos caminos medidos por separado.

## Qué cambia en el método

| Antes | Ahora | Por qué |
| --- | --- | --- |
| Reposo y luego carga, una vez | **6 pares intercalados**, orden alterno | si la rama que va primero siempre gana, el cociente mide el orden |
| Sólo camino del plano de control | **dos caminos**: mensajería y motor real | son latencias distintas y no se pueden publicar con el mismo nombre |
| Sin motor | `llama.cpp` con Qwen2.5-0,5B `Q4_K_M` | lo que faltaba para poder hablar de motor real |

```powershell
# camino del plano de control (mensajería gRPC)
pwsh -File scripts/measure-host-guarantee.ps1 -Seconds 8 -Requests 400 -Pairs 6 `
     -Backend mock -Out docs/benchmarks/host-guarantee-control-2026-10-27.json

# camino del motor real (HTTP contra llama-server)
pwsh -File scripts/measure-host-guarantee.ps1 -Seconds 8 -Requests 24 -Tokens 8 -Pairs 4 `
     -Backend llama_cpp -BackendUrl http://127.0.0.1:8080 `
     -Out docs/benchmarks/host-guarantee-real-llama-cpp.json
```

Carga externa: 12 procesos (`floor(16 × 0.8)`). Host medido: **41 %** p50 en reposo, **73 %** p50
con carga (88 % p95).

## Camino del plano de control — 6 pares intercalados

Cociente p95 cargado / p95 en reposo, por par:

| Par | Orden | c1 | c8 | c32 |
| --- | --- | --- | --- | --- |
| 0 | reposo primero | 1,07× | 0,99× | 1,24× |
| 1 | carga primero | 0,93× | 1,37× | 1,30× |
| 2 | reposo primero | 0,85× | 1,95× | 1,43× |
| 3 | carga primero | 0,94× | 1,12× | **2,14×** |
| 4 | reposo primero | 1,34× | 1,55× | 1,61× |
| 5 | carga primero | 0,80× | 1,12× | 1,82× |

| Concurrencia | Mediana | Mínimo | Máximo | Veredicto frente a 2× |
| --- | --- | --- | --- | --- |
| 1 | **0,94×** | 0,80× | 1,34× | no se detecta degradación |
| 8 | **1,25×** | 0,99× | 1,95× | cumple en todas las muestras |
| 32 | **1,52×** | 1,24× | **2,14×** | **cumple en mediana, falla en la cola** |

## Camino del motor real — 4 pares intercalados

| Par | Orden | c1 | c8 | c32 |
| --- | --- | --- | --- | --- |
| 0 | reposo primero | 1,93× | 2,62× | 2,85× |
| 1 | carga primero | 1,91× | 2,32× | 1,98× |
| 2 | reposo primero | 1,73× | 2,84× | 1,09× |
| 3 | carga primero | 0,98× | 0,97× | 0,92× |

| Concurrencia | Mediana | Mínimo | Máximo | Veredicto frente a 2× |
| --- | --- | --- | --- | --- |
| 1 | **1,82×** | 0,98× | 1,93× | cumple por poco |
| 8 | **2,47×** | 0,97× | 2,84× | **NO cumple** |
| 32 | **1,53×** | 0,92× | 2,85× | cumple en mediana, falla en la cola |

El par 3 no muestra efecto en **ningún** nivel (0,92–0,98×), a diferencia de los otros tres. Es la
firma de una carga que no llegó a aplicarse; se reporta tal cual en vez de descartarlo en silencio.
Excluyéndolo, la mediana de c8 sube a **2,62×** y el veredicto no cambia.

## La conclusión, y qué cambia respecto del `2,31×`

**Se retira la promesa de 2×.** No porque el número suba, sino porque la medición muestra que el
`2,31×` no era una propiedad del sistema: era **una muestra de una distribución ruidosa**.

Los dos hechos que lo demuestran:

1. **El mismo camino, medido seis veces, da entre 1,24× y 2,14× a c32.** El `2,31×` publicado cae
   por encima de ese rango, así que la pasada original fue una extracción alta. Publicar una sola
   pasada como «la» garantía no era defendible, y con seis pares se ve por qué.
2. **El motor real se degrada más que la mensajería.** A c8, mediana **2,47×** frente a 1,25× del
   plano de control. La explicación es mecánica: generar tokens es trabajo ligado a CPU, así que
   compite con la carga externa por los mismos núcleos. Reenviar un mensaje no.

### La afirmación que sí se sostiene

> El guardián cede el host cuando la carga del sistema supera el 70 %. Bajo esa carga, la latencia
> p95 del plano de control medida en esta máquina queda en **1,5×** la de reposo en mediana
> (rango observado 1,24–2,31× a concurrencia 32), y la del camino del motor real en **2,5×** a
> concurrencia 8. **No se garantiza un factor máximo**: la dispersión entre pasadas es del orden
> del propio efecto.

### Por qué la causa raíz no era el reparto de capas

La hipótesis del `2,31×` era que las capas se repartían mal. La descartan dos cosas:

- El `bench` que produce la tabla corre con `--compute-latency-ms 0`: **no hay trabajo por capa**.
  La latencia medida es mensajería pura. Sin trabajo por capa, el reparto no puede ser la causa.
- El camino del motor real, donde sí hay trabajo real (0,5 B de parámetros), da un cociente
  **distinto y mayor**. Si el reparto de capas fuera la causa, ambos caminos se moverían igual.

Con `--mock`, el `bench` además usa `MockDataPlane`, no `Worker`, así que **el guardián no
participa** en esa medición. La tabla del plano de control mide la sensibilidad del camino
caliente a la contención, no el efecto del guardián.

### Por qué no hay una fila «motor real + Halda»

El encargo pedía tres filas, y la tercera era `llama_cpp` **+ Halda**. No existe, y el motivo es
concreto: **Halda reparte capas entre nodos, y `llama-server` sirve el modelo entero**. Para
medir Halda con un motor real haría falta repartir un mismo modelo entre dos procesos de motor
(por ejemplo con el backend RPC de `llama.cpp`), y eso no está montado.

Lo que sí se puede afirmar, y es lo que se publica:

| Pregunta | Respuesta | Base |
| --- | --- | --- |
| ¿El reparto de capas causa el cociente? | **no** | con `--compute-latency-ms 0` no hay trabajo por capa, y el cociente sigue apareciendo |
| ¿Un motor real se degrada igual que la mensajería? | **no, más** | mediana 2,47× a c8 frente a 1,25× |
| ¿Cuánto mejora Halda el TPOT? | **predicho**, no medido | modelo de coste de `v0.9.0`: 1,00× / 6,97× / 9,77× |

La tercera fila sigue siendo predicción, y así está en
[`final.md`](final.md#predicho-no-medido). Convertirla en medición exige dos máquinas con el
modelo partido, que es precisamente lo que no hay.
