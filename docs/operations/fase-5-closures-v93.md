# Cierre de la fase 5 · ronda 93

- **Ronda:** 93 · **Fase:** 5 · **Tickets:** T44–T53
- **Presupuesto:** **244** declaradas (R157) · **234 ejecutadas** · desvío **−10**
- **Reglas:** R74, R95, R106, R152, R156, R157 · **ADR:** [0199](../adr/0199-contract-three-params.md) · [0202](../adr/0202-budget-priority.md)

## 1 · Qué se cierra

| ticket | estado | artefacto | qué se cierra |
| --- | --- | --- | --- |
| **T44** | cerrado | [presupuesto-v93.md](presupuesto-v93.md) | el reparto y el recorte, declarados antes de medir |
| **T45** | cerrado | [compuesto-v93.json](../../examples/banco-compuesto-v93.json) | los cuatro bancos caracterizados |
| **T46** | cerrado | [compuesto-v93.json](../../examples/banco-compuesto-v93.json) | la genealogía: los cuatro son **disjuntos** |
| **T47** | cerrado | [compuesto-v93.json](../../examples/banco-compuesto-v93.json) | el banco 1, re-medido con el contrato nuevo |
| **T48** | propuesta_con_ADR | [compuesto-v93.json](../../examples/banco-compuesto-v93.json) | el banco 2 cuesta 210 generaciones y no caben |
| **T49** | propuesta_con_ADR | [compuesto-v93.json](../../examples/banco-compuesto-v93.json) | el banco 3 cuesta 294 y no caben |
| **T50** | propuesta_con_ADR | [compuesto-v93.json](../../examples/banco-compuesto-v93.json) | el banco 4 cuesta 294 y no caben |
| **T51** | falsado | [compuesto-v93.json](../../examples/banco-compuesto-v93.json) | **P4**: con un banco medido no hay ≥2 confirmaciones |
| **T52** | falsado | [compuesto-v93.json](../../examples/banco-compuesto-v93.json) | **P5**: la base cae de 7/61 a **6/61** |
| **T53** | cerrado | [fase-5-closures-v93.md](fase-5-closures-v93.md) | el cierre de la fase |

## 2 · El reparto del presupuesto, y por qué se mide un solo banco (T44)

| banco | tareas | piezas | × 6 celdas |
| --- | ---: | ---: | ---: |
| `composite-bank-v78-p1` | 61 | **39** | **234** |
| `composite-bank-v78-val-p1` | 49 | 35 | 210 |
| `banco-ciego-1-v79` | 98 | 49 | 294 |
| `banco-ciego-2-v79` | 98 | 49 | 294 |
| | | **172** | **1 032** |

**La frase «los cuatro bancos compuestos con el contrato nuevo» cuesta 1 032 generaciones y la fase
tiene 244.** No llega a la cuarta parte.

Se mide **el primero**, que es el que da la **base** del ítem (`n_tejido / total` en
`compute-capacity.py`) y el único con el que se puede contrastar P5. Cuesta 234 y deja 10 de margen.
Los otros tres quedan **declarados con su precio** — 210 + 294 + 294 — en vez de medidos a medias.
Repartir 244 entre cuatro habría dado 61 por banco: **una pieza y media por celda**, y una
intersección por debajo del suelo.

## 3 · La genealogía: los cuatro bancos son disjuntos (T46, R74)

Comparadas las **piezas** (`pasos[].tarea_de_origen`), que es donde vive la independencia real —los
`id` de tarea colisionan entre bancos, lección de la ronda 78—: **0 piezas compartidas en los seis
pares**. La unión es exacta: 39 + 35 + 49 + 49 = **172**. Ningún banco contiene a otro.

Es la propiedad que la ronda 79 no tenía (`40 ⊆ 61 ⊆ 76`, `49 ⊆ 68`) y por la que «confirmar» era
confirmar lo ya confirmado. **Aquí una confirmación sí sería una réplica independiente** — lo que
hace el resultado de abajo más serio, no menos.

## 4 · Lo medido (T47)

**234 generaciones, 6 celdas, 39 piezas, 0 errores.**

| celda | piezas | truncadas | % | tokens medios |
| --- | ---: | ---: | ---: | ---: |
| `smollm2-135m` | 39 | **24** | **61,5 %** | 338,6 |
| `smollm2-360m` | 39 | 2 | 5,1 % | 72,6 |
| `qwen2.5-0.5b` | 39 | 0 | 0,0 % | 37,1 |
| `qwen2.5-coder-0.5b` | 39 | 0 | 0,0 % | 40,8 |
| `qwen2.5-3b` | 39 | 0 | 0,0 % | 17,9 |
| `llama-3.2-3b` | 39 | 0 | 0,0 % | 49,3 |
| **total** | **234** | **26** | **11,1 %** | |

**El tope de 512 bajó el truncamiento a la mitad.** El volcado viejo (tope 96) truncaba **182 de 840
= 21,7 %**, y cuatro de las seis celdas por encima del 10 %: `smollm2-135m` 70,7 %, `smollm2-360m`
22,1 %, `llama-3.2-3b` 15,7 %, `qwen2.5-coder-0.5b` 10,7 %. Con 512, cinco de las seis celdas quedan
en **0,0 %**.

