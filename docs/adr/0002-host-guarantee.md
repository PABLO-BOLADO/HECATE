# 0002. El guardián de host mide el sistema *y* el proceso

## Estado

Aceptado el 2026-10-24. Corrige la laguna de medición descrita en
[`docs/benchmarks/host-guarantee.md`](../benchmarks/host-guarantee.md) y **no** cierra la
garantía de latencia: ver «Consecuencias».

## Contexto

La garantía de convivencia dice: *con el host al 80 %, la latencia p95 del enjambre no se
degrada más de 2×*. La última medición válida da **1.13× a c1, 2.16× a c8 y 2.31× a c32**,
con el host al 83 % p50 y 88 % p95. **No se cumple.**

El guardián existía y tenía tests, pero durante esa medición no hizo nada. Al leer
`HostMetrics` se ve por qué, y son dos defectos distintos:

**1. Medía una sola carga, y era la equivocada.** `evaluate` calculaba
`max(cpu_utilization, memory_utilization, contention)` y lo comparaba contra un único umbral.
`cpu_utilization` es el uso de CPU **del sistema**, que en una máquina de 16 hilos es una
**media**. Si la IA local acapara un núcleo entero, el sistema marca 1/16 ≈ 6 % y la política
dice `Continue`. El guardián no podía ver el caso que más le incumbe: el acaparamiento
provocado por el propio servicio.

**2. No distinguía «el usuario está trabajando» de «yo estoy estorbando».** Las dos
situaciones piden decisiones distintas —en la primera se cede, en la segunda se corrige uno
mismo— y con una sola cifra se tomaban la misma.

Hay un tercer hecho, que no es un defecto del guardián pero condiciona todo lo demás y que
esta fase sacó a la luz al intentar re-medir: **el guardián no está conectado al bucle de
servicio**. Su único punto de llamada en producción es el subcomando `hecate-node guard`, que
simula. `HostSampler` no se instancia en ningún sitio del nodo. Es decir: durante la medición
del 2.31×, ninguna política de cesión podía influir en la latencia, porque nadie la estaba
aplicando. Se documenta aquí en lugar de "arreglarlo" a escondidas.

## Opciones consideradas

**A. Guardián dual: sistema y proceso, con umbrales separados.** Se añaden `process_cpu` y
`process_ram` a `HostMetrics`, se mantienen las cifras del sistema, y cada señal tiene su
umbral. **Elegida.** Es la única opción que ataca el defecto 1: una media no se arregla
cambiando el umbral de la media.

**B. Bajar el umbral de CPU del 0.70 al 0.40 para que el acaparamiento también lo cruce.**
Descartada por dos motivos. Técnicamente, un nodo con el sistema al 40 % no está estrujado y
pausar ahí degradaría el servicio sin motivo. Y sobre todo: es exactamente el movimiento que
el proyecto prohíbe —mover el número para que el síntoma desaparezca sin tocar la causa.

**C. Guardián que mida sólo la contención real** (el factor de ralentización del propio
proceso, que ya se mide). Atractiva porque mide lo que importa —cuánto se ha degradado el
servicio— y no un sustituto. Descartada **para esta fase** porque la contención se obtiene
ejecutando un benchmark de multiplicación de matrices: es demasiado caro para muestrear cada
250 ms y demasiado ruidoso con la máquina ya ocupada. Sigue siendo la mejor señal de las tres
y debería sustituir a las otras dos cuando sea barata de obtener.

## Decisión

`HostMetrics` gana dos campos y conserva los tres que ya tenía:

| Campo | Qué mide | Escala |
| --- | --- | --- |
| `cpu_utilization` | CPU **del sistema** (alias: `system_cpu()`) | `[0, 1]`, media de núcleos |
| `memory_utilization` | memoria **del sistema** (alias: `system_ram()`) | `[0, 1]` |
| `contention` | ralentización medida del proceso frente a su línea base | `[0, 1]` |
| `process_cpu` | CPU de **este proceso**, normalizada por núcleos | `[0, 1]`, `1.0` = todos los núcleos |
| `process_ram` | memoria residente de este proceso / RAM total | `[0, 1]` |

