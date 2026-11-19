# Instrucciones para agentes · HECATE

> Vive dentro del repositorio por el mismo motivo que el [ADR 0040](../docs/adr/0040-non-negotiable-rules.md):
> una instrucción que solo existe en un prompt externo no la ve un agente nuevo.

## Estado en cinco líneas

1. Versión **`4.3.6`** en `Cargo.toml`; 10 crates, Rust + Tokio el plano de control, Python +
   PyTorch el de datos, Protobuf el contrato.
2. **Capacidad `68,92 %`**, base de R38 y objetivo de un minor **`70,92`**. La ronda 88 **no la
   movió** (Δ 0,00) y por eso emitió **`v4.3.6`**, no `v4.4.0`
   ([ADR 0159](../docs/adr/0159-release-decision.md)). La ronda 87 la había **bajado** 1,55 puntos a
   propósito: el instrumento dejó de mentir ([ADR 0149](../docs/adr/0149-formula-respects-control.md)).
3. **La superioridad del tejido es un teorema, no una hipótesis** (R82): suma + intersticio. Se mide
   **cuánto se manifiesta** en cuatro ejes, cada uno con su **resolución declarada** (R126).
   Hoy: capacidad 0,3750 (**no medible**: 3 de 8, `p = 0,7266`) · cobertura 0,4410 · coherencia
   **retirada por su control** · versatilidad 0,0000.
4. **Σ resoluciones = 1,79 < 2,00 = R38.** Un paso mínimo en cada eje **no paga un minor**. Hacen
   falta dos pasos, o un ítem que no sea un eje ([ADR 0157](../docs/adr/0157-axis-resolution.md)).
   El ítem nombrado para llegar a 70,92 es **`tareas_compuestas_resueltas`** (margen +3,89, hoy
   0,029, condición `0,029 → 0,53`), y **no** está bloqueado por hardware.
5. El **hardware está bloqueado al 0 %**: ARM64 nunca se ha compilado, el laboratorio Docker no se
   ejecuta y no hay una segunda máquina física.

## La puerta, y cómo se paga

**`bash scripts/verify.sh`**, **193 pasos**, local (188 con `SKIP_RUST=1`, 186 con `SKIP_PYTHON=1`,
181 con las dos). **Los cuatro números viajan juntos**: añadir un paso sin renumerar los cuatro es
una cifra inventada en la salida que lee el operador. **El cuarto se deriva**
(`193 − 5 − 7 = 181`) y `count-tests.sh` aborta si `STEP_TOTAL` no cuadra con las invocaciones de
`section`, así que la resta ya no se escribe a mano en ningún sitio que la puerta lea.

**La ronda 100 añadió seis pasos y no cinco.** El plan decía «R189 a R193, cinco reglas, 165 → 170»;
el árbol necesitaba seis, porque el paso de **R188 tampoco existía**: su check se perdió en un
`git checkout -- .` al cerrar la ronda 99 y el acta de la fase 16 lo daba por presente. 165 + 6 =
**171**, y el 170 prometido se publica como no alcanzado en vez de recortar un paso para encajar
con el papel.

Desde la ronda 88 el proceso cambia de **cadencia**, no de contenido (R127,
[ADR 0158](../docs/adr/0158-push-cadence.md)):

| | antes | ahora |
| --- | --- | --- |
| commit | uno por ticket | **uno por ticket** |
| `preflight.sh` antes de commitear | no existía | **< 90 s** |
| push | uno por ticket (**25–45 h por ronda**) | **uno por fase** (6) |
| árbol que verifica la puerta | el de trabajo, **móvil** | **el commit, inmóvil** (R122) |

`HECATE_FAST=1` es legítimo en local y **`verify.sh` aborta si va con `VERIFY_HOOK=1`**: el paso que
se salta es siempre el que hacía falta.

## Las lecciones que más caro han costado

- **Un instrumento sin resolución declarada no mide.** Diez corridas idénticas dan `ttft`
  **226,15 ms** con un rango del **13,45 %**: la **Δ mínima detectable son 30,4 ms**
  ([ADR 0097](../docs/adr/0097-latency-resolution-ceiling.md)). La ronda 88 aplicó la misma lección
  a los ejes: el de capacidad movió 0,42 puntos y no puede distinguirlos de cero con `n = 8`.
