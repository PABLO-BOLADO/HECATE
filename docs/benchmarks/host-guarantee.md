# Garantía de convivencia con el host — medición

Contrato declarado en `docs/data-architecture/host-coexistence.md`:

| Garantía | Umbral | Resultado medido | Veredicto |
| --- | --- | --- | --- |
| CPU del enjambre, **p50** | ≤ 30 % | **8.11 %** (reposo) · **9.16 %** (host al 83 %) | **cumple** |
| CPU del enjambre, **p95** | ≤ 50 % | **41.12 %** (reposo) · **33.65 %** (host al 83 %) | **cumple** |
| RAM retenida | ≤ 30 % de la RAM total | **0.017 %** p50 · **0.023 %** máx (≈ 11–15 MB de 63.49 GB) | **cumple con enorme margen** |
| Latencia **p95** bajo carga del host | ≤ 2× la de reposo | c1 **1.13×** · c8 **2.16×** · c32 **2.31×** | **NO cumple en c8 y c32** |

Las tres primeras garantías se sostienen. La cuarta no, y es la única que un usuario nota.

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

2. **La métrica del guardián y la carga real no son la misma cosa.** `HostMetrics` mide la
   carga que el propio nodo percibe, no la del equipo. Un host al 88 % por 12 procesos ajenos
   puede dejar al guardián en `Continue` porque su muestra de CPU no refleja esa presión. Es
   una laguna de medición, no de política.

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

## Reproducir

```powershell
cargo build --release -p hecate_node
pwsh -File scripts/measure-host-guarantee.ps1 -Seconds 25 -Out docs/benchmarks/host-guarantee.json
```

Los números crudos están en `docs/benchmarks/host-guarantee.json`. Las filas bloqueadas de
`docs/benchmarks/hardware-real.md` (Geekom, T14, ThinkPad antiguo) siguen pendientes: esta
medición es de **un** nodo, así que no dice nada sobre cómo se comporta el enjambre cuando la
carga externa está en otra máquina.
