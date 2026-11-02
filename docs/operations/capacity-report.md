# Informe de capacidad · 62,57 %

> Ticket T4 del prompt 72. Salida de `python scripts/compute-capacity.py`, sin retoques.
> El diseño y la justificación de cada peso están en
> [`../architecture/capacity-metric.md`](../architecture/capacity-metric.md).

## 1 · La tabla

| dimensión | ítem | peso | estado | aporta |
| --- | --- | ---: | ---: | ---: |
| Cobertura | `calidad_del_banco` | 0,15 | 0,565 | 0,0847 |
| Cobertura | `tareas_resueltas` | 0,15 | 0,279 | 0,0418 |
| Robustez | `tests_en_verde` | 0,10 | 1,000 | 0,1000 |
| Robustez | `supervivencia_al_fallo` | 0,10 | 0,986 | 0,0986 |
| Robustez | `estabilidad_de_la_politica` | 0,05 | 0,904 | 0,0452 |
| Disponibilidad | `interfaces_de_primera` | 0,15 | 0,400 | 0,0600 |
| Disponibilidad | `nodos_fisicos` | 0,10 | 0,333 | 0,0333 |
| Eficiencia | `tokens_por_tarea` | 0,05 | 0,743 | 0,0371 |
| Eficiencia | `latencia_p50` | 0,05 | 0,500 | 0,0250 |
| Diagnóstico | `falsaciones_con_artefacto` | 0,05 | 1,000 | 0,0500 |
| Diagnóstico | `cero_huerfanos` | 0,05 | 1,000 | 0,0500 |
| **CAPACIDAD** | | **1,00** | | **0,6257** |

```
CAPACIDAD: 62.57
```

## 2 · Comparación con la métrica retirada

| | métrica retirada | métrica de capacidad |
| --- | --- | --- |
| qué pregunta | ¿cuánto del plan v4 se cumplió? | ¿qué puede hacer el sistema hoy? |
| cifra | 36,56 % | **62,57 %** |
| techo alcanzable | **65 %** (35 % del peso en hardware a cero) | **100 %** |
| ítems de opinión | 4,42 puntos del titular | **0** |
| qué pasa si se falsa una hipótesis | **baja la cifra** | **sube** (dimensión de diagnóstico) |
| qué pasa si un test se rompe | no se entera | **−10,00 puntos** |

**No se comparan.** Son cantidades distintas y ponerlas en la misma línea del tiempo sería el error que
[`progress-diagnosis.md`](progress-diagnosis.md) describe. Lo que sí se puede comparar es la **respuesta
a un cambio**: con la métrica vieja, romper un test movía 2 de sus 14 ítems de forma indirecta; con
ésta, romper un test cuesta 10 puntos exactos y se ve en la primera línea.

## 3 · Los dos ítems que más pesan y más bajan

1. **`tareas_resueltas` = 0,279.** De 140 tareas, la mejor célula resuelve **39** con el umbral 0,7
   (`emergence-rescored.json`). Es el número más incómodo de la tabla y es el que dice la verdad sobre
   la calidad: no es que el enrutado falle, es que **ninguna célula del banco resuelve más de una de
   cada cuatro tareas** con ese criterio.
2. **`nodos_fisicos` = 0,333.** Una de tres placas. El Jetson Orin existe y hay que formatearlo (T21
   de este prompt); la segunda laptop no tiene fecha. Mientras tanto, todo lo que se mide del tejido
   se mide en **una** máquina, y eso está declarado en cada benchmark.

## 4 · Qué haría subir la cifra, en orden de coste

| acción | ítem | subida |
| --- | --- | ---: |
| romper menos de 1,43 % de peticiones | `supervivencia_al_fallo` | techo +0,14 |
| bajar de 20,2 a 15 tokens por tarea | `tokens_por_tarea` | +1,29 |
| bajar el p50 de 2 859 a 1 430 ms | `latencia_p50` | +2,50 |
| implementar WiFi como interfaz de primera (R34) | `interfaces_de_primera` | +3,00 por interfaz |
| formatear el Jetson y medirlo | `nodos_fisicos` | +3,33 |
| subir la nota del banco de 0,5645 a 0,70 | `calidad_del_banco` | +2,03 |

La lista es la respuesta a «¿por qué no sube?»: **las dos palancas grandes son hardware e interfaces**,
y eso es exactamente lo que las fases 1 y 2 de este prompt atacan.
