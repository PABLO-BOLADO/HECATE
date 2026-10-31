# Emergencia v3: las tres palancas, el control que cambia el veredicto, y la reversión

> Medido el 31 de octubre de 2026 sobre `examples/emergence-raw-v2.json` (140 tareas × 6 células,
> 840 respuestas reales de `llama-server`). Análisis: `crates/core/hecate-node/tests/emergence.rs`.
> Calibrador: `examples/calibration-isotonic-holdout.json`. `alpha = 0,25`.
>
> **Conclusión: el organismo NO supera a la mejor célula.** 0,5833 contra 0,5857, gastando 2,75×
> tokens. Por la regla escrita en el encargo, la ontología del ADR 0026 **se revierte** a la del
> ADR 0025.

## El resultado, en una tabla

Setenta tareas de evaluación (las de índice impar; la curva se ajustó sólo con las pares, así que
**ninguna tarea de evaluación participó en la calibración**).

| configuración | nota | p50 | media | tokens | escaladas | modelos |
| --- | --- | --- | --- | --- | --- | --- |
| A una célula (la más barata) | 0,4267 | 2201 ms | 3221 ms | 33,7 | 0/70 | 1 |
| B reparto por carencia | 0,4267 | 2201 ms | 3221 ms | 33,7 | 0/70 | 1 |
| **B + utilidad** | **0,5607** | 2887 ms | 4221 ms | **26,1** | 0/70 | 3 |
| B + cascada conformal | 0,4145 | 2514 ms | 3907 ms | 37,0 | 11/70 | 2 |
| C organismo | 0,4145 | 2514 ms | 3907 ms | 37,0 | 11/70 | 2 |
| U utilidad + cascada | 0,4145 | 2514 ms | 3907 ms | 37,0 | 11/70 | 2 |
| **C organismo calibrado** | **0,5833** | 9960 ms | 26 097 ms | 118,1 | 70/70 | 6 |
| **Mejor célula sola: `llama-3.2-3b`** | **0,5857** | **5302 ms** | 16 856 ms | **43,0** | 0/70 | 1 |

### Cada célula sola, medida y no estimada

| célula | nota sola | p50 | tokens |
| --- | --- | --- | --- |
| `llama-3.2-3b` | **0,5857** | 5302 ms | 43,0 |
| `qwen2.5-3b` | 0,5452 | 3074 ms | 21,1 |
| `qwen2.5-0.5b` | 0,4267 | 2201 ms | 33,7 |
| `qwen2.5-coder-0.5b` | 0,4060 | 2082 ms | 33,8 |
| `smollm2-360m` | 0,3186 | 3981 ms | 44,1 |
| `smollm2-135m` | 0,1500 | 8806 ms | 76,1 |

## Lo que dicen estos números, en orden

### 1. Las dos primeras palancas solas no bastan

La cascada conformal sigue empeorando (0,4145 frente a 0,4267): 11 escaladas que mejoran una tarea y
empeoran cinco. Ya se sabía del prompt 48 y no ha cambiado.

La **utilidad sí funciona**: 0,5607 con **26,1 tokens**, es decir, mejor nota que `A` **gastando
menos**. Es la única palanca que mejora nota y coste a la vez. Pero queda 0,0250 por debajo de
`llama-3.2-3b` sola.

### 2. La calibración funciona como mecanismo, y aun así no basta

El ECE baja de 0,2859 a 0,0598 fuera de muestra (ver [`calibration.md`](calibration.md)). La nota del
organismo sube de 0,4267 a 0,5833. El mecanismo hace exactamente lo que se proponía.

Y el organismo **pierde igual**, porque llega al mismo sitio que la célula grande gastando el triple.

### 3. La cascada calibrada se come al organismo

`B + cascada calibrada` y `C organismo calibrado` dan **exactamente lo mismo**: 0,5833, 70/70
escaladas, el mismo p50. La razón es que ahora la cascada **siempre escala**: con `alpha = 0,25` y esta
curva, ninguna célula barata pasa el umbral, así que se recorre el orden hasta el final. El tejido, los
posteriores por dimensión y la política de escalada **no llegan a ejecutarse**.

El organismo no degenera porque el tejido falle. Degenera porque la cascada lo deja sin decisiones que
tomar. Es un dato sobre el diseño, no sobre la implementación.

### 4. El control, que es lo que decide

```text
C organismo calibrado  0,5833   118,1 tokens   9960 ms p50
llama-3.2-3b sola      0,5857    43,0 tokens   5302 ms p50
                       ------   -------------  ----------
                       -0,0024   2,75×          1,88×
```

