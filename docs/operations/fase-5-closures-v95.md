# Fase 5 · el ganador sobre el banco entero · cierre de T47–T56

**Ronda 95 · 10 tickets · 140 generaciones ejecutadas.**

La fase pregunta si el formato que ganó en `codigo` y `depuracion` (F3 `codigo-sin-prosa`) paga
sobre las 140 tareas. La fase 4 respondió que **no paga en las dos categorías**, con un neto
estimado de **−0,158999**. Esta fase lo convierte en **medición sobre las 140** y el resultado es
**peor todavía**: **−0,219340**.

El ganador sube la calidad del banco **+0,0523** de nota y el acierto **+12,86 puntos**, y a cambio
multiplica los tokens por **2,51** (39,44 → 98,85). Con los pesos del contrato, la ganancia vale
**+0,209200 + 0,257200 = +0,466400** y el coste **−0,685740**. **No paga, y el formato no se cablea.**

## 1 · T47 · El sello del banco canónico, y el hueco de T26

| qué | valor |
| --- | --- |
| banco | `examples/judge-tasks.json` |
| `sha256` canónico (`separators=(",", ":")`, `sort_keys=True`) | `6146a9c9e301e3d66deafaebe98830ed187f71ea714d9e3c25549a3f1d85528a` |
| sello publicado en T26 | **ninguno** — solo los dos bancos ciegos |

**El hueco, dicho sin adornos:** T26 selló `ciego-1-v82.json` (`a64c19bf…`) y `ciego-2-v82.json`
(`40b883d4…`), y el baseline dejó escrito «el canónico se sella en T26» **sin publicar el valor**.
T47 pide «el mismo `sha256` que en T26» y en T26 no hay con qué comparar. **Se publica aquí, y se
declara que el sello del canónico es posterior a las 120 generaciones de la fase 4.**

No invalida la fase 4: esa fase midió **20 tareas por categoría** con su propio sello en
`formatos-v95-resultados.json`, y el banco no cambió entre las dos (el sello se calcula sobre el
fichero y el fichero no se tocó). Lo que queda demostrado es que **T26 se cerró con la casilla del
sello a medias**, y eso es el patrón que R72 existe para impedir.

Comando de comprobación:

```bash
.venv/Scripts/python.exe -c "import json,hashlib,pathlib;d=json.loads(pathlib.Path('examples/judge-tasks.json').read_text(encoding='utf-8'));print(hashlib.sha256(json.dumps(d,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest())"
```

## 2 · T48 · La medición

```bash
.venv/Scripts/python.exe scripts/measure-banco-v94.py --tareas 140 \
  --brazos razonado_breve \
  --instruccion-razonada examples/formato-f3-codigo-sin-prosa.txt \
  --salida examples/calidad-banco-v95.json
```

Tope 512, plantilla `completion-crudo`, **solo cambia la instrucción de sistema** — el mismo
contrato que la fase 4, aplicado ahora a las siete categorías.

| qué | valor |
| --- | --- |
| contrato | `contrato-generacion-v94.json` · tope **512** · plantilla `completion-crudo` |
| `sha256_conjunto` | `8e8674e0419f2673f97617b64829b590406187d94c6baecc7d742438aa8e444f` |
| generaciones | **140** · `completo: true` |

**Lo que se predijo en el §2 de la versión anterior de este acta:** «el neto será **más negativo**
que −0,159». **Se cumplió:** −0,219340 frente a la estimación −0,158999. La predicción era
aritmética y acertó por el signo y por la magnitud.

## 3 · T49 · El truncamiento

| qué | valor | umbral |
| --- | --- | --- |
| truncadas | **6 de 140** | — |
| porcentaje truncado | **4,29 %** | ≤ 20 % (R156) |
| comparable | **sí** | — |

Un 4,29 % de respuestas cortadas en el tope de 512 tokens no invalida la comparación: R156 exige
≤ 20 % y hay margen de 15,71 puntos. **La comparación es legal.** (Las 6 truncadas están en
`depuracion`, que es la categoría que más tokens gasta con el formato nuevo: 242,15 de media.)

