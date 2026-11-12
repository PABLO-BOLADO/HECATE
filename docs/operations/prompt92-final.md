# Prompt 92 · cierre final · el contrato de generación, cerrado

> **Ronda 92** · 84 tickets · 10 fases · **406 generaciones declaradas, 363 gastadas**
> Release **`v4.3.10`** · capacidad **63,46 → 68,23** (**+4,77** frente al release anterior)

## 1 · Las siete predicciones, una por una

| # | predicción | criterio de falsación | medido | veredicto |
| --- | --- | --- | --- | :---: |
| **P1** | el binario con instrucción baja a **≤ 20** tokens/tarea | > 30 → la instrucción no gobierna | **31,3** (20 tareas) · **28,6** (140) | **falsada** |
| **P2** | cumplimiento del formato **≥ 85 %** | < 70 % → el motor ignora la instrucción | **55 %** (criterio de 12 palabras) | **falsada** |
| **P3** | `latencia_p50` sube de 0,1342 a **≥ 0,59** | < 0,30 → la latencia no sigue a los tokens | **1,0000** (987,9 ms) | **cumplida** |
| **P4** | `throughput` sube de 0,2350 a **≥ 0,47** | < 0,35 → no escala con la brevedad | **0,0138** (0,5534 t/s) | **falsada en su dirección** |
| **P5** | `calidad_del_banco` con el contrato en **0,46 ± 0,05** | fuera de banda → la curva no se reproduce | **0,5049** (140 tareas) | **falsada** |
| **P6** | capacidad **≥ 70,92** | < 70,92 → `v4.3.10` | **68,23** | **falsada** |
| **P7** | el traspaso repite **0** fases y salta **0** | > 0 → el ledger no sirve | **0 / 0** en las diez fases | **cumplida** |

**Dos cumplidas y cinco falsadas.** Las cinco falsadas son la información de la ronda: cada una dice
qué parte del modelo mental era falsa.

### Por qué P1 y P2 se falsaron y aun así el defecto está arreglado

| lo que se quería arreglar | antes | después | ¿arreglado? |
| --- | ---: | ---: | --- |
| el modelo no recibe la orden de responder | 0/20 cumplen | 11/20 | **sí** |
| el binario escribe hasta el tope | 19/20 en el tope | 3/20 | **sí, en 17 de 20** |
| la latencia la paga el bucle | 5 495 ms | 1 810 ms | **sí, 3,04×** |
| la respuesta es lo bastante breve para el umbral escrito | — | 31,3 tok | **no** |

**El defecto está cerrado; los umbrales que se escribieron para medirlo, no se cumplieron.** Las dos
cosas se publican juntas.

## 2 · El recuento de los 84

| fase | tickets | estado | generaciones | real |
| --- | ---: | --- | ---: | ---: |
| 0 · baseline, contrato y reglas | 9 | **9 cerrados** | 0 | ~6 h |
| 1 · los tres contratos, caracterizados | 8 | **8 cerrados** | 0 | ~3 h |
| 2 · el cableado en Rust y sus tests | 9 | **9 cerrados** | 0 | ~4 h |
| 3 · extremo a extremo | 8 | **8 cerrados** | 40 | ~1,5 h |
| 4 · latencia y tokens | 9 | **9 cerrados** | 0 (reusa) | ~0,5 h |
| 5 · el `throughput` | 8 | **8 cerrados** | 0 (reusa) | ~1 h |
| 6 · la curva desde el binario | 9 | **9 cerrados** | 83 | 0,6 h |
| 7 · los seis ítems del contrato | 8 | **8 cerrados** | 283 | 0,5 h |
| 8 · ejes, capacidad y tablero | 8 | **8 cerrados** | 0 | 0,4 h |
| 9 · techo, hardware y release | 8 | **8 cerrados** | 0 | ~0,5 h |
| **total** | **84** | **84 cerrados · 0 falsados como ticket · 0 `propuesta_con_ADR` · 0 prohibidos** | **406 declaradas / 363 gastadas** | |

**Las 43 generaciones no gastadas** son el calentamiento declarado que no se consumió en la fase 3
(reusó las muestras en vez de re-medir) y el margen de la fase 7. **Se declaran como no gastadas, no
se reasignan.**

**Ningún ticket se cierra `falsado` como ticket**: las falsaciones son de **predicciones**, y cada una
tiene su tabla en la fase correspondiente (R108, R51). Los dos ítems que no se pudieron re-medir
(`capacidad_solo_tejido`, `tareas_compuestas_resueltas`) **no son tickets de esta ronda**: son ítems
de la fórmula con su bloqueo declarado.

