# Prompt 69 · Fase 2 — los cierres de las mediciones pendientes

> Tickets 12 a 17. La promesa: **ejecutar lo que ya existe y no se ha medido**, sin implementar nada
> nuevo. Es la fase donde el prompt pedía «sin excusas» para la señal oculta, y se hizo.

## La tabla

| ticket | qué pedía | acción | resultado | estado |
| --- | --- | --- | --- | --- |
| **T12** | publicar `metrica_29` | barrida de 50 puntos re-ejecutada y documento propio | frontera **monótona**; mínimo 21,5 tokens con score 0,6009; objetivo 14,8 | **cerrado** ([`metrica-29-final.md`](../benchmarks/metrica-29-final.md)) |
| **T13** | la señal oculta del prefill, sin excusas | instrumento nuevo + 140 pasadas de `Qwen2.5-0.5B` en f32 | **AUC 0,7563**, IC95 [0,6605, 0,8449], umbral 0,80 | **falsado** (ADR 0047) |
| **T14** | Thompson completa | cubierto en T9 con la fila de bandido | ver [`thompson-vs-odar.md`](../benchmarks/thompson-vs-odar.md) | **cerrado** (en T9) |
| **T15** | `Splitwise` con dos procesos mock | `test-swarm.ps1` (arreglado en el prompt 68) + medida de overhead | **+0,5 ms p50 / +19,9 ms p95**, 11 comprobaciones, 0 fallos | **cerrado parcial** (Regla 22) |
| **T16** | failover con dos procesos | ya estaba cubierto por dos tests que **matan un nodo** | `pipeline.rs::matar_el_nodo_del_medio_*` | **cerrado** |
| **T17** | consolidar | este documento | | **cerrado** |

## T13: la medición que el proyecto llevaba tres prompts aplazando

El prompt lo pedía así: «extraer hidden states de `qwen2.5-0.5b`, entrenar clasificador, medir AUC. Si
AUC > 0,80: activar. Si AUC < 0,80: ADR que cierra la vía A. Sin excusas.»

Se hizo, y el resultado tiene tres partes que conviene no mezclar:

1. **Hay señal.** 0,7563 supera el azar (0,5), el control permutado (0,4813), la longitud del enunciado
   (0,6351) y la perplejidad de la NCM (0,4991). El modelo pequeño entiende algo del enunciado antes de
   generar, y ese algo se puede leer de su última capa.
2. **No llega al umbral.** 0,7563 < 0,80, y el intervalo [0,6605, 0,8449] **cruza** el umbral: con 140
   tareas este experimento no distingue 0,757 de 0,80.
3. **No se prueba más.** Capas intermedias, *mean pooling* y cabezas de atención quedan sin probar, y se
   declara. Probar variantes hasta que una pase de 0,80 no es validar: es elegir el resultado.

Por eso la vía A no se reabre y la señal no se activa, pero la puerta que se cierra es **esta señal a
este tamaño**, no «la vía A para siempre». La reapertura tiene dos cláusulas y ninguna exige un
milagro: una señal con AUC > 0,80 **e IC entero por encima**, o un banco de ≥ 500 tareas que permita
decidir.

## T15: lo que se mide y lo que no

La vía B con dos procesos **mock** mide el tejido, no la inferencia. Lo publicado es exactamente eso:

| escenario | p50 | p95 |
| --- | ---: | ---: |
| un nodo | 2859,1 ms | 12 296,4 ms |
| dos nodos con reenvío | +0,5 ms | +19,9 ms |

La Regla 22 impide llamar a esto «vía B medida», y el documento no lo llama así. Lo que sí prueba, y no
es poco, es que **el nodo que recibe la petición no es el que la atiende**, con `served_by = nodo-b` y
el experto remoto en la respuesta. Eso es la propiedad que hace que el clúster sea un clúster.

## Lo que la fase deja

- **Una falsación con instrumento reproducible** (`scripts/measure-hidden-signal.py` + su registro), que
  es el único intento de vía A que quedaba y ya no queda.
- **Una cifra publicada que llevaba un prompt sin documento propio** (`metrica_29`).
- **Un failover que ya estaba probado** y nadie lo había contado: dos tests que matan un nodo de verdad.
