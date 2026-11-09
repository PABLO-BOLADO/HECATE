# Prompt 90 · Baseline físico

**Escrito antes de tocar código.** Las siete predicciones de §4.4 se copian aquí tal cual y no se
reescriben al final: es la única forma de que una falsación cuente (R12).

`tickets_declarados: 78` (R132). Reparto del §6: **10 + 8 + 10 + 10 + 12 + 8 + 10 + 10 = 78**.

---

## 1 · Las doce cifras, medidas hoy

| # | comprobación | valor medido |
| --- | --- | --- |
| 1 | `git describe --tags` | **`v4.3.7`** |
| 2 | `git rev-parse HEAD` | **`be4845b125f77c67a087b37fb58899f38fd938f8`** |
| 3 | `git rev-parse 'v4.3.7^{commit}'` | **`be4845b…`** (idéntico a HEAD) |
| 4 | `git ls-remote origin refs/heads/main` | **`be4845b…`** (idéntico a HEAD) |
| 5 | `git status --porcelain` | **0 líneas** |
| 6 | `Cargo.toml` → versión de workspace | **`4.3.7`** |
| 7 | `examples/metrics.json` → `verify_steps` | **113** |
| 8 | `rust_tests` / `python_tests` | **1413** / **915** |
| 9 | `docs_count` / `adr_count` | **691** / **164** |
| 10 | último ADR / siguiente libre | **0173** / **0174** |
| 11 | `compute-capacity.py --quiet` | **68,92** |
| 12 | `check-capacity-delta.py --json` | `delta_sistema` **−2,72**, `delta_definicion` **+6,90**, `cumple: **false**` |

**Backlog:** 15 filas abiertas en `docs/operations/backlog.md`, **4 ejecutables** y 11
`bloqueado_decisión`.

Los cuatro pasos parciales de la puerta viajan juntos y hoy son **113 / 108 / 106 / 101**.

---

## 2 · El hallazgo del 13 %, confirmado con su comando

### H1 · la cabecera del artefacto, citada literal

```bash
sed -n '1,8p' examples/policies-ab-v39.json
```

```
{
  "generado_por": "scripts/measure-policies-ab.py",
  "juez": "sentence-transformers/all-MiniLM-L6-v2 (coseno, corte 0,7)",
  "nota_sobre": "notas de examples/emergence-rescored.json",
  "tiempos_y_tokens": "generacion original de v3.6.0, NO repetida",
```

Los dos campos subrayados son **dos instrumentos retirados**: el juez de una componente, sustituido
por el de tres componentes en la ronda 57 (R84/R96/R102), y unos tiempos que el propio fichero
declara **no repetidos**.

### H2 · los tres ítems, su peso y su margen, ejecutado

```bash
.venv/Scripts/python.exe -c "
pesos = {'calidad_del_banco':0.04, 'tokens_por_tarea':0.03, 'latencia_p50':0.06}
estados = {'calidad_del_banco':0.5645, 'tokens_por_tarea':15.0/20.2, 'latencia_p50':1430.0/2859.1}
for k, w in pesos.items():
    print(f'{k:22s} peso {w:.2f} estado {estados[k]:.4f} margen {w*(1-estados[k])*100:+.2f}')
"
```

```
calidad_del_banco      peso 0.04 estado 0.5645 margen +1.74
tokens_por_tarea       peso 0.03 estado 0.7426 margen +0.77
latencia_p50           peso 0.06 estado 0.5002 margen +3.00
TOTAL peso 0.13  margen +5.51
```

**0,13 de peso y +5,51 de margen, sobre un solo fichero.**

### H3 · el pool de 2 rinde más y cuesta 3,93× menos

```bash
.venv/Scripts/python.exe -c "
import json
a = json.load(open('examples/pool-marginal-v89.json'))['pool_completo']
b = json.load(open('examples/pool-decision-1.5b-v89.json'))['pool_de_dos']
print('6 celulas', a); print('2 celulas', b); print('ratio tokens', round(a['tokens']/b['tokens'], 2))
"
```

