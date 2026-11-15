# Backlog gestionado

> **Regla 25 (ADR 0045):** en cualquier momento hay **como máximo quince** tickets abiertos. Cada uno
> tiene dueño (el archivo donde vive el trabajo), fecha límite, criterio de cierre y criterio de
> eliminación. Si se abre uno, se cierra otro.
>
> **Regla 26:** un ticket sin dueño no existe. Una fila sin fecha tampoco.
>
> **Regla 27:** un ticket que no se va a hacer se elimina **con ADR**, no desaparece.
>
> Este documento es el único backlog. Los tickets de los prompts 64 a 68 están inventariados en
> [`backlog-p64-p68.md`](backlog-p64-p68.md) y clasificados en
> [`backlog-classified.md`](backlog-classified.md).

## 1 · Los tickets abiertos

Hay **cuatro abiertos** al empezar el prompt 76, y **los cuatro son el mismo bloqueo**. Al empezar el
prompt 70 había once (`B1`–`B5`, `C1`–`C6`); los otros siete están medidos, falsados o eliminados con
ADR, cada uno con su cifra ([`fase-1-closures-v41.md`](fase-1-closures-v41.md)).

| id | título | abierto_en | dueño | deadline | estado | criterio_cierre | criterio_eliminacion |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `C3` / `P67-24` | compilar y perfilar `hecate-node` en una placa ARM64 | 2026-11-02 | `docs/operations/deploy-radxa-jetson.md` | cuando A o B (ADR 0061) | bloqueado_decisión | `uname -a` de la placa + `profile` medido en ella | si la placa no se compra, ADR 0054 lo declara cerrado por decisión |
| `C4` / `P67-25` | medir la vía C: dos placas, `uname -a` y 40 tareas | 2026-11-02 | `docs/operations/deploy-radxa-jetson.md` | cuando A o B (ADR 0061) | bloqueado_decisión | dos `uname -a` distintos + informe de 40 tareas | sin dos placas, la vía C queda declarada como no medida (ADR 0054) |
| `P68-16` | `ring` en aarch64 — ruta de compilación en placa | 2026-11-02 | `docs/operations/deploy-radxa-jetson.md` | cuando A o B (ADR 0061) | bloqueado_decisión | compilación en placa con `uname -a` | ADR 0054: la ruta de compilación cruzada ya está hecha |
| `P68-20` | medir vía C | 2026-11-02 | `docs/operations/deploy-radxa-jetson.md` | cuando A o B (ADR 0061) | bloqueado_decisión | ídem que `P67-25` | ídem |

**Cuatro abiertos nuevos de la ronda 77**, todos con dueño y fecha, y todos de software: son
las preguntas que la ronda 77 no pudo cerrar y que **no se aplazan en silencio** (R27). Con
ellos el backlog queda en **8 de 15**.

| id | título | abierto_en | dueño | deadline | estado | criterio_cierre | criterio_eliminacion |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `V77-1` | **banco de formato homogéneo**: 20 tareas con los dos pasos del **mismo** estilo de respuesta | 2026-11-06 | `docs/benchmarks/collective-intelligence-analysis-v77.md` §3 | ronda 78 | abierto | si el tejido sigue ganando con pasos homogéneos, la composición es real; si no, la ganancia era de formato | se elimina con ADR si el banco no cambia la conclusión |
| `V77-2` | **P2 · seleccionar por paso** en vez de concatenar, con la misma evidencia | 2026-11-06 | `docs/benchmarks/banda-070-causa-v77.md` §5 | ronda 78 | abierto | holgura mediana **> 0** en ≥ 20 de las 61 tareas | se falsa con la cifra si la holgura no sube |
| `V77-3` | **más especialistas en el pool**: hoy hay uno y A vale 0,0000 | 2026-11-06 | `docs/architecture/specialized-vs-multipotential-final.md` §5 | ronda 78 | abierto | la comparación A/C informa (A deja de ser 0) | se elimina con ADR si no hay modelos candidatos |
| `V77-4` | **fiabilidad a fallo real**: retirar una célula y contar las tareas que sobreviven | 2026-11-06 | `examples/failover-cells-v78.json` | ronda 78 | **cerrado** | la tercera dimensión de R64 medida, no aproximada | — |

**Dos abiertos nuevos de la ronda 96**, con dueño, fecha y criterio. El primero es la deuda que la
propia ronda mide y no paga; el segundo es la única palanca de software que queda, y llevarla al
backlog es lo que impide que se pierda entre rondas (R27, R150). Con ellos el backlog queda en
**9 de 15**.

