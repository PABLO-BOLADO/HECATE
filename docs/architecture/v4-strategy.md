# Estrategia de la `v4.0.0` · las tres vías que quedan abiertas

> Ticket 3 del prompt 67. El [ADR 0043](../adr/0043-routing-line-closed.md) cierra una línea con una
> cifra. Este documento abre las tres que quedan, cada una con su objetivo numérico, su criterio de
> falsación y su coste. Sin esto, los tickets de la `v4` serían huérfanos.

## El punto de partida, en una tabla

| fila | score | tokens | p50 (ms) |
| --- | ---: | ---: | ---: |
| constante (`qwen2.5-3b`) | 0,5645 | **11,8** | **2859,1** |
| oráculo (techo) | 0,6154 | 16,5 | 2140,8 |
| **cascada + confianza (0,50)** | **0,6009** | 21,2 | 3129,5 |

Margen del oráculo: **+0,0509**. La cascada captura **+0,0363**, que es el **71 %** del margen. Es lo
único que ha batido a la constante en seis releases.

Y su problema, en una frase: **paga la respuesta barata en todas las tareas y la cara en el 49 %**.
Por eso sus tokens no pueden bajar de los de la constante **por construcción**. La tesis de la
`v3.9.0-rc2` pedía `tokens ≤ 11,8`; para una cascada eso es imposible, no difícil.

---

## Vía A · eficiencia de la cascada

**La única vía que no depende de comprar nada.**

### El objetivo, y por qué son dos cifras

El prompt 67 escribe dos objetivos incompatibles:

| sitio del enunciado | objetivo | reducción frente a 21,2 |
| --- | --- | ---: |
| Regla 0 y Regla 17 | `tokens ≤ 20,2` | **−4,7 %** |
| §Visión a corto plazo | «reducción **≥ 30 %**» | **−30 %** → `tokens ≤ 14,8` |

Se adopta **el más exigente**, `tokens ≤ 14,8`, por dos razones: es el que el prompt escribe como
condición de la `v4.0`, y `≤ 20,2` no es un objetivo sino un redondeo (21,2 − 1). Si sólo se alcanza
`≤ 20,2` se publica como **parcial**, no como cumplido.

> **Objetivo:** `score ≥ 0,6009` con `tokens ≤ 14,8` y `p50 ≤ 3129 ms` (no empeorar la latencia).
>
> **Falsación:** si tras aplicar todas las palancas disponibles el mínimo alcanzable es
> `tokens > 14,8` con `score ≥ 0,6009`, la vía A se falsa con esa cifra y se publica el mínimo
> alcanzable como resultado.

### Las palancas, y qué las distingue

| palanca | mecanismo | ahorro esperado | riesgo |
| --- | --- | ---: | --- |
| **verificación perezosa** | no verificar si la confianza barata es alta | **alto**: sólo se paga la cara donde la señal duda | bajo |
| cache de verificaciones | reutilizar el veredicto entre tareas parecidas | medio | medio: mide parecido, no acierto |
| batching | agrupar verificaciones | **cero en tokens**, sólo latencia | bajo |
| early exit isotónico | umbral calibrado en vez de cuantil | medio | bajo |
| muestreo probabilístico | verificar el 30 % | alto | **alto**: rompe la garantía de cobertura |

Dos observaciones que ahorran trabajo:

1. **El batching no baja tokens.** Agrupa para bajar latencia, y la latencia no es el problema de la
   vía A: el problema son 21,2 tokens contra 11,8. Un ticket de batching no puede cumplir el objetivo
   de la vía, y decirlo antes evita medirlo dos veces.
2. **La verificación perezosa y el early exit son la misma palanca** con distinto nombre: las dos
   deciden *no verificar* cuando la confianza es suficiente. Se implementa **una**, con dos formas de
   calibrar el umbral (cuantil fijo y isotónico), y se mide cuál calibra mejor.

### La cuenta que decide si la vía A es posible

Si se verifica sólo la fracción `f` de las tareas, el coste esperado es:

```text
tokens(f) = 11,8 · 1            (la barata, siempre)
          + 15,5 · f            (la cara, sólo cuando se verifica)
```

Con `f = 0,49` (la fila de 0,50 de `hybrid-2-v39.md`): `11,8 + 7,6 = 19,4`. La tabla publicada dice
**21,2**, y la diferencia es que la tabla cobra la cara *además* de la barata también cuando la
segunda respuesta es la misma célula. Con `f = 0,19`: `11,8 + 2,9 = 14,7` — **justo el objetivo**.

