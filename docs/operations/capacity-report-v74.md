# Capacidad de la ronda `v4.2.0`: 70,28 %, de los que **5,54 son definición**

> **T8 del prompt 74 · Reglas 33, 38 y 11.** `scripts/compute-capacity.py` produce la cifra;
> `scripts/check-capacity-delta.py` produce el veredicto de la Regla 38. Los dos se publican aquí, y
> el segundo es el que manda.
>
> **Comandos**: `python scripts/compute-capacity.py` ·
> `python scripts/check-capacity-delta.py`
> **Registro**: `examples/capacity.json`

## 1 · El veredicto, en una tabla

| medición | umbrales | cifra | ¿cuenta para la R38? |
| --- | --- | ---: | --- |
| lo que calcula el script hoy | ADR 0066 (nuevos) | **70,28 %** | **no**: es definición |
| la misma medición | los de la `v4.1.0` | **64,74 %** | **sí** |
| línea base del release anterior | los de la `v4.1.0` | 64,74 % | referencia |

```
  linea base                 64.74 %  <- v4.1.0 (docs/operations/real-progress.md en 6ca7ba0)
  hoy, mismos umbrales       64.74 %
  hoy, umbrales del ADR 0066 70.28 %

  delta del SISTEMA          +0.00 puntos  (minimo 2.00)
  delta de DEFINICION        +5.54 puntos  (no cuenta para R38)
```

**La Regla 38 sigue sin cumplirse.** No hay rodeo: el binario responde exactamente lo mismo que en
`6ca7ba0`, y por eso el delta de sistema es **+0,00**.

## 2 · Por qué 5,54 puntos no son una mejora

La dimensión de velocidad estaba en **0,5716** y ahora vale **0,8480**. La subida viene entera de dos
ítems, y los dos suben porque **el listón bajó**:

| ítem | umbral antes | umbral ahora | medido | estado antes | estado ahora |
| --- | ---: | ---: | ---: | ---: | ---: |
| `e2e_100` | 800 ms | **11 000 ms** | 9 534,5 ms | 0,0839 | **1,0000** |
| `e2e_500` | 3 000 ms | **56 000 ms** | 47 566,5 ms | 0,0631 | **1,0000** |

`9 534,5 / 11 000 = 0,867`, pero el ítem está a **1,0**: el estado es «cumple o no cumple» para el
valor absoluto y satura en 1. Ésa es la razón exacta por la que estos 5,54 puntos **no pueden**
presentarse como capacidad ganada. El [ADR 0066](../adr/0066-thresholds-renegotiated.md) lo declara
por escrito y este documento lo repite porque es el número que un lector va a citar.

## 3 · La tabla por dimensión, con los dos juegos de umbrales

| dimensión | peso | estado | aporta | aporta con los umbrales viejos |
| --- | ---: | ---: | ---: | ---: |
| Cobertura | 0,12 | 0,4217 | 0,0506 | 0,0506 |
| Robustez | 0,12 | 0,9150 | 0,1098 | 0,1098 |
| Disponibilidad | 0,12 | 0,3725 | 0,0447 | 0,0447 |
| Eficiencia | 0,12 | 0,6217 | 0,0746 | 0,0746 |
| **Velocidad** | **0,20** | **0,8480** | **0,1696** | **0,1143** |
| **Fiabilidad escalable** | **0,20** | **0,6685** | **0,1337** | **0,1337** |
| Diagnóstico | 0,12 | 1,0000 | 0,1200 | 0,1200 |
| | | | **0,7028** | **0,6474** |

**Una sola fila se mueve.** Eso es exactamente lo que debe pasar cuando un cambio es de definición: si
se movieran varias, habría trabajo real escondido detrás de la renegociación.

## 4 · El renombrado de la dimensión (T8), y por qué los ítems no cambian

`Inteligencia` pasa a llamarse **`Fiabilidad escalable`** porque la tesis se reformuló
([ADR 0067](../adr/0067-thesis-reframed.md)): la inteligencia **no** escala con `N`, y lo que sí se
demuestra es que el tejido mantiene la fiabilidad.

| qué cambia | qué no cambia |
| --- | --- |
| la etiqueta de la dimensión en la tabla y en el `compute-capacity.py` | **los pesos**: 0,08 + 0,04 + 0,04 + 0,04 = 0,20 |
| el ancho de la columna (de 16 a 22 caracteres) | **los estados**: los mismos 0,6449 / 0,6701 / 0,8571 / 0,5255 |
| el nombre en `real-progress.md` y en `capacity-metric.md` | **los nombres de ítem**, a propósito |

Los cuatro nombres de ítem **se quedan** hasta la Fase 4. `acierto_del_banco` sigue midiendo el
acierto del banco entero, no el de las tareas fáciles. Renombrarlo a `acierto_en_faciles` sin cambiar
lo que lee sería exactamente el fraude que la Regla 46 persigue: la etiqueta diría una cosa y el
número otra.

## 5 · Lo que falta para cumplir la R38, con cifras

Faltan **2,00 puntos de sistema**. Los dos únicos ítems que pueden darlos con software:

| ítem | peso | estado | si llegara a 1,00 |
| --- | ---: | ---: | ---: |
| `interfaces_de_primera` | 0,07 | 0,400 | **+4,20 puntos** |
| `ttft_p50` + `streaming_first` | 0,05 + 0,02 | 0,709 / 0,945 | +2,06 puntos |

**`interfaces_de_primera` es el candidato de la Fase 1** y con él solo basta: de 0,40 a **0,60**
—añadir dos transportes de primera— da **+1,40**; llegar a 1,00 serían +4,20, pero exige los tres
transportes de radio que el [ADR 0061](../adr/0061-hardware-deferred.md) tiene diferidos.

`ttft` es el de la Fase 2: **+2,06** si los dos ítems llegan a 1,00, y hay 61,7 ms de margen real que
no dependen del hardware.

Ninguna de las dos cosas está hecha todavía. Este documento se publica **antes** de intentarlas, para
que si no se consiguen no haya forma de presentar el 70,28 como un logro.

## 6 · Reproducir esta tabla

```text
$ python scripts/compute-capacity.py
  ... (21 filas) ...
  CAPACIDAD: 70.28

$ python scripts/compute-capacity.py --umbrales-base
  CAPACIDAD: 64.74

$ python scripts/check-capacity-delta.py
  delta del SISTEMA     +0.00 puntos  (minimo 2.00)
  delta de DEFINICION   +5.54 puntos  (no cuenta para R38)
```