| id | título | abierto_en | dueño | deadline | estado | criterio_cierre | criterio_eliminacion |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `V96-1` | **los cinco lotes de traducción que faltan**: 854 documentos, **419,1 h** medidas | 2026-11-14 | `docs/operations/traduccion-v96.md` §7 | ronda 97 | abierto | un lote entero traducido con el multiconjunto de números idéntico (R170.3) | no se elimina: es deuda con precio, y sin precio no se cierra |
| `V96-2` | **una estrategia de agregación que gane 17 de 22 discordantes** con `p < 0,05` y ≤ +15 % de tokens | 2026-11-14 | `examples/ablacion-tejido-v96.json` | ronda 97 | abierto | el eje de capacidad pasa de 0,5000 y `p < 0,05` (P2 y P3 del prompt 96) | se elimina con ADR si dos rondas más no encuentran ninguna con neto positivo (R164) |

**Dos abiertos nuevos de la ronda 97**, con dueño, fecha y criterio. Son las dos deudas que las rutas
cerradas dejan medidas, y **ninguna es la misma ruta con otro nombre** (R174.3): `V97-1` cambia **lo
que el pool es** y `V97-2` cambia **lo que componer cuesta**. La tercera ronda seguida de «una
estrategia más» no se abre: cinco ya devolvieron cero. Con ellos el backlog queda en **11 de 15**.

| id | título | abierto_en | dueño | deadline | estado | criterio_cierre | criterio_eliminacion |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `V97-1` | **un modelo de una familia ausente del pool** (7B Mistral o Phi), no otro tamaño de una que ya está: las siete células son llama, qwen2.5, qwen2.5-coder y smollm2 | 2026-11-15 | `docs/adr/0225-the-pool-was-the-ceiling.md` §«The candidate, and the figure that decides» | ronda 99 | abierto | resuelve **≥ 1 de las 71** que nadie resuelve con `p < 0,05` (`examples/candidato-v97.json` da hoy **2 de 71** con `p = 1,0000`) | se elimina con ADR si dos familias nuevas devuelven 0 de 71: entonces el techo no es el pool y habría que buscar en otra parte |
| `V97-2` | **la composición que ya convierte se cobra ×4,93 tokens**: `preservacion_sin_descarte` convierte 9 de 11 y su neto es +0,7270 porque los tokens restan −0,9094 | 2026-11-15 | `examples/preservacion-v97.json` · `python/hecate/runtime/agregacion.py` | ronda 98 | abierto | convierte **≥ 7 de 11** con **≤ +15 %** de tokens, de modo que el neto sea positivo y se pueda cablear (R164) | no se elimina: es la única palanca de software con conversión medida, y su precio ya está pagado |

**Los cuatro de hardware**, Ninguno de los cuatro de hardware se cierra con código: los cuatro
exigen una placa física que no existe, y el [ADR 0061](../adr/0061-hardware-deferred.md) las aparca
hasta que se cumpla la condición A (capacidad ≥ 80 %, motor 14/14, 4 transportes modelados, cascada al
mínimo medido) o B (decisión del usuario). **Un ticket bloqueado sigue siendo un ticket abierto** y
cuenta para el límite de quince; por eso el backlog está en **4 de 15** y no se «cierra» bajando la
cifra.

**`E1` cerrado en el prompt 76.** `wifi.rs` completa los cinco transportes de primera y
`interfaces_de_primera` llega a **1,000**. La fila se retira porque su criterio de cierre se cumplió
por los dos lados que pedía: `impl TransportStream for` en los cinco ficheros **y** el ítem medido.
→ [`../benchmarks/interfaces-v76.md`](../benchmarks/interfaces-v76.md)

**`D3` cerrado en el prompt 76.** Las dos casuísticas de caída que faltaban están en el arnés de
estabilidad y el RTO en dos equipos sigue declarado como no medido, que es lo que su criterio de
eliminación permitía.