## 4 · T50 · Los seis ítems, medidos juntos (R152)

| ítem del contrato | antes | después | estado antes | estado después | peso | Δ puntos |
| --- | --- | --- | --- | --- | --- | --- |
| `calidad_del_banco` | 0,5082 | **0,5605** | 0,5082 | 0,5605 | 0,04 | **+0,209200** |
| `acierto_del_banco` | 0,3500 | **0,4786** | 0,3500 | 0,4786 | 0,02 | **+0,257200** |
| `cobertura_de_categorias` | 1,0000 | **1,0000** | 1,0000 | 1,0000 | — | (sin peso) |
| `tokens_por_tarea` | 39,44 | **98,85** | 0,380325 | 0,151745 | 0,03 | **−0,685740** |
| `latencia_p50` | 940,4 ms | **1 298,1 ms** | 1,0000 | 1,0000 | — | (sin peso) |
| `throughput` | 16,5449 tok/s | **15,7536 tok/s** | 1,0000 | 1,0000 | — | (sin peso) |

**6 de 6 medidos con el contrato nuevo.** Ninguno queda con el valor viejo, que es lo que R152
exige para cobrar cualquiera de ellos.

`acierto_del_banco` son **67 de 140** correctas con el umbral del juez (antes 49). La nota media y
el acierto **suben los dos**: no es un artefacto de umbral, es que las respuestas son mejores.

### R163 · La latencia que el ítem no cobra

| qué | valor |
| --- | --- |
| `latencia_p50` | **1 298,1 ms** · meta 1 430 ms → el ítem cobra **1,0000** |
| `latencia_p95` | **30 718,4 ms** · meta 1 430 ms → **21,5 veces la meta** |
| `no_cobrado_por_el_item` | **`true`** |

Una mediana dentro de meta con una cola de **30,7 segundos** es exactamente el caso que R163 existe
para publicar. El ítem `latencia_p50` cobra **1,0000** —está dentro de meta— y el p95 se publica al
lado para que nadie lea «la latencia está bien» cuando una de cada veinte tareas tarda medio minuto.
La cola sale de `depuracion` con la instrucción de 932 caracteres: el modelo razona hasta el tope.

## 5 · T51 · El neto del banco entero, medido

| concepto | valor |
| --- | --- |
| `calidad_del_banco` | **+0,209200** |
| `acierto_del_banco` | **+0,257200** |
| `tokens_por_tarea` | **−0,685740** |
| **neto del banco entero** | **−0,219340** |

Se publica en `examples/neto-del-banco-v95.json`, en la palanca `f3-codigo-sin-prosa-en-las-dos`,
con `neto_del_banco_medido_sobre_140: -0.21934` y `medido_en_la_fase_5: true`. **El `neto_del_banco`
de la palanca (−0,158999, la cota superior de la fase 4) no se sobreescribe**: se añade la medición
al lado, porque un concepto con dos cifras necesita que la más fuerte esté etiquetada (R123).

### Por categoría

| categoría | nota antes | nota después | tokens antes | tokens después | ¿gana? |
| --- | --- | --- | --- | --- | --- |
| `codigo` | 0,6465 | **0,8416** | 91,35 | 271,80 | **sí** (+0,1951) |
| `depuracion` | 0,6415 | **0,7905** | 112,00 | 242,15 | **sí** (+0,1490) |
| `uso_herramientas` | 0,4359 | **0,5148** | 22,45 | 67,60 | **sí** (+0,0789) |
| `matematicas` | 0,7122 | **0,7185** | 14,20 | 26,50 | sí (+0,0063) |
| `conocimiento` | 0,4475 | **0,4642** | 12,85 | 15,00 | sí (+0,0167) |
| `creatividad` | 0,2190 | **0,2327** | 15,25 | 43,60 | sí (+0,0137) |
| `razonamiento` | 0,4546 | **0,3609** | 7,95 | 25,30 | **NO (−0,0937)** |

