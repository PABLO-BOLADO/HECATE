# A/B del enrutado: media suavizada frente a media con incertidumbre

> Tickets 7 a 9 del prompt 46. Banco: `crates/core/mesh-router/tests/odar_ab.rs`.
> Reproduce: `cargo test -p mesh_router --test odar_ab -- --nocapture`

## 1. El resultado

Cuatro pares, 200 peticiones, calidad y latencia **variando en el tiempo**, banco determinista
(semilla fija, sin caja de aleatoriedad):

| Política | Regret | Calidad / coste | Aciertos del mejor par |
| --- | --- | --- | --- |
| EWMA (`mu`) | 9,25 | 0,02441 | 100 / 200 |
| **ODAR (`mu − λ·σ`)** | **8,63** | **0,02595** | **134 / 200** |
| Diferencia | **−6,7 %** | **+6,3 %** | **+34** |

ODAR gana las tres columnas. La mejora es **modesta** y conviene decirlo antes de que alguien cite
el artículo de referencia: allí se reporta un −75,7 % de regret y un 1,91× de calidad por coste.
Aquí sale un −6,7 % y un 1,063×.

**Por qué la diferencia es tan grande con el artículo:** su escenario tiene perfiles que cambian de
régimen y un número de brazos mucho mayor; el nuestro tiene cuatro pares con una deriva lineal. Con
cuatro brazos y una deriva suave, la media sola ya es una política razonable, y lo único que aporta
σ es no confiar en un par recién descubierto. Extrapolar los números del paper a este banco sería
justo el tipo de comparación que este repositorio evita.

## 2. Los dos errores del propio banco, que hubo que corregir antes de creerlo

### 2.1 Las dos políticas daban el mismo resultado porque ninguna exploraba

La primera versión daba **22,92 de regret y 101/200 aciertos idénticos en ambas columnas**, hasta el
último decimal. No era un empate: era que ninguna de las dos salía nunca del primer par.

- En la política estática, un par sin medidas vale `-∞` y cualquier par ya medido lo supera.
- En ODAR, un par sin medidas vale `0 − 1,0 × 0,25 = −0,25` y cualquier par medido con calidad
  positiva lo supera.

En los dos casos el primero de la lista se queda con todo el tráfico para siempre. **Eso es un
defecto del enrutado real**, no del banco, y queda fijado como test
(`sin_exploracion_ninguna_politica_abandona_el_primer_par`). Para poder medir lo que se quería
medir, **las dos** políticas exploran ahora el mismo 10 % de peticiones al azar, y así la única
diferencia que queda es el criterio de orden.

### 2.2 Las memorias no eran comparables

La EWMA tenía `α = 0,3`, es decir una ventana de ~3,3 peticiones. El estimador bayesiano tenía
`decaimiento = 0,99`, una ventana de ~100. ODAR salía **peor por ser más lento**, no por ser
bayesiano, y la comparación no decía nada sobre σ.

Corrección: las dos usan `VENTANA = 20`, con `α = 1/20` y `decaimiento = 1 − 1/20` (cuyo punto fijo
es exactamente 20). Con eso la única variable es que ODAR resta `λ·σ`.

### 2.3 El regret se medía con la calidad observada

La primera versión acumulaba `mejor − observada`, y la observación lleva ruido. Como cada política
elige pares distintos, consumen el generador en distinto orden y las dos columnas no eran
comparables. Ahora **la política aprende con ruido y se la juzga con la verdad**:
`regret = Σ (mejor_verdadera − elegida_verdadera)`.

## 3. La corrección a la fórmula de confianza del encargo

El ticket pedía `confidence = 1 − exp(−n)`. **Esa forma no cumple el criterio del propio ticket**
(«1 observación → confianza baja»): con `n = 1` da `1 − e⁻¹ = 0,632`, casi dos tercios.

Se añade la escala `TAU = 20`:

```text
confidence = 1 − exp(−n / TAU)
```

| n | `1 − exp(−n)` | `1 − exp(−n/20)` |
| --- | --- | --- |
| 1 | 0,632 | **0,049** |
| 5 | 0,993 | 0,221 |
| 20 | 1,000 | 0,632 |
| 100 | 1,000 | **0,993** |

Sobre `n / (n + k)`: la exponencial **satura antes**. Con la misma escala, la exponencial llega al
95 % en `n ≈ 60` y la racional en `n = 380`. Saturar antes conviene aquí porque la confianza
gobierna cuánto tráfico recibe un par: uno con sesenta mediciones ya está caracterizado, y seguir
tratándolo como desconocido repartiría carga por ignorancia en vez de por mérito. Hay un test que
lo fija (`la_exponencial_satura_antes_que_la_racional`).

## 4. El olvido, que no estaba en el encargo y era imprescindible

El estimador promediaba **toda** la historia. Eso es una regresión disfrazada de mejora: la EWMA
olvidaba, y sin olvido un par que estuvo mal veinte peticiones y lleva doscientas siendo el mejor
arrastra esas veinte para siempre.

`con_olvido(d)` generaliza Welford:

```text
efectivas = d · efectivas + 1
mu       += (x − mu) / efectivas
m2        = d · m2 + (x − mu_anterior) · (x − mu_nuevo)
```

Con `d = 1` es el Welford clásico **exacto**, así que los tests de aritmética siguen valiendo sin
tocarlos. Con `d < 1`, las observaciones efectivas se estabilizan en `1/(1−d)` y la media sigue a
la serie en vez de promediarla.

Medido: 100 muestras de 0,0 seguidas de 100 de 1,0 dejan la media en **0,500** sin olvido y en
**> 0,7** con `d = 0,99`.

## 5. Qué se integra y qué no

**Integrado:** `PeerReliability` alimenta el estimador con **la misma proporción** que la EWMA, en
la misma función. Ese detalle es deliberado: el defecto original de este módulo fue que existiera el
eje absoluto y no el relativo, y nadie notó su falta porque el absoluto parecía suficiente.
Actualizar los dos en el mismo sitio hace imposible que uno se quede atrás.

El router usa `calidad_ajustada_de` (`mu − λ·σ`). La media suavizada queda como cifra legible y
**fuera del camino de la petición**: hay un `#[cfg(test)]` que impide llamarla desde producción y
un comentario que explica por qué ordenar por la media sola hace que un par con una observación
empate con otro que ha demostrado lo mismo cien veces.

**Publicado:** `/v1/metrics` añade `quality_sigma_avg`. Sin esa cifra no hay forma de saber desde
fuera si el router tiene margen para elegir: con todos los pares igual de buenos, ordenar no aporta
nada y el sistema parecería estar decidiendo cuando no decide.

**No integrado:** la `λ` es una constante y no se adapta. Un valor mayor explora más y uno menor
explotа más, y elegirlo por escenario sería otro experimento.

## 6. El banco no demuestra que el sistema completo mejore

Demuestra que **con pares que cambian**, la política que descuenta incertidumbre elige mejor que la
que ordena por la media. No mide el efecto sobre la latencia de extremo a extremo, ni sobre el
coste, ni sobre la calidad percibida por el usuario. Hay un control negativo
(`con_exploracion_las_dos_politicas_encuentran_al_mejor`) y un test de determinismo
(`el_banco_es_determinista`) para que la diferencia se pueda atribuir a la política y no al azar.
