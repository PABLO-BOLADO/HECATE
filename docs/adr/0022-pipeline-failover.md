# ADR 0022 · Reencaminar un salto del pipeline, o declarar que no se reencamina

- **Estado:** Aceptado · **B2 implementado en la `v3.3.0`**
- **Fecha:** 2026-10-29
- **Fase:** `v3.2.0`
- **Cierra:** `docs/targets.md` §2.8 y la fila 22 de `docs/audit/divergences.md` (severidad **Alta**)

## Contexto

Repartir un modelo en tres nodos funciona: `tests/pipeline.rs` prueba que una petición atraviesa los
tres y que el reparto **no cambia** el resultado.

El mismo fichero prueba otra cosa, medida en
[`benchmarks/pipeline-failover.md`](../benchmarks/pipeline-failover.md): matar el nodo del medio
**rompe la cadena**. Tres intentos fallan en 2044,5 / 2048,9 / 2050,5 ms, los dos procesos de los
extremos siguen vivos, y la cola preguntada directamente sigue computando sus capas. Lo que
desaparece es la cadena, no los nodos.

### Por qué no hay failover en el salto

| Pieza | Qué hay | Consecuencia |
| --- | --- | --- |
| Tabla de reenvío | `worker.rs:88` — `pub routing: BTreeMap<u32, SocketAddr>` | **Una** dirección por capa. No hay alternativas que probar |
| Reenvío | `worker.rs:727` — `routing.get(&(layer_end + 1))` | Reenvía a lo que haya; no hay segunda opción |
| Fallo del salto | `worker.rs:746` — el `timeout` devuelve `WorkerError::Peer` | **No hay reintento**: la petición termina en error |
| Traza | `worker.rs:721` — `trace.iter().any(...)` | La petición ya sabe por qué nodos ha pasado |

El failover **sí existe**, pero en el plano de control: `mesh-router/src/route.rs:188`
(`failover`) reconstruye la ruta con `redundancy_map`, y `mesh-orchestrator/src/lib.rs:677`
(`handle_failure`) lo invoca desde el bucle de monitorización. Después, `lib.rs:478` (`rewire`)
reconstruye la tabla y la empuja con `set_routing` (`lib.rs:520`).

Es decir: **el failover repara la ruta de la petición siguiente, no la que está dentro.** Cuando el
orquestador repara, la petición que chocó con el nodo muerto ya recibió su error.

### El dato que faltaba y ahora existe

Ninguna de estas opciones se puede elegir «por elegancia», así que conviene tener el coste medido:
un salto muerto no falla rápido, cuesta **~2 s** (el plazo lo pone la pila TCP al conectar contra un
puerto que ya no escucha). Cualquier reintento contra el mismo nodo paga esos 2 s otra vez.

## Opciones consideradas

### A · Reintentar el mismo salto N veces

Barato de implementar y **descartable por medición**. El fallo observado es «no se puede establecer
una conexión» (`os error 10061`): reintentar contra el mismo puerto da el mismo error, y cada
intento cuesta 2 s. Con `N = 3` la petición tarda 6 s en fallar en vez de 2, sin mejorar la
probabilidad de servirla.

**Sólo ayuda** a errores transitorios (un flujo del pool que murió porque el vecino reinició). Ese
caso **ya está cubierto**: `pool.rs` descarta el flujo muerto y reintenta una vez con uno nuevo.

Se rechaza como mecanismo de tolerancia. Se conserva el reintento de `pool.rs` que ya existe.

### B · Consultar `redundancy_map` y reenviar a una alternativa

Es la opción que resuelve el fallo medido: si la capa `L` la sirven dos nodos vivos, un salto puede
probar el siguiente.

Hay dos formas de hacerlo y la diferencia importa mucho:

**B1 — el worker consulta el plan.** El worker recibe el `ShardingPlan` y llama a
`redundancy_map` en el camino caliente. **Se rechaza**: rompe la dirección de la dependencia que el
proyecto sostiene desde la `v0.4.0` — el worker no conoce el plan, igual que `mesh-router` no conoce
Tokio. Meter el plan en el bucle de red arrastra la política al sitio del que se sacó.

**B2 — el plano de control empuja las alternativas.** `rewire` (`lib.rs:478`) ya calcula la tabla y
la empuja con `set_routing`. Basta con que la tabla pase de **una** dirección por capa a **una lista
ordenada** por capa, y que el worker las pruebe en orden hasta que una conteste. El worker sigue sin
saber qué es un plan, un mapa de redundancia ni una política: sólo sabe «para esta capa, prueba
estas direcciones en este orden». La política vive donde ya vive.

