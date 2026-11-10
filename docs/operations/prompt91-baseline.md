# Prompt 91 · Baseline físico

**Escrito antes de tocar código.** Las siete predicciones de §4.4 se copian aquí tal cual y no se
reescriben al final: es la única forma de que una falsación cuente (R12).

`tickets_declarados: 78` (R132). Reparto del §6: **10 + 9 + 12 + 12 + 10 + 9 + 8 + 8 = 78**.

**Y una advertencia que ordena todo el documento:** los tres hallazgos del §0 se confirman **con su
comando**, y al ejecutarlos **dos de las tres cifras del enunciado no salen**. No es un problema del
enunciado: es lo que pasa cuando una ronda se escribe sobre otra y las dos se apoyan en un cociente.
Lo que sigue separa lo que se sostiene de lo que no, y **la ronda se construye sólo sobre lo primero**.

---

## 1 · Las doce cifras, medidas hoy

| # | comprobación | valor medido | cotejo con el §2.1 del prompt |
| ---: | --- | --- | --- |
| 1 | `git rev-parse HEAD` | **`ed4930e7cf71b9247953f9e160dac7f1990f6468`** | idéntico |
| 2 | `git ls-remote origin refs/heads/main` | **`ed4930e…`** | idéntico |
| 3 | `git status --porcelain` | **0 líneas** | idéntico |
| 4 | `git rev-parse 'v4.3.8^{commit}'` | **`4ae90a7`** | igual al del §2.1 |
| 5 | `git describe --tags` | **`v4.3.8-1-ged4930e`** | **el prompt dice `v4.3.8`** — ver §1.1 |
| 6 | `Cargo.toml` → versión de workspace | **`4.3.8`** | idéntico |
| 7 | `examples/metrics.json` → `verify_steps` | **120** (115 sin Rust) | idéntico |
| 8 | `rust_tests` / `python_tests` | **1413** (1407 + 6 ignorados) / **927** | idéntico |
| 9 | `docs_count` / `adr_count` | **757** / **173** | idéntico |
| 10 | último ADR / siguiente libre | **0182** / **0183** | idéntico |
| 11 | `compute-capacity.py --quiet` | **69.85** | idéntico |
| 12 | `check-capacity-delta.py --json` | `capacidad_vigente` **69.85** · `capacidad_con_umbrales_base` **62.94** · `cumple: **false**` | el §2.1 no trae el delta de la puerta |

**Backlog:** **8 abiertos de 15** — los 4 de hardware (`C3`, `C4`, `P68-16`, `P68-20`) y `V90-1`…`V90-4`.
**0 huérfanos** sobre 155 tickets auditados.

### 1.1 La primera discrepancia: `git describe` no da `v4.3.8`

```
$ git describe --tags
v4.3.8-1-ged4930e
```

El commit del libro de obra (`ed4930e`, «los cuatro shas de las fases 4-7») va **un paso por delante**
del tag, que apunta a `4ae90a7` (el commit del bump de versión). Es deliberado y está escrito en el
mensaje de ese commit: la convención del repositorio es que **el tag marca el commit donde `Cargo.toml`
cambia de versión**, y escribir los shas del ledger sólo puede hacerse **después** de que existan, que
es después del push, que es después del tag.

**No es un defecto y no se corrige moviendo el tag**: mover una etiqueta publicada reescribiría un
commit ya verificado. Se declara, y las comprobaciones de esta ronda que citen el tag usan
`git rev-parse 'v4.3.8^{commit}'` (que da `4ae90a7`) y no `git describe`.

**Consecuencia para la ronda:** cualquier comprobación que exija `HEAD == tag^{commit}` **fallaría hoy**
y no es el caso de ninguna de las que existen (`tag-guard.sh` y `check_versions.py` comparan el tag con
su propio commit, no con `HEAD`).

---

## 2 · H1 confirmado · la latencia se midió con 4,54× el trabajo del producto

```bash
.venv/Scripts/python.exe -c "import json;d=json.load(open('examples/latencia-v90.json'));print(d['p50_ms'], d['configuraciones']['pool6_actual']['tokens_medios_por_tarea'])"
# 9717.2 91.72
```

| | valor | fuente |
| --- | ---: | --- |
| tokens/tarea **medidos** por el instrumento | **91,72** | `examples/latencia-v90.json` → `configuraciones.pool6_actual` |
| tokens/tarea que **emite el producto** | **20,21** | `docs/operations/unidad-de-tokens-v90.md:45` |
| **cociente** | **4,538×** | 91,72 / 20,21 |

