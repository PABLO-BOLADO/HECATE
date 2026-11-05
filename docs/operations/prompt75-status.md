# Estado al cerrar el prompt 75 — lo que la ronda deja, y lo que el siguiente debe saber

> Ronda **75**. Release **`v4.1.0`**. Fecha: 2026-11-06.
> Este documento es el punto de partida del siguiente prompt: **no es un resumen de intenciones, es
> una lista de lo que hay en el árbol y de lo que falta con su cifra**.

## 1 · Los seis números de la ronda

| cifra | al abrir | **al cerrar** |
| --- | ---: | ---: |
| capacidad (ADR 0066) | 70,28 % | **73,16 %** |
| capacidad (umbrales `v4.0.3`) | 64,74 % | **67,63 %** |
| delta de sistema (R38 pide +2,00) | — | **+2,88** |
| tests de Rust | 1310 | **1361** (1 355 ejecutados, 6 ignorados) |
| tests de Python | 802 | **815** |
| documentos bajo `docs/` | 335 | **355** |
| ADR numerados | 73 | **74** |
| pasos de `verify.sh` | 36 | **42** |
| tickets de la ronda cerrados | 10 de 51 | **51 de 51** (45 `cerrado`, 6 `falsado`, **0** `propuesta_con_ADR`) |

## 2 · Lo que la ronda ha medido, y el veredicto de cada cosa

| pregunta | respuesta medida | dónde |
| --- | --- | --- |
| **¿La tesis se sostenía, o era el instrumento?** | **No era el instrumento.** Margen **−0,1605**, IC95 [−0,1993, −0,1251], 103 tareas de 140 peores | [`thesis-v75.md`](../benchmarks/thesis-v75.md) |
| **¿Cuántos nichos reales hay?** | **Dos de siete** (matemáticas +0,3587, razonamiento +0,2607). Holm sobre 7 comparaciones | [`profile-correction-v75.md`](../benchmarks/profile-correction-v75.md) |
| **¿Cuánto de la ganancia de nicho era del aparato?** | **+0,0054 real** frente a **+0,0002** con la etiqueta barajada (200 repeticiones) | [`negative-control-v75.json`](../../examples/negative-control-v75.json) |
| **¿El tejido está en la frontera de Pareto?** | **Sí**, 5 de 8 desplegables. Pero **con cobertura 0** | [`pareto-frontier-v75.md`](../benchmarks/pareto-frontier-v75.md) |
| **¿Especializar o hacer multipotencial?** | **Según la dimensión**: A gana 3, B gana 2, C empata 1 → especializar **2 de 7** categorías | [`specialized-or-multipotential.md`](../architecture/specialized-or-multipotential.md) |
| **¿Añadir células mejora la cobertura?** | **No.** `R(1) = 0,2786` → `R(3) = 0,2643`, y se aplana | [`fiabilidad-escalable-v75.md`](../benchmarks/fiabilidad-escalable-v75.md) |
| **¿Cuántos transportes de primera hay?** | **4 de 5** (0,800): móvil y bluetooth nuevos, falta `wifi.rs` | [`interfaces-v75.md`](../benchmarks/interfaces-v75.md) |
| **¿La velocidad mejoró?** | **No.** `ttft` 208,4 ms; las 3 palancas y 7 configuraciones quedaron en el ruido del **21,2 %** de la máquina | [`fase-4-closures-v75.md`](fase-4-closures-v75.md) |
| **¿El bandido gana?** | **No, con ninguna de cinco semillas.** Media 0,4696; la mejor (0,5154) pierde contra 0,5645 | [`fase-6-closures-v75.md`](fase-6-closures-v75.md) §3 |

## 3 · Lo que el árbol contiene ahora, por fase

Todas las actas están en `docs/operations/fase-*-v75.md` y todas declaran **horas estimadas contra
reales** (R55).

| fase | tickets | estado | acta |
| --- | --- | --- | --- |
| 0 · baseline, ADRs y cierre de pendientes | T1–T10 | **cerrado** (8 `cerrado`, 2 `falsado`) | [`fase-0-closures-v75.md`](fase-0-closures-v75.md) |
| 1 · corrección de perfiles (R53) | T11–T16 | **cerrado** | [`fase-1-closures-v75.md`](fase-1-closures-v75.md) |
| 2 · frontera de Pareto (R52) | T17–T21 | **cerrado** | [`fase-2-closures-v75.md`](fase-2-closures-v75.md) |
| 3 · `E1` y transportes | T22–T27 | **cerrado** | [`fase-3-closures-v75.md`](fase-3-closures-v75.md) |
| 4 · velocidad, `ttft` y cascada | T28–T33 | **cerrado** (1 `cerrado`, 5 `falsado`) | [`fase-4-closures-v75.md`](fase-4-closures-v75.md) |
| 5 · especializado vs multipotencial (R54) | T34–T41 | **cerrado** | [`fase-5-closures-v75.md`](fase-5-closures-v75.md) |
| 6 · validación | T42–T47 | **cerrado** | [`fase-6-closures-v75.md`](fase-6-closures-v75.md) |
| 7 · release | T48–T51 | **cerrado** | [`0076-release-v75.md`](../adr/0076-release-v75.md) |

