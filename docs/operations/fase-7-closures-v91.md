# Fase 7 · cierre y release (T72–T78)

> Cierra la ronda 91. **P6 se falsa y el release es un parche**: `v4.3.9`. R38 no se mueve.

## 0 · Lo que esta fase decide

| | |
| --- | --- |
| capacidad al cerrar | **63,46** |
| base de R38 | **68,92** |
| **Δ** | **−5,46** |
| R38 exige | **≥ +2,00** |
| **release** | **`v4.3.9`** (patch) |

## 1 · T72 · contraste de P6

**P6 pedía `≥ +2,00` sobre 68,92. Da −5,46. Se falsa.**

$$\Delta = 63{,}46 - 68{,}92 = -5{,}46$$

No hay ambigüedad que discutir: el criterio era numérico y el número es negativo.

## 2 · T73 · `check-capacity-delta.py --json` (R38 + R90 + R103)

```json
{"capacidad_vigente": 63.46, "capacidad_con_umbrales_base": 56.55,
 "linea_base": 64.74, "delta_sistema": -8.19, "minimo": 2.0, "cumple": false}
```

| regla | qué compara | valor |
| --- | --- | ---: |
| **R38** | Δ sobre la base `68,92` | **−5,46** · no cumple |
| **R90** | Δ sobre el release anterior `69,85` | **−6,39** |
| **R103** | Δ sobre la línea base de `v4.1.0` `64,74` (umbrales base) | **−8,19** |

Las tres son negativas, y **las tres se publican** (R11). R90 exige el contraste «contra el release
anterior con cambio real»: el cambio es real —se retiró un eje y se cobraron dos ítems— y la cifra
baja.

## 3 · T74 · ADR 0191 — la decisión de release

`docs/adr/0191-release-decision.md`. Contiene las tres correcciones con su precio, las siete
predicciones contrastadas, lo que no se movió y la deuda nombrada con su cifra.

**Por qué patch y no minor:** R38 pide +2,00 y hay −5,46. Emitir `v4.4.0` sería «un release con la
cifra que conviene» (R87).

## 4 · T75 · `docs/operations/prompt91-final.md`

Las siete predicciones con su veredicto, los 78 tickets por fase, los cuatro defectos de instrumento y
lo que no se movió.

**Tres predicciones cumplen (P1, P4, P7) y cuatro se falsan (P2, P3, P5, P6)**, cada falsada con su
tabla (R108).

## 5 · T76 · la cascada del corpus

En el orden que exige el repo, **después del último `.md`**:

```bash
git add -A
bash scripts/count-tests.sh            # docs_count 788 · rust 1413 · python 927
.venv/Scripts/python.exe scripts/build-corpus-split.py
.venv/Scripts/python.exe scripts/sync_metrics.py
.venv/Scripts/python.exe scripts/check_metrics.py
```

**Y una trampa que costó un ciclo:** el CHANGELOG tiene que traer la sección `[4.3.9]` **antes** de
correr el preflight, o `check_metrics` falla con *«un CHANGELOG adelantado anuncia una versión que
nadie ha publicado»* — salvo que ya esté publicada, que es el caso. El orden es: subir la versión,
**añadir la entrada del CHANGELOG**, y entonces la cascada.

## 6 · T77 · la versión y el tag

| fichero | valor |
| --- | --- |
| `Cargo.toml` (`[workspace.package] version`) | **4.3.9** |
| `pyproject.toml` | la deriva de `Cargo.toml` |
| `CITATION.cff` | **4.3.9** |
| `CHANGELOG.md` | sección `[4.3.9]` |

`scripts/check_versions.py` en verde. El tag lo emite `scripts/tag-release.sh`, que **no toma
argumento de versión**: la deriva de `Cargo.toml` y se niega a etiquetar un árbol sucio o un commit
que no esté en `origin/main` (R4, R5).

## 7 · T78 · la puerta sobre el commit del tag

La puerta corre **en un worktree sobre el commit** (R122), no sobre el árbol de trabajo, y solo cuenta
si el log acaba en `[127/127]` **y** verde (R110).

> **La lección que esta ronda no repite:** la `v3.9.0-rc1` se etiquetó sin volver a pasar `verify.sh`
> y dejó cuatro tests rojos en `main`. Un tag sin puerta no es un release: es una promesa.

## 8 · Lo que la ronda deja

```
[HECATE v4.3.9 — 78/78 (77 cerrados, 1 propuesta_con_ADR, 0 prohibidos)
 CAPACIDAD: 63,46 % (base R38 68,92) delta -5,46 — R38 NO cumple
 SIETE PREDICCIONES: 3 cumplen (P1, P4, P7) · 4 se falsan (P2, P3, P5, P6)
 CORRECCIONES: cobertura -2,6856 · latencia+tokens -3,6992 · total -6,38
 TECHO: +7,72 hacia arriba, porque el suelo bajo
 HARDWARE: esperar, a 23,45 puntos de la condicion 1
 DEUDA NOMBRADA: 7,47 puntos a una linea de codigo en ingress.rs
 REGLAS: 148 · 7 nuevas · 7 gobiernan · 0 no
 BACKLOG: 6 de 15 · HUERFANOS: 0 · ETIQUETAS HUMANAS: 0 de 21
 PROCESO: 7 commits / 7 pushes · preflight 3-9 s · traspaso 0/0
 GENERACIONES: 1 288 ejecutadas + 244 declaradas]
```

## 9 · Lo que esta fase deja dicho

1. **Un criterio numérico no admite interpretación.** P6 era `≥ +2,00` y da `−5,46`. El release es el
   que sale de la aritmética, no el que se prefiere.
2. **El CHANGELOG va antes de la cascada**, no después. Es la misma clase de orden que
   `docs_count` → `sync_metrics` → `check_metrics`, con un paso más que no está escrito en ninguna
   parte y que la puerta descubre por ti.
3. **Un tag es un commit con la puerta pasada encima**, no una etiqueta que se pone al final.
