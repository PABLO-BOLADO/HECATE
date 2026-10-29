# ADR 0023 · Los cuatro modos eran tres estados y una transición

- **Estado:** Aceptado
- **Fecha:** 2026-10-29
- **Fase:** `v3.2.0`
- **Cierra:** fila 14 de [`audit/divergences.md`](../audit/divergences.md) (severidad Media)

## Contexto

El planeamiento original describía cuatro **modos de operación**: Autónomo, Swarm, Growth y
Degradado. La idea sobrevivió hasta hoy en el README, sin que nadie la revisara cuando el código
tomó forma:

| Modo | Qué promete | Estado que publica el README |
| --- | --- | --- |
| Autónomo | Una máquina sola con su IA local; «ejecuta sus fragmentos y **entrena su adaptador**» | `—` |
| Swarm | 2–100 máquinas en la misma LAN, `N` pipelines con réplicas por capa | `healthy` |
| Growth | Se añade hardware y `growth_decision` decide sin reiniciar | `healthy` |
| Degraded | Un nodo cae sin réplica completa; se reencamina o se sirve `ncm-tiny` | `degraded` |

`README.md:127-130`. La columna del estado ya delata algo: el autónomo lleva `—`, no un valor. Un
modo sin estado no es un modo.

### Lo que dice el código

`mesh-orchestrator/src/mode_controller.rs:99` declara **tres** variantes:

```rust
pub enum NodeMode {
    Standalone,
    Cluster { role: ClusterRole, peers: Vec<NodeId> },
    Degraded { reason: DegradationReason, active_peers: Vec<NodeId> },
}
```

No hay cuarta. Y no falta: **Growth no es un estado del nodo**, es una acción sobre el plan.
`mesh-scheduler/src/growth.rs:36` declara `GrowthAction` con tres variantes —`Replicate`,
`ExtendDepth`, `AddExpert`— y `growth_decision` (`growth.rs:120`) elige una mirando el nodo que
llega y el plan vigente. Aplicarla cambia **qué ejecuta cada nodo**, no **en qué modo está**: un
nodo que crece sigue siendo `Standalone` o `Cluster` antes y después.

Es decir: de los cuatro nombres, tres son estados de un enum y el cuarto es un verbo.

### Y una promesa que el código no cumple

El README dice que el nodo autónomo «entrena su adaptador». No lo hace: `TelomeraseAdapter` existe
y se puede entrenar —desde la `v3.2.0`, incluso con lo que el propio nodo sirvió, en
[`tap-to-lora`](../benchmarks/tap-to-lora.md)— pero **nadie lo llama desde el bucle del nodo**.
Entrenar hoy es una operación que alguien lanza, no algo que el nodo haga por estar en un modo.

## Decisión

**Se mantienen tres estados y se reclasifica el cuarto como transición.** Ni se conservan los cuatro
ni se abandonan: se les pone el nombre que les corresponde.

| Nombre del roadmap | Qué es de verdad | Destino |
| --- | --- | --- |
| Autónomo | `NodeMode::Standalone`, el estado inicial y por omisión | **Se queda** como estado. Se retira la frase «entrena su adaptador» del README, porque no es cierta hoy |
| Swarm | `NodeMode::Cluster { role, peers }` | **Se queda** como estado, con sus datos dentro |
| Degradado | `NodeMode::Degraded { reason, active_peers }` | **Se queda** como estado, y el motivo viaja con él |
| Growth | `GrowthAction` + `growth_decision`: una acción sobre el `SwarmPlan` | **Se reclasifica** como transición. No entra en `NodeMode` y no se le inventa un estado |

La regla que separa las dos categorías, para que la próxima pieza no vuelva a confundirlas:

> Un **estado** responde «¿qué es este nodo ahora?» y se puede consultar sin efectos. Una
> **transición** responde «¿qué va a pasar?» y produce un cambio observable en el plan.

`NodeMode` cumple lo primero: `ModeController::current()` lo devuelve sin tocar nada, y cada cambio
emite un `TransitionReceipt` para que sea auditable. `growth_decision` cumple lo segundo: es una
función pura que devuelve una acción, y aplicarla es un paso aparte.

## Consecuencias

### Qué mejora

- El README deja de describir cuatro cosas como si fueran del mismo tipo. Quien lo lea para saber
  qué modos expone el nodo encuentra tres, que son los que hay.
- Se cierra la fila 14 de `divergences.md`, y con ella la promesa del autónomo que entrena solo.
- La clasificación es **falsable**: se comprueba mirando si el nombre aparece en `NodeMode` o en
  `GrowthAction`. No hace falta interpretar nada.

### Qué empeora

- El roadmap original pierde una cifra redonda. «Cuatro modos» suena a arquitectura; «tres estados y
  una transición» suena a que alguien pensó poco la primera vez. Es lo que pasó.
- Quien llegue buscando «Growth mode» no lo va a encontrar, y tendrá que leer este ADR para saber
  dónde está. Se acepta: es preferible a un enum con una variante que nadie sabe cuándo se usa.

### Lo que sigue abierto

- **El nodo no entrena su adaptador.** Eso no lo arregla un ADR de nombres. La pieza existe
  (`tap_adapter.py`), el disparador no: nadie la llama desde el bucle. `docs/targets.md` §2.5 lo
  deja escrito como deuda.
- **`Degraded` no se ha visto en un despliegue real.** Está probado en `mode_controller.rs` y en
  `tests/mode_serving.rs`, y nunca en dos máquinas. Es lo que prepara
  [`operations/two-machines-test.md`](../operations/two-machines-test.md) y todavía no se ha
  ejecutado.

### Condición de reapertura

Este ADR se revisa si:

1. Aparece un nodo que **cambia lo que sirve sin intervención** —entrena y aplica su adaptador en
   marcha—. Entonces `Autonomous` sí sería un estado distinto de `Standalone`, porque respondería
   «qué es este nodo ahora» y la respuesta cambiaría sola.
2. `growth_decision` pasa a modificar el modo del nodo además del plan. Hoy no lo hace; si lo
   hiciera, la transición sería un estado y esta clasificación se caería.
3. Alguien necesita consultar «¿está creciendo?» como se consulta el modo. Sería la señal de que la
   transición tiene duración observable y merece estado propio.

## Referencias

- `crates/core/mesh-orchestrator/src/mode_controller.rs:41` (`ClusterRole`), `:99` (`NodeMode`),
  `:240` (`ModeController::new`, nace en `Standalone`).
- `crates/core/mesh-scheduler/src/growth.rs:36` (`GrowthAction`), `:120` (`growth_decision`).
- `crates/core/mesh-orchestrator/src/jev.rs:549-561` — cómo se consulta la decisión de crecimiento.
- `README.md:123-131` — la tabla que este ADR corrige.
- `docs/audit/divergences.md` fila 14.
