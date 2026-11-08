# ADR 0154 · Un concepto, una cifra

- **Estado**: aceptado
- **Fecha**: 2026-11-08
- **Ronda**: 88
- **Reglas**: R123, R89, R113

## Contexto

Hoy conviven, en el árbol, **dos artefactos vivos para el mismo eje de cobertura**:

| artefacto | definición del numerador | `estado` | `superado_por` |
| --- | --- | ---: | --- |
| `eje-cobertura-v86.json` | `sintesis_por_tipo` | **0,441031** | `null` |
| `eje-cobertura-coste-v87.json` | `seleccion` | **0,410737** | `null` |

Diferencia: `0,030294` de estado = **0,1212 puntos** de capacidad.

**La fórmula lee el favorable.** `ARTEFACTOS_DE_EJE` apunta a `v86` desde la ronda 87, con un
comentario que explica por qué (R113 recableó el numerador a `sintesis_por_tipo`). El comentario es
correcto. El problema es que la razón por la que `v86` es el bueno **solo está en un comentario de
código**, y el otro artefacto sigue publicado, sin marca, con la misma pinta de vigente.

`verify.sh` persigue esta misma contradicción en cualquier otro sitio: el paso 16 existe para que dos
documentos no den dos cifras del mismo concepto. La fórmula de capacidad tenía la excepción.

## Opciones consideradas

| opción | motivo del descarte |
| --- | --- |
| **A** · borrar el artefacto que no se usa | es la fuente de una cifra **publicada** en `v4.3.5`; borrarlo deja el release sin procedencia |
| **B** · recablear la fórmula al artefacto nuevo | deshace R113 en silencio: la cifra **subiría** por haber empeorado la medición, que es el error de la ronda 82 |
| **C** · dejar los dos y confiar en el comentario de código | es lo que hay hoy, y el comentario no lo lee ninguna puerta |
| **D** · **marcar el superado con `superado_por` y publicar las dos cifras** | **elegida** |

## La decisión

Tres condiciones, y las tres se comprueban mecánicamente:

1. **Cada magnitud que entra en la capacidad tiene una definición y un artefacto.** El artefacto
   vigente lo declara en `ARTEFACTOS_DE_EJE` y su `estado` es el que suma.
2. **El artefacto superado se marca `superado_por: "<ruta del nuevo>"` y deja de leerse.** No se
   borra —un artefacto fechado es la prueba de lo que se midió ese día— pero **tampoco puede
   quedarse sin marca**: un fichero con `estado` y sin `superado_por` se lee como vigente, y eso es
   lo que hace daño.
3. **`compute-capacity.py --json` publica, por eje, `{artefacto, definicion, superados[]}`.** Quien
   lea el JSON ve cuál manda y cuáles quedaron atrás, sin abrir el código.

### La diferencia se publica, aunque no convenga

R123 §2 no dice «elige la buena y calla». Dice que si una regla anterior cambió el numerador, la
cifra vieja **se publica** con su diferencia. Son **0,121 puntos** y van al documento
([`cobertura-dos-definiciones-v88.md`](../benchmarks/cobertura-dos-definiciones-v88.md)) con las dos
columnas.

**Lo que NO se hace:** cambiar la definición **para que la cifra suba**. Recablear a `seleccion`
daría 0,4107 y bajaría la capacidad 0,12 puntos; recablear a `sintesis` da 0,4410. Ninguna de las dos
se elige por el resultado: se elige por **qué mide el eje**, y el eje mide lo que el sistema hace hoy
en el camino de la petición, que tras R113 es `sintesis_por_tipo`.

## Consecuencias

- `check-rules.py --solo-concepto-unico` (paso 101) falla si dos artefactos del mismo eje tienen
  `estado` distinto y **ninguno** declara `superado_por`. Las dos ramas: si uno lo declara, pasa; si
  ninguno, rojo.
- El artefacto `v86` gana `superado_por` **solo cuando exista un v88 medido**. Marcarlo hoy como
  superado por un fichero que no existe sería una afirmación sin artefacto.
- Mientras no haya medición nueva, `v87` (selección) es el que declara `superado_por: v86`, porque
  R113 decidió que el numerador bueno es el de síntesis. Es la dirección que ya aplica la fórmula.

## Lo que este ADR no resuelve

La definición de cobertura **sigue siendo discutible** —`min(1, tareas_por_1000_tokens_tejido /
del_router)` mezcla dos magnitudes— pero eso es un problema de la fórmula, no de tener dos cifras.
Un concepto con una cifra mala es un cuello con nombre; un concepto con dos cifras es un instrumento
que elige.
