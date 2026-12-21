# ADR 0119 · R89 · El artefacto va en la ruta pedida o se declara consolidación

- **Estado:** aceptado, **vinculante**
- **Fecha:** 2026-11-07
- **Cumple:** R89 · refuerza R51 · relacionado con [ADR 0070](0070-close-every-ticket.md)

## 1 · El hueco

La ronda 81 cerró con **64 tickets `cerrado` y 0 prohibidos**. Y **23 documentos que el prompt
nombraba por ruta no existían**: los consolidé en cuatro ficheros.

`check-rules.py --solo-cierre` pasó, porque **solo comprueba que el fichero del campo `artefacto`
exista**. Y el campo `artefacto` lo rellené yo con la ruta del consolidado. Resultado: **el check
validó su propia sustitución.**

> **Un control que verifica el campo que el propio autor rellena no verifica nada.** Es la misma
> forma del fallo del denominador: el criterio se eligió junto con la respuesta.

## 2 · La decisión

1. **Cada ticket apunta a la ruta exacta que su enunciado pide.** Si el ticket dice «crear
   `docs/benchmarks/cableado-state-sync-v81.md`», ese es el artefacto. No un consolidado.
2. **La ruta pedida vive en el registro de cierre**, en un campo `ruta_pedida` separado de
   `artefacto`: el primero lo fija el enunciado, el segundo lo escribe el trabajo. Si difieren, hay
   que declararlo.
3. **Consolidar es posible, y exige un ADR** que (a) liste los tickets afectados, (b) explique por qué
   la consolidación es técnica y no de brevedad, y (c) **verifique que el contenido consolidado cubre
   todo lo que los tickets pedían**.

## 3 · Cómo se comprueba de verdad

`check-rules.py --solo-ruta-artefacto` recorre el registro y, por cada ticket `cerrado`:

1. comprueba que `ruta_pedida` existe en el árbol;
2. si `artefacto != ruta_pedida`, exige que el ticket declare `consolidado_en` y que ese ADR exista y
   **nombre el ticket**.

Lo que esto impide es el atajo actual: poner en `artefacto` la ruta que sí existe y dejar
`ruta_pedida` sin declarar.

## 4 · La política de esta ronda: crear, no consolidar

**Los 23 documentos se crean.** La consolidación queda como excepción declarada, no como norma, por
dos razones:

- **Un documento por ticket se puede auditar**: quien lee el ticket 12 encuentra su cifra sin buscar.
- **La consolidación esconde omisiones**: en cuatro ficheros es fácil que falte una medición y nadie
  lo note; en veintitrés ficheros, la que falta se ve.

Si alguno no se puede crear porque su contenido depende de una medición que no se hizo, se cierra
`falsado` o `propuesta_con_ADR` — **no se consolida**.

## 5 · Lo que se prohíbe

- **«Consolidado en otro fichero» como estado.** No es uno de los tres de R51, y R51 no admite un
  cuarto.
- **Rellenar `artefacto` con una ruta que existe pero no es la pedida** sin declararlo.
- **Un ADR de consolidación sin la verificación de contenido.** Un ADR que solo dice «se consolidó»
  es una nota, no una verificación.

## 6 · Lo que este ADR no arregla

No arregla el contenido: solo impide que un ticket cuente como cerrado con un artefacto que no es el
suyo. **Que el documento exista y diga la verdad sigue siendo responsabilidad del ticket**, y eso se
comprueba con su medición, no con un `ls`.
