# Acta de la fase 4 · el pool de 2 y la consulta adaptativa (T39–T50)

> **Ronda 90 · fase 4 de 8.** Doce tickets. Cero generaciones nuevas (R124): todo sale de
> `examples/emergence-raw-v2.json`, que ya guarda las 840 respuestas.

## 1 · Resumen

| | |
| --- | --- |
| tickets | **12** (T39–T50), todos `cerrado` |
| generaciones gastadas | **0** |
| commits | **1** |
| lo que se buscaba | que el tamaño de la consulta lo decidiera el tejido, no `CONSULTADAS = 3` |
| lo que se encontró | **el pool de dos es la mejora; la adaptatividad es un ajuste del 2 % sobre ella** |
| efecto sobre la capacidad | **ninguno**, y está medido por qué |

## 2 · La tabla de tickets

| ticket | estado | artefacto | qué es |
| --- | --- | --- | --- |
| **T39** · la tabla por `k` | `cerrado` | [`tabla-k-v90.md`](tabla-k-v90.md) | máximo en `k = 2`; a partir de ahí la curva **baja** |
| **T40** · contribución marginal | `cerrado` | [`contribucion-marginal-v90.md`](contribucion-marginal-v90.md) | dos aportan y cuatro arrastran; se **cita** la ronda 89 (R14) |
| **T41** · la señal de la consulta | `cerrado` | [`senal-consulta-v90.md`](senal-consulta-v90.md) | el acuerdo solo separa 8/140; se usa la confianza declarada |
| **T42** · la función, en el runtime | `cerrado` | [`consulta_adaptativa.py`](../../python/hecate/runtime/consulta_adaptativa.py) | `tamano_de_consulta(confianzas)`, umbral 0,87, techo 2 |
| **T43** · la tabla con la política | `cerrado` | [`tabla-k-adaptativa-v90.md`](tabla-k-adaptativa-v90.md) | 64 resueltas / 7 990 tokens; consulta 1 en 49 tareas y 2 en 91 |
| **T44** · la ablación que decide | `cerrado` | [`ablacion-adaptatividad-v90.md`](ablacion-adaptatividad-v90.md) | contra `k = 2` fijo: **+1 tarea, −7,3 % tokens** |
| **T45** · contraste de P4 | `cerrado` | [`contraste-p4-v90.md`](contraste-p4-v90.md) | **se cumple** (+7, −38,8 %) y **no distingue** |
| **T46** · el pool con roles | `cerrado` | [`pool-v90.json`](../../examples/pool-v90.json) | seis células, dos `activa`, tres reservas, una `retirada` |
| **T47** · robustez del pool de 2 | `cerrado` | [`robustez-pool2-v90.md`](robustez-pool2-v90.md) | perder `qwen2.5-3b` cuesta 13 tareas: es el contraste |
| **T48** · dos bancos ciegos | `cerrado` | [`dos-bancos-v90.md`](dos-bancos-v90.md) | el umbral 0,87 es el **único** máximo en los dos |
| **T49** · el artefacto agregado | `cerrado` | [`consulta-adaptativa-v90.json`](../../examples/consulta-adaptativa-v90.json) | tabla, barridos, ablación, atribución y bancos |
| **T50** · consolidar | `cerrado` | [`fase-4-closures-v90.md`](fase-4-closures-v90.md) | este acta |

## 3 · Los tres números que la fase produce

| magnitud | valor | resolución | se afirma |
| --- | ---: | --- | --- |
| tabla por `k`, máximo | **63** en `k = 2` | 1 tarea | sí: 63 vs 57 son 6 tareas |
| política adaptativa | **64** resueltas / **7 990** tokens | 1 tarea · 1 token | resueltas **no**, tokens **sí** |
| ablación contra `k = 2` fijo | **+1** tarea · **−7,3 %** tokens | ídem | ídem |

## 4 · La atribución, que es el resultado de la fase

