# Cierre de la fase 5 · la resolución, la ganancia y la decisión de release

> Ronda 88. Diez tickets: la trazabilidad de los ejes, las dos definiciones de cobertura, la
> resolución, la consecuencia para R38, la manifestación, la ganancia por categoría, la auditoría de
> tickets, el delta de capacidad, el ADR de release y el cierre.
>
> **Nueve cerrados con artefacto. Uno falsado con tabla: la ganancia por categoría, que no llegó al
> criterio y se publica igual.**

## Los diez tickets

| ticket | estado | artefacto | est. h | real h | desvío |
| --- | --- | --- | ---: | ---: | ---: |
| **T51** · cada eje publica artefacto, definición y superados | `cerrado` | [`compute-capacity.py`](../../scripts/compute-capacity.py) | 0,5 | 0,75 | +50 % |
| **T52** · las dos definiciones de cobertura, publicadas las dos | `cerrado` | [`eje-cobertura-definiciones-v88.json`](../../examples/eje-cobertura-definiciones-v88.json) | 0,75 | 1,0 | +33 % |
| **T53** · la resolución de cada eje y la resta | `cerrado` | [`resolucion-ejes-v88.md`](resolucion-ejes-v88.md) | 1,0 | 1,5 | +50 % |
| **T54** · la consecuencia para R38, con el ítem nombrado | `cerrado` | [`resolucion-ejes-v88.md`](resolucion-ejes-v88.md) | 0,75 | 1,25 | +67 % |
| **T55** · la manifestación con nivel, cuello y resolución | `cerrado` | [`manifestacion-v88.md`](../benchmarks/manifestacion-v88.md) | 1,0 | 1,0 | 0 % |
| **T56** · la ganancia por categoría (R115) | `falsado` | [`ganancia-por-categoria-v88.md`](../benchmarks/ganancia-por-categoria-v88.md) | 1,0 | 1,0 | 0 % |
| **T57** · cero huérfanos y backlog gestionado | `cerrado` | [`ticket-audit.md`](ticket-audit.md) | 0,25 | 0,25 | 0 % |
| **T58** · el delta de capacidad contra la base | `cerrado` | [`check-capacity-delta.py`](../../scripts/check-capacity-delta.py) | 0,25 | 0,25 | 0 % |
| **T59** · el ADR de release | `cerrado` | [`0159-release-decision.md`](../adr/0159-release-decision.md) | 0,5 | 0,75 | +50 % |
| **T60** · versión, etiqueta y bloque de cierre | `cerrado` | [`CHANGELOG.md`](../../CHANGELOG.md) | 0,5 | 0,75 | +50 % |

**Total: 6,50 h estimadas, 8,50 reales (+31 %).** El desvío está concentrado en T54: la primera
redacción de la tabla de márgenes se escribió **de memoria** y el artefacto la desmintió.

## T51 · la trazabilidad que faltaba

`compute-capacity.py --json` publica, por cada uno de los cuatro ejes, `clave`, `artefacto`,
`definicion`, `peso`, `estado`, `entra_en_la_formula` y `superados[]`. Antes la fórmula leía un
número y nadie podía decir **de qué fichero** salía.

```
capacidad 68.92
capacidad_solo_tejido | examples/eje-capacidad-v87.json   | superados: 0
cobertura_coste       | examples/eje-cobertura-v86.json    | superados: 1
coherencia            | examples/eje-coherencia-v87.json   | superados: 0
versatilidad          | examples/eje-versatilidad-v87.json | superados: 0
```

`cobertura_coste` declara **un** superado, y ese superado es el objeto de T52.

## T52 · las dos coberturas, y por qué se publican las dos

Mismo eje, dos numeradores, **0,121 puntos de diferencia**:

| | artefacto | numerador | estado |
| --- | --- | --- | ---: |
| **A** | `examples/eje-cobertura-v86.json` | `sintesis_por_tipo` | **0,441031** |
| **B** | `examples/eje-cobertura-coste-v87.json` | `seleccion` | 0,410737 |

La fórmula lee **A**. `B` se conserva marcado `superado_por` porque es la cifra que publicó la ronda
87 y borrarla dejaría ese release sin fuente.

**La diferencia (0,030294 · ×0,04 · ×100 = 0,1212) no cambia ningún veredicto** —está por debajo de
la resolución de 0,75 del eje de capacidad— **y se publica igualmente.** Elegir el numerador después
de ver el resultado es el defecto que R123 cierra; publicar solo el favorable sería reabrirlo.

