# ADR 0160 · R128 · Un commit y un push por fase

- **Estado**: aceptado
- **Fecha**: 2026-11-09
- **Ronda**: 89
- **Reglas**: R128 (nueva), R4 (sustituida), R109, R110, R127

## Contexto

R4 decía «un commit atómico por ticket» y R127 (ronda 88) añadió «un push por fase». La ronda 88
hizo **17 commits** y **3 pushes** para 60 tickets, y aun así el proceso costó más de lo que rindió.

**El coste medido:** cada `push` pasa la puerta entera. En la ronda 88 el gate de datos costó
**249,9 s** (`pytest` 125,3 s, `mypy` 49,3 s) y el gate completo **≈ 27 min**. Con un push por ticket
y 74 tickets: **74 × 25–45 min = 30–55 h de espera**.

Un proceso que impide trabajar se abandona. La ronda 88 ya lo demostró al cambiar la cadencia de
push; lo que faltaba era la de commit.

## Opciones consideradas

| opción | motivo del descarte |
| --- | --- |
| **A** · seguir con un commit por ticket (R4) | 74 mensajes que nadie relee y un `git log` que deja de ser legible |
| **B** · un solo commit por ronda | se pierde la trazabilidad por fase; un rojo obliga a bisecar 74 tickets |
| **C** · **un commit y un push por fase** | **elegida** |

## La decisión

**R128.** Seis obligaciones:

1. **Un commit por fase**, con pathspec explícito y mensaje con `medido_antes → medido_despues`, las
   cifras de la fase y **lo que se falsó**.
2. **`bash scripts/preflight.sh`** antes del commit de la fase (**10,5 s** medidos en la ronda 88):
   `ruff check`, `ruff format --check`, `cargo fmt --check`, `check-rules.py`, `check_metrics.py`,
   `audit-tickets.py`.
3. **`python scripts/check-fase.py <fase>`** antes del commit: cada ticket `cerrado` tiene su
   artefacto en la ruta pedida.
4. **`python scripts/check-constancia.py`** antes del commit (R129).
5. **Un push por fase**, desde el worktree y con el candado.
6. **El tag de release sigue exigiendo la puerta completa sobre árbol limpio** (R2, R110).

## Lo que se pierde, y se dice

**El bisecado por ticket.** Si un rojo aparece en la fase 3, hay que mirar entre 11 y 19 tickets en
vez de 1. Se compensa con (2), (3) y (4): el preflight tarda 10,5 s y comprueba las seis cosas que
rompen el 80 % de los commits (formato, lint, métricas, tickets, reglas). Lo que el preflight no ve
—los tests— lo ve el push de la fase, y ahí el rojo ya está acotado a una fase.

## Consecuencias

- **74 tickets → 8 commits → 8 pushes.** Espera de puerta: `8 × 25–45 min = 3–6 h`, frente a 30–55 h.
- `docs/operations/cadencia-v89.md` con la tabla de las ocho fases, sus `sha` y los ms del preflight.
- `check-rules.py --solo-commit-fase` cuenta filas `| **Fase` en ese documento y exige que haya una
  por fase declarada, con `sha` no vacío para las cerradas.
- **R109 y R110 intactas**: el push sigue siendo la puerta y `EXIT=0` sigue exigiendo `[N/N]` verde.

## Lo que no cambia

- **No se debilita la puerta.** Los pasos suben de 105 a **113**. R128 cambia *cuántos* commits, no
  *qué* se comprueba.
- **`HECATE_FAST` sigue prohibido en el push** (R127).
- **El tag sigue exigiendo árbol limpio** (verificado en la ronda 88: la etiqueta de `v4.3.6` tuvo que
  esperar a que se commitearan las cinco correcciones documentales).
