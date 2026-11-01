# Stress de 1000 tareas: el orden de las 140 no era ruido

> Ticket 3 del prompt 60. Mide `metrica_22_stress_mil_tareas`. La premisa del ticket tenía dos
> errores y se corrigen antes de medir.

## Las dos premisas que no se podían cumplir

El ticket pedía «1000 tareas sintéticas con generador determinista (10 categorías × 100 tareas)».

1. **Hay 7 categorías, no 10.** `Categoria` tiene siete variantes y las 140 tareas del banco están
   repartidas **20 por categoría**: `Codigo`, `Conocimiento`, `Creatividad`, `Depuracion`,
   `Matematicas`, `Razonamiento`, `UsoHerramientas`. Inventar tres categorías para llegar a diez sería
   inventarse el banco, no medirlo.
2. **No se pueden generar 1000 enunciados nuevos.** Una tarea nueva exige respuestas nuevas de las
   seis células, y este repositorio **no vuelve a llamar a un modelo** en sus mediciones: el volcado
   son 840 respuestas que ya existen. Medir políticas sobre prompts inventados **sin respuestas**
   sería medir nada y publicarlo con formato de tabla.

## Lo que sí mide

El miedo del ticket está escrito: «algunos inventos pueden sobreajustar sin que se note» con 140
tareas. Eso se responde con la **distribución** de la cifra bajo remuestreo:

```text
1000 tareas = 1000 extracciones CON reemplazo de las 140 reales,
              estratificadas por las 7 categorías reales (20 cada una)
200 extracciones independientes, semilla determinista
```

Si el orden de las políticas sobre 1000 extracciones coincide con el de las 140, el orden no era
ruido. Si se invierte en una fracción apreciable, la medición de 140 no distinguía esas políticas.

## La tabla

Con 140 tareas, y lo mismo con 1000:

| # | Política | Score (140) | Score (1000, media de 200) |
| ---: | --- | ---: | ---: |
| 1 | **Oráculo** | **0,6154** | **0,6154** |
| 2 | Constante `qwen2.5-3b` | 0,5645 | 0,5645 |
| 3 | Con referencia (0,90) | 0,5645 | 0,5645 |
| 4 | Con referencia (0,60) | 0,5577 | 0,5577 |
| 5 | `utility_matching` | 0,5282 | **0,5284** |

## La nota que el ticket exige

> «con 1000 tareas el orden de las políticas es [X]; con 140 tareas era [Y]. La diferencia es [Z]»

```text
con 1000 tareas el orden es:
  oráculo > constante > con referencia (0,90) > con referencia (0,60) > utility_matching
con 140 tareas era el mismo.
la diferencia es 0,0 % de extracciones en que el orden cambia.
```

**El orden se reproduce en 200 de 200 extracciones (100,0 %).**

Y las tres preguntas que importan, con su frecuencia:

| Pregunta | Veces / 200 | % |
| --- | ---: | ---: |
| ¿`utility_matching` supera a la constante? | **0** | **0,0 %** |
| ¿«Con referencia (0,60)» supera a la constante? | **0** | **0,0 %** |
| ¿Alguna política bate al oráculo? | **0** | **0,0 %** |

## Lo que esto significa, y lo que no

**Significa** que la medición de 140 tareas no era ruido para estas cinco políticas: la distancia
entre `utility_matching` y la constante es grande frente a su error de muestreo. El −6,43 % del
ticket 2 no es un artefacto de haber medido pocas tareas; es una diferencia que aguanta 200
remuestreos.

**No significa** que el banco cubra el espacio de tareas. Esto es lo que el test **no** puede decir y
se publica con el mismo tamaño de letra:

- Una tarea de una categoría que el banco no tiene no está en ninguna de las 1000 extracciones.
- Una tarea con una dificultad que el banco no cubre tampoco.
- El remuestreo mide **estabilidad del orden**, no **cobertura del banco**. Son dos preguntas
  distintas y sólo se respondió la primera.

## El criterio de detención

El ticket dice: «si el orden se invierte, la medición de las 140 tareas era ruido y hay que revisar el
banco».

**No se invierte en ninguna de las 200 extracciones.** No hay nada que revisar por esta vía.

## El techo, comprobado en vez de supuesto

El test **afirma** que el oráculo es el mejor en las 200 extracciones, y falla si deja de serlo:

```rust
assert_eq!(
    supera_oraculo, 0,
    "el oráculo dejó de ser el techo en {supera_oraculo} extracciones: hay tareas donde desviarse \
     rinde menos que no hacerlo y la media lo esconde"
);
```

No es decorativo: si el banco tuviera una tarea donde **ninguna** célula responde bien, desviarse
rendiría menos que no hacerlo y la media premiaría a la constante sobre el oráculo. Un fallo así
pasaría inadvertido para siempre. Resultado: 0 de 200.

## Lo que queda abierto

- **Banco nuevo de verdad.** 1000 enunciados con 6000 respuestas exigen volver a llamar a los seis
  modelos. Es factible pero es otra medición, y no se hizo.
- **Categorías infrarrepresentadas.** 20 tareas por categoría es el reparto actual; no se sabe si
  corresponde a la distribución real de uso del organismo. Nadie la ha medido.
- **La latencia no se remuestreó.** El orden se comprobó sobre el score; el coste de la tabla del
  ticket 2 no tiene su intervalo y podría ser menos estable que el score.
