# El RouterSLM como decisor de exploración

> Ticket 5 del prompt 48. Implementación: `python/hecate/runtime/router_slm.py`
> (`plan_de_reparto`, `Rumbo`, `PlanDeReparto`) y 9 tests en
> `tests/python/test_router_slm_exploracion.py`.
>
> El ticket 4 quitó una de las dos causas del determinismo del reparto: el `ε` de exploración. Este
> ticket ataca la otra: **el reparto decide igual cuando sabe y cuando duda.** Una célula real no
> explora lo mismo si la mejor opción está clara que si ninguna pasa del umbral.

## 1. Qué se añade

```python
plan = plan_de_reparto({"qwen2.5-3b": 0.92, "smollm2-360m": 0.31})
plan.explora       # False — la mejor célula está clara
plan.probabilidad  # 0.0
```

El plano de control ya tiene la confianza de cada célula (`DimensionPosteriors`, ticket 3), así que
este módulo **no mide**: consume esa confianza y devuelve un plan con su motivo.

## 2. La premisa del encargo que era un escalón, y la corrección

El ticket pedía «si la confianza en la mejor célula es baja (`< 0.6`), explora». Como regla de
**decisión** eso funciona; como regla de **probabilidad** produce una discontinuidad que hace que el
resultado dependa de centésimas:

```text
confianza 0.599 -> explora el 100 % de las veces
confianza 0.601 -> explora el 0 %
```

Un tejido con 0,61 de confianza no explora nunca y uno con 0,59 explora siempre. Lo que se implementa
es una **rampa lineal** entre el umbral y la certeza:

```text
confianza <= 0.6        -> 0.50
confianza 0.6 .. 1.0    -> interpola de 0.50 a 0.00
confianza == 1.0        -> 0.00
```

| confianza | probabilidad de explorar |
| --- | --- |
| 0,00 | 0,500 |
| 0,30 | 0,500 |
| 0,60 | 0,500 |
| 0,70 | 0,375 |
| 0,80 | 0,250 |
| 0,90 | 0,125 |
| 1,00 | 0,000 |

El ticket pedía «≥ 20 % con confianza baja y ≤ 5 % con confianza alta». Se cumple con margen en los
dos extremos, y en medio la probabilidad **baja de forma monótona**, que es lo que un test fija.

## 3. Tres decisiones que no son obvias

### 3.1 Decide el **máximo**, no la media

La pregunta es «¿la mejor opción basta?», y la respuesta la da la mejor. Con la media, un tejido con
una célula excelente y nueve malas exploraría **siempre**, y el tráfico se iría justo a las nueve
malas. Hay un test con ese caso exacto.

### 3.2 Una decisión del SLM no se promedia

Cuando el SLM ha decidido, la probabilidad es **1,0 o 0,0**, no un punto de la rampa. Mezclar la
respuesta de un modelo con una interpolación desdibuja la única señal que el modelo aportó.

### 3.3 Sin candidatas se lanza, no se inventa

`plan_de_reparto({})` devuelve `ValueError`. Un plan sin células sería un plan sin destino, y el
llamador no tendría con qué decidir. Igual con una confianza fuera de `0..1`: el `ValueError` de un
test lo encontró siendo **1,000 000 000 000 000 2** por acumular `+= 0.05` en coma flotante, que es
exactamente el tipo de error silencioso que un validador tiene que cazar.

## 4. Cómo se integra con el `ε` del ticket 4

| Situación | Quién decide | Probabilidad efectiva |
| --- | --- | --- |
| El SLM responde | el SLM | 1,0 o 0,0 |
| No hay SLM y la mejor célula confía | la rampa | 0,50 → 0,00 |
| El reparto no consulta confianza | el `ε` del ticket 4 | 0,10 → 0,01 |

**Las tres vías son excluyentes y la más específica gana.** No se multiplican: multiplicarlas daría
`0,5 × 0,1 = 0,05` cuando las dos señales coinciden en que hay que explorar, que es lo contrario de lo
que las dos dicen.

## 5. Lo que estos números no dicen

1. **La rampa es una elección, no una medida.** Los puntos 0,5 y 0,0 y el umbral 0,6 están puestos
   para cumplir el criterio del ticket; no salen de ajustar nada. Con otras constantes el benchmark
   daría otro número, y por eso están declaradas como constantes públicas y no repartidas por el
   código.
2. **La confianza que consume no es de este módulo.** Si el posterior que llega está mal calibrado, el
   plan hereda el error. El ticket 6 del prompt 47 ya midió que `exp(media logprob)` separa poco
   (0,797 correctas frente a 0,642 incorrectas), y eso no lo arregla una rampa.
3. **No se mide el ahorro de latencia de no explorar de más.** Es lo que el ticket 8 tiene que medir
   con las cinco células y las 140 tareas.
4. **El SLM no se ha vuelto a medir aquí.** El ticket 4 del prompt 47 ya midió su capacidad de
   decidir; este ticket sólo añade la pieza de decisión y su test.