| peldaño | Δ resueltas | Δ tokens |
| --- | ---: | ---: |
| pool de 6 → pool de 2 | **+10** | **−25 239** |
| pool de 2 → función | **+1** | **−625** |
| **total** | **+11** | **−25 864** |

**El 91 % de las resueltas y el 97,6 % de los tokens son del tamaño del pool.** La función aporta el
9 % y el 2,4 %. El §4 del prompt no separaba los dos y los presentaba como una sola cosa; medirlos
por peldaños los separa y deja el mérito donde está.

## 5 · Por qué la capacidad no se mueve

Los ítems que la fase toca y los que no:

| ítem | qué lee | ¿lo mueve esta fase? |
| --- | --- | --- |
| `tokens_por_tarea` | `policies-ab-v39.json` → tokens **entregados** | **no** |
| `latencia_p50` | `policies-ab-v39.json` → `p50_ms` | **no** |
| `cobertura_coste` | `eje-cobertura-v86.json` | **no** (es la fase 5, T51–T57) |
| `capacidad_solo_tejido` | `emergence-raw-v2.json` | **no** (fase 5, T56) |
| `tareas_compuestas_resueltas` | `collective-intelligence-v78-p1.json` | **no** |

El ahorro de 7,3 % es de **cómputo**: tokens que las células generan. `tokens_por_tarea` mide los
tokens que la respuesta **entrega**, y son 20,21 de la célula constante. Que el ítem no lea el cómputo
no es un defecto: si leyera lo consumido, un sistema que consulta cien células bajaría la nota sin que
su respuesta empeorara (ADR 0118). La separación la dejó escrita la fase 3 en
`unidad-de-tokens-v90.md`.

**Consecuencia declarada:** la ronda sigue en **68,92** tras esta fase. Las fases 1–3 **midieron**
**−3,02** y **no lo cobraron** —la fórmula sigue leyendo el instrumento retirado, que es `V90-1`—; la 4
añade **0,00**. Las fases 5–7 son las que tienen que mover la cifra, y si no lo consiguen se escribe el
ADR de techo estructural (R46) **sin mover R38**.

## 6 · Lo que la fase NO consigue

- **No demuestra que la adaptatividad mejore la calidad.** +1 tarea es la resolución declarada.
- **No mide el fallo real.** T47 simula la caída quitando la célula del volcado; se declara simulado
  (R10). Un fallo real puede devolver basura en vez de nada.
- **No mide la latencia del failover**, que es un cambio en caliente no ejercitado contra
  `llama-server`.
- **No identifica el umbral fuera de estas 140 tareas.** Con dos mitades se identificó 0,87; no hay
  una tercera mitad.

## 7 · Lo que se aprendió, y es reutilizable

**El listón de una predicción puede invalidarla sin falsearla.** P4 se cumplió, y cumplirla no
significaba nada: `k = 2` fijo también la cumple. Una predicción escrita contra un umbral que está en
el lado malo de la curva **se cumple sola**. La defensa no es reescribir P4 (R12/R14 lo prohíbe): es
medir también contra el listón que sí distingue, y publicar los dos resultados en la misma tabla.

**El acierto en solitario no predice la contribución al pool.** `llama-3.2-3b` acierta 59 y
`qwen2.5-3b` 58, pero perder la segunda cuesta **13** tareas y la primera **5**. La que importa es la
que **contradice**, no la que acierta.

## 8 · Verificación

```
python scripts/check-fase.py 4                        -> 12/12 tickets con su artefacto
python scripts/check-constancia.py --orden            -> constancia en verde
python scripts/check-rules.py                         -> las 12 comprobaciones en verde
bash scripts/preflight.sh                             -> en verde
bash scripts/verify.sh                                -> los 120 pasos en verde
```

## 9 · Reproducir la fase entera

```bash
.venv/Scripts/python.exe scripts/measure-consulta-adaptativa-v90.py   # T39, T41, T44, T48, T49
.venv/Scripts/python.exe scripts/build-pool-v90.py                     # T46, T47
```

Cero generaciones: los dos leen `examples/emergence-raw-v2.json`.
