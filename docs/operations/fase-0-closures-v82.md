# Cierre de la fase 0 · ronda 82

> **Estado:** **8 de 10 cerrados, 2 abiertos.** La fase 0 no está cerrada y el documento lo dice
> antes de la primera tabla.

## 1 · Los tickets

| ticket | título | estado | artefacto |
| --- | --- | --- | --- |
| **T1** | Baseline: los tres huecos, con cifra | `cerrado` | [`prompt82-baseline.md`](prompt82-baseline.md) |
| **T2** | ADR 0118 · R88 | `cerrado` | [`0118-capacity-4-axes.md`](../adr/0118-capacity-4-axes.md) |
| **T3** | ADR 0119 · R89 | `cerrado` | [`0119-artifact-path.md`](../adr/0119-artifact-path.md) |
| **T4** | ADR 0120 · R90 | `cerrado` | [`0120-r38-reformulated.md`](../adr/0120-r38-reformulated.md) |
| **T5** | ADR 0121 · R91 | `cerrado` | [`0121-blind-banks-v82.md`](../adr/0121-blind-banks-v82.md) |
| **T6** | ADR 0122 · R92 | `cerrado` | [`0122-negative-control-v82.md`](../adr/0122-negative-control-v82.md) |
| **T7** | Cinco comprobaciones en `check-rules.py` y cinco pasos en `verify.sh` | `cerrado` | `scripts/check-rules.py` · pasos 75-79 |
| **T8** | Los 23 documentos de la ronda 81 que no se escribieron | `cerrado` | 23 ficheros creados |
| **T9** | Re-auditar el inventario de tickets con la ruta pedida | **`abierto`** | — |
| **T10** | Este cierre | `cerrado` | este documento |

## 2 · T7 · Las cinco reglas, y qué comprueba cada una

| regla | comprobación | qué impide |
| --- | --- | --- |
| **R88** | los 4 ejes pesan 0,15 · los 25 pesos suman **1,00** · cada artefacto declara su `formula` | que el trabajo de una ronda no aparezca en la cifra; que una suma de 0,98 se llame capacidad |
| **R89** | cada ticket con `ruta_pedida`; consolidación con ADR que **nombra el contenido** | cerrar 68 tickets con 23 documentos sin escribir |
| **R90** | el delta declara contra qué release compara y qué versión emite | comparar cifras de varas distintas y llamarlo cumplimiento |
| **R91** | dos bancos con sello `sha256`, **disjuntos**, y la medición **cita el sello** | que dos bancos superconjuntos se llamen réplicas |
| **R92** | cada eje con su barajado y su desenlace publicado | declarar medido un eje que no se controló |

### Las cuatro constantes de `verify.sh`

```
79 · 73 (SKIP_RUST=1) · 71 (SKIP_PYTHON=1) · 60 (las dos)
```

Las cuatro suben **cinco** a la vez. Mover una sola hace que el guardián del final aborte con «se
anunciaron 79 pasos y se ejecutaron 78», que es exactamente lo que tiene que hacer.

## 3 · T8 · Los 23 documentos, y por qué eran un hueco y no una decisión

La ronda 81 cerró 68 tickets con **23 documentos sin escribir** cuyo contenido vivía dentro de otro.
El cierre decía `cerrado` porque el verificador miraba si **un** fichero citado existía.

**Estaban escritos como decisión de consolidación sin ADR.** Eso no es consolidar: consolidar exige
declarar qué contenido se mueve y a dónde (R89). Los 23 se escribieron con la cifra de su artefacto y
el cuello cuando no manifiesta.

| familia | documentos |
| --- | --- |
| las cinco capas del bus | `cableado-{state-sync,hypothesis,shared-kv,consensus,self-correction}-v81.md` |
| la integración | `integracion-http-v81.md`, `peticion-real-v81.md`, `20-peticiones-v81.md` |
| las latencias | `latencias-cableadas-v81.md`, `overhead-cableado-v81.md`, `ab-bus-v81.md` |
| el pool y el juez | `pool-actual-v81.md`, `candidatos-v81.md`, `juez-comparacion-v81.md` |
| los cuatro ejes | `eje-1-capacidad-v81.md` … `eje-4-versatilidad-v81.md` |
| los bancos y el control | `holistica-ciego-1-v81.md`, `holistica-ciego-2-v81.md`, `control-negativo-v81.md` |
| el detalle | `tareas-ganadoras-v81.md` |
| la arquitectura | `../architecture/juez-multi-componente-v81.md` |

Habrían sido **22**; el vigésimo tercero es `architecture/juez-multi-componente-v81.md`, que el
conteo anterior no incluía porque no estaba en `docs/benchmarks/`.

## 4 · T9 · Lo que queda abierto, y por qué no se cierra deprisa

El auditor `scripts/audit-tickets.py` recorre `docs/operations/ticket-inventory.json` y ejecuta la
orden de shell de cada fila. **Sigue comparando la existencia del artefacto, no la `ruta_pedida`.**

Cerrarlo deprisa habría sido cambiar el auditor y volver a pasarlo con el inventario del v81: verde
sin que nada se hubiera arreglado. El trabajo real es reescribir el inventario de los 151 tickets con
su `ruta_pedida`, y eso es más de dos horas.

**Queda abierto y se dice.** `check-rules.py --solo-ruta-artefacto` funciona hoy sobre el cierre de
la ronda 82, no sobre el inventario completo: cubre 21 tickets de 151. Eso es cobertura parcial y se
publica como tal.

## 5 · Lo que la fase 0 sí consiguió

- **Las cinco reglas existen y son ejecutables**, no un párrafo en un ADR.
- **Dos bancos ciegos disjuntos y sellados** antes de medir, con la medición citando el sello.
- **Un control negativo por eje**, con tres barajados fallidos documentados antes del bueno.
- **La cifra honesta**: 74,41 % → **70,38 %** (−4,03), y el release es `v4.3.1`.

## 6 · Cómo se comprueba este cierre

```bash
.venv/Scripts/python.exe scripts/build-round-closure-v82.py
.venv/Scripts/python.exe scripts/check-rules.py --solo-ruta-artefacto
bash scripts/verify.sh        # 79 pasos; los cinco nuevos son el 75 al 79
```