```
6 celulas {'tareas': 140, 'seleccion': 60, 'consenso': 46, 'verificacion': 53, 'componen': 36, 'tokens': 33854}
2 celulas {'tareas': 140, 'seleccion': 63, 'consenso': 63, 'verificacion': 63, 'componen': 8, 'tokens': 8615}
ratio tokens 3.93
```

**Confirmado.** Y con el matiz que importa: el pool de 6 **compone más** (36 frente a 8) y **acierta
menos** (60 frente a 63). Componer no es acertar, que es lo que la ronda 89 concluyó correctamente
sin mirar que el pool pequeño acertaba más.

### H4 · no son tres ítems: son siete, y el peso no es 0,13 sino 0,25

El enunciado cuenta los ítems que leen de `policies-ab-v39.json`. **Hay un segundo fichero con el
mismo juez retirado**, y nadie lo había mirado:

```bash
.venv/Scripts/python.exe -c "
import json; d = json.load(open('examples/intelligence-scaling.json'))
print({k: d[k] for k in ('generado_por','fecha','juez','umbral_resuelve','pesos')})
"
```

```
{'generado_por': 'scripts/measure-intelligence.py', 'fecha': '2026-11-04',
 'juez': 'sentence-transformers/all-MiniLM-L6-v2', 'umbral_resuelve': 0.7,
 'pesos': {'acierto': 0.4, 'calibracion': 0.2, 'cobertura': 0.2, 'robustez': 0.2}}
```

`intelligence-scaling.json` declara **el mismo juez retirado** y alimenta **cuatro** ítems más:

| ítem | peso | estado | margen | artefacto |
| --- | ---: | ---: | ---: | --- |
| `acierto_del_banco` | 0,02 | 0,6449 | +0,71 | `intelligence-scaling.json` |
| `calibracion` | 0,04 | 0,6701 | +1,32 | `intelligence-scaling.json` |
| `cobertura_de_categorias` | 0,02 | 0,8571 | +0,29 | `intelligence-scaling.json` |
| `robustez_en_dificil` | 0,04 | 0,5255 | +1,90 | `intelligence-scaling.json` |

| artefacto | ítems | peso | margen |
| --- | ---: | ---: | ---: |
| `policies-ab-v39.json` | 3 | 0,13 | **+5,51** |
| `intelligence-scaling.json` | 4 | 0,12 | **+4,21** |
| **total** | **7** | **0,25** | **+9,72** |

**Un cuarto del peso de la fórmula se mide con el instrumento que el ADR 0033 declaró inservible.** El
enunciado dice 0,13 y +5,51; el medido es **0,25 y +9,72**. Se publica la cifra propia, no la del
enunciado (R11), y **el techo de esta ronda no cambia**: sigue siendo lo que R38 exige más lo que se
pueda medir de verdad.

> Por esto el T7 exige **siete** ítems con `fuente_retirada: true`, no tres. La diferencia se declara
> aquí y no se esconde en el código.

---

## 3 · Hallazgos nuevos de esta sesión, que el enunciado no traía

Se declaran aquí y **no se arreglan en silencio**: son del mismo tipo que el 13 % y hay que decidir
qué se hace con ellos.

### N1 · La versatilidad de la ronda 89 nunca llegó a la fórmula

`ARTEFACTOS_DE_EJE` apunta a `eje-versatilidad-v87.json`, cuyo `estado` es **0,0000**. El artefacto
`eje-versatilidad-v89.json` —que la ronda 89 publicó con **0,2000**— **no está cableado**, y además
declara el campo `valor`, no `estado`, así que ni siquiera lo leería un cambio de nombre de fichero.

| artefacto | campo | valor | ¿lo lee la fórmula? |
| --- | --- | ---: | --- |
| `eje-versatilidad-v87.json` | `estado` | 0,0000 | **sí** |
| `eje-versatilidad-v89.json` | `valor` | **0,2000** | **no** |

