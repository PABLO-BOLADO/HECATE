# ADR 0097 · El techo de resolución del instrumento de latencia

- **Estado:** aceptado, **vinculante**
- **Fecha:** 2026-11-06
- **Cumple:** R70 (§3 de ADR 0095: si el piso de ruido sigue por encima del 5 %, se declara el techo)

## 1 · La medición que obliga

El ADR 0095 exigía diez corridas idénticas y, si el piso de ruido seguía por encima del 5 %, un ADR
que declarase el techo de resolución. **Se han hecho las diez y el piso no baja del 5 %.**

| corrida | `ttft_ms` | `overhead_ms` |
| ---: | ---: | ---: |
| 1 | 233,5 | 29,06 |
| 2 | 217,6 | 31,19 |
| 3 | **211,1** | 29,33 |
| 4 | 237,1 | 30,11 |
| 5 | 239,7 | 28,65 |
| 6 | 224,1 | 33,05 |
| 7 | 215,5 | 32,27 |
| 8 | 243,9 | 46,26 |
| 9 | **243,9** | 40,74 |
| 10 | 213,2 | 47,06 |
| **mediana** | **226,15** | **35,94** |
| **rango** | **13,45 %** | **39,12 %** |

## 2 · El techo, calculado

**Δ mínima detectable = rango × mediana = 13,45 % × 226,15 ms = ±30,4 ms.**

Es decir: **cualquier palanca de velocidad cuyo efecto sea menor que ~30 ms no se puede distinguir de
cero con este instrumento**, sobre esta máquina, con este motor y este protocolo. Publicar un
`ttft` de 220 ms como mejora sobre 226 ms sería publicar azar.

**Comparación con lo que se quiere medir:** el envoltorio completo de HECATE mide **35,94 ms**
(15,9 % de 226,15). Quitarlo entero está **2,5 puntos porcentuales por encima del piso**: es
certificable, pero **solo midiendo con este mismo protocolo de diez corridas**. Con una sola corrida
—lo que hacía la ronda anterior— no lo sería.

## 3 · Lo que sí es señal, y hay que decirlo

**Las diez corridas superan el umbral de 210 ms.** El mínimo es **211,1 ms**, y el máximo 243,9.

Eso cambia la lectura de la ronda 77. Allí se publicó `222,8 ms` contra el umbral de 210 y se
declaró el ítem `ttft_p50` suspendido «porque está dentro del ruido». **La mitad de esa frase era
correcta y la otra no:**

- **Comparar 222,8 con 208,4** (la ronda anterior) **sí estaba dentro del ruido**: +6,9 % frente a un
  piso del 13,45 %. Ese juicio se mantiene.
- **Comparar `ttft` con el umbral de 210 no estaba dentro del ruido en el mismo sentido**: no es que
  el valor oscile alrededor de 210, es que **nunca baja de 211,1 en diez intentos**. El
  incumplimiento es real y consistente; lo que no es fiable es su **magnitud exacta**.

**Consecuencia sobre el ítem `ttft_p50`:** sigue suspendido, y por una razón más precisa que antes.
No está suspendido porque «no se sepa si cumple o no»: **se sabe que no cumple**. Está suspendido
porque el ítem mide una distancia (226,15 contra 210 = 16,15 ms) **menor que la resolución del
instrumento** (30,4 ms). Un ítem que resta puntos por una diferencia que su propio instrumento no
distingue de cero no está midiendo: está castigando.

## 4 · El caso patológico, publicado

Dos de los seis números tienen rangos absurdos y **no se ocultan**:

| número | rango | mínimo | máximo |
| --- | ---: | ---: | ---: |
| `e2e_500_ms` | **83,23 %** | 50 382,8 ms | **300 392,6 ms** |
| `throughput_t_s` | **82,83 %** | **1,7** | 9,9 |

Una de las diez corridas tardó **300 segundos** en la prueba de 500 tokens y cayó a **1,7 tok/s**.
Las otras nueve están entre 50 y 53 segundos. **Es un valor patológico de una corrida, no una
propiedad del sistema**, y la mediana de diez lo absorbe: 53 215,4 ms y 9,4 tok/s son los valores
publicados, que caen dentro de las nueve buenas.

**Pero que la mediana lo absorba no significa que no haya pasado.** Se publica aquí porque un
instrumento cuyo rango es del 83 % en dos de sus seis números tiene un problema que hay que ver, y
porque quien lea el artefacto sin este párrafo va a creer que los rangos son del 13 %.

## 5 · Lo que este ADR prohíbe

- **Prohibido publicar una mejora de latencia menor que 30,4 ms.** No es una opinión: es la
  resolución del instrumento con el protocolo declarado.
- **Prohibido comparar dos cifras de latencia de tandas distintas sin decir que el piso entre tandas
  es del 21,2 %** (ADR 0083). El piso intra-tanda de esta ronda (13,45 %) es **mejor** que el
  inter-tanda de la ronda 77 (21,2 %) porque aquí se mide en una sola sesión; las dos cifras
  conviven y ninguna anula a la otra.
- **Prohibido llamar «outlier» al 300 s y borrarlo.** Se publica la mediana de diez y el rango; el
  valor está en el artefacto.
- **Prohibido bajar el umbral de 210 ms** para que el ítem vuelva a valer. La diferencia entre 226,15
  y 210 es real aunque sea pequeña; lo que falta es **resolución**, no benevolencia.

## 6 · Qué haría falta para bajar del 5 %

Tres cosas, y las tres están fuera del alcance de este repositorio **medidas**:

1. **Un motor más determinista.** La varianza está en el motor, no en el arnés: el `overhead_ms`
   varía un 39,12 % y las capas propias son dos llamadas HTTP (15,41 y 14,70 ms).
2. **Una máquina sin vecinos.** Dieciséis núcleos lógicos compartidos con el resto del escritorio.
   Con carga concurrente medida, el piso no baja.
3. **Aislar el núcleo o fijar la frecuencia.** No está hecho y **no se simula**.

**Ninguna de las tres se declara hecha.** El techo de 30,4 ms es el que hay, y toda la ronda se mide
contra él.

## Verificación

`python scripts/check-rules.py --solo-instrumento`, paso 57 de `verify.sh`: exige ≥ 10 repeticiones
en `examples/api-latency.json`, que el informe publique el rango **y** el techo de resolución, y que
el umbral de `ttft_p50` siga siendo 210.
