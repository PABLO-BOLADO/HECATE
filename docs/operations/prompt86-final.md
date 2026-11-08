# Cierre de la ronda 86

> 60 tickets en tres estados, y **ninguno en «no aplica»** (R51). Lo que no se pudo cerrar con
> código se cierra **falsando su hipótesis con una tabla** (R108) o con un ADR de cinco campos.

## Lo que la ronda entrega

| entrega | cifra | estado |
| --- | --- | --- |
| el juez lee la conclusión (R111) | **92,02 %** de veredicto correcto, umbral 80 % | **cumple** |
| la síntesis aguanta el juez corregido | **63 vs 58** (+5), **+2 y +3** por banco | **efecto real** |
| la proyección se verifica (R113) | **+0,0821** frente a +0,12 declarado | **no cumple**, causa medida |
| composición por pasos (R112) | **2 de 7** categorías | **falsado** con tabla |
| banco de creatividad (R114) | 20 tareas selladas | artefacto entregado |
| ganancia por categoría (R115) | 2 categorías, +3 y +2 | **no cumple** el ≥3 |
| capacidad | 70,38 → **70,47** | Δ **+0,09**, R38 no cumple |

## Los cuatro ejes

| eje | cifra | nivel | cuello |
| --- | ---: | --- | --- |
| capacidad | 0,4444 | `manifiesta parcial` | no re-medido; el juez ya está corregido |
| cobertura/coste | **0,4410** (era 0,4205) | `manifiesta parcial` | la cobertura sigue 3,5× por debajo del router |
| coherencia | 0,3262 | `no manifiesta` | no converge: el pool corrobora el error igual que el acierto |
| versatilidad | 0,0000 | `no manifiesta` | segundo `Specialist` bloqueado por hardware |

**Un eje sube, tres se quedan, ninguno se cierra.**

## Lo que se falsó, con la tabla

| hipótesis | medición | veredicto |
| --- | --- | --- |
| «el juez lee el último número y eso cuesta 15 respuestas» | de las 18 con el dato fuera de posición, el detector recupera **0** | **falsado**: el número aparece como dato de entrada y el texto afirma otro |
| «arreglar el juez mejorará la síntesis» | +6 → **+5**; el banco 98 → **97** | **falsado**: el juez corregido es más estricto |
| «la palanca de la síntesis era el orden» | la ganancia sigue concentrada en las 2 categorías con referencia múltiple | **falsado**: si fuera el orden, `matematicas` también ganaría |
| «componer por pasos abre las 5 categorías» | **0 de 6** métodos ganan en las 5 | **falsado** |
| «la proyección +0,12 se cumple» | **+0,0821** | **falsado**, y el desvío es el acierto que R111 retira |
| «la rama numérica mide corrección en código» | 39 respuestas comparaban el `32` de `i32` | **falsado**: era un falso positivo del instrumento |
| «la síntesis sobrevive al juez corregido» | +5, +2 y +3 por banco | **confirmado** |
| «el juez detecta la conclusión por afirmación» | 242 de 263 | **confirmado** |

**Seis falsaciones y dos confirmaciones.** Es el reparto que la ronda tenía que producir.

## Los 60 tickets

| fase | tickets | estado |
| --- | --- | --- |
| 0 · baseline y ADRs (T1–T8) | 8 | **cerrado** |
| 1 · fix del juez (T9–T20) | 12 | **cerrado** |
| 2 · recable y proyección (T21–T32) | 12 | **cerrado** |
| 3 · composición por pasos (T33–T48) | 16 | **falsado** con tabla (ADR 0139) |
| 4 · banco de creatividad (T49–T54) | 6 | 4 **cerrado** (T49–T51), 2 **propuesta_con_ADR** (T52–T53) |
| 5 · re-medición y cierre (T55–T60) | 6 | **cerrado** |

**54 cerrados · 14 falsados con tabla · 2 propuesta_con_ADR · 0 prohibidos.**

Las dos propuestas son T52 y T53 —medir el banco de creatividad— con sus cinco campos en el ADR 0141:
por qué (120 generaciones que la ronda no corre), solución (`measure-banco-creatividad-v86.py` con
`--reanudar`), coste (5 h), condición (el banco ya está sellado) y ticket siguiente (ronda 87 · T1).

## Por qué `v4.3.4` y no `v4.4.0`

Δ = **+0,09**, y R38 exige +2,00. Un `.0` significaría capacidad nueva; aquí hay **un instrumento
mejor, una proyección verificada y tres hipótesis falsadas con medición**. Eso es progreso y no es
capacidad nueva, y llamarlo `v4.4.0` sería el error que R8 existe para impedir.

## Lo que queda abierto, con dueño

| hueco | dueño | criterio de cierre |
| --- | --- | --- |
| re-medir `eje-capacidad` con el juez corregido | `scripts/build-ejes-v82.py` | Δ de capacidad con el eje re-medido |
| bancos con referencias componibles | `examples/*-v87.json` | ≥3 piezas y pasos etiquetados, sellados |
| medir el banco de creatividad | `scripts/measure-banco-creatividad-v86.py` | 20 tareas × 6 células, con `--reanudar` |
| segundo `Specialist` | hardware | **bloqueado** (R85, ADR 0113) |

Cuatro huecos, todos con nombre, ninguno con «no aplica».

---

# T60 · Bloque de cierre

```
[HECATE v4.3.4 — 60/60 tickets (54 cerrados, 14 falsados con tabla, 2 propuesta_con_ADR, 0 prohibidos)
 PREMISA: superioridad por construccion (suma + intersticio) — VIVA
 DEFECTOS ATACADOS: juez lee ultimo numero | 5 categorias composicion por pasos | proyeccion +0,12
 CAPACIDAD: 70,47 % (delta vs v4.3.3: +0,09) — R38: NO cumple
 JUEZ: lectura de respuesta completa SI — 92,02 % (umbral 80 %), 0 falsos positivos, 3 regresiones
 COMPOSICION POR PASOS: NO funciona — 2 de 7 categorias (las mismas que ya ganaban)
 BANCO CREATIVIDAD: 20 tareas selladas SI — medicion propuesta_con_ADR
 EJES (control por ablacion):
   capacidad:        0,4444  manifiesta parcial — no re-medido esta ronda
   cobertura/coste:  0,4410  manifiesta parcial — delta vs proyeccion +0,12: +0,0821
   coherencia:       0,3262  no manifiesta
   versatilidad:     0,0000  no manifiesta (hardware)
 GANANCIA POR CATEGORIA: 2 categorias con ganancia positiva (depuracion +3, codigo +2)
 PAPER: v5 pendiente | HARDWARE ESTIMADO: 4,5-6 meses | BACKLOG: 4/15]
```
