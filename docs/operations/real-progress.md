# Progreso real: 36,56 % y las cifras que la medición no sostiene

> Ticket 1 del prompt 63, regla 11. El número lo produce `scripts/compute-progress.py` desde
> `examples/progress-inputs.json`, y `verify.sh` falla si este documento dice otro.

**PORCENTAJE: 36.56**

Rango honesto: **35–42 %**. El 36,56 sale de la fórmula de abajo, con 79 % del peso en ítems que
tienen un comando detrás y 21 % en estimaciones declaradas como tales.

> **Bajadas publicadas (regla 11).** De **37,56** a **37,06** en el prompt 66: el routing pasa de
> 15 % a 10 % al medir que `ODAR` elige la misma célula en las 140 tareas. De **37,06** a **36,56**
> en el prompt 67: el routing baja a **5 %** al **cerrarse la línea** con el
> [ADR 0043](../adr/0043-routing-line-closed.md). Lo que queda de ese ítem no es una vía de mejora:
> es la infraestructura que usan el failover y la cascada. **Un punto entero de bajada en dos
> prompts por enterarse de que una línea no iba a ninguna parte** es el mejor cambio del trimestre.

> **Prompt 69: el número no se mueve, y es la lectura correcta.** Se queda en **36,56**. Lo que se
> cerró en ese prompt no era trabajo hecho, era trabajo **no hecho**: falsar la señal oculta
> (AUC 0,7563) o eliminar 31 tickets que nunca tuvieron código no sube ninguna capacidad, y tampoco
> baja nada porque ningún ítem contaba las vías como «casi». Es la primera vez en cinco prompts que
> el porcentaje se queda quieto, y la razón es que el porcentaje **mide producto, no backlog**. Lo que
> bajó no fue el producto: fue la deuda, de 121 tickets a **11 trabajos**
> ([`backlog.md`](backlog.md)).

> **Prompt 70: sigue en 36,56 %, y el backlog baja a dos.** Nada nuevo entró en el camino de la
> petición: lo que se hizo fue **medir** lo que ya estaba (la vía B con inferencia real, la señal
> combinada, la estabilidad del bandido) y **cerrar el inventario** a 151 tickets verificados. La
> deuda restante cabe en una frase: `C3` y `C4` son la misma compra, **una placa ARM64** — el binario
> ya está compilado (7 247 808 B, `e_machine = 0xb7`). Que el número no se mueva dos releases seguidos
> es correcto: **el porcentaje mide producto y lo que bajó fue la lista**, de 121 tickets a 2 trabajos.

## Las tres cifras del prompt que la medición desmiente

Antes de la tabla, esto. El prompt 63 traía una tabla de «estado verificado» y **tres de sus filas no
se sostienen** al medirlas contra `main`.

### 1. El margen sin capturar no es +0,1513: es +0,0509

El prompt resta `oráculo 0,7158 − constante 0,5645 = +0,1513`. Esa resta **mezcla dos jueces**:

| fila | con qué juez | constante | oráculo | margen |
| --- | --- | --- | --- | --- |
| `metrica_7_router_oraculo` | `matriz()` — juez **viejo** | 0,5918 | 0,7158 | **+0,1240** |
| `metrica_26` (nuevo) | `matriz_juez_nuevo()` — juez **activo** | 0,5645 | **0,6154** | **+0,0509** |

`metrica_7` usa el juez antiguo, y su propio `println` dice «margen del oráculo sobre la mejor
constante: +0.1240». El 0,7158 pertenece a esa vara. Con el juez que corre en producción el oráculo
baja a **0,6154** y el margen a **+0,0509**.

Es el mismo defecto que el ticket 5 del prompt 62: restar números medidos con varas distintas. Y no es
un detalle, porque **el margen es tres veces menor** de lo que el prompt supone. Eso hace que la tesis
central sea más difícil, no más fácil: no hay 0,15 de margen esperando a un router, hay 0,05.

El número correcto ya estaba publicado: `metrica_21` imprime «oráculo supera a la constante por
+0.0509» desde el prompt 61.

### 2. La redundancia no empeoró: 5 de 6 células son quitables

El prompt dice «5/6 células esenciales (empeoró de 4/6 quitables a 1/6 quitable)». `metrica_23` dice
lo contrario, en su propia línea:

```text
redundancia: 5 de 6 células quitables sin perder >5 %
```

Cinco quitables significa **una** esencial. La redundancia del tejido es buena, no mala.

### 3. No hay célula débil: `smollm2-135m` gana 5 tareas

El prompt dice que `smollm2-135m` «nunca gana (razonamiento 0,00 < mínimo 0,30)». Medido con el juez
activo:

```text
célula débil (nunca gana): []
```

La lista está **vacía**: ninguna célula se queda sin ganar. Y el reparto del oráculo de `metrica_26`
lo confirma: `smollm2-135m` gana **5 tareas** de 140. La afirmación era cierta antes de activar el
juez; con el juez por embeddings deja de serlo.

## La tabla, con fuente por fila

### Fase 1 · software (peso 50 %) → media 56,0 % → aporta 28,00

| ítem | valor | tipo | fuente |
| --- | --- | --- | --- |
| arquitectura (10 crates, protocolo, tejido) | 90 % | medido | `metrics.json → control_plane_crates`; `verify.sh` paso 10 |
| juez (activo, sin consenso multi-juez) | 85 % | medido | `metrica_24`: 0,5645 con el juez vs 0,4578 con el ciego |
| routing (línea cerrada por ADR 0043) | **5 %** | medido | `metrica_27_tesis` y `metrica_29`: la cascada no baja de 21,5 tokens con 0,6009 |
| cuatro métricas emergentes | **50 %** | medido | `metrica_23`: cobertura 3, redundancia 5/6, célula débil ninguna, especialización +0,00 % |
| NCM (3 usos validados, 1 activado) | 40 % | juicio | `ncm-efficiency-final-v2.md` |

**El routing baja de 40 % a 15 %, y después a 10 %.** El prompt ponía 40 %. Con las cifras de
`metrica_23` —ninguna política activa bate a la constante— un 40 % sería generoso. El prompt 66 lo
baja otro escalón, a 10 %, porque `metrica_27_tesis` muestra algo peor que «no gana»: **la política
que corre en producción no discrimina por tarea**. Una constante que se llama distinto no es
enrutado a medias; es enrutado a cero. Y `metrica_7` lo dice sin rodeos: «el router actual captura
−80,0 % de ese margen».

**Las cuatro métricas suben de 40 % a 50 %.** El prompt las puntuaba con la redundancia invertida y
una célula débil que ya no existe. Corregidas, dos de cuatro están bien (redundancia y célula débil),
una es pequeña (cobertura +3) y una no se mueve (especialización +0,00 %).

### Fase 2 · hardware (peso 35 %) → media 0,0 % → aporta 0,00

| ítem | valor | tipo | fuente |
| --- | --- | --- | --- |
| compilación ARM64 | 0 % | medido | nunca compilado |
| laboratorio Docker real | 0 % | medido | `verify.sh` paso 17: coherencia estática, no se ejecuta |
| multi-nodo físico | 0 % | medido | sin acceso a placas |
| benchmarks en placas | 0 % | medido | sin placas no hay qué medir |

Cuatro ceros. Es la fase que bloquea «hardware beta» y no hay interpretación que la suba.

### Fase 3 · calidad beta (peso 15 %) → media 63,8 % → aporta 9,56

| ítem | valor | tipo | fuente |
| --- | --- | --- | --- |
| documentación | 65 % | juicio | `docs_count`, `adr_count`; el 65 % es estimación |
| reproducibilidad | 65 % | juicio | un SO y una arquitectura probados; estimación |
| tests | 95 % | medido | `rust_tests`, `python_tests`; cobertura 94,00 % |
| monitorización SLI/SLO | 30 % | juicio | `/health` publica contadores; no hay SLO declarado |

## El cálculo

```text
Fase 1 · software     50 % × 54,0 % = 27,00
Fase 2 · hardware     35 % ×  0,0 % =  0,00
Fase 3 · calidad      15 % × 63,8 % =  9,56
                                      ------
TOTAL                                 36,56  %
```

Reproducible:

```console
$ python scripts/compute-progress.py
PORCENTAJE: 36.56
```

## Por qué 37,6 y no 35

El prompt llegaba a 35,2. La diferencia no viene de ser más optimista, viene de dos correcciones que
van en direcciones opuestas:

