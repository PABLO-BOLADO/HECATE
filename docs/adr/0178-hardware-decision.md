# ADR 0178 · El camino al hardware se decide con cifra (R141)

- **Estado**: aceptado
- **Fecha**: 2026-11-09
- **Ronda**: 90
- **Reglas**: R10, R15, R41, R56, R141

## El defecto

El hardware lleva **cuatro rondas al 0 %**: ARM64 nunca se ha compilado, el laboratorio Docker no se
ejecuta y no hay una segunda máquina física. R41 lo aparca por política con dos condiciones —
**A**: capacidad ≥ 80 % + motor 14/14 + 5 transportes + cascada · **B**: decisión del titular — y la
condición B es la que manda.

**El titular no puede ejercer B sin una cifra.** Nadie ha escrito cuánta capacidad hay hoy, cuánta es
alcanzable **sin** hardware, cuánta desbloquea el hardware exactamente, y qué ítems cambian. Sin eso,
«no comprar» y «esperar» son la misma decisión tomada por inercia.

Y hay una trampa peor: **`nodos_fisicos` vale 3,33 puntos de margen y es el segundo por margen.** Si
el tablero se ordena por margen (el defecto que cierra el ADR 0175), el hardware aparece siempre en
cabeza y siempre bloqueado, y desplaza al ítem que sí se puede mover.

## La decisión

**R141 · El camino al hardware se decide con cifra.** Un documento único,
`docs/operations/hardware-decision-v90.md`, con **cuatro tablas**:

1. **Capacidad de hoy y alcanzable sin hardware**, con la **tabla de márgenes ítem por ítem** —no una
   estimación— y separando lo **alcanzable** de lo **bloqueado** y de lo **retirado**.
2. **Qué ítems cambian exactamente con una segunda máquina**: `nodos_fisicos` (1 de 3 → 2 de 3) y
   `supervivencia_al_fallo`, y **ninguno más**. Los que **no** cambian, también con su cifra.
3. **El coste**: qué se compra, cuánto, y qué tareas dejan de perderse.
4. **La recomendación explícita** —comprar, no comprar, o esperar a qué condición— con su porqué.

**Y lo que el hardware NO arregla**, dicho con cifras: los ítems que no dependen de nodos.

## El límite, escrito aquí para no olvidarlo

**Una segunda máquina no arregla la fuente retirada, ni el instrumento sin resolución, ni el banco
que no distingue.** `nodos_fisicos` pasa de 0,333 a 0,667 → **+1,67 puntos**; `supervivencia_al_fallo`
puede mejorar algo. **El resto de los 31 puntos de margen no se toca con hardware.** Por eso comprar
antes de arreglar el instrumento es comprar dos veces.

## Lo que este ADR NO decide

**No decide comprar.** La compra es del titular (R41 condición B). Lo que este ADR exige es que la
decisión se tome **con la cifra delante**, y que la cifra no se pueda confundir con una promesa: el
documento separa lo medido de lo estimado y etiqueta lo estimado como estimado (R10/R15).

## Verificación

- `docs/operations/hardware-decision-v90.md` con las cuatro tablas.
- `check-rules.py --solo-hardware-decision`.
- **Autoprueba:** un documento con las cuatro secciones vacías pone el check en rojo.
- **Y la trampa de R10:** el hardware que no se ha medido se escribe `medido: false`. Una estimación
  de capacidad con hardware no es una medición, y no se publica como tal.
