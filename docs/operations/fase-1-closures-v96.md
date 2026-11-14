# Fase 1 · H1 · el margen, con su unidad (T9–T16)

> Ronda 96. Ocho tickets, **0 generaciones**. **P1 contrastada: cumplida.**

## 1 · Lo que esta fase cierra

H1 decía que el margen publicado del «ítem del minor» estaba en **estado** y no en **puntos**. Esta
fase lo ejecuta, lo publica con las dos unidades en campos separados, y lo convierte en una regla
con su rojo demostrado.

**El número, ejecutado:** `margen_puntos = (0,016393 − 0,004098) × 0,04 × 100 =` **0,04918**, frente
a los **3,9836** publicados. **Sobrevaloración: 81,0×.**

## 2 · T9 · La rampa, ejecutada desde el artefacto

```bash
.venv/Scripts/python.exe scripts/rampa-compuestas-v94.py
```

```text
  base semantica   : 0.016393  (1 de 61)
  valor hoy (1/4)  : 0.004098
  condicion        : 0.004098 -> 0.016393 con 4 de 4
  techo en puntos  : 0.0656

   k  factor      valor   puntos
   1    0.25   0.004098   0.0164
   2    0.50   0.008197   0.0328
   3    0.75   0.012295   0.0492
   4    1.00   0.016393   0.0656
```

| magnitud | valor |
| --- | ---: |
| `margen_puntos` | **0,04918** |
| `techo_puntos` (fila de 4 de 4) | **0,0656** |
| aporte hoy (fila de 1 de 4) | **0,016392** |
| ¿puede pagar un minor (+2,00)? | **no**, ni siendo perfecto |

**El script no se tocó y el artefacto no cambió:** la rampa ya existía desde la ronda 94 y mide lo
mismo. Lo que faltaba era **citarla con la unidad correcta**, no volver a medirla (R138).

## 3 · T10 y T16 · Los 25 ítems, con dos columnas de unidad

**`examples/margenes-v96.json`**, generado por **`scripts/margenes-v96.py`**, con
`item | peso | estado | margen_estado | techo_estado | margen_puntos | techo_puntos` por fila.

**De dónde sale `techo_estado`:** `1,0` en los ítems sin rampa; y en los que la tienen, **el valor de
la fila de 4 de 4 de su rampa**, leído del artefacto. No se escribe a mano.

| ítem | peso | estado | margen_puntos | techo_puntos | disponible |
| --- | ---: | ---: | ---: | ---: | :---: |
| `nodos_fisicos` | 0,05 | 0,3333 | **3,3333** | 5,0000 | sí (360 USD) |
| `capacidad_solo_tejido` | 0,06 | 0,5000 | **3,0000** | 6,0000 | sí (17 de 22) |
| `calidad_del_banco` | 0,04 | 0,5082 | 1,9672 | 4,0000 | **no** (R136) |
| `robustez_en_dificil` | 0,04 | 0,5255 | 1,8980 | 4,0000 | **no** |
| `tokens_por_tarea` | 0,03 | 0,3803 | 1,8590 | 3,0000 | **no** (R136) |
| `calibracion` | 0,04 | 0,6701 | 1,3196 | 4,0000 | **no** |
| `acierto_del_banco` | 0,02 | 0,3500 | 1,3000 | 2,0000 | **no** |
| `throughput` | 0,02 | 0,4136 | 1,1728 | 2,0000 | sí |
| `supervivencia_al_fallo` | 0,05 | 0,8333 | 0,8333 | 5,0000 | sí |
| `ttft_p50` | 0,05 | 0,9286 | 0,3571 | 5,0000 | sí |
| `cobertura_de_categorias` | 0,02 | 0,8571 | 0,2858 | 2,0000 | **no** (R125) |
| `streaming_first` | 0,02 | 0,8844 | 0,2313 | 2,0000 | sí |
| `estabilidad_de_la_politica` | 0,02 | 0,9038 | 0,1925 | 2,0000 | sí |
| **`tareas_compuestas_resueltas`** | 0,04 | 0,0041 | **0,0492** | **0,0656** | techo insuficiente |
| `tests_en_verde`, `interfaces_de_primera`, `latencia_p50`, `falsaciones_con_artefacto`, `cero_huerfanos`, `e2e_100`, `e2e_500`, `overhead_hecate` | — | 1,0000 | **0,0000** | — | saturados |
| `cobertura_coste`, `coherencia`, `versatilidad` | — | 0,0000 | 4,0 · 3,0 · 2,0 | — | **no** (R144, R121, 0 de 5) |

**`disponible: false` NO quiere decir que la fórmula lo ignore.** El campo
`la_formula_lo_cobra_hoy` dice si cobra su aporte actual; `disponible` dice si su **margen es
reclamable como progreso**. Confundir las dos cosas es exactamente lo que produjo el 3,9836.