**Seis de siete suben y una baja.** La única que baja es `razonamiento`, y baja **9,37 puntos** de
nota gastando **3,2 veces** más tokens: el peor par de la tabla con diferencia. El formato pide
«sin prosa, solo el resultado», y en razonamiento la prosa **era** el resultado.

`categorias_donde_gana` y `categorias_donde_pierde` quedan escritas en el artefacto, que es lo que
R164 exige para que la decisión no dependa de mirar la tabla a ojo.

## 6 · T52 · P5, falsada por el signo

**La predicción, escrita antes de medir:** el neto sería **> 0** y la capacidad subiría **≥ +0,30**.

| condición de P5 | valor medido | veredicto |
| --- | --- | --- |
| neto del banco > 0 | **−0,219340** | **no se cumple** |
| Δ capacidad ≥ +0,30 | **0,00** | **no se cumple** |

**P5 queda `falsado` por las dos condiciones y no por una.** Una falsación por el signo del neto es
la más limpia que puede haber: no depende de un umbral discutible, sino de si el número es positivo
o negativo.

## 7 · T53 · El cierre, `falsado`, y el bloqueo

**T53 se cierra `falsado`**, con el artefacto en `examples/neto-del-banco-v95.json` y la cifra
**−0,219340**.

**R11 aplicada:** la cifra que baja se publica. La capacidad **no sube**; el formato que subía dos
categorías **cuesta 0,22 puntos** sobre el banco entero.

El bloqueo está sujeto por `tests/python/test_neto_del_banco.py`: **12 tests, 0,76 s**. Los tres
últimos son nuevos y cubren el acoplamiento del §8:

| test | qué impide |
| --- | --- |
| `test_una_palanca_no_cableada_con_la_ronda_subida_falla` | subir `RONDA_ACTUAL` sin cablear (R159) |
| `test_una_palanca_cableada_con_la_ronda_vieja_falla` | cablear y dejar la fórmula en el contrato viejo |
| `test_cableada_y_con_la_ronda_subida_pasa` | que el control no sea un «siempre rojo» |

El tercero es el que hace que los otros dos sirvan: un guardián que solo sabe decir «no» no
distingue un árbol malo de un guardián roto.

## 8 · T55 · La fórmula sigue cobrando el contrato que el binario ejecuta (R159)

`scripts/compute-capacity.py` lee `examples/calidad-banco-v{RONDA_ACTUAL}-analisis.json`. Aquí hay
un análisis v95 y, sin embargo, **`RONDA_ACTUAL` se queda en 94**. La razón no es comodidad: el
neto es negativo, el formato **no se cablea** y por tanto el binario **sigue ejecutando el contrato
de la ronda 94**. Subir el número haría que la fórmula describiera un banco que el producto no
corre — el defecto exacto que R159 cerró en la ronda 94, entrando por otra puerta.

**Un control que existe y no gobierna no es un control**, así que R164 lo sujeta en
`scripts/check-rules.py` con `_problemas_del_cableado()`, y gobierna **en los dos sentidos**:

| estado del árbol | veredicto |
| --- | --- |
| palanca medida no cableada · `RONDA_ACTUAL = 94` | **verde** (el árbol de hoy) |
| palanca medida no cableada · `RONDA_ACTUAL = 95` | **rojo** — «la formula cobraria un contrato que el producto no ejecuta» |
| palanca medida cableada · `RONDA_ACTUAL = 94` | **rojo** — «la formula no cobra el contrato que el producto ejecuta» |
| palanca medida cableada · `RONDA_ACTUAL = 95` | **verde** |

Se probó en vivo subiendo el número a 95 y viendo el rojo, y se revirtió con
`git checkout -- scripts/compute-capacity.py`. La salida quedó así:

```
  x regla 164: el neto del banco no gobierna el cableado
      f3-codigo-sin-prosa-en-las-dos: no cableada y RONDA_ACTUAL = 95; la formula cobraria un
      contrato que el producto no ejecuta (R164)
```

