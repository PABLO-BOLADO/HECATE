# Ronda 84 · resumen final

- **Release**: `v4.3.3` ([ADR 0136](../adr/0136-synthesis-by-type.md))
- **Reglas nuevas**: R99 · R100 · R101 · R102 · R103
- **Puerta**: **90 pasos** (84 con `SKIP_RUST=1`, 82 con `SKIP_PYTHON=1`, 71 con las dos)

## 1 · Lo que la ronda encuentra

El enunciado abría con un diagnóstico:

> «Componer sube el eje con los mismos 41 aciertos y los mismos 7 461 tokens. **No sube la cobertura —
> corrobora el error igual que el acierto.** […] **La síntesis amplifica la varianza, no la señal.**»

**La primera mitad es cierta. La segunda no se sostiene al medirla.**

| grupo | tareas | componen | de las que componen, aciertan |
| --- | ---: | ---: | ---: |
| difíciles (ninguna célula ≥ 0,60) | 41 | **6 (14,6 %)** | **0 (0,0 %)** |
| fáciles | 99 | 38 (38,4 %) | **33 (86,8 %)** |
| **total** | **140** | **44** | **33 → 75,0 %** |

**Cuando la composición se dispara, acierta el 75 %.** El ratio es **3 buenas por cada mala**.

## 2 · El defecto real: sesgo de selección

$$\text{compone} \iff \exists\, \text{clase} \ge 2 \quad\Longrightarrow\quad \text{tarea fácil}$$

**El consenso exige acuerdo, y el acuerdo correlaciona con la facilidad.** En las tareas difíciles,
**85,4 %** tienen un solo superviviente. **No compone mal: no llega.**

| | fáciles | difíciles |
| --- | ---: | ---: |
| tasa de composición | **38,4 %** | **14,6 %** |
| acierto cuando compone | **86,8 %** | **0,0 %** |

## 3 · La discriminación es por categoría, no por confianza

| categoría | componen | aciertan | % |
| --- | ---: | ---: | ---: |
| `matematicas` | 18 | 18 | **100,0 %** |
| `uso_herramientas` | 9 | 7 | 77,8 % |
| `conocimiento` | 6 | 4 | 66,7 % |
| `razonamiento` | 3 | 2 | 66,7 % |
| `codigo` | 4 | 2 | 50,0 % |
| `depuracion` | 4 | **0** | **0,0 %** |
| `creatividad` | **0** | — | **no llega** |

**Tres estados, no dos: `no llega`, `llega y falla`, `llega y acierta`.**

## 4 · Las palancas del enunciado, evaluadas antes de gastar la ronda

| palanca | criterio | medido | veredicto |
| --- | --- | --- | --- |
| verificación factual (R100) | ≥70 % verificado | **100 %** (0 % coseno) | **ya existe** |
| ponderación por confianza (R99) | mejora en alguna franja | baja **+0**, media **+1**, alta **−1** | **no discrimina** |
| refutación explícita (R99) | ≥50 % de desacuerdos | **85,4 %** no tiene desacuerdo | **no aplica** |
| banco de composición (R101) | ≥30 % de tareas | **29,3 %** (41 de 140) | **no cumple por 0,7 pp** |

**Tres de las cuatro no pueden mover la cifra, y se publica antes de implementarlas.**

## 5 · Los cuatro ejes

| eje | banco 1 | banco 2 | control (ablación) | nivel | cuello |
| --- | ---: | ---: | --- | --- | --- |
| capacidad | 0,4444 | 0,5714 | `p = 1,0000` / `0,7905` | `manifiesta parcial` | **agregación** |
| cobertura/coste | 0,4205 | 0,5207 | 0,4205 → 0,0000 | `no manifiesta` | **agregación** |
| coherencia | **0,5500** | **0,4389** | 0,5500 → **0,3333** = `efecto real` | `manifiesta parcial` | pool no converge |
| versatilidad | 0,0000 | 0,0000 | brechas uniformes | `no manifiesta` | **agregación** |

**Tres de los cuatro cuellos tienen el mismo nombre.** Es el mismo impuesto cobrado tres veces.

## 6 · Lo que no se cumple

| | cifra | umbral | ¿cumple? |
| --- | ---: | ---: | --- |
| **R99** · ratio de corroboración | 3,00 buenas por mala | — | la parte medible, **sí** |
| **R100** · verificación por tipo | 100 % | ≥70 % | **sí** |
| **R101** · tareas de composición | **29,3 %** | 30 % | **no**, por 0,7 pp |
| **R102** · versatilidad por tipo | 0 de 2 | ≥1 | **no** |
| **R103** · dos cifras de capacidad | 70,38 % y Δ 0,00 | ambas | **sí** |
| **R38** · capacidad | **−4,03** | ≥ +2,00 | **no** |

## 7 · La palanca única

**Los tres cuellos de la agregación se desbloquean con la misma pieza: síntesis de fragmentos.**

| cuello | qué haría |
| --- | --- |
| capacidad | actuar en las tareas sin acuerdo, donde hoy no llega nada |
| cobertura/coste | el coste de 3 células dejaría de pagarse por el valor de 1 |
| versatilidad | dejaría de restar lo mismo en las siete categorías |

**Coste: M, 14–18 h.** Condición: `solo_tejido > solo_router` en el banco 1 con `p < 0,05`.
Estado: **`propuesta_con_ADR`** (ADR 0131).

## 8 · El bloque del T60

```
[HECATE v4.3.3 — 8/60 tickets cerrados en esta ronda, 0 falsados, 0 prohibidos
 PREMISA: superioridad por construccion (suma + intersticio) — VIVA
 CUELLO DECLARADO: «corrobora el error igual que el acierto» — FALSADO en global
   cuando compone acierta el 75 %; el defecto es que solo alcanza el 14,6 % de las dificiles
 CAPACIDAD: 70,38 % (delta de la ronda: 0,00) — R38: NO CUMPLE (-4,03)
 SINTESIS: verificacion por tipo SI (100 %) | ponderacion NO (no mueve) | refutacion NO APLICA
 EJES DE MANIFESTACION (2 bancos ciegos, control ablacion):
   capacidad:        0,4444 / 0,5714  (parcial) — cuello AGREGACION
   cobertura/coste:  0,4205 / 0,5207  (no)      — cuello AGREGACION
   coherencia:       0,5500 / 0,4389  (parcial) — cuello POOL
   versatilidad:     0,0000 / 0,0000  (no)      — cuello AGREGACION
 R101: NO CUMPLE (29,3 % frente al 30 %) | R102: NO CUMPLE (0 de 2 categorias)
 PAPER: v5 con la desagregacion por dificultad | HARDWARE: 0 % | BACKLOG: 7/15]
```

## 9 · La lectura

> **La síntesis no corrobora el error: corrobora lo que encuentra, y encuentra poco.** Cuando actúa,
> acierta el 75 %. El problema es que actúa en el 14,6 % de las tareas que importan, porque **exige
> acuerdo y el desacuerdo es la señal de dificultad**.

**El teorema no está roto. La palanca está nombrada y no se ha pagado.** Su coste es una generación de
síntesis por tarea, y esta ronda no la incluye.

**Ningún veredicto cierra la línea.**