- **Un número que sube al cambiar de banco no es un número que sube.** El banco compuesto descarta
  las tareas que una célula sola resuelve; una regla de puntuación más blanda **deja pasar más
  tareas** y el recuento sube sin que el sistema mejore. La comparación se hace **sobre la
  intersección**.
- **Un banco que se construye sabiendo el resultado encuentra el resultado.** Los siete bancos del
  proyecto eran **superconjuntos unos de otros** (`40 ⊆ 61 ⊆ 76`, `49 ⊆ 68`): no había ni una réplica
  independiente y «confirmar» era confirmar lo ya confirmado. Y el control negativo decide: si
  barajar `requires` **iguala** la señal —3 contra 3, 1 contra 1—, lo que se mide no es la señal
  ([ADR 0104](../docs/adr/0104-fragile-or-artifact.md)). El banco se sella **antes** de medir o no
  es ciego (R72).
- **Un cociente con el denominador elegido después de ver el numerador da la respuesta contraria.**
  Pasó dos veces: el banco que crecía (ronda 78) y la cobertura dividida por el cómputo de las tareas
  **resueltas** (ronda 80), que daba «el tejido gana» (43,80 vs 104,08) donde el denominador correcto
  da «el router gana 7,87×». La defensa: **declarar el denominador en el ADR antes de medir**.
- **Un control que existe y no gobierna no es un control.** La ronda 87 encontró tres la misma
  semana: un campo `entra_en_la_formula` que se publicaba y no se leía, una tolerancia de gate **once
  veces mayor** que la deriva que debía cazar, y un campo `condición` de ADR escrito por lo que la
  propuesta *iba a* producir. Los tres dejaban la cifra **alta**.
- **Un sello que no se puede recalcular no sella.** El del banco de creatividad necesitaba
  `separators=(",", ":")`; con los separadores por defecto el `sha256` no reproducía el valor
  publicado, así que cualquiera pudo haberlo escrito a mano.
- **«Este puerto está cerrado» no se escribe, se construye.** Un número fijo dentro del rango
  efímero (49152–65535) puede estar ocupado por otro test del mismo binario
  ([ADR 0152](../docs/adr/0152-ephemeral-port-flake.md)).

## Qué leer antes de tocar nada

| documento | por qué |
| --- | --- |
| [`docs/vision.md`](../docs/vision.md) | qué es esto, qué no es, y qué exige la `v4.0` y la `v5.0` |
| [`docs/operations/real-progress.md`](../docs/operations/real-progress.md) | la cifra canónica, con fuente por fila |
| [`docs/adr/0040-non-negotiable-rules.md`](../docs/adr/0040-non-negotiable-rules.md) | las reglas, con su porqué y su comando |
| [`docs/verify.md`](../docs/verify.md) | los 193 pasos y qué comprueba cada uno |
| [`docs/operations/resolucion-ejes-v88.md`](../docs/operations/resolucion-ejes-v88.md) | **cuánto mueve un paso de cada eje** y por qué Σ = 1,79 < 2,00 |
| [`docs/benchmarks/manifestacion-v88.md`](../docs/benchmarks/manifestacion-v88.md) | los cuatro ejes con nivel, cuello y resolución |

## Las reglas, una línea cada una

