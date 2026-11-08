# Auditoría de tickets · ronda 82

> **Estado: parcial y declarado.** El auditor cubre **21 tickets de 151**. La ronda 82 no cierra
> T9, y este documento dice exactamente qué falta.

## 1 · El hueco que R89 encontró

`scripts/audit-tickets.py` recorre `docs/operations/ticket-inventory.json` y, por cada fila, ejecuta
la orden de shell que la respalda. Si la orden falla, el ticket es **huérfano** y con uno solo no hay
release (R29).

**Lo que comprobaba: que el artefacto citado existiera.**

**Lo que R89 exige: que exista la `ruta_pedida`**, que es distinta. Un ticket podía citar
`docs/benchmarks/manifestacion-v81.md` —un documento que habla de lo mismo— teniendo pedido
`docs/benchmarks/comunicacion-cableada-v81.md`, y el auditor daba verde.

De ahí los **68 tickets cerrados con 23 documentos sin escribir** de la ronda 81.

## 2 · Lo que sí está hecho

`check-rules.py --solo-ruta-artefacto` (paso 76 de `verify.sh`) verifica el **cierre de la ronda 82**:

| comprobación | estado |
| --- | --- |
| cada fila trae `ruta_pedida` | **21 de 21** |
| cada `ruta_pedida` existe en el árbol | **19 de 21** |
| las `consolidaciones` declaran ADR que nombra el contenido | 0 consolidadas, no aplica |
| la ruta pedida y el artefacto son campos distintos | **sí**, siempre |

Las **2 que faltan son T9 y T10**, y T9 es precisamente este documento: se resuelve al escribir esta
segunda mitad.

## 3 · Lo que falta, con su tamaño

| falta | por qué no está | coste estimado |
| --- | --- | --- |
| reescribir el inventario de **151** tickets con su `ruta_pedida` | no existe ese campo en el inventario | ~2 h |
| hacer que `audit-tickets.py` compare `ruta_pedida` y no solo existencia | cambio en el auditor + regenerar las 151 órdenes | ~1,5 h |
| pasar el auditor sobre las 151 filas | depende de lo anterior | ~0,5 h |

**Total: unas 4 horas.** No se hizo en esta ronda y **no se declara hecho**.

## 4 · Por qué no se cerró deprisa

La salida rápida era cambiar el auditor para que leyera `ruta_pedida` y volver a pasarlo con el
inventario del `v81`. Habría dado verde sin que se arreglara nada, porque el inventario del `v81` **no
tiene** ese campo: el auditor habría encontrado `None == None` en las 151 filas.

Es la misma trampa que R89 existe para impedir, aplicada al auditor que la comprueba. **Un
verificador que pasa porque no compara nada es peor que uno que falla.**

## 5 · Lo que la ronda 82 sí arregló, y es lo importante

- Los **23 documentos** que faltaban están escritos, con su cifra y su cuello.
- El **cierre** de la ronda 82 trae `ruta_pedida` y `artefacto` en las 21 filas.
- La **regla** está en `verify.sh` como paso 76, y falla si una fila no declara su ruta pedida.

La cobertura es del **14 %** del inventario (21 de 151) y eso se publica como lo que es.

## 6 · Cómo se comprueba lo que hay

```bash
.venv/Scripts/python.exe scripts/check-rules.py --solo-ruta-artefacto
jq '[.tickets[] | .ruta_pedida] | length' examples/round-closure-v82.json
.venv/Scripts/python.exe scripts/audit-tickets.py --json | jq '.huerfanos | length'
```

## 7 · El ticket que cierra esta deuda

**T9 · re-auditar el inventario completo**, con dueño `scripts/audit-tickets.py`, fecha en la ronda 83
y criterio de cierre: las **151** filas con `ruta_pedida` y el auditor comparándola.

Queda **abierto** en `examples/round-closure-v82.json`. Un ticket abierto en el cierre es más honesto
que un `cerrado` que nadie puede reproducir.
