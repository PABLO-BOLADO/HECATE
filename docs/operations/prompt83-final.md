# Ronda 83 · resumen final

- **Release**: `v4.3.2` ([ADR 0130](../adr/0130-release-v83.md))
- **Reglas nuevas**: R93 · R94 · R95 · R96 · R97 · R98
- **Puerta**: **85 pasos** (79 con `SKIP_RUST=1`, 77 con `SKIP_PYTHON=1`, 66 con las dos)

## 1 · Lo que la ronda encontró

El enunciado abría con un diagnóstico de cuatro bugs y una causa raíz declarada: «la política de
selección está anti-correlacionada con la contribución; es un problema de **la función de coste del
router**».

**Ese código no existe en la ruta medida.** `scripts/measure-ejes-v82.py` elige con
`elegir_del_tejido`, que es self-consistency: mayoría por recuento y desempate por **confianza
declarada por la célula**. No hay ninguna función de coste, ninguna ponderación por precio y ningún
router en ese camino.

Y el hallazgo que cambia la premisa: **la métrica de coherencia que dio 0,3750 frente a 0,5208 era un
artefacto del instrumento.**

```python
elegida = elegir_del_tejido(candidatas)  # SIEMPRE devuelve una de las candidatas
usadas += sum(1 for t in textos if t == normalizar(elegida["respuesta"]))
```

$$\text{usadas} \ge 1 \ \text{por tarea} \quad\Longrightarrow\quad
\text{coherencia} = \frac{\text{usadas}}{3} \ge \frac{1}{3}$$

Medido: **1,125** y **1,167** por tarea. El eje medía **el tamaño de la clase de acuerdo** —una tasa de
redundancia del pool— y **subía cuando el pool empeoraba**.

El control tampoco valía: `usadas += generador.randint(0, len(consulta))`, media **1,5** sobre 3. Con la
semilla 82 da $125/80 = 1{,}5625 \to$ **0,5208 exacto**, la cifra publicada como «azar».
**Suelo 1,0 contra media 1,5: la resta no estima un efecto.**

## 2 · Los cuatro bugs, medidos

| # | declarado en el enunciado | veredicto | evidencia |
| ---: | --- | --- | --- |
| 1 | la selección prioriza el coste bajo | **`falsado`** | no hay función de coste en la ruta medida |
| 2 | los dos `Specialist` son `qwen2.5-3b` | **`falsado`** | `llama-3.2-3b` (0,7270) y `qwen2.5-3b` (0,6404), nichos distintos |
| 3 | el juez mide acuerdo y no corrección | **`falsado`** | **100 %** verificación factual, **0 %** coseno en 140 tareas |
| 4 | la agregación elige y no compone | **`confirmado`** | 1 contribución superviviente de 3 consultadas |

Documentos: [`pool-v83.md`](../benchmarks/pool-v83.md) · [`juez-correccion-v83.md`](../benchmarks/juez-correccion-v83.md) ·
[`diagnostico-coherencia-v83.md`](diagnostico-coherencia-v83.md)

## 3 · Lo que se ha arreglado

### 3.1 · La métrica (R93, ADR 0125)

`supervivientes / consultadas`, suelo **0**, techo 1. El rango es `0 · 1/3 · 2/3 · 1` y cada valor
significa algo: nada, selección, composición parcial, composición completa.

### 3.2 · La composición (R95, ADR 0127)

`python/hecate/runtime/agregacion.py` con cuatro métodos que **no llaman a ningún modelo**:

| método | banco 1 | % compone | banco 2 | % compone |
| --- | ---: | ---: | ---: | ---: |
| `seleccion` (lo de hoy) | **0,3333** | 0,0 % | **0,3333** | 0,0 % |
| `consenso_numerico` | **0,5500** | 38,8 % | 0,4167 | 21,7 % |
| `consenso_textual` | 0,3833 | 13,8 % | 0,4056 | 20,0 % |
| `union_corroborada` | 0,4833 | 33,8 % | **0,4389** | 30,0 % |

**Componer sube la coherencia un 65 % relativo sin gastar un token más.** Es la primera mejora del
proyecto que no paga nada.

### 3.3 · El control que vale (R92)

