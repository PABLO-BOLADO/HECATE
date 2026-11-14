# Presupuesto de generación de la ronda 95

> **R124** (se declara y se ejecuta), **R157** (reparto por prioridad) y **R166** (lo declarado y
> no ejecutado se publica con su motivo, y **se devuelve**).

## 1 · Lo declarado, leído del baseline

| fase | qué | declarado | prioridad | ejecutado |
| --- | --- | ---: | --- | ---: |
| **3 · T28** | el eje de capacidad sobre 140 tareas | **140** | **1** (cierra la excusa de 4 rondas) | **0** (§3: se devolvieron) |
| **4 · T36** | `codigo` × 3 formatos | **60** | **2** (decide la ruta A) | **60** |
| **4 · T37** | `depuracion` × 3 formatos | **60** | 2 | **60** |
| **5 · T48** | el ganador sobre las 140 canónicas | **140** | **3** (R152, los seis ítems) | — |
| — | margen para repeticiones y fallos de red | **40** | — | — |
| **total declarado** | | **440** | techo 500 | — |

**El total es leído, no sumado:** `440` está en `docs/operations/prompt95-baseline.md` §5 y en el
libro de obra (`presupuesto_declarado`), y este documento lo copia de ahí para que no haya dos
cifras.

## 2 · Orden de sacrificio, declarado antes (R157.3)

Si el presupuesto no llega, **se recorta la fase 5**, que cierra `propuesta_con_ADR` con su comando
literal, y **el formato no se cablea**. **No se recorta la fase 3**: es la que la ronda 94 ya aplazó
una vez y la única cuyo aplazamiento ya está escrito (V94-2).

## 3 · La fase 3 se ejecuta con **0 generaciones**, y el presupuesto se devuelve

**El presupuesto de 140 para la fase 3 no se ha gastado, porque no hacía falta.** Medido antes de
generar una sola respuesta:

| comprobación | resultado |
| --- | --- |
| banco ciego 1 (`ciego-1-v82.json`) | **80 tareas** |
| banco ciego 2 (`ciego-2-v82.json`) | **60 tareas** |
| unión | **140 tareas** |
| ¿son disjuntos? | **sí** |
| ¿la unión **es** el banco canónico? | **sí** (`union == banco == True`) |
| filas de `emergence-raw-v2.json` | **840 = 140 tareas × 6 células** |
| ¿cubre los dos bancos ciegos? | **sí, entero** |

**Las respuestas que el eje necesita ya estaban en disco desde la ronda 79.** El eje de capacidad
mide tejido contra mejor célula sobre `emergence-raw-v2.json`, que tiene las seis células y las 140
tareas; lo que faltaba no era dato, era **cobertura**: el artefacto `eje-capacidad-v87.json` se
midió sobre **80** tareas (solo el banco ciego 1) y nunca se midió sobre las 140.

**No es un cambio de instrumento (R14).** Es el **mismo** volcado, el **mismo** juez y la **misma**
fórmula, con la muestra completa en vez de la mitad. La medición que faltaba es de aritmética, no de
generación.

**Lo que se devuelve (R166.4):** **140 generaciones** vuelven al presupuesto disponible de la ronda
siguiente.

| concepto | generaciones |
| --- | ---: |
| declarado para la fase 3 | 140 |
| **ejecutado en la fase 3** | **0** |
| **devuelto a la ronda 96** | **+140** |

**Y hay una asimetría que conviene dejar escrita**, porque es la lección de la ronda 94 al revés:

| ronda | qué dijo | qué era |
| ---: | --- | --- |
| **94** | «el presupuesto (438) está gastado» para un trabajo de 140 | **excusa**: quedaban 230 y cabía 1,64 veces |
| **95** | «el eje cuesta 140 generaciones» | **de más**: cuesta 0, y el dato estaba desde la ronda 79 |

**Las dos veces el error fue el mismo:** nadie comprobó el presupuesto contra el dato. En la 94 se
publicó una negativa sin mirar; en la 95 se heredó una estimación sin mirar. R166 obliga a publicar
la diferencia, y la diferencia aquí es **140**.

## 4 · Estado al cerrar la fase 4

| fase | declarado | ejecutado | desviación |
| --- | ---: | ---: | ---: |
| 0 | 0 | 0 | 0 |
| 1 | 0 | 0 | 0 |
| 2 | 0 | 0 | 0 |
| **3** | **140** | **0** | **−140 (devueltas)** |
| **4** | **120** | **120** | **0** |
| 5 | 140 | — | — |
| **acumulado** | **400** | **120** | **−280 disponibles** |

`ejecutado / declarado` de lo abierto hasta aquí = **120 / 400 = 0,300**. R166 exige publicar cuántas
quedaban y por qué no se usaron:

- **Fase 3 · quedaban 140 y se devolvieron.** No por presupuesto: por **medición**. El ADR 0211
  demostró que los dos bancos ciegos son una partición exacta del banco canónico (80 + 60 = 140) y
  que `emergence-raw-v2.json` ya trae las 140 tareas × 6 células desde la ronda 79. La medición
  costaba **0 generaciones**, no 140. Es el caso 3 de R166: no era presupuesto, era una decisión, y
  se escribe como decisión con su motivo.
- **Fase 5 · 140 disponibles y sin empezar.** Es la siguiente, y no se ha recortado.

## 5 · Estado al cerrar la fase 5

| fase | declarado | ejecutado | desviación |
| --- | ---: | ---: | ---: |
| 0 | 0 | 0 | 0 |
| 1 | 0 | 0 | 0 |
| 2 | 0 | 0 | 0 |
| **3** | **140** | **0** | **−140 (devueltas)** |
| **4** | **120** | **120** | **0** |
| **5** | **140** | **140** | **0** |
| 6 | 0 | — | — |
| 7 | 0 | — | — |
| 8 | 0 | — | — |
| 9 | 0 | — | — |
| **acumulado** | **400** | **260** | **−140 disponibles** |

`ejecutado / declarado` de lo abierto hasta aquí = **260 / 400 = 0,650**. Las 140 que quedan son
las de las fases 6–9, que están declaradas en **0 generaciones**: los cuatro ejes, la deuda del
traspaso, el techo y la release se miden sobre artefactos que ya existen, no generando. **Si alguna
necesita generación, se declara antes de ejecutarla** (R124).

La fase 5 gastó sus 140 enteras y no devolvió ninguna: la pregunta era si el formato que ganó en
dos categorías paga sobre el banco entero, y eso exige las 140 tareas medidas con el contrato nuevo.
La respuesta costó 140 generaciones y fue **−0,219340**: el formato no se cablea.

**Ninguna fase se ha cerrado por presupuesto hasta aquí.** El orden de sacrificio de §2 no se ha
usado, y quedan **280** para la fase 5 (140) y el margen (40), con 100 de holgura sobre el techo.