- **A favor**: la redundancia es 5/6 quitables (no 1/6), y no hay célula débil. El prompt puntuaba las
  cuatro métricas con esos dos datos invertidos.
- **En contra**: el routing baja de 40 % a 15 %, porque ninguna política activa bate a la constante.

Y una tercera que no entra en la fórmula porque no es una casilla, pero pesa: **el margen real es
0,0509, no 0,1513**. El techo es más bajo de lo que el prompt creía. Eso no cambia el porcentaje de
trabajo hecho, pero cambia mucho lo que se puede prometer.

El número no es el problema. El problema es que **el 35 % de lo hecho está concentrado en la fase más
larga** (software, 50 % del peso) y las dos fases que bloquean «hardware beta» están al 0 % y al 64 %.

## Cómo se mantiene esto honesto

1. Cada cifra de `examples/progress-inputs.json` declara `fuente` y `tipo`. El script **sale con
   código 1** si falta alguna: una cifra sin el comando que la produce no entra.
2. Los pesos de fase suman 1 o el script se niega a calcular.
3. `verify.sh` compara este documento con lo que da el script, con tolerancia de ±2 puntos.
4. El histórico está en `git log -- docs/operations/real-progress.md`: cada release añade una fila, no
   reescribe la anterior.

## La tesis, medida: 0,5645 contra 0,5645

El prompt 66 pidió un solo número, y existe: `metrica_27_tesis`. Compara el organismo con la
constante **al mismo coste**, y el resultado es que ninguna política que exista hoy gana.

| política | score | tokens | p50 (ms) | desvíos de la constante |
| --- | ---: | ---: | ---: | ---: |
| constante (`qwen2.5-3b`) | 0,5645 | 11,8 | 2859 | 0 |
| `ODAR` (`mu - sigma`, ciego a la tarea) | 0,5645 | 11,8 | 2859 | **0** |
| organismo (`utility_matching`) | 0,5282 | 15,5 | 2603 | 60 |
| oráculo (mejor célula por tarea) | 0,6154 | 16,5 | 2141 | 75 |

**Veredicto: la tesis se falsa.** El margen disponible es **+0,0509** y está fuera del alcance del
enrutado actual, porque la única señal que la política mira —el perfil de la tarea— mide *parecido*
y no *acierto*. El análisis completo, con lo que se falsó y lo que no, está en
[`docs/benchmarks/thesis-v39.md`](../benchmarks/thesis-v39.md).

## La vía A, medida: la cascada no se puede abaratar bajando la fracción

El prompt 67 pidió cerrar el coste de la cascada. `metrica_29_frontera_de_la_cascada` barre 50 puntos
de la fracción verificada y el resultado cierra la vía con una cifra:

| configuración | score | tokens | p50 (ms) |
| --- | ---: | ---: | ---: |
| constante | 0,5645 | **11,757** | **2859,1** |
| cascada, fracción 0,12 | 0,5711 | **14,779** | 2877,3 |
| cascada, fracción 0,52 | **0,6012** | **21,500** | 3129,5 |
| oráculo (fracción 0,92) | 0,6154 | 25,100 | 4498,9 |

**Ninguna fila da `0,6009` con `≤ 14,8` tokens.** El mínimo de tokens para ese score es **21,5**, y la
fila que llega al objetivo de coste se queda en 0,5711. La tabla es monótona: no hay punto escondido.

Y la tesis por la puerta de atrás (Regla 17 b) falla por **0,0143 tokens**: escalar 2 de 140 tareas da
0,5652 de score con 11,7714 tokens frente a 11,7571. No es mala suerte — `coste_de_la_cascada` suma
todos los intentos, así que verificar aunque sea una tarea pone el coste por encima.

## Lo que este documento NO dice

No dice que el organismo supere a la mejor célula. **La tesis está falsada** (0,5645 con el juez
activo; `ODAR` elige la misma célula en las 140 tareas) y la línea de enrutado está **cerrada** por el
[ADR 0043](../adr/0043-routing-line-closed.md). La cascada captura el 71 % del margen del oráculo
pero **no puede bajar de 21,5 tokens** con ese score. Esta tabla no maquilla nada de eso: la fase 1
está al 54 % precisamente porque las dos vías que dependen de software han dicho que no, y la tercera
—hardware— sigue al 0 %.