**Horas:** 122 estimadas, **84,8 reales**, **−30,5 %**. El desvío está explicado por bloque; la causa
común es que tres bloques suponían que había que **inferir** y sólo había que **reasignar** sobre el
volcado de 840 respuestas que ya existía.

## 4 · Los tres errores de esta ronda, publicados

Se listan porque son lo único que un lector nuevo puede usar para no repetirlos.

1. **Una estimación de capacidad con un factor de error de 200.** El análisis de mitad de ronda
   valoró el transporte Bluetooth en **+0,0070 puntos** y aportó **+1,40**: se confundió una fracción
   con puntos y se contó un quinto del ítem cuando el salto fue de dos quintos. Con la cifra buena, la
   decisión de release habría sido `v4.1.0` desde el principio
   ([`capacity-delta-v75.md`](capacity-delta-v75.md) §4).
2. **Un motivo de bloqueo que era falso.** El bloque 3 declaró el transporte Bluetooth
   `propuesta_con_ADR` «porque sin adaptador sería un stub», cuando el transporte móvil se había
   implementado en la misma ronda **sin módem**. Dos varas para la misma situación
   ([`0075-remaining-tickets-v75.md`](../adr/0075-remaining-tickets-v75.md) §10).
3. **Un veredicto que copiaba un recuento sin corregir.** El instrumento decía «3 de 7 categorías con
   nicho» porque leía `categorias_con_nicho` en vez de calcular Holm. Ahora lo calcula
   (`nicho_tras_holm`) y publica la tabla en el artefacto.

## 5 · Lo que bloquea al siguiente prompt, con nombre y cifra

Nada de esto es un ticket abierto: son **hechos medidos** que acotan lo que se puede pedir.

| bloqueo | cifra | qué lo desbloquearía |
| --- | ---: | --- |
| **El organismo no resuelve** | **0 de 140** tareas por encima de 0,70 | un pool con un modelo que resuelva más, o un banco distinto. Las 3 condiciones están en `thesis-v75.md` §5 |
| **La cobertura no escala con `N`** | `R(1)` 0,2786 → `R(3)` 0,2643 | ídem: es el mismo cuello, medido por otro instrumento |
| **`ttft` no baja de 208,4 ms** | margen hasta 150: 58,4 ms | el margen está en el **prefill del motor**, no en el envoltorio (40,5 ms). Ninguna bandera del rig lo mueve |
| **La cascada a 20,5 tokens no se alcanzó** | umbral ya renegociado a **25,0** (ADR 0066) | no se desbloquea: no existe fracción que lo dé |
| **Falta el quinto transporte** | `interfaces_de_primera` 0,800 → 1,000 | `wifi.rs`: **no requiere hardware**, es el único que queda por escribir |
| **Hardware al 0 %** | 0 de 3 nodos | compra (ADR 0061 B). Es **bloqueo permanente** desde esta revisión, no espera |
| **Backlog** | **4 de 15** abiertos con dueño | R25. Queda holgura para 11 tickets nuevos |

## 6 · Lo que el siguiente prompt **no** debe repetir

- **No re-medir la tesis para que salga mejor.** Está falsada en −0,1605 con el instrumento bueno y
  el control negativo en +0,0002. La R14 lo prohíbe y esta ronda ya gastó 4,5 h en comprobarlo.
- **No pedir `ttft < 150 ms` sin cambiar el motor.** Siete configuraciones medidas lo sitúan todas
  dentro del 21,2 % de ruido de la máquina.
- **No pedir `R(3) ≥ 0,90`.** El umbral de resolución es 0,70 y la mejor célula resuelve el 27,9 %.
  El número estaba fuera de alcance antes de medir.
- **No estimar capacidad a ojo.** El error de 200× de §4.1 salió de una regla de tres escrita a mano;
  la cifra la produce `compute-capacity.py` o no es una cifra.

## 7 · Cómo se comprueba todo esto

```bash
bash scripts/count-tests.sh                      # examples/metrics.json
python scripts/build-corpus-split.py             # split del NCM
python scripts/sync_metrics.py                   # propaga las cifras
python scripts/check_metrics.py                  # comprueba que no hay deriva
python scripts/measure-pareto-v75.py             # los dos artefactos de Pareto y A/B/C (~3 min)
pwsh -File scripts/test-multitransporte.ps1      # 61 tests de transporte en una pasada
bash scripts/verify.sh                           # 42 pasos, aborta al primero que falle
```

`verify.sh` **42/42** es la única puerta. No hay CI en la nube y no se acepta (R2).