Los dos nombres antiguos se conservan porque `HostMetrics` se serializa y ya viaja en los
informes; los accesores `system_cpu()` / `system_ram()` existen para que la política se lea
con los nombres con los que se decidió.

### Umbrales

| Efecto | Condición | Constante |
| --- | --- | --- |
| **Pausa** | `system_cpu > 0.85` | `DEFAULT_PAUSE_THRESHOLD` |
| **Pausa** | `system_ram > 0.90` | `DEFAULT_MEMORY_PAUSE_THRESHOLD` |
| **Degradación** | `system_cpu > 0.70` | `DEFAULT_CPU_THRESHOLD` |
| **Degradación** | `system_ram > 0.80` | `DEFAULT_MEMORY_THRESHOLD` |
| **Degradación** | `process_cpu > 0.60` | `DEFAULT_PROCESS_CPU_THRESHOLD` |
| **Continuar** | ninguna de las anteriores | — |

Las comparaciones son **estrictas** (`>`), no `>=`: un host que toca exactamente el 85 %
entra en degradación, no en pausa. Está fijado en
`system_cpu_pauses_above_its_own_threshold_and_degrades_below_it`.

**El umbral de pausa baja de 0.92 a 0.85.** No es un aflojamiento para que el test pase —eso
endurece la garantía—: 0.92 dejaba al usuario con el equipo al 90 % antes de que la IA cediera,
que es justo la experiencia que el guardián existe para evitar. La memoria tiene techo de pausa
propio (0.90) porque llenar la RAM provoca *swap* y congela el escritorio, mientras que llenar
un núcleo sólo ralentiza.

**`process_cpu` degrada pero nunca pausa.** Detener el servicio por un problema que la propia
degradación resuelve sería desproporcionado, y además el proceso no puede ceder CPU que no
está usando él. Un umbral de `1.0` desactiva la señal: volver a la política de sólo-sistema es
una decisión explícita y comprobada, no un efecto colateral.

**`process_cpu` queda fuera de la histéresis.** La histéresis existe para que un host que
oscila alrededor de un umbral no haga cargar y descargar modelos en cada muestra. La CPU de
este proceso responde a lo que la propia IA está haciendo y no oscila por el entorno: suavizarla
sólo retrasaría una decisión que ya es nuestra.

### Un defecto de estado que apareció al cambiarlo, y se corrigió

`should_throttle` tenía dos salidas: la rama de histéresis y la rama que delega en `evaluate`.
**Sólo la segunda actualizaba `throttled` y `paused`.** Consecuencia: tras una pausa decidida
por la rama de histéresis, `state.paused` seguía en `false`, y la siguiente recuperación usaba
el escalón de degradación (`cpu_threshold - hysteresis` = 0.60) en vez del de pausa (0.75). El
comportamiento dependía de por dónde había pasado la máquina, no de dónde está. Ahora el estado
se actualiza siempre.

Ese cambio hizo aflorar un test que codificaba una casualidad: `a_paused_worker_recovers_on_a_host_that_is_merely_busy`
comprobaba la recuperación al 65 %, que con el umbral del 70 % **no es una carga degradable**;
pasaba porque el estado incoherente hacía que la rama de histéresis devolviera `Downgrade` sin
serlo. Se corrigió el dato del test (0,72 %, dentro de la banda degradable) y su comentario, no
el umbral. El test sigue existiendo y sigue comprobando lo mismo: que la pausa no sobrevive a un
host no crítico.

## Consecuencias

**Mejora.** El guardián ve por fin el caso que le incumbe: la IA local acaparando. Un nodo con
el sistema al 20 % y el proceso al 80 % pasa de `Continue` a `Downgrade`, y el motivo lo dice
con esas palabras. Está fijado en
`a_process_that_hogs_the_cpu_degrades_even_on_an_idle_host`, y la diferencia entre las dos
políticas sobre muestras concretas en
`the_dual_guard_disagrees_with_the_old_single_signal_policy`.

