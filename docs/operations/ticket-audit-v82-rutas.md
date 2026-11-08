# T9 · `ruta_pedida` en el inventario de 151 tickets

> **Qué cierra este documento.** El [ADR 0119](../../adr/0119-artifact-path.md) (R89) exige dos
> campos por ticket: **la ruta que se pidió** y **lo que hay**. El inventario solo tenía el
> `verificador`, que es una orden de shell. Este es el estado real tras añadirla.

## 1 · El recuento

| | filas |
| --- | ---: |
| total del inventario | **151** |
| con `ruta_pedida` extraída | **143** |
| evidencia es un commit o una etiqueta | **7** |
| sin ruta extraíble | **1** |
| con ruta que **no existe** en el árbol | **0** |

**Las 7 filas cuya evidencia es un commit o una etiqueta no tienen ruta
porque no la tienen**: el ticket se verificó con `git cat-file -e SHA` o
`git rev-parse --verify refs/tags/V`. Inventarles un fichero sería peor que declarar que su
evidencia es otra cosa.

## 2 · De dónde sale la ruta

Del propio `verificador`, con **seis patrones** y **nunca a mano**:

```text
test -e RUTA             -> RUTA
grep -q "PATRON" RUTA    -> RUTA
bash scripts/X.sh        -> scripts/X.sh
ls docs/adr/0049-*.md    -> el único fichero que casa con el glob
git grep -l P -- RUTA    -> RUTA (el ámbito declarado)
git cat-file -e SHA      -> sin ruta: la evidencia es un commit
```

Si un verificador no encaja, la fila queda con `ruta_pedida` vacía y **se cuenta aparte**. Rellenarla a mano para que el total cuadre sería la cifra inventada que R11 prohíbe.

## 3 · Las filas sin ruta extraíble

| ticket | verificador |
| --- | --- |
| `P68-29` | `git grep -q 'fn metrica_21' -- crates/core/hecate-node/tests/four_metrics.rs` |

## 5 · Lo que esto sí y no cierra

- **Sí**: cada fila con `ruta_pedida` la tiene **derivada** y no escrita a mano, y el auditor
  puede compararla con el artefacto.
- **No**: el verificador del inventario **sigue ejecutando la orden de shell**, no comparando
  `ruta_pedida` con `artefacto`. Añadir ese campo era la mitad del trabajo; la otra mitad es
  cambiar el auditor. Esta ronda añade el campo; el auditor que lo compara es la ronda siguiente.

## 6 · Cómo se comprueba

```bash
.venv/Scripts/python.exe scripts/add-ruta-pedida-v82.py --check
.venv/Scripts/python.exe scripts/audit-tickets.py
```
