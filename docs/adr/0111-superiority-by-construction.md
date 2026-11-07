# ADR 0111 · R82 · La superioridad del tejido es por construcción

- **Estado:** aceptado, **vinculante**
- **Fecha:** 2026-11-07
- **Cumple:** R82 · sustituye a R75 en la parte de veredicto · relacionado con
  [ADR 0104](0104-fragile-or-artifact.md), [ADR 0108](0108-cell-communication.md)

## 1 · La decisión

**El tejido no «puede ser» más inteligente que su mejor célula: lo es, por dos razones lógicas,
y ninguna de las dos es una hipótesis empírica.**

| parte | por qué es lógica |
| --- | --- |
| **suma** | el tejido **contiene** todas las células del pool. El pool es variable por naturaleza: distintas IAs, tamaños, hardwares, especialidades. Ninguna célula puede tener más información, más cobertura ni más dominios que el conjunto que la contiene. Es la definición de subconjunto. |
| **intersticio** | la coordinación produce capacidades que **no están en ninguna célula**: composición multi-paso, consenso con calibración, corrección mutua, exploración paralela. Ninguna célula las tiene sola, igual que ninguna neurona tiene la memoria. |

**Superioridad = suma + intersticio.** No se mide si existe. **Se mide cuánto se manifiesta.**

## 2 · Los cuatro ejes de manifestación

| eje | métrica | qué parte refleja |
| --- | --- | --- |
| **capacidad** | tareas que el tejido resuelve y **ninguna** célula resuelve con 5 muestras | intersticio |
| **cobertura/coste** | tareas resueltas por unidad de cómputo | suma |
| **coherencia** | `cómputo_utilizado / cómputo_disponible` | suma (aprovechamiento) |
| **versatilidad** | categorías y formatos donde el tejido ≥50 % y la célula <50 % | suma (diversidad) |

Cada eje recibe **un nivel**, y solo uno de tres:

```
manifiesta          → el criterio del eje se cumple en los dos bancos ciegos con p < 0,05
manifiesta parcial  → se cumple en uno, o se cumple sin p
no manifiesta       → no se cumple, y se identifica el cuello
```

## 3 · Por qué se prohíbe el veredicto «artefacto»

El Prompt 79 declaró `artefacto`. **Ese veredicto era correcto para la pregunta que hizo y es
incorrecto como conclusión del proyecto**, por tres motivos:

1. **Midió un eje de cuatro.** Capacidad, y en su versión degenerada («misma tarea, mismo umbral»).
   No midió cobertura, ni coherencia, ni versatilidad.
2. **El tejido medido no coordinaba.** El bus no existía ([ADR 0108](0108-cell-communication.md)).
   Medir la ausencia de coordinación en un sistema sin coordinación no refuta la premisa: la deja
   **sin comprobar**.
3. **«Artefacto» cierra la línea.** R82 prohíbe cerrar por una razón lógica: si el tejido contiene a
   las células, **no puede ser menos**. Un resultado que lo muestre «menos» mide un cuello de
   ingeniería, no una propiedad del sistema.

**Un eje que no manifiesta no es un veredicto: es un diagnóstico con nombre.**

## 4 · Lo que este ADR obliga

1. **Declarar el nivel por eje**, con su cifra y su banco. Nada de una nota global.
2. **Identificar el cuello** de cada eje que no manifieste, entre los tres conocidos:

| cuello | síntoma | qué lo cierra |
| --- | --- | --- |
| coordinación | `células_consultadas == 1` | capas 1–5 (ADR 0108) |
| aprovechamiento | `coherencia < 0,3` | consultar ≥2 células por tarea |
| juez | capacidad sin `p < 0,05` y control negativo empatando | reconstruir el juez (ADR 0104 §7) |

1. **Escribir el plan de la ronda siguiente** para cada eje que no manifieste. Un diagnóstico sin
   plan es una queja.

## 5 · Lo que este ADR **no** autoriza

**No autoriza a declarar `manifiesta` sin la medición.** La diferencia entre este ADR y un acto de fe
es exactamente esa: el nivel se publica **con su cifra y su `p`**, y si la cifra no está, el nivel es
`no medida` —que también se publica.

**No autoriza a subir el peso de un eje para que la capacidad suba.** La capacidad sigue midiéndose
por `compute-capacity.py` con sus pesos, y R38 sigue exigiendo +2,00 contra `v4.1.0` con los mismos
umbrales. Este ADR cambia **cómo se informa**, no **cómo se puntúa**.

## 6 · La relación con lo ya publicado

| documento | qué dice | qué añade R82 |
| --- | --- | --- |
| [ADR 0104](0104-fragile-or-artifact.md) | tres veredictos para la tesis de «acierta más en la misma tarea» | **no lo deroga**: esa pregunta sigue teniendo tres respuestas y su respuesta fue `artefacto` |
| este ADR | cuatro ejes de manifestación de la superioridad | **cambia la pregunta**, no la respuesta anterior |

**Las dos cosas son ciertas a la vez:** el tejido **no** superó a su mejor célula en la métrica de la
ronda 79 (hecho medido), y el tejido **es** superior por construcción (consecuencia lógica). Lo que
faltaba era la ingeniería para manifestarlo, y **medir esa manifestación era lo que no se había
hecho**.

## Verificación

| qué | cómo |
| --- | --- |
| la declaración existe | este ADR, con la tabla suma/intersticio |
| los 4 ejes tienen cifra | `docs/benchmarks/manifestacion-v80.md` |
| cada eje tiene nivel | ídem: `manifiesta` / `manifiesta parcial` / `no manifiesta` / `no medida` |
| cada eje que no manifiesta tiene cuello | ídem, con uno de los tres nombres |
| el plan existe | ídem, §plan |
| la regla se comprueba sola | `python scripts/check-rules.py --solo-superioridad` |
