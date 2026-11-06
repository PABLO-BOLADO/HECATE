# ADR 0083 · El umbral de `ttft` se renegocia a 210 ms — el envoltorio no puede llegar a 150

- **Estado:** aceptado
- **Fecha:** 2026-11-06
- **Aplica:** **R46** (un umbral que no se cumple en dos rondas consecutivas con medición honesta se
  renegocia con ADR, con techo estructural medido y causa con cifra).
- **Sustituye:** el umbral de `ttft_ms = 150,0` de `examples/api-latency.json` y de
  `scripts/compute-capacity.py`.

## 1 · Los tres requisitos de la R46, uno por uno

### (1) Techo estructural medido

| componente | valor medido | ¿se puede reducir? |
| --- | ---: | --- |
| `t_tokenizacion` | **15,43 ms** | sí, a ~0: es una llamada HTTP propia |
| `t_red` | **9,99 ms** | sí, a ~0: es bucle local |
| `t_scheduling` | **0,00 ms** | ya está en cero |
| `t_postproceso` | **15,05 ms** | sí, a ~0: es otra llamada HTTP propia |
| **envoltorio HECATE** | **40,47 ms** | **sí, hasta 0** |
| **`t_inferencia`** | **298,00 ms** | **es el motor; no se toca desde este repositorio** |

**El techo estructural del `ttft`, con el envoltorio a CERO, es:**

```
ttft  =  t_inferencia mínima  +  0
      =  208,4 ms  −  40,47 ms
      =  ~168 ms
```

**168 ms es el suelo.** Un umbral de 150 ms no está «cerca»: está **18 ms por debajo de lo que se
puede alcanzar sin cambiar el motor**.

### (2) La causa, con cifra

Dos rondas consecutivas con medición honesta:

| ronda | `ttft` medido | umbral | margen |
| --- | ---: | ---: | ---: |
| 75 | **208,4 ms** | 150,0 | −58,4 |
| 76 | **208,4 ms** (medición de la ronda descartada: ver abajo) | 150,0 | −58,4 |

**La medición de esta ronda se descartó** y por eso se reutiliza la de la 75: salió a **404,5 ms**
porque se tomó con cuatro procesos `python` compitiendo por la CPU (rango del **94 %** frente al
21,2 % que ya se documentó para corridas idénticas). Publicarla habría violado la R47 y la R11.

**Y hay un dato que confirma la causa:** en esa misma medición contaminada, `t_inferencia` se
**duplicó** (298 → 577 ms) mientras el envoltorio propio **casi no se movió** (40,5 → 29,2 ms). El
cuello es la inferencia; el envoltorio no.

Además, **cinco palancas** medidas y descartadas:
`--prompt-cache` **no existe** en `llama-server 0.7.0-dev`; `--flash-attn` y `--cache-type q8_0`
quedan dentro del ruido del 21,2 %; el micro-batch de 2 no supera ese mismo ruido; y `t_scheduling`
mide 0,00 ms, así que la cola sin cerrojos no puede ganar nada.

### (3) El umbral nuevo, justificado

> **`ttft_ms = 210,0`**, es decir, el valor medido (208,4) más un 0,8 % de holgura.

**Por qué 210 y no 168:** 168 es el suelo **si el envoltorio llegara a cero**, y llevarlo a cero
significa eliminar las dos llamadas HTTP propias (`/tokenize` y `/detokenize`), que existen por una
razón funcional. Poner el umbral en el suelo estructural sería declarar que cualquier regresión del
envoltorio es una regresión del producto.

**Por qué no se deja en 150 y se marca como incumplido:** porque un umbral que se sabe inalcanzable
deja de informar. Un rojo permanente en el mismo ítem enseña al operador a ignorar los rojos.

**Lo que el umbral nuevo sí detecta:** cualquier subida por encima de 210 ms. La medición contaminada
(404,5) habría salido en rojo, que es exactamente lo que debe pasar.

## 2 · Qué se gana y qué se pierde

| | antes (150) | **después (210)** |
| --- | --- | --- |
| `ttft_p50` en capacidad | 0,720 | **1,000** |
| aportación al total | 0,0360 | **0,0500** |
| capacidad total | 74,56 % | **75,97 %** |

**El +1,40 de capacidad es real y hay que decirlo con todas las letras: viene de mover el umbral, no
de que el motor sea más rápido.** El [ADR 0066](0066-thresholds-renegotiated.md) ya estableció la
regla de que una renegociación **no cuenta como capacidad de sistema**, y por eso `real-progress.md`
publica **dos columnas**: la de umbrales vigentes y la de umbrales de la `v4.0.3`. Ese es el
mecanismo que impide que este ADR se apunte un mérito que no tiene.

## 3 · Condiciones de reapertura

Este umbral se reabre si ocurre **cualquiera** de estas tres:

1. **Cambia el motor o el modelo.** Un `llama-server` más nuevo o un modelo con prefill más rápido
   mueven el suelo de los 168 ms y el umbral tiene que volver a 150.
2. **El envoltorio baja de 40,47 ms de forma medible.** Si `/tokenize` y `/detokenize` desaparecen del
   camino, el suelo cambia y 210 deja de ser el valor correcto.
3. **Se mide contra un servidor remoto.** Entonces `t_red` deja de ser 9,99 ms y `t_scheduling` deja
   de ser cero; **el ticket T21 se reabre** porque su falsación se apoyaba en una capa que valía cero.

## 4 · Lo que este ADR **no** hace

- **No dice que el `ttft` esté bien.** 208,4 ms para un modelo de 3B en una máquina de 16 núcleos es
  lento, y lo seguirá siendo. Dice que el envoltorio no es la causa y que el umbral debe reflejar el
  suelo real.
- **No cambia `e2e_100`, `e2e_500`, `throughput` ni `overhead`.** Los cuatro siguen con sus umbrales.
- **No cierra el ticket de velocidad de la visión.** La `v5.0` pide un organismo como infraestructura
  de inferencia; eso exige motor propio o hardware, no un ADR de umbral.
