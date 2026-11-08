# Eje 1 · capacidad con la arquitectura completa

> **Cifra:** **4** tareas gana solo el tejido, **12** gana solo el router. **`p = 0,0768`**.
> Nivel: **`manifiesta parcial`**.
>
> Fuente: `examples/eje-capacidad-v81.json` · [ADR 0115](../../adr/0115-capacity-with-full-architecture.md) (R86).
> Cuello: **agregación**.

## 1 · Qué mide

De las 140 tareas del banco, cuántas resuelve el tejido **que el router no resuelve**. No cuántas
resuelve: cuántas resuelve **que la otra arquitectura no**. Es la medida más directa de lo que la
tesis afirma sobre el intersticio.

## 2 · La tabla de contingencia

| | cuenta |
| --- | ---: |
| resuelven **las dos** | 47 |
| gana **solo el tejido** | **4** |
| gana **solo el router** | **12** |
| **discordantes** | **16** |
| ni una | 77 |
| **tareas totales** | **140** |

`p = 0,0768`, dos colas, sobre las 16 discordantes. **No cruza el 0,05.**

## 3 · La arquitectura, declarada, porque la cifra viaja con ella

R86 exige que la capacidad se mida con la arquitectura **completa**, y esto es lo que había dentro:

| pieza | estado |
| --- | --- |
| bus cableado en el camino HTTP | **sí** (3 de 5 capas) |
| capas del bus en el camino | **3** |
| componentes del juez | **3** |
| `Specialist` en el pool | **2** |
| pool | `llama-3.2-3b`, `qwen2.5-3b` |

**La cifra no viaja sola: viaja con esta tabla.** Un 4 de 16 medido sin bus, con juez de una
componente y un `Specialist` no es el mismo 4 de 16.

## 4 · La comparación con la ronda 80, que no es la misma máquina

| | ronda 80 | ronda 81 |
| --- | ---: | ---: |
| solo tejido | **0** | **4** |
| solo router | 22 | 12 |
| `p` | 0,125 · 0,500 | **0,0768** |

**De 0 a 4.** Pero el salto no está garantizado como mejora del tejido: la máquina cambió (bus
dentro, juez de tres, dos `Specialist`). Lo que sí se puede decir es que **con las tres piezas dentro
el tejido gana cuatro tareas donde antes no ganaba ninguna**.

## 5 · El cuello, con nombre

> *«agregación: el tejido consulta tres células y elige por acuerdo, pero no compone; el consenso no
> gana donde el router acierta»*

El tejido pierde 12 donde el router acierta. No es que consulte poco — consulta 3 células de 6. Es
que **agrega por acuerdo**: cuando 2 de 3 coinciden, elige esa respuesta. Y el router acierta más a
menudo porque elige **la mejor célula para esa tarea**, no la más votada.

**Agregar por voto y enrutar por idoneidad son cosas distintas**, y en este banco la segunda gana.
Componer —usar la respuesta de una célula para corregir la de otra— es lo que falta, y es la capa 4
del bus, que hoy no corre porque no hay grupo.

## 6 · Lo que este eje no puede declarar

**No puede declarar `manifiesta`.** Con `p = 0,0768` no se rechaza la hipótesis nula con el umbral
habitual, y el nivel que se publica es **`manifiesta parcial`**: hay señal en la dirección correcta,
no hay potencia para afirmarla.

Y el banco **no es ciego** (R91): se construyó conociendo el resultado. Una medición sobre un banco
no sellado no puede declarar `manifiesta` por mucha `p` que dé.

## 7 · Cómo se reproduce

```bash
.venv/Scripts/python.exe scripts/measure-capacity-v81.py
jq '{solo_tejido, solo_router, ambas, p}' examples/eje-capacidad-v81.json
```

> El script usa **Self-Consistency** para elegir la respuesta del tejido. Una versión anterior elegía
> con `notas[celda][tarea]` —la nota del juez sobre la tarea que se está midiendo—, o sea un
> **oráculo**, y daba 6/0 con `p = 0,031`. La firma del fraude era `solo_router = 0`: imposible en un
> banco real. Está corregido y anotado por si vuelve.
