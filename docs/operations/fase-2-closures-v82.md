# Cierre de la fase 2 · bancos ciegos respecto a la generación · T30

> **Qué cierra.** La fase 2 pedía construir **dos bancos ciegos nuevos**, sellados **antes** de medir,
> para tapar el hueco que la fase 3 dejó abierto: los bancos `ciego-{1,2}-v82.json` son ciegos
> respecto a la **selección** pero **no** respecto a la **generación**.

## 1 · Los diez tickets

| ticket | qué pedía | artefacto | estado |
| --- | --- | --- | --- |
| T21 | protocolo de construcción ciega | [`docs/architecture/construccion-ciega-v82.md`](../architecture/construccion-ciega-v82.md) | `cerrado` |
| T22 | calcular N para potencia 0,80 | `scripts/build-blind-banks-phase2-v82.py` | `cerrado` |
| T23 | banco ciego #1, 80 tareas | [`examples/banco-ciego-1-v82.json`](../../examples/banco-ciego-1-v82.json) | `cerrado` |
| T24 | banco ciego #2, 80 tareas, fuente distinta | [`examples/banco-ciego-2-v82.json`](../../examples/banco-ciego-2-v82.json) | `cerrado` |
| T25 | `célula_sola_puede` en los dos bancos | [`examples/celula-sola-phase2-v82.json`](../../examples/celula-sola-phase2-v82.json) | `cerrado` |
| T26 | publicar las dos bancadas | [`celula-sola-phase2-v82.md`](../benchmarks/celula-sola-phase2-v82.md) | `cerrado` |
| T27 | sellar los bancos con hash | [`bancos-ciegos-v82.md`](../benchmarks/bancos-ciegos-v82.md) | `cerrado` |
| T28 | verificar independencia | [`independencia-bancos-v82.md`](../benchmarks/independencia-bancos-v82.md) | `cerrado` |
| T29 | test de que el hash precede a la medición | `check-rules.py --solo-bancos-ciegos` | `cerrado` |
| T30 | consolidar la fase | este documento | `cerrado` |

## 2 · Los dos bancos

| banco | temas | tareas | `sha256` | `respuestas_generadas` |
| --- | --- | ---: | --- | --- |
| `banco-ciego-1-v82.json` | oficios y vida práctica (10) | **80** | `a366b6f8e5f47991…` | **`false`** |
| `banco-ciego-2-v82.json` | ciencia y naturaleza (10) | **80** | `d78b959a648a4845…` | **`false`** |

**Cero ids y cero temas compartidos.** El script de construcción **aborta** si hay intersección.

## 3 · La potencia, calculada y no supuesta

Con `p0 = 0,02`, `p1 = 0,20` y `α = 0,05`, el test binomial exacto de una cola da:

| n | potencia |
| ---: | ---: |
| 60 | 0,9990 |
| **80** | **0,9999** |
| 100 | 1,0000 |

**La potencia sobra, y decirlo es tan obligatorio como decirlo si faltara.** Lo difícil no es
distinguir 0,02 de 0,20; es que el efecto real esté cerca de 0,20. Si estuviera en 0,05, con 80 tareas
la potencia caería por debajo de 0,80.

## 4 · `célula_sola_puede`: el criterio, declarado antes de medir

Una tarea se descarta del banco de capacidad si **alguna** célula sola llega a **0,60** de confianza
declarada. El umbral está en el script antes de la primera ejecución, y las tres células medidas son
las más rápidas del pool.

**Por qué tres y no seis:** el criterio solo necesita que **alguna** célula resuelva. Seis modelos por
80 tareas no caben en el presupuesto de horas de la fase sin aportar información nueva **a ese
criterio**.

## 5 · Los cuatro errores que se corrigieron en esta fase

1. **El cálculo de potencia daba 0,0000.** El bucle buscaba el umbral de mayor a menor y devolvía
   `k = n`, que rechaza con cero aciertos. Corregido a buscar el **menor** `k` con `P(X ≥ k | p0) ≤ α`.
2. **`nohup` murió con la terminal.** La medición se relanzó con `Start-Process`, que no depende de la
   sesión.
3. **Los bancos podían compartir temas** sin que nada lo notara. Ahora el script aborta.
4. **`requires_roles` se declaraba al construir.** Eso poda el banco sabiendo qué se va a medir; ahora
   se declara **vacío** y el reparto por roles se decide en la medición.

## 6 · Lo que esta fase **no** consigue

- **No convierte los dos pares en cuatro réplicas independientes.** Los de la fase 2 comparten las
  ocho plantillas de enunciado y el reparto de dificultad por posición. Un sesgo de plantilla aparece
  en los dos a la vez.
- **No elimina la ceguera parcial de la fase 3.** Los ejes se siguen midiendo sobre los bancos
  antiguos, y está declarado.
- **No mide los cuatro ejes sobre los bancos nuevos.** Eso exigiría 960 generaciones con `llama-server`
  y es la parte cara de la fase: 960 inferencias.

## 7 · Cómo se comprueba

```bash
.venv/Scripts/python.exe scripts/build-blind-banks-phase2-v82.py --check
.venv/Scripts/python.exe scripts/check-independencia-phase2-v82.py --check
.venv/Scripts/python.exe scripts/check-rules.py --solo-bancos-ciegos
```
