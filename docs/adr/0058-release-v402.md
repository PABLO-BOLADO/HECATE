# ADR 0058 · Se emite `v4.0.2`: la vía D se mide, falla un umbral y la puerta tenía un contador mal

- **Fecha:** 2026-11-02
- **Estado:** Aceptado
- **Sustituye a:** nada
- **Relacionado:** [0057](0057-route-d.md), [0056](0056-release-v401.md), [0055](0055-no-orphan-tickets.md)

## Contexto

El prompt 71 abría **una** ruta nueva (D: disponibilidad real) con tres umbrales —`RTO < 2 s`,
`MTTR < 5 s`, `pérdida < 10 %`— y fijaba el release en `v4.1.0` si la vía cumplía, o `v4.0.2` si sólo
avanzaba la parte que el software puede mover.

Se midió. Y al pasar la puerta, la puerta acusó a sí misma: `se anunciaron 17 pasos y se ejecutaron 20`.

## Decisión

**1 · Se emite `v4.0.2`.** La vía D **no cumple** los tres umbrales, así que no hay `v4.1.0`. Lo que se
publica es la medición, no el deseo.

**2 · La vía D queda documentada como medida y no cumplida**, con la causa probada. No se cierra como
«bloqueada» ni se simula: `docs/benchmarks/route-d-v41.md`.

**3 · Se corrige el contador de la puerta y se publica el defecto.** No es cosmético: la puerta
anunciaba un número falso en los tres modos parciales, que es exactamente lo que la Regla 2 prohíbe.

## Lo que se midió de la vía D

| umbral | objetivo | medido | veredicto |
| --- | --- | --- | --- |
| RTO | < 2 000 ms | no medible en una sola máquina | **declarado no medido** |
| MTTR | < 5 000 ms | ídem, por la ruta recordada | ídem |
| pérdida | < 10 % | **11,12 %**, IC95 [0,78 %, 20,83 %] | **no cumple** |
| peticiones perdidas | < 10 % | **1,43 %** (1 de 70) | cumple |

El RTO de 2 471,8 ms **no es failover**. Tres sondas idénticas al mismo destino lo demuestran:

| sonda (1 token, mismo prompt, mismo nodo) | ms |
| --- | ---: |
| en caliente, con el primario vivo | **45,8** |
| primera, justo después de matar el primario y su motor | **2 471,8** |
| segunda, idéntica, inmediatamente después | **49,9** |

La segunda vuelve a la línea base. Lo que cuesta 2,4 s es el sistema operativo recuperando los
2 104 932 768 B del modelo muerto, no la recuperación del servicio. En dos equipos eso no ocurre. Se
podría haber publicado «RTO ≈ 50 ms» por inferencia; **no se hace**, porque la Regla 15 prohíbe
presentar como medido lo que no se ha medido en dos placas.

## El defecto de la puerta

`scripts/verify.sh` declaraba `STEP_TOTAL` 17, 15 y 9 para los modos parciales. El recuento real es
**20, 18 y 13**: siete pasos viven bajo `SKIP_PYTHON`, cinco bajo `SKIP_RUST` y trece no dependen de
ninguno. Los tres números estaban **tres unidades por debajo**, por los mismos tres pasos que en su día
se añadieron sin renumerar los modos parciales.

Nadie lo había visto porque el defecto **sólo aparece en los modos parciales**: la puerta completa
anunciaba 25 y ejecutaba 25. El guardián del final hizo su trabajo —falló en rojo en vez de publicar
una cifra inventada— y el arreglo fue corregir el número, no el guardián.

Los totales corregidos, con la fuente:

| modo | pasos | comprobación |
| --- | ---: | --- |
| completo | 25 | 5 Rust + 7 Python + 13 libres |
| `SKIP_RUST=1` | **20** | medido: 20 secciones ejecutadas, todas en verde |
| `SKIP_PYTHON=1` | **18** | 25 − 7, contado sobre los guardianes del propio fichero |
| ambos | **13** | 25 − 5 − 7 |

`SKIP_RUST=1` está **medido** (el registro de la puerta muestra veinte secciones ejecutadas y el
veredicto en rojo sólo por el contador). Los otros dos están **contados**, no medidos, y se declaran
así.

## Por qué no `v4.1.0`

La Regla 35 dice que el release premia el avance sustancial, no el volumen. Aquí el avance es real y es
grande —el failover deja de ser una suposición y pasa a ser una cifra, con su causa— pero **ningún
umbral cambió de estado**: la pérdida sigue por encima del 10 %, que es lo que la vía D existía para
bajar. Un cambio de número menor es lo que corresponde.

## Lo que este release NO cierra

- La pérdida del 11,12 % con un secundario de 0,5 B. El inventario de modelos no tiene candidato mejor
  sin medir su nota contra las 140 tareas, y eso **no se ha hecho**.
- El RTO en dos placas.
- La eficiencia de la cascada (Fase 2 del prompt 71: 21,5 → 15 tokens sin bajar de 0,599), que sigue
  abierta con dueño y fecha en el backlog.

## Consecuencias

- `RTO` queda definido como «hasta la primera respuesta del par», con sonda de un token, y separado de
  la latencia de generación. Antes se confundían.
- Cualquier medición futura de este arnés debe declarar si el primario murió **con** o **sin** liberar
  memoria, porque cambia el número en un factor de 50.
- Los tres totales parciales de `verify.sh` quedan ligados al recuento de guardianes; añadir un paso
  obliga a mover los cuatro números.
