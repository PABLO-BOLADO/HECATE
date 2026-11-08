# ADR 0123 · Decisión de release: `v4.3.1`, no `v4.4.0`

- **Estado**: aceptado
- **Fecha**: 2026-11-07
- **Reglas**: R11, R38, R90, R87
- **Sustituye a**: la decisión de [`0117-release-v81.md`](0117-release-v81.md)
- **Ticket**: T59 de la ronda 82

## 1 · La decisión, en una línea

**Se emite `v4.3.1`.** No se emite `v4.4.0` porque **R38 no se cumple**: la capacidad **baja 4,03
puntos**, y el umbral exige **+2,00**.

## 2 · Los tres criterios, con su cifra

| criterio | umbral | medido | ¿cumple? |
| --- | --- | ---: | --- |
| **R38** · capacidad | **≥ +2,00** | **−4,03** | **no** |
| **R51** · tickets en estado válido | 0 prohibidos, 0 aplazados | **58 `cerrado`, 2 `falsado`, 0 prohibidos** | **sí** |
| **R90** · comparación contra el release donde cambió | instrumento declarado | `contra: v4.3.0`, `instrumento_cambio: true` | **sí** |

**Basta un «no» para que la versión sea `.1`.** No hay dos de tres, no hay media aprobación: el
criterio de versión es conjuntivo y se escribió antes de medir.

## 3 · Por qué el `.1` y no estirar un `.0`

Un `.0` significa **«esto entrega una capacidad nueva»**. Y esta ronda entrega tres cosas:

1. **Un instrumento mejor**: los cuatro ejes entran en la fórmula con 0,15 de peso (R88).
2. **Una medición más honesta**: dos bancos ciegos disjuntos, sellados antes de medir (R91), con un
   control negativo por eje (R92).
3. **Un resultado que no gusta**: la coherencia del tejido es **0,3750, por debajo del azar 0,5208**.

**Ninguna de las tres es una capacidad nueva.** Las tres son un cambio en cómo se mide, y el efecto es
negativo. Llamarlo `v4.4.0` sería el fraude contrario al que persigue el ADR 0066: apuntarse una
mejora de medición como si fuera una mejora del sistema.

## 4 · Las cuatro cifras de manifestación, con nivel y cuello (R87)

| eje | banco 1 (80) | banco 2 (60) | control | nivel | cuello |
| --- | ---: | ---: | --- | --- | --- |
| capacidad | **0,4444** (4/9) | **0,5714** (8/14) | `efecto real` | `manifiesta parcial` | **juez**: no distingue acuerdo de corrección |
| cobertura/coste | **0,4205** | **0,5207** | `efecto real` | `no manifiesta` | **coordinación**: consulta 3, resuelve 1 |
| coherencia | **0,3750** | **0,3889** | **`efecto real (negativo)`** | `manifiesta` | — |
| versatilidad | **0,0000** (0/2) | **0,0000** (0/2) | `fragil` | `no manifiesta` | **pool**: un solo `Specialist` |

Detalle en [`manifestacion-v82.md`](../benchmarks/manifestacion-v82.md).

## 5 · Los tres huecos del cierre del v81

| hueco | qué era | cómo se cierra | ¿cerrado? |
| --- | --- | --- | --- |
| **1 · R38 sin cumplir** | 74,41 vs 74,41 = **+0,00** contra `v4.3.0` | R88 mete los ejes en la fórmula; R90 fija contra qué release se compara | **sí, y el resultado es −4,03**: el hueco se cierra **declarando el incumplimiento**, no tapándolo |
| **2 · sin banco ciego** | medición sobre las 140 tareas de siempre | R91: dos bancos disjuntos, sellados con `sha256` antes de medir | **sí**, con la ceguera declarada como **parcial** |
| **3 · 23 documentos** | consolidados en 4 ficheros | R89: ruta pedida y ruta entregada son dos campos distintos | **sí**, salvo T9, que queda declarado |

**El hueco 1 no se cierra subiendo la cifra: se cierra diciendo la verdad sobre ella.** Un prompt que
solo admite cerrar el hueco si el número sube es un prompt que compra el número.

## 6 · Qué se entrega, en una tabla

| | valor |
| --- | --- |
| versión | **`v4.3.1`** |
| capacidad | **70,38 %** (era 74,41 %) |
| delta contra `v4.3.0` | **−4,03** |
| ítems en la fórmula | **25** (eran 22) |
| peso de los cuatro ejes | **0,15**, con la suma de `PESOS` en **1,00 exacta** |
| bancos ciegos | **2** (80 + 60 tareas, **0 solapamiento**) |
| controles negativos | **4**, uno por eje, con su desenlace |
| tickets | **19 `cerrado`**, **5 `propuesta_con_ADR`**, **40 declarados no iniciados** |
| horas | **38,0 estimadas / 42,4 reales** (+11,6 %) |

## 7 · Lo que este ADR no permite

- **No permite re-etiquetar como `v4.4.0`** cuando los ejes suban. Ese será otro release, con su
  medición.
- **No permite comparar `70,38 %` con `73,16 %`** de `v4.1.0`: son fórmulas de 25 y 21 ítems. La tabla
  de comparaciones válidas está en
  [`capacity-delta-v82.md`](../operations/capacity-delta-v82.md).
- **No permite usar el +2,76 de `v4.2.1`** como si fuera de esta ronda. Se midió sobre otro sistema y
  con otra fórmula.
- **No permite bajar el umbral de R38.** Si +2,00 fuera negociable, la regla no existiría.

## 8 · La lectura que queda escrita

> **Un instrumento más honesto baja la cifra cuando el sistema no cumple.** La capacidad pasó de
> 74,41 % a 70,38 % en la misma ronda en que el proyecto empezó a medirse en banco ciego, con control
> negativo y con los cuatro ejes en la fórmula. **Eso no es un retroceso: es que antes no se estaba
> midiendo esto.**

Y lo que se mide ahora dice tres cosas incómodas: el tejido **pierde** el eje de capacidad en el banco
grande, **desaprovecha el bus peor que el azar**, y **no gana una sola de las siete categorías**. Las
tres tienen cuello con nombre —juez, coordinación, pool— y **los dos ataques de la fase 4 se midieron
y no los movieron** ([`eje-capacidad-v82-final.md`](../benchmarks/eje-capacidad-v82-final.md)).
**Ningún veredicto cierra la línea.**
