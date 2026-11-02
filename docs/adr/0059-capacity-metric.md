# ADR 0059 · La métrica mide capacidad, no plan

- **Fecha:** 2026-11-02
- **Estado:** Aceptado
- **Sustituye a:** `compute-progress.py` como medida del proyecto (no lo borra: lo retira de la cabecera)
- **Relacionado:** [0040](0040-non-negotiable-rules.md) (regla 11), [0055](0055-no-orphan-tickets.md), [0058](0058-release-v402.md)

## Contexto

Cinco releases seguidos con la cifra de progreso bajando o quieta:
**37,56 → 37,06 → 36,56 → 36,56 → 36,56**. El diagnóstico del prompt 72 proponía que la causa era que
la métrica medía «cuánto del plan v4 está hecho». Se comprobó con aritmética y es exacto, pero el
mecanismo concreto era más simple de lo que el enunciado suponía.

`compute-progress.py` hace **media sin ponderar dentro de cada fase** y pondera por fase:

```python
medio = sum(valores) / len(valores)
contribucion = medio * peso
```

La fase «software» pesa **0,5** y tiene **5 ítems**, así que cada ítem aporta **0,1 puntos** del total.
El ítem `routing` pasó de 15 a 5:

$$10 \times 0{,}1 = 1{,}00$$

y el total pasó de 37,56 a 36,56: **exactamente 1,00**. Toda la bajada de cinco releases es un solo
ítem moviéndose tres veces.

Y lo que ese ítem decía —`routing (línea cerrada por ADR 0043)` con valor 5— no es «el routing está al
5 %». Es «la línea de investigación se cerró». Un sistema que descubre que su mejor política es la
constante, y la usa, está **completo** en ese ítem: lo que queda a cero es una pregunta de
investigación, no una capacidad.

**Investigar restaba.** Ese es el defecto.

## Decisión

**1 · Se sustituye la medida.** `scripts/compute-capacity.py` calcula:

$$\text{capacidad} = \sum_i \text{peso}_i \times \text{estado}_i \qquad \text{estado}_i \in [0,1]$$

con cinco dimensiones (cobertura 0,30 · robustez 0,25 · disponibilidad 0,25 · eficiencia 0,10 ·
diagnóstico 0,10) y once ítems.

**2 · Una falsación no resta.** Lo que se aprende se mide en `Diagnóstico`, con **peso positivo**:
diez falsaciones documentadas con su ADR valen 0,05 **a favor**. Es la corrección directa del defecto.

**3 · Solo entra lo que tiene un comando detrás.** Un ítem cuyo estado no salga de un fichero con
`generado_por` no entra. La métrica anterior tenía 4,42 puntos de opinión en el titular; ésta tiene
cero.

**4 · El cálculo viejo no se borra.** `compute-progress.py` sigue funcionando con su línea
`PORCENTAJE: 36.56` porque `progress-inputs.json` documenta lo que se medía antes y romper la cadena
costaría más de lo que aporta. Pero **deja de ser la cifra del proyecto**: la cabecera de
`real-progress.md` declara `CAPACIDAD: 62.57`.

**5 · El paso 26 obliga a que el documento diga la verdad.** Ejecuta el cálculo y falla si
`real-progress.md` se separa más de 1 punto. Tolerancia 1 y no 2 porque la métrica nueva **no lleva
ítems de juicio**: no hay estimación que justifique holgura.

## Lo que se midió al implementarlo

**La cifra es 62,57 %**, no un número elegido: sale de los ficheros de medición que ya existían
(`policies-ab-v39.json`, `emergence-rescored.json`, `route-d-failover.json`, `stability-v41.json`, el
auditor de tickets y el árbol de `mesh-worker-net`).

**Un falso positivo, encontrado y corregido.** La primera versión detectaba interfaces buscando la
palabra `bluetooth` con un regex. Casaba con un comentario de `transport.rs` que dice «**No
implementado**: sólo declarado», y contaba como presente una interfaz que no existe. Valía **3 puntos**
de capacidad regalados. Ahora se exige `impl TransportStream for` en un fichero por interfaz, y el caso
está fijado con un test que construye un árbol falso con ese comentario.

Es la misma clase de defecto que este ADR denuncia, cometido por mí mientras escribía la corrección.
Queda anotado porque es la prueba de que la tentación está en el instrumento, no en el que lo usa.

## Los cuatro controles negativos

Una métrica de capacidad que no baja al romperse es un adorno. Los cuatro están en
`tests/python/test_capacity.py`:

| qué se rompe | cuánto baja |
| --- | ---: |
| un test en rojo | **−10,00** (62,57 → 52,57) |
| un ticket huérfano | −0,03 |
| pérdida de peticiones al 50 % | **−4,86** |
| el documento se desfasa 27 puntos | el paso 26 falla (probado: 90,00 contra 62,57) |

El cuarto se prueba además con `scripts/check-capacity-gate.py`, que rompe el documento, comprueba que
la puerta lo detecta y lo restaura.

## Por qué los pesos no están elegidos para el resultado

La tabla de sensibilidad, con los mismos estados y cinco repartos distintos:

| reparto | capacidad |
| --- | ---: |
| **declarado** (0,30 / 0,25 / 0,25 / 0,10 / 0,10) | **62,57 %** |
| igual a las cinco (0,20) | 67,83 % |
| centrado en disponibilidad (0,50) | 55,83 % |
| centrado en cobertura (0,50) | 57,52 % |
| centrado en robustez (0,50) | 76,89 % |

Horquilla: **21,06 puntos**. El reparto declarado no es ni el que más sube ni el que más baja: está en
el medio. Quien sostenga que los pesos están sesgados tiene que decir en qué dirección, y la tabla
responde antes de que lo pregunte.

## Consecuencias

- **Las dos cifras no se comparan.** 36,56 era «fracción del plan cumplido» con techo 65; 62,57 es
  «capacidad demostrada» con techo 100. La primera no podía subir porque las cuatro vías se falsaron;
  la segunda puede bajar y lo demuestra.
- **El ítem `nodos_fisicos` se actualizará solo** cuando exista un `uname -a` real en
  `docs/operations/jetson-formateado.md`: el cálculo lee el documento. Medir el hecho, no la promesa.
- **Añadir un ítem obliga a tres cosas**: su peso, su fuente y su control negativo. Un ítem sin las
  tres no entra.
- **La dimensión `Diagnóstico` está saturada hoy** (1,00 en sus dos ítems, 10 puntos). Solo puede bajar,
  si aparece un huérfano o una falsación sin artefacto. Son guardas, no diales, y su valor es que
  existen y están probadas a la inversa.
