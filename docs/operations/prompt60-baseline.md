# Baseline del prompt 60 — el estado antes de tocar nada

> Ticket 1. Salidas literales, sin adornar. Si alguna de estas cifras se mueve durante el prompt, la
> medición que la cite deja de valer.

## El estado físico

```text
$ git log --oneline -3
dbde23f (HEAD -> main, origin/main, origin/HEAD) docs: el veredicto refleja que el ticket 33 se ejecuto
1db136d (tag: v3.8.0-rc1) release: v3.8.0-rc1 -- la NCM medida, dos hipotesis arriba y cinco abajo
6caee3c release: veredicto de volumen y ADR 0037 -- Fase 0 = 4/4, Fase 1 = 7/7 (11/33)

$ git status --porcelain
(vacío)

$ git rev-list -n1 v3.8.0-rc1
1db136dae6aedeed384059adeddaa43aa7f13a11

$ git rev-parse HEAD origin/main
dbde23fc6c0fa8aff9531fb12bec637cdef46031
dbde23fc6c0fa8aff9531fb12bec637cdef46031
```

**El tag NO está sobre `HEAD`, y es correcto.** Está sobre `1db136d`, que es el commit de release; el
commit posterior (`dbde23f`) sólo actualiza el veredicto de volumen para reflejar que el tag se creó.
`tag-release.sh` exigió árbol limpio y `HEAD == origin/main` en el momento de etiquetar, y esas dos
condiciones se cumplieron sobre `1db136d`.

## El recuento

```text
$ bash scripts/count-tests.sh
  version               3.8.0-rc1
  rust_tests            1247
  python_tests          749
  verify_steps          20
  docs_count            214
  adr_count             38
```

Los cinco números coinciden con lo que publicó el prompt 59. `check_metrics.py` y
`check_versions.py` devuelven **exit 0**, es decir: la cadena de versión cierra con el sufijo
`-rc1`, que era el defecto corregido en el ticket 33 del prompt anterior.

```text
$ bash scripts/verify.sh
EXIT=0
TODO EN VERDE — plano de datos (Python) y plano de control (Rust) verificados
la rama puede publicarse (hook pre-push satisfecho)
```

20 de 20 pasos.

## Las dos cifras de la Fase 1, re-medidas

### Federada

```text
$ python scripts/measure-ncm-federated.py
  texto      123662 B
  residuo     48903 B   ahorro  60.45 %
reconstruccion exacta en la muestra de 200 posiciones: 16/16 documentos
VEREDICTO: la hipotesis SE CUMPLE
```

**60,45 %** — idéntico al publicado. Tolerancia pedida: ±0,1. Desviación: **0,00**.

### Tokenizador de código

```text
$ python scripts/measure-ncm-code-tokenizer.py
tokens BPE: 260446
  estricto  grupos 155457  reduccion  40.31 %  longitud media 1.68  de uno 101970
  relajado  grupos  79744  reduccion  69.38 %  longitud media 3.27  de uno 3
mejor variante: relajado con 69.38 % (umbral 25 %)
VEREDICTO: la hipotesis SE CUMPLE
```

**40,31 %** en la variante estricta — idéntico. Tolerancia pedida: ±0,5. Desviación: **0,00**.

## Una discrepancia de vocabulario que no es una discrepancia de cifra

El script imprime `mejor variante: relajado con 69.38 %` porque elige el mínimo número de grupos, y
la relajada agrupa más. **Esa no es la cifra que se publica.** La cifra del ticket 8 es la de la
variante **estricta** (40,31 %), porque es la única que se reconstruye sin pérdida; la relajada
supone un decodificador que corrija un fallo por grupo, y ese decodificador no existe.

Se anota aquí porque quien lea sólo la última línea del script creerá que se publicó un 69,38 %. Se
publicó un 40,31 %, y `docs/benchmarks/ncm-code-tokenizer.md` lo dice con la tabla al lado.

## Las premisas del prompt, comprobadas una a una

| Premisa | Cómo se comprobó | Resultado |
| --- | --- | --- |
| `HEAD == origin/main` | `git rev-parse` | **cierto**: los dos `dbde23f` |
| tag `v3.8.0-rc1` sobre `1db136d` | `git rev-list -n1` | **cierto** |
| 1247 Rust + 749 Python | `count-tests.sh` | **cierto** |
| 214 docs, 38 ADR | `count-tests.sh` | **cierto** |
| `verify.sh` 20/20 | ejecución | **cierto**, exit 0 |
| `check_metrics.py` admite sufijos | exit code con `3.8.0-rc1` | **cierto**, exit 0 |
| `PoliticaDeRepartoConReferencia` existe | `git grep` en `tests/four_metrics.rs:49` | **cierto** |
| `PoliticaDeRepartoConFallback` existe | `git grep` en `tests/four_metrics.rs:2369` | **cierto** |
| `utility_matching` existe | `git grep` en `emergence.rs:70` | **cierto** |
| El empate cuenta como medio | `fallback_policy.rs:70` | **cierto**: `Beta(aciertos + empates/2 + 1, …)` |

Ninguna premisa del prompt 60 es falsa a día de hoy.

## Lo que falta, y es el trabajo

De los 33 tickets del prompt 59 están cerrados **14**: Fase 0 (4), Fase 1 (7) y los tres de cierre
(31, 32, 33). Quedan abiertos:

| Bloque | Tickets | Estado |
| --- | --- | --- |
| Fase 4 (validación) | 29 (A/B intercalado), 30 (stress 1000) | **abiertos**, se cierran aquí |
| Fase 2 (inventos) | 12–21, diez inventos | **abiertos** |
| Fase 3 (papers) | 22–28, siete papers | **abiertos** |

**14 + 5 tickets de la Fase 0 de este prompt = 19**, que es exactamente el umbral de `v3.8.0`. La
cuenta no es retórica: por eso la Fase 0 es bloqueante y va primero.
