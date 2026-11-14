# Las reglas, y cuántas gobiernan · ronda 93

> **`superado_por: docs/operations/reglas-que-gobiernan-v96.md`** (R123, R159). La ronda 96 encontró
> que R145 leía **este** fichero por su nombre y no el de la ronda vigente, así que el recuento que la
> puerta validaba era el de la ronda 93 mientras la 96 publicaba el suyo. Ahora R145 busca el más
> nuevo; este documento se conserva y deja de leerse.

> Ticket T76 del prompt 93 (**R145**: una regla que no gobierna se ejecuta o se retira).

## 1 · El recuento

| qué | cuántas | de dónde sale |
| --- | ---: | --- |
| reglas **declaradas** en la documentación (R0–R158) | **158** | §3 del prompt 93 y `.github/copilot-instructions.md` |
| comprobaciones implementadas en `check-rules.py` | **109** | `grep -cE "^COMPROBACIONES" scripts/check-rules.py` |
| flags `--solo-*` ejecutables una por una | **108** | `grep -cE "\"--solo-" scripts/check-rules.py` |
| **reglas que la puerta invoca** | **70** | `scripts/todas-las-reglas-v93.py` |
| **en verde hoy** | **70 de 70** | ídem |

**70 de 158 gobiernan de verdad**: tienen una comprobación que la puerta ejecuta y que sabe fallar.

## 2 · Las que no gobiernan, y no es un defecto

Las otras 88 **no son reglas sin implementar**: son reglas **de prosa**, que se cumplen por construcción
o que no se pueden automatizar sin un humano.

| clase | ejemplo | por qué no se automatiza |
| --- | --- | --- |
| **declarativas** | R0 (objetivo a fuego), R82 (la superioridad es por construcción) | son una definición, no una comprobación: se leen |
| **de criterio humano** | R125 (la etiqueta humana no la pone el sistema) | comprobarla exigiría ponerla, que es lo que prohíbe |
| **de decisión del titular** | R41 (hardware aparcado), R148 (decidir con la cifra) | la decisión no es del instrumento |
| **absorbidas por otra** | R100/R101/R102 reformulan R94/R95/R96 | la comprobación de la original las cubre |
| **históricas** | R98 (errata formal de `v4.3.1`) | su cumplimiento ya está en el árbol, fechado |

**Ninguna se ha retirado en esta ronda**, y ese es el punto: R145 no pide borrar las que no se
automatizan, pide **no fingir que gobiernan**.

## 3 · Las cinco nuevas de esta ronda, todas con comprobación

| regla | flag | ¿sabe fallar? |
| --- | --- | --- |
| **R154** · el contrato tiene tres parámetros | `--solo-contrato-tres-parametros` | **sí**, probada a la inversa en la fase 0 |
| **R155** · la meta declara su unidad | `--solo-meta-con-unidad` | **sí** |
| **R156** · un brazo truncado no es un brazo | `--solo-brazo-no-truncado` | **sí**, endurecida: exige filas numéricas |
| **R157** · el presupuesto se reparte por prioridad | `--solo-presupuesto-repartido` | **sí** |
| **R158** · una conclusión sobre instrumento roto se reabre | `--solo-conclusion-reabierta` | **sí** |

**Las cinco gobiernan** y son las que sostienen el cambio de esta ronda: sin R154 el contrato seguiría
teniendo un parámetro verificado de tres, y sin R155 el `throughput` seguiría dividiendo tareas por
segundo entre una meta en tokens por segundo.

## 4 · Dos reglas que aprendieron a mirar donde tocaba

Las dos son de esta ronda y las dos se rompieron en su primera versión:

### R155 acusaba a su propio comentario

La primera versión buscaba `META_THROUGHPUT_T_S` en **todo el texto** de `compute-capacity.py`, y el
comentario que explica el defecto nombra la constante vieja. **La regla se puso roja al documentar el
error que corregía.** Arreglo: se quitan las líneas de comentario y los fragmentos entre comillas
invertidas antes de buscar. Probado a la inversa: verde → renombrar en el código → rojo → restaurar.

> **Lección:** una regla que se pone roja cuando explicas el error te enseña a no explicarlo.

### R156 daba verde con prosa

La primera versión solo comprobaba que aparecieran ciertas palabras. **Un verde que no compara no es
una comprobación** (R1). Endurecida: exige filas con `n` y `truncadas` numéricos y que
`truncadas <= n`.

## 5 · El comando

```bash
.venv/Scripts/python.exe scripts/todas-las-reglas-v93.py
.venv/Scripts/python.exe scripts/check-rules.py --solo-contrato-tres-parametros
```
