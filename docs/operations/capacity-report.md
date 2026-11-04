# Informe de capacidad · 40,72 %

> Ticket T4 del prompt 72; **ampliado a siete dimensiones en T5 del prompt 73**.
> Salida de `python scripts/compute-capacity.py`, sin retoques.
> El diseño y la justificación de cada peso están en
> [`../architecture/capacity-metric.md`](../architecture/capacity-metric.md).

## 1 · La tabla

| dimensión | ítem | peso | estado | aporta |
| --- | --- | ---: | ---: | ---: |
| Cobertura | `calidad_del_banco` | 0,06 | 0,565 | 0,0339 |
| Cobertura | `tareas_resueltas` | 0,06 | 0,279 | 0,0167 |
| Robustez | `tests_en_verde` | 0,05 | 1,000 | 0,0500 |
| Robustez | `supervivencia_al_fallo` | 0,05 | 0,986 | 0,0493 |
| Robustez | `estabilidad_de_la_politica` | 0,02 | 0,904 | 0,0181 |
| Disponibilidad | `interfaces_de_primera` | 0,07 | 0,400 | 0,0280 |
| Disponibilidad | `nodos_fisicos` | 0,05 | 0,333 | 0,0167 |
| Eficiencia | `tokens_por_tarea` | 0,06 | 0,743 | 0,0446 |
| Eficiencia | `latencia_p50` | 0,06 | 0,500 | 0,0300 |
| **Velocidad** | los seis ítems de la Regla 39 | 0,20 | **0,000** | **0,0000** |
| **Inteligencia** | los cuatro de la Regla 40 | 0,20 | **0,000** | **0,0000** |
| Diagnóstico | `falsaciones_con_artefacto` | 0,06 | 1,000 | 0,0600 |
| Diagnóstico | `cero_huerfanos` | 0,06 | 1,000 | 0,0600 |
| **CAPACIDAD** | | **1,00** | | **0,4072** |

```
CAPACIDAD: 40.72
```

### La cifra baja de 62,57 a 40,72, y es exacto

Al añadir `Velocidad` e `Inteligencia` con 0,20 cada una, las cinco dimensiones anteriores pasaron de
sumar 1,00 a sumar 0,60. Las dos nuevas valen **cero porque no hay medición**: sus fuentes
(`examples/api-latency.json` e `examples/intelligence-scaling.json`) no existen todavía.

Eso es lo contrario del vicio que el ADR 0059 retiró. Allí la cifra se movía **sin** trabajo; aquí se
mueve **solo** con trabajo. El punto de partida es más bajo porque el instrumento es más exigente, no
porque el producto haya empeorado: **ninguna línea de `crates/` ni de `python/hecate/` cambió**.

La consecuencia operativa es la Regla 38: para emitir release hay que llegar a **64,57 %**, o sea
**+23,85 puntos** desde aquí, y no pueden venir de tocar la fórmula.

## 2 · Comparación con la métrica retirada

| | métrica retirada | métrica de capacidad |
| --- | --- | --- |
| qué pregunta | ¿cuánto del plan v4 se cumplió? | ¿qué puede hacer el sistema hoy? |
| cifra | 36,56 % | **40,72 %** |
| techo alcanzable | **65 %** (35 % del peso en hardware a cero) | **100 %** |
| ítems de opinión | 4,42 puntos del titular | **0** |
| qué pasa si se falsa una hipótesis | **baja la cifra** | **sube** (dimensión de diagnóstico) |
| qué pasa si un test se rompe | no se entera | **−5,00 puntos** |
| qué pasa si una capacidad no se mide | no se entera | **la dimensión vale 0 y se publica** |

**No se comparan.** Son cantidades distintas y ponerlas en la misma línea del tiempo sería el error que
[`progress-diagnosis.md`](progress-diagnosis.md) describe. Lo que sí se puede comparar es la **respuesta
a un cambio**: con la métrica vieja, romper un test movía 2 de sus 14 ítems de forma indirecta; con
ésta, romper un test cuesta 5 puntos exactos y se ve en la primera línea.

## 3 · Los ítems que más pesan y más bajan

1. **`tareas_resueltas` = 0,279.** De 140 tareas, la mejor célula resuelve **39** con el umbral 0,7
   (`emergence-rescored.json`). Es el número más incómodo de la tabla y es el que dice la verdad sobre
   la calidad: no es que el enrutado falle, es que **ninguna célula del banco resuelve más de una de
   cada cuatro tareas** con ese criterio.
2. **`interfaces_de_primera` = 0,400.** Dos de cinco. WiFi, Bluetooth y móvil no tienen fichero que
   implemente `TransportStream`; la Regla 34 existe justo porque falta eso.
3. **`nodos_fisicos` = 0,333.** Una de tres placas, y las otras dos están **diferidas por decisión**
   (ADR 0061), no por falta de acceso. Todo lo que se mide del tejido se mide en **una** máquina, y
   eso está declarado en cada benchmark.
4. **`Velocidad` e `Inteligencia` = 0,000.** Cuarenta puntos de capacidad sin estrenar. Es el hueco
   más grande de la tabla y el único que esta ronda puede llenar sin hardware.

## 4 · Qué haría subir la cifra, en orden de coste

| acción | ítem | subida |
| --- | --- | ---: |
| romper menos de 1,43 % de peticiones | `supervivencia_al_fallo` | techo +0,07 |
| subir la nota del banco de 0,5645 a 0,70 | `calidad_del_banco` | +0,81 |
| implementar WiFi como interfaz de primera (R34) | `interfaces_de_primera` | +1,40 por interfaz |
| bajar de 20,2 a 15 tokens por tarea | `tokens_por_tarea` | +1,54 |
| formatear el Jetson y medirlo | `nodos_fisicos` | +1,67 |
| bajar el p50 de 2 859 a 1 430 ms | `latencia_p50` | +3,00 |
| **medir y mejorar velocidad (Regla 39)** | los seis ítems | **techo +20,00** |
| **medir y escalar inteligencia (Regla 40)** | los cuatro ítems | **techo +20,00** |

La lista es la respuesta a «¿por qué no sube?». Las dos palancas grandes son **velocidad e
inteligencia** (40 puntos entre las dos), y son precisamente las que no necesitan hardware: eso es lo
que las fases 3, 4 y 6 del prompt 73 atacan. Hardware e interfaces dan, juntos, **5,87 puntos** como
mucho (tres interfaces completas más la segunda placa); por eso el ADR 0061 los aparca y no se espera
nada de ellos para la Regla 38.
