# Manifestación de la superioridad del tejido · nivel por eje

- **Fecha:** 2026-11-07
- **Tickets:** T37–T48, T67
- **Reglas:** R78, R79, R80, R81, R82 · [ADR 0111](../adr/0111-superiority-by-construction.md)
- **Reproducir:** `python scripts/measure-holistic-intelligence.py`
- **Datos:** `examples/holistic-v80.json`

## 1 · La declaración que este documento no repite

La superioridad del tejido **es consecuencia lógica** de su definición —suma más intersticio— y está
argumentada en el [ADR 0111](../adr/0111-superiority-by-construction.md). **Este documento no la
discute: mide cuánto se manifiesta hoy.**

## 2 · El nivel de cada eje

| eje | cifra | referencia | **nivel** | **cuello** |
| --- | --- | --- | --- | --- |
| **capacidad** | 0 solo-tejido / 22 solo-router · `p = 4,77e-07`; bancos ciegos **3/50** y **1/59** con célula en 0 | el consenso pierde; la composición gana sin significancia | **manifiesta parcial** | **juez** |
| **cobertura** | **1,2215** tareas/1 000 tok | router **9,6079** | **no manifiesta** | **coordinación** |
| **coherencia** | **0,5000** (3 de 6) | router **0,1667** | **manifiesta** | — |
| **versatilidad** | **0** categorías ganadas | se exigen 2 | **no manifiesta** | **pool** |

**Un eje manifiesta, uno manifiesta parcial, dos no.** Y cada eje que no manifiesta **tiene nombre y
apellido**: no es «el tejido no sirve», es «el juez no distingue», «coordinar cuesta más de lo que
aporta» y «no hay diversidad que aprovechar».

## 3 · Lo que cada nivel significa, en una frase

- **`manifiesta`** (coherencia): el tejido **usa** su pool. Pasar de 1 de 6 a 3 de 6 no es un matiz
  estadístico; es la diferencia entre un conmutador y un tejido.
- **`manifiesta parcial`** (capacidad): la dirección es la correcta —el tejido resuelve tareas donde
  la célula saca cero, en los dos bancos ciegos— y la significancia no llega (`p = 0,125` y `0,500`),
  más el consenso como regla de selección pierde contra el histórico. Las dos cosas se publican.
- **`no manifiesta`** (cobertura, versatilidad): no hay efecto que publicar, y se dice.

## 4 · Los tres cuellos, con su causa medida

### 4.1 · Juez — por qué el eje de capacidad no cierra

El `EmbeddingJudge` compara coseno contra una referencia de **13 caracteres de mediana**. Con
referencias así, dos respuestas que dicen lo mismo con sinónimos se separan, y dos que dicen cosas
distintas comparten vocabulario. El resultado medido en la ronda 79 —el barajado empata con la señal
(3 = 3, 1 = 1)— es el mismo fenómeno visto desde el otro lado.

**Cerrarlo exige reconstruir el juez**, y eso es la condición de reapertura del
[ADR 0104](../adr/0104-fragile-or-artifact.md) §7. Meterlo a la vez que la comunicación haría
imposible atribuir el cambio.

### 4.2 · Coordinación — por qué la cobertura no cierra

Consultar 3 células cuesta **3,19×** el cómputo (12 280 contra 3 851 tokens) y resuelve **0,41×** las
tareas (15 contra 37). **La coordinación actual resta eficiencia**, y se mide.

El consenso elige el **medoide** —la respuesta más parecida a las demás—. Con respuestas cortas, el
medoide es la respuesta más **genérica**, no la más correcta. Esa es la causa concreta: la regla de
agregación premia la tipicidad, y la tipicidad no es verdad.

### 4.3 · Pool — por qué la versatilidad no cierra

**Un `Specialist` de seis células.** En 5 de 7 categorías la mejor célula supera al consenso. El
consenso solo puede promediar lo que hay, y lo que hay es una célula buena y cinco que no ganan en
nada.

**No se fuerza diversidad** (R82): se mide su aprovechamiento, que es 0,5 —alto— y su rendimiento,
que es nulo. La diferencia entre las dos cifras **es** el diagnóstico: se usa el pool y no sirve para
ganar, porque no hay variedad que explotar.

## 5 · Lo que sí ha cambiado respecto de la ronda 79

| antes | ahora |
| --- | --- |
| un eje, en su versión degenerada | **cuatro ejes** con cifra |
| veredicto binario `artefacto` | **nivel por eje** con cuello |
| el tejido era un `job queue` | **5 capas de comunicación** con latencia medida |
| coherencia 1/6 = 0,167 | **3/6 = 0,5** |
| «el efecto no existe» | «**el efecto se manifiesta en 1 de 4 ejes**, y los otros 3 tienen cuello con nombre» |

## 6 · Plan para la ronda siguiente

| prioridad | qué | qué eje desbloquea | condición |
| ---: | --- | --- | --- |
| 1 | **juez con verificación por pasos** | capacidad y cobertura | su propio banco ciego, sellado antes de medir |
| 2 | **agregación por verificación, no por medoide** | cobertura y versatilidad | comparar contra el medoide en los dos bancos ciegos |
| 3 | **segundo `Specialist`** | versatilidad | un modelo candidato en disco (hoy no hay) |
| 4 | **cablear el `CellBus` en `ingress`** | coherencia en el binario, no solo en el arnés | A/B intercalado (R3) |

**Los cuatro son ingeniería.** Ninguno exige cambiar la premisa, y ninguno se puede dar por hecho sin
medirlo.

## 7 · Lo que este documento no dice

No dice que la superioridad no exista: la existencia está argumentada en el ADR 0111 y **no es
empírica**. Dice que **hoy se manifiesta en uno de cuatro ejes**, con la cifra de cada uno y el cuello
de los otros tres. Un sistema que usa su pool pero elige peor que un router es un sistema **con tejido
y sin criterio** — y ese es un problema de ingeniería con nombre, no una refutación.
