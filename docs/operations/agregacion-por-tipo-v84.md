# Agregación por tipo · ronda 84

- **Ticket**: T9–T15 del prompt 84
- **Reglas**: R95, R96, R99, R100
- **ADR**: [`0132-verification-by-type.md`](../adr/0132-verification-by-type.md) (R100)
- **Diagnóstico**: [`diagnostico-corroboracion-v84.md`](../operations/diagnostico-corroboracion-v84.md)

## 1 · Qué se publica y por qué

R100 exige desagregar por tipo de tarea. Una cifra agregada esconde dos hallazgos que el proyecto
necesitaba ver por separado: **dónde la composición no llega** y **dónde llega y falla**.

## 2 · La tabla, con las tres cifras que importan

| categoría | tareas | **alcanza** (compone) | **acierta** | acierto cuando compone |
| --- | ---: | ---: | ---: | ---: |
| `matematicas` | 20 | **18** | **18** | **100,0 %** |
| `uso_herramientas` | 20 | 9 | 7 | 77,8 % |
| `conocimiento` | 20 | 6 | 4 | 66,7 % |
| `razonamiento` | 20 | 3 | 2 | 66,7 % |
| `codigo` | 20 | 4 | 2 | 50,0 % |
| `depuracion` | 20 | 4 | **0** | **0,0 %** |
| `creatividad` | 20 | **0** | — | **no llega** |

**Las tres columnas son distintas y confundirlas es el error que esta tabla evita:**

- **`alcanza`** = tareas de la categoría donde al menos dos células coincidieron. Es lo que el método
  puede tocar.
- **`acierta`** = de esas, cuántas quedaron resueltas.
- **`acierto cuando compone`** = la tasa condicionada.

## 3 · Los dos hallazgos que la cifra agregada escondía

### 3.1 · `creatividad` **no llega**

**Cero composiciones en 20 tareas.** No es «compone mal»: es que **no hay nada que agrupar**.
`consenso_numerico` agrupa por la última cifra, y una tarea de creatividad no tiene cifra.

**Estado: `no llega`.** Su plan es un verificador distinto, no un umbral distinto.

### 3.2 · `depuracion` **llega y falla siempre**

**4 composiciones, 0 aciertos.** Aquí sí se corrobora el error, y es el único sitio donde ocurre de
forma sistemática.

**Estado: `llega y falla`.** Su plan es el mismo que el de `creatividad` —falta un verificador de
código— y su medición es distinta: aquí hay 4 casos que auditar.

## 4 · La verificación del juez, por vía

| vía | tareas | fracción | ¿verifica el hecho? |
| --- | ---: | ---: | --- |
| `exacta` | 51 | 36,4 % | **sí** |
| `contencion` | 89 | 63,6 % | **sí** |
| `coseno` | **0** | 0,0 % | no (fallback declarado) |
| `sin_referencia` | **0** | 0,0 % | no |

**El juez verifica el 100 % de las 140 tareas.** R96 exige ≥30 %: se cumple con margen. **El juez no
es el cuello de esta ronda**, y la tabla lo demuestra por vía y no sólo en total.

## 5 · Lo que se adopta

**Nada nuevo en el juez.** R97 lo prohíbe antes de cerrar el diagnóstico, y el diagnóstico dice que el
cuello es que **la composición no llega a las tareas difíciles**.

**Lo que sí se adopta es la desagregación** como obligación de publicación (R100): a partir de esta
ronda, ninguna cifra de composición se publica sin las tres columnas.

## 6 · Lo que no se puede afirmar

- **No se puede decir «la composición acierta el 75 %»** sin decir que **ese 75 % se calcula sobre el
  38,4 % de las tareas fáciles**, que es donde se dispara.
- **No se puede decir «`depuracion` no mejora»** cuando lo que ocurre es que **acierta 0 de 4**.
  Son dos frases distintas y la segunda es la verdadera.
- **No se puede decir «`creatividad` no mejora»** cuando **no hay una sola composición**.

**Tres estados, no dos: `no llega`, `llega y falla`, `llega y acierta`.**
