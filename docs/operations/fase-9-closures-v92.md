# Fase 9 · cierre · techo, hardware y release

> **Ronda 92** · tickets **T77–T84** · 8 tickets · **0 generaciones**
> Release **`v4.3.10`** (parche) · capacidad **68,23** · R38 **no cumple**

| ticket | estado | artefacto | qué deja |
| --- | --- | --- | --- |
| **T77** | cerrado | docs/operations/techo-v92.md | el techo recalculado: margen 31,77, alcanzable 19,43 |
| **T78** | cerrado | docs/operations/techo-v92.md | la condición A en **3 de 4**; la que falta es la capacidad (§5) |
| **T79** | cerrado | docs/operations/techo-v92.md | **no comprar**: 19,43 puntos sin gastar frente a 3,33 por una máquina |
| **T80** | cerrado | docs/operations/techo-v92.md | puntos por dólar **no se calcula**: no hay candidato, y se dice por qué |
| **T81** | cerrado | examples/capacity-delta-v92.json | R38, R90 y R103 contra la base 68,92 |
| **T82** | cerrado | docs/adr/0197-release-decision.md | **`v4.3.10`**, con las siete predicciones contrastadas |
| **T83** | cerrado | docs/operations/prompt92-final.md | el bloque de cierre y el recuento de los 84 |
| **T84** | cerrado | Cargo.toml | la versión `4.3.10`, la cascada y el tag |

## 1 · T81 · Las tres cifras de release, juntas

| cifra | valor |
| --- | ---: |
| capacidad al abrir la ronda (`v4.3.9`) | **63,46** |
| capacidad al cerrar | **68,23** |
| **Δ frente al release anterior** (R90, R103) | **+4,77** |
| base de R38 | **68,92** |
| **Δ frente a la base de R38** | **−0,69** |
| objetivo de la `v4.4.0` | **70,92** |
| **falta** | **2,69** |

**Las dos cifras del Δ se publican juntas porque miden cosas distintas**: `+4,77` dice cuánto mejoró
el sistema desde la `v4.3.9`; `−0,69` dice cuánto le falta para la base. **Un release que sube 4,77 y
sigue por debajo de la base no es un minor**, es una recuperación parcial.

## 2 · T77 · El techo

| | ronda 91 | **ronda 92** |
| --- | ---: | ---: |
| capacidad | 63,46 | **68,23** |
| margen total | 36,54 | **31,77** |
| alcanzable sin hardware ni instrumento roto | — | **19,43** |

**El techo sigue siendo 100** y lo que bajó fue el margen, que es lo correcto: se cobraron 4,77 puntos
reales y con ellos se cerró margen. **`latencia_p50` queda saturado** (1,0000 con 987,9 ms frente a
una meta de 1 430) y sale del tablero de palancas.

## 3 · T78 y T79 · La condición A y la decisión de hardware

| parte | requisito | medido | ¿cumple? |
| --- | --- | ---: | :---: |
| capacidad | ≥ 80 % | **68,23** | **no** |
| motor | 14 de 14 | 14 de 14 | sí |
| transportes | 5 | 5 | sí |
| cascada | operativa | 4 ítems a 1,0000 | sí |

**3 de 4.** **No se compra hardware**: comprar `nodos_fisicos` (3,33 puntos) llevaría la capacidad a
**71,56**, todavía por debajo del 80 que la condición A exige. Y los dos bloqueos de software más
caros —`tareas_compuestas_resueltas` 3,89 y `capacidad_solo_tejido` 3,75— **no necesitan máquina**.

**19,43 puntos alcanzables sin gastar un euro** frente a **3,33** por una segunda máquina: el 17 %.

## 4 · T82 · El release

**`v4.3.10`**, un parche con la cifra publicada (R87, R147). ADR 0197.

No se han movido umbrales, no se ha re-medido ninguna falsación (R14), no se ha debilitado la puerta y
no se ha rellenado ningún hueco con un número.

## 5 · T84 · La cascada y el tag

```bash
git add -A
bash scripts/count-tests.sh
.venv/Scripts/python.exe scripts/build-corpus-split.py
.venv/Scripts/python.exe scripts/sync_metrics.py
.venv/Scripts/python.exe scripts/check_metrics.py
.venv/Scripts/python.exe scripts/check_versions.py     # 4.3.10 en los seis sitios
bash scripts/tag-release.sh v4.3.10
```

**El orden importa**: la cascada va **después del último `.md`**, y el tag **después** de la cascada y
de la puerta. Un tag sin `verify.sh` volvió a dejar cuatro tests rojos en `main` en la `v3.9.0-rc1`, y
no se repite.

## 6 · El bloque de cierre

```
[HECATE v4.3.10 — 84/84 (84 cerrados, 0 falsados como ticket, 0 propuesta_con_ADR, 0 prohibidos)
 PREMISA: superioridad por construccion (suma + intersticio) — VIVA
 DIVERGENCIA CERRADA: el banco mandaba instruccion y el producto no (3,07x en tokens) — R149
   instruccion: "Responde de forma breve y directa." sha256 ee21afed | sitio unico SI | /health la publica SI
 PALANCA CABLEADA: latencia + tokens + throughput — R150/R151
   test de extremo a extremo: crates/.../tests/instruccion_generacion.rs [verde] | negativo [verde]
 TOKENS: 62,12 -> 28,60 (P1 <= 20: FALSADA) | latencia: 10657,3 -> 987,9 ms (P3 >= 0,59: 1,0000 CUMPLIDA)
 THROUGHPUT: 0,2350 -> 0,0138 (P4 >= 0,47: FALSADA) | identidad con latencia [cuadra, 138/140 en 15 %]
 CALIDAD CON EL CONTRATO NUEVO: 0,5049 (P5 0,46 +/- 0,05: FALSADA) | tareas que pierden: 11 de 20
 CONTRATO COHERENTE: 25 items, 2 con contrato viejo (R152) | sub-totales [publicados]
 EJES: capacidad 0,3750 | cobertura 0,6714 (vuelve: NO) | coherencia 0,3750 (fuera) | versatilidad 0,0000
 CAPACIDAD: 68,23 % (base 68,92) delta -0,69 — R38 [no cumple] — P6 FALSADA
 TECHO: margen 31,77, alcanzable 19,43 (R147) | HARDWARE: [no comprar] — condicion A en 3 de 4
 PROCESO: 84 tickets en 10 commits / 10 pushes | preflight 3,5 s | traspaso 0/0
 PAPER: v5 | HARDWARE ESTIMADO: 6-8 semanas si se compra | BACKLOG: 8/15]
```
