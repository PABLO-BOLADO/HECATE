# Instrucciones para agentes · HECATE

> Este fichero **no existía**: el ticket 5 del prompt 63 pedía «actualizar» la memoria del
> repositorio y la ruta `.github/copilot-instructions.md` no estaba. Se crea, y se dice aquí para
> que nadie crea que se perdió contenido.
>
> Vive dentro del repositorio por el mismo motivo que el [ADR 0040](../docs/adr/0040-non-negotiable-rules.md):
> una instrucción que solo existe en un prompt externo no la ve un agente nuevo.

## Estado en cinco líneas

1. Versión **`4.2.1`** en `Cargo.toml`; 10 crates, Rust + Tokio el plano de control, Python +
   PyTorch el de datos, Protobuf el contrato.
2. **Progreso real `36,56 %`**, con el 79 % del peso en ítems que tienen un comando detrás
   ([`docs/operations/real-progress.md`](../docs/operations/real-progress.md)). La capacidad
   demostrada de la fórmula es **74,41 %**. La bajada de esta ronda son **−0,11 puntos** y se publica
   por R11: los dos bancos ciegos entran en el ítem compuesto y el ítem pasa de **1 de 2**
   confirmaciones a **1 de 4** ([`capacity-delta-v79.md`](../docs/operations/capacity-delta-v79.md)).
   R38 se cumple igual —**+2,76 ≥ +2,00** contra `v4.1.0` con los mismos umbrales— porque R38 mide el
   **release**, no la ronda.
3. La tesis central —**el organismo supera a su mejor célula**— **no se ha demostrado, y la ronda 79
   la declara `artefacto`** (`metrica_27_tesis`, [ADR 0104](../docs/adr/0104-fragile-or-artifact.md),
   [ADR 0107](../docs/adr/0107-release-v79.md)). Dos bancos **ciegos sellados antes de medir**:
   **3 de 50 (`p = 0,125`)** y **1 de 59 (`p = 0,500`)**, con el **control negativo empatando con la
   señal** en los dos. El efecto solo vive en el banco que se construyó para encontrarlo
   (`7 de 61`, `p = 0,0078`; `11 de 76` por paso, `p = 0,00049`) y **desaparece al cambiar de banco**.
   La genealogía lo cierra: `40 ⊆ 61`, `61 ⊆ 76`, `49 ⊆ 68` — **antes de esta ronda no existía
   ninguna réplica independiente**. La potencia del banco de 61 es **0,844**, así que **no era un
   problema de tamaño**. **El progreso era el banco creciendo.**
4. El **hardware está bloqueado al 0 %**: ARM64 nunca se ha compilado, el laboratorio Docker no se
   ejecuta y no hay una segunda máquina física.
5. La única puerta es **`bash scripts/verify.sh`**, **63 pasos**, local (58 con `SKIP_RUST=1`, 56 con
   `SKIP_PYTHON=1`, 46 con las dos). No hay CI en la nube y no se acepta: un runner de dos núcleos no
   puede medir un factor de latencia. **Los cuatro números viajan juntos**: añadir un paso sin
   renumerar los cuatro es una cifra inventada en la salida que lee el operador.

## Las dos lecciones que más caro han costado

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


## Qué leer antes de tocar nada

| documento | por qué |
| --- | --- |
| [`docs/vision.md`](../docs/vision.md) | qué es esto, qué no es, y qué exige la `v4.0` y la `v5.0` |
| [`docs/operations/real-progress.md`](../docs/operations/real-progress.md) | la foto real, con fuente por fila |
| [`docs/adr/0040-non-negotiable-rules.md`](../docs/adr/0040-non-negotiable-rules.md) | las reglas, con su porqué y su comando |
| [`docs/verify.md`](../docs/verify.md) | los 63 pasos y qué comprueba cada uno |
| [`docs/operations/capacity-delta-v79.md`](../docs/operations/capacity-delta-v79.md) | por qué la cifra baja y no se esconde (R11, R38) |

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

Cada una tiene su comprobación en `scripts/check-rules.py`, que es el paso 23 de `verify.sh`.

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
bash scripts/verify.sh                 # 63 pasos, aborta al primero que falle
```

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