El organismo **pierde** en nota, en tokens y en latencia, contra una política que no decide nada
(«usa siempre la célula de mejor perfil medio»).

## El giro que obliga a desconfiar del resultado anterior

Con **cinco** células, la misma medición daba:

```text
C organismo calibrado     0,5631
mejor célula (qwen2.5-3b) 0,5452
                          ------
                          +0,0179   ->  el organismo ganaba
```

Añadir **una** célula —`llama-3.2-3b`, de otra familia y con mejor perfil medio— invierte el signo:

```text
C organismo calibrado  0,5833
llama-3.2-3b sola      0,5857
                       ------
                       -0,0024   ->  pierde
```

**Un resultado que cambia de signo al añadir una célula no es una propiedad del organismo.** Es una
propiedad de la lista de células. Ese es, probablemente, el hallazgo más importante de los tres
prompts: no es que la ventaja fuera pequeña, es que no era estable.

## El criterio de aceptación estaba mal elegido

Los prompts 47 y 48 juzgaron con `C > B >= A`, donde `A` es la célula **más barata**. Ganar a la
célula más barata demuestra que añadir capacidad ayuda; no dice nada sobre si organizar ayuda, porque
cualquier política que elija la célula grande gana a `A`.

```text
C 0,5833  vs  A 0,4267   ->  +0,1567  «el organismo gana»   (engañoso)
C 0,5833  vs  Z 0,5857   ->  -0,0024  «el organismo pierde» (la pregunta real)
```

El criterio se corrigió en el código: `criterio()` recibe ahora la mejor célula **medida** (se mide
cada célula sola en las mismas 70 tareas) y no estimada por perfil medio. Queda como regla: **ninguna
medición futura puede declarar una victoria comparando contra la célula más barata.**

## Por qué la calibración sí era necesaria aunque no salve al organismo

La confianza cruda no era una probabilidad: 0,6851 de media con 37,7 % de aciertos, ECE 0,3080. La
cascada comparaba ese número con `alpha` como si lo fuera. Corregirlo es correcto **en sí mismo**,
independientemente de lo que decida el ADR: un plano de control que decide con un número mal escalado
está roto aunque el resultado final salga bien por casualidad.

Lo que la calibración **no puede** hacer es crear organización donde no la hay. Sube la nota porque
hace que la cascada llegue siempre a la célula buena; y llegar siempre a la célula buena es, por
definición, no organizar nada.

## Qué NO demuestra esta medida

- **No demuestra que el organismo sea inútil en general.** Demuestra que, sobre 140 tareas escritas a
  mano, seis modelos pequeños en una máquina, y un juez que vive en este repositorio, no supera a la
  mejor de sus células.
- **No aísla el tejido.** `C` nunca llegó a ejecutar su política de escalada porque la cascada
  calibrada escala siempre. La afirmación correcta es «no se ha podido medir el tejido», no «el tejido
  no sirve».
- **El `alpha` se eligió después de ver la curva.** Legítimo para un análisis exploratorio, no lo sería
  para una afirmación pre-registrada.
- **No mide latencia de red.** Los `p50` describen el reparto sobre el volcado.

## Cómo reproducirlo

```bash
python scripts/probe-calibration.py          # emite la curva y su ECE fuera de muestra
cargo test -p hecate_node --test emergence -- --nocapture
```

El test falla si el veredicto impreso deja de coincidir con el publicado en
`examples/emergence-raw-v2.json`. Es el guardia que impide que el análisis y el informe se separen.

## Veredicto

`C 0,5833 < 0,5857`. **El organismo no supera a la mejor célula.**

Por la regla escrita —«si con estas tres palancas el organismo no supera a la mejor célula, el ADR
0026 lo dirá y se revertirá la ontología del ADR 0025»— la ontología del ADR 0025 **se restaura** y la
del ADR 0026 queda **rechazada por medición**. Ver
[ADR 0026.ter](../adr/0026-ter-third-and-final-measurement.md).

Lo que se conserva del intento, porque está medido y sirve:

| pieza | estado | por qué |
| --- | --- | --- |
| `CalibradorIsotonico` | **se conserva** | el ECE crudo era 0,31; decidir con esa cifra está mal aunque el ADR se rechace |
| `PoliticaDeReparto` + utilidad | **se conserva** | 0,5607 con 26,1 tokens: mejor nota que `A` gastando menos |
| `CascadaCalibrada` | se conserva, **desactivada** | su garantía es empírica y está medida; no se despliega por omisión |
| Ontología pluricelular del ADR 0026 | **rechazada por medición** | no supera a la mejor célula, y el signo no es estable |