**`D1` cerrado con medición en el prompt 73.** `metrica_29_frontera_de_la_cascada` barren 29 fracciones
(0,02 a 0,92 y **ninguna** da las tres condiciones a la vez: score ≥ 0,5645 **con** tokens ≤ 11,76
y p50 ≤ 2 859 ms. La primera fila ya paga **11,77 tokens** con un margen de 0,01, y no es cuestión de
afinar: el modelo de coste **suma todos los intentos**, así que verificar una sola tarea pone los
tokens por encima de la constante. La condición le es imposible a una cascada **por construcción**.
→ [`../benchmarks/cascada-frontera-v41.md`](../benchmarks/cascada-frontera-v41.md)

**`D2` cerrado con medición en el prompt 73.** La nota de los cinco modelos está medida y
`Llama-3.2-3B` pierde **4,6 %** frente al primario, por debajo del 10 % que la fila pedía.
→ [`../operations/prompt73-closure.md`](prompt73-closure.md) §1, `examples/model-quality.json`

**`E3` cerrado con medición en el prompt 73.** Las 14 palancas del motor medidas con A/B intercalado:
**8 mueven un número y se aplican, 4 se revierten, 2 no arrancan**.
→ [`../benchmarks/motor-levers-v41.md`](../benchmarks/motor-levers-v41.md), `examples/motor-levers.json`

**`E2` cerrado en el prompt 73.** La nota de los cinco modelos sobre las 140 tareas está medida y
publicada en `examples/model-quality.json`: **qwen2.5-3b 0,5968** · **Llama-3.2-3B 0,5694** ·
qwen2.5-0.5b 0,4805 · qwen2.5-coder-0.5b 0,4530 · SmolLM2-135M 0,2995. El criterio de cierre se
cumple por los dos lados: hay nota para los cinco y **`Llama-3.2-3B` pierde 4,6 %** frente al
primario, por debajo del 10 % que la fila pedía.

**`D1` sigue abierto y ahora se sabe por qué.** El mejor secundario mide 0,5694 de nota global, por
debajo de los 0,599 que la cascada necesita en las tareas donde el primario falla. Construir la
cascada antes de tener un secundario que aporte sería construir el aparato y llamar «medición» a lo
que devuelva.

**Cinco abiertos** al cerrar el prompt 73: los dos de la vía C (`C3`, `C4`, bloqueados por el
ADR 0061), la frontera de la cascada (`D1`), la elección del secundario (`D2`) y los transportes que
el hardware difiere (`E1`). `E2` se cerró con medición en esta ronda; `D3` sigue abierto y su parte
medible está publicada. Ninguno se queda en «en curso»: cada uno declara qué lo cierra o qué lo
elimina.

De los once que había al empezar el prompt 70, los nueve restantes están cerrados con su medición o
eliminados con ADR ([`fase-1-closures-v41.md`](fase-1-closures-v41.md)):

| cerrado o eliminado | cómo |
| --- | --- |
| `B4` | **falsado**: p50 2186 ms frente a 1430 (ADR 0053) |
| `B2` | **medido**: −4,7 % p50, IC95 [−169, −23] ms |
| `B1`, `B3` | **eliminados**: atacan CPU cuando el cuello es memoria (ADR 0053) |
| `B5` | **decidido**: no comprar con esta cifra (`via-b-cost-benefit-v41.md`) |
| `C1` | **cerrado**: binario ARM64 de 7 247 808 B, `e_machine = 0xb7` |
| `C6` | **eliminado**: `ring` compila con zig; el cambio de crypto no hace falta (ADR 0054) |
| `C2` | **bloqueado**: QEMU para Windows no trae emulación de usuario aarch64 |
| `C5` | **eliminado**: Docker exige un motor que esta máquina no tiene (ADR 0051) |

Los dos que quedan dependen de **comprar una placa**, que es lo único que ninguna sesión de software
puede hacer. La holgura es de trece tickets por debajo del límite.

**Los cuatro de la ronda 90, resueltos en la 91.** Dos cerrados cobrando, uno falsado con su
cifra, uno re-declarado, y de uno de ellos se abre un ticket más estrecho porque la ronda 91 sólo
pudo cobrar la parte que volvió a medir.

| id | título | abierto_en | dueño | deadline | estado | resultado en la ronda 91 |
| --- | --- | --- | --- | --- | --- | --- |
| `V90-1` | **`calidad_del_banco` lee un instrumento retirado**: la fórmula lee 0,5645 y la ronda 90 midió 0,5265 | 2026-11-10 | `docs/operations/capacidad-item-por-item-v90.md` §3 | ronda 91 | **cerrado (parcial)** | se cobraron `latencia_p50` y `tokens_por_tarea` con **medición nueva** (10 657,3 ms y 62,12 tok): **−3,6992**. `calidad_del_banco` **no se cobró** y pasa a `V91-1` ([ADR 0190](../adr/0190-retired-instruments-charged.md)) |
| `V90-2` | **`capacidad_solo_tejido` no se re-derivó tras R113** | 2026-11-10 | `docs/operations/capacidad-solo-tejido-v90.md` §4 | ronda 91 | **falsado** | con respuestas cortas sobre el banco ciego da **1,000000 con `p = 0,125`**: mejor razón que 0,3750, misma conclusión — **no medible** (R126). No se cobra nada ([`manifestacion-v91.md`](../benchmarks/manifestacion-v91.md) §4) |
| `V90-3` | **`cobertura_coste` premia consultar menos** | 2026-11-10 | `docs/operations/banco-cobertura-v90.md` §4 | ronda 91 | **cerrado** | la curva completa confirma la inversión; el eje **sale de la fórmula**: **−2,6856** ([ADR 0189](../adr/0189-cobertura-coste-correction.md)) |
| `V90-4` | **`tareas_compuestas_resueltas` exige re-correr el banco compuesto** | 2026-11-10 | `docs/operations/fase-6-closures-v90.md` §5 | ronda 92 | **re-declarado** | no se mide en la 91: son **244 generaciones** sobre 61 tareas × 4 configuraciones. Declarado en el presupuesto con su comando literal (R124) |

### Los abiertos que quedan

| id | título | abierto_en | dueño | deadline | estado | criterio_cierre |
| --- | --- | --- | --- | --- | --- | --- |
| `V91-1` | **`calidad_del_banco` sigue leyendo el juez de 1 componente**: la fórmula lee 0,5645 y el vigente da 0,5265. **Cuesta entre −0,154 y −0,016** según qué artefacto se adopte | 2026-11-11 | `docs/operations/capacidad-item-por-item-v90.md` §3 | ronda 92 | abierto | re-medir el banco con el juez vigente **y declarar la frontera R14/R138** antes de cobrar; publicar la bajada |
| `HV-1` | nodos físicos 1 de 3 | 2026-09-14 | `docs/operations/hardware-decision-v91.md` | titular | abierto | comprar o no; la ronda da la cifra |
| `HV-2` | motor 14/14 sin hardware | 2026-09-14 | `docs/operations/hardware-decision-v91.md` | titular | abierto | ídem |
| `HV-3` | cinco transportes | 2026-09-14 | `docs/operations/hardware-decision-v91.md` | titular | abierto | ídem |
| `HV-4` | cascada de capacidad | 2026-09-14 | `docs/operations/techo-v91.md` | titular | abierto | ídem |
| `V90-4` | banco compuesto con respuestas cortas | 2026-11-11 | `docs/operations/fase-5-closures-v91.md` §5 | ronda 92 | abierto | las 244 generaciones ejecutadas y su `p_binomial` publicado |

**Seis abiertos de quince.** La ronda 91 **cierra tres** de los cuatro que heredó y **abre uno**
(`V91-1`), más estrecho que el que cierra: el cobro de `calidad_del_banco` exige una medición que
esta ronda no hizo, y dejarlo dentro de `V90-1` habría escondido la mitad no pagada.

**El orden no es arbitrario.** `V90-1` y `V90-2` son los dos únicos que moverían la cifra con trabajo
de software sin generaciones nuevas, y los dos **en direcciones opuestas**: uno baja 0,154 y el otro
sube 0,750 si su evidencia lo permite. Ese es el estado real de la ronda 90: no hay una palanca
grande, hay dos pequeñas que se compensan en parte.

## 2 · Cómo se usa

- **Abrir** un ticket exige cerrar otro en el mismo commit. El límite no es un objetivo: es una
  restricción.
- **Cerrar** un ticket exige su criterio de cierre cumplido, con la cifra o el test en el commit.
- **Eliminar** un ticket exige un ADR con lo que se intentó, por qué no se hace y cuándo se reabriría.
- **Un ticket bloqueado sigue siendo un ticket abierto.** No se esconde en una lista aparte; se le
  pone condición de cierre y fecha, y cuenta para el límite.

## 3 · El registro de lo eliminado

| ADR | qué cubre | filas |
| --- | --- | ---: |
| [0046](../adr/0046-route-c-ring-and-arm64.md) | vía C: `ring`, ARM64, QEMU, placa | 8 bloqueadas |
| [0048](../adr/0048-papers-applied-and-closed.md) | papers de eficiencia de inferencia | 15 |
| [0049](../adr/0049-capacities-that-never-existed.md) | capacidades que nunca existieron | 14 |
| [0051](../adr/0051-hardware-is-not-simulated.md) | simulación de hardware y laboratorio Docker | 2 (+2 bloqueadas) |

## 4 · Revisión

| fecha | abiertos | qué cambió |
| --- | ---: | --- |
| 2026-11-02 | **11** | primera vez que hay un backlog con límite: 121 heredados → 11 trabajos únicos |
