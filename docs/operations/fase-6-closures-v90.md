# Acta de la fase 6 · la capacidad y los cuatro ejes, re-medidos (T59–T68)

- **Ronda**: 90
- **Fase**: 6 de 8
- **Tickets**: 10 (T59–T68), todos `cerrado`
- **Estimado**: 7,75 h · **Real**: 2,0 h
- **Generaciones nuevas**: **0** (R124)

## Lo que se hizo

Abrir la cifra canónica en sus 25 ítems, auditar la fuente de cada uno, contrastar la predicción que
decide la ronda (**P6**), publicar los cuatro ejes con su resolución, y actualizar el backlog con los
cuatro hallazgos nuevos.

## Los artefactos

| ticket | estado | artefacto | qué es |
| --- | --- | --- | --- |
| **T59** · las fuentes de la capacidad | `cerrado` | [`capacidad-fuentes-v90.md`](capacidad-fuentes-v90.md) | 25 ítems con ronda, instrumento y antigüedad; **7 retirados, peso 0,25** |
| **T60** · ítem por ítem | `cerrado` | [`capacidad-item-por-item-v90.md`](capacidad-item-por-item-v90.md) | dónde está el margen y **un ítem mide con instrumento retirado** |
| **T61** · contraste de P6 | `cerrado` | [`contraste-p6-v90.md`](contraste-p6-v90.md) | **P6 falsada**: +0,93 frente a ≥+1,50 |
| **T62** · la manifestación | `cerrado` | [`manifestacion-v90.md`](../../docs/benchmarks/manifestacion-v90.md) | los cuatro ejes con nivel, cuello y resolución; **Σ = 1,79** |
| **T63** · el control negativo | `cerrado` | [`control-negativo-v90.md`](control-negativo-v90.md) | **re-medido a cada `k`**, no heredado |
| **T64** · ganancia por categoría | `cerrado` | [`ganancia-por-categoria-v90.md`](ganancia-por-categoria-v90.md) | el tejido **pierde las cuatro**; hace falta >10 pts en tres |
| **T65** · el backlog | `cerrado` | [`backlog.md`](backlog.md) | **4 abiertos nuevos** con cifra; total 8 de 15 |
| **T66** · las etiquetas humanas | `cerrado` | [`etiquetas-humanas-v90.md`](etiquetas-humanas-v90.md) | **0 de 21**; la hoja ciega pasa R125, la etiqueta no la pone el sistema |
| **T67** · las cifras del repositorio | `cerrado` | [`metrics.json`](../../examples/metrics.json) | `docs_count` 740, `adr_count` 171, pasos 120 |
| **T68** · consolidar | `cerrado` | [`fase-6-closures-v90.md`](fase-6-closures-v90.md) | este acta |

## La cifra que decide la ronda

| | capacidad |
| --- | ---: |
| base (`v4.3.7`, `be4845b`) | **68,92** |
| medida al cerrar esta fase | **69,85** |
| **Δ de la ronda** | **+0,93** |

| umbral | valor | ¿se alcanza? |
| --- | ---: | :---: |
| P6 pedía | ≥ +1,50 | **no** (faltan 0,57) |
| R38 exige | ≥ +2,00 | **no** (faltan 1,07) |
| criterio de falsación de P6 | < +0,50 | **no se dispara** |

**P6 se falsa y R38 no se cumple.** El criterio literal de P6 no se dispara porque +0,93 > +0,50, pero
eso **no desactiva R38**: la regla no es «escribe el ADR si bajas de 0,50», es «≥ +2,00 o no hay
minor». El ADR de techo estructural se escribe igual (fase 7, T73), y **R38 no se mueve**.

## Los cuatro hallazgos de la fase

**1 · Un ítem mide con el instrumento retirado.** `calidad_del_banco` vale 0,5645 en la fórmula
(juez de 1 componente, retirado en la ronda 82) y **0,5265** en la medición de la fase 2 con el juez
vigente. El trabajo de la fase 2 no llegó al número. Coste de cobrarlo: **−0,154 puntos**. No se cobra
en esta ronda porque cambiar la base a mitad rompe la comparabilidad, y queda como `V90-1`.

**2 · La cobertura se movió 0,2304, y el 100 % es coste.** Las resueltas no cambian (43 → 43) y los
tokens bajan 2 674. Es lo que el ítem mide —divide por el coste a propósito—, pero no es una mejora de
aciertos. Y su curva es **monótona decreciente en `k`**: el máximo está en `k = 1`, una célula. Queda
como `V90-3`.

**3 · `capacidad_solo_tejido` no se re-derivó tras R113.** Con `sintesis_por_tipo` daría 0,500 en vez
de 0,375 (+0,750), y **no se cobra**: el delta es exactamente un paso de la resolución, `p` sube de
0,7266 a **1,0** y falta la ablación que R106 exige. Queda como `V90-2`.

**4 · El tejido pierde las cuatro categorías por nota.** −4,66 a −7,52 puntos, con 20 tareas cada una.
No es una muestra pequeña distorsionando una fila. Y no contradice que el pool de 2 resuelva **más**
tareas: nota media y recuento de resueltas son dos conceptos, y cada ítem lee el suyo.

## La suma de resoluciones sigue por debajo de R38

| eje | resolución | paso en capacidad |
| --- | ---: | ---: |
| capacidad | 0,125 | 0,75 |
| cobertura | 1 tarea / 1 token | 0,04 |
| versatilidad | 1 categoría de 2 | 1,00 |
| coherencia | retirada | 0,00 |
| | | **Σ = 1,79 < 2,00** |

Un paso mínimo en cada eje **no paga un minor**. Es la misma conclusión que la fase 0 y sigue vigente.

## El backlog, gestionado

**8 de 15** abiertos: los 4 de hardware (bloqueados por decisión, ADR 0061) y los 4 de esta ronda, cada
uno con dueño, fecha, criterio de cierre y criterio de eliminación. **La ronda no cierra abriendo
tickets en silencio** (R27) ni cerrando los que no ha hecho.

## Lo que la fase NO consigue

- **No llega a R38.** Ni de lejos: faltan 1,07 puntos.
- **No cobra** ninguno de los cuatro hallazgos: los cuatro quedan con su cifra y su dueño.
- **No mueve** capacidad, coherencia ni versatilidad: los tres siguen donde estaban, y está medido por
  qué en cada caso.

## Verificación

```
python scripts/check-fase.py 6              -> 10/10 tickets con su artefacto
python scripts/check-constancia.py --orden  -> constancia en verde
python scripts/check-rules.py               -> las 12 comprobaciones en verde
python scripts/compute-capacity.py          -> CAPACIDAD: 69.85
python scripts/audit-tickets.py             -> 8 abiertos con dueño, 0 huérfanos
bash scripts/preflight.sh                   -> en verde
```

## Reproducir la fase entera

```bash
.venv/Scripts/python.exe scripts/compute-capacity.py    # la tabla de los 25 ítems
.venv/Scripts/python.exe scripts/check-rules.py         # antigüedad, fuente vigente y resolución
.venv/Scripts/python.exe scripts/audit-tickets.py       # el backlog
```
