# Cierre de la fase 1 · la banda 0,60 en el banco ampliado

- **Tickets:** T9 a T14. **Estado: 6 cerrados.**
- **La cifra que decide:** **7 de 61** con `p = 0,0078` en el banco principal, y **1 de 49 con
  `p = 0,50`** en el de validación.

## 1 · Los seis tickets, uno por uno

| ticket | qué se hizo | artefacto | veredicto |
| --- | --- | --- | --- |
| **T9** | banco de 40 a 61 tareas (84 candidatas, `--por-par 6`) | `examples/composite-bank-v77.json` | **cerrado** |
| **T10** | banda 0,60 en el banco ampliado | `docs/benchmarks/collective-intelligence-v77.md` | **cerrado** |
| **T11** | banco de validación independiente (49 tareas) | `docs/benchmarks/collective-intelligence-validation-v77.md` | **cerrado** |
| **T12** | qué tareas gana el tejido y con qué composición | `docs/benchmarks/collective-intelligence-analysis-v77.md` | **cerrado** |
| **T13** | control negativo en el banco ampliado | `examples/negative-control-collective-v77.json` | **cerrado** |
| **T14** | consolidación | este documento | **cerrado** |

## 2 · La banda 0,60: aguanta en el principal, **no se reproduce** en el de validación

| banco | tareas | tejido | mejor célula | `p` | control negativo (máx) |
| --- | --- | --- | --- | --- | --- |
| principal | **61** | **7** | 0 | **0,0078** | 3 (real 7) |
| validación | **49** | **1** | 0 | **0,5000** | **1 (real 1)** |

**Las dos mediciones se publican juntas y el veredicto las incluye a las dos.** La R63 exige que la
banda 0,60 se confirme **cada ronda**; esta ronda tiene un sí y un no sobre el mismo concepto.

**Lo que el criterio de la R59 no permite hacer** es elegir la favorable. Un `sí` con la frase «no se
reproduce en otro banco del mismo pool» es un `sí` condicionado, y así se escribe en el ADR 0090.

## 3 · Lo que el banco ampliado sí demuestra

1. **La ventaja crece al crecer el banco principal:** 6 de 40 (ronda 76) → **7 de 61**, con el `p`
   mejorando de 0,0156 a 0,0078. **No es sobreajuste al tamaño del banco de 40.**
2. **El control negativo sigue funcionando:** el real (7) supera el máximo de 20 barajados (3).
3. **El banco contiene material componible a 0,70:** X-047 llega a **0,7493**.

## 4 · Lo que el banco de validación demuestra, y es lo que hay que recordar

**Que el resultado depende de las tareas concretas.** Con otras tareas del mismo pool y los pasos
invertidos:

- el tejido resuelve **1 de 49**;
- `p = 0,5`, exactamente el azar;
- y el control negativo **alcanza el valor real**, que es la firma más clara de que el cero es real.

**El híbrido queda por debajo de la multipotencial en score (0,3909 frente a 0,3923).** Es la primera
vez en el proyecto que el tejido pierde una dimensión contra una política fija.

## 5 · La explicación que une las tres piezas

El análisis de T12 y el de causa de la fase 2 llegan a lo mismo desde dos caminos:

- **Las 7 tareas que gana el tejido son las de formato heterogéneo** (`creatividad + depuración` en 2
  de 7, `creatividad` presente en 4 de 7);
- **componer resta en 51 de 61 tareas** (holgura mediana −0,1619);
- y **la ganancia depende de la forma del par**, por eso cambia con las tareas.

**La explicación de «ganancia de formato» es compatible con las tres y no está demostrada.** Se
publica como hipótesis y se abre el banco que la discriminaría (fase 7 del documento de causa).

## 6 · Gate de la fase

| condición | ¿se cumple? |
| --- | --- |
| el banco tiene ≥ 60 tareas | **sí** (61) |
| la banda 0,60 está declarada con su cifra | **sí** |
| hay un banco de validación construido de forma distinta | **sí** (otras tareas, pasos invertidos) |
| el control negativo está medido | **sí**, en los dos bancos |
| el veredicto incluye las dos mediciones | **sí** |
