# ADR 0050 — Vía B: lo que se mide, lo que no, y con qué se cierra

- **Estado**: aceptado
- **Fecha**: 2026-11-02
- **Versión**: `v3.9.1` → `v4.0.0`
- **Alcance**: `B1`…`B5` del [`backlog.md`](../operations/backlog.md), que sustituyen a nueve filas de
  los prompts 67 y 68 (`P67-15`…`P67-19`, `P68-08`…`P68-13`)
- **Medición de partida**: [`route-b-local.md`](../benchmarks/route-b-local.md)

## Contexto

La vía B pide `p50 ≤ 1430 ms` con dos nodos. El prompt 68 la sacó de «no intentada» — `test-swarm.ps1`
estaba roto desde tres releases y nadie lo sabía — y midió su **overhead**: **+0,5 ms p50 / +19,9 ms
p95** con dos procesos `hecate-node serve` reales, 11 comprobaciones y 0 fallos.

Eso mide el tejido, no la vía. Con `--mock-backend` no hay inferencia, así que la cifra de la vía B
sigue sin existir. La Regla 22 lo dice sin ambigüedad: la inferencia mock no cuenta.

## Decisión

La vía B queda con **cinco trabajos, ordenados por dependencia**, y un criterio de cierre cada uno. No
se abre ningún ticket nuevo y no se compra nada.

| id | trabajo | depende de | se cierra cuando |
| --- | --- | --- | --- |
| `B4` | dos `llama-server` reales, uno por nodo, y medir | nada | `p50 ≤ 1430 ms` con `/health` de un modelo cargado |
| `B1` | reparto prefill/decode entre los dos nodos | `B4` | el flag existe y `B4` se mide con él |
| `B2` | reparto del batch en round-robin | `B4` | 40 tareas con desviación < 5 % del reparto ideal |
| `B3` | pipeline: prefill de i+1 con decode de i | `B2` | `p50` menor que `B2` en la misma sesión |
| `B5` | decidir si la vía B justifica comprar placas | `B4` | decisión escrita con la cifra de `B4` |

**`B4` es el único que importa hoy**, y es el que el proyecto lleva tres prompts sin hacer. No necesita
dinero, ni placa, ni Docker: necesita dos procesos `llama-server` con el modelo que ya está en
`C:\hecate-engines\models\` y un arnés que los mida.

### Lo que NO se hace, y por qué

- **No se compra hardware** (`B5` depende de `B4`). Comprar sin la cifra es comprar una hipótesis.
- **No se usa `mesh-net-emulator` como validación de la vía B.** Es un emulador **de red**, no de nodo:
  emula pérdida y retardo entre procesos, no una segunda máquina. La Regla 15 prohíbe presentarlo como
  hardware y su uso aquí sería peor que inútil: daría una cifra de latencia que no es de inferencia.
- **No se mide la vía B con `--mock-backend`.** Ya está medido el overhead (+0,5 ms) y está publicado
  como lo que es: el tejido funciona.

## Consecuencias

- **Lo que se gana**: la vía B tiene un solo ticket de entrada, con su umbral, y cinco filas en el
  backlog en vez de nueve repartidas por dos prompts.
- **Lo que se pierde**: nada. Ningún release dependía de ella (Regla 28).
- **Riesgo asumido**: `B4` puede dar `p50` muy por encima de 1430 ms en esta máquina —la constante ya
  tarda 2859 ms con `--mock-backend`, que es el suelo sin red—. Si sale así, **se publica**: la vía B
  fallará por una razón que se podrá medir, y esa es la diferencia entre un bloqueo y una derrota.

## Condición de reapertura

No aplica: la vía B está **abierta**, no cerrada. Su cierre es que `B4` dé o no dé la cifra.
