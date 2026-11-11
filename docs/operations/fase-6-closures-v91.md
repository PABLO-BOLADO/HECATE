# Fase 6 · el techo y el hardware, recalculados (T64–T71)

> Cierra la fase 6 de la ronda 91. Las dos preguntas de la fase son de arrastre: ¿cambia el techo que
> declaró el ADR 0181? ¿Sigue valiendo «esperar» para el hardware? Las dos respuestas son «sí» y «más
> que antes», y la segunda por el motivo contrario al que se esperaba.

## 0 · Lo que esta fase cambia

| | ronda 90 | ronda 91 |
| --- | ---: | ---: |
| capacidad | 69,85 | **63,46** |
| suma de márgenes (25 ítems) | 28,82 | **36,54** |
| `delta_del_techo` | — | **+7,72, hacia arriba** |
| condición 1 del hardware (capacidad ≥ 80) | 62,94 | **56,55** |
| recomendación de hardware | esperar | **esperar**, y a 23,45 puntos |

**El techo sube y la capacidad baja: es el mismo hecho.** Al cobrar el instrumento honesto, dos ítems
valen menos de lo que la fórmula decía, así que queda más margen hasta el mismo 1,0000. Un techo que
crece porque la cifra de partida empeora no es una oportunidad — es deuda.

## 1 · T64 · los 25 ítems con su Δ

Tabla completa en [`techo-v91.md`](techo-v91.md) §1, generada ejecutando
`compute-capacity.py --json`. Los tres movimientos de la ronda:

| ítem | antes | después | Δ margen |
| --- | ---: | ---: | ---: |
| `latencia_p50` | 0,500157 | **0,1342** | **+2,1959** |
| `tokens_por_tarea` | 0,742574 | **0,2415** | **+1,5033** |
| `cobertura_coste` | 0,671403 | **0,0000** | **+2,6856** |

**Los otros 22 ítems no se mueven**, y cada uno con su motivo escrito en el documento del techo. Que
22 de 25 no se muevan es el resultado de una ronda que decidió no cobrar lo que no había medido.

## 2 · T65 · el techo recalculado (R147)

`docs/operations/techo-v91.md`, con la tabla de márgenes de hoy, el `delta_del_techo` y su dirección.

- **Techo estructural:** 100,00 (la suma de los pesos, R88).
- **Margen total:** **36,5388**.
- **`delta_del_techo`: +7,72, hacia arriba.**

La fila que decide no es el techo: es **qué parte del margen es alcanzable**. El bloque más grande y
más barato son **7,47 puntos** en `latencia_p50` + `tokens_por_tarea`, y se pagan **enviando la
instrucción de brevedad desde `ingress.rs`** — una línea que esta ronda **no** ha escrito (R8).

## 3 · T66 · el ADR 0181, marcado `superado_por`

`docs/adr/0181-techo-estructural.md` lleva en la cabecera `superado_por techo-v91.md` con la dirección
publicada. **No se reescribe** (R123): se enmienda y sigue siendo la fuente de lo que la ronda 90
declaró. `hardware-decision-v90.md` recibe la misma marca.

## 4 · T67 · las cuatro partes de la condición A (R148)

| condición A (las cuatro a la vez) | exigido | ADR 0061 | ronda 90 | **hoy** | ¿cumple? |
|---| ---: | ---: | ---: | ---: | :---: |
| **1** · capacidad con umbrales de `v4.1.0` | **≥ 80 %** | 64,74 % | 62,94 % | **56,55 %** | **no**: faltan **23,45** |
| **2** · motor 14/14 con `delta > 0` | 14 de 14 | 8 de 14 | 8 de 14 | **8 de 14** | **no**: faltan **6** |
| **3** · transportes con `interfaces_de_primera` | ≥ 0,60 | 0,40 | 1,000 | **1,000** | **sí** |
| **4** · cascada | ≤ 25,0 tok y nota ≥ 0,60 | 20,8 / 0,6002 | 20,8 / 0,6002 | **20,8 / 0,6002** | **sí** |

```bash
.venv/Scripts/python.exe scripts/check-capacity-delta.py --json
# {"capacidad_con_umbrales_base": 56.55, "linea_base": 64.74, "delta_sistema": -8.19, "cumple": false}
```

**Dos de cuatro, y la que falta de largo se alejó 23,45 puntos.**

## 5 · T68 · la recomendación, re-emitida

> **Esperar.**

- `comprar` sería falso: 2 de 4, y la condición 1 está 23,45 puntos atrás.
- `no comprar` también: las condiciones 3 y 4 están cumplidas y $108 por punto sigue siendo el mejor
  retorno del backlog. Lo que pasa es que **todavía no toca**.
- `esperar` lo dice sin cerrar la puerta, **y añade el dato nuevo: la distancia creció**.

**Qué falta, con nombre:** la condición **1** (capacidad 56,55 frente a 80) y la condición **2**
(8 de 14 mejoras del motor). Ninguna se compra con dinero.

## 6 · T69 · los puntos por dólar, recalculados

| concepto | valor |
| --- | ---: |
| coste de las dos placas | **~$360** |
| ítem que desbloquea | `nodos_fisicos` 0,3333 → 1,0000 |
| puntos | **+3,3333** |
| **dólares por punto** | **$108,00** |

**$108 por punto no cambia**, porque el margen del ítem no cambió (sigue en un nodo de tres). Lo que
cambia es el valor relativo: con 63,46, +3,33 llevan a **66,79**, todavía **13,21 puntos por debajo**
de los 80 exigidos. **Comprar hoy no desbloquea la compra.**

## 7 · T70 · el documento de hardware

`docs/operations/hardware-decision-v91.md`, que sustituye al `v90` con `superado_por`.

## 8 · T71 · consolidación

```bash
.venv/Scripts/python.exe scripts/compute-capacity.py --json
.venv/Scripts/python.exe scripts/check-capacity-delta.py --json
.venv/Scripts/python.exe scripts/check-rules.py --solo-techo-recalculado
.venv/Scripts/python.exe scripts/check-rules.py --solo-hardware-recalculado
bash scripts/preflight.sh
```

| artefacto | qué contiene |
| --- | --- |
| `docs/operations/techo-v91.md` | los 25 ítems con margen, el `delta_del_techo` y qué bloque es alcanzable |
| `docs/operations/hardware-decision-v91.md` | las cuatro condiciones, la recomendación y $/punto |
| `docs/adr/0181-techo-estructural.md` | marcado `superado_por`, sin reescribir |

## 9 · Lo que esta fase deja dicho

1. **Un techo que sube porque el suelo baja no es una oportunidad, es deuda.** +7,72 de margen y −6,39
   de capacidad son dos lecturas del mismo acto de honestidad.
2. **La condición del hardware se aleja justo cuando la ronda se vuelve honesta.** El ADR 0061 pide
   hardware cuando el software ya no da más de sí; lo que la ronda demuestra es que el software daba
   más, y que se estaba midiendo con un instrumento que lo sobrevaloraba.
3. **El camino sigue siendo el mismo y está a una línea.** 7,47 puntos en `ingress.rs`; el hardware
   sigue sin ser la respuesta.
4. **Un ítem que no se mueve también hay que publicarlo.** 22 de 25 no cambian, y cada uno con su
   motivo: es la diferencia entre un tablero y una lista de deseos.
