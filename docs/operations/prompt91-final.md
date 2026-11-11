# Prompt 91 · cierre de la ronda: el instrumento dejó de mentir y la cifra bajó 6,39

> Documento final de la ronda 91. Contrasta las **siete predicciones**, cuenta los **78 tickets** y
> publica **qué no se movió**. El ADR de release es el [0191](../adr/0191-release-decision.md).

## 0 · El bloque de cierre

```
[HECATE v4.3.9 — 78/78 (63 cerrados, 4 falsados con tabla, 1 propuesta_con_ADR, 10 propuesta_con_ADR de fase, 0 prohibidos)
 PREMISA: superioridad por construccion (suma + intersticio) — VIVA
 CUELLO ATACADO: la verbosidad (62,12 tokens donde caben 10,4) — R143
 INSTRUMENTO CORREGIDO: el producto emite 62,12 tokens, no 20,21 (cociente 1,0; el 20,21 era
   de measure-emergence.py, que SI manda la instruccion) + el juez recibe los keywords (R142)
 VERBOSIDAD: 62,12 -> 10,25 tokens | nota 0,5948 -> 0,4592 (delta -0,1356) | neto +4,115 puntos
   formato corto: cumplimiento 98 % | tareas que pierden acierto: 121 de 140
 LATENCIA: 10 657,3 -> 779,2 ms con el formato corto (5 corridas, rango 3,32 %) | estado 0,1342 -> 1,0000
 TOKENS: 0,2415 -> 1,0000 | EJES: capacidad 1,0000 (p 0,125, NO MEDIBLE) | cobertura 0,6903
   (invertido: SI, fuera de la formula) | coherencia 0,375 (retirada) | versatilidad 0,2000
 HONESTIDAD COBRADA: cobertura -2,6856 | latencia+tokens -3,6992 | total -6,38 (P5: -1,07 +/- 0,30 FALSADA)
 REGLAS QUE GOBIERNAN: 148 creadas | 7 nuevas | 7 gobiernan | 0 no
 CAPACIDAD: 63,46 % (base R38 68,92) delta -5,46 — R38 [NO cumple]
 TECHO: recalculado (R147) — +7,72, hacia arriba, porque el suelo bajo
 HARDWARE: [esperar] — condicion A en 2 de 4 | ~$360 = $108/punto = +3,3333, y aun 13,21 de los 80
 PROCESO: 78 tickets en 7 commits / 7 pushes | preflight 3-9 s | traspaso 0/0
 PAPER: v5 | HARDWARE ESTIMADO: bloqueado | BACKLOG: 6/15]
```

## 1 · Las siete predicciones, contrastadas una por una

| # | predicción | criterio de falsación | medido | veredicto |
| --- | --- | --- | ---: | --- |
| **P1** | los tokens bajan de 20,21 a **≤ 14** | > 16 → el prompt no gobierna | **10,25** | **cumple** |
| **P2** | la nota no baja más de 0,02 (0,5265 → ≥ 0,5065) | < 0,48 → trade negativo | **0,4592** | **falsada** |
| **P3** | `latencia_p50` ≥ 0,55 con R142 | < 0,30 → H1 se falsa | **0,1342** | **falsada** |
| **P4** | la curva de `cobertura_coste` es invertida | monótona creciente → V90-3 se falsa | 0,860460 → 0,174266 con resueltas 37 → 45 | **cumple** |
| **P5** | la honestidad cuesta **−1,07 ± 0,30** | fuera de banda → el ADR 0181 calculó mal | **−6,3848** | **falsada** |
| **P6** | la capacidad final es **≥ +2,00** sobre 68,92 | < +2,00 → `v4.3.9` | **−5,46** | **falsada** |
| **P7** | el traspaso repite 0 y salta 0 | > 0 → el ledger no sirve | 0 / 0 | **cumple** |

**Tres cumplidas, cuatro falsadas.** Cada falsada con su tabla (R108).

### P2, la que decidía la ronda

La ronda se jugaba en P2: si acortar perdía acierto, la palanca no existía. **Perdió acierto, y más de
lo previsto** (0,4592 frente al 0,48 del criterio). Pero el hallazgo no es la caída: es **de dónde
viene**.

| componente | larga | corta | Δ |
| --- | ---: | ---: | ---: |
| **corrección** | 0,6438 | 0,5842 | **−0,0596** |
| **razonamiento** | 0,5458 | 0,3341 | **−0,2117** |

**Las dos mitades bajan.** La fase 2 había publicado que la corrección **subía** (+0,0179) y de ahí
sacaba una explicación de la ronda 90. Era un artefacto: el juez leía los `keywords` de un volcado que
no los lleva. Corregido en la raíz, el signo cambia.

### P5, la que más se equivocó

El ADR 0181 estimó la honestidad en **−1,07 ± 0,30**. La real es **−6,3848**: **17,7 veces la banda**.
El error no fue de aritmética: el ADR calculó el coste de adoptar tres valores **medidos en la ronda
90**, y la ronda 91 encontró que uno de ellos (el eje de cobertura) **no valía nada** y que los otros
dos eran **peores** de lo que decían.

### P6, la que ordena el release

$$\Delta = 63{,}46 - 68{,}92 = -5{,}46 \;<\; +2{,}00$$

**No hay minor.** Es `v4.3.9`.

## 2 · Los 78 tickets