R1 · **Cero stubs.** Nada de `todo!()`, `unimplemented!()` ni un verde que no compare con nada.
R2 · **Cero CI en la nube.** `scripts/verify.sh` es la única puerta.
R3 · **A/B intercalado.** Las dos variantes en la misma sesión; nunca una sesión por variante.
R4 · **Commit atómico por ticket.** R127 cambia la cadencia del push, no la atomicidad del commit.
R5 · **Árbol limpio antes de codificar.** `git status --porcelain` vacío antes de tocar.
R6 · **La NCM no se toca como compresor.** Está cerrada; sus usos nuevos son modelo de entropía.
R7 · **El organismo es el producto, no el orquestador.** Ningún router nuevo.
R8 · **Activación, no solo envío.** Un ticket cuenta si cambia la respuesta del binario y mueve una
métrica; si no, se cierra falsándolo con una medición.
R9 · **Un test flaky se arregla, no se marca.** Mediana o umbral relativo; nunca `skip`.
R10 · **Hardware bloqueado se documenta, no se simula.** Lo simulado se declara como simulado.
R11 · **El porcentaje real se recalcula con evidencia.** Si una métrica baja, se publica la bajada.
R12 · **Hipótesis falsable antes de codificar**, con las predicciones escritas en el baseline.
R14 · **Una falsación no se re-mide** sin reabrir el ADR. Si cambia el instrumento, es un sistema
distinto y se declara.
R25 · **Como máximo quince abiertos**, con dueño, fecha y criterio de cierre.
R26 · **Un ticket sin dueño no existe.**
R27 · **Lo que se abandona se documenta con ADR**, no desaparece.
R28 · **El release se emite con el backlog gestionado**, no con una vía cumplida.
R29 · **Cero huérfanos**: cada ticket tiene una orden de shell que lo respalda.
R38 · **Capacidad ≥ +2,00 o no hay minor.** Base hoy **68,92**; objetivo **70,92**.
R51 · **Todo ticket se cierra** `cerrado`, `falsado` con tabla o `propuesta_con_ADR` con sus 5 campos.
R72 · **La construcción ciega se demuestra, no se declara.** El sello va sellado antes de medir.
R73 · **La potencia se calcula antes de concluir.** `P(X ≥ 5)`, no `1 − (1 − p₀)ᴺ`.
R75 · **O `efecto real`, o `fragil`, o `artefacto`.** No hay cuarto veredicto.
R78 · **La inteligencia del tejido se mide en cuatro ejes**, no en uno.
R82 · **La superioridad es por construcción.** Se mide cuánto se manifiesta; prohibido el veredicto
`artefacto` global.
R83 · **El bus cableado en `ingress` o no cuenta.**
R106 · **Solo la ablación valida composición.** Barajar orden o tarea **no** la valida.
R109 · **`git push` es la puerta.** No se lanza `verify.sh` a mano **y además** se empuja.
R110 · **`EXIT=0` solo cuenta con el último paso en verde.** El log tiene que acabar en `[N/N]`.
R116 · **Bancos componibles**: ≥3 piezas, ninguna sola resuelve la tarea, sellados antes de medir.
R117 · **Las piezas salen del banco**, nunca de una heurística sobre el enunciado.
R121 · **Un eje suma solo si su control lo permite.** Si `entra_en_la_formula: false`, aporta 0 y el
peso **no se redistribuye**.
R122 · **La puerta corre en un worktree** sobre el commit, no en el árbol de trabajo.
R123 · **Un concepto, una cifra.** El artefacto superado se marca `superado_por` y deja de leerse.
R124 · **El presupuesto de generación se declara y se ejecuta**, o es `propuesta_con_ADR` con el
comando literal. Prohibido abrir ronda con **>500** generaciones pendientes.
R125 · **La etiqueta humana no la pone el sistema.** Se entrega la hoja ciega y el ingestor; la
etiqueta la pone una persona o el hueco sigue.
R126 · **Cada eje declara su resolución** y no se afirma nada por debajo.
R127 · **Preflight por commit, push por fase.** `HECATE_FAST` prohibido en el push.
R168 · **Un margen se publica con su unidad**: `margen_puntos` o `margen_estado`, nunca
`margen` a secas, y el de puntos no pasa su techo. *Paso 146.*
R169 · **Un cambio de producto se mide contra la ablación** y su veredicto nombra el mecanismo;
sin causa nombrada el ticket no cierra. *Paso 147.*
R170 · **El repo se publica en inglés, y traducir no cambia una cifra.** No se traducen el
contrato de generación, las claves de los JSON ni los literales de la puerta. *Paso 148.*
R171 · **La condición del release y la de la compra son dos** y se publican juntas; la de compra
no se rebaja, y la decisión se eleva al titular. *Paso 149.*
R172 · **Una composición no puede perder lo que sus células ya aciertan.** Publica
`preserva_los_aciertos`, `destruidos` y `creados` con su denominador declarado antes de medir, y una
estrategia regresiva no se cablea aunque gane en una categoría. *Paso 151.*
R173 · **El pool declara de qué modelos es, y su techo viaja al lado.** Dos cuantizaciones del mismo
modelo no son dos células. *Paso 152.*
R174 · **Una ruta de software se cierra con fecha y criterio**, con sus cuatro campos —`criterio`,
`fecha`, `que_pasa_si_falla`, `coste`—; si no los cumple se cierra `falsado` con su tabla y la
siguiente entra en vigor sin aplazarse otra vez. *Paso 150.*
R175 · **Una célula que no aporta no se dispara**, y su no-aporte se mide: toda agregación publica
`celulas_disparadas` y `celulas_que_aportaron`, una célula inerte no cuenta como usada, y las dos
rutas de coste viajan juntas. No es un router: no se elige por historial. *Paso 154.*
R176 · **Un coste se publica con el alcance de su aplicación**, con numerador y denominador; un
factor medido en un subconjunto no se extrapola al banco entero sin declararlo. *Paso 153.*
R177 · **Ningún documento de trabajo vive fuera del repositorio** sin declararse, y el directorio de
borrado rápido está prohibido: los mensajes de commit van a `%TEMP%`. *Paso 155.*
R178 · **El idioma se mide por lo que se escribe, no por las tildes**: censo por secuencias de
palabras función, baseline sellado que no puede crecer, y un documento nuevo por encima del umbral
es rojo. *Paso 156.*
R179 · **Retirar una categoría no sube la cobertura**: el denominador es el que el banco declara,
una categoría retirada cuenta como no cubierta, y la retirada exige ADR con sus tres cifras.
*Paso 157.*