`smollm2-135m` sigue en el **61,5 %**, por encima del 20 % de R154.3: **sus respuestas son una cota
inferior** y así se declara (R156). No es un fallo del tope — es un modelo de 135 M que continúa
hasta el techo; con 512 tokens sigue llegando.

## 5 · El resultado, y es negativo (T51, T52)

Mismo código, misma función de puntuación (`acierta()` de `measure-pool-v89.py`), mismas 61 tareas,
mismo banco. **Solo cambia el contrato de generación.**

| política | tope 96 (ronda 89) | tope 512 (ronda 93) | Δ |
| --- | ---: | ---: | ---: |
| `seleccion` | 6 | **4** | **−2** |
| `consenso` | 6 | **5** | **−1** |
| `verificacion` | **8** | **6** | **−2** |
| resueltas con 2+ células | 4 | 4 | 0 |
| componen | 20 | **23** | +3 |
| truncadas del volcado | 21,7 % | **11,1 %** | −10,6 |

**Menos truncamiento, más composición y menos aciertos.** Las tres cosas a la vez, y hay que decir
las tres.

### P4 · falsada

Con un banco medido **no puede haber dos confirmaciones**. Y el que se ha medido **tampoco confirma**:
el test de signos de `verificacion` contra `seleccion` da **2 a favor, 0 en contra** (`p` bilateral
= **0,5000**). **Ruta D falsada**: el cuello no se mueve esta ronda.

### P5 · falsada

La base cae de **7/61** (publicada por el juez en la ronda 78) y **8/61** (re-medida en la 89) a
**6/61**. P5 pedía **≥ 10/61**. No se acerca: **baja**.

## 6 · Por qué baja, y qué NO se puede concluir (el hallazgo de la fase)

`acierta()` tiene dos regímenes y el orden importa:

```python
afirmado = valor_final(respuesta)  # la ULTIMA cifra
esperado = valor_final(referencia)
if afirmado is not None and esperado is not None:
    return abs(float(afirmado) - float(esperado)) < 1e-6  # y NO cae a texto
```

La `solucion_esperada` de una tarea compuesta es **texto + número** (`"nubes negras cargadas de
lluvia 63"`), y su última cifra es la de la **última pieza**. Una respuesta compuesta es la
concatenación de las respuestas de las piezas, así que **acierta si la última pieza termina con la
cifra correcta**. Con el contrato nuevo las respuestas son **4,8× más largas** (193,6 → 923,3
caracteres) y terminan más a menudo en una cifra que no es la esperada.

El diagnóstico está en `examples/comparador-longitud-v93.json` y su resultado es contundente: **la
contención da 0 en los dos volcados**. La referencia nunca aparece literalmente en una respuesta
natural. Es decir: **`verificacion` en este banco mide «la última cifra», no «la tarea compuesta
resuelta»**, y esa cifra estrecha bajó porque las respuestas son más largas.

**Lo que se puede concluir:** con el mismo estadístico y el mismo código, el contrato nuevo no sube
la base. **Lo que NO se puede concluir:** que el tejido compone peor. El estadístico mide menos de lo
que su nombre dice, en los dos volcados por igual.

## 7 · El ítem no se recablea (R152)

El ítem `tareas_compuestas_resueltas` **sigue en 0,028689** y la capacidad **sigue en 69,07**.

R152 exige re-medir los ítems de un contrato **juntos** o no cobrar ninguno. Se ha re-medido **uno de
cuatro bancos**. Recablear con ese uno sería cobrar una medición parcial, y además movería la base con
un estadístico distinto del `p_binomial` que el ítem usa —dos estadísticos con el mismo nombre, que es
el defecto que la ronda 88 dejó escrito—.

El precio de cerrarlo está declarado: **798 generaciones** (210 + 294 + 294) para los tres bancos que
faltan. No caben en 244.

## 8 · Lo que no se pudo medir, con su precio (R51)

**T48 · el banco 2 con el contrato nuevo.** Faltan **210 generaciones**. Comando literal:
`.venv/Scripts/python.exe scripts/measure-compuesto-v93.py --banco composite-bank-v78-val-p1.json`.
Criterio de cierre: `verificacion` y su `p` sobre las 49 tareas.

**T49 · el banco 3.** Faltan **294 generaciones**. Comando literal:
`.venv/Scripts/python.exe scripts/measure-compuesto-v93.py --banco banco-ciego-1-v79.json`.
Criterio de cierre: ídem sobre las 50 tareas del ítem.

**T50 · el banco 4.** Faltan **294 generaciones**. Comando literal:
`.venv/Scripts/python.exe scripts/measure-compuesto-v93.py --banco banco-ciego-2-v79.json`.
Criterio de cierre: ídem sobre las 59 tareas del ítem.

Los tres quedan para la ronda 94 con el medidor ya escrito y el sello ya definido: **no hay trabajo de
diseño pendiente, solo generaciones**.

## 9 · Presupuesto ejecutado

**234 de 244. Desvío −10.** Las 10 que sobran no se gastan: el banco no tiene más piezas.

## 10 · El comando de verificación

```bash
.venv/Scripts/python.exe scripts/measure-compuesto-v93.py --seco --celdas smollm2-135m
.venv/Scripts/python.exe scripts/measure-compuesto-v93.py
.venv/Scripts/python.exe scripts/analiza-compuesto-v93.py
.venv/Scripts/python.exe scripts/check-fase.py 5
```
