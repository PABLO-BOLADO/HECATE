# ADR 0095 · El instrumento de latencia mide, o no se publica latencia

- **Estado:** aceptado, **vinculante**
- **Fecha:** 2026-11-06
- **Cumple:** R70

## 1 · El hecho que obliga

`examples/api-latency.json` publica `ttft = 222,8 ms` con un rango de **4,79 % entre las tres
repeticiones de la misma tanda**. Eso parece un instrumento estable.

No lo es. La ronda 77 midió **once corridas idénticas** del mismo binario sobre las mismas tareas y
el rango entre corridas fue del **21,2 %** (ADR 0083). Es decir:

| lo que el instrumento publica | lo que el instrumento tiene |
| --- | --- |
| 4,79 % de dispersión | **21,2 % de dispersión real** |
| `ttft = 222,8 ms` contra un umbral de 210 | la señal que se quiere medir es **más pequeña que el ruido** |

**Con un piso de ruido del 21,2 %, cualquier palanca de velocidad de menos del 21 % es
inmedible.** No «difícil de medir»: inmedible. Un `ttft` que baja de 222,8 a 200,5 está dentro del
ruido y publicarlo como mejora sería publicar azar.

Y el mismo cálculo tiene una segunda consecuencia, más incómoda: el valor **222,8 ms contra el
umbral 210** también está dentro del ruido. La ronda 77 declaró `ttft_p50` **suspendido**. Es
correcto, y significa que **el ítem de 0,05 puntos no se está midiendo**.

## 2 · La decisión

**Ninguna cifra de latencia se publica sin su piso de ruido al lado, y ninguna palanca de velocidad
se declara ganadora si su efecto es menor que ese piso.**

Tres obligaciones:

1. **Diez corridas idénticas** como mínimo para establecer el piso (`--repeticiones 10`), con el
   binario y las tareas fijos y **un solo proceso** por corrida.
2. **Mediana de diez**, no media de tres. La mediana de una muestra de diez tiene punto de ruptura
   50 %: aguanta hasta cinco valores contaminados.
3. **La cifra se publica como `mediana ± rango`**, y el rango va en la misma línea. Un `ttft` sin su
   rango es una cifra sin instrumento.

**Si tras las diez corridas el piso sigue por encima del 5 %**, no se disimula: se escribe un ADR
declarando el **techo de resolución** del instrumento (`Δ mínima detectable`) y toda mejora de
velocidad de esta ronda tiene que superar ese techo para contar.

## 3 · Las fuentes de ruido, y qué se hace con cada una

| fuente | cómo se detecta | qué se hace |
| --- | --- | --- |
| **arranque en frío del motor** | primera corrida sistemáticamente peor | calentamiento declarado y descartado de la mediana |
| **contención de CPU** | varianza entre corridas con la misma carga | un proceso por corrida, sin paralelismo |
| **caché de pesos del SO** | corridas 1-2 peores que 3-10 | se declara si se descarta |
| **térmica** | deriva monótona dentro de la tanda | se publica la deriva; si es monótona, la mediana no sirve y se dice |
| **el propio arnés** | `overhead_ms` con rango 61,22 % | se mide aparte y se resta, publicando el residuo |

El `overhead_ms` de la ronda 77 tiene un rango del **61,22 %**, el ítem menos estable de todos, y
pesa **0,05**. Se mide aparte porque si el arnés es el que oscila, restarlo del total no arregla
nada: hay que arreglar el arnés.

## 4 · Lo que este ADR prohíbe

- **Prohibido publicar una latencia sin su rango.** Sin rango no hay instrumento.
- **Prohibido bajar el umbral de 210 ms** para que `ttft_p50` vuelva a 1,000. R6 de la ronda 77 y R9
  de siempre: un test que falla se arregla, no se marca.
- **Prohibido declarar ganadora una palanca cuyo efecto sea menor que el piso de ruido.** Se publica
  «efecto dentro del ruido», que es un resultado, no un fracaso.
- **Prohibido medir con el motor ya caliente si la primera corrida se excluyó sin decirlo.**

## Verificación

`python scripts/check-rules.py --solo-instrumento`, paso 57 de `verify.sh`: exige que
`api-latency.json` declare `repeticiones ≥ 10` o, si no, un ADR con el techo de resolución; que toda
cifra de latencia del informe lleve rango; y que el umbral de `ttft_p50` siga siendo 210.
