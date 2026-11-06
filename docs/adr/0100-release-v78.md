# ADR 0100 · Release `v4.2.0`: el instrumento, la fórmula y el efecto

- **Estado:** aceptado, **vinculante**
- **Fecha:** 2026-11-06
- **Cumple:** R11 (el porcentaje se recalcula con evidencia) · R27 (lo que se abandona se documenta) · **R38**

## 1 · La decisión

**Se emite `v4.2.0`.** La capacidad de la ronda cae de 75,52 % a **74,52 % (−1,00)**, y aun así **R38
se cumple**, porque R38 no mide la ronda: mide el **release**, y con los mismos umbrales.

| medición | valor |
| --- | ---: |
| capacidad de `v4.1.0` (línea base, umbrales de entonces) | **64,74 %** |
| sistema de hoy, **con los mismos umbrales** | **67,62 %** |
| **delta de sistema** | **+2,88** |
| mínimo que exige R38 | +2,00 |
| **¿cumple?** | **SÍ** |

**El +6,90 de delta de definición no cuenta** y se publica aparte: es la renegociación de umbrales del
ADR 0066, que ya se declaró no-computable. Lo que cuenta es el **+2,88 con la vara de `v4.1.0`**, y ese
número **absorbe ya el −0,89 de R67**.

### 1.1 · Por qué la primera decisión fue `v4.1.3` y se corrigió

El baseline de la ronda predijo `v4.1.3` mirando **la variación ronda a ronda** (−1,00). Esa lectura es
correcta y **no es la que R38 manda**. R38 se comprueba con `check-capacity-delta.py`, que mide contra
el **último release publicado** y con **los mismos umbrales**; ejecutado, imprime:

```json
{"linea_base": 64.74, "capacidad_con_umbrales_base": 67.62,
 "delta_sistema": 2.88, "minimo": 2.0, "cumple": true}
```

**Publicar `v4.1.3` cuando la puerta dice `cumple: true` sería subestimar el resultado tan
injustamente como sobreestimarlo.** Se corrige la versión, no el gate. *Se arregla el dato, no la
comprobación* — y aquí el dato correcto es el del gate.

**Las dos cifras se publican juntas** porque las dos son ciertas y miden cosas distintas: **la ronda
baja 1,00 punto y el ciclo del release sube 2,88**.

## 2 · La caída de la ronda se parte, y las dos partes se publican

| componente | valor | naturaleza |
| --- | ---: | --- |
| **delta de definición** (R67) | **−0,89** | decidido por ADR antes de medir |
| **delta de sistema** (`ttft`) | **−0,11** | **no atribuible**: 16,15 ms contra un instrumento que resuelve 30,4 ms |
| **total de la ronda** | **−1,00** | |

**Aplicar R67 baja la cifra porque es correcto que la baje.** El banco compuesto entra en la fórmula
con peso 0,04, se pondera por la fracción de bancos que confirman —**1 de 2**— y su valor es
**0,0574**. Aporta **0,0023 puntos de 0,04 posibles**.

Si el reparto nuevo hubiera **subido** la cifra, habría que sospechar del reparto. Lo que ha hecho la
ronda es **medir mejor**, y medir mejor a veces baja el número de la ronda sin bajar el del sistema.

## 3 · Lo que entra, con su artefacto

| qué | artefacto | cifra |
| --- | --- | --- |
| R67 aplicada: el banco compuesto en la fórmula | `compute-capacity.py` | peso 0,04, suma 1,0000 |
| cinco comprobaciones nuevas (R67–R71) | pasos **54–58** de `verify.sh` | 58 pasos |
| las cuatro formulaciones de composición | `composition-ab-v78.json` | **ninguna gana** |
| banco de formato homogéneo | `collective-intelligence-v78-hom.json` | hipótesis del registro **falsada** |
| fiabilidad a fallo **medida** | `failover-cells-v78.json` | **27 tareas** dependen de una célula |
| veinte especialistas candidatos | `specialist-marginal-v78.json` | **ninguno entra** |
| el techo del instrumento de latencia | ADR 0097 | **30,4 ms** |
| el paper con la fragilidad dentro | `paper/hecate-v4.2.0-draft.md` | 8 secciones, **18 referencias** |