## 4 · T11 · La comprobación, y su rojo

**`check-rules.py --solo-margen-con-unidad`** (R168) exige cuatro cosas: los 25 ítems, ningún campo
`margen` a secas, `margen_puntos ≤ techo_puntos`, y que un ítem con rampa no declare `techo_estado`
1,0.

**Demostrado en rojo** poniendo el número que la ronda 95 publicó:

```text
1. de partida          : rc=0  VERDE
2. con 3,9836          : rc=1  ROJO
     x regla 168: un margen se publica sin su unidad
         tareas_compuestas_resueltas: margen_puntos 3.9836 > techo_puntos 0.0656;
         un margen no puede pasar de su techo
3. restaurado          : rc=0  VERDE
T11 EN VERDE
```

**El contador de reglas subió de 114 a 115**, que es lo que R159/R168 exigen para que un check no
sea un adorno.

## 5 · El paso 146, y los cuatro números

| número | antes | **ahora** |
| --- | ---: | ---: |
| pasos totales | 145 | **146** |
| sin Rust | 140 | **141** |
| sin Python | 138 | **139** |
| con las dos | 133 | **134** (= `146 − 5 − 7`, derivado) |

**Los cuatro viajan juntos** y el cuarto se deriva. `metrics.json` lo confirma:
`verify_steps 146`, `verify_steps_no_rust 141`.

**La fila del paso 146 está en `docs/verify.md`** y `.github/copilot-instructions.md` lleva los
cuatro números nuevos: es la memoria que lee un agente nuevo y ningún script la actualiza.

## 6 · T12, T13, T14, T15

La tabla canónica de cierre es la del §8; esto es el detalle de los cuatro que no producen un
artefacto nuevo.

- **T12** · la errata formal con su tabla, su aritmética y su precio: `docs/adr/0217-el-margen-en-estado.md`.
- **T13** · el ítem fuera de la lista del minor, con su techo: ADR 0217 §4 y
  `examples/margenes-v96.json` → `el_item_del_minor`.
- **T14** · el tablero reordenado por `margen_puntos`: `examples/margenes-v96.json` →
  `orden_por_margen_puntos`.
- **T15** · `audit-tickets.py` sin huérfanos: 3 198 ms en el preflight, en verde.

**El orden del tablero importa y cambia.** Por el margen publicado, `tareas_compuestas_resueltas`
(3,9836) salía **el primero de los disponibles**; por `margen_puntos` (0,0492) sale **el 14.º**. Es
la diferencia entre una ronda que persigue esa palanca y una que sabe que no existe.

## 7 · P1, contrastada

| predicción | escrita antes | medida | veredicto |
| --- | --- | ---: | --- |
| **P1** · el margen real es **0,0492 ± 0,002** | §7 del baseline, sellado `2ffbd4a4…` | **0,04918** | **cumplida** (desviación 0,00002) |

## 8 · El resumen de los ocho tickets

| # | estado | artefacto | qué se hizo | cifra |
| --- | --- | --- | --- | --- |
| **T9** | cerrado | `examples/rampa-compuestas-v94.json` | la rampa ejecutada | **0,04918** |
| **T10** | cerrado | `examples/margenes-v96.json` | las dos unidades por ítem | **25 ítems** |
| **T11** | cerrado | `scripts/check-rules.py` | R168, con su rojo | **114 → 115** |
| **T12** | cerrado | `docs/adr/0217-el-margen-en-estado.md` | la errata formal | **81,0×** |
| **T13** | cerrado | `examples/margenes-v96.json` | el ítem fuera del minor | techo **0,0656** |
| **T14** | cerrado | `examples/margenes-v96.json` | el tablero por puntos | 3,9836 → **14.º** |
| **T15** | cerrado | `scripts/audit-tickets.py` | 0 huérfanos | **verde** |
| **T16** | cerrado | `examples/margenes-v96.json` | los 25 con sus dos columnas | **25 de 25** |

## 9 · Lo que la fase 1 deja dicho

1. **Una cifra que lleva siete rondas en el tablero puede no existir.** 3,9836 eran puntos con un
   estado objetivo de 1,000 que el ítem no alcanza: el margen real es 0,0492 y el techo 0,0656.
   **El ítem no puede pagar un minor ni resolviendo las 61 tareas.**
2. **El ADR que contenía la advertencia estaba en la misma página que la cita.** No fue un error de
   medición: fue leer la mitad del número y no la frase que lo desmentía.
3. **Un campo con el nombre de su unidad es una comprobación, no una convención.** Con
   `margen_puntos` en el nombre, poner 3,9836 se pone rojo solo; con `margen` a secas, el número
   pasa y la ronda lo persigue.
4. **El tablero cambia de orden, y ese es el resultado.** El ítem que llevaba siete rondas siendo
   «la palanca» pasa del primer puesto de los disponibles al 14.º.
