# Los dos primeros bancos ciegos del proyecto

- **Fecha:** 2026-11-06
- **Regla:** R72 · [ADR 0102](../adr/0102-blind-construction.md) · T17, T19, T20
- **Protocolo:** [`docs/architecture/construccion-ciega.md`](../architecture/construccion-ciega.md)
- **Reproducir:** `python scripts/build-blind-bank.py --fuente examples/blind/temas-a.json --salida examples/banco-ciego-1-v79.json --fecha 2026-11-06`
- **Comprobar:** `python scripts/check-rules.py --solo-ciego`

## 1 · Las dos fechas, que es lo único que hace que el sello signifique algo

| hito | marca | fichero |
| --- | --- | --- |
| `fecha_sello` origen A | **2026-11-06 15:23:07** | `examples/blind/temas-a.json` |
| `fecha_sello` origen B | **2026-11-06 15:23:07** | `examples/blind/temas-b.json` |
| `fecha_sello` banco 1 | **2026-11-06 15:59:58** | `examples/banco-ciego-1-v79.json` |
| `fecha_sello` banco 2 | **2026-11-06 15:59:58** | `examples/banco-ciego-2-v79.json` |
| `fecha_medicion` | **2026-11-06 16:02:46** | `examples/emergence-blind-1-v79.json` |

**El sello precede a la medición en 2 min 48 s.** Es poco margen, y se declara: el hueco real está
entre las 15:23 (fuentes cerradas) y las 16:02 (primera inferencia), no entre el fichero del banco y
la medición.

### Lo que este registro NO demuestra, y hay que decirlo

El sello por `sha256` prueba que **el contenido del banco no cambió después de medir**. No prueba
que este documento se publicara antes de medir: se está escribiendo con la medición ya en marcha.
R72 pedía publicar el banco **antes** de medir, y esta ronda cumple la parte verificable —el hash y
su hora— pero no la parte documental.

**Corrección para la ronda 80:** el documento de registro se escribe y se commitea **antes** de
lanzar la primera inferencia, no después. La diferencia es auditable: `git log` del documento tendría
que ser anterior al `mtime` del volcado de medición. Aquí no lo es, y prefiero escribirlo a dejar que
alguien lo descubra comparando fechas.

## 2 · Los dos bancos

| banco | fuente | tareas | orígenes | usos por origen | `sha256` |
| --- | --- | ---: | ---: | ---: | --- |
| `banco-ciego-1-v79.json` | `examples/blind/temas-a.json` | **98** | 49 | 4 | `69c880a43eee88ab125f32681b3e6b8f72760e2a55047116f5e61eaf89fc61a3` |
| `banco-ciego-2-v79.json` | `examples/blind/temas-b.json` | **98** | 49 | 4 | `32330d9a91bc811976fc3401ac8aa43471f601745f6049bddc5607667bf422c6` |

**98 tareas por banco**, no 80. T18 pedía `N ≥ 80` para potencia 0,80; con 98 la potencia sube a
**0,901** con `r = 0,08` y **0,991** con `r = 0,1148`. Ver
[`banco-v79-potencia.md`](banco-v79-potencia.md).

Los 98 salen de 49 tareas de origen × 2 mitades. **Cada tarea de origen aparece 4 veces**, lo que el
constructor verifica y el test `test_el_banco_tiene_la_estructura_declarada` vuelve a comprobar.

## 3 · El emparejamiento, que es lo que hace ciega la construcción

```text
categorias = las 7 del proyecto, en orden alfabetico
saltos     = (1, 2)          # un salto por mitad

para mitad h en 0..1:
    para indice i en 0..6:
        A = categorias[i]
        B = categorias[(i + saltos[h]) mod 7]
        para t en 0..6:
            paso 1 = tarea t de A
            paso 2 = tarea (t + h + i) mod 7 de B
```

**Propiedades, todas comprobables sin medir nada:**

- **Categorías distintas.** El salto (1 y 2) nunca es múltiplo de 7, así que ningún par enfrenta dos
  tareas de la misma categoría. Un par de la misma categoría no exige componer a nadie.
- **Sin sesgo de categoría.** El ciclo recorre las 7 categorías una vez como primer paso y una vez
  como segundo.
- **Uso uniforme.** Cada tarea de origen aparece exactamente 4 veces.
- **Ciego.** La regla no consulta puntuaciones, ni el perfil de expertos, ni qué célula gana cada
  categoría. Es aritmética sobre índices.

### El primer diseño estaba mal