| control | banco 1 | banco 2 | desenlace |
| --- | ---: | ---: | --- |
| **ablación** | 0,5500 → **0,3333** | 0,4389 → **0,3333** | **`efecto real`** |
| orden barajado | sin cambio | sin cambio | `artefacto` |
| otra tarea | sin cambio | sin cambio | `artefacto` |

**El control que el enunciado proponía —barajar el orden— no funciona**, y aquí está la cifra que lo
demuestra. La coincidencia entre células es una propiedad **del par**, no de la tarea ni del orden.

### 3.4 · La errata (R98)

[`errata-coherencia-v83.md`](../benchmarks/errata-coherencia-v83.md) con la cita literal del código, la
aritmética del artefacto y la sustitución de la cifra. El informe afectado
([`manifestacion-v82.md`](../benchmarks/manifestacion-v82.md)) **apunta a la errata** en vez de seguir
citando el número viejo como vigente.

## 4 · Lo que NO se ha conseguido

| | cifra | umbral | ¿cumple? |
| --- | ---: | ---: | --- |
| **R93** · coherencia | 0,5500 / 0,4389 | 2/3 en ≥50 % de tareas | **no** (38,8 % y 30,0 %) |
| **R38** · capacidad | **−4,03** | ≥ +2,00 | **no** |
| cobertura del tejido | 5,4952 vs **13,0678** del router | — | **0,42×** |
| versatilidad | 0,0000 (0/2) | 2 categorías | **no** |

**Componer corrobora el error igual que el acierto.** Subir la cobertura exige **síntesis**, que cuesta
una generación por tarea y queda declarada como `propuesta_con_ADR` con su coste (M, 12–16 h) y su
condición de desbloqueo (`solo_tejido > solo_router` con `p < 0,05`).

## 5 · Los tickets

| fase | tickets | estado |
| --- | ---: | --- |
| **0** · baseline y diagnóstico | T1–T10 | **10 `cerrado`** |
| **1** · los cuatro bugs | T11–T22 | **3 `falsado`** (bugs 1-3) + **1 `confirmado`** (bug 4, especificado) |

**Detalle en [`fase-0-closures-v83.md`](fase-0-closures-v83.md).**

## 6 · El bloque del T64

```
[HECATE v4.3.2 — 10/64 tickets cerrados o falsados en esta ronda (0 prohibidos)
 PREMISA: superioridad por construccion (suma + intersticio) — VIVA, no refutada
 BUG RAIZ: composicion (supervivientes = 1 de 3) — CONFIRMADO
 BUGS DECLARADOS Y FALSADOS: coste bajo, Specialist iguales, juez mide acuerdo
 ERRATA: v4.3.1 "coherencia peor que azar" era artefacto del instrumento (R98)
 METRICA COHERENCIA: usadas/consultadas (suelo 1/3) -> supervivientes/consultadas (suelo 0)
 COMPOSICION: implementada (consenso numerico, textual y union corroborada) — sube el eje, NO la cobertura
 COSTE DE COMPONER: 0 tokens, 0 generaciones
 EJES DE MANIFESTACION (2 bancos ciegos, control negativo):
   capacidad:        0,4444 / 0,5714  (parcial) — cuello: AGREGACION
   cobertura/coste:  0,4205 / 0,5207  (no)      — cuello: COORDINACION
   coherencia:       0,5500 / 0,4389  (parcial) — cuello: POOL (no converge)
   versatilidad:     0,0000 / 0,0000  (no)      — cuello: AGREGACION
 R93: NO CUMPLE (38,8 % y 30,0 % frente al 50 %) | R38: NO CUMPLE (-4,03)
 PAPER: v4.4.0-draft con errata publicada | HARDWARE: 0 % | BACKLOG: 7/15]
```

## 7 · La lectura

> **Se retracta una cifra y no se sube ninguna otra.** El `v4.3.1` dijo «el tejido usa su cómputo peor
> que el azar»; era el instrumento midiendo redundancia. Lo que queda demostrado es peor para el
> tejido: **consulta tres células, usa una y paga las tres**, con **0,42×** la cobertura del router.

Y una cosa buena, pequeña y verdadera: **componer cuesta cero**. Lo que no sube es el acierto, porque
**corroborar no es sintetizar** — y sintetizar cuesta una generación que esta ronda no ha pagado.

**Ningún veredicto cierra la línea.**