Y el artefacto lo declara sin que nadie lo redacte: `analiza-fase5-v95.py` escribe
`contrato_del_producto_cambia = neto > 0`, que hoy es **`false`**, con
`contrato_del_producto = "v94-con-instruccion (el neto no paga, R164)"`.

## 9 · T54 · No aplica, y se dice por qué

**T54 exige cablear el formato, y cablearlo pedía neto > 0 (R164); con −0,219340 no se cablea.**
No es «no aplica»: es la hipótesis «cablear F3 sube la capacidad», y se falsa con la medición del
§5. Cablear hoy habría llevado la capacidad de 68,52 a **68,30** (−0,22), y el bloqueo de T53 no lo
habría permitido de todos modos.

## 10 · T56 · La capacidad, y su Δ

```
CAPACIDAD: 68.52
```

| qué | valor |
| --- | --- |
| capacidad de la ronda 95 | **68,52** |
| capacidad de la ronda 94 (base) | **68,52** |
| **Δ de la ronda 95** | **0,00** |
| para la base de R38 (68,92) | faltan **+0,40** |
| para el objetivo de un minor (70,92) | faltan **+2,40** |

**Cero. Y el cero es el resultado correcto.** La ronda encontró que el formato que subía dos
categorías cuesta más de lo que da; publicar 68,52 otra vez es la consecuencia honesta de no
cablearlo. Lo que la ronda sí gana es saberlo **medido sobre las 140** y no estimado: la cota
superior de la fase 4 (−0,158999) se quedó corta, y la medición real es **−0,219340**.

Un Δ de 0,00 no paga un minor (R38 exige **+2,00**). La ronda 95 **no puede emitir `v4.4.0`**.

## 11 · El resumen de los diez tickets

| # | estado | artefacto | qué se hizo | cifra |
| --- | --- | --- | --- | --- |
| **T47** | cerrado | `examples/judge-tasks.json` | el sello del canónico, publicado | `6146a9c9…` |
| **T48** | cerrado | `examples/calidad-banco-v95.json` | las 140 tareas | 140 gen · `completo: true` |
| **T49** | cerrado | `examples/calidad-banco-v95.json` | el truncamiento (R156) | **4,29 %** ≤ 20 % |
| **T50** | cerrado | `examples/calidad-banco-v95-analisis.json` | los seis ítems juntos (R152) | **6 de 6** |
| **T51** | cerrado | `examples/neto-del-banco-v95.json` | el neto medido, con su signo | **−0,219340** |
| **T52** | **falsado** | `examples/calidad-banco-v95-analisis.json` | P5: neto > 0 y Δ ≥ +0,30 | **−0,219340 · 0,00** |
| **T53** | **falsado** | `tests/python/test_neto_del_banco.py` | el bloqueo si neto ≤ 0 | **12 tests** |
| **T54** | **falsado** | `examples/neto-del-banco-v95.json` | cablear F3 | exigía neto > 0 |
| **T55** | cerrado | `scripts/check-rules.py` | que la fórmula lea el contrato ejecutado | control **bidireccional** |
| **T56** | cerrado | `scripts/compute-capacity.py` | la capacidad y su Δ | **68,52 · Δ 0,00** |

## 12 · Lo que esta fase deja dicho

1. **Una cota superior no es una medición.** La fase 4 estimó −0,159 con el peor caso en `p50`
   saturado; la medición da −0,219. La estimación acertó el signo y se quedó corta en magnitud.
2. **Ganar seis de siete categorías no es ganar.** La que pierde (`razonamiento`, −0,0937) y el
   precio de las otras seis (×2,51 tokens) dan un neto negativo. **Contar categorías ganadas no es
   medir**; es contar.
3. **El control tiene que gobernar en los dos sentidos.** Un guardián que solo impide subir
   `RONDA_ACTUAL` deja pasar cablear sin subirla, y ese error también publica una cifra falsa.
4. **Un cero se publica.** La capacidad no se movió y eso es un resultado, no un fracaso de la
   ronda: la ronda evitó una bajada de 0,22 puntos.
