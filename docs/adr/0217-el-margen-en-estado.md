# ADR 0217 · El margen del ítem del minor estaba en estado, y el bucle tiene nombre

- **Estado:** Aceptado
- **Fecha:** 2026-11-14
- **Ronda:** 96 · fase 0 (T8)
- **Reglas:** R98 (errata formal), R123 (un concepto, una cifra), R133 (la condición se deriva
  ejecutando la fórmula), R134 (el cuello se nombra con su tabla), R158 (una conclusión sobre un
  instrumento defectuoso se reabre con su precio), R168 (nueva), R171 (nueva)

## 1 · Qué se publicó

`docs/operations/traspaso-p95.md` §3, fila 1, y §6:

> | 1 | **La rampa de `tareas_compuestas_resueltas`** | el agente | ronda 96 | una fila de 4 de
> 4 ejecutada; margen **3,9836**, no bloqueada por R10 |

> `tareas_compuestas_resueltas` · margen **3,9836** · **la única que puede dar sola los 1,65 que
> faltan**

**Y el ADR 0206 §6 ya tenía la errata escrita, en la misma página:**

> | margen **+3,89** | el margen de **estado** es 3,99, pero el de **puntos** es **0,0656** |

Es decir: el documento que la ronda 95 citaba **contenía la advertencia**, y la ronda citó la mitad
del número y no la advertencia. **No fue un error de medición: fue un error de lectura del propio
instrumento**, y por eso vuelve.

## 2 · Qué mide de verdad

El ítem se cobra con una rampa de cuatro bancos (`base × confirman/4`), peso **0,04**. Ejecutada la
fórmula con los valores del artefacto:

| confirman | factor | valor | aporta (puntos) |
| ---: | ---: | ---: | ---: |
| **1 (hoy)** | 0,25 | 0,004098 | **0,016392** |
| 2 | 0,50 | 0,008197 | 0,032784 |
| 3 | 0,75 | 0,012295 | 0,049180 |
| **4 (techo)** | 1,00 | 0,016393 | **0,065572** |

$$\text{margen\_puntos} = (0{,}016393 - 0{,}004098) \times 0{,}04 \times 100 = \mathbf{0{,}04918}$$

**El 3,9836 es `margen_estado`:** `(1,00 − 0,004098) × 0,04 × 100`. Es decir, **lo que aportaría si
el ítem llegara a 1,000 de estado**, cosa que **no puede ocurrir**: el ítem es
`tareas_compuestas_resueltas` sobre 61 tareas y el tejido resuelve **1**, así que su máximo
alcanzable en la rampa es `16/61 = 0,2623` de estado, y el techo en puntos es **0,0656**.

**El techo del ítem son 0,0656 puntos aunque el tejido resolviera las 61 tareas.** No puede pagar un
minor **ni siendo perfecto**: R38 pide +2,00.

## 3 · Cuánto valía el error

| qué | cifra |
| --- | ---: |
| margen publicado | **3,9836** |
| margen real (puntos) | **0,0492** |
| **factor de sobrevaloración** | **81,0×** |
| rondas que el traspaso 95 sugería dedicar a este ítem | 1 (la 96) |
| rondas que costó de verdad tenerlo como «la palanca del minor» | **desde la 88** (ocho rondas) |

**El error iba en la dirección que no se nota: hacía el ítem 81 veces más prometedor de lo que es.**
Un `medido: false` habría sido un estado legal (R124); un margen sin unidad **no es un hueco
declarado, es una cifra falsa con formato de cifra**.

## 4 · Qué cambia

1. **R168 · todo margen lleva su unidad en el nombre del campo.** `margen_puntos` o `margen_estado`,
   nunca `margen` a secas, y `margen_puntos ≤ techo_puntos` siempre. Se verifica en
   `examples/margenes-v96.json` (`item | peso | estado | margen_estado | techo_estado |
   margen_puntos | techo_puntos`) y en `check-rules.py --solo-margen-con-unidad`.
2. **`tareas_compuestas_resueltas` sale de la lista del minor**, cerrado con techo **0,0656** y la
   frase «no puede pagar un minor ni siendo perfecto». No se retira del cálculo: sigue aportando sus
   0,0164, que es lo que mide.
