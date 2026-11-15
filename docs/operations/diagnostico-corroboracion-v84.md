# Diagnóstico de la corroboración · ronda 84

- **Ticket**: T8 del prompt 84
- **Reglas**: R75, R92, R93, R97, R99, R101
- **ADR que fija la definición vigente**: [`0125-coherence-vs-random.md`](../adr/0125-coherence-vs-random.md) (R93)
- **Sustituye a la lectura de**: [`agregacion-v83.md`](../benchmarks/agregacion-v83.md) §4 y §7
- **Artefactos**: `examples/coherencia-v83.json`, `examples/ejes-ciegos-v82.json`, `examples/pool-v81.json`

## 1 · La premisa del prompt, y su medición

El prompt 84 abre así:

> **«Componer sube el eje con los mismos 41 aciertos y los mismos 7 461 tokens. No sube la cobertura —
> corrobora el error igual que el acierto.»** […] **«La síntesis amplifica la varianza, no la señal.»**

**La primera mitad es correcta: la cobertura no sube.** La segunda **no se sostiene al medirla**.

Con `consenso_numerico` sobre las 140 tareas de los dos bancos ciegos, se parte por dificultad —
«difícil» = ninguna célula sola alcanza `0,60`, que es la definición de R101:

| grupo | tareas | componen | de las que componen, aciertan |
| --- | ---: | ---: | ---: |
| difíciles | 41 | **6 (14,6 %)** | **0 (0,0 %)** |
| fáciles | 99 | 38 (38,4 %) | **33 (86,8 %)** |
| **total** | **140** | **44** | **33 → 75,0 %** |

**Cuando la composición se dispara, acierta el 75 %.** No corrobora el error igual que el acierto:
lo corrobora **la cuarta parte** de las veces. El enunciado que hay que escribir es otro.

## 2 · El bug real: la composición se dispara donde no hace falta

| | fáciles | difíciles |
| --- | ---: | ---: |
| tasa de composición | **38,4 %** | **14,6 %** |
| acierto cuando compone | **86,8 %** | **0,0 %** |

**El consenso requiere que dos células coincidan, y el acuerdo correlaciona con la facilidad.** En las
tareas difíciles las células **no coinciden**: el reparto de supervivientes es

| supervivientes | tareas difíciles | fracción |
| ---: | ---: | ---: |
| 1 | **35** | **85,4 %** |
| 2 | 6 | 14,6 % |
| 3 | 0 | 0,0 % |

**En el 85,4 % de las tareas que importan, la composición ni siquiera se ejecuta.** No es que componga
mal: es que **no llega**. Un método que exige acuerdo no puede actuar donde el desacuerdo es
precisamente la señal de que la tarea es difícil.

**Y en las 6 difíciles donde sí hubo acuerdo, acertó 0 de 6.** Ahí sí se corrobora el error, y son
6 tareas de 140 — un 4,3 %.

## 3 · La discriminación es por categoría, no por confianza

| categoría | tareas | componen | aciertan | % |
| --- | ---: | ---: | ---: | ---: |
| `matematicas` | 20 | 18 | **18** | **100,0 %** |
| `uso_herramientas` | 20 | 9 | 7 | 77,8 % |
| `conocimiento` | 20 | 6 | 4 | 66,7 % |
| `razonamiento` | 20 | 3 | 2 | 66,7 % |
| `codigo` | 20 | 4 | 2 | 50,0 % |
| `creatividad` | 20 | **0** | — | — |
| `depuracion` | 20 | 4 | **0** | **0,0 %** |

**La composición es perfecta en matemáticas y nula en depuración.** El motivo es el único que el propio
módulo declara: `consenso_numerico` agrupa por **la última cifra**, así que sólo puede funcionar donde
la respuesta es un número. En `depuracion` y `creatividad` no hay cifra que agrupar.

## 4 · Las bandas de confianza no discriminan

Se probó la ponderación por confianza que R99 pide, midiendo el acierto por franja:

| franja de confianza de la célula líder | tareas | `seleccion` acierta | `consenso_numerico` acierta | delta |
| --- | ---: | ---: | ---: | ---: |
| baja (< 0,70) | 12 | 1 | 1 | **+0** |
| media (0,70 – 0,90) | 61 | 13 | 14 | **+1** |
| alta (≥ 0,90) | 67 | 44 | 43 | **−1** |

