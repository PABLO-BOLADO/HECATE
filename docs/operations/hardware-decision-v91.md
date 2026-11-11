# La decisión de hardware · ronda 91

> **R148.** Al cerrar la ronda se recalculan las cuatro partes de la condición A con su valor, se
> re-emite la recomendación con **qué parte falta**, y se recalculan el coste y los puntos por dólar.
> **No se compra en esta ronda**: la decisión es del titular y esta ronda le da el número actual.
> Sustituye a [`hardware-decision-v90.md`](hardware-decision-v90.md), que queda `superado_por` este.

## 0 · La respuesta en una línea

**Esperar, y con más motivo que la ronda 90.** La condición 1 —la que el ADR 0061 eligió para decir «el
software ya no da más de sí»— está en **56,55 %** frente al **80 %** exigido: **23,45 puntos por
debajo**, cuando en la ronda 90 estaba a 17,06 y cuando se escribió el ADR a 15,26. La ronda 91 no
acercó el hardware: **lo alejó 6,39 puntos**, y lo hizo a propósito.

## 1 · Las cuatro partes de la condición A, con el valor de hoy

El ADR 0061 no dejó condiciones sueltas: dejó **una condición A de cuatro partes que se exigen a la
vez**.

| condición A (las cuatro a la vez) | exigido | ADR 0061 | ronda 90 | **hoy (ronda 91)** | ¿cumple? |
|---| ---: | ---: | ---: | ---: | :---: |
| **1** · capacidad, con los umbrales de `v4.1.0` | **≥ 80 %** | 64,74 % | 62,94 % | **56,55 %** | **no**: faltan **23,45** |
| **2** · motor con 14 mejoras medidas y `delta > 0` | **14 de 14** | 8 de 14 | 8 de 14 | **8 de 14** | **no**: faltan **6** |
| **3** · transportes con `interfaces_de_primera` | ≥ 0,60 | 0,40 | **1,000** | **1,000** | **sí** |
| **4** · cascada | ≤ 25,0 tok y nota ≥ 0,60 | 20,8 tok / 0,6002 | 20,8 tok / 0,6002 | **20,8 tok / 0,6002** | **sí** |

**Dos de cuatro, y la que falta de largo es la primera.** Se comprueba con

```bash
.venv/Scripts/python.exe scripts/check-capacity-delta.py --json
# {"capacidad_con_umbrales_base": 56.55, "linea_base": 64.74, "delta_sistema": -8.19, "cumple": false}
```

### Qué parte falta, con nombre y número

- **Falta la 1, y faltan 23,45 puntos.** `capacidad_con_umbrales_base` = **56,55** frente a **80**.
- **Falta la 2, y faltan 6 mejoras del motor.** 8 de 14 con `delta > 0` medido; la ronda 91 no añadió
  ninguna.

**Ninguna de las dos se compra con dinero**, que es el punto del ADR 0061. Comprar hoy sería comprar
**contra** la condición del propio ADR que gobierna la compra, y con **7,5 puntos más de desventaja**
que hace una ronda.

## 2 · Por qué la ronda 91 aleja la condición 1

No es un efecto colateral: es la tesis de la ronda leída en este ítem.

| corrección | efecto en la capacidad | por qué |
| --- | ---: | --- |
| `V90-3` · `cobertura_coste` retirado (R144) | **−2,69** | su curva premiaba consultar menos |
| `V90-1` · instrumento honesto (R136) | **−3,70** | el producto escribe 62,12 tokens y tarda 10 657 ms, no lo que decía el artefacto de la `v3.9.0` |
| **total** | **−6,39** | |

El ADR 0061 pide hardware **cuando el software ya no da más de sí**. Lo que la ronda 91 demuestra es
que el software **sí daba más de sí**: se estaba midiendo con un instrumento que sobrevaloraba el
resultado. La cifra baja porque era alta de más, y una condición que se cumple con una cifra inflada no
se cumple.

## 3 · El coste y los puntos por dólar, recalculados

| concepto | valor |
| --- | ---: |
| coste de las dos placas documentadas | **~$360** |
| ítem que desbloquea (`nodos_fisicos`) | 0,3333 → 1,0000 |
| **puntos de capacidad** | **+3,3333** |
| **dólares por punto** | **$108,00** |
| escenario malo | las placas no arrancan o no se documentan: el ítem se queda en 0,3333 y lo perdido son $360 |

**$108 por punto no cambia** respecto de la ronda 90 porque el margen del ítem no ha cambiado: su
estado sigue en 0,3333 (un nodo de tres). Lo que cambia es **el valor relativo**: con la cifra en 63,46,
+3,33 puntos llevarían a **66,79**, todavía **13,21 puntos por debajo** de los 80 que exige la
condición 1. **Comprar hoy no desbloquea la compra.**

## 4 · La recomendación

> **Esperar.**

- **`comprar`** sería falso: 2 de 4 condiciones, y la que falta de largo está 23,45 puntos atrás.
- **`no comprar`** también sería falso: las condiciones 3 y 4 **sí** están cumplidas, el overhead está
  medido en 1,0000 y el retorno por dólar ($108/punto) sigue siendo el mejor del backlog. Lo que
  ocurre es que **todavía no toca**.
- **`esperar`** dice eso sin cerrar la puerta, y añade la información nueva de esta ronda: **la
  distancia a la condición 1 creció**.

## 5 · Qué habría que mover para pasar a `comprar`

| condición | hoy | exigido | qué la mueve | ¿esta ronda? |
| --- | ---: | ---: | --- | --- |
| 1 · capacidad con umbrales de `v4.1.0` | **56,55** | ≥ 80 | el mismo trabajo que persigue R38 | no: la ronda la bajó 6,39 |
| 2 · mejoras del motor | **8 de 14** | 14 de 14 | seis palancas más con `delta > 0` medido | no |

**Hay un camino, y está medido:** el margen más grande y más barato del tablero son **7,47 puntos** en
`latencia_p50` + `tokens_por_tarea`, y se pagan **enviando la instrucción de brevedad desde
`ingress.rs`** (fase 3: 47,26 → 10,25 tokens, −83,5 %, con el 98 % de cumplimiento). Eso llevaría la
capacidad a ~70,93 — **el objetivo de R38**— sin comprar nada. Aun así seguiría **9 puntos por debajo**
de los 80 de la condición 1.

## 6 · Lo que este documento no hace

- **No compra.** La decisión es del titular (R148.4).
- **No mueve el umbral del 80 %.** R38 y la condición A no se tocan.
- **No hereda la cifra de la ronda 90.** Las cuatro partes se recalculan, y la 1 se movió.
- **No reescribe el `v90`.** Se marca `superado_por` y sigue siendo la fuente de lo que aquella ronda
  declaró (R123).

## 7 · Reproducir

```bash
.venv/Scripts/python.exe scripts/check-capacity-delta.py --json
.venv/Scripts/python.exe scripts/compute-capacity.py | grep -E "nodos_fisicos|CAPACIDAD"
.venv/Scripts/python.exe scripts/check-rules.py --solo-hardware-recalculado
```
