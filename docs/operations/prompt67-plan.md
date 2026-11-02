# Prompt 67 · T6 — Plan y estimación: qué cabe en una sesión

> El prompt 67 pide 31 tickets. La historia del proyecto dice que una sesión hace entre 3 y 10. Este
> documento existe para que nadie confunda «31 pedidos» con «31 hechos», y para decir **qué cinco
> mueven la barra**, que es lo que decide el release.

## 1 · La cuenta honesta

| fase | tickets | qué produce | ¿se puede hacer hoy? |
| --- | :-: | --- | --- |
| **0 · aceptar y pivotar** | 6 | ADR 0043, estrategia, índice, métrica, plan | **sí**: es documentación y cálculo |
| **1 · vía A** | 7 | abaratar la cascada | **sí**: datos existentes, sin hardware |
| **2 · vía B** | 6 | paralelismo con dos nodos | **no sin dos procesos o dos máquinas** |
| **3 · vía C** | 6 | hardware ejecutado | **no sin placas** |
| **4 · papers nuevos** | 3 | aplicar KV / heterogéneo / speculative | **no**: los tres están bloqueados por hardware |
| **5 · validación y release** | 3 | A/B, veredicto, tag | **sí** |

## 2 · Estimación por ticket, con el bloqueo declarado

| ticket | horas | coste de medición | bloqueo |
| --- | ---: | --- | --- |
| T1 baseline | 1 | `verify.sh` (15 min) | — |
| T2 ADR 0043 + guard | 2 | `cargo test` | — |
| T3 estrategia | 2 | ninguna | — |
| T4 índice de papers | 2 | `git grep` | — |
| T5 métrica extendida | 3 | 1 ejecución | — |
| T6 plan | 1 | ninguna | — |
| **T7 cascada perezosa** | **4** | **barrido de 50 puntos** | — |
| T8 cache de verificaciones | 4 | 1 ejecución | mide «parecido», no «acierto» |
| T9 batching | 3 | 1 ejecución | **no baja tokens**: no sirve a la vía A |
| T10 muestreo | 3 | 1 ejecución | rompe la cobertura conformal |
| T11 early exit isotónico | 3 | 1 ejecución | la isotónica es monótona: **no cambia el conjunto** |
| T12 EASD | 8 | A/B | no baja tokens, baja latencia |
| T13 vía A completa | 2 | el barrido | — |
| T14 Docker lab | 4 | `docker-compose` | **Docker no instalado** |
| T15–T18 vía B | 20 | dos nodos | **sin dos nodos** |
| T19 coste-beneficio | 2 | ninguna | depende de T18 |
| T20–T25 vía C | 24 | placa física | **sin placas** |
| T26–T28 papers | 24 | A/B | dependen de T20–T25 |
| T29 A/B de todo | 3 | 1 ejecución | sólo con lo activado |
| T30 veredicto | 2 | ninguna | — |
| T31 release | 3 | `verify.sh` | — |

**Total pedido: ~120 horas.** Una sesión de este agente hace entre 6 y 10 tickets pequeños con una
verificación completa de 15 minutos entre medias. Los 31 no caben, y decirlo es el ticket.

## 3 · Los cinco de mayor ROI

Elegidos por «cuánto mueven la decisión del release por hora invertida», no por interés:

| # | ticket | por qué |
| :-: | --- | --- |
| 1 | **T2 · ADR 0043** | cierra seis releases de trabajo sin salida; sin él, cualquier sesión futura puede reabrir el routing |
| 2 | **T7 · cascada perezosa** | es la **única** palanca de la vía A que puede cambiar el release, y se mide en una ejecución |
| 3 | **T13 · vía A completa** | convierte T7 en un veredicto con cifra: 21,5 contra 14,8 |
| 4 | **T20 ruta 1 · cross-compile ARM64** | 20 minutos, y decide si la vía C es alcanzable alguna vez |
| 5 | **T30/T31 · veredicto y release** | sin esto no hay ni `v4.0.0` ni `v3.9.0`, sólo trabajo sin publicar |

## 4 · Lo que este plan NO hace

- **No promete los 31.** Promete los cinco, y el veredicto.
- **No simula la vía B ni la C.** La Regla 15 lo prohíbe: `mesh-net-emulator` es herramienta de
  laboratorio, no hardware, y contarla como resultado sería el fallo que el prompt 62 costó caro.
- **No re-mide lo falsado.** La Regla 14 lo prohíbe y el ADR 0043 lo hace cumplir con un test.

## 5 · El patrón que este plan intenta romper

Tres prompts seguidos pidiendo más tickets de los que caben, y el número de cerrados bajando en
proporción: P64 hizo 2/32, P65 8/16, P66 10/10. **El único que se cerró entero fue el que pedía diez.**
Este pide 31; el plan dice cuáles cinco, para que el resultado se pueda juzgar por lo que importa en
vez de por el recuento.
