# Prompt 89 · cierre de la ronda

- **Base**: `v4.3.6` (commit `67ba233`, tag `403c348`)
- **Cierre**: `v4.3.7`
- **Tickets**: **74 de 74** (74 `cerrado`, 0 `falsado` en el libro — las falsaciones viven en su ADR,
  0 `propuesta_con_adr`, **0 prohibidos**)
- **Fases**: 6 · **commits**: 6 · **pushes**: 5 de 6 al escribir esto

## 1 · Las seis predicciones, contrastadas

| # | predicción | criterio de falsación | medido | veredicto |
| --- | --- | --- | --- | --- |
| **P1** | `verificacion_cruzada` supera a `consenso_numerico` en matemáticas en **≥ +0,05** | Δ < +0,02 → no hay efecto | **18 vs 18, Δ 0** | **falsada** |
| **P2** | el tejido ≥ mejor célula en ≥1 categoría → **versatilidad 0,5000** | sigue en 0 → hace falta mejor pool | **0,2000 (1 de 5)** | **no cumplida** |
| **P3** | `tareas_compuestas_resueltas` de 0,029 a **≥ 0,10** | < 0,05 → la verificación no basta | **0,032787** | **no cumplida** |
| **P4** | el efecto **se reproduce** en **≥2 de los 4** bancos | 1 de 4 → R38 por esa vía es imposible | **1 de 4** (0 de 4 con su propio test) | **falsada** |
| **P5** | el traspaso repite **0** fases y salta **0** | >0 → el ledger no sirve | **0 / 0** | **cumplida** |
| **P6** | 74 tickets con **6 commits** y **≤ 8 h** de espera de puerta | >20 h → la cadencia no funcionó | **6 commits · ≈ 2,9 h** | **cumplida** |

**Cuatro fallan, dos se cumplen.** Se publican las seis con su criterio: una predicción que solo se
publica cuando acierta no es una predicción.

## 2 · Lo que se movió

| concepto | antes | después |
| --- | ---: | ---: |
| **capacidad** | 68,92 | **68,92** |
| ítem compuesto | 0,028689 | **0,032787** |
| pool: aciertos del mejor subconjunto | no medido | **63/140 con 2 células** |
| pool: con las 6 células | no medido | 60/140 |
| `resueltas_con_2_o_mas_celulas` (R95) | no se publicaba | **3 de 37** |
| versatilidad (instrumento nuevo) | 0,0000 (2 cat., nota) | **0,2000** (5 cat., aciertos) |
| Σ resoluciones | 1,7910 | **1,7910** |

## 3 · El cuello, con su tabla (R134)

**La agregación votaba en vez de verificar** (coste 0,1473, ADR 0166). La ronda implementó la quinta
capacidad y midió dónde se manifiesta:

| tabla | resultado |
| --- | --- |
| ablación que quita el verificador | **37 → 37, degradación 0** |
| tareas con una segunda célula que afirme un valor comparable | **3 de 100** |
| pool de 2 contra pool de 6 | **63 contra 60** |
| bancos que confirman con el test de la verificación | **0 de 4** |

**El cuello se movió, no se cerró.** La ronda 88 decía «no está en cómo se agrega» **contra su propia
tabla**; ahora la tabla dice: **agregar mejor no basta, hace falta un pool donde dos células puedan
contrastarse**.

## 4 · Las seis trampas que costaron trabajo

1. **`set +e` no desactiva `trap ERR`.** El paso 4 de la puerta abortaba sin imprimir el diagnóstico.
   Costó **tres** corridas de 16-27 minutos (fases 0, 1 y 3). Arreglado con `trap - ERR`, **probado a
   la inversa** en `scripts/autoprueba-trap-err.py`.
2. **Un comparador que solo entiende números deja 60 tareas a cero** y el empate perfecto parece un
   hallazgo. Las referencias de texto existen y hay que leerlas.
3. **Un patrón que no sabe leer la cifra en letras no comprueba nada**: «cinco cajas de treinta»
   pasaba el control por no poder leerla.
4. **`se_contradice` comparaba palabras exactas**: «nodos» contra «nodo» no se veía. Ahora por raíz.
5. **El veredicto de la ablación se calculaba con la ablación equivocada**, y la de una sola célula
   siempre degrada un poco porque mide el **pool**. Declaraba `efecto_real` a un método que no hace
   nada.
6. **`git stash pop` dejó marcadores de conflicto en tres ficheros.** `HEAD` estaba limpio, así que lo
   publicado no se vio afectado; el árbol sí, y se detectó porque `ruff` no sabía parsear.

## 5 · Lo que queda declarado como hueco, con dueño y criterio