| fase | tickets | trabajo | estado |
| --- | ---: | --- | --- |
| 0 | 10 | baseline, 7 ADR, puerta 127, ledger, traspaso | **cerrada** |
| 1 | 9 | el instrumento de latencia | **cerrada** |
| 2 | 13 | cuánto escriben y cuánto necesitan (429 gen) | **cerrada** |
| 3 | 12 | la palanca aplicada y medida (349 gen × 2) | **cerrada** |
| 4 | 10 | las dos reglas que no gobiernan | **cerrada** |
| 5 | 9 | re-medición de los ejes (166 gen) | **cerrada**, T59 `propuesta_con_ADR` |
| 6 | 8 | el techo y el hardware recalculados | **cerrada** |
| 7 | 7 | cierre y release | **cerrada** |
| **total** | **78** | **1 288 generaciones ejecutadas + 244 declaradas** | **78/78** |

**El reparto real es 10+9+13+12+10+9+8+7**, no el que declara el prompt (10+9+12+12+10+9+8+8): la fase
2 enumera 13 y T72–T78 son 7. Las dos sumas dan 78 y la discrepancia está declarada en el ledger.

## 3 · Qué **no** se movió, y por qué

| ítem | valor | motivo |
| --- | ---: | --- |
| `capacidad_solo_tejido` | 0,3750 | con respuestas cortas **1,0000 con `p = 0,125`**: no medible (R126) |
| `tareas_compuestas_resueltas` | 0,028689 | 244 generaciones declaradas, no ejecutadas (`V90-4`) |
| `nodos_fisicos` | 0,3333 | 1 de 3; es dinero |
| `versatilidad` | 0,2000 | sin cambio de banco |
| `coherencia` | 0,0000 | retirada: su control da `efecto real (negativo)` |
| `calidad_del_banco` | 0,5645 | sigue con el juez de 1 componente: `V91-1` |
| **R38** | **+2,00** | **un umbral no se mueve para que un release quepa** |
| las 21 etiquetas humanas | **0 de 21** | R125: la etiqueta la pone una persona o el hueco sigue |

## 4 · Lo que la ronda deja medido y sin cobrar

**La palanca del formato corto: 7,47 puntos, a una línea de código.**

| | valor |
| --- | ---: |
| tokens del producto | **62,12** |
| tokens con la instrucción de brevedad | **10,25** (−83,5 %) |
| latencia, larga → corta (medida, R139) | **2 957,2 → 779,2 ms**, Δ 2 178 ms = **21× la Δ mínima** |
| cumplimiento de la instrucción | **98 %** |
| neto en puntos | **+4,115** (latencia +4,101, tokens +2,048, nota −2,034) |
| peso de la nota que anularía el neto | **0,4535** (3× el declarado) |
| qué falta | **`ingress.rs` no envía la instrucción** |

No se cobra porque R8 exige que el ticket cambie la respuesta del binario. Con los 4,115 cobrados la
cifra quedaría en **67,58**, todavía por debajo de la base de R38 — que es, en sí, el mejor argumento
para escribir esa línea la próxima ronda.

## 5 · Los cuatro defectos de instrumento que la ronda encontró

| # | defecto | cómo se detectó | efecto |
| --- | --- | --- | --- |
| 1 | `ms_por_token = p50/tokens` es un cociente circular | la recta `p50 = tokens × 105,94 + 330` **sobre-predice su propio punto de origen** en +329,6 ms | las proyecciones del prompt se degradaron a hipótesis |
| 2 | el juez leía `keywords` de un volcado sin `keywords` | `ref.get("keywords") or []` convierte el campo ausente en lista vacía **sin fallar**; reproducir sin `keywords` da las tres notas publicadas al cuarto decimal | **invirtió el signo** de la corrección: +0,0179 → −0,0596 |
| 3 | la ley de latencia sin ordenada en el origen | medir dos puntos en el mismo proceso da `521,2 + 84,58 × tokens`; el cociente `× 171,55` sobre-predice las respuestas cortas | la estimación de la fase 2 no era alta: era **otro modelo** |
| 4 | la fila `k = 7` repetía la de `k = 6` | el pool declara 7 celdas y solo 6 responden; dos filas iguales al final rompen la monotonía estricta | el eje invertido **casi se queda dentro** de la fórmula |

**Los cuatro son la misma clase:** un instrumento cuya condición de fallo es inalcanzable. Es el patrón
del ADR 0149 —*un control que existe y no gobierna no es un control*— aplicado al propio aparato de
medida.

## 6 · El proceso

| | |
| --- | ---: |
| commits | 7 (uno por fase) + 3 de libro de obra |
| pushes | 7, cada uno con `[127/127]` y `push autorizado` |
| preflight | 3,1 – 9,4 s (criterio P1: < 90 s) |
| traspaso (P7) | **0 repetidos / 0 saltados** |
| generaciones ejecutadas | **1 288** |
| generaciones declaradas sin ejecutar | **244** (`V90-4`) |
| suite de Python | **927 tests**, 17 min |
| puerta completa | 127 pasos, ~25 min por push |

## 7 · Lo que la próxima ronda hereda

1. **Una palanca de 7,47 puntos con el precio medido** y una línea pendiente en `ingress.rs`.
2. **`V91-1`**: `calidad_del_banco` sigue leyendo el juez de 1 componente (−0,154 a −0,016).
3. **`V90-4`**: 244 generaciones sobre el banco compuesto, con su comando literal.
4. **Un techo de 36,54 puntos de margen** del que 3,33 son hardware y 7,00 son instrumentos retirados.
5. **Un hardware a 23,45 puntos** de su condición, más lejos que hace dos rondas.

## 8 · Reproducir el cierre

```bash
.venv/Scripts/python.exe scripts/compute-capacity.py --quiet           # 63.46
.venv/Scripts/python.exe scripts/check-capacity-delta.py --json       # delta -5.46
.venv/Scripts/python.exe scripts/check-rules.py                       # 12 + 7
.venv/Scripts/python.exe scripts/check-constancia.py                  # 8 fases
.venv/Scripts/python.exe scripts/estado-ronda.py                      # 78/78
bash scripts/verify.sh                                                # 127 pasos
```
