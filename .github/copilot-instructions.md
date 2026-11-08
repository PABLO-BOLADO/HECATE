# Instrucciones para agentes · HECATE

> Este fichero **no existía**: el ticket 5 del prompt 63 pedía «actualizar» la memoria del
> repositorio y la ruta `.github/copilot-instructions.md` no estaba. Se crea, y se dice aquí para
> que nadie crea que se perdió contenido.
>
> Vive dentro del repositorio por el mismo motivo que el [ADR 0040](../docs/adr/0040-non-negotiable-rules.md):
> una instrucción que solo existe en un prompt externo no la ve un agente nuevo.

## Estado en cinco líneas

1. Versión **`4.3.0`** en `Cargo.toml`; 10 crates, Rust + Tokio el plano de control, Python +
   PyTorch el de datos, Protobuf el contrato.
2. **Progreso real `36,56 %`**, con el 79 % del peso en ítems que tienen un comando detrás
   ([`docs/operations/real-progress.md`](../docs/operations/real-progress.md)). La capacidad
   demostrada de la fórmula es **74,41 %** y **no se mueve en la ronda 80**: un instrumento mejor no
   es una capacidad más. R38 se cumple —**+2,76 ≥ +2,00** contra `v4.1.0` con los mismos umbrales—
   porque R38 mide el **release** ([`capacity-delta-v80.md`](../docs/operations/capacity-delta-v80.md)).
3. La pregunta de la tesis cambió, y con ella la respuesta. R82 declara que la superioridad del
   tejido —**suma más intersticio**— es **consecuencia lógica** de su definición, y ordena medir
   **cuánto se manifiesta** en cuatro ejes
   ([ADR 0111](../docs/adr/0111-superiority-by-construction.md)). Resultado medido: **coherencia
   `manifiesta`** (0,1667 → **0,5**), **capacidad `manifiesta parcial`** (0 vs 22; bancos ciegos
   **3/50** y **1/59** con célula en 0, `p = 0,125` y `0,500`, control negativo empatando),
   **cobertura `no manifiesta`** (1,2215 vs 9,6079 tareas/1 000 tok) y **versatilidad `no
   manifiesta`** (0 categorías de 2). **Un eje manifiesta, uno parcial, dos no, cada uno con su
   cuello**: juez, coordinación y pool.
4. El **hardware está bloqueado al 0 %**: ARM64 nunca se ha compilado, el laboratorio Docker no se
   ejecuta y no hay una segunda máquina física.
5. La única puerta es **`bash scripts/verify.sh`**, **79 pasos**, local (73 con `SKIP_RUST=1`, 71 con
   `SKIP_PYTHON=1`, 60 con las dos). No hay CI en la nube y no se acepta: un runner de dos núcleos no
   puede medir un factor de latencia. **Los cuatro números viajan juntos**: añadir un paso sin
   renumerar los cuatro es una cifra inventada en la salida que lee el operador.

## Las lecciones que más caro han costado

- **Un instrumento sin resolución declarada no mide.** Diez corridas idénticas dan `ttft`
  **226,15 ms** con un rango del **13,45 %**: la **Δ mínima detectable son 30,4 ms**
  ([ADR 0097](../docs/adr/0097-latency-resolution-ceiling.md)). Antes de prometer una mejora de
  velocidad, comprobar que el cronómetro la distingue de cero.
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


## Qué leer antes de tocar nada

| documento | por qué |
| --- | --- |
| [`docs/vision.md`](../docs/vision.md) | qué es esto, qué no es, y qué exige la `v4.0` y la `v5.0` |
| [`docs/operations/real-progress.md`](../docs/operations/real-progress.md) | la foto real, con fuente por fila |
| [`docs/adr/0040-non-negotiable-rules.md`](../docs/adr/0040-non-negotiable-rules.md) | las reglas, con su porqué y su comando |
| [`docs/verify.md`](../docs/verify.md) | los 79 pasos y qué comprueba cada uno |
| [`docs/operations/capacity-delta-v80.md`](../docs/operations/capacity-delta-v80.md) | por qué la cifra no se mueve aunque la ronda entregue (R11, R38) |
| [`docs/benchmarks/manifestacion-v80.md`](../docs/benchmarks/manifestacion-v80.md) | los cuatro ejes con su nivel, su cuello y su plan (R82) |

## Las reglas, una línea cada una