## T53 · la resta que ordena la ronda

| eje | Δestado por paso | peso | **puntos por paso** | `n` | pasos para `p<0,05` |
| --- | ---: | ---: | ---: | ---: | ---: |
| capacidad | 1/8 = 0,125000 | 0,06 | **0,7500** | 8 | 7 de 8 (`p = 0,0352`) |
| cobertura | 0,441031/43 = 0,010257 | 0,04 | **0,0410** | 43 | 28 de 43 (`p = 0,0330`) |
| coherencia | 1/8 = 0,125000 | 0,03 | 0,3750 | 8 | — retirada |
| versatilidad | 0,5 = 0,500000 | 0,02 | **1,0000** | 2 | 2 de 2 |

$$\\sum = 0{,}7500 + 0{,}0410 + 1{,}0000 = \\mathbf{1{,}7910} < \\mathbf{2{,}00} = R38$$

**Un paso mínimo en cada eje no paga un minor.** Los tres intentos de cálculo (`1/80` → 1,84 · `1/43`
→ 1,84 · `estado/43` → **1,79**) se publican porque los dos equivocados **subían** la suma.

## T54 · el ítem nombrado, y la corrección que costó el desvío

La primera redacción de la tabla de márgenes se escribió **de memoria**:

| ítem | de memoria | **el artefacto dice** |
| --- | --- | --- |
| `interfaces_de_primera` | peso 0,03 · estado 3/5 · margen +1,20 | **peso 0,07 · estado 1,000 · margen 0,00** |
| `nodos_fisicos` | estado 0 de 4 | **estado 1 de 3 (0,333)** |

Las dos correcciones **suben** el margen total, que es la dirección en la que un número de memoria
siempre se equivoca. La tabla real, leída de `--json`:

| ítem | margen | ¿alcanzable? |
| --- | ---: | --- |
| **`tareas_compuestas_resueltas`** | **+3,89** | **sí · el ítem nombrado** |
| `capacidad_solo_tejido` | +3,75 | sí, exige `n` mayor |
| `nodos_fisicos` | +3,33 | **no · R41 + R10** |
| `latencia_p50` | +3,00 | sí |
| `coherencia` | +3,00 | **no · congelado por R121** |
| `cobertura_coste` | +2,24 | sí, 43 pasos |
| `versatilidad` | +2,00 | sí, ganando las 2 categorías |
| resto (18 ítems) | +9,87 | sí |
| **total** | **+31,08** | **alcanzable: +24,75** |

**El ítem nombrado es `tareas_compuestas_resueltas`** (+3,89, hoy `0,029`), y su condición está
escrita: `0,029 → 0,53` aporta `0,04 × 0,501 × 100 = 2,00`, exactamente R38. **No está bloqueado por
nada.** No se movió porque la composición no resolvió el banco: P2 falsada, `6/20` y `2/20`.

## T55 · la manifestación, con la resolución en la última columna

| eje | nivel | control negativo | cuello | resolución | ¿cuenta? |
| --- | --- | --- | --- | ---: | --- |
| capacidad | **0,3750** | `efecto real` | `n = 8`, hacen falta 7 | 0,75 pts | **no medible** |
| cobertura | **0,4410** | `efecto real` | 43 tareas compuestas | 0,04 pts | sí |
| coherencia | ~~0,3750~~ | **`efecto real (negativo)`** | su control la refuta | — | **RETIRADA** |
| versatilidad | **0,0000** | `fragil` | calidad del pool | 1,00 pts | sí (y da 0) |

El eje de capacidad mide `3` de `8` con `p = 0,7265625`. **Con `n = 8` la significación exige 7 de
8.** Presentar `3/8` como una mejora sería afirmar algo que la muestra no sostiene, y el documento
no lo hace.

## T56 · falsado con tabla, y por dos motivos

| categoría | `n` | línea base | tejido | **Δ** | ¿≥ +6? |
| --- | ---: | ---: | ---: | ---: | --- |
| matemáticas | 20 | 9 | 6 | **−3** | no |
| razonamiento | 20 | 8 | 2 | **−6** | no |

**Dos motivos, separados:**

1. **Las dos categorías medidas pierden.** No es una ganancia pequeña: es signo negativo. Y la
   ablación dice por qué — `composicion_sin_conclusion` da **`0/20`** en los dos bancos: la cadena de
   pasos sin la conclusión no resuelve ni una tarea.