**La garantía de latencia sigue sin cumplirse, y este ADR no la cumple.** Sería fácil presentar
la re-medición como una victoria: la segunda pasada dio **0,88× / 0,92× / 0,94×**, es decir, por
debajo de 1. Esa cifra **no vale** y no se usa, por dos razones que hay que decir juntas:

1. **Las dos ventanas no eran comparables.** En la re-medición, la ventana de «reposo» tenía el
   host al **59 % p50 / 66 % p95** antes de añadir carga, y la de «cargado» quedó en **56 % /
   66 %**. Añadir 12 procesos no movió la aguja porque la máquina ya estaba ocupada por el
   editor, el navegador y OneDrive. Comparar dos condiciones indistinguibles y llamar al
   cociente «mejora» es exactamente el error que este proyecto no comete.
2. **El guardián no está en el camino de la latencia.** Su único punto de llamada es el
   subcomando `guard`, que simula. Ningún cambio de umbral puede mover una latencia que no
   consulta esos umbrales. El cociente de 0,94× mide ruido de la máquina, no efecto del ADR.

Lo que **sí** se puede afirmar con la medición en la mano: los números absolutos de la segunda
pasada son mucho peores que los de la primera (p95 de 8,26 ms frente a 3,86 ms a c32, con la
misma política de servicio), lo cual confirma que la máquina estaba más cargada y que la
comparación entre pasadas no es válida. La cifra que sigue en pie es **2.31×**, la de la última
medición con las dos condiciones distinguibles.

**Causa raíz del 2.31×, ahora con nombre.** No es el umbral del guardián. Es que el guardián
**no decide nada durante el servicio**. La secuencia correcta es: (a) que `HostSampler`
muestree en el nodo y alimente al guardián —hecho, y este ADR arregla que la muestra sea la
correcta—; (b) que una tarea de telemetría aplique las decisiones al worker vivo; (c) que el
bucle de servicio respete la decisión (no aceptar trabajo mientras está pausado, servir la
variante degradada cuando toca). (b) y (c) no existen todavía. Sin ellas, la garantía no es
alcanzable por muchas vueltas que se le den a los umbrales, y por eso no se han tocado más.

**Abierto.** La contención medida (opción C) es mejor señal que las dos que se usan y hoy es
demasiado cara. Cuando exista una versión incremental, debería sustituir a `process_cpu`.

**Abierto.** `process_ram` se mide y se expone, pero no dispara ninguna decisión propia: la
memoria del proceso ya está contenida por `process_cpu` y por la memoria del sistema. Se
publica para poder medirla antes de darle un umbral, que es el orden correcto.

## Verificación

| Qué | Dónde |
| --- | --- |
| Un proceso que acapara degrada aunque el sistema esté ocioso | `tests/rust/tests/host_guard.rs` · `a_process_that_hogs_the_cpu_degrades_even_on_an_idle_host` |
| La señal de proceso nunca pausa por sí sola | `tests/rust/tests/host_guard.rs` · `the_process_signal_alone_never_pauses_the_node` |
| Los umbrales del ADR son los del código | `tests/rust/tests/host_guard.rs` · `the_default_thresholds_are_the_ones_the_adr_declares` |
| La memoria pausa antes del *swap* y degrada antes de pausar | `tests/rust/tests/host_guard.rs` · `system_ram_pauses_before_the_machine_swaps` |
| La política dual difiere de la anterior en los casos que importan | `tests/rust/tests/host_guard.rs` · `the_dual_guard_disagrees_with_the_old_single_signal_policy` |
| La pausa no sobrevive a un host no crítico | `mesh-orchestrator` · `pause_never_outlives_a_non_critical_host` (200 evaluaciones) |
| El estado del guardián es coherente entre las dos ramas | `mesh-orchestrator` · `a_paused_worker_recovers_on_a_host_that_is_merely_busy` |
| La CLI expone las cinco señales y los seis umbrales | `hecate-node guard --ramp` · `hecate-node guard --process-cpu 0.8` |
