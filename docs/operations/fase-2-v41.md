# Prompt 70 · Fase 2 — el trabajo nuevo, medido

> Tickets 21 a 28. La fase pedía «trabajo que avanza la tesis o desbloquea hardware», y la regla 32
> del ADR 0055 impide abrir frentes: cada fila nueva cierra una. El resultado es **dos mediciones
> nuevas y seis falsaciones con razón escrita**, que es lo que se puede hacer cuando el inventario
> manda.

## La tabla

| ticket | qué pedía | qué se hizo | resultado | estado |
| --- | --- | --- | --- | --- |
| **T21** | señal combinada `[hidden, confianza, longitud]` con AUC > 0,80 | `scripts/measure-consroute-combined.py`, 5 bloques, 7 pliegues | **previa 0,7671** · **posterior 0,7990** · ninguna con el IC por encima de 0,80 | **falsado** |
| **T22** | cascada *signal-aware* si T21 cumple | depende de T21 | T21 no cumple: no hay señal que usar | **eliminado por dependencia** |
| **T23** | 3 papers con `vía=` y `umbral=` | ninguno de los 18 nombres supera las tres condiciones del ADR 0048 | **0 aplicables**, ya decidido en 0048 | **eliminado** (ADR 0048, regla 14) |
| **T24** | organismo vs célula con todo activo | nada nuevo está activo en `ingress` | `metrica_27`: **0,5645 / 0,5645 / 0,4789 / 0,5282 / 0,6154** | **sin cambio, publicado** |
| **T25** | EASD speculative decoding con `smollm2-360m` | `smollm2` y `qwen` **no comparten vocabulario**: un borrador tiene que predecir tokens del modelo objetivo | imposible con los modelos de esta máquina | **eliminado con razón** |
| **T26** | `CascadaPerezosa` con mock para validar el mecanismo | ADR 0049 la eliminó y la regla 14 prohíbe re-medir sin reabrir el ADR; el motivo sigue en pie (`coste_de_la_cascada` suma) | **falsado otra vez con la misma razón**, sin código nuevo | **eliminado** (ADR 0049) |
| **T27** | consenso multi-juez | los cuatro jueces necesitan referencia salvo `MockEvaluator`, que es el que tiene el sesgo de longitud | un consenso con el juez sesgado dentro **hereda el sesgo** | **eliminado con razón** |
| **T28** | `metrica_30` de estabilidad | `metrica_30_estabilidad_del_bandido`, 5 semillas | media **0,4696** ± **0,0277**, rango [0,4331, 0,5154], constante 0,5645 | **cerrado con medición** |

## T21: la única puerta viva de la vía A, y su respuesta

Se midieron **cinco bloques de características** sobre las mismas 140 tareas, con 7 pliegues y
bootstrap de 2000 remuestreos para el intervalo:

| señal | AUC | IC95 | ¿supera 0,80? |
| --- | ---: | --- | :-: |
| previa · longitud del enunciado | 0,6282 | [0,5139, 0,7082] | no |
| previa · estado oculto (896 dim) | 0,7669 | [0,6696, 0,8491] | no |
| **previa · estado oculto + longitud** | **0,7671** | [0,6713, 0,8502] | no |
| **posterior · confianza** | **0,7990** | [0,6791, 0,8563] | no |
| posterior · estado oculto + longitud + confianza | 0,7671 | [0,6697, 0,8494] | no |

Tres cosas que la tabla dice y que conviene no mezclar:

1. **La longitud no aporta nada a la señal oculta**: 0,7669 → 0,7671. Cuatro diezmilésimas. Es la
   segunda vez que la longitud se cae como señal (la primera, como perplejidad: 0,4991).
2. **La confianza es la mejor señal disponible** (0,7990) y **está a una diezmilésima del umbral**...
   pero su intervalo es [0,6791, 0,8563]: no decide nada. Y sobre todo: **es posterior**. Solo existe
   después de generar la respuesta, así que sirve para una cascada, no para un router.
3. **Añadir el estado oculto a la confianza la empeora**: 0,7990 → 0,7671. Con 101 fallos y 896
   dimensiones, el clasificador se ajusta a ruido y ahoga la única característica que informaba.

Ese tercer punto es el hallazgo del ticket, y no estaba en el enunciado: **más característica no es
más señal**. La señal buena era pequeña y ya estaba en el repositorio.

## T28: la estabilidad, que resultó ser la pregunta correcta

`metrica_27_tesis` publica Thompson con **una** semilla. Una cifra sola no distingue una propiedad de
una tirada, así que se midió cinco veces con el mismo banco:

| semilla | score | desvíos | Δ constante |
| ---: | ---: | ---: | ---: |
| 1 | 0,4331 | 116 | −0,1314 |
| 7 | 0,5154 | 55 | −0,0492 |
| 42 | 0,4688 | 73 | −0,0958 |
| 2026 | 0,4789 | 54 | −0,0857 |
| 999 983 | 0,4516 | 92 | −0,1129 |

**media 0,4696 · desviación 0,0277 · rango [0,4331, 0,5154] · constante 0,5645**

Ninguna semilla rescata a Thompson: **la mejor (7) sigue 4,92 puntos por debajo de la constante**. La
falsación del ADR 0042 es del tejido, no del dado, y ahora está comprobado en vez de supuesto.

La aserción del test **no** es «la desviación es cero» —eso sería un verde que no compara nada, porque
el generador es determinista—. Lo que se exige es que **ninguna** semilla deje a TS por encima de la
constante. Si alguna lo hiciera, el ADR 0042 habría que reescribirlo.

## Lo que la fase deja

- **Dos mediciones nuevas con su instrumento en el repositorio**: la señal combinada y la estabilidad.
- **Seis falsaciones con razón**, cinco de ellas sin escribir una línea de código, porque el motivo ya
  estaba medido y la regla 14 prohíbe re-medir sin reabrir el ADR. Eso no es pereza: es el ADR
  funcionando.
- **Ningún frente nuevo abierto**: el backlog sigue con los mismos dos trabajos (`C3`, `C4`).
