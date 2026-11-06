# Resumen de la ronda 78 — la composición que resta, el instrumento que miente y el efecto que no se reproduce

- **Fecha:** 2026-11-06
- **Versión:** **`v4.2.0`** — la ronda baja 1,00 punto y **R38 se cumple con la vara del release**
  ([ADR 0100](../adr/0100-release-v78.md))
- **Tickets:** **70**: 65 cerrados, 5 falsados, **0 prohibidos** (`examples/round-closure-v78.json`)

## El bloque de la ronda

```
[HECATE v4.2.0 — 70/70 tickets cerrados o falsados (0 prohibidos)
 OBJETIVO: inteligencia colectiva de células heterogéneas (intersticio + suma)
 CAPACIDAD: 74,52 % (−1,00 en la ronda) | R38: +2,88 de sistema | R67 aplicada: SÍ
 BANDA 0,60: ampliado 7/61 · independiente 1/49 | FRAGILIDAD: SÍ
 COMPOSICIÓN: P2 gana NO | score P1 0,4590 · P2 pareado 0,4061
 ESPECIALISTAS: añadidos 0 | contribución 0 (20 candidatas, todas empeoran)
 ttft: instrumento arreglado SÍ | ttft medido: 226,15 ms (mediana de 10) | techo 30,4 ms
 PAPER: sección actualizada SÍ | HARDWARE ESTIMADO: sin cambio (0 %) | BACKLOG: 8/15]
```

## 1 · Los tres hallazgos, cada uno con su cifra

### 1.1 · El instrumento de latencia no tenía resolución

Diez corridas idénticas del mismo binario, un proceso por corrida, sin nada más en la máquina:

| | valor |
| --- | ---: |
| `ttft` mediana de 10 | **226,15 ms** |
| rango entre las diez | **13,45 %** |
| **Δ mínima detectable** | **30,4 ms** |
| `overhead_ms` mediana | 35,94 ms (rango **39,12 %**) |

**Cualquier palanca de velocidad menor que 30,4 ms es inmedible en esta máquina.** Y la contrapartida,
que es la que importa: **las diez corridas superan los 210 ms** (mínimo **211,1**), así que **el
incumplimiento del umbral es real y consistente** aunque su magnitud exacta no sea resoluble.

La ronda 77 escribió que 222,8 ms «está dentro del ruido». **Era cierto para la comparación con la
ronda anterior y falso para la comparación con el umbral.** Se corrige la lectura
([ADR 0097](../adr/0097-latency-resolution-ceiling.md)).

### 1.2 · El progreso de la composición era el banco, no la fórmula

| formulación | tareas | `score` | resueltas | `p` | en validación |
| --- | ---: | ---: | ---: | ---: | --- |
| **P1** · concatenar | 61 | **0,4590** | 7 | 0,0078 | **1 de 49** |
| **P2** · por paso | **76** | 0,4284 | **11** | 0,00049 | **0 de 68** |
| P3 · primera frase | 61 | 0,4400 | 5 | 0,0313 | — |
| P4 · por confianza | 76 | 0,4284 | 11 (**2** con su propia selección) | 0,25 | — |

**Sobre las mismas 61 tareas, P2 es PEOR: 0,4590 → 0,4061 y 7 → 6 resueltas.** Las 11 que resuelve
salen de las **15 tareas extra** que su regla más blanda deja pasar el filtro. **El denominador
cambió, no la capacidad.**

**Y en el banco independiente P2 da CERO de 68.** Tres mediciones independientes, tres ceros o unos.

### 1.3 · Un solo especialista, y es un punto único de fallo

| | valor |
| --- | ---: |
| células del pool | 6 |
| **especialistas** (ganan + Holm) | **1** (`qwen2.5-3b`: matemáticas, razonamiento) |
| candidatas evaluadas | **20** |
| candidatas que cumplen las tres condiciones | **0** |
| **cobertura si se retira `qwen2.5-3b`** | **10,71 %** (desde 30,00 %) |
| **tareas que dependen solo de él** | **27 de 140** |

**Tres células se pueden retirar sin perder ni una tarea**; retirar el especialista hunde la
cobertura. El mismo que hace falta para especializar es el que no se puede perder.

## 2 · Lo que se falsa en esta ronda

| hipótesis | cifra | documento |
| --- | --- | --- |
| componer por paso gana a concatenar | **−0,0529** sobre las mismas tareas | [`composicion-por-paso-v78.md`](../benchmarks/composicion-por-paso-v78.md) §3 |
| elegir la célula por **confianza** enruta mejor | **2 de 76** frente a 11 por perfil | ídem §5 |
| el fallo de la composición era de **formato** | homogéneo 0,4238 frente a mixto 0,4284 | ídem §6 |
| hay una **palanca de velocidad** certificable | ninguna: piso 30,4 ms > efecto | [ADR 0097](../adr/0097-latency-resolution-ceiling.md) |
| añadir un especialista mejora el tejido | **0 de 20** | [ADR 0099](../adr/0099-no-second-specialist.md) |

**Cinco falsaciones, las cinco con artefacto.** No hay ningún ticket cerrado con «no aplica».

## 3 · La capacidad, con los dos deltas separados

| | valor |
| --- | ---: |
| capacidad al cerrar la 77 | 75,52 % |
| **capacidad al cerrar la 78** | **74,52 %** |
| **delta de definición** (R67) | **−0,89** |
| **delta de sistema** (`ttft`) | **−0,11** |

**Aplicar R67 baja la cifra, y es lo correcto:** un efecto que no se reproduce vale menos que uno que
sí. **La predicción del baseline acertó al dígito** (−0,00886 → 74,63 % antes de re-medir el `ttft`).

**El banco compuesto aporta 0,0023 puntos de 0,04 posibles.** Ese es el valor real de dos rondas de
trabajo en este frente, y publicarlo así es el punto de R67.

## 4 · Lo que cambia en el producto

| qué | antes | después |
| --- | --- | --- |
| el banco compuesto en la fórmula de capacidad | **ausente** | **peso 0,04**, dos bancos, ponderado |
| comprobaciones en la puerta | 53 | **58** |
| resolución del instrumento de latencia | desconocida | **30,4 ms**, declarada |
| fiabilidad a fallo | aproximada («cobertura disfrazada») | **medida** retirando cada célula |
| el objetivo | v2 (una ausencia) | **v3** (una presencia, falsable con un número) |
| paper | 13 referencias | **18**, con la fragilidad en el abstract |

## 5 · Lo que no se hizo, y por qué

| no hecho | motivo |
| --- | --- |
| subir la capacidad | R38 pedía +2,00; se midió y no se cumple |
| añadir especialistas | 20 candidatas, todas empeoran (ADR 0099) |
| prometer mejoras de latencia | el instrumento no las distingue de cero (ADR 0097) |
| compilar ARM64 o simular dos placas | hardware al 0 %, se documenta y no se simula (R10) |
| re-medir el banco de la 77 | R58: repetir hasta que salga es lo contrario de medir |

## 6 · La frase que resume la ronda

> **La ronda no ha subido la capacidad, y ha subido lo que la capacidad significa.** Antes de esta
> ronda, el banco compuesto valía cero puntos **por construcción** y el cronómetro no tenía resolución
> declarada. Ahora el banco pesa en la fórmula, el cronómetro dice hasta dónde llega, y el efecto que
> se buscaba **no se reproduce en tres mediciones independientes**. Eso no es un fracaso: es la primera
> ronda en que el instrumento puede decir que no, y lo dice.
