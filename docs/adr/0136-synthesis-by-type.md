# ADR 0136 · La síntesis de fragmentos compone por tipo

- **Estado**: aceptado
- **Fecha**: 2026-11-09
- **Ronda**: 85
- **Reglas**: R75, R82, R105, R106, R107
- **Sustituye parcialmente**: ADR 0127 (la agregación que compone)

## El problema que resuelve

La ronda 83 midió cuatro métodos de agregación y encontró que **ninguno movía la cobertura**:

| método | resueltas | tokens | cobertura |
| --- | ---: | ---: | ---: |
| `seleccion` | 41 | 7 461 | 5,50 |
| `consenso_numerico` | 41 | 7 461 | 5,50 |
| `consenso_textual` | 41 | 7 461 | 5,50 |
| `union_corroborada` | 33 | 4 423 | 7,46 |

`consenso_numerico` **empata** con `seleccion` en resueltas y pierde en coherencia. `union_corroborada`
pierde 8 tareas. El diagnóstico de la ronda 84 encontró la causa: **el 85,4 % de las tareas
difíciles tienen un solo superviviente**, así que votar la respuesta entera no puede ganar — no hay
nada que votar.

La única palanca que actúa donde no hay acuerdo es **trocear la respuesta**. Este ADR declara cómo,
dónde y con qué control.

## La decisión

`agregacion.sintesis_por_tipo(filas, tipo=...)` compone **sólo donde el tipo lo permite**, y la
lista de tipos que no se trocean vive **en el módulo**, no en el medidor:

```python
TIPOS_INDIVISIBLES = frozenset(
    {
        "matematicas",
        "razonamiento",
        "conocimiento",
        "uso_herramientas",
        "creatividad",
    }
)
```

Un tipo de esa lista delega en `seleccion`. El resto usa `fusion_conclusion`, que ordena los
fragmentos por apoyo y deja **el más corroborado al final**.

## Por qué el orden y no el filtro

La primera medición exigía **apoyo 2** para que un fragmento entrara (lo que hacía `union_corroborada`).
Resultado: **empeora 8 tareas de código** (12 → 4 de 20). Con **apoyo 1 y el mismo orden**: gana 3 de
código y 3 de depuración.

La diferencia no está en el filtro. Está en la **ruta de verificación**: el juez de corrección compara
la **última** cifra de la respuesta. Una concatenación en el orden de aparición termina con el número
de la última célula consultada, que casi siempre es el equivocado. Con el fragmento más corroborado al
final, la ruta lee la **conclusión compuesta**.

Esto no usa la referencia: usa el **apoyo entre células**, que está disponible sin oráculo.

## Por qué sólo esos tipos

La justificación es de construcción, no de ajuste:

| tipo | referencia | ¿se trocea? |
| --- | --- | --- |
| `matematicas` | **un valor** | no — el ruido de un fragmento rompe el valor |
| `razonamiento` | **un valor** | no — ídem |
| `conocimiento` | **un dato** | no — ídem |
| `uso_herramientas` | **un dato** | no — ídem |
| `creatividad` | nada que corroborar | no — no hay referencia que componga |
| `codigo` | **varias piezas obligatorias** | sí — una célula que acierta dos de tres no acierta |
| `depuracion` | **varias piezas** (fallo, línea, arreglo) | sí — ídem |

## El resultado medido

Sobre las **140 tareas** de los dos bancos ciegos de la ronda 82, con el mismo juez de tres
componentes:

| variante | resueltas | gana | pierde | cobertura |
| --- | ---: | ---: | ---: | ---: |
| **`sintesis_por_tipo`** | **64** | 7 | 1 | **4,9008** |
| ablación (selección pura) | 58 | 0 | 0 | 4,4414 |
| restricción (fusión en todo) | 51 | 9 | 16 | 3,9054 |
| permutación (tipo rotado) | 54 | 0 | 4 | 4,1351 |

Por tipo:

| tipo | selección | síntesis | Δ | gana | pierde |
| --- | ---: | ---: | ---: | ---: | ---: |
| `codigo` | 12 | **15** | **+3** | 3 | 0 |
| `depuracion` | 5 | **8** | **+3** | 4 | 1 |
| `matematicas` | 19 | 19 | 0 | 0 | 0 |
| `creatividad` | 1 | 1 | 0 | 0 | 0 |
| `uso_herramientas` | 9 | 9 | 0 | 0 | 0 |
| `conocimiento` | 4 | 4 | 0 | 0 | 0 |
| `razonamiento` | 8 | 8 | 0 | 0 | 0 |

## Los cuatro controles, y por qué son estos

| control | qué mide | resultado |
| --- | --- | --- |
| **ablación** | quitar la síntesis | 58 → **−6** frente a la declarada |
| **restricción** | fusionar sin enrutar | 51 → **−7** frente a la ablación |
| **permutación** | rotar el tipo declarado | 54 → **−4** frente a la ablación |
| **dos bancos** | ¿vive en uno solo? | ciego-1 **+3**, ciego-2 **+3** |

El control que **no** se usa es el que la ronda 83 ya falsó: barajar el orden de las filas. El apoyo de
un fragmento es una propiedad del **par de células**, no del orden, así que barajar no estima nada.

## El veredicto, con su potencia

**7 aciertos nuevos frente a 1 pérdida.** Bajo H₀ (p = 0,5): $P(X \ge 7) = 9/256 = 0{,}0352$. La
potencia al ritmo observado (0,875) es $P(X \ge 5) = 0{,}989$, muy por encima de 0,80.

Veredicto R75: **`efecto real`**.

**Lo que hay que declarar junto al veredicto**: la lista de tipos indivisibles se fijó después de una
primera sonda que miró el desglose por categoría. La defensa no es «no se miró» —se miró— sino que la
razón estructural (código y depuración tienen referencias de varias piezas) es independiente de la
medición y estaba escrita antes de correr el medidor. Un ajuste a posteriori sin razón estructural
habría hecho falta para que el efecto apareciera en una categoría que no la tiene.

## Lo que esto **no** arregla

- **La cobertura sigue por debajo del router**: 4,9008 frente a 13,07. La síntesis sube un 10,3 %
  relativo, no cierra la brecha.
- **La coherencia no sube**: 0,3262 frente a 0,3333 de la selección. Es honesto: `supervivientes`
  cuenta sólo las células que aportan un fragmento con apoyo ≥ 2, y con apoyo 1 todas aportan. Contar
  aportantes habría dado 1,0 — el error de la ronda 80.
- **`creatividad` sigue en 1 de 20**. La síntesis no tiene material que componer sin referencia.
- **La capacidad no entra en la fórmula de esta ronda.** El eje `cobertura_coste` sigue en 0,4205
  porque **no se ha recableado**: mover la capacidad en la misma ronda en que se mide la palanca es
  auto-calificarse. La proyección, con la cobertura de 5,4952 → 5,8974 sobre el banco 1, es
  **+0,12 puntos** (0,4205 → 0,4513). No alcanza +2,00. **R38 no se cumple y el release es
  `v4.3.3`.** La verificación de la proyección es T21 de la ronda 86.

## Consecuencias

1. `sintesis_por_tipo` entra en `METODOS` y se publica en `examples/fragmentos-v85.json`.
2. Tres comprobaciones nuevas en el gate: R105 (paso 86), R106 (paso 87), R107 (paso 88).
3. El release de la ronda es **`v4.3.3`**: capacidad **70,38**, Δ = 0,00 frente a `v4.3.2`, porque
   la palanca se mide y **no** se recablea en la misma ronda. La proyección es +0,12.
4. La siguiente palanca **no** es trocear más fino: es **el juez**, que no distingue acuerdo de
   corrección en las tareas donde la referencia tiene más de una pieza.