**La advertencia existía y estaba escrita por el propio autor del script**, en
`scripts/measure-latencia-v90.py:160-161`: *«`v3.6.0` produjo 23,7 tokens por tarea; aquí
`max_tokens = 96` y el modelo llena el tope en las tareas abiertas, así que sin esta columna se
compararía cuatro veces más trabajo con una»*.

**H1 se sostiene entero.** El ítem `latencia_p50` bajó de **0,5002 a 0,1472** contra un instrumento que
mide otro trabajo, y el cociente **4,538** queda fuera de cualquier banda razonable. R142 tiene razón
en el hecho que persigue.

---

## 3 · H2 se sostiene a medias · el cuello es la verbosidad, el motor **no** es más rápido

Esta es la corrección importante del baseline, y conviene verla entera porque **toda la aritmética del
§0.1 del prompt se apoya en ella**.

### 3.1 `ms_por_token` es el cociente `p50 / tokens`, no una medida del motor

```bash
.venv/Scripts/python.exe /c/tmp/verificar-formula-p91.py
```

| configuración | tokens | `p50_ms` | `ms_por_token` publicado | `p50 / tokens` | diferencia |
| --- | ---: | ---: | ---: | ---: | ---: |
| referencia `v3.6.0` | 23,73 | 2 970,4 | **125,20** | 125,1749 | 0,0251 |
| `pool6_actual` | 91,72 | 9 717,2 | **105,94** | 105,9442 | 0,0042 |
| `pool2_llama` | 73,55 | 8 631,2 | **117,35** | 117,3515 | 0,0015 |

**Los tres coinciden con `p50 / tokens` hasta la tercera cifra decimal.** No hay una medición
independiente del motor: el campo es el cociente.

### 3.2 Y el cociente cae al subir los tokens, por construcción

Si `ms_por_token = p50 / tokens` y `p50 = fijo + tokens × marginal`, entonces
`ms_por_token = marginal + fijo / tokens`: **más tokens, menos ms/token**, sin que el motor cambie.

Con los tres puntos, el orden es exactamente ese:

```
23,73 tokens -> 125,20 ms/token     (fijo amortizado entre pocos tokens)
73,55 tokens -> 117,35 ms/token
91,72 tokens -> 105,94 ms/token     (fijo amortizado entre muchos)
```

**«El motor pasó de 125,2 a 105,94 ms/token, un 15,4 % más rápido» es una consecuencia aritmética de
haber multiplicado el trabajo por 4, por 3,9.** No es una medida de velocidad del motor.

> **Lo que sí se sostiene de H2, y es lo que importa:** el `p50` empeoró **3,4×** (2 859 → 9 717)
> mientras el trabajo creció **4,54×**. **El cuello es la verbosidad**, exactamente como el prompt dice.
> Y la palanca sigue estando donde el prompt la pone. Lo que no se puede afirmar es que el motor haya
> mejorado, porque **no hay ningún artefacto que lo mida**.

### 3.3 La fórmula `p50 = tokens × 105,94 + 330` no reproduce el punto del que sale

| | valor |
| --- | ---: |
| la fórmula, con 91,72 tokens | **10 046,8 ms** |
| el artefacto mide | **9 717,2 ms** |
| **error** | **+329,6 ms (+3,39 %)** |

**El término de 330 ms sobra exactamente.** Y no está en ningún sitio del repositorio:

- el **overhead HECATE medido** es **35,94 ms** (`examples/api-latency.json` → `overhead_hecate_ms`);
- el fichero que el prompt cita como fuente (`docs/operation de la ronda 90`) **no existe**: la ruta
  está truncada y `docs/operations/` no tiene ningún documento con ese nombre.

### 3.4 Lo que esto hace a las proyecciones de §0.1

| forma de extrapolar a 20,21 tokens | p50 | estado | puntos sobre 0,1472 |
| --- | ---: | ---: | ---: |
| `tokens × 105,94` | **2 141 ms** | 0,6679 | **+3,12** |
| `tokens × 105,94 + 35,94` (overhead medido) | **2 177 ms** | 0,6569 | **+3,06** |
| `tokens × 105,94 + 330` (la del prompt) | **2 471 ms** | 0,5787 | **+2,59** |

**Las tres caben en 330 ms de rango, y la Δ mínima detectable de la ronda 90 es 461,8 ms**
(`examples/latencia-v90.json` → `delta_minima_ms`). Es decir: **la fórmula no distingue sus propias
variantes**, y elegir una de las tres como «la» proyección sería afirmar por debajo de la resolución,
que es lo que R126 prohíbe.