Coste: cambiar `BTreeMap<u32, SocketAddr>` por `BTreeMap<u32, Vec<SocketAddr>>` en el protocolo
interno de `set_routing`, y un bucle de intentos en `worker.rs:727`.

**El riesgo que B2 introduce y hay que resolver antes de codificarlo:** con listas de longitud > 1,
una petición puede visitar el mismo nodo dos veces. La traza ya lo detecta (`worker.rs:721`), así
que la regla es: **no probar una alternativa que ya esté en la traza**. Sin eso, dos nodos que se
tienen el uno al otro como alternativa se reenvían la petición hasta agotar los saltos.

### C · La cadena es la unidad de redundancia; se reintenta entera

Si un salto falla, se descarta la ruta y se empieza otra cadena desde la capa 0.

Es lo más simple de razonar y no toca el plano de datos. Pero:

- Exige que **quien llama** reintente, porque hoy el ingress manda la petición a la cabeza
  (`forward`, capa 0) y la cabeza es un worker: no puede reiniciar la cadena.
- Un reintento completo paga otra vez **todo** el cómputo de los tramos que sí funcionaron, no sólo
  el salto roto.
- El orquestador ya puede reparar la ruta (`failover`) y la petición siguiente la usa. Es decir, C
  **ya está implementado a medias**: lo que falta es que el cliente reintente, y eso es una decisión
  de quien llama, no del nodo.

## Decisión

**Se pospone la implementación y se decide ahora el contrato.** No se elige entre B y C en
abstracto: se elige lo que cada uno puede prometer, y se deja escrito para que el operador no tenga
que deducirlo.

1. **Hoy (y hasta la `v3.2.0`): un salto es un punto único de fallo, y se declara.** El README,
   `targets.md` §2.8 y este ADR lo dicen. Un despliegue que necesite tolerar la caída de un nodo del
   medio tiene que poner la redundancia **en la cadena** (varias cadenas, o réplicas por tramo
   elegidas antes de empezar), no en el salto. Dejar el comportamiento actual sin documentar no era
   una opción: parecía tolerancia y no lo era.

2. **La implementación elegida es B2**, con estas condiciones, en este orden:
   - La tabla de reenvío pasa a admitir **varias direcciones por capa**, y `rewire` las rellena
     desde `redundancy_map` ordenadas por latencia declarada.
   - Regla anti-bucle: **no se prueba una dirección que ya esté en la traza**.
   - Orden de intento: **latencia declarada**, no calidad medida. La calidad mide respuestas de
     texto; un salto no produce texto, transporta activaciones. Usar la calidad aquí sería aplicar
     un criterio de un eje a otro.
   - Si todas las alternativas fallan, se devuelve `WorkerError::Peer` como hoy. Sin invención de
     errores nuevos.
3. **A se rechaza por medición** y C se queda como lo que ya es: la política de quien llama, con
   `failover()` disponible en el plano de control.

## Consecuencias

### Qué mejora

- La brecha más severa del proyecto deja de ser un hallazgo abierto sin decisión: hay una opción,
  un orden de implementación y los riesgos nombrados.
- B2 no rompe la separación de planos. Es la razón de elegirla sobre B1, y esa razón sobrevive al
  paso del tiempo mejor que una preferencia.
- **Desde la `v3.3.0` está implementada**, y el salto deja de ser un punto único de fallo. Lo que
  antes era una decisión escrita es ahora una propiedad con test:
  `matar_el_nodo_del_medio_no_rompe_la_cadena_si_hay_alternativa_declarada`.

## Implementación (`v3.3.0`)

Lo que se construyó, y las tres cosas que salieron distintas de lo que este ADR anticipaba.

### La tabla

`RoutingTable = BTreeMap<u32, Vec<SocketAddr>>` en `mesh-worker-net`. El worker prueba las
entradas en el orden que le dieron, sin filtrar ni reordenar: la política sigue en el plano de
control, que es lo que separa B2 de B1. `rewire()` rellena cada lista con el siguiente tramo de la
ruta en cabeza y detrás las alternativas de `redundancy_map`, **ordenadas por latencia declarada**
y desempatadas por identificador para que el orden sea determinista.

### La regla anti-bucle, con una pieza que este ADR no preveía

