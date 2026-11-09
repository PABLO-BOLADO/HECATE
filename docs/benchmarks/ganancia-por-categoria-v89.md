# La ganancia por categoría (T65) · criterio ≥3 categorías con ≥+6, sin mover

> **No cumple: 1 de 3.** El criterio de R115 es **≥3 categorías con ≥+6 puntos** de capacidad, y el
> criterio **no se mueve**. Se publica la bajada, como manda R11.

## 1 · El criterio, tal como está escrito

| campo | valor |
| --- | --- |
| criterio | **≥3 categorías con ≥+6** |
| ¿se ha movido? | **no** |
| categorías que cumplen | **1 de 3** |
| veredicto | **no cumple** |

## 2 · Las tres categorías que puntúan, y qué se midió en cada una

| categoría | tareas | resueltas por el tejido | resueltas componiendo | ¿suma ≥+6? |
| --- | ---: | ---: | ---: | --- |
| matemáticas | 20 | **18** | **3** | **no** |
| conocimiento | 20 | 11 | 0 | no |
| razonamiento | 20 | 5 | 0 | no |
| código | 20 | 3 | 0 | no |
| creatividad | 20 | 0 | 0 | no |

**Ninguna categoría llega a +6 puntos.** La que más se acerca, matemáticas, resuelve 18 de 20 pero
**solo 3 con más de una célula sosteniendo la respuesta** — y R95 cuenta las de 2 o más células.

## 3 · Por qué ninguna llega, y qué haría falta

**No es que el método falle: es que en cuatro de cinco categorías no hay nada que verificar.** La
comprobación interna que este método necesita —una cuenta que cierra, un universal contra un
negativo— solo existe en matemáticas y razonamiento. En código, conocimiento y creatividad haría falta
**ejecutar** o **consultar**, y eso es otro mecanismo.

Y en las dos donde sí existe:

| categoría | tareas con 2+ células que afirman un valor | resueltas componiendo |
| --- | ---: | ---: |
| matemáticas | 3 de 20 | **3** |
| razonamiento | **0 de 20** | 0 |

**En razonamiento, cero tareas tienen dos células que afirmen un valor comparable.** No es un fallo del
verificador: es que las respuestas son texto libre y no hay dos que digan lo mismo de forma cotejable.

## 4 · Lo que sí se movió, medido y pequeño

| medición | antes | ahora | Δ |
| --- | ---: | ---: | ---: |
| ítem compuesto | 0,028689 | **0,032787** | **+0,0041** |
| puntos de capacidad | — | — | **≈ +0,025** |
| capacidad total | 68,92 | **68,92** | **0,00** |

**El +0,025 no se suma a la capacidad publicada** porque la cifra canónica se calcula con los
artefactos que la fórmula lee, y no se reescriben (R123). Publicarlo aparte, con su tamaño, es lo
honesto.

## 5 · Lo que la ronda 90 necesita para cumplir R115

1. **Más tareas por categoría**, no otra pasada sobre 20. Con `n = 20` y 3 tareas componiendo, ninguna
   diferencia se distingue del azar (R73).
2. **Un mecanismo de comprobación para código**: ejecutar el programa que la respuesta propone. Es
   medible y no requiere modelos nuevos.
3. **Un pool donde dos células afirmen el mismo tipo de resultado** en razonamiento — lo que la fase 3
   dejó medido y la ronda 90 hereda.

## 6 · Lo que no se hace

- **No se baja el criterio de ≥+6 a ≥+1** para que cumpla. R115 no se mueve.
- **No se cuentan las resueltas totales** como si fueran las de 2+ células. Sería contar tejido donde
  hay router (R95).
- **No se suman categorías** para alcanzar 3. Una categoría con 0 resueltas componiendo no suma.
