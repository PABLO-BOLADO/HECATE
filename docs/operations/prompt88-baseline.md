# Baseline de la ronda 88

> Fecha: 2026-11-08. Todo lo de este documento se **midió** en `116d8ae` antes de tocar una línea.
> Las cuatro predicciones van al final y se declaran **antes** de la primera medición nueva (R12, R73).

## 1 · El punto de partida

| comprobación | valor medido |
| --- | --- |
| `git describe --tags` | **`v4.3.5`** |
| `git rev-parse HEAD` | `116d8aef0fd44ca525de6d8635b3b594ef4349b8` |
| `git rev-parse 'v4.3.5^{commit}'` | `116d8aef0fd44ca525de6d8635b3b594ef4349b8` — **coincide** |
| `git ls-remote origin refs/heads/main` | `116d8aef0fd44ca525de6d8635b3b594ef4349b8` — **coincide** |
| `git status --porcelain` | **0** |
| `compute-capacity.py --quiet` | **68.92** |
| `check-capacity-delta.py --json` | `delta_sistema` **−2,72** · `delta_definicion` **+6,90** · `cumple: false` |
| `audit-tickets.py` | 92 cerrado · 10 falsado · 45 eliminado_con_ADR · **4 abierto** · **0 huérfano** |

El estado es reproducible: se puede empezar.

> **`jq` no está instalado en esta máquina.** Los comandos del enunciado que lo usan se sustituyen
> por el equivalente en Python, que es el intérprete que el proyecto ya exige:
> `.venv/Scripts/python.exe -c "import json;print(json.load(open('examples/X.json'))['campo'])"`.

## 2 · Los seis defectos, confirmados con su comando

Los seis se comprobaron **antes** de escribir este documento. No son una lectura del enunciado.

### D1 · R38 no se puede pagar con los ejes

La resolución de un eje es cuántos puntos de capacidad mueve **un paso mínimo** de su magnitud:
`Δestado × peso × 100`.

| eje | N | Δestado de un paso | peso | resolución |
| --- | ---: | ---: | ---: | ---: |
| capacidad | 8 | 1/8 = 0,125000 | 0,06 | **0,7500** |
| cobertura/coste | 43 | 0,441031/43 = 0,010256 | 0,04 | **0,0410** |
| versatilidad | 2 | 1/2 = 0,500000 | 0,02 | **1,0000** |
| **suma** | | | | **1,7910** |

$$\sum = 0{,}7500 + 0{,}0410 + 1{,}0000 = \mathbf{1{,}79} < \mathbf{2{,}00} = \text{R38}$$

**Un paso en los tres ejes no paga R38.** Hacen falta dos pasos acumulados, o un ítem que no sea un
eje.

### El error que casi se publica, y por qué importa

El primer cálculo tomó **1/80** para cobertura (las 80 tareas del banco) y salió **1,80**. El segundo
tomó **1/43** como Δestado y salió **1,84**. Los dos estaban mal.

**Δestado no es 1/N del banco: depende de la fórmula de cada eje.**

| eje | fórmula | por qué Δestado es lo que es |
| --- | --- | --- |
| capacidad | `solo_tejido / (solo_tejido + solo_router)` | el denominador **es** N → Δ = 1/N |
| cobertura | `tejido / router` (una razón) | el denominador es otra magnitud → Δ = estado/N |
| versatilidad | `ganadas / 2` | Δ = 1/2 |

Un eje cuyo estado es una **razón entre dos mediciones** no se mueve 1/N por paso: se mueve
`estado/N`, porque la razón escala. Es exactamente la clase de error que R126 existe para impedir, y
ocurrió **mientras se escribía el documento que define R126**. Queda anotado.

### D2 · el eje de capacidad no puede demostrar lo que mueve

```bash
.venv/Scripts/python.exe -c "import json;v=json.load(open('examples/eje-capacidad-v87.json'))['valores'];print(v['solo_tejido'],v['discordantes'],v['p'])"
# 3 8 0.7265625
```

| | valor |
| --- | ---: |
| tejido gana solo | 3 de 8 |
| p bilateral | **0,7266** |
| p mínimo alcanzable con n=8 | **0,0352** (7 de 8) |
| puntos que movió en la ronda 87 | **−0,42** |

El eje movió **0,42 puntos** y su instrumento no distingue eso de cero. Es la lección del
[ADR 0097](../adr/0097-latency-resolution-ceiling.md) —Δ mínima 30,4 ms— sin aplicar a los ejes.

### D3 · dos cifras para el mismo concepto

| artefacto | definición | estado | `superado_por` |
| --- | --- | ---: | --- |
| `eje-cobertura-v86.json` | `sintesis_por_tipo` (R113) | **0,441031** | `null` |
| `eje-cobertura-coste-v87.json` | `seleccion` | **0,410737** | `null` |

