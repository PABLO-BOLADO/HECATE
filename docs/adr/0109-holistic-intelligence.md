# ADR 0109 · R78–R81 · La inteligencia del tejido se mide en cuatro ejes

- **Estado:** aceptado, **vinculante**
- **Fecha:** 2026-11-07
- **Cumple:** R78, R79, R80, R81 · relacionado con
  [ADR 0111](0111-superiority-by-construction.md), [ADR 0104](0104-fragile-or-artifact.md)

## 1 · El defecto que corrige

La ronda 79 midió **un** eje —capacidad— y en su versión degenerada: «misma tarea, mismo umbral». Con
un umbral que vive en una ventana de 0,05 (0,600–0,625), el eje degenerado no puede distinguir una
mejora de un cambio de banco. Y **no midió nada del resto**: ni cobertura, ni coherencia, ni
versatilidad.

**Un solo eje no describe un organismo de seis células.**

## 2 · Los cuatro ejes y su criterio

| eje | métrica exacta | criterio de `manifiesta` |
| --- | --- | --- |
| **capacidad** | tareas donde el tejido resuelve (≥0,70) y el router no | `p < 0,05` en **los dos** bancos ciegos **y** el tejido gana |
| **cobertura** | `resueltas / tokens_totales × 1000` | mayor que el router |
| **coherencia** | `cómputo utilizado / cómputo disponible` | **≥ 0,5** |
| **versatilidad** | categorías con tejido ≥50 % y célula <50 % | **≥ 2** categorías |

**Dos de los cuatro no dependen del umbral del juez** (cobertura y coherencia). Esa es la propiedad
que hace que esta ronda pueda medir algo aunque el juez no haya cambiado: no le preguntan al juez si
una respuesta es buena, le preguntan al sistema cuánto de lo que tiene ha usado.

## 3 · Las decisiones de medición que no se pueden cambiar a mitad

1. **El denominador de la cobertura son los tokens de TODAS las tareas**, no los de las resueltas.
   La primera versión dividía por las resueltas y daba «el tejido gana»: premiaba fallar barato. Se
   corrigió y se publicó la corrección.
2. **El router usa `leave-one-out`.** Su ranking por categoría se calcula excluyendo la tarea que se
   mide. Sin eso, el router sabría la respuesta y el eje mediría una fuga.
3. **El tejido usa el medoide ponderado por confianza.** Es la regla más simple que no ve la
   referencia. Si una regla mejor gana, se cambia **con su medición**, no por opinión.
4. **La capacidad se mide con una muestra y se declara.** R79 pide cinco; hay una por célula. El
   recuento es una **cota superior** y va escrito en el artefacto.

## 4 · Lo que este ADR prohíbe

- **Prohibido publicar un eje sin cifra.** Si no se puede medir, el nivel es `no medida`.
- **Prohibido cambiar el denominador o el umbral después de ver el resultado.** Los cuatro criterios
  de §2 se fijan aquí, antes de la primera medición de la ronda.
- **Prohibido resumir los cuatro ejes en una sola nota.** Un resumen numérico de cuatro niveles
  distintos es una media que oculta el cuello.

## 5 · La relación con el veredicto de la ronda 79

El [ADR 0104](0104-fragile-or-artifact.md) sigue vigente **para su pregunta**: «¿el tejido acierta
más en la misma tarea con el mismo umbral?» tiene tres respuestas y la que salió fue `artefacto`.

Este ADR **no la deroga**: añade la pregunta que faltaba y su forma de medirla. Las dos cosas son
ciertas a la vez y se publican juntas.

## Verificación

| qué | cómo |
| --- | --- |
| los cuatro ejes con cifra | `examples/holistic-v80.json` |
| el nivel por eje | [`manifestacion-v80.md`](../benchmarks/manifestacion-v80.md) |
| la cobertura por cómputo total | [`cobertura-v80.md`](../benchmarks/cobertura-v80.md) |
| la coherencia con sus dos umbrales | [`coherencia-v80.md`](../benchmarks/coherencia-v80.md) |
| la versatilidad en dos dimensiones | [`versatilidad-v80.md`](../benchmarks/versatilidad-v80.md) |
| la regla se comprueba sola | `--solo-inteligencia-holistica`, `--solo-cobertura`, `--solo-coherencia`, `--solo-versatilidad` |
