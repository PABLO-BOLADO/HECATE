# ADR 0072 · R53: un perfil no decide si no usa el mismo juez, la misma latencia y sin fuga

- **Estado:** aceptado
- **Fecha:** 2026-11-05
- **Corrige la raíz de:** [ADR 0042](0042-thesis-v39.md) (la falsación de `metrica_27_tesis`).
- **Evidencia:** `examples/expert-profiles-v3.json`, `examples/model-quality.json`,
  `docs/benchmarks/profile-correction-v75.md`.

## 1 · Los tres defectos, con su cifra

El ADR 0042 falsó una familia de políticas. La conclusión —«el routing por señal previa no bate a la
constante»— puede ser correcta, pero **los insumos no permitían afirmarla**, porque perfil y
evaluación no se midieron con el mismo instrumento:

| defecto | medido | por qué invalida la conclusión |
| --- | --- | --- |
| **juez distinto** | perfil con contención de tokens, evaluación con `EmbeddingJudge` | se comparan notas de dos jueces distintos: el `ADR 0034` ya declaró insuficiente el de contención |
| **latencia distinta** | perfil 5 691–13 225 ms, evaluación 902–2 278 ms → **factor 5,8×** | el término de coste del router se calibró con latencias que no son las de la evaluación |
| **sin control de fuga** | perfil ajustado con la matriz, evaluación con la misma matriz | el router «aprende» la respuesta que luego se le pide |

## 2 · La regla

**Un perfil que no use el mismo juez, la misma fuente de latencia y la misma partición que la
evaluación no puede usarse para decidir.** Tres condiciones, todas obligatorias:

1. **Mismo juez**: `sentence-transformers/all-MiniLM-L6-v2`, el mismo que usa el banco de 140 tareas.
2. **Misma latencia**: una sola fuente (`examples/model-quality.json`), mismo `max_tokens`, mismo
   arnés. Prohibido leer latencias de un fichero de perfil.
3. **Sin fuga**: scaler y clasificador ajustados **dentro del pliegue** (5-fold), con bootstrap 2000
   para el intervalo. Es el patrón que ya usa `measure-hidden-signal.py`.

## 3 · Por qué las tres y no dos de tres

Cada una sola basta para invalidar:

- **Sin el mismo juez**, la nota del perfil no es comparable con la de la evaluación, y un router que
  ordena por esa nota ordena por ruido.
- **Sin la misma latencia**, el router optimiza un coste que es 5,8× el real, y elige modelos que en
  la evaluación son lentos.
- **Sin control de fuga**, una ganancia del router puede ser memorización: un control negativo
  (barajar etiquetas) que **no** caiga a cero delata exactamente eso.

Las tres juntas son lo que hace que una ganancia signifique algo.

## 4 · Los tres resultados posibles de re-ejecutar `metrica_27`

El ticket T14 no promete un resultado; promete **medirlo**:

| resultado | qué significa |
| --- | --- |
| el organismo **gana** a la constante | la causa de la falsación era el instrumento, no la política |
| **sigue perdiendo** | el cuello es la política, no el perfil, y el ADR 0042 se refuerza |
| las 7 categorías **ordenan igual** | el pool no tiene diversidad real: especializar no aportaría |

Los tres cierran el ticket. **Ninguno se puede escribir antes de medir.**

## 5 · Comprobación

`python scripts/check-rules.py --solo-perfil` (paso 38). Falla si el perfil vigente no declara:

- `juez: EmbeddingJudge`
- `latencia_fuente: model-quality.json`
- `control_fuga: fold`

## 6 · Lo que este ADR **no** hace

- No declara que la tesis esté recuperada: eso es T14, y puede salir que no.
- No borra los perfiles v3: quedan como el instrumento defectuoso que fueron, con su cifra.
