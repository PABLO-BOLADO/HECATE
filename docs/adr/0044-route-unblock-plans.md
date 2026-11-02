# ADR 0044 — Las tres vías tienen plan, y una ya no está sin intentar

- **Estado**: aceptado
- **Fecha**: 2026-11-02
- **Versión**: `v3.9.0` → `v3.9.1`
- **Cierra**: el hueco del [ADR 0043](0043-routing-line-closed.md), que cerró una línea sin abrir las otras
- **Medición de partida**: [`prompt68-baseline.md`](../operations/prompt68-baseline.md)

## Contexto

El prompt 67 publicó un veredicto honesto y un hueco operativo:

> «la vía B no necesitaba dinero, necesitaba un ticket, y no se hizo»

Una vía cerrada **sin plan** se reabre sola en la sesión siguiente, y la siguiente. El prompt 67 dejó
tres vías con su cifra; este ADR les pone un plan con dependencia exacta, coste y criterio de
desbloqueo, que es lo que la Regla 19 exige para el hardware y lo que nadie había exigido para el
software.

## Decisión

Las tres vías tienen plan, y **una de ellas pasa de «no intentada» a «medida a medias»** en el mismo
commit que este ADR.

### Vía A · el gap de 0,0143 tokens no se cierra con contabilidad

**Lo que el prompt 68 proponía:** cambiar `coste_de_la_cascada` a coste incremental y compararlo con
`11,757`. **No se acepta, y la razón está medida** ([`prompt68-baseline.md`](../operations/prompt68-baseline.md) §3):

- Resta mal: `14,779 − 11,757 = 3,02`, no 11,7.
- Y compara un **incremental** contra un **total**. El criterio `Δ ≤ 11,757` se cumple **hasta en la
  fila más cara** (21,5 tokens), así que no discrimina.
- Con la misma unidad (`Δ ≤ 0`) falla en las cinco filas.

**El plan correcto, y lo que sí se hace:**

| paso | qué | coste |
| --- | --- | --- |
| 1 | publicar el **precio del score**: la frontera de Pareto `Δscore` vs `Δtokens` | **S** |
| 2 | medir una señal con **AUC > 0,85** antes de generar (condición de reapertura del ADR 0042) | **L** |
| 3 | volver a medir el gap **sólo si (2) da una señal** | — |

**Por qué el gap no es de contabilidad:** `coste_de_la_cascada` suma todos los intentos porque **esos
intentos se hacen**. Restar la respuesta barata no es «contabilidad justa»: es dejar de contar una
llamada que consumió cómputo. Es el mismo defecto que el prompt 63 encontró al restar dos jueces y el
prompt 66 al medir una cascada con la vara de las políticas de una respuesta. La regla que sale de los
tres: **se pueden restar dos números que comparten unidad; un total y su incremento no la comparten.**

### Vía B · ya no está sin intentar

| pieza | estado tras este ADR |
| --- | --- |
| dos procesos `hecate-node serve` | **funcionan**: 11 comprobaciones, 0 fallos |
| descubrimiento por `--ingress-seed` | **funciona** |
| reenvío a un experto remoto | **funciona** (caso 2 del test) |
| overhead de coordinación | **medido: +0,5 ms p50 / +19,9 ms p95** |
| `p50 ≤ 1430 ms` de inferencia | **no medido**: exige dos `llama-server` reales |

**Lo que este ADR corrige del prompt 67:** la vía B no estaba «sin construir».
`scripts/test-swarm.ps1` la implementa entera desde hace tiempo. Estaba **rota** —un carácter que
PowerShell no puede leer— y fuera de la puerta, así que nadie lo supo. Tres defectos arreglados y un
gate nuevo (`tests/python/test_scripts_powershell.py`, 8 tests) para que no vuelva a pasar.

**Plan para cerrarla:** dos `llama-server` reales, uno por nodo. Coste **M** (descargar modelos y
medir), riesgo **bajo**. No depende de dinero.

### Vía C · el bloqueo es una dependencia, y tiene tres rutas

| ruta | dependencia exacta | coste | estado |
| --- | --- | --- | --- |
| cross-compile | `gcc-aarch64-linux-gnu` + `ring` 0.17 | **S** (20 min con toolchain) | target instalado; falta el compilador C |
| QEMU | imagen ARM64 + WSL con distro | **M** | `wsl.exe` sin distro; no hay `qemu-aarch64` |
| placa física | Jetson ~$249 + Radxa ~$60 | **~$360** | sin acceso |

`cargo tree -i ring` demuestra que el bloqueo es **una** dependencia C (criptografía TLS/QUIC), no el
workspace. Los otros 9 crates del plano de control son Rust puro y compilarían.

## Condición de reapertura de la línea de routing (ADR 0043), confirmada

Se reabre sólo si aparece una señal por tarea **antes de generar** con **AUC > 0,60** y además una de
estas dos:

- ≥2 células con perfil divergente (hoy `qwen2.5-3b` domina en calidad, coste y victorias), o
- un banco de ≥200 tareas donde el margen del oráculo doble el actual (+0,0509).

`perplejidad_ncm` ya cayó con 0,4991. Las otras dos candidatas siguen abiertas.

## Consecuencias

1. **La `v4.0.0` sigue sin cumplirse**, y ahora por tres razones medidas, no por una no intentada.
   Se emite **`v3.9.1`** (Regla 17).
2. **El gap se publica, no se redondea** (Regla 18): `0,0143` tokens, con la causa identificada —que
   **no** es la contabilidad— y el criterio correcto escrito.
3. **Tres scripts vuelven a funcionar** y un gate impide que se rompan en silencio.
4. **La vía B deja de ser una deuda narrativa.** Su tejido mide 0,5 ms de overhead; lo que falta es
   inferencia real en cada nodo.

## Alternativas descartadas

| alternativa | por qué no |
| --- | --- |
| Aceptar el criterio de T21 (`Δ ≤ 11,757`) | Se cumple en la fila más cara: no discrimina nada y convertiría un fallo de 0,0143 en un verde de 21,5 |
| Declarar la vía B cumplida por tener el tejido funcionando | El objetivo es una latencia de inferencia, y no se ha medido ninguna |
| Añadir `test-swarm.ps1` a `verify.sh` | Un paso de PowerShell dentro de un `verify.sh` de bash es frágil; el gate de parseo cubre el defecto real en milisegundos |
| Guardar los `.ps1` con BOM | Funcionaría, pero el proyecto ya decidió que lo que el terminal no imprime no se escribe; dos listas de excepciones acaban discrepando |

## Cómo se verifica

```bash
python -m pytest tests/python/test_scripts_powershell.py -q     # 8 tests: ningun .ps1 roto
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/test-swarm.ps1   # 11 comprobaciones
cargo test -p hecate_node --test four_metrics metrica_29        # el gap, con su cifra
cargo test -p mesh_router --lib tests_adr_0043                  # el routing sigue cerrado
```