Diferencia: `0,030294` de estado = **0,1212 puntos** de capacidad. La fórmula lee la favorable, y
**ninguno de los dos declara estar superado**. `verify.sh` persigue esta misma contradicción en
cualquier otro sitio (paso 16).

### D4 · 360 generaciones sin correr, con los bancos ya hechos

```bash
for f in composicion-bancos-v87 banco-creatividad-v86; do .venv/Scripts/python.exe -c "import json,sys;print(sys.argv[1], json.load(open('examples/'+sys.argv[1]+'.json'))['medido'])" $f; done
# composicion-bancos-v87 False
# banco-creatividad-v86 False
```

| hueco | generaciones | bancos |
| --- | ---: | --- |
| composición sobre banco componible | **240** (40 × 6) | sellados, 0 no componibles |
| creatividad | **120** (20 × 6) | sellado, sello reproducible |

**Los bancos están hechos y auditados.** Lo único que falta es generar las respuestas. Es el trabajo
más barato del proyecto y lleva dos rondas sin hacerse.

### D5 · la versatilidad no la bloquea solo el hardware

`eje-versatilidad-v87.json` → `estado: 0.0`, `ganadas: []`. La fórmula es
`categorías ganadas / 2`. Con los dos bancos componibles ya sellados, **una victoria en `matematicas`
o `razonamiento` la sube de 0,0000 a 0,5000 = +1,00 punto sin comprar hardware**. La versatilidad
cuelga de la composición desde la ronda 82 y no se había dicho.

### D6 · no existe la infraestructura de proceso

```bash
ls scripts/preflight.sh scripts/gate-worktree.sh scripts/push-lock.sh scripts/check-fase.py
# los cuatro: No such file or directory
```

El coste medido en la ronda 87: **un push por ticket, 25–45 min cada uno**. Con 60 tickets son
**25–45 h de espera**.

## 3 · La aritmética que hay que tener en la cabeza

| eje | peso | 1 paso | puntos |
| --- | ---: | --- | ---: |
| capacidad | 0,06 | 1 de 8 discordantes | **0,75** |
| cobertura | 0,04 | 1 tarea de 43 resueltas | **0,04** |
| versatilidad | 0,02 | 1 de 2 categorías | **1,00** |

**Un paso de versatilidad (1,00) vale más que uno de capacidad (0,75) y que 25 de cobertura (1,00).**
Si `matematicas` gana, la cifra sube **1,00 punto de golpe** y R38 se queda a otro 1,00.

Y el techo, si los tres ejes llegaran a 1,0:

| eje | techo |
| --- | ---: |
| capacidad | +3,7500 |
| cobertura | +2,2359 |
| versatilidad | +2,0000 |
| **total** | **+7,99** |

**R38 sí es alcanzable con los ejes** — pero solo subiendo los tres a la vez. Un paso mínimo en cada
uno da 1,79 y no llega. Esa es la distinción que R126 §4 obliga a escribir.

## 4 · Las cuatro predicciones, declaradas antes de medir

| # | predicción | criterio de falsación |
| --- | --- | --- |
| **P1** | `preflight.sh` termina en **< 90 s** en régimen caliente | >180 s → el preflight no sirve y se rediseña |
| **P2** | con banco componible, **≥1** categoría da `síntesis > selección` | **0** categorías → la composición por pasos se falsa **por segunda vez**, ahora con las condiciones correctas, y el cuello pasa al pool |
| **P3** | la versatilidad sube de **0,0000 a 0,5000** | se queda en 0 → ni la composición ni la suma dan victorias en esos dos dominios |
| **P4** | creatividad: el tejido llega a **≥0,70 en ≥3 de 20** tareas | **0 de 20** → el cero **no era del banco** y el cuello es el tejido |

**P2 y P3 no son independientes.** Si P2 se cumple, P3 se cumple en el mismo acto: la victoria que
sube la versatilidad **es** la categoría donde la composición gana. Declararlo ahora evita presentar
después como dos hallazgos lo que es uno solo.

## 5 · Lo que esta ronda se propone mover

| eje | hoy | palanca |
| --- | ---: | --- |
| capacidad | 0,3750 | **no se mueve**: su instrumento no puede probarlo (D2) |
| cobertura | 0,4410 | nada; **se unifica la cifra** (D3) |
| coherencia | retirada | nada |
| versatilidad | 0,0000 | **la composición** (D5, P3) |

Y una cifra que **puede** bajar: si la cobertura se unifica a la definición que no conviene, el eje
pasa de 0,4410 a 0,4107 y la capacidad baja **0,12 puntos**. Se publica igual (R123 §2).
