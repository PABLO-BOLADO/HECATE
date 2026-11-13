# Fase 4 · los tres formatos · cierre de T35–T46

**Ronda 95 · 12 tickets · 120 generaciones declaradas · 120 ejecutadas · 0 devueltas.**

La fase preguntaba si un formato **breve y estructurado** corta el gasto de las dos categorías caras
sin costar nota. La respuesta medida: **no corta, y sube la nota**. Las dos mitades importan, y el
neto de las dos es **negativo** en las nueve palancas.

## 1 · El contrato, sellado antes de medir (R72)

Los tres formatos comparten tope (512) y plantilla (`completion-crudo`). Lo único que cambia es la
instrucción de sistema, que entra por `--instruccion-sistema` —el cuarto parámetro de R154— y que el
binario **sustituye**, no añade (`measure-banco-v94.py:159` → `ingress.rs`).

| id | instrucción | bytes | `sha256` |
|---|---|---:|---|
| **F1** `breve-estructurado` | *Responde en dos líneas: primero el paso que decide, después el resultado.* | 77 | en `examples/formatos-v95.json` |
| **F2** `solo-resultado` | *Responde solo con el resultado final, sin explicación.* | 57 | idem |
| **F3** `codigo-sin-prosa` | *Responde solo el código o el fragmento corregido, sin explicación ni comentarios.* | 85 | idem |

## 2 · La tabla completa, sin una celda estimada

| formato | categoría | n | nota | corrección | razonamiento | tokens | p50 (ms) | truncado |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| base v94 | `codigo` | 20 | 0,6465 | 0,7900 | 0,5030 | 91,35 | 4 270 | 0,00 % |
| F1 | `codigo` | 20 | 0,8217 | 0,8825 | 0,7610 | 266,05 | — | 15,00 % |
| F2 | `codigo` | 20 | 0,8385 | 0,8950 | 0,7820 | 263,05 | — | 10,00 % |
| **F3** | `codigo` | 20 | **0,8436** | 0,8975 | 0,7897 | 266,85 | — | 15,00 % |
| base v94 | `depuracion` | 20 | 0,6415 | 0,5994 | 0,6837 | 112,00 | 5 294 | 0,00 % |
| F1 | `depuracion` | 20 | 0,7488 | 0,6089 | 0,8887 | 248,40 | — | 5,00 % |
| F2 | `depuracion` | 20 | 0,7644 | 0,6232 | **0,9057** | 253,85 | — | 10,00 % |
| **F3** | `depuracion` | 20 | **0,7905** | **0,7131** | 0,8680 | 242,20 | — | 5,00 % |

**La base se re-puntúa, no se lee.** `calidad-banco-v94-analisis.json` no publica `razonamiento` por
categoría; se re-puntuaron las 20 tareas de cada una desde `calidad-banco-v94.json` con el mismo
juez (**0 generaciones**) y **reproduce la nota publicada** en las dos (`0,6465` y `0,6415`).

Los seis brazos quedan por debajo del 20 % de truncamiento: los seis son comparables (R156).

## 3 · Las predicciones

| # | enunciado | medido | veredicto |
|---|---|---:|---|
| **P2** | el mejor formato corta **≥ 35 %** de esos tokens | **−154,19 %** (×2,54) | **✗ falsada** |
| **P3** | ese formato cuesta **≤ 0,04** de nota | **+0,1490** | **✔ cumplida** |
| **P4** | `razonamiento` **≥ +0,06** con **≤ +15** tokens | **+0,2867** con **+175,50** | **✗ falsada** |

**P2 falsada por el signo, y con el instrumento limpio.** `tokens` es
`usage.completion_tokens` (`llama_cpp.rs:98`): **tokens de salida**, no contaminados por el prompt
más largo. La instrucción que pide brevedad escribe el triple: **313 caracteres** de media en la
base contra **932 / 946 / 934**. El preámbulo sube en proporción (123 → 161 / 164 / 170), así que no
es «más preámbulo»: es **más de todo**.

**P4 falsada por su segunda mitad, que es la que decide.** El razonamiento sube cinco veces lo
pedido, pero se compra con un ×11,7 sobre el presupuesto de tokens que la propia predicción se puso.
R146: con dos puntos no hay curva, y aquí hay dos puntos y **una sola dirección**.

## 4 · La elección, y por qué no se cablea (R164)

El ganador por nota es **F3 en las dos categorías**. Se cablearía **sólo en las dos medidas** (R117);
las otras cinco entran con su valor de hoy. Con eso, el neto sobre las 140 tareas:

$$\text{neto} = \underbrace{+0{,}1978}_{\text{calidad (0,04)}} \;\underbrace{-0{,}5996}_{\text{tokens (0,03)}} = \mathbf{-0{,}1590}$$

| palanca | neto | calidad | tokens |
|---|---:|---:|---:|
| **F3 en las dos** | **−0,158999** | +0,197771 | −0,599628 |
| F3 sólo `depuracion` | −0,180570 | +0,085143 | −0,365713 |
| F2 sólo `codigo` | −0,185009 | +0,109714 | −0,437580 |
| F3 sólo `codigo` | −0,188015 | +0,112629 | −0,443500 |
| F1 sólo `codigo` | −0,227862 | +0,100114 | −0,442262 |
| F2 en las dos | −0,241180 | +0,179943 | −0,606837 |
| F1 sólo `depuracion` | −0,244626 | +0,061314 | −0,377369 |
| F1 en las dos | −0,257465 | +0,161429 | −0,604608 |
| F2 sólo `depuracion` | −0,274243 | +0,070229 | −0,387329 |