> **La palanca tiene un nombre y un número:** hay que bajar la fracción verificada de **0,49 a ≈0,19**
> sin perder score. El resto del prompt 67 es, en la vía A, esta frase.

---

## Vía B · paralelismo real

**Depende de tener dos nodos, no de código.**

> **Objetivo:** `score ≥ 0,5645` con `p50 ≤ 1430 ms` (la mitad de la constante).
>
> **Falsación:** si con dos nodos la latencia no baja de 2859 ms, el paralelismo no aporta y la vía B
> se falsa. Nota importante: **la latencia p50 ya está medida sobre respuestas de `llama-server`
> almacenadas**, no en vivo; con un volcado estático el p50 es una propiedad de las respuestas, no del
> reparto. Un resultado de "no baja" podría ser un límite del instrumento y no de la idea, y hay que
> distinguirlo.

| palanca | mecanismo | riesgo |
| --- | --- | --- |
| prefill/decode separados (Splitwise, `2311.18677`) | dos máquinas, una por fase | **ya implementado** en `mesh-scheduler` (ADR 0003); nunca ejercitado |
| batch repartido | round-robin entre nodos | bajo en código, alto en medición |
| pipeline paralelo | prefill de `i+1` mientras decode de `i` | alto |

**El bloqueo real:** sin dos procesos reales no hay nada que medir, y la Regla 15 prohíbe contar
`mesh-net-emulator` como hardware. Dos procesos locales con `--listen` distintos **sí** serían dos
nodos reales en la misma máquina, y eso es lo que la Fase 2 tiene que intentar antes de declarar
bloqueo.

---

## Vía C · hardware ejecutado

**El 0 % que no se mueve desde la `v3.6.0`.**

> **Objetivo:** `uname -a` de **≥2 placas** en `docs/operations/`, con perfil medido.
>
> **Falsación:** no se falsa — se bloquea. Un bloqueo declarado no es un resultado (Regla 10) y no
> cuenta para el release (Regla 15).

| hardware | coste | qué desbloquea |
| --- | ---: | --- |
| Jetson Orin Nano Super (8 GB, ARM64) | ~$249 | ARM64 real, célula con GPU |
| Radxa Cubie A7Z (8 GB, ARM64) | ~$60 | ARM64 barato, rol de ingress |
| cables, fuente, adaptadores | ~$50 | — |
| **total** | **~$360** | vía C completa |

Tres rutas se pueden intentar **sin comprar nada**, en orden de coste creciente:

1. **Cross-compile** a `aarch64-unknown-linux-gnu`. Prueba que el código compila para ARM64 sin
   ejecutarlo. **No es hardware** y no cumple la vía C, pero desbloquea la mitad de su riesgo.
2. **QEMU** con una imagen ARM64. Ejecuta los tests. **Sigue sin ser hardware** — es emulación, y la
   Regla 15 obliga a declararlo como bloqueo, no como resultado.
3. **Placa física.** La única que cumple.

La ruta 1 es la que más información da por hora invertida: si el workspace no compila para ARM64, no
hay placa que lo salve, y eso se descubre en 20 minutos.

---

## Orden de ataque, y por qué

| orden | vía | por qué en este puesto |
| ---: | --- | --- |
| 1 | **A** | es la única que se puede recorrer hoy; su objetivo está a una palanca de distancia |
| 2 | **C, ruta 1** (cross-compile) | 20 minutos, y decide si la vía C es alcanzable alguna vez |
| 3 | **B** (dos procesos locales) | desbloquea la medición sin comprar hardware |
| 4 | **C, ruta 3** (placa) | depende de presupuesto, no de trabajo |

## Lo que este documento NO promete

- **No promete que la vía A llegue.** Bajar la fracción verificada de 0,49 a 0,19 sin perder score es
  el problema entero, y si la confianza no separa lo suficiente, no se puede. Entonces la vía A se
  falsa con su mínimo alcanzable.
- **No promete que la cascada pueda cumplir la tesis de la `v3.9`.** `tokens ≤ 11,8` le es imposible
  por construcción. La vía A persigue un presupuesto, no la tesis.
- **No incluye la vía del routing.** Está cerrada por el ADR 0043 y no vuelve a aparecer aquí.
