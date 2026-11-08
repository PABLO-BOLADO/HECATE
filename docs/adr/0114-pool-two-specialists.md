# ADR 0114 · R85 · El pool tiene dos `Specialist` activos

- **Estado:** aceptado, **vinculante**
- **Fecha:** 2026-11-07
- **Cumple:** R85 · refuerza R76 · relacionado con [ADR 0105](0105-pool-specialists.md),
  [ADR 0111](0111-superiority-by-construction.md)

## 1 · El estado de partida, sin adorno

La ronda 80 cerró con **un solo `Specialist`** (`qwen2.5-3b`, nichos `matematicas`, `razonamiento`
y `uso_herramientas`). R76 exige dos para que la matriz A/B/C/D signifique algo, así que la matriz
**no se midió** y quedó escrito por qué.

El argumento de entonces era correcto y sigue siéndolo: los seis GGUF estaban ya en el arnés y R71
prohíbe añadir un séptimo sin medirlo. **Lo que faltaba era el modelo, no el criterio.** R85 lo
convierte en obligación: o se consigue el segundo, o se declara `propuesta_con_ADR` con la ruta de
descarga concreta.

## 2 · La decisión

**El pool de la ronda 81 tiene que tener dos `Specialist` con nichos distintos, medidos con R71.**

R71 no se rebaja. Un candidato entra si y solo si, contra el pool de referencia:

1. la nota **sube ≥ +0,02**;
2. el **p-valor baja** (no basta con que el intervalo cruce cero);
3. los **tokens no suben más de un 15 %**.

Un modelo candidato **que no cumple las tres no entra**, aunque esté descargado. Descargarlo no es
el ticket; **medirlo** es el ticket.

## 3 · Las tres rutas, en este orden

| ruta | coste | cuándo |
| --- | --- | --- |
| **descarga de un GGUF ya cuantizado** | S · ~1 h de descarga + 1 h de medición | hay un candidato con nicho distinto del de `qwen2.5-3b` |
| **fine-tuning ligero (LoRA, 100 pasos)** | M · 4–6 h | no hay candidato descargable y el pool actual tiene señal suficiente para entrenar |
| **bloqueo declarado** | S · 30 min de ADR | ninguna de las dos es posible: falta red, falta disco o falta corpus |

**El primer candidato de esta ronda es `qwen2.5-coder-1.5b-instruct`** (GGUF `q4_k_m`, 1 117 MB):
la familia ya está en el pool, el nicho es `codigo` y `qwen2.5-3b` **no** lo tiene. Es el hueco más
grande de la tabla de nichos y el candidato con la mejor relación tamaño/diversidad.

**Descarga verificada:** el fichero está en `C:/hecate-engines/models/` y `llama-server` responde
`{"status":"ok"}` y sirve `/v1/models` con ese nombre. Estar descargado **no es estar dentro**.

## 4 · El criterio, en una línea

```
Specialist activos ≥ 2, con nichos distintos, cada uno con su medición de contribución marginal
```

Un nicho está ganado cuando la célula tiene la **mejor nota histórica** de esa categoría con su
`leave-one-out`. `qwen2.5-3b` pierde un nicho si otra célula la supera; eso **también** cuenta como
que el pool tiene dos `Specialist`, aunque el que manda cambie.

## 5 · Lo que se prohíbe

- **Contar un modelo descargado como `Specialist`.** Ser un `Specialist` es una propiedad medida, no
  una etiqueta de configuración.
- **Bajar el umbral de R71** para que el segundo entre. Si no cumple, no cumple; el ticket se cierra
  `propuesta_con_ADR` y se dice qué falta.
- **Duplicar nicho.** Dos `Specialist` en `matematicas` no son dos `Specialist` para R76: son uno
  con dos nombres. La diversidad que la premisa necesita es **de nicho**.
- **Añadir al pool una célula que nadie consulta.** Si entra y el reparto nunca la elige, es
  coherencia falsa: el pool crece y el aprovechamiento no.

## 6 · Cómo se sabrá que funcionó

`docs/benchmarks/pool-v81.md` con la tabla de nichos y, por cada `Specialist`, su fila de
contribución marginal con las tres condiciones de R71 marcadas una a una. El check
`--solo-pool-v81` falla si hay menos de dos.

**Y el criterio que de verdad importa no es «hay dos»: es que el eje de coherencia lo note.** Un
segundo `Specialist` que no se consulta nunca es un peso muerto, y R1 no admite pesos muertos.