La primera versión usaba un **desplazamiento global** sobre el fichero de 49 tareas. Se rechazó al
ejecutarla: `python scripts/build-blind-bank.py` abortó con

```text
x el par (b-c01, b-c02) repite categoria
```

**Cualquier desplazamiento global deja algún índice dentro de su propio bloque de siete.** No era un
caso límite: era el comportamiento por defecto de la regla. Se sustituyó por el ciclo por categorías.

## 4 · El hallazgo incómodo: las fuentes no eran neutrales

`build-blind-bank.py` aborta si un prompt de la fuente coincide con uno de `judge-tasks.json`. Lo
hizo:

```text
x la tarea a-x02 coincide con una de judge-tasks.json
```

Se midió el problema en tres niveles en vez de reparar solo lo que aparecía:

| fuente | coincidencias **literales** | instancias con la **misma tupla de enteros** |
| --- | ---: | ---: |
| A · vida cotidiana | **4** de 49 | **6** de 49 (12,2 %) |
| B · tecnología y deporte | 0 de 49 | **1** de 49 (2,0 %) |

Un ítem que repite los enteros de otro no es una forma paralela: es **el mismo ítem con otra
redacción**. Se sustituyeron las 7 tareas afectadas **antes de sellar y antes de medir**, con
registro inmutable `antes → después` dentro de cada fuente (`scripts/repair-blind-source.py`).

### Y un segundo nivel de contaminación que no se repara

Comparando **esqueletos** (las primeras cinco palabras, con los dígitos colapsados) en vez de texto
exacto:

| fuente | tareas sobre un esqueleto que ya existe en `judge-tasks.json` |
| --- | ---: |
| A | **24 de 49 (49,0 %)** |
| B | **19 de 49 (38,8 %)** |

**La reutilización de plantilla no se puede reparar sin reescribir las fuentes enteras**, y se
publica tal cual. Lo que sí se puede decir, y es lo que importa para la tesis:

| categoría | plantilla compartida en A | plantilla compartida en B |
| --- | ---: | ---: |
| `codigo` | 2 | **0** |
| `conocimiento` | 2 | **0** |
| `depuracion` | **0** | **0** |
| `creatividad` | 3 | 2 |
| `matematicas` | 4 | 4 |
| `razonamiento` | **7** | **7** |
| `uso_herramientas` | 6 | 6 |

La reutilización se concentra en las **categorías aritméticas**, que están atadas a plantilla por
naturaleza: «Continúa la secuencia» es el único enunciado posible para pedir una secuencia. En las
tres categorías que de verdad distinguen especialistas —`codigo`, `conocimiento`, `depuracion`— la
fuente **B no reutiliza ninguna plantilla**.

**Consecuencia para la lectura del veredicto:** si el efecto aparece en los dos bancos, la parte que
viene de `razonamiento` y `uso_herramientas` arrastra la plantilla vieja y hay que decirlo. Si no
aparece en ninguno, la reutilización no puede ser la causa —una plantilla compartida habría
*ayudado* a reproducir el efecto, no a impedirlo.

## 5 · lo que impide que los dos bancos sean el mismo experimento

| comprobación | resultado |
| --- | --- |
| ¿comparten tareas de origen? | **no**: 49 y 49, intersección vacía |
| ¿comparten dominio? | **no**: vida cotidiana frente a tecnología y deporte |
| ¿comparten plantilla en `codigo`? | **no**: A reutiliza 2, B ninguna |
| ¿comparten algún par? | **no** |

`test_los_dos_bancos_no_comparten_origenes` lo fija: dos bancos que comparten fuente no replican,
vuelven a medir lo mismo. Es el error exacto de la ronda 78, donde el «banco independiente» de 49
era otro corte del mismo pool.

## 6 · Cómo se comprueba todo esto sin creerse nada

| qué | comando |
| --- | --- |
| el hash cuadra con el contenido | `python scripts/check-rules.py --solo-ciego` |
| los sellos son reproducibles | `python -m pytest tests/python/test_bancos_ciegos.py -q` |
| la independencia, medida | `python scripts/analyze-blind-independence.py` |
| las reparaciones están aplicadas | `python scripts/repair-blind-source.py` (idempotente) |

El constructor valida al escribir que cada origen se usa el mismo número de veces y que ningún par
repite categoría; el test lo vuelve a validar leyendo el fichero. **Un banco que se puede
reconstruir y comparar por hash no se puede ajustar después de ver el resultado.**
