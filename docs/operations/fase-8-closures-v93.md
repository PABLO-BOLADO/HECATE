# Cierre de la fase 8 · ronda 93

- **Ronda:** 93 · **Fase:** 8 · **Tickets:** T70–T77
- **Presupuesto:** **0 generaciones** declaradas · **0 ejecutadas**. Auditoría sobre el árbol.
- **Reglas:** R125, R145, R158 · **ADR:** [0198](../adr/0198-errata-0197.md)

## 1 · Qué se cierra

| ticket | estado | artefacto | qué se cierra |
| --- | --- | --- | --- |
| **T70** | cerrado | [fase-8-closures-v93.md](fase-8-closures-v93.md) | el inventario: **3 artefactos marcados**, 2 ADR que los citan |
| **T71** | cerrado | [0198-errata-0197.md](../adr/0198-errata-0197.md) | la errata del trade de la ronda 92, con sus tres cifras |
| **T72** | cerrado | [fase-8-closures-v93.md](fase-8-closures-v93.md) | las demás conclusiones, una por una |
| **T73** | cerrado | [ticket-audit.md](ticket-audit.md) | **0 huérfanos** de 155 tickets |
| **T74** | cerrado | [fase-8-closures-v93.md](fase-8-closures-v93.md) | el backlog: **14 abiertos** de 15, con dueño y fecha |
| **T75** | propuesta_con_ADR | [fase-8-closures-v93.md](fase-8-closures-v93.md) | las 21 etiquetas humanas: **sin persona, el hueco sigue** |
| **T76** | cerrado | [reglas-que-gobiernan-v93.md](reglas-que-gobiernan-v93.md) | **70 de 158 gobiernan**, y las 5 nuevas saben fallar |
| **T77** | cerrado | [fase-8-closures-v93.md](fase-8-closures-v93.md) | el cierre de la fase |

## 2 · El inventario de conclusiones afectadas (T70)

Un artefacto entra en la lista si declara `truncado: true`, `fuente_retirada: true`, `invertido: true` o
`no_adoptado: true`. Hoy hay **tres**:

| artefacto | marca |
| --- | --- |
| `curva-eje-v91.json` | `invertido` |
| `eje-cobertura-v91.json` | `invertido` |
| `eje-versatilidad-v89.json` | `no_adoptado` |

Y **dos ADR** los citan: el [0185](../adr/0185-inverted-axis.md) y el
[0189](../adr/0189-cobertura-coste-correction.md).

**El caso de la ronda 92 no sale en este barrido**, y hay que decirlo: `calidad-banco-v92.json` **no
lleva el campo `truncado`** porque el medidor de la ronda 92 no lo escribía. El truncamiento se
descubrió **después**, leyendo la distribución de tokens (`min 92 · max 96`). Esa es la lección de
R154: un artefacto que no declara su truncamiento hace que el barrido no lo encuentre.

## 3 · La errata del trade (T71, R158)

El [ADR 0198](../adr/0198-errata-0197.md), escrito en la fase 0, publica las tres cifras que R158
exige:

| qué | valor |
| --- | --- |
| **la conclusión anterior** | acortar la instrucción cuesta 0,0596 de nota y ahorra 67,37 tokens · neto **+4,774** puntos |
| **la que la sustituye** | **el trade se re-emite sobre la intersección** o se publica con su tasa de corte; el signo queda **indeterminado** hasta entonces |
| **el precio de haber publicado la primera** | la decisión de `v4.3.10` se apoyó en ella; de ella dependen el signo de `calidad_del_banco` (−0,238), `acierto_del_banco` (−0,590) y `tokens_por_tarea` (+0,849) |

**Y el veredicto, que es lo que la ronda 93 añade después de medir:** la intersección de las dos ramas
quedó en **13 tareas** y el suelo declarado es **70**, así que el trade **no se re-emite** y se publica
como `no comparable`. Lo que sí quedó medido es el **sesgo, con su dirección**: truncar **empeora** la
nota y **abarata** tokens y latencia, o sea que las dos mitades del trade se movían a favor del brazo
barato. La conclusión anterior no se sostiene como medida; se sostiene como **cota**.