2. **Aunque hubiera ganado, faltaría la tercera categoría.** Los bancos tienen **1** categoría cada
   uno; el criterio pide **3**. El criterio es inalcanzable con estos bancos, gane quien gane.

El instrumento de 7 categorías existe (`examples/juez-hoja-ciega-v88.json`) y **no se usa**: sus
etiquetas son humanas y **R125 prohíbe que el sistema las ponga.**

## T57 · cero huérfanos, backlog en 4 de 15

`python scripts/audit-tickets.py --json`:

```json
{"total": 151, "cerrado": 92, "eliminado_con_ADR": 45, "falsado": 10,
 "abierto_con_dueno": 4, "huerfano": 0}
```

**0 huérfanos sobre 151 tickets**, cada uno con su verificador ejecutado —`test -e` sobre la ruta,
no `git grep` de una palabra que aparece en el propio documento del ticket—.

Los 4 abiertos son los cuatro de hardware (`C3`/`P67-24`, `C4`/`P67-25`, `P68-16`, `P68-20`), los
cuatro con dueño (`docs/operations/deploy-radxa-jetson.md`), fecha de apertura (`2026-11-02`),
criterio de cierre y criterio de eliminación. **Un ticket bloqueado sigue siendo un ticket abierto y
cuenta para el límite**; por eso el backlog está en 4 de 15 y no se «cierra» bajando la cifra.

## T58 · el delta, sin interpretación

```json
{"capacidad_vigente": 68.92, "capacidad_con_umbrales_base": 62.02, "linea_base": 64.74,
 "linea_base_de": "v4.1.0 (docs/operations/real-progress.md en 6ca7ba0)",
 "delta_sistema": -2.72, "delta_definicion": 6.9, "minimo": 2.0, "cumple": false}
```

`cumple: false`. La capacidad de la ronda es la misma con la que empezó: **68,92 → 68,92, Δ = 0,00**.

## T59 · `v4.3.6`, no `v4.4.0`

R38 exige `+2,00` y hay `0,00`. Las tres excusas posibles se descartan en el ADR:

| excusa | por qué no |
| --- | --- |
| «la ronda arregló catorce defectos del proceso» | los catorce son reales y **no son capacidad** |
| «Σ = 1,79 está cerca de 2,00» | 1,79 es el **máximo detectable**, no lo logrado; en versatilidad lo logrado es **0,0000** |
| «el instrumento mejoró» | es la excusa de la ronda 87, ya rechazada en el ADR 0151 |

**`v4.3.6`**, con las tres falsaciones publicadas y la predicción cumplida con su letra pequeña.

## T60 · versión y cierre

- `Cargo.toml` y `CITATION.cff` suben a **4.3.6** en el mismo commit (la lección que costó un rojo).
- `pyproject.toml` **deriva** la versión de `Cargo.toml`: no se toca.
- `CHANGELOG.md` documenta 4.3.6 con las tres falsaciones y los huecos heredados.
- La etiqueta se pone **después** del push en verde, porque `verify.sh` no se re-ejecuta para
  etiquetar: se etiqueta lo que la puerta ya verificó.

## Lo que la fase 5 no cierra, y se declara

| hueco | por qué sigue abierto | dónde |
| --- | --- | --- |
| etiquetas humanas del juez (21 filas) | **R125**: la pone una persona | `examples/juez-etiquetas-v88.json` |
| calibración del juez (20 % de R84) | sin instrumento externo | `docs/operations/auditoria-juez-v88.md` |
| segundo banco de creatividad | hay que sellarlo antes de medir (R72) | ADR 0159, consecuencias |
| segunda célula de la familia 3B | es el cuello medido: 4 de 6 células por debajo de 0,50 | `examples/eje-versatilidad-v88.json` |
| tercera categoría para R115 | los bancos tienen 1 categoría; hay que declararlas antes del sello | `docs/benchmarks/ganancia-por-categoria-v88.md` |

## La desviación del push, declarada

El push de la **fase 3+4** (`6b2d6a7`) se lanzó y **no llegó**: su log está vacío y `git ls-remote`
seguía en `9b66e65` al empezar la fase 5. Se **fusiona** con el de la fase 5 en **una sola espera** y
se dice aquí:

> **Tres fases en un push, no una fase en ninguno.** Se pierde el bisecado entre las fases 3, 4 y 5;
> se conserva lo que R122 garantiza —que el árbol verificado es **el commit publicado**— y lo que
> R110 exige: el log tiene que acabar en `[105/105]` con `EXIT=0`.
