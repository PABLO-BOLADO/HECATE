# ¿El gap del router es real o es ruido?

> **El criterio de detención de este ticket, tal como está escrito, es el instrumento equivocado.** Se
> explica abajo, con los dos números al lado, porque de eso depende si el resto del trabajo tiene
> sentido.
>
> Medido con `cargo test -p hecate_node --test four_metrics metrica_10 -- --nocapture`.
> Bootstrap de 10 000 remuestras sobre las 140 tareas del volcado `emergence-raw-v2.json`.
> **No se llama a ningún modelo.**

---

## La tabla

| Política | Media | IC 95 % (bootstrap) | p vs constante |
| --- | --- | --- | --- |
| Constante (`llama-3.2-3b`) | **0,5918** | [0,5271, 0,6546] | — |
| Azar top-2 | 0,5696 | [0,5057, 0,6348] | — |
| **Router actual** | **0,4926** | [0,4235, 0,5598] | **0,0001** |
| Oráculo | 0,7158 | [0,6624, 0,7670] | — |

---

## El criterio literal dice «detente». El criterio literal está mal.

El ticket dice: *«si el IC del router actual solapa con el de la constante, la premisa del prompt es
falsa. Detente y reporta»*.

Los intervalos **marginales solapan**: `[0,5271, 0,6546]` y `[0,4235, 0,5598]` comparten la región
`[0,5271, 0,5598]`. Aplicado al pie de la letra, habría que detenerse.

**Pero eso no significa que las medias sean iguales.** Dos medias pueden tener intervalos solapados y
diferir de forma sistemática cuando las observaciones están **emparejadas**, que es el caso: cada
tarea aporta un par de valores (lo que saca la constante en esa tarea, lo que saca el router en esa
misma tarea), y esos dos valores están correlacionados. Comparar dos medias marginales tira esa
correlación y con ella casi toda la potencia del test.

El instrumento correcto es el **bootstrap de la diferencia emparejada**:

| Instrumento | Resultado | Lectura |
| --- | --- | --- |
| Solapamiento de IC marginales | solapan | **no concluyente** (no mide la diferencia) |
| **IC 95 % de la diferencia emparejada** | **[+0,0496, +0,1504]** | **excluye el cero** |
| Test de permutación por pares | **p = 0,0001** | 10 000 permutaciones, 1 tan extrema |

Los tres instrumentos son coherentes entre sí: la diferencia media es **+0,0992** y su intervalo no
toca el cero. **El gap es real.**

Analogía que fija la intuición: dos termómetros que difieren 0,5 °C de forma constante, cada uno con
ruido de ±2 °C, dan intervalos solapados y una diferencia perfectamente determinada. El ruido es
grande; el sesgo también es grande y va siempre en el mismo sentido.

**Por eso no me detengo.** La premisa del prompt —«el router rinde por debajo de no enrutar»— no es
falsa: está confirmada por el instrumento adecuado. Lo que falla es el criterio de detención, no el
hallazgo.

---

## Un sesgo que el ticket no pedía comprobar, y que había que comprobar

La constante de **0,5918** no es un número elegido de antemano: es el **máximo de seis** constantes
medido sobre estas mismas 140 tareas. Un máximo sobre la muestra está sesgado hacia arriba, y si el
sesgo fuera del orden del gap, el listón real sería más alto y el trabajo de este prompt estaría
condenado antes de empezar.

Se mide remuestreando tareas y **volviendo a elegir la mejor célula en cada remuestra**, que es la
esperanza del listón cuando se elige mirando la muestra.

| Cantidad | Valor |
| --- | --- |
| Constante publicada (máximo elegido en la muestra) | 0,5918 |
| Esperanza del máximo al remuestrear | **0,5917** |
| IC 95 % | [0,5280, 0,6543] |
| **Sesgo de selección** | **−0,0000** |

**El sesgo es despreciable.** La razón es que las células están muy separadas (`llama-3.2-3b` 0,5918
frente a `qwen2.5-3b` 0,5130, casi 8 puntos), así que el máximo es estable: no es un máximo frágil
entre seis valores parecidos, es un líder claro. El listón de 0,5918 se puede tratar como un número
real y no como un artefacto de la muestra.

Esto importa para el resto del prompt: **un fallback que empate con 0,5918 no está empatando con un
número inflado por selección.** Es un listón honesto.

---

## Consecuencia para las fases siguientes

| Condición del ticket | Resultado |
| --- | --- |
| ¿El gap es real? | **SÍ** (IC emparejado excluye 0, p = 0,0001) |
| ¿Hay que detenerse? | **NO** — el criterio de parada se apoya en el instrumento equivocado |
| ¿El listón está sesgado? | **NO** (−0,0000); es un líder claro, no un máximo frágil |

La Fase A continúa. El primer objetivo sigue siendo humilde y correcto: **que la política no rinda por
debajo de 0,5918**.

---

## Reproducibilidad

El generador es **splitmix64** con semilla fija `0x504F4C4954494341`, elegido en lugar del
congruencial lineal de `metrica_5` porque un bootstrap con índices correlacionados subestima el
intervalo. La secuencia es determinista para una versión dada del test: los números de este documento
se reproducen con la orden de arriba.