R1 · **Cero stubs.** Nada de `todo!()`, `unimplemented!()` ni un verde que no compare con nada.
R2 · **Cero CI en la nube.** `scripts/verify.sh` es la única puerta.
R3 · **A/B intercalado.** Las dos variantes en la misma sesión; nunca una sesión por variante.
R4 · **Commit atómico y push inmediato.** Un ticket, un commit, un push; nada acumulado.
R5 · **Árbol limpio antes de codificar.** `git status --porcelain` vacío antes de tocar.
R6 · **La NCM no se toca como compresor.** Está cerrada; sus usos nuevos son modelo de entropía.
R7 · **El organismo es el producto, no el orquestador.** Ningún router nuevo.
R8 · **Activación, no solo envío.** Un ticket cuenta si cambia la respuesta del binario y mueve una
métrica; si no, se cierra falsándolo con una medición.
R9 · **Un test flaky se arregla, no se marca.** Mediana o umbral relativo; nunca `skip`.
R10 · **Hardware bloqueado se documenta, no se simula.** Lo simulado se declara como simulado.
R11 · **El porcentaje real se recalcula con evidencia.** Si una métrica baja, se publica la bajada.
R72 · **La construcción ciega se demuestra, no se declara.** El sello va sellado antes de medir.
R73 · **La potencia se calcula antes de concluir.** La potencia es `P(X ≥ 5)`, no `1 − (1 − p₀)ᴺ`.
R74 · **La independencia se comprueba por plantilla, no solo por texto exacto.**
R75 · **O `efecto real`, o `fragil`, o `artefacto`.** No hay cuarto veredicto.
R76 · **La matriz A/B/C/D exige dos Specialist.** Con uno vale cero por construcción.
R77 · **La comunicación entre células es la pieza central.** Sin las 5 capas, el tejido es un job queue.
R78 · **La inteligencia del tejido se mide en cuatro ejes**, no en uno.
R79 · **La cobertura se mide por unidad de cómputo total**, no por el de las resueltas.
R80 · **La coherencia se mide**: `utilizado / disponible`, con 0,3 (router) y 0,5 (manifiesta).
R81 · **La versatilidad se mide** en categorías **y** formatos, con el 50 % como umbral.
R82 · **La superioridad es por construcción** (suma + intersticio). Se mide **cuánto se manifiesta**;
prohibido el veredicto `artefacto`. Un eje que no manifiesta es un cuello con nombre y un plan.
R83 · **El bus cableado en `ingress` o no cuenta.** Un módulo que ningún camino llama no es una capa.
R84 · **El juez distingue acuerdo de corrección**: corrección 40 %, razonamiento 40 %, calibración 20 %.
R85 · **Dos `Specialist` con nichos distintos**, medidos con R71, o el bloqueo declarado con su ADR.
R86 · **La capacidad se mide con la arquitectura completa** y la cifra viaja con ella.
R87 · **El veredicto es «cuánto», no «sí»**: cuatro cifras con nivel y cuello en el resumen.

Cada una tiene su comprobación en `scripts/check-rules.py`, que es el paso 23 de `verify.sh`.

## Lo que la ronda 80 cambió en la pregunta

La superioridad del tejido **no se mide**: es un teorema por construcción —**suma** (contiene todo el
pool) más **intersticio** (lo que produce la coordinación y ninguna célula tiene). Lo que se mide es
**cuánto de esa superioridad se manifiesta hoy** ([ADR 0111](../docs/adr/0111-superiority-by-construction.md)).
Cuatro ejes, cada uno con cifra y con cuello:

| eje | cifra de la ronda 80 | nivel | cuello |
| --- | --- | --- | --- |
| capacidad | 0 solo-tejido / 22 solo-router · bancos ciegos 3/50 y 1/59 | `manifiesta parcial` | el **juez** no distingue acuerdo de corrección |
| cobertura/coste | 1,2215 tareas/1 000 tok contra 9,6079 | `no manifiesta` | la **coordinación** consulta 3 y no resuelve más que 1 |
| coherencia | 0,5000 contra 0,1667 | `manifiesta` | — |
| versatilidad | 0 categorías ganadas de 2 exigidas | `no manifiesta` | el **pool** tiene un solo `Specialist` |

**Un eje que no manifiesta no se abandona: se nombra su cuello y se escribe un plan.** Lo que R82
**prohíbe** es cerrar la línea con veredicto `artefacto` —eso era válido en la ronda 79, cuando la
tesis era una afirmación empírica; ya no lo es cuando es una consecuencia lógica.

## Las cuatro reglas del backlog (ADR 0045 y 0055)

R25 · **Como máximo quince abiertos**, con dueño (archivo), fecha y criterio de cierre (paso 24).
R26 · **Un ticket sin dueño no existe.**
R27 · **Lo que se abandona se documenta con ADR**, no desaparece.
R28 · **El release se emite con el backlog gestionado**, no con una vía cumplida.
R29 · **Cero huérfanos**: cada ticket del inventario tiene una orden de shell que lo respalda y
`scripts/audit-tickets.py` la ejecuta; si falla, el ticket es huérfano (paso 25).

El inventario son **151** tickets (121 de los prompts 64–68 + 30 del 69), no los 158 del enunciado.

## La lección del prompt 62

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
bash scripts/count-tests.sh            # recalcula examples/metrics.json
python scripts/sync_metrics.py         # propaga las cifras a la documentación
python scripts/build-corpus-split.py   # split del corpus del NCM
git add -A
bash scripts/verify.sh                 # 79 pasos, aborta al primero que falle
```

Al terminar los 70 tickets de la ronda 80, el cierre se reconstruye y se comprueba con
`.venv/Scripts/python.exe scripts/build-round-closure-v80.py`, que es quien escribe
`examples/round-closure-v80.json` y falla si un ticket cerrado no tiene artefacto en el árbol.

Detalles que cuestan una hora si se descubren a la mitad:

- **`CARGO_TARGET_DIR`** apunta fuera del repositorio. Sin él, el árbol se llena de artefactos.
- **El fin de línea no es contenido.** `.gitattributes` fuerza LF en el blob; el disco puede tener
  CRLF. Toda huella se calcula normalizando a LF o la puerta acusará a documentos que nadie tocó.
- **`verify.sh` se niega a terminar en verde si el conteo de pasos no cuadra.** Un paso añadido sin
  renumerar es una cifra inventada en la salida que lee el operador.
- **PowerShell rompe los heredocs** cuando una línea empieza por espacios. Para scripts largos, se
  escribe un fichero temporal con Python.

## Lo que no se hace

- No se añaden capacidades nuevas mientras el hardware esté al 0 %: primero los bloqueos.
- No se publica una cifra sin el documento que la mide.
- No se reescribe un documento fechado y congelado en un manifiesto.
- No se etiqueta una release sin volver a pasar `verify.sh`. La `v3.9.0-rc1` se etiquetó sin
  hacerlo y dejó cuatro tests rojos en `main`.
