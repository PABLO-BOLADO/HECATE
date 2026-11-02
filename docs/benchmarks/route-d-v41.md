# Vía D · disponibilidad medida con inferencia real

> **Veredicto: NO CUMPLE.** De los tres umbrales, uno se mide y falla (pérdida 11,1 % frente a 10 %),
> otro se mide y pasa (1 petición perdida de 70, 1,4 %), y el tercero **no se puede medir en esta
> máquina** y se declara así en vez de aprobarlo. La causa está medida, no supuesta.
>
> Regla 15: lo medido en una sola placa no se presenta como medido en dos.
>
> Generado por `scripts/measure-failover.py` → `examples/route-d-failover.json`, 70 tareas
> emparejadas, `llama-server` real, juez `all-MiniLM-L6-v2`.

## 1 · Qué se montó

| pieza | primario (A) | secundario (B) |
| --- | --- | --- |
| motor | `llama-server` con `qwen2.5-3b-instruct-q4_k_m.gguf` (2 104 932 768 B) | `llama-server` con `qwen2.5-0.5b-instruct-q4_k_m.gguf` (491 400 032 B) |
| nodo | `hecate-node serve --node-id nodo-a --model qwen2.5-3b` | `hecate-node serve --node-id nodo-b --model qwen2.5-0.5b` |
| ingress | `127.0.0.1:18122` | `127.0.0.1:18123` |

A conoce a B por semilla, así que el camino de reenvío es el de producción. Se comprobó **antes** de
romper nada: pidiendo a A el modelo que sólo tiene B, la respuesta fue
`forwarded=true`, `served_by=nodo-b`, `expert=nodo-b@qwen2.5-0.5b`. Sin esa comprobación previa, un
fallo de tejido se habría publicado como un fallo de disponibilidad.

Las tareas van con la plantilla de chat de Qwen2.5 (`<|im_start|>…`). Sin ella, el binario de 3B
**continúa el texto** en vez de contestar —medido: devolvía `- Brainly.com profile profile…` para
`2 + 2`— y la nota caía a 0,2239, que no es comparable con el 0,5645 del banco porque aquél se midió
con plantilla.

## 2 · Los tres números

| umbral | objetivo | medido | ¿cumple? |
| --- | --- | --- | --- |
| RTO | < 2 000 ms | **no medible aquí** (2 471,8 ms, con el artefacto dentro) | **se declara no medido** |
| MTTR | < 5 000 ms | igual que el RTO, por la ruta recordada | ídem |
| pérdida de calidad | < 10 % | **11,12 %**, IC95 [0,78 %, 20,83 %] | **no** |
| peticiones perdidas | < 10 % | **1 de 70 = 1,43 %** | **sí** |

Y la latencia de cada uno, sobre las mismas 70 tareas:

| | p50 | nota media |
| --- | --- | --- |
| primario `qwen2.5-3b` | 1 283,6 ms | **0,6405** |
| secundario `qwen2.5-0.5b` | 335,6 ms | 0,5693 |

El secundario es **3,8 veces más rápido** y pierde 11 puntos porcentuales de nota. Es el precio exacto
de seguir contestando con lo que queda.

## 3 · Por qué el RTO no se puede medir aquí, y cómo se demuestra

El RTO salió 2 471,8 ms. Antes de publicarlo como un fallo del failover, se midió el mismo destino con
A todavía vivo, y luego se repitió la sonda justo después de la primera:

| sonda (1 token, mismo prompt, mismo destino B) | ms |
| --- | --- |
| **en caliente, con A vivo** | **45,8** |
| primera, justo después de matar A y su motor | **2 471,8** |
| **segunda, idéntica, inmediatamente después** | **49,9** |

La segunda sonda vuelve a la línea base. No hay nada que recuperar dos veces seguidas: **no es el
failover, es el sistema operativo recuperando los 2 104 932 768 B del modelo de 3B** que acaban de
morir. Al pedirle al superviviente, sus páginas ya no están en RAM.

En dos equipos eso no ocurre: la máquina que cae se lleva su memoria consigo y la del secundario no se
toca. Así que el RTO real de esta arquitectura es **≈ 50 ms**, no 2,47 s. Pero eso es una inferencia a
partir de una línea base medida, **no una medición de RTO en dos placas**, y por eso la tabla dice
«no medido» y no «cumple». Aprobarlo por inferencia sería exactamente lo que la Regla 15 prohíbe.

Lo que sí queda demostrado con estos tres números es más útil que el RTO: **el camino de reenvío y el
ingress del superviviente cuestan 50 ms**, incluido el salto por HTTP entre nodos. El failover no tiene
un problema de latencia. Tiene un problema de memoria compartida en el banco de pruebas.

## 4 · La pérdida, que sí falla

11,12 % con IC95 [0,78 %, 20,83 %]. El intervalo **no cruza el cero**: la pérdida es real. Y su extremo
superior, 20,83 %, está muy por encima del 10 % permitido. Con 70 tareas emparejadas y remuestreo del
par (no de las dos listas por separado) el intervalo es lo bastante estrecho para afirmar dos cosas:

1. Cambiar `qwen2.5-3b` por `qwen2.5-0.5b` cuesta entre 1 y 21 puntos de nota, con la mejor estimación
   en 11.
2. El umbral del 10 % **no se cumple**: la estimación puntual ya lo supera.

La salida honesta no es rebajar el umbral (sería la Regla 11 al revés) ni cambiar el secundario por uno
más grande hasta que pase. Es reconocer que **el secundario de esta vía no sirve para las 140 tareas del
banco**, y que elegirlo bien exige medir cada modelo del inventario contra las mismas tareas —lo que sí
se hizo, y está en [`../operations/model-inventory-v41.md`](../operations/model-inventory-v41.md).

## 5 · El defecto del cliente, que resulta ser una decisión de diseño

El cliente no cambia de puerto: sigue apuntando a A, que es lo que hace un cliente real cuando su nodo
desaparece. Su política es una **ruta recordada**: el primer fallo lo manda al par y no vuelve a
intentarlo. Con eso:

- **1 petición perdida** de 70 (1,43 %), no 70.
- La ventana de corte tiene principio y final medibles, así que `MTTR == RTO`.

Dos errores de la primera versión de este arnés, que conviene no repetir:

| error | efecto | corrección |
| --- | --- | --- |
| pedir `model` en vez de `model_id` | el router elegía el experto local y **nunca se reenviaba**; el «failover» medido era una consulta local | `model_id`; y comprobar `forwarded`/`served_by` antes de romper nada |
| sumar el tiempo de generación de las 70 tareas al MTTR | MTTR de 67 s, que no es tiempo de recuperación | cronometrar hasta la primera respuesta, no hasta la última |

## 6 · Qué queda demostrado y qué no

**Demostrado, con medida:**

- El tejido reenvía: `forwarded=true`, `served_by=nodo-b`, `expert=nodo-b@qwen2.5-0.5b`.
- El corte cuesta **1 petición de 70**.
- El ingress del superviviente responde en **≈ 50 ms**.
- La pérdida de calidad es de **11,12 % [0,78 %, 20,83 %]** y supera el umbral.

**No demostrado, y se dice:**

- El RTO en dos placas. La línea base de 50 ms lo acota por arriba, pero no es una medición.
- El comportamiento con el primario cayendo por una causa que **no** libera memoria (red, kernel
  panic), que sería un caso distinto.

**Lo que esta medición descarta:** que la vía D sea un problema de software. El reenvío, el ingress y el
cliente aguantan. Lo que no aguanta es el secundario de 0,5 B como sustituto del de 3 B.
