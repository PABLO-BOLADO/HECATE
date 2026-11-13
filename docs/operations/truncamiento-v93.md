# Truncamiento de la ronda 93 · los dos brazos con el techo del producto

- **Ronda:** 93 · **Fecha:** 2026-11-20 · **Regla:** R156
- **ADR:** [0201](../adr/0201-truncated-arm.md) · **Contrato:** [0199](../adr/0199-contract-three-params.md)
- **Artefactos:** `examples/calidad-banco-v93.json`, `examples/calidad-banco-v93-analisis.json`
- **Sustituye a:** la versión heredada de este mismo documento, que medía la ronda 92 con un tope de 96

## 1 · El recuento, con el tope en el techo del producto

Tope **512** (`MAX_TOKENS_CAP`), **175** generaciones, señal binaria: `tokens >= max_tokens`.

| brazo | n | truncadas | **porcentaje** | media tokens | ¿comparable? |
| --- | ---: | ---: | ---: | ---: | --- |
| `sin_instruccion` | 140 | **120** | **85,71 %** | 464,44 | **no** |
| `con_instruccion` | 35 | **0** | **0,00 %** | 46,11 | **sí** |

**Un brazo no trunca nunca y el otro trunca casi siempre, con el mismo tope y el mismo motor.** La
diferencia no está en el instrumento: está en la configuración. La instrucción de sistema no solo
acorta la respuesta —**le enseña al modelo a terminar**—.

## 2 · Lo que esto significa para el trade de la ronda 92

La ronda 92 publicó: **acortar la instrucción cuesta −0,0596 de nota y ahorra 67,37 tokens**.

El brazo que «ahorraba» tokens llegó al tope en **120 de 140** respuestas incluso con el tope cinco
veces más alto. Su media —**464,44**— no es una longitud: es lo que cupo. No escribió menos porque
fuera conciso, escribió **todo lo que le dejaron y se quedó a medias**.

Con el umbral del 20 % del ADR 0199, ese brazo queda `no_comparable` y el trade **no se puede
re-emitir tal cual**: hay que rehacerlo sobre la intersección, o con un tope que no corte. La
intersección tiene **13 tareas**, por debajo del suelo de 70: **el trade no se publica** (§6).

## 3 · La dirección del sesgo, escrita antes de medir

Se fijó en el ADR 0201 **antes** de la primera generación. El recuento la confirma: un truncamiento
no añade ruido, **desplaza**.

| magnitud | qué hace el corte | dirección declarada | ¿se cumplió? |
| --- | --- | --- | --- |
| `tokens_por_tarea` | lo que no se escribió no se cuenta | **baja** | sí: 464,44 de media con el 85,71 % cortado |
| `nota_del_banco` | la solución queda incompleta | **baja** | sí: 0,6044 frente a 0,6758 |
| `latencia_p50` | se genera menos texto | **baja** | sí, y no comparable: son brazos distintos |
| `throughput` | menos tokens en menos tiempo | **sube** | sí |

Un brazo truncado **subestima** su calidad. Por eso la nota de 0,6044 es una **cota inferior** y así se
publica (R156.2), no como un valor.

## 4 · Los tres topes, y por qué no son una serie

| tope | n | truncadas | % | fuente |
| ---: | ---: | ---: | ---: | --- |
| 96 (ronda 92) | 140 | 139 | 99,29 % | `calidad-banco-v92.json` |
| 256 | **26** | 17 | 65,38 % | `calidad-banco-v93-tope256.json` |
| **512** | **140** | **120** | **85,71 %** | `calidad-banco-v93.json` |

**No se lee como una curva.** La fila de 256 tiene **26 muestras** y las otras dos tienen 140; su
65,38 % cae dentro del ruido de un n tan pequeño, y de hecho la corrida completa dio una tasa **más
alta**. Presentar 99,29 → 65,38 → 85,71 como una tendencia sería leer ruido de muestreo como señal.

Lo único que las tres sostienen juntas: **este brazo pide el techo del modelo en la mayoría de sus
tareas**. Con 96 trunca casi todo; con 256, dos de cada tres; con el techo del producto, cuatro de
cada cinco.

## 5 · Lo que el binario no dice

`finish_reason` **no aparece ni una vez** en `crates/core/hecate-node/src/ingress.rs`: el binario no
publica por qué paró la generación. El corte se infiere de `tokens >= max_tokens`, que es exacto para
«llegó al tope» y conservador para el caso raro de una respuesta que acaba justo ahí: cuenta de más,
nunca de menos.

Añadirlo al binario cambia el contrato de la respuesta y merece su propio ADR; no se hace en esta
ronda y queda declarado.

## 6 · La intersección: 13 tareas, y el trade no se publica

Tareas en las que **ninguna** de las dos ramas truncó y que las dos midieron: **13 de 140**.

Con el suelo de 70 tareas que fija el ADR 0201, **el trade no se publica**. No porque su resultado sea
incómodo —que lo es, ver §7— sino porque 13 tareas no tienen potencia para distinguir un efecto de una
casualidad (R73). Las 13 están publicadas por `id` en `examples/calidad-banco-v93-analisis.json`.

## 7 · El resultado incómodo, publicado

| | nota |
| --- | ---: |
| sin instrucción (tope 96, truncado al 99,29 %) | 0,5646 |
| sin instrucción (tope 512, truncado al 85,71 %) | **0,6044** |
| **Δ al quitar el corte** | **+0,0398** |

P2 pedía **≥ +0,15** y se falsa con **+0,0398**, por debajo incluso del +0,05 que el criterio de
falsación marcaba como «el truncamiento no explica la caída».

**La lectura:** el truncamiento cuesta **cuatro centésimas** de nota, no quince. El brazo sin
instrucción es peor porque es peor, no porque se le cortara la respuesta. La comparación de la ronda 92
era **más válida de lo que esta ronda suponía al abrirla**, y eso se publica aunque contradiga la
hipótesis de partida.

**La lectura que NO se hace:** que el brazo sea bueno. Con el 85,71 % de sus respuestas cortadas, su
0,6044 es una cota inferior y su acierto (0,4643) es el de un sistema que no termina las tareas. La
conclusión correcta no es «el corte no importa» sino **«el corte no era el problema principal»**.

## 8 · Cómo se reproduce

```bash
.venv/Scripts/python.exe scripts/measure-banco-v93.py --tareas 140 --brazos sin_instruccion
.venv/Scripts/python.exe scripts/measure-banco-v93.py --tareas 35 --brazos con_instruccion
.venv/Scripts/python.exe scripts/cuenta-truncadas-v93.py
.venv/Scripts/python.exe scripts/analiza-banco-v93.py
```
