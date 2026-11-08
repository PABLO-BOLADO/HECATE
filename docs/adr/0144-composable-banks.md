# ADR 0144 · Un banco solo es componible si ninguna célula sola lo resuelve

- **Estado**: aceptado
- **Fecha**: 2026-11-09
- **Ronda**: 87
- **Reglas**: R116, R72, R91

## Contexto

La ronda 86 falsó la composición por pasos con una tabla: 0 de 6 métodos batieron a la selección en
las cinco categorías de valor único. El veredicto se publicó como `artefacto`. Pero el banco con el
que se midió tenía **todas las tareas resolubles por una célula sola**, y en un banco así la
composición no puede ganar: si la pieza que falta no existe, no hay nada que componer.

El fallo no era del método. Era del banco. Y este ADR existe para que no se pueda repetir sin
decirlo.

## Opciones consideradas

| opción | motivo del descarte |
| --- | --- |
| **A** · repetir la composición sobre el banco de la ronda 86 | el banco no puede distinguir: toda tarea es de una pieza |
| **B** · componer sobre cualquier banco nuevo «grande» | tamaño no es composibilidad; mediría lo mismo con más tareas |
| **C** · exigir composibilidad **demostrada** antes de sellar | **elegida** |

## La decisión

Un banco es **componible** si y solo si, para al menos 8 de cada 10 tareas, **ninguna pieza sola
produce la referencia**. La condición se comprueba con un auditor que se ejecuta **antes** del sello:

```
para cada tarea:
    si existe una pieza p tal que resolver(p) == referencia:
        la tarea NO es componible
    si el número de tareas no componibles > 20 %:
        el banco NO es componible y no se sella
```

Tres consecuencias que se aceptan explícitamente:

1. **Una tarea que una célula resuelve entera sale del banco.** No se marca, no se pondera: sale. Un
   banco con tareas fáciles y tareas difíciles mide un promedio de dos cosas distintas.
2. **El auditor corre antes del sello, no después.** Si se ejecuta después, ya se midió y la
   condición de R72 está rota aunque el número salga bien.
3. **La composibilidad se declara por tarea en el artefacto**, no como una media del banco. Un banco
   «80 % componible» no dice cuáles 8.

## Consecuencias

- `scripts/check-banco-componible.py` es la comprobación mecánica; es el paso 94 del gate.
- El banco de matemáticas y el de razonamiento de esta ronda llevan `componible: true` con el
  recuento de tareas auditadas, o no se sellan.
- La ronda 86 no se reescribe: su veredicto `artefacto` **era correcto para su banco**. Lo que se
  corrige es la conclusión que se extrajo sobre el método.
