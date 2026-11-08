# Manifestación de la ronda 87 · los cuatro ejes con el control delante

> R82: la superioridad del tejido es **consecuencia lógica** de su definición (suma + intersticio).
> Lo que se mide es **cuánto se manifiesta** hoy. R87: el veredicto es «cuánto», no «sí».

## La tabla

| eje | cifra | nivel | ¿cuenta en la fórmula? | cuello |
| --- | ---: | --- | --- | --- |
| capacidad | **0,3750** (3/8) | `manifiesta parcial` | **sí** (`efecto real`) | el pool: una tarea de 8 se pierde con el juez estricto |
| cobertura/coste | **0,4410** | `manifiesta parcial` | **sí** (`efecto real`) | la coordinación consulta 3 y no resuelve más que 1 |
| coherencia | **0,3750** | `no manifiesta` | **NO — retirada por su control (R121)** | el pool corrobora el error igual que el acierto |
| versatilidad | **0,0000** (0/2) | `no manifiesta` | sí, pero aporta 0 | el pool tiene un solo `Specialist`; hardware bloqueado |

## Lo que cambió respecto de la ronda 86

| eje | `v4.3.4` | `v4.3.5` | qué lo movió |
| --- | ---: | ---: | --- |
| capacidad | 0,4444 | **0,3750** | juez corregido (R118) |
| cobertura/coste | 0,4410 | 0,4410 | nada: no se re-mide (R113 manda en su numerador) |
| coherencia | 0,3750 | 0,3750 | nada; **sale de la fórmula** (R121) |
| versatilidad | 0,0000 | 0,0000 | nada |

## La columna que faltaba

Hasta esta ronda, un eje podía estar `no manifiesta` y **seguir aportando puntos**. La ronda 87 añade
la columna *¿cuenta en la fórmula?*, y con ella el eje de coherencia pasa de aportar 1,125 puntos a
aportar 0 **sin que su cifra cambie**: lo que cambió fue el respeto a su propio control.

**Un eje que no manifiesta no se abandona: se nombra su cuello y se escribe un plan.** Lo que R82
prohíbe es cerrar la línea con veredicto `artefacto`.

## Los planes, uno por cuello

| cuello | plan | estado |
| --- | --- | --- |
| **el juez** | la auditoría externa de R120, con 21 etiquetas humanas | **declarada, sin medir** ([`juez-auditoria-v87.json`](../../examples/juez-auditoria-v87.json)) |
| **la coordinación** | medir si consultar 3 ayuda o estorba; hoy consulta 3 y resuelve 1 | sin abrir |
| **el pool** | un segundo `Specialist` con nicho distinto (R85) | bloqueado por hardware |
| **el banco** | dos bancos componibles, sellados y auditados | **entregados** ([`composicion-bancos-v87.json`](../../examples/composicion-bancos-v87.json)), medición pendiente |

## Contraste de P4

> **P4** · creatividad: el tejido llega a **≥0,60 en 3 ± 3** de 20 tareas.

**No contrastada.** El banco está sellado y su sello se recalcula (hallazgo de esta ronda: la
construcción necesitaba `separators=(",", ":")` y sin él el sello no era reproducible), pero la
medición exige 120 generaciones que esta ronda no corre. Publicar un cero o un tres sin generar sería
publicar un número del banco, no del tejido.