**Las nueve negativas.** Y el neto es una **cota superior**: `latencia_p50` está saturada en 1,0000
con `p50` 940,4 ms contra meta 1 430, así que sólo puede bajar; `throughput` no puede subir con el
mismo motor generando el triple.

**No se cablea.** La capacidad se queda en **68,52**; cablear la habría llevado a **68,36**. El
bloqueo lo sujeta `tests/python/test_neto_del_banco.py` (9 tests) y la puerta lo comprueba en el
paso 143.

## 5 · El precio del trade, en una cifra

$$\frac{83{,}11 - 39{,}44}{0{,}5576 - 0{,}5082} = \frac{43{,}67}{0{,}0494} = 884\ \text{tokens por punto de nota del banco}$$

A peso 0,03 contra 0,04, **el punto de nota cuesta más de lo que el punto vale**. Esa es la ruta A
de §4.3 del prompt, cerrada con aritmética y no con una opinión.

## 6 · Los doce tickets

| # | estado | artefacto | qué se hizo | cifra |
|---|---|---|---|---|
| **T35** | cerrado | [`formato-f1`](../../examples/formato-f1-breve-estructurado.txt) · [`f2`](../../examples/formato-f2-solo-resultado.txt) · [`f3`](../../examples/formato-f3-codigo-sin-prosa.txt) | los tres formatos, con su `sha256` | 77 · 57 · 85 B |
| **T36** | cerrado | [`formato-codigo-*-v95.json`](../../examples/formatos-v95-resultados.json) | `codigo` × 3 formatos | **60 gen** |
| **T37** | cerrado | [`formato-depuracion-*-v95.json`](../../examples/formatos-v95-resultados.json) | `depuracion` × 3 formatos | **60 gen** |
| **T38** | cerrado | [`formatos-v95-resultados.json`](../../examples/formatos-v95-resultados.json) | la tabla completa | 6 celdas, 0 estimadas |
| **T39** | cerrado | [`formatos-v95-resultados.json`](../../examples/formatos-v95-resultados.json) | P2 y P3 | P2 **falsada** · P3 **cumplida** |
| **T40** | cerrado | [`formatos-v95-resultados.json`](../../examples/formatos-v95-resultados.json) | P4 | **falsada**: +0,2867 con +175,50 tok |
| **T41** | cerrado | [`neto-del-banco-v95.json`](../../examples/neto-del-banco-v95.json) | el ganador | **F3**; las otras cinco no se tocan |
| **T42** | cerrado | [`neto-del-banco-v95.json`](../../examples/neto-del-banco-v95.json) | el neto, con su supuesto | **−0,158999** |
| **T43** | cerrado | [`check-rules.py`](../../scripts/check-rules.py) | R164 con su bloqueo | **113** comprobaciones, 0 colisiones |
| **T44** | cerrado | [`formatos-v95-resultados.json`](../../examples/formatos-v95-resultados.json) | publicado | 6 celdas · 9 palancas |
| **T45** | cerrado | [ADR 0212](../adr/0212-formato-neto-negativo.md) | la decisión | **no se cablea** |
| **T46** | cerrado | [`presupuesto-v95.md`](presupuesto-v95.md) | el gasto real | **120 de 120**, 0 devueltas |

## 7 · Lo que esta fase deja abierto, con su comando

**No se sabe si el juez premia contenido o registro.** La nota sube **y** la corrección sube (0,7900
→ 0,8975 en `codigo`), así que no es prosa premiada: es la respuesta mejorando. Pero con `n = 20` por
celda y `r(caracteres, nota)` entre **0,1450 y 0,3991** dentro de las celdas, la separación no está
hecha. Lo que la haría:

```bash
.venv/Scripts/python.exe scripts/measure-banco-v94.py --categoria codigo --tareas 20 \
  --brazos razonado_breve --instruccion-razonada examples/formato-control-relleno.txt
```

Un control negativo con la instrucción del producto **más relleno léxico neutro** hasta igualar la
longitud de F3. Si la nota se iguala, lo que premia el juez es longitud; si no, es contenido. Son
**20 generaciones** y queda declarado como `propuesta_con_ADR` en `examples/palancas-v95.json` (T75).

## 8 · El gasto, contra lo declarado (R166)

| concepto | declarado | ejecutado | diferencia |
|---|---:|---:|---:|
| fase 4 (T36 + T37) | 120 | **120** | **0** |
| base re-puntuada | 0 | 0 | 0 |
| **total de la fase** | **120** | **120** | **0** |

Sin devolución: la fase se ejecutó entera. Las 140 de la fase 3 se devolvieron porque el ADR 0211
demostró que la medición costaba **0** generaciones (los dos bancos ciegos son una partición exacta
del canónico y `emergence-raw-v2.json` ya trae las 140 tareas × 6 células desde la ronda 79).
