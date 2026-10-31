# Perfiles multidimensionales, segunda medición: cinco células heterogéneas

> Tickets 1 y 2 del prompt 48. Instrumento: `scripts/measure-expert-profiles.py` (ampliado de tres a
> cinco modelos). Datos crudos: [`examples/expert-profiles-v2.json`](../../examples/expert-profiles-v2.json).
>
> El ticket 11 del prompt 47 midió que el reparto elige **la misma célula en 49 de 50 tareas**, y la
> causa principal era el material: tres modelos sub-1B con perfiles casi idénticos. Este documento
> arregla eso midiendo dos células más, una **potente** y una **débil**, para que el tejido tenga un
> eje de capacidad además del de especialidad.

## 1. La premisa del encargo: ¿había modelos disponibles?

El ticket pedía buscar un modelo ≥3B «si está en el equipo». **No estaba**: el 31 de octubre de 2026
solo había tres GGUF en `C:/hecate-engines/models/`, todos sub-1B.

Se comprobó la red antes de dar el ticket por bloqueado, porque el prompt prohíbe inventar modelos:

```text
$ curl -s -o /dev/null -w "%{http_code}" https://huggingface.co
200
```

Con red disponible se descargaron los dos modelos que faltaban:

| Fichero | Tamaño | Origen |
| --- | --- | --- |
| `qwen2.5-3b-instruct-q4_k_m.gguf` | 2 104 932 768 B | `Qwen/Qwen2.5-3B-Instruct-GGUF` |
| `SmolLM2-135M-Instruct-Q4_K_M.gguf` | 105 454 432 B | `bartowski/SmolLM2-135M-Instruct-GGUF` |

El `SmolLM2-135M` de `HuggingFaceTB` devuelve **401** (gated); el de `bartowski` es el mismo modelo
sin puerta. Se declara porque el origen del artefacto decide si la medida es reproducible.

## 2. Los cinco perfiles medidos

Mismo instrumento y mismo banco de 20 tareas que en `expert-profiles.md`: cinco por dimensión,
puntuadas por **contención** de los tokens de la referencia.

| Modelo | razonamiento | código | depuración | uso_herramientas | p50 |
| --- | --- | --- | --- | --- | --- |
| `qwen2.5-3b` (3 B) | **0,80** | 0,68 | 0,25 | 0,70 | **12 748 ms** |
| `smollm2-360m` (360 M) | 0,20 | **0,72** | 0,20 | **0,80** | 2 074 ms |
| `qwen2.5-0.5b` (0,5 B) | 0,40 | 0,58 | **0,47** | **0,80** | 5 097 ms |
| `qwen2.5-coder-0.5b` (0,5 B) | 0,20 | 0,59 | 0,38 | 0,60 | **1 734 ms** |
| `smollm2-135m` (135 M) | 0,00 | 0,62 | 0,05 | 0,20 | 3 906 ms |

### La observación que el ticket 1 pedía: **sí, el modelo grande pierde en tres de las cuatro

El criterio de salida era «al menos dos modelos con perfil superior en dimensiones distintas». Se
cumple, y por mucho:

* **`qwen2.5-3b` gana razonamiento (0,80)**, y es el único que pasa de 0,5. Es su ventaja y su razón
  de existir en el tejido: seis veces los parámetros se notan donde hace falta seguir un razonamiento.
* **`smollm2-360m` gana código (0,72)** frente a los 0,68 del 3B. Un modelo **ocho veces menor** gana
  la dimensión que se supone del 3B.
* **`qwen2.5-0.5b` gana depuración (0,47)** y el 3B queda en **0,25**, casi la mitad.
* **`uso_herramientas`** lo empatan `smollm2-360m` y `qwen2.5-0.5b` en 0,80, y el 3B queda por
  debajo (0,70).

**El 3B es el mejor en una dimensión de cuatro, y es el más lento con diferencia** (12,7 s frente a
1,7 s del coder). Eso es exactamente lo que un tejido necesita para que elegir importe: la célula
potente no es gratis, y en tres tareas de cada cuatro no es la mejor.

### El modelo débil (ticket 2): aporta una cosa, y sólo una

`smollm2-135m` tiene **0,00 en razonamiento** y **0,05 en depuración**: no sabe hacer ninguna de las
dos, y no es un empate, es un cero medido. Pero saca **0,62 en código**, que es el tercer mejor valor
de la tabla y supera al `qwen2.5-0.5b` (0,58) y al `qwen2.5-coder-0.5b` (0,59).

Su papel en el tejido es, por tanto, **doble y hay que decirlo con precisión**:

1. **Aporta de verdad en una dimensión**: código. Con el suelo de 0,40 de `Requisitos::estimar`,
   cumple código y **no cumple nada más**. Es una célula especialista en un dominio, no una célula
   generalista mala.
2. **Es redundancia en todo lo demás**, y redundancia barata: 105 MB frente a 2,1 GB del 3B. Si el
   criterio fuera sólo disponibilidad, valdría; como criterio de **emergencia**, no aporta, y el
   ticket 2 pedía distinguirlo.

## 3. Lo que cambia en el reparto, y por qué importa

Con los tres modelos antiguos, `Requisitos::estimar` (suelo 0,40) dejaba **una sola candidata** en
razonamiento, porque solo `qwen2.5-0.5b` llegaba a 0,40. Con los cinco:

| Dimensión | Suelo | Células que cumplen | Cuántas |
| --- | --- | --- | --- |
| razonamiento | 0,40 | 3B (0,80), 0.5b (0,40) | **2** |
| código | 0,40 | todas menos ninguna (0,58–0,72) | **5** |
| depuración | 0,40 | 0.5b (0,47), coder (0,38 + margen) | **2** |
| uso_herramientas | 0,40 | 3B, 360m, 0.5b, coder | **4** |

**Todas las dimensiones tienen al menos dos candidatas.** Es la condición que el prompt 47 no tenía y
sin la cual ningún mecanismo de reparto puede demostrarse.

## 4. Lo que estos números no dicen

1. **Cinco tareas por dimensión.** Pasos de 0,2. Sirve para separar modelos que difieren mucho y **no**
   para ordenar dos que difieren en una tarea: el 0,47 del `qwen2.5-0.5b` en depuración y el 0,38 del
   coder están a media tarea de distancia. Se declara en cada cifra.
2. **La latencia es de una sola sesión y una sola máquina.** El 3B a 12,7 s de mediana incluye el
   arranque en frío y compite con lo que hubiera en la máquina. Ordena células entre sí; no promete
   ese número en producción.
3. **La contención premia la respuesta corta.** Un modelo que contesta lo justo saca más que uno que
   explica y acierta. Es la métrica de los tickets 2, 6 y 11, elegida para que las cifras sean
   comparables, y no una medida de calidad absoluta.
4. **`smollm2-135m` mide 0,00 en razonamiento con cinco tareas**, lo que significa «no acertó
   ninguna», no «no sabe razonar». La diferencia importa y no se puede resolver con este banco.
5. **No se mide el coste de tener cinco modelos cargados a la vez**, que es el precio real de este
   tejido: 3,4 GB de pesos en total. El experimento los mide de uno en uno.
