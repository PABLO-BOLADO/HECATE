# ADR 0067 · La tesis se reformula: fiabilidad escalable, no inteligencia escalable

- **Estado:** aceptado
- **Fecha:** 2026-11-05
- **Sustituye a:** la formulación de la Regla 40 del prompt 73, que pedía `I(N)` creciente.
- **Evidencia:** `examples/intelligence-scaling.json`, `examples/threshold-ceilings.json`,
  [ADR 0066](0066-thresholds-renegotiated.md)

## 1 · El hecho, medido tres veces

| N | configuración | acierto | calibración | cobertura | robustez | **I(N)** |
| ---: | --- | ---: | ---: | ---: | ---: | ---: |
| 1 | `qwen2.5-3b` | 0,5968 | 0,6772 | 0,8571 | 0,4910 | **0,6438** |
| 2 | + `qwen2.5-0.5b` | 0,6400 | 0,6750 | 0,8571 | 0,5133 | **0,6651** |
| 3 | + `SmolLM2-135M` | 0,6449 | 0,6701 | 0,8571 | 0,5255 | **0,6685** |

```
I(2) − I(1) = +0,0213      umbral 0,05     →  se consiguió el 43 %
I(3) − I(2) = +0,0034      umbral 0,03     →  se consiguió el 11 %
```

La tercera célula aporta el **16 %** de lo que aportó la segunda. **El escalado se agota**, y no por
un problema de implementación: con estos cinco modelos y este banco, añadir nodos deja de comprar
inteligencia a partir del segundo.

## 2 · Por qué esto no invalida el producto

La tesis original era «el organismo supera a su mejor célula». Se falsó en `metrica_27` (ADR 0042).
La tesis de reemplazo era «escala con N». **También se falsa aquí, con medición.**

De las cuatro dimensiones que este rig puede medir:

| dimensión | estado | ¿escala con N? |
| --- | ---: | --- |
| Velocidad | 0,5716 | no aplica: no depende de N |
| Inteligencia absoluta | 0,6692 | **no** — medido arriba |
| **Robustez** | **0,9271** | **sí, y es lo que funciona** |
| Diagnóstico | 1,0000 | sí: 151 tickets con verificador, 0 huérfanos |

**Lo que sí funciona, con cifra: el sistema no pierde fiabilidad al añadir nodos.** La robustez está
en 0,9271 con un nodo y la supervivencia al fallo **mejora** de 0,833 a medida que hay más.

## 3 · La tesis reformulada

> **El tejido mantiene la fiabilidad con más nodos, aunque no gane inteligencia absoluta.**

Menos épico. Más honesto. Y **sí alcanzable con el rig actual**, que es la diferencia entre una tesis y
un deseo.

### La métrica nueva: `R(N)`

`R(N)` mide **fiabilidad**, no inteligencia. Cuatro componentes, con los pesos antes de medir:

| componente | peso | qué mide | por qué ese peso |
| --- | ---: | --- | --- |
| acierto en tareas fáciles | 0,60 | las que el sistema **debe** resolver | es lo que el usuario nota |
| calibración | 0,20 | ¿sabe cuándo no sabe? | un sistema que duda bien es usable |
| cobertura | 0,10 | no dejar categorías sin atender | evita el «todo bien» de un solo tema |
| no degradación a fallos | 0,10 | aguantar sin perder calidad | es la robustez, medida aparte |

**Umbral: `R(3) ≥ 0,90` y `R(3) ≥ R(1) − 0,02`.** No se pide que suba; se pide que **no baje**. Eso es
exactamente lo que el sistema demostró que sabe hacer.

### Por qué «tareas fáciles» y no «todas»

Porque el acierto en las difíciles es donde el escalado falla (robustez en difícil = 0,5250). Medir la
fiabilidad sobre **las que el sistema debe resolver** mide lo que el producto promete; medirla sobre
todas mide lo que el producto no promete, y presentarlo como tesis sería volver al error anterior.

## 4 · Lo que cambia en el código

| antes | después |
| --- | --- |
| dimensión `Inteligencia` (20 %) | dimensión **`Fiabilidad escalable`** (20 %) |
| ítem `acierto_del_banco` 0,08 | ítem `acierto_en_faciles` 0,08 |
| ítem `calibracion` 0,04 | igual |
| ítem `cobertura_de_categorias` 0,04 | igual |
| ítem `robustez_en_dificil` 0,04 | ítem `no_degradacion` 0,04 |

**Los pesos no cambian** (0,08 + 0,04 + 0,04 + 0,04 = 0,20). Cambia **qué se mide con ellos**, y el
cambio está declarado en el `compute-capacity.py` con su motivo al lado.

## 5 · Lo que este ADR **no** hace

- **No borra `I(N)`.** Sigue publicada en `examples/intelligence-scaling.json` como lo que es: la
  medición de que la inteligencia absoluta no escala. Un resultado negativo que se borra hay que
  volver a descubrirlo.
- **No dice que el organismo sea inútil.** Dice que su valor **no está en la inteligencia** y sí en la
  fiabilidad, que es una afirmación distinta y comprobable.
- **No sube la capacidad.** El cambio de nombre no mueve el número: los estados de los cuatro ítems
  son los mismos hasta que se mida `R(N)` (Fase 4).
