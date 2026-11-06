# ADR 0086 · Especializado vs multipotencial: la matriz de cuatro configuraciones

- **Estado:** aceptado, **vinculante**.
- **Fecha:** 2026-11-06
- **Cumple:** R64 del prompt 77.
- **Verificación:** `python scripts/check-rules.py --solo-matriz`.

## 1 · La pregunta, que es la pregunta de superinteligencia del proyecto

En la naturaleza el tejido funciona porque **las células se diferencian**: neurona, célula muscular,
glóbulo rojo, célula madre, linfocito de memoria. Cada una hace lo suyo y el tejido es más que la
suma.

Trasladado a HECATE, la pregunta es: **¿conviene que los nodos sean especializados (una cosa
excelente, pobres en el resto), multipotenciales (muchas cosas aceptables, ninguna excelente), o un
híbrido que decida por tarea?**

**Y hay una cuarta configuración que es la que hace que la pregunta sea científica: todos de
reserva** —nadie se activa hasta que los demás fallan—. Si esa gana, algo está mal en la asignación
de roles, porque es la configuración que **no tiene tejido activo**.

## 2 · Las cuatro configuraciones

| # | configuración | qué hace | por qué está |
| --- | --- | --- | --- |
| **A** | **Todo Specialist fijo** | cada tarea va solo a la célula especialista de su dimensión; nadie hace lo que no es su nicho | es la política intuitiva: «cada uno a lo suyo» |
| **B** | **Todo Multipotential** | cada tarea va a la célula multipotencial de mejor score medio | es la política del modelo único grande |
| **C** | **Híbrido dinámico** | el tejido decide qué rol activar por tarea, componiendo | es lo que HECATE afirma ser |
| **D** | **Todo Reserve** | todos los roles son de reserva; solo se activan cuando los demás fallan | **control negativo**: sin tejido activo no puede haber emergencia |

**D no es una configuración a la que aspirar.** Es el control que demuestra que el instrumento
distingue «hay tejido» de «no hay tejido». Si D gana o empata, el problema es de roles declarados,
no del tejido.

## 3 · Las cuatro dimensiones, y por qué esas

| dimensión | qué mide | cómo |
| --- | --- | --- |
| **score** | calidad media de la respuesta | `EmbeddingJudge` contra la referencia |
| **cobertura** | cuántas tareas resuelve con `score ≥ 0,60` | recuento sobre el banco compuesto |
| **redundancia** | cuántas tareas sobreviven si cae una célula | retirar una célula y volver a medir |
| **fiabilidad a fallo** | fracción de tareas servidas con una célula caída | failover + reserva activa |

Se miden **las cuatro** y no solo la media porque la media **oculta el caso que importa**: una
política puede empatar en media y resolver cero tareas que otra no resuelve. La ronda 76 ya lo
demostró: el híbrido gana por dimensión con 0,4673 frente a 0,4236 y 0,0000, y aun así hay tareas
donde empata.

## 4 · El criterio

> **El híbrido dinámico (C) debe ganar a A y a B en ≥ 2 de 3 dimensiones con `p < 0,05`.**

Las tres dimensiones del criterio son **score**, **cobertura** y **fiabilidad a fallo**; la
redundancia se publica como diagnóstico. **Si C no gana, la emergencia no existe y el tejido es un
router con etiqueta** — y se publica como tal, no se busca otra dimensión donde sí gane.

**Prohibido** cambiar la lista de dimensiones después de ver los resultados. Las tres se declaran
aquí, antes de medir.

## 5 · La decisión que este ADR obliga a tomar

Con la matriz completa se declara, por escrito y con la cifra delante:

1. **Qué configuración es la mejor para el proyecto** (con la dimensión en que gana).
2. **Qué rol se asigna a cada célula del pool actual**, célula por célula.
3. **Qué rol se asigna a las células futuras**, como criterio, no como caso.

Y la declaración de roles se basa en los **perfiles medidos con `EmbeddingJudge`**, no en la
intuición sobre qué modelo es bueno en qué. La ronda 75 ya costó una falsación por asignar roles a
ojo.

## 6 · Verificación

`python scripts/check-rules.py --solo-matriz` falla si
`docs/architecture/specialized-vs-multipotential-final.md` no contiene **las cuatro
configuraciones** y **las cuatro dimensiones**, o si no declara el ganador por dimensión.

`--solo-roles` sigue exigiendo que el híbrido esté medido y que el ganador por dimensión esté
declarado. Los dos checks son complementarios: uno mira la matriz completa, el otro mira que el
híbrido no sea una suposición.