El ADR decía «no probar una dirección que ya esté en la traza». `trace` contiene **nombres de
nodo**, y la tabla está indexada por **dirección**: no hay forma de cruzarlos sin inventar un mapa
que no existe. Se resolvió añadiendo `tried: Vec<String>` al `HopHeader` —direcciones, no nombres—
y escribiendo en él la dirección propia antes de reenviar. Eso cierra el bucle A→B→A que
preocupaba al ADR, y además distingue dos cosas que `trace` confunde: un nodo que **sirvió** y una
dirección a la que se **llamó y no contestó**.

### El error, que sí cambió

Este ADR decía que si todas las alternativas fallan se devuelve `WorkerError::Peer` «sin invención
de errores nuevos». Con una sola alternativa eso era exacto; con varias, `Peer` nombra **una** y
oculta las demás, y el operador no puede distinguir «el nodo B está caído» de «la cadena entera
está mal cableada». Se añadió `WorkerError::NoRoute { layer, tried }`, que lleva la capa y **todas**
las direcciones probadas. Es la misma regla que el resto del repositorio aplica a los mensajes de
error —nombrar lo que pasó, no la categoría de lo que pasó— y por eso se cambia la letra de este
ADR en vez de obedecerla.

### Qué empeora

- Cambiar el tipo de la tabla de reenvío tocó el protocolo interno entre orquestador y worker.
  Como este ADR anticipaba, el coste fue de compilación y no de compatibilidad: `tried` viaja con
  `#[serde(default)]`, así que un nodo con el código viejo ignora el campo.
- `--route` pasó a **acumular** en vez de sustituir cuando se repite la misma capa. Es la forma de
declarar alternativas desde la línea de órdenes, y es un cambio de comportamiento silencioso para
quien ya repitiera la capa esperando que la última ganara — que no era una forma útil de usar la
bandera, pero era la que había.

### Qué sigue abierto

- **El coste del salto muerto** no se reduce con B2: se paga el plazo del primer intento antes de
probar la alternativa. En loopback el rechazo es inmediato (el SYN recibe RST), así que el test no
mide ese coste; en una LAN con un nodo colgado —no muerto— cada alternativa cuesta el
`request_timeout` entero. Un `connect_timeout` explícito y menor sigue sin existir.
- **El plano de control sólo declara alternativas si el `ShardingPlan` las tiene.** Un clúster
levantado sin réplicas por capa sigue teniendo un salto por tramo y sigue siendo un SPOF por
tramo. B2 hace *posible* la tolerancia; no la inventa donde no hay réplica.
- **Nadie ha medido cuánto tarda el reintento en una LAN real.** Es la deuda de
[`operations/two-machines-test.md`](../operations/two-machines-test.md).

### Condición de reapertura

Este ADR se revisa si:

1. Aparece un despliegue real con más de una cadena, y entonces la pregunta cambia de «cómo
   reencamino un salto» a «cómo elijo cadena», que es otro ADR.
2. Se mide un `connect_timeout` que deje el coste del salto muerto por debajo de 200 ms, y entonces
   la opción A deja de estar descartada por medición y vuelve a la mesa.
3. Alguien necesita reintentar la cadena entera de forma automática, y entonces C pasa de «política
   de quien llama» a contrato del nodo.

## Referencias

- [`benchmarks/pipeline-failover.md`](../benchmarks/pipeline-failover.md) — la medición del fallo.
- `crates/core/hecate-node/tests/pipeline.rs` —
  `matar_el_nodo_del_medio_corta_la_cadena_pero_los_extremos_siguen_vivos` (el fallo) y
  `matar_el_nodo_del_medio_no_rompe_la_cadena_si_hay_alternativa_declarada` (la corrección), más
  `sin_ninguna_alternativa_viva_el_error_dice_cuantas_se_probaron`.
- `crates/core/mesh-worker-net/src/worker.rs` — `RoutingTable`, `WorkerState::alternativas`,
  `fin_de_cadena`.
- `crates/core/mesh-worker-net/src/error.rs` — `WorkerError::NoRoute`.
- `crates/core/mesh-worker-net/src/frame.rs` — `HopHeader::tried`.
- `crates/core/mesh-router/src/route.rs:188` (`failover`).
- `crates/core/mesh-orchestrator/src/lib.rs` — `rewire` y `Cluster::alternativas`.
- [ADR 0019](0019-peer-verification-and-aggregation.md) — la otra mitad de «verificar antes de
  creer», en el ingress en vez de en el salto.