Cada una tiene su comprobación en `scripts/check-rules.py`, que es el paso 23 de `verify.sh`.

## La lección del prompt 62, que sigue vigente

**El bar está en el código, no en los documentos.** El prompt 61 envió cuatro capacidades y los
documentos dijeron «4/4 enviadas»; solo una estaba en el camino de la petición y la barra no se
movió. La diferencia entre un módulo que existe y uno que activa es una línea en
`crates/core/hecate-node/src/ingress.rs`, y se mide: **+10,68 puntos y −51,3 % de tokens** en
`metrica_24`.

De ahí la pregunta que hay que hacerse en cada ticket, antes de escribir código:

> ¿esto cambia lo que responde el binario, y qué número se mueve?

Si la respuesta es «ninguno», el ticket se cierra **falsando la hipótesis con una medición**, no
con «no aplica».

## Cómo se comprueba el trabajo

```bash
bash scripts/preflight.sh                 # < 90 s, antes de cada commit (R127)
git commit -F /c/tmp/msg.txt -- <rutas>   # atómico, pathspec explícito, nunca git add -A
bash scripts/check-fase.py <fase>         # cada ticket de la fase tiene su artefacto
bash scripts/gate-worktree.sh --push      # un push por fase, desde el worktree (R122)
```

Y la cascada de cifras **después del último `.md`**, en este orden exacto:

```bash
git add -A
bash scripts/count-tests.sh            # recalcula examples/metrics.json
python scripts/build-corpus-split.py   # split del corpus del NCM
python scripts/sync_metrics.py         # propaga las cifras a la documentación
python scripts/check_metrics.py
```

Detalles que cuestan una hora si se descubren a la mitad:

- **`CARGO_TARGET_DIR`** apunta fuera del repositorio. Sin él, el árbol se llena de artefactos.
- **Un worktree no hereda las junctions `.venv` ni `target`**: hay que pasar `PYTHON=<venv real>`.
- **El fin de línea no es contenido.** `.gitattributes` fuerza LF en el blob; el disco puede tener
  CRLF. Toda huella se calcula normalizando a LF o la puerta acusará a documentos que nadie tocó.
- **`verify.sh` se niega a terminar en verde si el conteo de pasos no cuadra.**
- **PowerShell rompe los heredocs** cuando una línea empieza por espacios. Para scripts largos, se
  escribe un fichero temporal con Python.
- **`.git` es un fichero puntero de 42 bytes**: `.git/msg.txt` se escribe en el árbol de trabajo.
  Usar `/c/tmp/`.
- **`jq` no está instalado**: los equivalentes se escriben con `.venv/Scripts/python.exe -c`.

## Lo que no se hace

- **No se rellena un hueco con un número.** Un `medido: false` es un estado legal; repetirlo tres
  rondas con la misma excusa no lo es (R124).
- **No se mueve un umbral.** R38 en +2,00 · ganancia por categoría ≥3 con ≥+6 · correcta en 0,70.
- **No se reescribe un documento fechado.** Se añade la versión nueva al lado y se marca la vieja
  `superado_por`.
- **No se debilita la puerta para ir más rápido.** R127 cambia la cadencia; los pasos suben de 99 a
  105.
- **No se le pide al sistema una etiqueta que solo puede poner una persona** (R125).
- **No se etiqueta una release sin volver a pasar `verify.sh`.** La `v3.9.0-rc1` se etiquetó sin
  hacerlo y dejó cuatro tests rojos en `main`.
