# Fase 5 · re-medición de los cuatro ejes (T55–T63)

> Cierra la fase 5 de la ronda 91. La pregunta de la fase no era «¿mejoran los ejes?» sino **«¿siguen
> midiendo si las respuestas son cortas?»**. La respuesta, medida: uno mejora la razón y sigue sin
> ser medible, otro pierde la muestra, y el criterio de ganancia por categoría **no se cumple**.

## 0 · Lo que esta fase cambia

| | `v4.3.8` | ronda 91 |
| --- | ---: | ---: |
| `capacidad_solo_tejido` | 0,375000 (`p` = 0,7266) | **1,000000 (`p` = 0,1250)** |
| `cobertura_coste` | 0,671403 | **0,690303** |
| `coherencia` | 0,375000 · retirada | **retirada** |
| `versatilidad` | 0,200000 | **0,200000** |
| R115 (≥3 categorías con ≥+6) | — | **no se cumple: 0 de 3** |
| **capacidad** | **63,46** | **63,46** |

**La capacidad no se mueve en esta fase, y eso es el resultado.** Los tres ejes que cuentan siguen sin
cruzar el umbral de significación o sin llegar al criterio de ganancia, así que no hay nada que cobrar.

## 1 · T55 · los cuatro ejes con el instrumento nuevo

`docs/benchmarks/manifestacion-v91.md` con la tabla completa —`eje | banco1 | banco2 | control |
nivel | cuello | resolución | ¿cuenta? | ¿invertido?`— y la suma de resoluciones:

$$\sum = 0{,}7500 + 0{,}0620 + 1{,}0000 = \mathbf{1{,}8120} < 2{,}00 = R38$$

**La suma no baja al retirar `cobertura_coste`.** El eje sale de la fórmula (R144) pero su **resolución
sigue contando**, porque el eje sigue medido aunque no puntúe. Quitarla también sería darse una
ventaja por haber retirado un instrumento malo.

## 2 · T56 · el control negativo por eje, re-hecho (R92)

Un control medido con otras respuestas **no gobierna** el eje nuevo, así que se vuelve a medir con las
respuestas cortas:

| eje | señal real | barajada | caída | desenlace |
| --- | ---: | ---: | ---: | --- |
| capacidad | 1,000000 | 0,500000 | +0,500000 | **`efecto real`** |
| cobertura | 0,690303 | 0,5 | +0,190303 | `efecto real` |
| coherencia | 0,375000 | 0,520833 | **−0,145833** | **`efecto real (negativo)`** |
| versatilidad | 0,200000 | — | — | `fragil` |

**El control de capacidad sobrevive:** barajar la tarea devuelve exactamente 0,5, que es lo que da el
azar cuando los dos lados aciertan lo mismo. La señal es real; lo que falta es muestra.

## 3 · T57 · la coherencia, con los dos denominadores

| denominador | valor | ¿se publica? |
| ---: | ---: | --- |
| 3 (ronda 87) | 0,375000 | **no**: otro tamaño de consulta |
| **2 (vigente)** | **0,375000** | **sí** |

Coinciden, y **eso no las hace comparables** (R123): con otro denominador la misma cantidad de residuo
da otro cociente. Solo se publica la del denominador vigente, y el eje **no vuelve a la fórmula**
porque su control sigue siendo negativo.

## 4 · T58 · `capacidad_solo_tejido` con las respuestas cortas

Medido sobre el banco ciego (80 tareas), formato corto, `k = 2` (R140), juez vigente. **166
generaciones** declaradas y ejecutadas.

| | largas (`v4.3.8`) | **cortas (ronda 91)** |
| --- | ---: | ---: |
| solo tejido | 3 | **4** |
| solo router | 5 | **0** |
| ambas | — | 32 |
| ninguna | — | **44** |
| estado | 0,375000 | **1,000000** |
| `p` (McNemar exacto) | 0,7266 | **0,1250** |
| **¿medible?** | **no** | **no** |

**El tejido gana 4-0 y el eje sigue sin ser medible.** Con cuatro discordantes el `p` exacto de dos
colas es $2 \times (1/2)^4 = 0{,}125$; hacen falta **6** todos a favor para bajar de 0,05.

Y el dato que explica por qué: **44 de 80 tareas no las resuelve nadie** con el formato corto. El
formato corto hace que tejido y router empaten —32 aciertan los dos, 44 fallan los dos— y el eje
pierde justo la muestra en la que compara. **Un cambio que iguala a los dos contendientes destruye el
eje que los compara**, y eso no es una mejora del eje.

> **Contraste de `V90-2`.** La ronda 90 dejó abierto que el eje «daría 0,500 con `sintesis_por_tipo`».
> Con respuestas cortas da **1,000000**, mejor todavía, y con `p = 0,125` la conclusión es idéntica:
> **no medible**. `V90-2` se cierra **falsado**, no cumplido: la ganancia no se reproduce con la
> significación que el ticket pedía, y el estado no se mueve.

## 5 · T59 · `tareas_compuestas_resueltas` — declarado, no ejecutado

**No se mide** (R124). Su banco es `collective-intelligence-v78-p1.json`: 61 tareas con roles, nichos
y multipotencial, y re-medirlo con el formato corto exige **244 generaciones** más el calentamiento
sobre una estructura que el medidor de esta fase no toca.