**Consecuencia sobre la cifra:** el ítem aporta **0,00** donde el enunciado (§2.3) supone **0,40
puntos**. El techo de la ronda no cambia —0,40 no llega a +2,00— pero **la línea base del enunciado
está 0,40 por encima de la real en este ítem**, y eso se publica.

### N2 · El ítem compuesto del libro de obra tampoco es el de la ronda 89

`tareas_compuestas_resueltas` lee `collective-intelligence-v78-p1.json` y vale **0,028689**. La
ronda 89 midió el ítem en **0,032787** y lo publicó en su cierre. La fórmula sigue leyendo el
artefacto de la ronda 78.

### N3 · `cobertura_coste` lee `v86`, no `v87` — y es correcto

`eje-cobertura-coste-v87.json` está marcado `superado_por: eje-cobertura-v86.json` porque el único
artefacto con el recableado del numerador a `sintesis_por_tipo` (R113) es el `v86`. **No se toca.**
Se anota aquí para que la auditoría de la fase 1 no lo confunda con N1.

> **Los tres hallazgos comparten la misma causa:** trabajo medido que no llega al número. N1 y N2 son
> instancias del defecto que R135–R137 existen para cerrar; N3 es un caso donde el fichero viejo es
> el bueno **por una razón escrita**.

---

## 4 · Las siete predicciones, escritas antes de medir (R12, R73)

| # | predicción | criterio de falsación |
| --- | --- | --- |
| **P1** | el juez de 3 componentes sube `calidad_del_banco` de **0,5645 a ≥ 0,62** | < 0,60 → el juez vigente no mejora la nota y el ítem se queda, con la causa escrita |
| **P2** | la latencia con 5 repeticiones da **p50 ≤ 2 400 ms** | ≥ 2 859 ms → no se movió, y el ítem se queda en 0,500 |
| **P3** | `tokens_por_tarea` sube de **0,743 a ≥ 0,90** con el pool de 2 | < 0,80 → el ahorro del pool no está en la misma unidad que la meta |
| **P4** | la consulta adaptativa **bate a `k = 3` fijo** en resueltas con **≤ tokens** | no bate → R140 se falsa y el pool se queda |
| **P5** | `cobertura_coste` sube de **0,441 a ≥ 0,55** re-derivado con el pool de 2 | Δ < 0,02 → el pool no cambia la cobertura y el cuello es otro |
| **P6** | con A + B, la capacidad sube **≥ +1,50** | < +0,50 → R38 no se cumple y el ADR de techo estructural se escribe |
| **P7** | el traspaso de sesión repite **0** fases y salta **0** | > 0 → el ledger no sirve como libro de obra |

**P6 es la que decide la ronda.** Se escribe ahora y no se reescribe.

### Corrección declarada al enunciado

El §4.4 del prompt dice «la latencia medida con 5 repeticiones da p50 ≤ 2 400 ms». El `p50` de hoy
es **2 859,1 ms** y la meta del ítem es **1 430 ms**. P2 se mantiene tal cual —2 400 está entre los
dos y es falsable— pero **llegar a 2 400 no lleva el ítem a 1,000**: lo llevaría a 0,60 y valdría
**+1,20**, no +3,00. La ruta D completa exige 1 430 ms.

---

## 5 · Lo que esta ronda NO va a mover

- **R38 sigue en +2,00.** Si P6 falla, se escribe el ADR de techo estructural (R46); no se baja.
- **La ganancia por categoría sigue en ≥3 con ≥+6.**
- **El ítem `coherencia` sigue retirado** y su peso no se redistribuye (R121).
- **`nodos_fisicos` sigue bloqueado** por R41/R10: 1 de 3, sin segunda máquina.
- **Las 21 etiquetas humanas siguen vacías** sin persona (R125).

---

## 6 · Estado de la puerta y del libro de obra al empezar

```
[113/113] · árbol limpio · HEAD == origin/main == v4.3.7^{commit} == be4845b
```

`rounds/v89/ledger.json` cierra con `siguiente_fase: null` y 74/74. La ronda 90 abre con
`rounds/v90/ledger.json`, que es el T9.
