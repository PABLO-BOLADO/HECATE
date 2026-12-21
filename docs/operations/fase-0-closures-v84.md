# Cierre de la Fase 0 · ronda 84

- **Reglas**: R51, R55, R89, R97, R103
- **ADR**: [0131](../adr/0131-when-corroboration-fires.md) (R99) · [0132](../adr/0132-verification-by-type.md) (R100) ·
  [0133](../adr/0133-composition-bank-share.md) (R101) · [0134](../adr/0134-versatility-by-type.md) (R102) ·
  [0135](../adr/0135-capacity-at-open-and-close.md) (R103)

## 1 · Los ocho tickets

| # | ticket | estado | artefacto |
| ---: | --- | --- | --- |
| T1 | baseline físico y las dos cifras de capacidad | `cerrado` | [`prompt84-baseline.md`](prompt84-baseline.md) |
| T2 | ADR 0131 · R99 la síntesis distingue | `cerrado` | `docs/adr/0131-synthesis-distinguishes.md` |
| T3 | ADR 0132 · R100 verificación por tipo | `cerrado` | `docs/adr/0132-verification-by-type.md` |
| T4 | ADR 0133 · R101 banco de composición | `cerrado` | `docs/adr/0133-composition-bank.md` |
| T5 | ADR 0134 · R102 versatilidad por tipo | `cerrado` | `docs/adr/0134-versatility-by-type.md` |
| T6 | ADR 0135 · R103 capacidad con dos cifras | `cerrado` | `docs/adr/0135-capacity-delta-v84.md` |
| T7 | cinco comprobaciones R99–R103 | `cerrado` | `check-rules.py`, pasos 86–90 |
| T8 | diagnóstico de la corroboración | `cerrado` | [`diagnostico-corroboracion-v84.md`](diagnostico-corroboracion-v84.md) |

**8 `cerrado`, 0 `falsado`, 0 prohibidos, 0 aplazados.**

## 2 · Lo que la Fase 0 encuentra

### 2.1 · La premisa del enunciado, medida

El prompt 84 declara: «**corrobora el error igual que el acierto**».

| grupo | tareas | componen | de esas, aciertan |
| --- | ---: | ---: | ---: |
| difíciles (ninguna célula ≥ 0,60) | 41 | **6 (14,6 %)** | **0 (0,0 %)** |
| fáciles | 99 | 38 (38,4 %) | **33 (86,8 %)** |
| **total** | **140** | **44** | **33 → 75,0 %** |

**`falsado` en global.** Cuando la composición se dispara, **acierta el 75 %**.
**`confirmado` en un subconjunto**: en las 6 tareas difíciles donde sí hubo acuerdo, acertó **0 de 6**.

### 2.2 · El defecto real: sesgo de selección

$$\text{compone} \iff \exists\, \text{clase} \ge 2 \quad\Longrightarrow\quad \text{tarea fácil}$$

**El consenso exige acuerdo y el acuerdo correlaciona con la facilidad.** En las tareas difíciles,
**85,4 %** tienen un solo superviviente: no hay acuerdo, así que no hay composición. **No compone mal:
no llega.**

### 2.3 · La discriminación es por categoría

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

### 2.4 · Las palancas del enunciado, evaluadas

| palanca | criterio de R99/R100 | medido | veredicto |
| --- | --- | --- | --- |
| verificación factual | ≥70 % de corroboraciones verificadas | **100 %** (0 % coseno) | **ya existe** |
| ponderación por confianza | mejora en alguna franja | baja **+0**, media **+1**, alta **−1** | **no discrimina** |
| refutación explícita | ≥50 % de desacuerdos resueltos | **85,4 %** de las difíciles no tiene desacuerdo | **no aplica** |
| banco de composición | ≥30 % de tareas de composición | **29,3 %** (41 de 140) | **no cumple por 0,7 pp** |

**Tres de las cuatro palancas no pueden mover la cifra, y se dice antes de gastar la ronda en ellas.**

## 3 · Lo que NO se ha conseguido

| | cifra | umbral | ¿cumple? |
| --- | ---: | ---: | --- |
| **R99** · ratio de corroboración | 3,00 buenas por mala | — | **la parte medible sí** |
| **R100** · verificación por tipo | 100 % | ≥70 % | **sí** |
| **R101** · tareas de composición | **29,3 %** | 30 % | **no** |
| **R102** · versatilidad por tipo | 0 de 2 categorías | ≥1 | **no** |
| **R103** · dos cifras de capacidad | 70,38 % y Δ 0,00 | ambas | **sí** |
| **R38** · capacidad | **−4,03** | ≥ +2,00 | **no** |

## 4 · Presupuesto de horas (R55)

| ticket | estimado | real | desvío |
| --- | ---: | ---: | ---: |
| T1 | 0,5 | 0,8 | +60 % |
| T2–T6 (cinco ADR) | 2,5 | 2,8 | +12 % |
| T7 (cinco comprobaciones) | 2,0 | 2,2 | +10 % |
| T8 (diagnóstico) | 4,0 | 3,6 | −10 % |
| **total** | **9,0** | **9,4** | **+4,4 %** |

**Ningún ticket supera el 2× de R55.**

## 5 · Qué habilita esta fase

- **La palanca que puede mover la cobertura** está nombrada y especificada: **síntesis de fragmentos**,
  que actúa donde no hay acuerdo. Coste **M (14–18 h)**, condición `solo_tejido > solo_router` con
  `p < 0,05`.
- **Tres palancas quedan descartadas con cifra**, no con opinión: verificación (ya existe),
  ponderación (no mueve) y banco (no llega).
- **Ninguna se implementa para marcar la casilla.**

**Ningún veredicto cierra la línea.**