```bash
.venv/Scripts/python.exe scripts/measure-ejes-cortos-v91.py --compuestas
```

`V90-4` **se re-declara** con ese comando literal en vez de cerrarse. El ítem sigue en 0,028689 y **no
se rellena el hueco con un número** (R124 / §10 del prompt).

## 6 · T60 · la ganancia por categoría (R115)

Criterio **≥3 categorías con ≥+6 puntos**, declarado sin mover.

| categoría | n | tejido | router | ganancia |
| --- | ---: | ---: | ---: | ---: |
| matemáticas | 20 | 0,7332 | 0,6735 | **+5,97** |
| uso de herramientas | 20 | 0,6341 | 0,6046 | **+2,94** |
| creatividad | 20 | 0,3258 | 0,3258 | **+0,00** |
| código | 20 | 0,6009 | 0,6245 | **−2,36** |

**0 de 3.** Y el detalle importa más que el agregado: matemáticas se queda en **+5,97**, a **tres
centésimas** del umbral. Redondear a «+6» habría convertido 1 de 3 en un cumplimiento que no existe,
y por eso el criterio no se mueve.

## 7 · T61 · huérfanos y backlog

```bash
.venv/Scripts/python.exe scripts/audit-tickets.py
```

```
auditoria de 155 tickets
  cerrado               92
  falsado               10
  eliminado_con_ADR     45
  abierto_con_dueno      8
  huerfano               0
```

**Cero huérfanos** (R29). El backlog pasa de **8 de 15** a **6 de 15**:

| ticket | resultado |
| --- | --- |
| `V90-1` | **cerrado (parcial)**: se cobraron latencia y tokens con medición nueva (−3,6992); `calidad_del_banco` pasa a `V91-1` |
| `V90-2` | **falsado**: 1,000000 con `p = 0,125`, no medible |
| `V90-3` | **cerrado**: el eje sale de la fórmula (−2,6856) |
| `V90-4` | **re-declarado** con su comando literal |
| `V91-1` | **nuevo**: `calidad_del_banco` sigue con el juez de 1 componente |

`V90-1` se cierra **parcial** a propósito: la ronda cobró lo que volvió a medir y deja abierto lo que
no midió. Cerrarlo entero habría escondido la mitad no pagada.

## 8 · T62 · las 21 etiquetas humanas (R125)

```bash
.venv/Scripts/python.exe -c "import json;d=json.load(open('examples/juez-etiquetas-v88.json'));print(sum(1 for x in d['etiquetas'] if x.get('etiqueta')),'de',len(d['etiquetas']))"
# 0 de 21
```

**Sigue en 0 de 21 y el hueco sigue.** R125 lo dice con esas palabras: la etiqueta humana **no la pone
el sistema**. La hoja ciega (`juez-hoja-ciega-v88.json`, sin la nota del juez) y la plantilla
(`juez-etiquetas-v88.json`, 21 filas con la columna vacía) están entregadas, y quién las cierra está
escrito en [`etiquetas-humanas-v90.md`](etiquetas-humanas-v90.md). El sistema **no rellena** la
columna: puntuar puede, etiquetar de referencia no.

## 9 · T63 · consolidación

```bash
.venv/Scripts/python.exe scripts/measure-ejes-cortos-v91.py --seco        # 166
.venv/Scripts/python.exe scripts/measure-ejes-cortos-v91.py               # 166 ejecutadas
.venv/Scripts/python.exe scripts/analiza-ejes-cortos-v91.py                # los cuatro ejes
.venv/Scripts/python.exe scripts/audit-tickets.py                          # 0 huérfanos
bash scripts/preflight.sh
```

| artefacto | qué contiene |
| --- | --- |
| `examples/ejes-cortos-v91.json` | 2 células × 80 tareas ciegas en formato corto (166 generaciones) |
| `examples/ejes-cortos-analisis-v91.json` | los cuatro ejes, el control re-hecho y la ganancia por categoría |
| `docs/benchmarks/manifestacion-v91.md` | la tabla de los cuatro ejes con resolución y cuello |
| `docs/operations/backlog.md` | 6 de 15, con los tres cierres y el ticket nuevo |

## 10 · Lo que esta fase deja dicho

1. **Un eje puede pasar de 0,375 a 1,000 y seguir siendo el mismo cero.** Lo que decide es el `p`.
   Cambiar de formato movió la razón de 3:5 a 4:0 y dejó el `p` en 0,125.
2. **Un formato que iguala a los dos contendientes destruye el eje que los compara.** 44 de 80 tareas
   no las resuelve nadie con respuestas cortas: el eje se queda sin muestra justo donde mide.
3. **La trampa era reutilizar el volcado de 140 tareas** en el banco de 80. Costó 166 generaciones
   medirlo bien; habría costado cero y habría sido un número inventado.
4. **El router es la primera célula sola, no el ganador por self-consistency.** La primera versión de
   este análisis usó el segundo y publicó `cobertura_coste = 0,500`: un cociente con el denominador
   cambiado. Se corrigió la **definición**, no el número — que es la diferencia entre arreglar el
   instrumento y maquillar la cifra.
5. **`+5,97` no es «+6».** El criterio de R115 se queda a tres centésimas y se publica el no.