Y hay una razón para creer que las tres **subestiman**: al bajar de 91,72 a 20,21 tokens, el
`ms_por_token` real **sube** (el fijo se reparte entre menos tokens), así que la tasa de 105,94 no es
la que aplica. Con la tasa de la referencia (125,17) salen **2 530 ms** — que es, por casualidad, casi
el número del prompt. **Una fórmula con un término inventado que acierta por compensación no es una
medición.**

> **Decisión de la ronda, tomada en el baseline y no al final:** las proyecciones del §0.1 del prompt
> **no se adoptan**. Se tratan como **hipótesis a medir en la fase 1** (T13/T14/T15), y el contraste de
> P3 se hace contra **el valor medido**, nunca contra la estimación. Los «+5,89 puntos» del titular son
> el **techo de una rampa**, no una promesa.

---

## 4 · H3 confirmado, y dos celdas del §2.6 no coinciden con el artefacto

```bash
.venv/Scripts/python.exe /c/tmp/h3-curva.py
```

| `k` | resueltas (síntesis) | resueltas (selección) | tokens | **estado** | el §2.6 del prompt |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 37 | 43 | 3 214 | **0,860460** | 0,8605 ✔ |
| 2 | 43 | 42 | 4 787 | **0,671403** | **0,5789** ✘ |
| 3 | 43 | 41 | 7 461 | **0,430772** | **0,5000** ✘ |
| 6 | 45 | 41 | 19 301 | **0,174266** | 0,1743 ✔ |

**El estado es estrictamente decreciente en `k` (0,860460 → 0,174266) mientras las resueltas suben
(37 → 45): `invertido = True` por la definición de R144.** El hallazgo se sostiene.

**Las dos celdas que no cuadran son las de `k = 2` y `k = 3`**, y no son un detalle: el valor
**publicado en la fórmula es 0,671403**, que es el de `k = 2` — es decir, **el artefacto manda y la
tabla del prompt copió mal dos celdas de en medio**. La conclusión (monótona decreciente, invertida) no
cambia; el orden de magnitud de la caída sí: **0,686194** de extremo a extremo, no 0,6862 por la tabla
(que daría 0,8605 − 0,1743 = 0,6862 — casualmente igual, porque los dos extremos sí coinciden).

### 4.1 El 0,92 que salió de esa curva

| | valor |
| --- | ---: |
| `cobertura_coste` antes (`eje-cobertura-v86.json`) | 0,441031 |
| `cobertura_coste` después (`eje-cobertura-v90.json`, `k = 2`) | **0,671403** |
| peso del ítem | 0,04 |
| **aporte a la capacidad** | **(0,671403 − 0,441031) × 0,04 × 100 = +0,9215** |
| el prompt dice | +0,92 de los +0,93 |

**Confirmado.** Y si el eje hubiera publicado `k = 1` en vez de `k = 2`, el aporte habría sido
**(0,860460 − 0,441031) × 0,04 × 100 = +1,6777**, un **76 % más**. Que el punto de operación se eligiera
en el mismo banco y la misma ronda que el valor publicado es exactamente el defecto que R144 persigue.

### 4.2 R136 sin gobernar, con su comando

```bash
.venv/Scripts/python.exe -c "..."   # ver §4.2 del acta; imprime los 7 items y su peso
```

| ítem | peso |
| --- | ---: |
| `calidad_del_banco` | 4,00 |
| `tokens_por_tarea` | 3,00 |
| `latencia_p50` | 6,00 |
| `acierto_del_banco` | 2,00 |
| `calibracion` | 4,00 |
| `cobertura_de_categorias` | 2,00 |
| `robustez_en_dificil` | 4,00 |
| **total** | **7 ítems · 25,00 pts (peso 0,25)** |

**R136 se creó en la ronda 90 y la incumplen 7 ítems de peso 0,25.** Es el patrón del ADR 0149 —un
control que existe y no gobierna— con una regla en lugar de un campo. **H3 se sostiene entero.**

---

## 5 · Lo que la ronda NO va a poder afirmar (declarado en el baseline)

| afirmación del prompt | estado tras medir | qué se hace |
| --- | --- | --- |
| «el motor es un 15,4 % más rápido» | **no medida**: `ms_por_token` es `p50/tokens` | se cita como cociente, no como velocidad; **no se usa en ninguna predicción** |
| «p50 con 20,21 tokens = 2 471 ms» | **estimación**, no medición; 3 variantes dentro de 1 Δ mínima | se **mide** en T13; P3 se contrasta contra lo medido |
| «cabrían 10,4 tokens en 1 430 ms» | aritmética sobre una tasa que **decrece** al subir tokens | se usa como **cota superior de la rampa**, y la fase 3 fija el punto real |
| «+5,89 puntos» | techo de la rampa, **no** proyección | se publica como techo; el resultado es lo que mida la fase 3 |