**Ninguna franja mejora.** Entre +1 y −1 tareas sobre 140 es indistinguible del ruido de un banco de
este tamaño. **La ponderación por confianza no es el cuello**, y R99 la propone como uno de sus tres
mecanismos.

## 5 · R101, medida y al borde

**Definición de R101**: tareas donde ninguna célula sola llega a `0,60`.

| | valor |
| --- | ---: |
| tareas totales (dos bancos) | 140 |
| tareas donde ninguna célula alcanza `0,60` | **41** |
| fracción | **29,3 %** |
| umbral de R101 | 30 % |
| ¿cumple? | **NO, por 0,7 puntos** |

**El banco está a una tarea de cumplir R101, y R101 no arreglaría nada:** aunque la fracción subiera al
30 %, el consenso seguiría sin dispararse en esas tareas, porque el 85,4 % no tiene acuerdo.

## 6 · Los cuatro mecanismos que el prompt propone, evaluados

| mecanismo de R99 / R100 | veredicto | evidencia |
| --- | --- | --- |
| **Verificación factual** (R100, 4 tipos) | **ya existe al 100 %** | el juez verifica por coincidencia exacta, número, contención y keywords en las 140 tareas; 0 % coseno |
| **Ponderación por confianza** (R99) | **no discrimina** | +0, +1 y −1 tareas por franja; indistinguible del ruido |
| **Refutación explícita** (R99) | **no aplica todavía** | requiere desacuerdo, y en 85,4 % de las difíciles hay desacuerdo sin criterio para resolverlo |
| **Banco de composición** (R101) | **29,3 %, no cumple por 0,7 pp** y no cambiaría el resultado | el consenso no se dispara en esas tareas |

## 7 · La causa raíz, declarada

**La composición por consenso tiene un sesgo de selección estructural: sólo puede actuar cuando las
células coinciden, y coinciden cuando la tarea es fácil.**

$$\text{compone} \iff \exists\, \text{clase} \ge 2 \quad\Longrightarrow\quad
\text{tarea fácil} \quad\Longrightarrow\quad \text{la selección ya acertaba}$$

**Es una tautología, no un defecto de la ponderación ni del juez.** Un método que exige acuerdo está
condenado a dispararse donde el acuerdo sobra, porque **el desacuerdo es la señal de dificultad**.

**Para las tareas difíciles hace falta otra cosa: síntesis de contenido parcial.** No votar la respuesta
entera, sino **combinar los fragmentos** en que cada célula acierta. Es lo que el prompt llama
`Synthesizer` y lo que ninguna de sus cinco reglas nuevas implementa: R99 pide *distinguir* la
corroboración, y el problema no es distinguirla — es que **no hay nada que corroborar**.

## 8 · Cifra esperada del fix, declarada antes de aplicarlo

| palanca | efecto esperado | por qué |
| --- | --- | --- |
| verificación por tipo | **0** en cobertura | el juez ya verifica el 100 % |
| ponderación por confianza | **±1 tarea** | medido: las tres franjas no se mueven |
| banco de composición | **0** | el consenso no se dispara en las difíciles |
| **síntesis de fragmentos** | **el único que puede mover la cobertura** | actúa donde no hay acuerdo, que es donde falta |

**Se declara antes de medir: las tres primeras palancas no van a mover la cobertura.** Si al medirlas
la mueven, este diagnóstico estaba mal y se publicará como tal.

## 9 · Lo que esta ronda puede entregar de verdad

1. **La corrección de la premisa**: «corrobora el error igual que el acierto» era falso; el 75 % de las
   corroboraciones son correctas y el problema es que **se disparan en el 14,6 % de las tareas que
   importan**.
2. **La medición por tipo**: `matematicas` 100 %, `depuracion` 0 %, `creatividad` sin una sola
   composición. Es la primera desagregación por categoría que el proyecto publica de este eje.
3. **La declaración de R101 al 29,3 %**, a una tarea del umbral, con el argumento de que el umbral no
   era el problema.
4. **La palanca que falta, especificada**: síntesis de fragmentos, con su coste y su condición de
   desbloqueo, como `propuesta_con_ADR`.

**Ningún veredicto cierra la línea.**
