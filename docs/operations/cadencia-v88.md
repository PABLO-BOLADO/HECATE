# Cadencia de push · preflight por commit, push por fase

> Ronda 88, T17 y T20. ADR [0158](../adr/0158-push-cadence.md), regla **R127**.
>
> Esta ronda no cambia *qué* se comprueba. Cambia **cuándo**, y con eso cuántas veces se paga
> la puerta de 25–45 minutos.

## Lo que cambia, en una tabla

| | antes (hasta la ronda 87) | ahora (ronda 88) |
| --- | --- | --- |
| commit | uno por ticket | **uno por ticket** (igual) |
| antes de commitear | nada | `bash scripts/preflight.sh`, **10,5 s** |
| push | uno por ticket → **25–45 h por ronda** | **uno por fase** (6 por ronda) |
| árbol que verifica la puerta | el de trabajo, **móvil** | **el commit, inmóvil** (R122) |
| veredicto del push | `EXIT=0` del hook | `[N/N]` del último paso (R110) |

Una ronda de 60 tickets pagaba la puerta **60 veces**. Ahora la paga **6**, y entre fase y fase hay
un preflight de 10,5 s que caza lo que de verdad se rompe al escribir: formato, lint, tipado de
documentos, métricas desalineadas y tickets sin dueño.

## Las seis fases y su push

El push va **al cerrar cada fase**, desde el worktree y con el candado tomado. La hora es la del
reloj de la máquina, no una estimación de calendario: es el momento en que se ejecutó el comando.

| fase | tickets | qué entrega | push |
| --- | --- | --- | --- |
| **Fase 0** | T1–T8 | baseline con seis defectos, seis ADR, gate a 105 | tras `check-fase.py 0` |
| **Fase 1** | T9–T20 | preflight, worktree, candado, carril de datos | tras `check-fase.py 1` |
| **Fase 2** | T21–T34 | 240 generaciones de composición y la ablación | tras `check-fase.py 2` |
| **Fase 3** | T35–T42 | 120 generaciones de creatividad | tras `check-fase.py 3` |
| **Fase 4** | T43–T50 | hoja ciega, ingestor, κ y la etiqueta humana | tras `check-fase.py 4` |
| **Fase 5** | T51–T60 | cobertura unificada, resolución de ejes, release | tras `check-fase.py 5` |

La fase 1 **no mueve capacidad**, y se dice en el acta y en el commit: sigue en **68,92**. Lo que
mueve es cuántas veces se paga la puerta.

## Por qué el preflight es lo que es

No es una puerta pequeña: es una puerta **distinta**. Los seis comandos que corre son los únicos que
se pueden romper en un commit normal, y ninguno tarda más de 4,2 s:

| comprobación | ms medidos |
| --- | ---: |
| `ruff check` | 376–460 |
| `ruff format --check` | 418–450 |
| `cargo fmt --check` | 1 875–2 444 |
| `check-rules.py` | 1 007–1 286 |
| `check_metrics.py` | 442–557 |
| `audit-tickets.py` | 3 151–4 168 |
| **total** | **7 691–10 480** |

P1 pedía **< 90 s**. Lo medido es 10,5 s: sobra un factor de **8,5**, y ese margen es lo que permite
que el preflight sea obligatorio en vez de opcional. Un preflight de 80 s se acabaría saltando.

**El preflight sabe fallar.** T12 lo comprobó rompiendo `ruff` a propósito con un import sin usar:
rojo en **8 976 ms**, nombrando la comprobación (`✘ ruff check`), y con el mensaje
`PREFLIGHT EN ROJO: 1 comprobacion(es) en 8623 ms. No se commitea (R127).` Un preflight que no se
ha visto en rojo no es un preflight.

## `HECATE_FAST` no viaja

`HECATE_FAST=1` es legítimo mientras se escribe: salta el plano de control o el de datos para no
esperar 18 minutos por un cambio de documentación. Lo que **no** es legítimo es que ese atajo llegue
al push, porque entonces lo que se salta es siempre el paso que hacía falta.

Por eso `verify.sh` **aborta** si ve las dos variables a la vez:

```bash
if [[ "${HECATE_FAST:-}" == "1" && "${VERIFY_HOOK:-}" == "1" ]]; then
  ... exit 1
fi
```

Y está probado en la puerta: el paso 105 lee el fuente de `verify.sh` y comprueba que la prohibición
sigue escrita, en vez de confiar en que alguien se acuerde.

## El orden, y por qué no se puede cambiar

```bash
# 1 · mientras se escribe, por ticket
bash scripts/preflight.sh
git commit -F /c/tmp/msg.txt -- <rutas>

# 2 · al cerrar la fase, una vez
python scripts/check-fase.py <fase>        # cada cerrado tiene su artefacto
bash scripts/push-lock.sh -- bash scripts/gate-worktree.sh --push
```

`check-fase.py` va **antes** del push y no después: es lo único que distingue «subí la fase» de
«subí la fase y tres tickets que solo están escritos en el acta». Se probó en los dos sentidos —
verde con el acta buena, rojo con un ADR renombrado (`EXIT=1`, «1 ticket(s) no cumplen»).

## Lo que cuesta, medido

| | valor |
| --- | ---: |
| preflight, una vez por commit | **10,5 s** |
| puerta completa, una vez por fase | 25–45 min |
| puertas por ronda | **6** |
| preflight por ronda (≈60 commits) | ~10,5 min |
| **coste de proceso por ronda** | **~3–4,5 h de puerta + 10,5 min de preflight** |
| antes | **25–45 h de puerta** |

La ronda 88 no ahorra tiempo porque la puerta sea más rápida —no lo es—, sino porque se pasa **diez
veces menos**.

## Lo que no se hace

- **No se debilita la puerta para ir más rápido.** Los pasos suben de 99 a **105** en esta ronda.
- **No se empuja con `HECATE_FAST`.** Aborta, y está comprobado que aborta.
- **No se lanza el push desde el árbol de trabajo.** El sujeto es el commit (R122).
- **No se reintenta un push fallido sin volver a pasar la puerta.** Para eso está el candado, que
  hace **esperar** en vez de fallar.
