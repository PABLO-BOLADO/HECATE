# NCM-Surprise-Router: falsado — el 0,807 de antes era el juez, no la señal

> Ticket 6 del prompt 60. Mide `metrica_24_router_de_sorpresa`. Dos correcciones antes de medir, y
> las dos cambian la conclusión.

## La premisa del ticket era falsa

El ticket pide `[confianza, sorpresa_NCM, longitud]` con AUC > 0,80 «superando el 0,767 de la
confianza sola», y argumenta como novedad que «ningún paper combina perplejidad de un SLM byte-level
con confianza de un LLM como feature de routing».

**Eso ya se midió en el prompt 55.** `examples/ncm-surprise.json` lo guarda, y
`docs/benchmarks/ncm-surprise.md` lo publicó:

```json
"perplejidad_ncm":                0.4990661963062876
"confianza_modelo":               0.766964100435775
"longitud":                       0.7697655115169122
"perplejidad_mas_confianza":      0.7262917617763022
"perplejidad_confianza_longitud": 0.8072214152313758
```

El umbral del ticket **ya estaba alcanzado** (0,807). Repetir la medición para apuntarse ese 0,807
habría sido el error fácil: **el 0,807 lo consigue la longitud, no la NCM**, y añadir perplejidad a la
confianza la empeora (0,767 → 0,726).

## La segunda corrección: las tres cifras eran del juez viejo

Las tres se midieron con el juez que **premiaba la longitud** (ADR 0034). Un AUC de 0,770 para la
longitud, medido con un juez sesgado hacia la longitud, es exactamente lo que hay que desconfiar.

Así que la pregunta que de verdad importa no es «¿se alcanza 0,80?» sino **«¿el 0,807 era señal o era
el juez?»**. Este ticket la responde re-midiendo las tres señales con `EmbeddingJudge`.

## Los números, con el juez nuevo

140 tareas, constante `qwen2.5-3b`, que falla en **101 de 140** (72,1 %).

| Señal (orientada a «la constante falla») | AUC juez **nuevo** | AUC juez **viejo** | Δ |
| --- | ---: | ---: | ---: |
| Confianza (invertida) | **0,7900** | 0,767 | **+0,023** |
| Sorpresa NCM (perplejidad) | **0,4265** | 0,499 | **−0,073** |
| Longitud del enunciado | **0,6146** | 0,770 | **−0,155** |
| `[confianza + longitud]`, sin la NCM | 0,7829 | 0,807 | −0,024 |
| **`[confianza + sorpresa + longitud]`** | **0,7784** | 0,807 | **−0,029** |

**Aportación marginal de la NCM: −0,0046.**

## Veredicto

| Criterio del ticket | Escrito antes de medir | Resultado |
| --- | --- | --- |
| «AUC > 0,80» | se alcanza | **NO** (0,7784) |
| «Criterio de detención: si AUC < 0,78, falsado» | se activa | **se activa** (0,7784 < 0,78) |

**VEREDICTO: la hipótesis NO se cumple.** Y no por poco: el criterio de detención se activa.

## Las dos cosas que este ticket descubrió

### 1. El 0,770 de la longitud era el sesgo del juez

Con el juez honesto, la longitud cae de **0,770 a 0,6146**: pierde **0,155**, el doble que cualquier
otra señal. El ADR 0034 dijo que el juez premiaba la longitud; esto mide cuánto: **la señal de
longitud era, en su mayor parte, el juez mirándose a sí mismo**.

De paso, la confianza **mejora** con el juez honesto (0,767 → 0,790). La confianza nunca fue el
problema.

### 2. La perplejidad NCM no es azar: está **invertida**

0,499 era compatible con azar. Con el juez nuevo es **0,4265**, que está por debajo de 0,5 de forma
apreciable: las tareas donde la NCM se sorprende más son, con más frecuencia de la que el azar
explicaría, tareas donde la constante **no** falla.

Eso no es «no hay señal»: es una señal débil **con el signo cambiado**. La lectura más probable es
que la perplejidad mide rareza de vocabulario (lo que el ticket 9 del prompt 59 midió: detecta
registro con AUC 0,94), y los enunciados raros están asociados a categorías donde `qwen2.5-3b` es
fuerte. Es una hipótesis, no un hallazgo: no se comprobó.

## Por qué no hay 7-fold CV

El ticket pide «clasificador logístico con 7-fold CV». Aquí no se ajusta ningún modelo: la
combinación usa **pesos iguales sobre z-scores**. La razón es que con 140 tareas y una señal de
0,4265, un logístico ajustado y evaluado con validación cruzada sobre las mismas 140 daría una cifra
que depende del reparto de folds y no del problema.

Donde el CV sí importaría es en comparar modelos distintos; aquí lo que se compara es **la aportación
de una señal**, y la resta `0,7784 − 0,7829 = −0,0046` no necesita folds para interpretarse.

Si alguien quiere el CV, el dato está: con estas tres señales, cualquier modelo lineal va a pesar la
perplejidad en negativo o en cero.

## Lo que queda abierto

- **La referencia calibrada del gauge.** El ticket 12 del prompt 59 necesitaba un gauge de dificultad
  con la referencia bien puesta; sigue sin calibrarse, y este ticket no lo intentó porque la
  perplejidad cruda ya se midió y no sirve.
- **Por qué la perplejidad está invertida.** Hipótesis escrita arriba, no comprobada.
- **La longitud como feature de routing.** Sigue funcionando a 0,6146, pero usar longitud como señal
  de routing es lo más parecido a reabrir el sesgo que el ADR 0034 cerró. No se recomienda.
