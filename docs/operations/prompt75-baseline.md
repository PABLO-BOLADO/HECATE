# Prompt 75 · baseline medido, y las cinco cifras del enunciado que no se sostienen

> **T1 · Regla 11 y Regla 15.** Este documento fija el punto de partida con un comando por fila.
> Donde el enunciado del prompt 75 y la medición discrepan, **manda la medición** y se publica la
> discrepancia con su cifra. No es un trámite: en el prompt 74 el enunciado pedía 20,5 tokens de
> cascada y la medición decía 20,8; renegociar sobre la cifra equivocada habría publicado un número
> que ninguna corrida produce.

## 1 · El árbol y las puertas

| comprobación | comando | medido |
| --- | --- | --- |
| `HEAD` | `git log --oneline -1` | `4b18b2d` |
| `origin/main` | `git ls-remote --heads origin main` | `4b18b2d` |
| etiqueta | `git describe --tags` | **`v4.0.4-3-g4b18b2d`** (tag `v4.0.4` en `49f7d4e`) |
| árbol | `git status --porcelain` | vacío |
| pasos de `verify.sh` | `grep -c 'section "' scripts/verify.sh` | **36** (31 sin Rust, 24 ambos omitidos) |
| versión declarada | `grep '^version = ' Cargo.toml` | `4.0.4` |

## 2 · Las cifras del proyecto

| métrica | enunciado | **medido** | |
| --- | ---: | ---: | --- |
| tests de Rust | 1 310 | **1 333** | ❌ difiere |
| tests de Python | 802 | **802** | ✅ |
| documentos bajo `docs/` | «según recuento» | **328** | ✅ |
| ADRs | 58+ | **67** | ✅ (el enunciado cita una cifra de hace dos rondas) |
| pasos de `verify.sh` | 31 | **36** | ❌ difiere |
| capacidad, umbrales ADR 0066 | 70,28 % | **70,28 %** | ✅ |
| capacidad, umbrales `v4.0.3` | 64,74 % | **64,74 %** | ✅ |
| delta de sistema (R38) | +0,00 | **+0,00** (mínimo +2,00) | ✅ |
| backlog vivo | — | **2 abiertos de 15** (`C3`, `C4`) | ✅ |

## 3 · Las cinco discrepancias que cambian el plan

### 3.1 · No hay 25 tickets pendientes: hay **cuatro**

El enunciado dice «25 tickets sin cerrar: 12 hardware bloqueados + 13 reales». El inventario real:

```text
auditoria de 151 tickets
  cerrado               92
  falsado               10
  eliminado_con_ADR     45
  abierto_con_dueno      4
  huerfano               0
```

**Cuatro abiertos, y los cuatro son de hardware o de la vía C**, que el
[ADR 0061](../adr/0061-hardware-deferred.md) tiene aparcados:

| id | título | por qué sigue abierto |
| --- | --- | --- |
| `P67-24` | Perfil de Jetson en placa (si hay acceso) | no hay placa |
| `P67-25` | Medir vía C completa | no hay segunda máquina |
| `P68-16` | `ring` en aarch64 — ruta compilación en placa | compila (ADR 0054), falta ejecutarlo |
| `P68-20` | Medir vía C | idem |

**Los «45 eliminado_con_ADR» ya están cerrados con ADR con sus cinco campos.** La Fase 0 del
enunciado (T8 «cerrar los 12 hardware» y T9 «cerrar los 13 reales») **parte de una premisa falsa**:
no hay 25 que cerrar, hay 4, y los 4 ya tienen su ADR de bloqueo. El trabajo de Fase 0 se reduce a
verificar que los 4 declaran correctamente su condición de desbloqueo, no a inventar 25 cierres.

### 3.2 · La cascada a 0,60 exige **20,8** tokens, no 20,5

```text
$ python scripts/threshold-ceilings.py
  cascada_tokens   exigido 15.000   techo 20.800   cociente 1.39x   construccion
```

`examples/cascada-frontera.json` → `frontera.minimo_tokens_para_060 = 20.8`. El enunciado dice
«mínimo medido 20,01 tokens con score 0,5737; **umbral 20,5 con 0,60 es alcanzable**». **No lo es**:
0,60 exige 20,8 tokens, y 20,5 no lo alcanza ninguna fracción del barrido. Es el mismo error que el
prompt 74 cometió, corregido entonces en el [ADR 0066](../adr/0066-thresholds-renegotiated.md) a
**25,0 tokens**. El T33 de esta ronda **vuelve a pedir 20,5**, que la medición ya declaró imposible.

### 3.3 · `expert-profiles-v4.json` no existe

Los tickets T11, T12 y la Regla 53 hablan de «recalcular `expert-profiles-v4.json`» y de «una sola
fuente de latencias». El fichero **no está en el repositorio**: solo existe `expert-profiles-v3.json`
(48 529 B). El v4 **hay que crearlo**, no recalcularlo. La regla R53 sigue siendo válida; lo que
cambia es que el ticket es «crear» y no «corregir».

### 3.4 · `verify.sh` tiene 36 pasos, no 31

El prompt sitúa los seis pasos nuevos en «32–37» y el T49 pide «37/37». Los pasos **31–36 ya los
ocupa la ronda anterior** (R46–R50 y su control negativo). Añadir los seis de esta ronda lleva la
puerta a **42 pasos**, no a 37, y hay que subir las cuatro constantes (`STEP_TOTAL` 36/31/24/29 →
42/37/30/35), no una.

### 3.5 · El oráculo está en 0,6154 y la constante en 0,5645, pero la latencia y los tokens no están en ese fichero

El enunciado da «oráculo 0,6154 / 2140 ms / 16,5 tokens» y «constante 0,5645 / 2859 ms / 11,8
tokens». El **score** se confirma en `emergence-rescored.json` (0,6154) y en
`docs/benchmarks/quality.md` (0,5645). La latencia y los tokens **no aparecen en
`emergence-rescored.json`**, que solo trae `aciertos_mejor_constante` y `nota_media_del_oraculo`.
Para la frontera de Pareto (R52) hay que **medirlos o declararlos ausentes**, no copiarlos del
enunciado.

## 4 · Lo que este baseline **no** hace

- No cierra ningún ticket: cierra el **diagnóstico** de la ronda.
- No renegocia umbrales: publica los que ya están renegociados y señala el que el enunciado vuelve a
  poner en duda (la cascada).
- No afirma que la ronda vaya a cerrar 51 tickets. Afirma qué se midió al empezarla.

## 5 · Reproducir

```text
$ git log --oneline -1 && git describe --tags && git status --porcelain
4b18b2d ... v4.0.4-3-g4b18b2d (vacío)

$ python scripts/audit-tickets.py --solo-recuento
  cerrado 92 · falsado 10 · eliminado_con_ADR 45 · abierto_con_dueno 4 · huerfano 0

$ python scripts/compute-capacity.py | tail -1
  CAPACIDAD: 70.28
$ python scripts/compute-capacity.py --umbrales-base | tail -1
  CAPACIDAD: 64.74
$ python scripts/check-capacity-delta.py | tail -3
  delta del SISTEMA     +0.00 puntos  (minimo 2.00)
```
