# ADR 0022 · Reencaminar un salto del pipeline, o declarar que no se reencamina

- **Estado:** Propuesto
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

### Qué empeora

- **No se arregla hoy.** Es un ADR de decisión y la deuda sigue abierta hasta la `v3.2.0`. Decirlo es
  la diferencia entre un ADR y una nota optimista.
- Cambiar el tipo de la tabla de reenvío toca el protocolo interno entre orquestador y worker. No es
  un cambio de una tarde, y hay que hacerlo sin romper un nodo viejo que hable el formato antiguo: el
  campo es parte de una estructura interna de proceso, no del cable, así que el coste es de
  compilación y no de compatibilidad.

### Qué queda abierto

- **El coste de ~2 s por salto muerto** no se reduce con B2: se paga el plazo del primer intento
  antes de probar la alternativa. Con dos alternativas, el peor caso es ~4 s. Un `connect_timeout`
  explícito y menor que el `request_timeout` es la pieza que falta para acotarlo, y no está.
- **No hay prueba de que B2 sirva para algo** hasta que exista el escenario de tres nodos con una
  alternativa viva por capa. `tests/pipeline.rs` hoy no puede montarlo: los planos de datos del test
  son uno por tramo.

### Condición de reapertura

Este ADR se revisa si:

1. Aparece un despliegue real con más de una cadena, y entonces la pregunta cambia de «cómo
   reencamino un salto» a «cómo elijo cadena», que es otro ADR.
2. Se mide un `connect_timeout` que deje el coste del salto muerto por debajo de 200 ms, y entonces
   la opción A deja de estar descartada por medición y vuelve a la mesa.
3. Alguien necesita reintentar la cadena entera de forma automática, y entonces C pasa de «política
   de quien llama» a contrato del nodo.

## Referencias

- [`benchmarks/pipeline-failover.md`](../benchmarks/pipeline-failover.md) — la medición.
- `crates/core/hecate-node/tests/pipeline.rs` —
  `matar_el_nodo_del_medio_corta_la_cadena_pero_los_extremos_siguen_vivos`.
- `crates/core/mesh-worker-net/src/worker.rs:88, 721, 727, 746`.
- `crates/core/mesh-router/src/route.rs:188` (`failover`), `:320` (`redundancy_map`).
- `crates/core/mesh-orchestrator/src/lib.rs:478` (`rewire`), `:520` (`set_routing`), `:677`
  (`handle_failure`).
- [ADR 0019](0019-peer-verification-and-aggregation.md) — la otra mitad de «verificar antes de
  creer», en el ingress en vez de en el salto.