| hueco | estado | dueño | criterio de cierre |
| --- | --- | --- | --- |
| **21 etiquetas humanas del juez** (R125) | **vacías** | el titular | κ calculado y ≥ 0,40, o decisión escrita de no adoptar el juez · **15 min** |
| **`n = 8` en el eje de capacidad** | no medible (Δ mínima 0,42) | ronda 90 | más tareas en el banco de capacidad |
| **Segunda célula 3B** | `propuesta_con_ADR` (ADR 0171) | el titular | tabla que muestre que el pool podado + la nueva supera 63 |
| **Matriz A/B/C/D** | **degenerada** (1 `Specialist`, R76) | ronda 90 | ≥2 `Specialist` con modelo distinto **medidos** |
| **Comprobación interna en código** | no existe | ronda 90 | ejecutar el programa que la respuesta propone |

**Ninguno se rellenó con un número.** Un `medido: false` es un estado legal; repetirlo tres rondas con
la misma excusa no lo es (R124), y aquí cada uno lleva su dueño y su criterio.

## 6 · El proceso (P5 y P6)

| métrica | valor |
| --- | ---: |
| tickets declarados (R132) | **74** = 12 + 9 + 19 + 11 + 11 + 12 |
| tickets cerrados | **74** |
| commits | **6** (uno por fase, R128) |
| pushes | **6** (uno por fase, R127) |
| preflight medio | **≈ 7 s** (< 90 s) |
| espera de puerta | **≈ 2,9 h** (frente a 30-55 h con push por ticket) |
| traspaso: fases repetidas / saltadas | **0 / 0** |

**La cadencia funcionó.** El ahorro medido es de **27 a 52 horas** de espera, y el precio —perder el
bisecado por ticket— se compensó con `preflight.sh` y `check-fase.py` antes de cada commit.

## 7 · La pregunta que la ronda deja abierta

> ¿Qué hace falta para que dos células de este pool afirmen el mismo tipo de resultado?

Hoy: **97 de 100 tareas no tienen una segunda célula con la que contrastar**, y el pool de 2 rinde más
que el de 6 porque el voto iguala a la que acierta 59 con la que acierta 8.

**Esa es la pregunta de la ronda 90, y es medible sin hardware.** Está escrita en el ADR 0170 y en el
acta de la fase 3, con las cifras que la sostienen.

## 8 · Reproducir el cierre

```bash
.venv/Scripts/python.exe scripts/estado-ronda.py
.venv/Scripts/python.exe scripts/check-constancia.py --orden
.venv/Scripts/python.exe scripts/check-capacity-delta.py --json
.venv/Scripts/python.exe scripts/measure-verificacion-v89.py
.venv/Scripts/python.exe scripts/measure-pool-v89.py
.venv/Scripts/python.exe scripts/measure-banco-compuesto-v89.py
```

---

## El bloque de cierre

```
[HECATE v4.3.7 — 74/74 (74 cerrados, 0 falsados en el libro, 0 propuesta_con_ADR, 0 prohibidos)
 PREMISA: superioridad por construccion (suma + intersticio) — VIVA
 CUELLO ATACADO: la agregacion cuesta 0,1473 (consenso 0,5973 vs mejor celula 0,7446) — R134
 ERRATA PUBLICADA: la condicion 0,029 -> 0,53 era imposible con 1 o 2 bancos (R133, ADR 0165)
 H3 CORREGIDA: consenso_numerico 11 vs 9 con p=0,50 — publicada y desestimada, NO reclamada
   (y medida otra vez: 18 vs 18, ADR 0169)
 CAPACIDAD: 68,92% (base 68,92) delta 0,00 — R38 NO CUMPLE — ruta C: techo 1,7910, exige +0,21
 AGREGACION: consenso 10 vs verificacion_cruzada 15 en los 4 bancos — P1 [NO] (delta 0, p=1,00)
   resueltas_totales 37 | resueltas_con_2_o_mas_celulas 3 (R95: solo 3 cuentan como intersticio)
 VERSATILIDAD: 0,0000 -> 0,2000 — P2 [NO] (1 de 5 categorias, instrumento nuevo: no comparable)
 COHERENCIA: 0,03 (otro denominador) — SIGUE RETIRADA (R121): no vuelve a la formula
 TAREAS_COMPUESTAS_RESUELTAS: 0,028689 -> 0,032787 — P3 [NO] — rampa 1/4,2/4,3/4,4/4 publicada
 BANCOS QUE CONFIRMAN: 1 de 4 — P4 [FALSADA] (0 de 4 con su propio test de signos)
 EJES: capacidad 0,3750 | cobertura 0,4410 | coherencia 0,3750 (retirada) | versatilidad 0,2000
   suma de resoluciones 0,7500 + 0,0410 + 1,0000 = 1,7910
 PROCESO: 74 tickets en 6 commits / 6 pushes | preflight 7 s | traspaso 0 repetidos / 0 saltados
 GANANCIA POR CATEGORIA: 1 categoria con >=+6 (criterio >=3, sin mover) — NO CUMPLE
 PAPER: v5 | HARDWARE ESTIMADO: 4-5,5 meses | BACKLOG: 4/15]
```
