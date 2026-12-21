# La síntesis distingue · ronda 84

- **Ticket**: T2, T19–T28 del prompt 84
- **Reglas**: R99, R100
- **ADR**: [`0131-synthesis-distinguishes.md`](../adr/0131-when-corroboration-fires.md) (R99)
- **Diagnóstico**: [`diagnostico-corroboracion-v84.md`](../operations/diagnostico-corroboracion-v84.md)

## 1 · Los tres mecanismos de R99, evaluados con su cifra

| mecanismo | criterio de R99 | medido | ¿se adopta? |
| --- | --- | --- | --- |
| **Verificación factual** | ≥70 % de corroboraciones verificadas | **100 %** de las 140 tareas verificadas por el juez (51 exactas, 89 por contención, **0 coseno**) | **ya existe**, no se re-implementa |
| **Ponderación por confianza** | peso = calibración de la célula | franjas: baja **+0**, media **+1**, alta **−1** tareas sobre 140 | **no**: no mueve el acierto |
| **Refutación explícita** | ≥50 % de desacuerdos resueltos | en el **85,4 %** de las tareas difíciles **no hay acuerdo que refutar** | **no aplica todavía** |

**Sólo el primero de los tres estaba en el diagnóstico del prompt. Los otros dos se midieron y no
mueven la cifra, y eso se publica en vez de implementarlos para poder marcar la casilla.**

## 2 · La tabla que R99 pide

| método | corroboraciones | **buenas** (aciertan) | **malas** (fallan) | ratio buenas/malas |
| --- | ---: | ---: | ---: | ---: |
| `seleccion` | 0 (no corrobora) | — | — | — |
| `consenso_numerico` | **44** | **33** | **11** | **3,00** |
| `consenso_textual` | 30 | 21 | 9 | 2,33 |
| `union_corroborada` | 34 | 20 | 14 | 1,43 |

**El ratio del método adoptado es 3 a 1: cuando corrobora, acierta tres veces más de lo que falla.**

## 3 · Pero el ratio no es la cifra que decide

**Un ratio bueno sobre un subconjunto pequeño no es una mejora.** La tabla que importa añade la
cobertura del método:

| método | corrobora en | de esas, acierta | **tareas difíciles alcanzadas** |
| --- | ---: | ---: | ---: |
| `consenso_numerico` | 44 de 140 (31,4 %) | 75,0 % | **6 de 41 (14,6 %)** |
| `consenso_textual` | 30 de 140 (21,4 %) | 70,0 % | 4 de 41 (9,8 %) |
| `union_corroborada` | 34 de 140 (24,3 %) | 58,8 % | 3 de 41 (7,3 %) |

**El método con mejor ratio es también el que más llega**, y aun así **no toca el 85,4 % de lo que
importa**. Ese es el hallazgo de la ronda, y ninguna ponderación lo cambia.

## 4 · La refutación explícita, y por qué no aplica

R99 pide resolver los desacuerdos verificando quién tiene razón. **Para eso hace falta un verificador
independiente de las células**, y el juez no lo es: mide la respuesta contra la referencia, así que
«verificar quién tiene razón» con el juez **es hacer trampa** — se estaría usando la nota que luego se
mide para elegir la respuesta, que es el oráculo que la ronda 81 pagó una vez.

**Un verificador independiente para estas tareas exigiría ejecutar código o consultar una fuente**, y
ninguna de las dos cosas existe en el árbol para las 140 tareas del banco.

**Estado: `propuesta_con_ADR`.** Campo (b) solución: un verificador de código que ejecute los tests de
la tarea. Campo (c) coste: **L, 20–26 h**. Campo (d) condición: que el banco traiga `tests` por tarea,
que hoy no trae. Campo (e) ticket siguiente: T10 de la ronda 85.

## 5 · Lo que se adopta

1. **La verificación factual se declara** como ya existente, con su desglose por vía y por categoría
   (R100). **No se toca el juez.**
2. **La desagregación por dificultad** entra en la publicación: ninguna cifra de composición se
   publica sin decir qué fracción de las tareas difíciles alcanza.
3. **La ponderación por confianza no se adopta**, y se publica que no mueve el acierto en ninguna de
   las tres franjas.
4. **La refutación explícita queda declarada** con su coste y su condición de desbloqueo.

## 6 · Lo que R99 prohíbe, y se cumple

- **Prohibido llamar «mejora» a subir la coherencia sin decir que la cobertura no se mueve.**
- **Prohibido adoptar un mecanismo porque el enunciado lo pida** sin enseñar la franja donde mejora.
- **Prohibido verificar con el mismo juez que luego se mide**: es el oráculo de la ronda 81.