3. **El tablero se reordena por `margen_puntos`** (R135), no por el margen que cada artefacto
   publicara.

## 5 · La causa del bucle, y el segundo error de unidad de la misma ronda

**El prompt 96 trae el mismo defecto en el eje de capacidad**, y por eso se corrige aquí y no en la
fase 2. El prompt da **cuatro** cifras para la misma palanca y **ninguna** sale de ejecutar la
fórmula: `+0,30 a +2,57` (§2.2), `+0,93` y `+1,65` (§5.2), `+2,57` y `+3,00` (§0.2). Su fórmula del
§5.2, ejecutada en el caso base, da **−2,53** donde el prompt escribe **0,00**.

**La razón es la misma:** el eje **no compara 140 contra 140**, compara **22 pares discordantes**
(`estado = solo_tejido / (solo_tejido + solo_router)`, `1/22 = 0,045455` de paso). Ejecutada:

| k de 22 | estado | Δ puntos | `p` dos colas |
| ---: | ---: | ---: | ---: |
| **11 (hoy)** | 0,5000 | **0,00** | 1,0000 |
| **17** | 0,7727 | **+1,6364** | **0,0169** |
| **22** | 1,0000 | **+3,0000** | 0,0000 |

**El «83 de 140» es correcto para `n = 140` y no es el `n` del eje:** para 22 pares el umbral de
significancia son **17 de 22**. Mezclar los dos `n` es el mismo error de unidad que el margen: una
cifra con el denominador de otro experimento.

**La causa del bucle, con nombre y con cifra (R134):**

| condición | exige | hoy | con la compra | ¿cruza? |
| --- | ---: | ---: | ---: | :---: |
| **release** (R38) | 70,92 | 69,27 | **72,6033** | **sí** (+1,6833) |
| **compra** (ADR 0061 · A) | 80,00 | 69,27 | 72,6033 | **no** (−7,3967) |

**El proyecto lleva cinco rondas intentando llegar al 80 % por software para comprar algo que
bastaría con 72,60.** La condición que bloquea la compra **no es** la condición del release, y las
dos no se habían publicado juntas. Eso es lo que **R171** cierra, y **la decisión se eleva al
titular** (condición B del ADR 0061): esta ronda le da las dos cifras en la misma tabla y **no
compra, ni recomienda no comprar**.

## 6 · Qué conclusión se reabre (R158)

**Las rondas 88, 89, 92, 93 y 94 nombraron `tareas_compuestas_resueltas` como el ítem que podía
pagar el minor.** Esa conclusión se **reabre y se cierra** con esta tabla: el ítem no puede, ni
siendo perfecto (0,0656 < 1,65). Las cinco rondas no se retiran —midieron lo que midieron—, pero la
frase «es la palanca del minor» queda **superada** y cualquier documento que la repita se marca con
`superado_por` este ADR.

**Lo que sí queda en pie de esas rondas:** el diagnóstico del juez (ronda 94), la ley de latencia
(ronda 92) y la resolución de los ejes (ronda 95). Reabrir una conclusión de palanca no reabre las
de instrumento.

## 7 · La lección, en una línea

> **Un margen sin unidad se lee como el número que hace falta**, y un proyecto que espera a una
> palanca sobrevalorada 81 veces no está atascado por falta de esfuerzo: está atascado por una cifra
> que no llevaba denominador.

## 8 · Cómo se comprueba

```bash
# el margen real, ejecutando la rampa
.venv/Scripts/python.exe -c "print(round((0.016393-0.004098)*0.04*100, 5))"   # 0.04918

# el techo del ítem
grep -n "0,0656" docs/adr/0206-condicion-con-rampa.md

# el eje, con su n de verdad
.venv/Scripts/python.exe -c "import json;d=json.load(open('examples/eje-capacidad-v95.json'));print(d['discordantes'],d['solo_tejido'],d['solo_router'])"

# las dos condiciones, con su cifra
.venv/Scripts/python.exe -c "import json;d=json.load(open('examples/hardware-decision-v95.json'));print(d['capacidad_con_el_hardware_comprado'],d['condicion_a_del_adr_0061']['cumple_con_hardware'])"

# el contador de reglas, antes y despues de R168
.venv/Scripts/python.exe scripts/cuenta-reglas.py
```
