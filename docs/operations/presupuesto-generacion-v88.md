# Presupuesto de generación · ronda 88

> **R124** ([ADR 0155](../adr/0155-generation-budget.md)). Este documento se escribe **antes** de
> lanzar la primera generación, y se completa con los minutos reales al terminar.
>
> La regla existe porque dos rondas seguidas —86 y 87— declararon mediciones con `medido: false`
> aplazando el trabajo con la misma frase: «la generación no cabe en la ronda». Dos veces es una
> costumbre, no una excusa. Aquí el presupuesto se declara con números, se ejecuta, y si no cabe se
> cierra `propuesta_con_ADR` con el comando literal.

## El instrumento, medido antes de presupuestar (R70)

No se estima lo que se puede medir. Una sonda de **una tarea × las seis células** sobre
`banco-matematicas-v87.json`, con el adaptador real:

```bash
.venv/Scripts/python.exe scripts/measure-banco-sellado.py \
  --banco examples/banco-matematicas-v87.json --volcado /c/tmp/probe.json --medir --limite 1
```

| medida | valor |
| --- | ---: |
| pared total, 6 células × 1 tarea | **49 s** |
| generación pura (suma de `ms` de las 6 filas) | **26,3 s** |
| carga de los 6 modelos (arranque) | ~8 s |
| célula más rápida | `smollm2-360m`, 2 263 ms |
| célula más lenta | `llama-3.2-3b`, 8 565 ms |

**De dónde sale la estimación:** `26,3 s/tarea × 40 tareas = 1 052 s ≈ 17,5 min` de generación, más
`12 cargas de modelo ≈ 16 s`, más el arranque y parada de cada motor (~2 s × 12). Redondeado hacia
arriba: **22 min** para las 240. Es una extrapolación lineal y se declara como tal; los minutos
reales se escriben abajo en cuanto se corra.

## El presupuesto

| ticket | generaciones | células | estimado_min | real_min |
| --- | ---: | ---: | ---: | ---: |
| T23 · `matematicas` | 120 | 6 | 11 | **7,1** |
| T24 · `razonamiento` | 120 | 6 | 11 | **6,2** |
| T37 · creatividad (fase 3) | 120 | 6 | 11 | 0 |
| **total** | **360** | 6 | **33** | **13,3** |

`360 < 500`: el límite de R124 no se roza. Si una ronda futura abre con más de 500 pendientes, es
que el presupuesto se está usando para no medir.

**Los dos `real_min` de la fase 2 están medidos, no estimados**, y son la suma de los `ms` de las
240 filas (no el reloj de la shell). Salieron **más baratos** que la estimación porque la sonda se
corrió con la caché de modelos fría. `T37` sigue a 0 hasta que se corra: un presupuesto que nace
con los minutos puestos es una estimación disfrazada de medición.

## Los comandos, literales

Los dos bancos están sellados y auditados desde la ronda 87 (`0` tareas no componibles en los dos).
No hay que reconstruirlos: **solo falta generar las respuestas**. El adaptador
`scripts/measure-banco-sellado.py` verifica el sello, traduce `enunciado`→`prompt` y delega en
`scripts/measure-emergence.py`.

```bash
# T23 · matemáticas (120)
.venv/Scripts/python.exe scripts/measure-banco-sellado.py \
  --banco examples/banco-matematicas-v87.json \
  --volcado examples/generaciones-matematicas-v88.json --medir

# T24 · razonamiento (120)
.venv/Scripts/python.exe scripts/measure-banco-sellado.py \
  --banco examples/banco-razonamiento-v87.json \
  --volcado examples/generaciones-razonamiento-v88.json --medir

# T37 · creatividad (120), fase 3
.venv/Scripts/python.exe scripts/measure-banco-creatividad.py --medir
```

Los tres usan `--reanudar`: el volcado se escribe **tras cada célula**, así que cerrar el terminal a
mitad no pierde lo medido. Volver a medir una célula hecha no añade información —solo otra pasada
con otra temperatura de máquina— y haría incomparables dos informes.

## Por qué no se lanzan las dos a la vez

El carril de datos ([`carril-datos.md`](carril-datos.md)) permite paralelizar **entre carriles**, no
dentro del gate, y `measure-emergence.py` arranca los motores **de uno en uno** a propósito: tres
`llama-server` a la vez competirían por los mismos núcleos y las latencias dejarían de significar lo
que dicen. Como la latencia es una de las cifras del informe, se mide en serie.

Y no se lanzan durante la puerta: 27 minutos de `pytest` comiéndose la CPU falsearían los `ms` de
cada célula. La sonda de arriba se corrió con la máquina libre.

## Lo que este presupuesto NO cubre

| hueco | por qué no está aquí |
| --- | --- |
| calibración del juez (20 % de R84) | exige un instrumento externo que no existe: bloqueado, se declara |
| auditoría del juez (R125) | no es inferencia: es una etiqueta **humana** de 15 min |
