# ADR 0112 · R83 · El bus está cableado en `ingress` o no cuenta

- **Estado:** aceptado, **vinculante**
- **Fecha:** 2026-11-07
- **Cumple:** R83 · relacionado con [ADR 0108](0108-cell-communication.md),
  [ADR 0111](0111-superiority-by-construction.md), [ADR 0115](0115-capacity-with-full-architecture.md)

## 1 · El hecho que obliga a este ADR

La ronda 80 entregó cinco capas de comunicación con veinte tests unitarios, tres de integración y
**5/5 dentro de su objetivo de latencia**. Y el eje de capacidad salió **0 solo-tejido / 22
solo-router**, con `p = 4,77e-07`.

Las dos cosas son verdad a la vez, y esa es la lección:

> **El bus se mide, pero no se ejecuta.** `crates/core/mesh-worker-net/src/cellbus.rs` no lo importa
> `crates/core/hecate-node/src/ingress.rs`. El camino de la petición HTTP sigue siendo
> `dispatch → completions → complete → reparto`. La coordinación está al lado del camino, no dentro.

Es la lección del prompt 62 repetida con otra pieza: *un módulo que existe no es un módulo que
activa*. La diferencia se mide, y en la ronda 80 se midió en contra.

## 2 · La decisión

**Ninguna capa cuenta como entregada si no se ejecuta en el camino de una petición HTTP real.**

Cada capa tiene su punto de inserción, y no es intercambiable:

| capa | dónde se ejecuta | qué publica o consulta |
| --- | --- | --- |
| `state_sync` | **antes** de repartir, sobre las células candidatas | estado y confianza de cada célula de la pizarra |
| `hypothesis_broadcast` | **al elegir** el reparto | «exploro la tarea T con la célula C y confianza Y» |
| `shared_kv` | **antes** de la inferencia | contexto compartido de la tarea, para no repetir prefill |
| `consensus_loop` | **al agregar** las respuestas candidatas | voto ponderado por confianza sobre las respuestas reales |
| `self_correction` | **al detectar** confianza baja | petición de revisión a una célula distinta de la que respondió |

**El orden importa** y está en [`ingress-flow-v81.md`](../architecture/ingress-flow-v81.md): state
sync antes de repartir, hipótesis durante, shared KV antes de inferir, consenso al agregar,
autocorrección al final. Una capa que se ejecute en otro sitio no es esa capa.

## 3 · El criterio, que es comprobable sin leer el código

```bash
grep -c 'CellBus\|state_sync\|consensus_loop\|self_correction' crates/core/hecate-node/src/ingress.rs
```

**Cero antes de esta ronda.** El check `--solo-bus-cableado` de `scripts/check-rules.py` exige que
la cuenta sea mayor que cero **y** que exista un test de integración que arranque el servidor de
verdad, mande una petición por HTTP y compruebe que las capas se ejecutaron. Un `grep` solo
demostraría que la palabra está escrita; el test demuestra que el camino la recorre.

## 4 · Lo que se prohíbe explícitamente

- **Declarar «implementado»** un módulo que ningún camino llama. Eso es exactamente lo que pasó y no
  se repite.
- **Cablear el bus como adorno**: publicar estado y no leerlo, o votar sin usar el resultado. El
  test de integración comprueba el **efecto** (la respuesta cambia, o el contador de la capa sube),
  no la llamada.
- **Meter el bus detrás de un flag apagado por omisión** y llamarlo entregado. Si va detrás de un
  flag, el flag está **encendido** en el camino por omisión, y el A/B lo apaga para comparar.

## 5 · Qué ocurre si no se puede cablear

`propuesta_con_ADR` con los cinco campos de R51: (a) por qué no, (b) qué falta exactamente,
(c) coste S/M/L en horas, (d) condición de desbloqueo, (e) ticket siguiente. **Lo que no se hace es
dejar el ticket en «cerrado» con el bus fuera del camino.** Es el error de la ronda 80 y está
prohibido aquí.

## 6 · Consecuencia sobre las cifras

Los ejes de la ronda 81 **no son comparables con los de la ronda 80** en el eje de capacidad. No es
la misma máquina: es la misma premisa con la coordinación dentro. R14 lo cubre — una hipótesis
falsada se vuelve a medir solo cuando cambia el sistema, y aquí cambia.