## 4 · Las demás conclusiones (T72)

| ADR | conclusión | ¿se sostiene con el instrumento corregido? | veredicto |
| --- | --- | --- | --- |
| **0185** | `cobertura_coste` está invertido y sale de la fórmula | **sí**: el artefacto sigue declarando `invertido: true` y la fórmula le da 0,0000 | **se sostiene** |
| **0189** | la corrección de `cobertura_coste` no arregló la monotonía | **sí**, y la ronda 93 añade que re-medirla cuesta 480 gen. | **se sostiene** |
| **0197** | el trade de la ronda 92 es la palanca | **no**: medido sobre un brazo truncado | **cambia** → 0198 |
| **0191** | `v4.3.10` se emite con 68,23 | **sí**: la cifra publicada no se reescribe (R14, R123) | **se sostiene**, con la errata al lado |

**Tres se sostienen y una cambia.** Reabrir no obliga a cambiar: obliga a sostenerla con la medición
correcta.

## 5 · La auditoría de tickets (T73)

```
auditoria de 155 tickets
  cerrado               92
  falsado               10
  eliminado_con_ADR     45
  abierto_con_dueno      8
  huerfano               0
```

**Cero huérfanos.** Los 45 `eliminado_con_ADR` tienen su ADR y los 8 abiertos tienen dueño.

## 6 · El backlog (T74)

**14 tickets abiertos, techo 15** (R25). Ninguno se cierra esta ronda sin generaciones:

| bloque | tickets | por qué sigue abierto |
| --- | --- | --- |
| hardware | `C3`, `C4`, `P68-16`, `P68-20`, `HV-1`–`HV-4` | **bloqueado por política** (R41/R10): no hay placa |
| el pool | `V77-3` | no hay modelos candidatos en disco |
| composición | `V77-1`, `V77-2` | requieren bancos nuevos |
| el ítem compuesto | **`V90-4`** | **798 generaciones** (fase 6) |
| el juez | `V91-1` | requiere re-medir el banco con el juez vigente |

**`V90-4` es el único que se movió esta ronda**, y se movió para re-declararse: su base bajó de 8/61 a
6/61 con el estadístico de `acierta()`, así que el hueco **empeoró** y ahora tiene precio exacto.

## 7 · Las 21 etiquetas humanas (T75, R125)

**Siguen vacías.** No hay persona disponible para etiquetar y **el sistema no puede ponerlas**: la regla
existe precisamente para eso. Se publica el estado sin rellenar el hueco:

- **Qué falta:** 21 etiquetas humanas sobre respuestas del banco.
- **Comando literal:** `docs/benchmarks/etiquetado-humano-v90.md` tiene la hoja ciega y el ingestor.
- **Precio:** una persona, no generaciones.
- **Criterio de cierre:** κ entre dos anotadores independientes, o el hueco sigue.

**Cuatro rondas con el mismo hueco y la misma excusa es lo que R124 prohíbe.** Se declara por escrito:
si no hay persona en la ronda 94, el hueco se cierra como `eliminado_con_ADR` con el motivo «no hay
anotador humano disponible», en vez de arrastrarlo otra vez.

## 8 · Las reglas que gobiernan (T76, R145)

| qué | cuántas |
| --- | ---: |
| declaradas | **158** |
| implementadas en `check-rules.py` | 109 |
| **invocadas por la puerta** | **70** |
| **en verde** | **70 de 70** |

**Ninguna se retira en esta ronda.** Las 88 que no se automatizan son de prosa, de criterio humano o
absorbidas por otra, y R145 no pide borrarlas: pide no fingir que gobiernan.

## 9 · Presupuesto ejecutado

**0 de 0.** Auditoría: barrido de artefactos, recuento de tickets y de reglas.

## 10 · El comando de verificación

```bash
.venv/Scripts/python.exe scripts/audit-tickets.py
.venv/Scripts/python.exe scripts/todas-las-reglas-v93.py
.venv/Scripts/python.exe scripts/check-fase.py 8
```
