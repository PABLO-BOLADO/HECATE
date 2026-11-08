# Los bancos ciegos de la ronda 82 · sellos y fechas

> **R91 (ADR 0121) exige dos bancos ciegos, disjuntos, sellados antes de medir.** Este documento
> publica **cuatro** sellos: los dos bancos con los que se midieron los cuatro ejes y los **dos bancos
> nuevos de la fase 2**, ciegos también respecto a la **generación**. Los reproduce
> `scripts/build-blind-banks-v82.py` y `scripts/build-blind-banks-phase2-v82.py`.

## 1 · Los dos pares, y en qué se diferencian

| par | ciego respecto a la **selección** | ciego respecto a la **generación** | para qué sirve |
| --- | --- | --- | --- |
| `ciego-{1,2}-v82.json` | **sí** | **no** | medir los cuatro ejes (fase 3) |
| `banco-ciego-{1,2}-v82.json` | **sí** | **sí** | medir `célula_sola_puede` sin respuestas previas (fase 2) |

**Los dos pares existen porque la ceguera de la fase 3 es parcial**, y decirlo es parte del resultado:
las 840 respuestas de `emergence-raw-v2.json` ya existían cuando se sellaron `ciego-1` y `ciego-2`
([ADR 0121 §7](../../adr/0121-blind-banks-v82.md)).

## 2 · Los bancos con los que se midieron los ejes

| banco | fuente | `sha256` | tareas | descartadas | fecha del sello |
| --- | --- | --- | ---: | ---: | --- |
| `ciego-1-v82.json` | `judge-tasks.json`, categorías de **índice par** | `a64c19bf7e6bce694f3807e32d3474a627495d62425602dde576777b3f999045` | **80** | 0 | 2026-11-01 |
| `ciego-2-v82.json` | `judge-tasks.json`, categorías de **índice impar** | `40b883d4cb853c79977b6eef595a3c2ff2ef28505709f2507eccfd3dbce7346a` | **60** | 0 | 2026-11-01 |

**Cero descartadas** en los dos, y eso hay que leerlo bien: no se descartó ninguna tarea **del banco**,
porque el descarte que pide R57 (`célula_sola_puede`) se aplica **en la medición**, no en la
construcción. Si se descartara al construir, el banco se estaría podando con el resultado delante.

## 3 · Los bancos de la fase 2, sellados antes de generar

| banco | temas | `sha256` | tareas | `respuestas_generadas` | fecha del sello |
| --- | --- | --- | ---: | --- | --- |
| `banco-ciego-1-v82.json` | oficios y vida práctica (10) | `a366b6f8e5f47991…` | **80** | **`false`** | 2026-11-08 |
| `banco-ciego-2-v82.json` | ciencia y naturaleza (10) | `d78b959a648a4845…` | **80** | **`false`** | 2026-11-08 |

**El campo `respuestas_generadas: false` es la prueba, no la declaración.** Está en el artefacto
sellado: si alguien regenera el banco después de medir, el campo cambia o el sello deja de cuadrar.
`check-rules.py --solo-bancos-ciegos` **recalcula** el `sha256` de las 160 tareas y falla si no
coincide.

**Cero temas compartidos.** El script de construcción **aborta** si hay intersección, así que un
solapamiento no puede colarse sin romper el build.

## 4 · Cómo se reparten los primeros, y por qué son disjuntos

`judge-tasks.json` tiene **140 tareas en 7 categorías**. El reparto es por **paridad de categoría**,
no por sorteo:

| banco | categorías | tareas |
| --- | --- | ---: |
| 1 | `matematicas`, `codigo`, `creatividad`, `uso_herramientas` | 80 |
| 2 | `conocimiento`, `razonamiento`, `depuracion` | 60 |

**Solapamiento de tareas: 0.** Son conjuntos disjuntos por construcción: una categoría entera va a un
banco o al otro, nunca a los dos.

## 5 · Lo que esto NO es, dicho sin adornos

**La independencia viene de la disyunción, no de un corpus distinto.** Los dos primeros bancos salen
del **mismo fichero** `judge-tasks.json`. Eso significa:

- **Sí** son dos réplicas independientes en el sentido que importa aquí: ninguna tarea del banco 2
  aparece en el banco 1, así que un acierto del banco 2 no es el mismo acierto contado dos veces.
- **No** son dos corpus de fuentes distintas. Un experimento que necesitara generalización a dominios
  nuevos no está cubierto por estos dos bancos, y quien lo lea tiene que saberlo.

Los dos de la fase 2 **sí** tienen temas disjuntos —oficios contra ciencia—, pero comparten **las ocho
plantillas** de enunciado y **el reparto de dificultad por posición**. Un sesgo de plantilla aparece en
los dos a la vez y no se cancela al replicar. Ese límite está en
[`independencia-bancos-v82.md`](independencia-bancos-v82.md) §3.

## 6 · Cómo se comprueba

```bash
.venv/Scripts/python.exe scripts/build-blind-banks-v82.py --check
.venv/Scripts/python.exe scripts/build-blind-banks-phase2-v82.py --check
.venv/Scripts/python.exe scripts/check-independencia-phase2-v82.py --check
.venv/Scripts/python.exe scripts/check-rules.py --solo-bancos-ciegos
```

Los scripts **recalculan** el `sha256` del JSON canónico (claves ordenadas, sin espacios) y **abortan**
si no coincide con el publicado. Y `--solo-bancos-ciegos` exige, además: dos bancos por par, sellos de
64 hexadecimales **distintos**, `fuente` **distinta**, `ids` **disjuntos**, `respuestas_generadas:
false` en los de la fase 2, y que los cuatro artefactos de eje citen uno de los dos primeros sellos.

## 7 · Lo que este documento no hace

- **No afirma que los bancos sean de dominios independientes.** Los dos primeros comparten fichero de
  origen; los dos segundos comparten plantillas.
- **No justifica la ceguera de la generación del primer par.** No la hay, y se dice.
- **No elige el banco después de ver la cifra.** Los dos se midieron y se publican los dos, incluido
  el que sale peor.
