# ADR 0196 · El contador de tablas cuenta tablas, no el estilo del separador (R141, R147)

- **Fecha:** 2026-11-12
- **Estado:** Aceptado
- **Ronda:** 92 (fase 1, corrección entre fases)
- **Reglas:** R141, R147, R1, R145, R123
- **Relacionado:** [0178](0178-hardware-decision.md) (R141), [0187](0187-curve-and-ceiling.md) (R147),
  [0186](0186-rules-must-govern.md) (una regla que no gobierna se ejecuta o se retira),
  [0149](0149-formula-respects-control.md) (un campo que se publica y no se lee)

## El defecto, medido dos veces en esta ronda

**R141** exige que `docs/operations/hardware-decision-v90.md` tenga **cuatro tablas**. **R147** exige
que `techo-v91.md` publique el techo como **tabla de márgenes**, no como prosa. Los dos contaban así:

```python
tablas = sum(1 for linea in doc.splitlines() if linea.startswith("|---"))
```

Eso reconoce **una sola forma** de separador: `|---| ---: |` — la que **no** es estándar. La forma
estándar de markdown es `| --- | ---: |`, **con espacios**, y es a la que **cualquier formateador de
tablas normaliza**.

**Resultado medido, dos veces, con el mismo efecto:**

| cuándo | qué pasó | qué dijo la puerta |
| --- | --- | --- |
| al abrir la ronda (fase 0, T1) | 4 documentos de la ronda 91 con **11 separadores** normalizados y **cero líneas de contenido** | `0 tablas, R141 pide cuatro` · `0 tablas: el techo se publica como tabla de margenes` |
| al empujar la fase 1 | 3 documentos de esta ronda, idem | **el push murió**: `failed to push some refs` |

En los dos casos el diff era **solo de estilo**: 0 líneas de contenido quitadas o puestas, verificado
con regex sobre `git diff`. Los documentos eran **correctos** y la regla decía que no.

## Por qué esto no es un umbral que se mueve

**El umbral sigue siendo cuatro tablas.** Lo que cambia es **qué se cuenta**. Antes se contaba «cuántas
veces aparece una forma concreta de escribir el separador»; ahora se cuenta «cuántas tablas hay».

La distinción importa porque el defecto iba **en la dirección que no se nota**: un documento correcto
en markdown estándar se ponía en rojo, y el arreglo fácil —reescribir los documentos a la forma no
estándar— habría dejado el repositorio con markdown que ningún formateador respeta. Se arregla el
instrumento, no el objeto medido.

## La decisión

> **Un separador de tabla es una línea cuyos únicos caracteres no blancos son `|`, `-` y `:`, con al
> menos un `-` y al menos un `|`.** Acepta las dos formas y **sigue rechazando** prosa, encabezados,
> reglas horizontales, listas y cercas de código.

```python
def _es_separador_de_tabla(linea: str) -> bool:
    limpia = linea.strip()
    if "|" not in limpia or "-" not in limpia:
        return False
    return all(caracter in "|-: " for caracter in limpia)
```

Una sola función, usada por los dos contadores. Dos implementaciones del mismo criterio divergen a la
primera corrección — la lección que el generador de bancos ya pagó en la ronda 88.

## La autoprueba, y por qué se hace con la función sola (R1)

`c:\tmp\autoprueba-separador.py` ejercita la función **directamente**, sin tocar documentos:

| acepta (6) | rechaza (7) |
| --- | --- |
| `\|---\| ---: \| ---: \|` | una fila de datos con contenido |
| `\| --- \| ---: \| ---: \|` | un encabezado |
| `\|:---\|---:\|` | `---` (regla horizontal, sin barra) |
| `\|---\|---\|` | `- una lista` |
| `\| --- \|` (con sangría) | prosa con un `\|` dentro |
| `\|:-:\|` | línea vacía · cerca de código |

Y dos controles de documento entero: **una tabla estándar cuenta 1** y **un documento sin tablas cuenta
0** — el segundo existe para que el arreglo no sea un colador que acepta todo.

**Y el rojo verdadero, no el falso:** quitando dos tablas de `hardware-decision-v90.md` la regla dice
**`3 tablas, R141 pide cuatro`** y se pone roja; restaurado el fichero, verde. Un contador que solo se ha
visto en verde no se sabe si funciona.

## Consecuencias

- `scripts/check-rules.py`: `_es_separador_de_tabla` y `_tablas`; R141 y R147 los usan. **Ningún otro
  sitio del árbol usaba el patrón viejo** (verificado con `grep -rn 'startswith("|---")'`).
- Los documentos de la fase 0 y de la fase 1 que describen el defecto **no se reescriben**: se les añade
  una línea de actualización que apunta a este ADR, porque son el registro de qué se creía entonces.
- **El formateador externo deja de poder tumbar el push.** No se arregla el formateador —no es nuestro
  y su comportamiento es el correcto— se arregla la puerta para que mida lo que dice medir.

## Condición de reapertura

Se reabre si el criterio acepta algo que no es una tabla. El caso dudoso conocido es una línea de prosa
compuesta **solo** de barras, guiones y dos puntos (`| - | - |`), que markdown sí interpreta como
separador: si aparece en un documento como texto, el contador la cuenta. Se acepta el riesgo porque
esa línea **es** un separador para cualquier parser de markdown, y el repositorio no tiene ninguna.

## Verificación

```bash
.venv/Scripts/python.exe /c/tmp/autoprueba-separador.py      # 6 / 7 / 1 / 0
.venv/Scripts/python.exe scripts/check-rules.py --solo-hardware-decision
.venv/Scripts/python.exe scripts/check-rules.py --solo-techo-recalculado
grep -rn 'startswith("|---")' scripts/ python/ tests/        # solo el docstring que lo documenta
```
