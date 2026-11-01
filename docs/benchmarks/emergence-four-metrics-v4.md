# Las cuatro métricas, re-medidas con el juez nuevo

> Ticket 10 del prompt 57. **La cobertura cae de 17 tareas a 3.**

## Cómo se re-midió

`examples/emergence-raw-v2.json` guarda las respuestas de las **6 células a las 140 tareas** tal
como se generaron. No se ha vuelto a llamar a ningún modelo: **solo se ha cambiado el juez**. Las
840 respuestas son las mismas, así que toda diferencia es del juez.

**El umbral se declara antes de mirar.** El organismo define «tarea resuelta» con `RESUELVE = 0,7`
en la escala de `TaskSetEvaluator`. El juez nuevo vive en otra escala (coseno), así que se usa **el
mismo 0,7** —la misma exigencia declarada— y se publican también 0,6 y 0,8 para que se vea si la
conclusión depende del corte. Elegir el corte después de ver el resultado sería hacer trampa.

## Resultado principal (corte 0,7)

| Métrica | Juez viejo (ADR 0027) | Juez nuevo | Delta |
| --- | ---: | ---: | --- |
| Tareas resueltas por la **unión** | 78 | **42** | −36 |
| Tareas resueltas por la **mejor célula** | 61 | **39** | −22 |
| **Cobertura** (unión − mejor célula) | **+17** (12,1 % de 140) | **+3** (2,1 %) | **−14** |
| Células quitables sin perder >5 % | 4 de 6 | **5 de 6** | +1 |
| Célula débil (nunca gana) | `smollm2-135m` | **ninguna** | — |
| Mejor célula | `llama-3.2-3b` | **`qwen2.5-3b`** | cambia |

**La cobertura emergente casi desaparece**: de 17 tareas que ninguna célula sola resuelve a 3. En
términos relativos, del **12,1 % de las tareas al 2,1 %**.

## Sensibilidad al umbral

| Corte | Unión | Mejor célula | **Cobertura** | Quitables |
| ---: | ---: | ---: | ---: | ---: |
| 0,6 | 60 | 51 | **9** | 5 |
| **0,7** | 42 | 39 | **3** | 5 |
| 0,8 | 31 | 28 | **3** | 4 |

La cobertura está entre 3 y 9 en todo el rango razonable de umbrales. **La conclusión no depende del
corte**: es pequeña siempre. Con el juez viejo era 17.

## Por qué esto no es solo un cambio de escala

Es cierto que un umbral más exigente reduce *todo*, no solo la cobertura: la unión baja de 78 a 42.
La comparación honesta no es el recuento, es la **proporción**:

```text
juez viejo:  17 de 78 tareas resueltas son exclusivas de la unión  = 21,8 %
juez nuevo:   3 de 42 tareas resueltas son exclusivas de la unión  =  7,1 %
```

El tejido aporta **un tercio** de lo que el ADR 0027 le atribuía. La propiedad no desaparece —3
tareas siguen resolviéndose solo por combinación— pero deja de sostener la afirmación de emergencia.

## La célula débil ya no lo es

El ADR 0027 concluyó que `smollm2-135m` nunca era elegida (Δ +0,0000) y que la célula más débil era
un lastre. Con el juez nuevo **ninguna célula es débil**: las seis ganan al menos una tarea.

Pero hay que leerlo con cuidado: la nota media de `smollm2-135m` es **0,2860**, la peor de las seis
por un margen amplio. Que gane alguna tarea se debe a que en esas tareas las demás están aún peor,
no a que la 135m sea buena. **«Ninguna es débil» y «una es claramente peor» son compatibles**, y el
recuento de victorias no lo distingue.

## Lo que este ticket NO puede concluir

- **No dice que el organismo esté peor.** Dice que la *ventaja* del tejido sobre la mejor célula es
  menor de lo publicado.
- **No compara los dos jueces en igualdad de condiciones.** Un coseno de 0,7 y un Jaccard de 0,7 no
  son la misma exigencia; por eso se publican las proporciones y no solo los recuentos.
- **No re-mide las respuestas generadas de nuevo.** Usa las de la v3.6.0. Si el juez nuevo cambiara
  qué célula responde mejor, eso exigiría regenerar, y eso no se ha hecho.

## Reproducir

```bash
.venv/Scripts/python.exe scripts/measure-judge-rescore.py
```

Salida completa en `examples/emergence-rescored.json` (notas de las 840 respuestas).
