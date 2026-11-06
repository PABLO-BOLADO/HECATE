# Estabilidad del bandido con todo activo

> Ronda 76, ticket **T40**. Regla **R50** (estabilización) y **R9** (nada de tests flaky).

## 1 · Cinco semillas, las mismas 140 tareas

```
semilla       score  desvios   D_const
1            0.4331      116   -0.1314
7            0.5154       55   -0.0492
42           0.4688       73   -0.0958
2026         0.4789       54   -0.0857
999983       0.4516       92   -0.1129

media 0.4696 · desviacion 0.0277 · rango [0.4331, 0.5154] · constante 0.5645
```

## 2 · Las tres lecturas

1. **La dispersión es 0,0277**, un **19 %** del valor. Un resultado de una sola semilla habría sido
   irreproducible: con la semilla 7 se publica 0,5154 y con la 1 se publica 0,4331.
2. **La dispersión es menor que el déficit.** La mejor de las cinco (0,5154) sigue perdiendo contra la
   constante (0,5645) por **−0,0491**. La conclusión no depende de la semilla; sólo su tamaño.
3. **Ninguna de las cinco gana.** Publicar «el bandido gana con la semilla 7» habría sido publicar un
   empate estadístico como victoria.

## 3 · Por qué esto no cambia con el banco compuesto

La R61 mide **roles** sobre tareas compuestas y da un resultado distinto (el híbrido gana). Son dos
preguntas distintas sobre dos bancos distintos:

| | banco de 140, bandido | banco compuesto, híbrido |
| --- | ---: | ---: |
| rival | la mejor célula fija (0,5645) | la mejor célula sola por tarea |
| resultado | **pierde, 0,4696 de media** | **gana, 6 de 40 con p = 0,0156** |
| qué mide | elegir bien **una** célula por tarea | **componer** dos capacidades |

**El bandido pierde porque elegir una célula no arregla una tarea que necesita dos.** Y el híbrido gana
porque compone. Esa es exactamente la distinción del [ADR 0077](../adr/0077-objective-at-fire.md) entre
router y tejido, y ahora está medida en los dos sentidos.

## 4 · Estado de la R50

La R50 exige que ≥85 % de la ronda anterior esté cerrado antes de abrir features nuevas. La ronda 75
cerró **51 de 51 = 100 %**. **Cumplida**, y por eso esta ronda pudo abrir el banco compuesto.
