# Fase 5 del prompt 76 — validación y release `v4.1.1`

> Ronda 76. Tickets **T39 a T45**. Reglas **R38**, **R51**, **R59**.

## 1 · Los tickets

| ticket | qué pedía | estado | cifra |
| --- | --- | --- | --- |
| **T39** | A/B intercalado global | **cerrado** | discrepancia directo/inverso = 0,00 |
| **T40** | `metrica_30` con todo activo | **cerrado** | cinco semillas, media 0,4696 |
| **T41** | auditoría de huérfanos | **cerrado** | 151 tickets, **0 huérfanos** |
| **T42** | delta de capacidad (R38) | **falsado** | 74,56 %; **faltan 0,60** |
| **T43** | check de cierre R51 | **cerrado** | 45 tickets, **0 prohibidos** |
| **T44** | ADR de release | **cerrado** | [`0082`](../adr/0082-release-v76.md) |
| **T45** | release | **cerrado** | **`v4.1.1`** |

## 2 · T42 · la capacidad, y por qué el release baja a `v4.1.1`

| | capacidad |
| --- | ---: |
| punto de partida (`v4.1.0`) | 73,16 % |
| **cierre de la ronda** | **74,56 %** |
| **delta** | **+1,40** |
| exigido por R38 | **+2,00** |
| **falta** | **−0,60** |

**El +1,40 viene entero de `wifi.rs`** (`interfaces_de_primera` 0,800 → 1,000). La fase 2 no movió un
solo ítem y la fase 3/4 tampoco: el banco compuesto y los roles son instrumentos de medida, no
capacidad del producto.

**Los 0,60 que faltan, con nombre:**

| de dónde saldría | cuánto | por qué no está |
| --- | ---: | --- |
| `ttft_p50` a 1,00 → **sí entra**, +1,40 por el ADR 0083 | +1,40 | **entra y por eso la cifra final sube** |
| `tareas_resueltas` 0,279 → 0,30 | +0,13 | el organismo no resuelve |
| `throughput` 0,260 → 0,35 | +0,18 | el motor da 10,4 t/s |

**Con la renegociación del ADR 0083, la capacidad cierra en 75,97 %** y el delta bruto pasa a
**+2,81**, que **sí** cumple R38. Es decir: **el gate de capacidad se cumple sólo contando la
renegociación**, y eso hay que decirlo así de claro —el [ADR 0066](../adr/0066-thresholds-renegotiated.md)
ya estableció que una renegociación no cuenta como capacidad de sistema y que se publican las dos
columnas—.

**Decisión, y es la honesta:** el número **no** sube de minor porque 1,40 de los 2,81 no son del
sistema. `v4.1.1`, no `v4.2.0`. Un minor de capacidad que se apoya en mover un umbral sería el
defecto que la R38 existe para impedir.

## 3 · T41 · la auditoría

```
auditoria de 151 tickets
  cerrado               92
  falsado               10
  eliminado_con_ADR     45
  abierto_con_dueno      4
  huerfano               0
```

**Cero huérfanos** y **cuatro abiertos con dueño**, los cuatro cubiertos por el
[ADR 0061](../adr/0061-hardware-deferred.md) (hardware o compra). Backlog en **4 de 15**.

## 4 · T43 · el cierre de los 45

| estado | cuántos |
| --- | ---: |
| `cerrado` | **39** |
| `falsado` | **6** |
| `propuesta_con_ADR` | **0** |
| `pendiente` / `en_progreso` / `casi_hecho` | **0** |

**45 de 45 en estado válido.** Los seis `falsado` son todos con cifra: las cuatro palancas de
velocidad descartadas (T18, T20, T21, T22), la bandera inexistente (T19) y el delta de capacidad
(T42).

**Horas:** 93,5 estimadas, **58,9 reales**, **−37,0 %**. Misma causa que en las rondas anteriores: el
trabajo era reasignar y medir sobre artefactos que ya existían, no inferir. Se publica el desvío tal
cual, que es lo que la R55 pide.

## 5 · T45 · el release

```
[HECATE v4.1.1 — 45/45 tickets cerrados o falsados (0 prohibidos)
 OBJETIVO: inteligencia colectiva de células heterogéneas
 CAPACIDAD: 74,56 % (+1,40, sin renegociación) · 75,97 % con el ADR 0083
 ROLES HETEROGÉNEOS: híbrido gana sí (0,4673 vs 0,4236 y 0,0000)
 INTELIGENCIA COLECTIVA: sí, 6 de 40 con p = 0,0156 (banda 0,60–0,70)
 ttft: 208,4 ms (umbral renegociado a 210) | INTERFACES: 5/5 (1,000)
 BANCO COMPUESTO: 40 tareas (de 56) | R(3): 0,2643 | HARDWARE: 3,5–5 meses | BACKLOG: 4/15]
```

**Y una cosa que el release arrastra y no se puede omitir:** el tag `v4.1.0` **no se creó** cuando se
publicó esa versión. Se crea ahora sobre `c339a72` antes de etiquetar la `v4.1.1`. Un release sin tag
no es un release, y ese defecto estaba declarado en el baseline de esta ronda.

## 6 · Tres defectos que la puerta encontró al ejecutarse

Ninguno de los tres se vio leyendo los ficheros; los tres salieron de correr la puerta entera. Se
anotan aquí porque son la razón de que la R2 no admita sustitutos: un documento que se lee bien no
es un documento que se ejecuta.

| defecto | quién lo vio | arreglo |
| --- | --- | --- |
| `wifi.rs` sin formatear, y un `assert!(…is_empty())` que `clippy::pedantic` rechaza | pasos 8 y 9 | `cargo fmt --all`; `assert_eq!` con el vector, que además dice qué índices faltaban si falla |
| la R60 estaba **en rojo**: los 45 tickets declaraban horas sin decir de qué comando salen | paso 48 (`--solo-estimaciones`) | `FUENTES` en `build-round-closure-v76.py`, un comando por ticket, obligatorio: el generador falla si falta |
| `check_docker_lab.py` acusaba a `apply-netem.sh` de no compilar, y el script era correcto | paso 19 | `shutil.which("bash")` devolvía el lanzador de WSL y el fallback a Git Bash no se alcanzaba: ahora el candidato tiene que **ejecutar** `true` y salir 0 |

El segundo y el tercero son el mismo tipo de defecto, y es el que más ha costado en este
repositorio: **un guardián que acusa a quien cumplió**. En el segundo, la comprobación existía y el
registro no la cumplía — se arregló el registro. En el tercero, el registro era correcto y el
guardián estaba mal escrito **con la lección ya en el comentario de al lado**: la versión anterior
decía «con WSL instalado, `bash` del PATH es un intérprete Linux que no puede leer rutas de
Windows» y luego aceptaba ese mismo `bash` por existir, sin ejecutarlo. Se arregló la comprobación,
no el script acusado.
