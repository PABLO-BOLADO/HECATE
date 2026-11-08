# ADR 0116 · R87 · El veredicto es «cuánto», no «si»

- **Estado:** aceptado, **vinculante**
- **Fecha:** 2026-11-07
- **Cumple:** R87 · refuerza R82 · relacionado con [ADR 0111](0111-superiority-by-construction.md)

## 1 · La decisión, en una línea

**Un release de HECATE publica cuatro cifras con su nivel y su cuello. No publica un veredicto
binario, y no publica `artefacto`.**

## 2 · Por qué se refuerza R82 si ya existía

R82 prohibió `artefacto` y ordenó publicar el nivel por eje. La ronda 80 cumplió las dos cosas y aun
así **se puede leer mal**: una tabla de cuatro filas donde dos dicen `no manifiesta` invita a
resumirla como «no funciona».

R87 cierra esa puerta: **el resumen ejecutivo del release lleva las cuatro cifras y, por cada eje que
no manifieste, el cuello con nombre.** Un párrafo que diga «el tejido no manifiesta» sin decir **en
qué eje** y **por qué cuello** no es un resumen: es una omisión.

## 3 · La forma obligatoria de la tabla

| eje | cifra | nivel | cuello |
| --- | --- | --- | --- |
| capacidad | `solo-tejido` / `solo-router`, `p` | `manifiesta` · `manifiesta parcial` · `no manifiesta` | bus · pool · juez · agregación |
| cobertura/coste | tareas / 1 000 tok, con **denominador total** | idem | coordinación · coste del consenso |
| coherencia | `utilizado / disponible` | idem | reparto |
| versatilidad | categorías y formatos ganados | idem | pool |

**`manifiesta` sin cuello; los otros dos niveles, con cuello.** Una fila `no manifiesta` con la
columna del cuello vacía es un fallo del check `--solo-manifestacion-v81`, no un descuido de estilo.

## 4 · Las tres frases que se prohíben

| frase | por qué se prohíbe |
| --- | --- |
| «el tejido no es más inteligente» | contradice R82: la superioridad es un teorema, no un hallazgo |
| «artefacto» | lo prohíbe R82; era válido cuando la tesis era empírica, ya no |
| «no funciona» | no hay sujeto ni cifra: ¿qué eje, con qué instrumento, contra qué referencia? |

Y las tres que se admiten, que son las únicas que se pueden sostener con evidencia:

- «en el eje X, el tejido manifiesta Y contra Z, con `p = W`; el cuello que queda es Q».
- «el eje X no manifiesta con este instrumento; el cuello es Q y el plan es P».
- «la cifra bajó de A a B y se publica por R11».

## 5 · Por qué esto no es cosmética

La ronda 79 publicó `artefacto` y **durmió el proyecto una ronda entera** en una pregunta que no era
la suya. La ronda 80 lo corrigió midiendo cuatro ejes y encontrando que **uno manifiesta, uno
manifiesta parcial y dos no**, cada uno con su cuello. Esa es una foto distinta y accionable: dice
dónde poner el trabajo.

**La diferencia entre un veredicto y un diagnóstico es si alguien puede actuar con él.** R87 exige la
forma que se puede actuar.

## 6 · Dónde se comprueba

- `docs/benchmarks/manifestacion-v81.md` con las cuatro filas completas.
- `scripts/check-rules.py --solo-manifestacion-v81`, que falla si falta una cifra, un nivel o el
  cuello de un eje que no manifieste.
- El resumen ejecutivo del release, que repite la tabla sin resumirla.
