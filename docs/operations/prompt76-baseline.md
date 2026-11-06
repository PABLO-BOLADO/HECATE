# Baseline del prompt 76 — los ocho números, y el estado de los cuatro abiertos

> **T1 · R0.** Ronda **76**. Punto de partida: `c339a72` (`v4.1.0`). Fecha: 2026-11-06.
> Si `verify.sh` no llegaba a verde tras tres intentos, este documento no existiría. Llegó a
> **42/42** antes de empezar.

## 1 · El estado del árbol

```text
$ git log --oneline -3
c339a72 prompt 75 · los 51 tickets cerrados, v4.1.0, y la tesis medida con el instrumento bueno
da93b6e Fase 4 · la varianza del rig manda mas que las palancas, y se mide antes de decidir
bbf6bd2 E1 · el transporte movil, y la primera mejora de sistema en siete rondas

$ git status --porcelain        (vacío)
$ git rev-list --left-right --count origin/main...HEAD        → 0    0
$ git describe --tags
v4.0.4-7-gc339a72
```

**El `describe` no dice `v4.1.0` y hay que explicar por qué:** la versión se bumpeó y se publicó
como `v4.1.0` en `Cargo.toml`, `CITATION.cff`, `CHANGELOG.md` y el tag anotado **no se creó**. El
ADR 0076 decidió el número y `tag-release.sh` exige árbol limpio y `origin/main` a la altura, que se
cumplen; lo que faltó fue ejecutarlo. **Queda como el primer ticket de la fase 5** y se declara aquí
en vez de fingir que el tag existe.

## 2 · Los ocho números

| # | cifra | valor | de dónde |
| ---: | --- | ---: | --- |
| 1 | capacidad (ADR 0066) | **73,16 %** | `scripts/compute-capacity.py` |
| 2 | capacidad (umbrales `v4.0.3`) | **67,63 %** | ídem, columna de control |
| 3 | tests de Rust | **1361** (1355 ejecutados, 6 ignorados) | `examples/metrics.json` |
| 4 | tests de Python | **815** | ídem |
| 5 | documentos bajo `docs/` | **356** | ídem |
| 6 | ADR numerados | **74** | ídem |
| 7 | pasos de `verify.sh` | **42** | ídem |
| 8 | tickets del inventario | **151** (147 resueltos, 4 abiertos) | `scripts/audit-tickets.py` |

## 3 · Las cinco puertas, en verde

| puerta | resultado |
| --- | --- |
| `check_metrics.py` | cifras alineadas en STATUS, README, CITATION, CHANGELOG y roadmap |
| `check_versions.py` | 4.1.0 alineada en seis sitios |
| `check-rules.py` | **12 comprobaciones en verde**, 9 de 9 marcas del ADR 0040 |
| `audit_tickets.py` | **0 huérfanos** sobre 151 tickets |
| `compute-capacity.py` | 73,16 % |

## 4 · Los cuatro abiertos, y por qué los cuatro son el mismo bloqueo

```text
auditoría de 151 tickets
  cerrado               92
  falsado               10
  eliminado_con_ADR     45
  abierto_con_dueno      4
  huerfano               0
```

| id | título | por qué sigue abierto |
| --- | --- | --- |
| `P67-24` | Perfil de Jetson en placa (si hay acceso) | no hay placa |
| `P67-25` | Medir vía C completa | la vía C exige **dos** máquinas físicas |
| `P68-16` | `ring` en aarch64 — ruta de compilación en placa | no hay placa ARM64 |
| `P68-20` | Medir vía C | ídem que `P67-25` |

**Los cuatro son el mismo bloqueo y ya tiene ADR:** el [ADR 0061](../adr/0061-hardware-deferred.md)
aparca el hardware hasta que se cumpla la condición A (capacidad ≥ 80 %, motor 14/14, 4 transportes,
cascada al mínimo) o B (decisión del usuario). **Ninguno de los cuatro se puede cerrar con código**, y
eso es exactamente lo que R41 dice que se documenta y no se simula.

**Lo que sí cambia en esta ronda:** `E1` figuraba en `backlog.md` como abierto y **está cerrado** desde
el prompt 75 (`interfaces_de_primera` 0,800). El inventario no lo reflejaba porque cuenta el ticket por
su prompt de origen. Esta ronda lo cierra en el backlog además de en el inventario.

## 5 · Lo que el prompt 75 dejó medido, que es el punto de partida real

No se repite aquí: está en [`prompt75-status.md`](prompt75-status.md). Lo que importa para esta ronda
son **tres** cosas:

1. **La heterogeneidad es real**: A gana 3 dimensiones, B gana 2, C empata 1. Ninguna gana en todas.
   Eso es lo que justifica que el tejido necesite **roles**, no una configuración.
2. **El banco de 140 es ciego a la composición**: ninguna tarea exige más de una capacidad, así que
   ninguna célula puede fallar por no saber componer. Medir la emergencia ahí es imposible por
   construcción, no por falta de potencia estadística.
3. **La tesis está falsada y no se re-mide** (R14, R58): −0,1605, IC95 [−0,1993, −0,1251], control
   negativo +0,0002.

## 6 · Lo que esta ronda se compromete a medir, dicho antes

| pregunta | umbral | si no se cumple |
| --- | --- | --- |
| ¿El híbrido dinámico gana a Specialist fijo y a Multipotential? | ≥2 de 3 configuraciones en ≥2 dimensiones, p < 0,05 | la emergencia no existe; se publica |
| ¿El tejido resuelve más tareas compuestas que la mejor célula? | razón > 1 con p < 0,05 sobre ≥20 tareas | veredicto `no`, release `v4.1.1` |
| `ttft` | < 150 ms | ADR de renegociación (R46) |
| `interfaces_de_primera` | 1,000 (`wifi.rs`) | se publica el valor medido |
| capacidad | ≥ 75,16 % | release `v4.1.1` |

**Los cinco umbrales se escriben antes de medir y no se mueven después.** Es lo mismo que el prompt 75
hizo con el de versión, y funcionó: obligó a publicar `v4.0.5` primero y `v4.1.0` cuando el número
llegó de verdad.
