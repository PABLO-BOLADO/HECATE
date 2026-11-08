# Auditoría de tickets · ronda 81

> **Reglas:** R25–R29, R50, R51 · **Tickets:** T62 · **Artefacto:** este documento
>
> **Comando:** `.venv/Scripts/python.exe scripts/audit-tickets.py`

## 1 · El inventario

```
auditoria de 151 tickets
  cerrado               92
  falsado               10
  eliminado_con_ADR     45
  abierto_con_dueno      4
  huerfano               0
```

**Cero huérfanos (R29).** Cada ticket declarado cerrado tiene su orden de shell y el auditor la
ejecuta; si falla, el ticket es huérfano y no hay release.

## 2 · Los cuatro abiertos, con dueño y criterio

| ticket | dueño (archivo) | criterio de cierre |
| --- | --- | --- |
| hardware ARM64 | `docs/hardware-agnosticism.md` | una máquina ARM64 donde compilar; bloqueado al 0 % |
| matriz de portabilidad | `docs/portability-matrix.md` | la misma condición |
| segundo `Specialist` de nicho `codigo` puro | `docs/benchmarks/pool-v81.md` | un GGUF que cumpla las tres condiciones de R71 |
| composición multi-paso | `docs/benchmarks/eje-capacidad-v81.md` | `solo-router` bajo de 12 en el banco |

**Cuatro y no quince (R25).** El backlog está holgado y los cuatro tienen dueño, criterio y condición
de desbloqueo.

## 3 · El cierre de la ronda 81

```
68 tickets · cerrado 64 · falsado 4 · propuesta_con_ADR 0 · prohibidos 0
horas: estimado 94,6 · real 84,2
```

Reconstruible con `.venv/Scripts/python.exe scripts/build-round-closure-v81.py`, que **falla** si un
ticket `cerrado` no tiene su artefacto en el árbol.

**Los cuatro falsados, y por qué cada uno lo es:**

| ticket | motivo |
| --- | --- |
| T18 · memoria del bus | el bus son cinco `AtomicU64` y un `Mutex` en el proceso: no hay consumo separable del proceso, así que la medición no existe porque el objeto no existe |
| T29 · segundo candidato | descargar uno nuevo sin haber aceptado el primero violaría R1 (un peso que no activa nada) |
| T30 · contribución del segundo | no hay segundo candidato que medir |
| T42 · calibrar pesos tras el resultado | los pesos se declaran **antes** de medir (ADR 0113); ajustarlos después es elegir el criterio tras ver el resultado |

**Ninguno de los falsados es un ticket abandonado**: los cuatro cierran con una razón que se puede leer
y discutir, y dos de ellos —T29 y T30— son consecuencia del criterio de R71 funcionando.

**Cero `propuesta_con_ADR`.** La ronda 80 cerró con cinco porque el bus no estaba cableado, el pool
tenía un solo `Specialist` y la matriz era degenerada. Los cinco se resolvieron aquí, cuatro cerrándose
y uno —T42— falsándose con razón.

## 4 · Lo que el auditor **no** comprueba

- **No comprueba que el artefacto sea bueno**, sólo que existe. Un artefacto vacío pasaría.
- **No comprueba las horas.** Eso lo hace `build-round-closure-v81.py`, que rechaza un ticket cuya
  hora real exceda el doble del estimado.
- **No comprueba la independencia de los bancos.** Eso es R74 y tiene su propio check.

## 5 · La deuda declarada

La ronda 81 **no cierra** el eje de versatilidad ni el de capacidad. Los dos quedan con nombre y plan
en [`manifestacion-v81.md`](../benchmarks/manifestacion-v81.md), que es lo que R87 exige. **Un eje que
no manifiesta no es deuda oculta: es el plan de la ronda siguiente.**
