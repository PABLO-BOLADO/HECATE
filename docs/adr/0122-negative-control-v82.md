# ADR 0122 · R92 · El control negativo se hace en cada eje, no una vez

- **Estado:** aceptado, **vinculante**
- **Fecha:** 2026-11-07
- **Cumple:** R92 · relacionado con [ADR 0104](0104-fragile-or-artifact.md),
  [ADR 0121](0121-blind-banks-v82.md)

## 1 · Por qué una cifra sin control negativo no es una medición

Una cifra mide **algo**. La pregunta que un control negativo contesta es si ese algo es **lo que se
cree que es**.

El caso ya ocurrió en este proyecto: barajar los `requires` de un banco daba **3 contra 3** y
**1 contra 1** — el efecto real y el barajado empataban. Eso significa que la señal no venía de la
estructura del banco, sino de otra cosa.

> **Si barajar la estructura reproduce el resultado, lo que se mide no es la estructura.**

## 2 · La decisión

**Cada eje medido lleva su propio control negativo.** Uno por eje, no uno por ronda.

| eje | control negativo | qué se baraja |
| --- | --- | --- |
| capacidad | el reparto de roles y la composición esperada | `requires_roles` de cada tarea |
| cobertura/coste | el coste atribuido a las células | el emparejamiento célula↔tarea |
| coherencia | qué células contribuyeron | la lista de contribuyentes |
| versatilidad | la categoría de cada tarea | la etiqueta de categoría |

## 3 · La lectura, que tiene cuatro resultados y no dos

| resultado real | control negativo | lectura |
| --- | --- | --- |
| el tejido gana | el control **no** lo reproduce | **manifiesta** — el efecto es de la estructura |
| el tejido gana | el control **lo reproduce** | **ruido** — lo que se mide no es la estructura |
| el tejido no gana | el control tampoco | **no manifiesta** — y el cuello tiene nombre |
| el tejido no gana | el control sí | **el instrumento miente** — hay que arreglarlo antes de publicar |

El cuarto caso es el que obliga a detenerse. Un control negativo que **supera** al resultado real no
significa que el sistema sea peor: significa que el instrumento está midiendo la variable equivocada.

## 4 · El control se publica aunque empate

La tentación es publicar el control solo cuando sale bien. **Se publica siempre**, en la misma tabla
que la cifra, por el mismo motivo por el que se publican las cifras que bajan: si el control empata,
eso **es** el resultado.

En la ronda 79 se publicó un control que empataba, y ese empate fue el hallazgo más importante de la
ronda. Esconderlo habría dejado `artefacto` sin explicación.

## 5 · Cómo se comprueba

`check-rules.py --solo-control-negativo` exige, por cada uno de los cuatro ejes:

1. un fichero `docs/benchmarks/control-negativo-<eje>-v82.md`;
2. la cifra real y la del control negativo, las dos;
3. la columna `¿manifiesta?` con uno de los cuatro resultados de §3.

Un eje sin control negativo **no puede declararse `manifiesta`**: se queda en `no medida`, que es lo
que de verdad es.

## 6 · Lo que este ADR no hace

No convierte un control negativo en una prueba de causalidad. Barajar y que el efecto desaparezca
dice que la estructura del banco **participa**; no dice que sea la única causa. Para eso haría falta
manipular el sistema, y eso es la ronda siguiente.

## 7 · Lo que se aprendió al implementarlo: tres barajados malos y uno bueno

> Esta sección se escribe **después** de correr los controles, y recoge tres intentos fallidos. Van
> aquí porque un ADR que solo cuenta el intento que funcionó enseña el resultado y no el método.

### Intento 1 · Los cuatro ejes salieron `artefacto`

El primer barajado de `cobertura` **intercambiaba** los tokens de las dos arquitecturas. Resultado:
la señal subió de 0,42 a **1,00**. Un intercambio no es un barajado: le da al tejido los tokens del
router y convierte su desventaja en ventaja. La lectura `artefacto` era del control, no del eje.

### Intento 2 · La coherencia no se movía porque era una constante

El estado era `consultadas / disponible` = 3/6 = **0,5000** para cualquier banco. Barajar no podía
moverla nunca. **Una constante no puede ser el estado de un eje.**

El estado pasó a `usadas / consultadas`, que sí varía. La cifra de R80 se sigue publicando en
`valores`, pero no como estado. Este es el mismo defecto que el 74,41 constante: un número que no
puede cambiar cuando el sistema cambia.

### Intento 3 · La versatilidad no puede caer de 0

Con 0 victorias, un barajado que la deje en 0 no prueba nada: el eje ya está en el suelo. Su control
se invierte —se comprueba que el barajado **no fabrique** victorias—, y su desenlace con 0 victorias
es `fragil`, no `efecto real`.

### El resultado, con los barajados correctos

| eje | real | barajado | desenlace |
| --- | ---: | ---: | --- |
| capacidad | 0,4444 | **0,0000** | **`efecto real`** |
| cobertura/coste | 0,4205 | **0,0000** | **`efecto real`** |
| coherencia | 0,3750 | 0,5208 (azar) | **`efecto real (negativo)`** |
| versatilidad | 0,0000 | 0,0000 | `fragil` |

### El cuarto desenlace que este ADR no había previsto

`efecto real (negativo)` no estaba en §3. Se añade porque el caso apareció: la coherencia real
(**0,3750**) está **por debajo** del azar (**0,5208**).

Llamarlo `artefacto` habría sido retirar el eje justo cuando acaba de encontrar lo que se buscaba.
Un eje que se aparta del azar **mide**; lo que no mide es un eje que coincide con él. Y apartarse
hacia abajo es un hallazgo sobre el sistema, no un defecto del instrumento: **el tejido aprovecha
menos consultas que elegir al azar cuántas aprovechar.**

Por eso el desenlace de la coherencia se decide por la **distancia al azar en las dos direcciones**,
y solo es `artefacto` si la distancia es menor que la caída mínima.

### Y un `artefacto` ya no tumba la ronda

§5 decía que un eje sin control no puede declararse `manifiesta`. Se precisa: un eje `artefacto`
**se retira de la fórmula** y se declara; lo que no se admite es que siga aportando capacidad. La
regla comprueba las dos cosas.