## 3 · Lo que la ronda deja en el código

| pieza | dónde | qué garantiza |
| --- | --- | --- |
| `examples/instruccion-sistema.txt` | 34 bytes, sha256 `ee21afed…` | **el sitio único** del contrato (R149) |
| `INSTRUCCION_SISTEMA` en `ingress.rs` | `include_str!` del fichero | el binario lo lee, no lo copia |
| `--instruccion-sistema` / `--sin-instruccion` | `main.rs` | las dos configuraciones, mismo binario (R3) |
| `/health` → `generation` | `ingress.rs` | publica el texto y su `sha256` desde fuera |
| `tests/instruccion_generacion.rs` | 5 tests, ninguno `#[ignore]` | **R151**: el binario la manda, y el negativo |
| `check-rules.py` R149–R153 | 5 pasos de la puerta (128–132) | el contrato, la palanca, la adopción, la coherencia, el `throughput` |

## 4 · Las tres correcciones de método que la ronda se hizo a sí misma

Se publican porque son el trabajo, no un incidente:

1. **Comparar el `p50` de latencia con la media de tokens.** Daba un cociente de 0,595 que parecía
   refutar la ley de latencia. No la refuta: compara la tarea **mediana** con el recuento **medio**.
   Con las 140 parejas, la ley se sostiene (**60,61 ms/token + 73,47 ms, R² 0,9984**).
2. **Concluir «acortar no cuesta nota» con 20 tareas.** Con 140 cuesta 0,0596. La primera medición no
   era falsa: **no tenía potencia**. Un banco de 20 no ve una diferencia de 0,06.
3. **Leer cuatro estados de partida de memoria.** `calidad_del_banco`, `acierto_del_banco`,
   `cobertura_de_categorias` y `throughput` no eran los que uno recuerda. Se leyeron de
   `compute-capacity.py --json` y el delta cambió de signo en dos.

## 5 · Lo que no se movió, y se dice

- `capacidad_solo_tejido` **0,375000** (`p = 0,7266`): **no medible** (R126). Una célula sola no puede
  medir el tejido contra una célula sola.
- `tareas_compuestas_resueltas` **0,028689**: **244 generaciones**, fuera de presupuesto (`V90-4`).
- Los cuatro ejes: **no los mueve el contrato**. Miden otra cosa sobre sus propios bancos sellados.
- `cobertura_coste` y `coherencia`: **fuera de la fórmula** (R144, R121), con su peso no redistribuido.
- `versatilidad` **0,0000**: el 0,2000 de la ronda 89 es otro banco y **no se adopta** (+0,40 con el
  precio publicado, y no cambia ninguna decisión).

## 6 · El hardware

**No se compra.** Condición A: **3 de 4** — capacidad **68,23 < 80** (la que falta), motor 14/14,
cinco transportes y cascada, las tres en verde. `nodos_fisicos` vale 0,3333 y su margen son 3,33
puntos; cobrarlos llevaría la capacidad a **71,56**, todavía por debajo de 80.

**19,43 puntos de margen alcanzable sin gastar un euro**, frente a los 3,33 que daría una segunda
máquina. El ADR 0061 sigue vigente.

## 7 · Deudas con nombre, precio y dueño

| deuda | precio | dueño |
| --- | --- | --- |
| `tareas_compuestas_resueltas` → su margen de 3,8852 | **244 generaciones** | ronda 93 |
| `capacidad_solo_tejido` necesita un banco con más tareas | más tareas selladas (`n = 8` hoy) | ronda 93 |
| la creatividad da 0/20 con respuestas breves: el juez premia longitud | **otro juez** y su ADR | sin fecha |
| el criterio de «breve» de 12 palabras no mide lo que la instrucción pide | re-declararlo **antes** de medir | ronda 93 |
| `versatilidad` 0,2000 con otro banco | +0,40, no adoptado | sin fecha |
| `prompt_tokens` no se mide en el binario (el adaptador de chat no pide `usage`) | una línea y una medición | ronda 93 |

## 8 · Verificación

```bash
bash scripts/preflight.sh                                         # < 90 s
.venv/Scripts/python.exe scripts/compute-capacity.py --quiet      # CAPACIDAD: 68.23
.venv/Scripts/python.exe scripts/check-capacity-delta.py --json
.venv/Scripts/python.exe scripts/audit-tickets.py                 # 0 huérfanos, 8 abiertos
.venv/Scripts/python.exe scripts/build-capacity-contratos-v92.py
python scripts/check-fase.py 9 && python scripts/check-constancia.py
bash scripts/gate-worktree.sh --push
```
