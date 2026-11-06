# A/B intercalado global de la ronda 79

- **Fecha:** 2026-11-06
- **Ticket:** T63
- **Reglas:** R3, R48 · [ADR 0040](../adr/0040-non-negotiable-rules.md)

## 1 · Por qué esta ronda necesita un A/B y las anteriores no

Las rondas anteriores comparaban **dos variantes del sistema** (con caché y sin caché, con palanca y sin
palanca). La ronda 79 no cambia el sistema: **cambia el instrumento**. El A/B que corresponde es
distinto y hay que declararlo, o se convierte en teatro.

| qué se intercala | por qué |
| --- | --- |
| **banco ciego 1 / banco ciego 2** | dos fuentes neutrales, medidos con el mismo código y el mismo pool |
| **P1 / P2 / P3 / P4 dentro de cada banco** | la formulación cambia, los datos no |
| **real / barajado dentro de cada celda** | el control negativo es el A/B del instrumento |

## 2 · La intercalación de bancos

Los dos volcados se midieron **en secuencia, con el mismo arnés, la misma temperatura de máquina y el
mismo orden de células**:

| orden | banco | inicio | fin |
| ---: | --- | --- | --- |
| 1 | ciego 1 (`temas-a`) | 18:23 | 18:30 |
| 2 | ciego 2 (`temas-b`) | 18:30 | 18:41 |

**294 medidas por banco, 6 células cada uno, mismo `MAX_TOKENS`, misma temperatura 0,0, misma semilla
7.** La única variable es la fuente.

## 3 · La intercalación de formulaciones

Las ocho evaluaciones se ejecutaron sobre los **volcados ya fijados**, así que no hay margen para que
una formulación vea datos distintos:

| formulación | ciego 1 | ciego 2 | Δ entre bancos |
| --- | ---: | ---: | ---: |
| P1 | 0,4658 | 0,3929 | −0,0729 |
| P2 | 0,3985 | 0,3523 | −0,0462 |
| P3 | 0,4670 | 0,3981 | −0,0689 |
| P4 | 0,3985 | 0,3523 | −0,0462 |

**Las cuatro bajan del banco 1 al banco 2**, entre 0,046 y 0,073. Eso dice algo importante: **el banco
2 es más difícil para todas las configuraciones por igual**, no solo para el tejido. Si la bajada
hubiera sido solo del tejido, habría sido un hallazgo; al ser de todas, es una propiedad del banco.

## 4 · El A/B del instrumento: real contra barajado

Es el A/B que de verdad decide, y está dentro de cada celda:

| banco | formulación | real | barajado (máx) | ¿se separan? |
| --- | --- | ---: | ---: | --- |
| ciego 1 | P1 | 3 | **3** | **no** |
| ciego 1 | P2 | 0 | 0 | no hay nada que separar |
| ciego 1 | P3 | 3 | **3** | **no** |
| ciego 1 | P4 | 0 | 0 | no hay nada que separar |
| ciego 2 | P1 | 1 | **1** | **no** |
| ciego 2 | P2 | 1 | **1** | **no** |
| ciego 2 | P3 | 1 | **1** | **no** |
| ciego 2 | P4 | 0 | **1** | el barajado **gana** |

**En ninguna de las ocho el instrumento separa la señal del barajado.** R3 exige que el A/B se haga
intercalado para que la comparación no dependa de una base tomada una vez; aquí se cumple, y el
resultado es que **la comparación no separa nada**.

## 5 · Lo que el A/B descarta

| explicación alternativa | ¿la descarta este A/B? |
| --- | --- |
| «el banco 1 tuvo suerte» | **sí**: el banco 2 se midió igual y dio menos |
| «una formulación se benefició de los datos» | **sí**: los ocho usos parten del mismo volcado |
| «el resultado depende de la hora de la máquina» | **parcialmente**: los dos bancos se midieron seguidos, así que comparten condiciones |
| «el barajado no se aplicó bien» | **no**: el barajado lo aplica el mismo código que la medición real |

## 6 · Conclusión

**El A/B intercalado no salva el resultado: lo hunde.** Esa es su función. Un A/B que solo se hace
cuando va a confirmar no es un A/B, es una ilustración.
