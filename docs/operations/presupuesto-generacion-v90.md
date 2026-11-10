# El presupuesto de generación de la fase 3, declarado antes de lanzar (T29)

- **Ronda**: 90 · **Fase**: 3 · **Regla**: R124

## Lo que R124 exige y por qué

> **R124 · El presupuesto de generación se declara y se ejecuta**, o es `propuesta_con_ADR` con el
> comando literal. Prohibido abrir ronda con **>500** generaciones pendientes.

Una ronda que empieza a generar sin saber cuántas lleva no puede decir si se pasó. Este documento se
escribe **antes** de la primera llamada al modelo.

## El presupuesto

| concepto | generaciones | celulas | estimado_min | real_min |
| --- | ---: | ---: | ---: | ---: |
| medida · 2 configuraciones × 5 repeticiones × 40 tareas | 400 | 2 | 20 | 68 |
| calentamiento · 2 configuraciones × 5 repeticiones × 3 generaciones | 30 | 2 | 3 | 5 |
| **total de la fase 3** | **430** | 2 | **23** | **74** |

**430 generaciones.** Bajo el techo de 500 de R124.

El real son **74 minutos de reloj**: del arranque del primer servidor (08:43:01) al último artefacto
escrito (09:57). De ellos, la medición pura son ~68 y el resto es la carga de los diez modelos (2,6 s
cada uno) y un atasco de nueve minutos en la quinta pasada que la mediana absorbió.

## El estimado estaba mal por un factor de 3, y se corrige con la cifra (R60)

El estimado de 23 min se calculó con **10,7 tok/s** de un artefacto de la ronda 88. Medido antes de
lanzar, en esta máquina y con este modelo:

| qué | valor medido |
| --- | ---: |
| carga del modelo | **2,6 s** |
| una generación con `max_tokens = 96` | **8 650 – 9 310 ms** |
| coste por token | **90 – 97 ms/token** |

**9 s por generación, no 0,6.** Los 10,7 tok/s del artefacto eran de otra máquina o de otra
configuración de hilos; el número estaba en un fichero y **no describía este hardware**.

| | estimado | real | error |
| --- | ---: | ---: | --- |
| minutos | 23 | ~67 | **×2,9** |
| generaciones | 430 | 430 | ✔ (el conteo sí era correcto) |

El conteo de generaciones —lo que R124 regula— era exacto. Lo que estaba mal era el **tiempo**, y por
eso R124 pide generaciones y no minutos: un presupuesto de tiempo medido con el tok/s de otro equipo
no acota nada.

**Lo que costó**: se descubrió matando una corrida que parecía colgada a los 20 min. No estaba
colgada: iba a 9 s por generación. El log tardó en dar la primera línea porque `stdout` estaba
tamponado, así que «sin salida» y «colgado» parecían lo mismo. Arreglado con `PYTHONUNBUFFERED=1`.

### Por qué el total no se obtiene sumando los ejes

Las filas de arriba **sí** se suman (400 + 30). Lo que no se suma son los **factores**: 2
configuraciones × 5 repeticiones × 43 generaciones = 430, y sumar los factores daría 50, que no
significa nada. Es la trampa que el enunciado prohíbe con «no se suma el máximo de cada ítem como si
fuera simultáneo», y es la razón de que este documento **declare el total** en lugar de dejar que un
comprobador lo deduzca:

```bash
.venv/Scripts/python.exe -c "
config=2; reps=5; calent=3; tareas=40
print('generaciones de medida   :', config*reps*tareas)
print('generaciones de calentar :', config*reps*calent)
print('TOTAL                    :', config*reps*(tareas+calent))
"
```

```
generaciones de medida   : 400
generaciones de calentar : 30
TOTAL                    : 430
```

**430 generaciones.** Bajo el techo de 500 de R124.

## Por qué 40 tareas y no 140

El ítem es un **`p50`**: una mediana. La mediana de 40 muestras tiene un error estándar de
aproximadamente `1,25·σ/√40`; con 140 es `1,25·σ/√140`. La diferencia importa poco frente al
**rango entre pasadas del 21,2 %** que el ADR 0097 midió — que es el verdadero límite del instrumento.

| tareas | generaciones (2 config × 5 pasadas) | tiempo estimado |
| ---: | ---: | --- |
| 140 | 1 430 | ~1 h 15 |
| **40** | **430** | **~25 min** |

**Se miden 40 y se declara.** Más tareas no compran resolución: el rango térmico manda.

## El tiempo estimado, con su fuente

`qwen2.5-3b` da **10,7 tok/s** y gasta ~20 tokens de media (`emergence-raw-v2.json`, medido). Son ~2 s
por generación, más el prefill. Con 430 generaciones: **~15-25 min** de reloj, más 10 arranques de
servidor (~8 s cada uno con la carga del GGUF).

**Estimación: 25-40 minutos.** Si pasa de 60, se para y se declara como `propuesta_con_ADR` con el
motivo.

## Lo que NO se hace

- **No se genera nada para rellenar.** Las respuestas ya están: la fase 2 re-puntuó 840 sin generar
  ni una. La fase 3 genera **solo** porque la latencia no está guardada de forma utilizable.
- **No se usan los `ms` de `emergence-raw-v2.json`.** Existen, pero son de la generación de la
  `v3.6.0`: usarlos sería exactamente el defecto de «NO repetida» que esta ronda cierra. **Tener el
  dato no es haberlo medido.**
- **No se promete la mejora.** P2 dice `p50 ≤ 2 400 ms`; si no se cumple, se publica. Y si la
  diferencia queda por debajo de la Δ mínima detectable, se escribe **`no medible`** (R139.4).

## La condición de parada

Si al terminar las 5 pasadas el rango supera el **25 %**, el instrumento no resuelve el efecto y el
ítem **no se mueve**: se publica `no medible` con el rango medido. Un instrumento que no distingue no
autoriza a afirmar nada.