**Ninguna de estas cuatro correcciones cambia el rumbo de la ronda.** La palanca sigue siendo la
verbosidad, el cuello sigue midiéndose, y las dos reglas que no gobiernan siguen sin gobernar. Lo que
cambia es que **la ronda no puede anunciar el resultado antes de medirlo**, y su propio baseline lo dice.

---

## 6 · Las siete predicciones, copiadas del §4.4 y no reescritas (R12, R73)

| # | predicción | criterio de falsación |
| --- | --- | --- |
| **P1** | con un formato que pide sólo la respuesta, los tokens bajan de **20,21 a ≤ 14** | `> 16` → el prompt no gobierna la longitud y la palanca no existe |
| **P2** | la nota **no baja más de 0,02** con el formato corto (0,5265 → **≥ 0,5065**) | `< 0,48` → el trade es negativo y **se publica el negativo** |
| **P3** | re-medida con el protocolo de R142, `latencia_p50` da **≥ 0,55** | `< 0,30` → la medición de 9 717 ms **sí era representativa** y H1 se falsa |
| **P4** | la curva de `cobertura_coste` en `k` es **invertida** y el eje debe salir | monótona creciente → V90-3 se falsa y el eje se queda |
| **P5** | adoptar los instrumentos honestos cuesta **−1,07 ± 0,30** | fuera de banda → el ADR 0181 calculó mal y se corrige |
| **P6** | la capacidad final es **≥ +2,00** sobre 68,92 | `< +2,00` → `v4.3.9` y el ADR de techo se actualiza (R147) |
| **P7** | el traspaso repite **0** fases y salta **0** | `> 0` → el ledger no sirve |

**P4 ya tiene su respuesta en el baseline: es invertida** (§4), así que la fase 4 **confirma**, no
descubre. Se deja escrito para que conste que el baseline la adelantó (R12 exige que la predicción
exista antes; no exige que sea incierta).

---

## 7 · La corrección del enunciado, y por qué se hace aquí y no al final

El §0.1 del prompt encabeza sus tablas con `p50 ≈ tokens × 105,94 + 330`. **Ese 330 no existe**, y la
fórmula no reproduce el punto del que sale su tasa. Se corrige **en el baseline** —donde se corrige lo
que se va a medir— y no en el cierre, por dos motivos:

1. **Porque si se corrige al final, el número ya está en el titular.** El §4.2 del prompt tabula
   `+2,59 / +4,36 / +5,89` y el §7 los pone en el bloque de cierre. Un techo que se anuncia y luego se
   rebaja es la figura que la ronda 90 documentó tres veces.
2. **Porque la corrección no quita la ronda**: el cuello sigue siendo la verbosidad, la rampa sigue
   existiendo y la fase 1 la mide. Lo único que se retira es la **precisión inventada**.

**Lo que queda escrito en su lugar, y sí se puede defender:**

```
p50(tokens) = fijo + tokens × marginal     <- dos incógnitas, tres puntos medidos, no un modelo
las tres configuraciones dan ms/token distinto porque amortizan el fijo entre distinto número de tokens
el unico numero que la ronda puede publicar antes de medir es: hay que medirlo
```

---

## 8 · Estado del libro de obra

`rounds/v91/ledger.json` se escribe en **T9**. Este documento se apoya en que el baseline es lo primero
que existe y que **nada de lo que sigue puede contradecirlo sin reabrirlo** (R14: una falsación no se
re-mide; un baseline no se reescribe, se enmienda con nota fechada).

**Generaciones consumidas por este baseline: 0** (R124). Todo lo que hay aquí son lecturas de
artefactos existentes y aritmética reproducida por script.

**Verificado:**

```
.venv/Scripts/python.exe scripts/compute-capacity.py --quiet        -> CAPACIDAD: 69.85
.venv/Scripts/python.exe scripts/check-capacity-delta.py --json     -> cumple: false
.venv/Scripts/python.exe scripts/audit-tickets.py                   -> 8 abiertos, 0 huerfanos
.venv/Scripts/python.exe /c/tmp/h3-curva.py                         -> INVERTIDO: True
.venv/Scripts/python.exe /c/tmp/verificar-formula-p91.py            -> la formula sobra 330 ms
```