## 4 · Los tres resultados que un lector tiene que llevarse

1. **El instrumento de latencia no tenía resolución y ahora se sabe cuánta le falta.** Rango
   **13,45 %** entre diez corridas idénticas → **Δ mínima detectable 30,4 ms**. Con eso, **ninguna
   palanca de velocidad es certificable** en esta máquina, y la ronda no promete ninguna. **Y la otra
   mitad, que es la importante:** las diez corridas superan el umbral de 210 ms (mínimo **211,1**),
   así que el incumplimiento es **real y consistente**. La ronda 77 dijo «está dentro del ruido»: era
   cierto comparando con la ronda anterior y **falso** comparando con el umbral.
2. **El efecto no se reproduce, por tercera vez y ahora se sabe por qué.** P2 sube el efecto en el
   banco ampliado (**11 de 76**, `p = 0,00049`) y da **cero** en el independiente (**0 de 68**,
   `p = 1,0`). Sobre las mismas 61 tareas, P2 es **peor**: 0,4590 → 0,4061 y 7 → 6 resueltas. **La
   mejora era el banco creciendo, no la fórmula componiendo mejor.**
3. **No se añade ningún especialista, y hay un punto único de fallo.** Veinte sustituciones, **las
   veinte empeoran**. Y retirar `qwen2.5-3b` hunde la cobertura del **30,00 % al 10,71 %**: **27 tareas
   de 140 dependen solo de él**. El tejido depende de **una sola célula** para especializar y para
   cubrir.

## 5 · Lo que se falsa, y queda escrito

| hipótesis | cifra | dónde |
| --- | --- | --- |
| elegir la célula por **confianza declarada** enruta mejor | **2 de 76** frente a 11 por perfil | `composicion-por-paso-v78.md` §5 |
| el fallo de la composición era de **formato** | homogéneo 0,4238 frente a mixto 0,4284 | `composicion-por-paso-v78.md` §6 |
| hay una **palanca de velocidad** certificable | ninguna: el piso (30,4 ms) supera su efecto | ADR 0097 |
| añadir un especialista mejora el tejido | **0 de 20** cumple las tres condiciones | ADR 0099 |
| componer por paso gana a concatenar | **−0,0529** sobre las mismas tareas | `composition-ab-v78.json` |

## 6 · Lo que este ADR prohíbe

- **Prohibido subir el peso de `tareas_compuestas_resueltas` para compensar la bajada.** Está en el
  ADR 0092 §5 y sigue vigente.
- **Prohibido bajar el umbral de `ttft` a 210 o menos para recuperar el ítem.** La diferencia es real;
  lo que falta es resolución, no benevolencia.
- **Prohibido publicar el 11 de 76 de P2 sin el 6 de 61 pareado.** Es el error que este release
  documenta para que no se repita.
- **Prohibido re-medir el banco de la ronda 77 para ver si «ahora sale».** R58 lo prohíbe desde la
  ronda 76.
- **Prohibido publicar solo una de las dos lecturas de R38.** La de la ronda (−1,00) y la del ciclo
  (+2,88) son ciertas a la vez; quedarse con la que conviene es el fraude que R11 persigue.
- **Prohibido llamar a esto un fracaso.** Cinco reglas nuevas, un instrumento con resolución
  declarada, la fiabilidad a fallo medida y el banco compuesto dentro de la fórmula son mejoras del
  **instrumento**, que es lo que R67 vino a arreglar.

## 7 · Lo que queda abierto, y con qué condición

| abierto | condición de desbloqueo |
| --- | --- |
| un banco independiente donde el efecto aparezca | construir **otro** banco con otras tareas y **p < 0,05** en él |
| un control barajado que no empate en validación | que la señal supere al azar en el banco donde se comprueba |
| un especialista nuevo | **un modelo que no está en la máquina** (hardware) |
| una palanca de velocidad certificable | un instrumento con piso < 5 % o una palanca > 30,4 ms |
| el hardware (4 tickets) | una placa ARM64 o una segunda máquina física |

**Ninguno se simula.** Los cuatro de hardware siguen `bloqueado_decisión` bajo el ADR 0061.

## Verificación

`bash scripts/verify.sh` — **58 de 58**. Y el tag no se pone sin volver a pasarla sobre el commit
exacto.
