# ¿Justifica la vía B comprar hardware? No con esta cifra

> Ticket 13 del prompt 70 (`B5`). La pregunta era condicional —«si `B4` cumple, recomendar comprar»—
> y `B4` no cumple, así que la respuesta es la otra rama. Pero conviene dejarla escrita con la cifra
> delante, porque dentro de tres meses alguien volverá a preguntarlo.

- **Fecha:** 2026-11-02
- **Cifra que la decide:** [`route-b-real-v41.md`](../benchmarks/route-b-real-v41.md) y el ADR 0053

## 1 · La cuenta

| concepto | valor |
| --- | ---: |
| p50 de un nodo en esta máquina | 2294 ms |
| p50 de dos nodos en esta máquina | 2186 ms |
| **ganancia medida** | **−4,7 %** |
| p50 objetivo de la vía B | 1430 ms |
| **lo que falta** | **756 ms** |
| coste de dos placas ARM64 (Jetson Orin Nano + Radxa, estimación) | ~500 $ |

Para que el hardware «arreglara» la vía B, dos placas tendrían que dar un p50 **1,53× mejor** que este
portátil. Y las placas ARM64 de ese precio son **más lentas** en un 3B que un portátil de 16 núcleos:
el presupuesto de memoria es menor y el ancho de banda también.

Comprar dos placas para una vía que no cumple **con la máquina más rápida disponible** es comprar dos
problemas nuevos: el mismo p50 y 500 $ menos.

## 2 · Lo que sí justificaría comprar

No la vía B. La compra solo tendría sentido por lo que la **vía C** pide, y son cosas distintas:

| comprar | para qué | qué mide |
| --- | --- | --- |
| **una** placa ARM64 | `uname -a` de placa y `cargo test` en aarch64 | que el código **funciona** fuera de x86, no que sea más rápido |
| **dos** placas ARM64 | dos `uname -a`, dos perfiles, failover real entre equipos | la vía C completa |

La diferencia importa: **una placa responde a «¿compila y corre?» y dos responden a «¿es un clúster?»**.
La primera pregunta cuesta la mitad y no está contestada.

## 3 · La recomendación, con su orden

1. **Nada, todavía.** Antes de comprar hay una ruta de coste cero: un compilador cruzado en esta
   máquina (`C1`). Si `cargo check --target aarch64-unknown-linux-gnu` compila, se sabe que el código
   es portable **sin gastar un euro**, y esa es la parte que una placa confirma después con hardware.
2. **Si `C1` compila y se quiere cerrar la vía C**: comprar **una** placa, no dos. `C3` (perfil en
   placa) y `C4` (medir la vía C) necesitan una; `C4` pide dos por definición, y eso es una decisión
   aparte que se toma con la primera midiendo.
3. **No comprar para la vía B.** Su cuello está identificado como ancho de banda de memoria en **una**
   máquina; dos placas pequeñas no lo superan.

## 4 · Qué haría cambiar esta decisión

- Que `C1` compile y que el binario ARM64 **corra** en una placa con un p50 mejor que 2294 ms con el
  mismo modelo. Entonces la vía C tendría un número y la compra se juzgaría con él.
- Que aparezca un `llama.cpp` con soporte de GPU utilizable en esta máquina: cambiaría el cuello de
  sitio (de memoria a cómputo) y el −4,7 % dejaría de ser el techo.

Ninguna de las dos cosas está en el backlog, y por eso `B5` se cierra con «no comprar» y una fecha de
revisión, no con un «pendiente».
