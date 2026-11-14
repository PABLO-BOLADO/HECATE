# Decisión de hardware · ronda 92

> **`superado_por: docs/operations/hardware-decision-v95.md`** (R123, R148, ADR 0154). Este documento
> **no se reescribe**: es fechado. Deja de leerse como decisión vigente; su cifra de capacidad
> (**68,23**) y su condición A quedan como el registro de lo que se decidió en la ronda 92.
>
> **T78 · T79 · T80** · R41 (condición A), R148 (la cifra de esta ronda), R10 (lo bloqueado se
> documenta, no se simula), ADR 0061 (hardware aparcado)

## 1 · Las cuatro partes de la condición A

| parte | requisito | valor medido | ¿cumple? |
| --- | --- | ---: | :---: |
| **capacidad** | **≥ 80 %** | **68,23** | **no** (−11,77) |
| motor | **14 de 14** capacidades | 14 de 14 desde la ronda 89 | **sí** |
| transportes | **5** cableados en `ingress` (R83) | 5 | **sí** |
| cascada | operativa | `tests_en_verde` 1,0000 · `e2e_100` 1,0000 · `e2e_500` 1,0000 · `overhead_hecate` 1,0000 | **sí** |

**Condición A: 3 de 4.** La que falta es **la capacidad**, y falta mucho.

## 2 · Los ítems que mide el pool, uno por uno

| ítem | peso | estado | margen | qué significa |
| --- | ---: | ---: | ---: | --- |
| `interfaces_de_primera` | 0,07 | **1,0000** | 0,0000 | cada nodo declara identidad, rol y transporte |
| `nodos_fisicos` | 0,05 | **0,3333** | **3,3333** | **1 de 3** nodos físicos |
| `supervivencia_al_fallo` | 0,05 | 0,8333 | 0,8333 | retirar una célula y contar las que sobreviven |
| `ttft_p50` | 0,05 | 0,9286 | 0,3571 | tiempo al primer token |
| `streaming_first` | 0,02 | 0,8844 | 0,2313 | primer token en streaming |
| `overhead_hecate` | 0,05 | **1,0000** | 0,0000 | < 50 ms de sobrecoste propio (R44) |

**Una de las seis está saturada a favor** (`interfaces_de_primera`), **dos a 1,0000** y **una a un
tercio** (`nodos_fisicos`): el pool tiene un nodo y la fórmula lo dice.

## 3 · La recomendación: **no comprar**

**Tres razones, las tres con cifra:**

1. **Comprar `nodos_fisicos` no llega a la condición A.** Su margen son **3,33 puntos**; cobrarlo
   entero llevaría la capacidad a **71,56**, y la condición A pide **80**. Faltarían **8,44**.
2. **Los dos bloqueos de software más caros no necesitan máquina.**

   | ítem | margen | qué necesita |
   | --- | ---: | --- |
   | `tareas_compuestas_resueltas` | **3,8852** | **244 generaciones** (presupuesto) |
   | `capacidad_solo_tejido` | **3,7500** | un banco con más tareas que distingan tejido de célula |

   Entre los dos suman **7,64 puntos**, más del doble que el hardware, y **ninguno** necesita una
   segunda máquina.
3. **El margen alcanzable sin gastar un euro es 19,43 puntos**, frente a **3,33** por una segunda
   máquina: el hardware daría el **17 %** de lo que ya está al alcance.

**Comprar antes de cobrar el software sería pagar por el camino largo.** ADR 0061 sigue vigente y
esta ronda **no lo reabre** (R10: lo bloqueado se documenta, no se simula).

## 4 · Qué haría cambiar la recomendación

Está escrito para que no dependa de la interpretación de nadie:

- Que **el software alcance los 76,67 %** (80 − 3,33): entonces `nodos_fisicos` sería la pieza que
  cierra la condición A, y comprar tendría sentido.
- O que aparezca un ítem cuyo margen **solo** se pueda cobrar con una segunda máquina física — hoy no
  hay ninguno: `supervivencia_al_fallo` mide con el emulador y su margen es 0,83.

## 5 · T80 · Puntos por dólar: no se calcula, y se dice por qué

**No hay candidato de hardware decidido ni precio comprometido.** Un cociente puntos/dólar con un
denominador que nadie ha cotizado sería un número inventado, y la regla de esta ronda es no rellenar
un hueco con un número.

Lo que sí se publica es la comparación que decide:

| vía | puntos | coste |
| --- | ---: | --- |
| software ya identificado | **19,43** | **0 €** (generaciones y tiempo) |
| una segunda máquina | **3,33** | el precio de la máquina + montaje + 6–8 semanas |

**El cociente se puede calcular el día que haya una cotización.** Hoy, la decisión no depende de él.

## 6 · Lo que la ronda 92 sí cambia en el pool

**Nada.** La ronda cableó la instrucción en el camino de la petición y re-midió seis ítems del
contrato; **no tocó el pool, ni los roles, ni los transportes**. `nodos_fisicos` sigue en 0,3333
porque sigue habiendo una máquina, y decirlo es el trabajo.
