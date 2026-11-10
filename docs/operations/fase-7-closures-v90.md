# Acta de la fase 7 · el hardware con cifra y el release `v4.3.8` (T69–T78)

- **Ronda**: 90
- **Fase**: 7 de 8 (la última)
- **Tickets**: 10 (T69–T78), todos `cerrado`
- **Estimado**: 8,25 h · **Real**: 2,5 h
- **Generaciones nuevas**: **0** (R124)

## Lo que se hizo

Decidir el hardware con cifra y con una recomendación explícita (R141), escribir el ADR de techo
estructural **sin mover R38**, decidir el release, y cerrar la ronda con `v4.3.8`.

## Los artefactos

| ticket | estado | artefacto | qué es |
| --- | --- | --- | --- |
| **T69** · la decisión de hardware | `cerrado` | [`hardware-decision-v90.md`](hardware-decision-v90.md) | **esperar**: la condición A del ADR 0061 está en 2 de 4 |
| **T70** · qué cambia exactamente | `cerrado` | [`hardware-que-cambia-v90.md`](hardware-que-cambia-v90.md) | **un solo ítem** se mueve: `nodos_fisicos` 0,333 → 1,000 |
| **T71** · el coste | `cerrado` | [`hardware-coste-v90.md`](hardware-coste-v90.md) | ~$360 · **$108 por punto** · el par es la única compra racional |
| **T72** · la recomendación | `cerrado` | [`hardware-recomendacion-v90.md`](hardware-recomendacion-v90.md) | una página, citable sola |
| **T73** · el techo estructural | `cerrado` | [`../adr/0181-techo-estructural.md`](../adr/0181-techo-estructural.md) | declara el techo **en software** y **no mueve R38** |
| **T74** · la decisión de release | `cerrado` | [`../adr/0182-release-decision.md`](../adr/0182-release-decision.md) | **`v4.3.8`**, patch, no `v4.4.0` |
| **T75** · R38 | `cerrado` | [`r38-v90.md`](r38-v90.md) | no se alcanza; **el umbral no se mueve** |
| **T76** · el cierre del prompt | `cerrado` | [`prompt90-final.md`](prompt90-final.md) | el bloque de §7 con la cifra delante |
| **T77** · la versión | `cerrado` | [`Cargo.toml`](../../Cargo.toml) | `4.3.7` → **`4.3.8`** |
| **T78** · consolidar | `cerrado` | [`fase-7-closures-v90.md`](fase-7-closures-v90.md) | este acta |

## La decisión de hardware, en una línea

> **Esperar.** La condición A del ADR 0061 exige **cuatro** cosas a la vez y hay **dos**;
> `interfaces_de_primera` = **1,000** (pedía 0,60) y cascada **20,8 tok / 0,6002** sí, pero la
> **capacidad vale 62,94 %** con los umbrales de `v4.1.0` frente a los **80 %** exigidos —**1,80 puntos
> más lejos** que cuando el ADR se escribió— y el motor lleva **8 de 14** mejoras.

`nodos_fisicos` vale **0,333** (1 de 3). Con las dos placas documentadas llegaría a **1,000**:
**+3,33 puntos**, que llevarían la cifra a **73,18** en aritmética — la única combinación conocida que
supera el objetivo de 70,92. **No se compran**, y el porqué está dos párrafos más arriba.

**Y no es la palanca del sistema:** mueve **uno de veinticinco** ítems. La latencia, los tokens, la
coherencia y la versatilidad no se mueven con hardware, y el documento lo dice ítem por ítem.

## El release, y por qué no es un minor

| | |
| --- | --- |
| versión | **`v4.3.8`** |
| tipo | **patch** |
| capacidad | 68,92 → **69,85** (**+0,93**) |
| ¿cumple R38 (+2,00)? | **no** |
| ¿lo permite R28? | sí: release con el backlog gestionado |

**No se emite `v4.4.0`** porque el número de versión es una **afirmación sobre la capacidad**, y usarlo
para premiar trabajo que no mueve la cifra lo convierte en otra cosa. La ronda 88 emitió `v4.3.6` con
Δ 0,00 por el mismo motivo; la 90 emite `v4.3.8` con Δ +0,93 y por el mismo motivo.

## Los dos ADR, y la colisión de numeración que hubo que resolver

El libro de obra planificaba `0179-techo-estructural.md` y `0180-release-decision.md`. **Los dos números
ya estaban ocupados** por los ADR de la fase 1: `0179-control-corregido-por-su-artefacto.md` y
`0180-per-round-controls.md`. Se renumeraron a **0181** y **0182**, y el libro de obra se corrigió en el
mismo commit.

Es el tipo de defecto que un libro de obra escrito antes de trabajar produce: los números se asignaron
cuando la fase 1 todavía no había creado los suyos. **Se detectó al escribir los ficheros, no al
commitear**, y se arregla en el sitio donde estaba mal.

## R38: la cuenta y la negativa

| | capacidad |
| --- | ---: |
| base | 68,92 |
| medido | **69,85** |
| Δ | **+0,93** |
| falta | **1,07** |

**Seis atajos se consideran y se descartan uno por uno** en `r38-v90.md`: bajar el umbral, sumar máximos
como si fueran simultáneos, redistribuir el peso de `coherencia`, contar las etiquetas humanas como
hechas, declarar medido el banco compuesto, y mover la base para el siguiente minor.

**El más tentador y el más destructivo es el primero.** Si el umbral se mueve una vez, la cifra deja de
significar algo.

## El defecto que encontró esta fase: siete documentos daban por cobrado el −3,02

Al escribir `r38-v90.md` había que descomponer el +0,93 y la cuenta **no salía**. La explicación que
los documentos de las fases 4, 5 y 6 habían dejado escrita era que las fases 1–3 cobraron −3,02 y la
fase 5 devolvió +0,92, con un «balance tras cinco fases» de **−2,10**. La cifra publicada es **+0,93**.

La comprobación, en dos líneas:

```bash
git log --oneline v4.3.7..HEAD -- examples/policies-ab-v39.json     # vacío: no se tocó
python scripts/compute-capacity.py | grep -E 'latencia_p50|tokens_por_tarea'
#   0.500   y   0.743   -> los valores VIEJOS, no 0,1472 ni 0,4921
```

**El −3,02 nunca entró en la fórmula.** Lo que se hizo en las fases 1–3 fue **medirlo y decidir no
cobrarlo**, que es `V90-1`. El único cambio de `compute-capacity.py` en toda la ronda es
`ARTEFACTOS_DE_EJE["cobertura_coste"]`, que aporta **+0,9215**; el resto del +0,93 es el redondeo de
las dos cifras publicadas.

| documento | lo que decía | lo que dice |
| --- | --- | --- |
| [`contraste-p5-v90.md`](contraste-p5-v90.md) §7 | balance de las cinco primeras fases **−2,10** | **+0,92** aplicado, −3,02 medido y no aplicado |
| [`fase-5-closures-v90.md`](fase-5-closures-v90.md) | el mismo balance, y «haría falta +4,10» | idem, y «haría falta +1,08» |
| [`fase-4-closures-v90.md`](fase-4-closures-v90.md) | «las fases 1–3 dejaron −3,02» | «midieron −3,02 y no lo cobraron» |
| [`contraste-p6-v90.md`](contraste-p6-v90.md) §5 | las columnas «no cuadran, y no tienen que cuadrar» | cuadran: una es aplicado, otra es medido |
| [`capacidad-fuentes-v90.md`](capacidad-fuentes-v90.md) | `latencia_p50` y `tokens_por_tarea` «ya se cobraron» | ninguno de los tres se cobró |
| [`fase-3-closures-v90.md`](fase-3-closures-v90.md) | «la cifra **baja** porque por fin se mide lo que dice medir» | la cifra **no baja**: se mide el precio de la corrección y no se cobra |
| [`real-progress.md`](real-progress.md) — **el canónico** | «el +0,93 es el neto de subir 3,95 y bajar 3,02» | «+0,93 viene entero de un ítem; 3,02 medidos y no cobrados» |

Los dos últimos no estaban en el primer barrido. El de `fase-3-closures` es el **origen** de la
narrativa —es el acta donde se escribió por primera vez—, y el de `real-progress.md` es el **peor
sitio posible**: es la cifra canónica y se contradecía consigo misma veinte líneas más abajo, donde
dice que `calidad_del_banco` «sigue leyendo 0,5645». Se encontraron buscando el patrón en **todo**
`docs/` en vez de en los ficheros que uno recordaba haber tocado.

Es el **undécimo defecto** de la ronda y el más incómodo, porque no lo encontró un comando de la
puerta: lo encontró **sumar a mano** y no llegar. Los siete documentos afirmaban una bajada que el
código desmiente en una línea, y **los siete la afirmaban en la dirección halagadora** —una ronda que
paga su precio en puntos suena mejor que una que mide y aplaza—. Es la lección de la ronda 87 con otro
traje: un campo que se publica y no se lee. Aquí era un pago que se cuenta y no se hizo.

El **duodécimo** lo encontró el hook pre-push al cerrar la fase 6: `verify.sh` anunciaba **107** pasos
con los dos `SKIP` y ejecutaba **108**. El cuarto número estaba escrito a mano junto a otros tres que
sí se habían actualizado (`120/115/113`) y la cuenta era $120-5-7=108$, que los otros dos confirman
($115-7$ y $113-5$). Anunciaba **un paso menos** de los que corría, así que ningún `[N/N]` intermedio
lo delataba; lo cazó el guardián del final, que es exactamente para lo que existe. Se corrigió
**derivando** el total (`STEPS_DE_RUST` y `STEPS_DE_PYTHON`) en vez de reescribir el número, y se
propagó a `docs/verify.md`, `cadencia-v90.md` y `.github/copilot-instructions.md`.

**Doce defectos, y once de los doce hacían la cifra o la puerta más favorable de lo que eran.**

## El state final de la ronda

| | |
| --- | --- |
| tickets | **78 de 78** `cerrado` |
| fases | **8 de 8** `cerrado` |
| capacidad | **69,85** |
| release | **`v4.3.8`** |
| backlog | **8 de 15**, 0 huérfanos |
| generaciones | **430** declaradas y ejecutadas (todas en la fase 3) |
| puerta | **120 pasos** |

## Lo que la fase NO consigue

- **No cumple R38.** Faltan 1,07 puntos y el ADR 0181 lo declara.
- **No compra el hardware.** Recomienda **esperar** con la cifra, la factura y la condición A
  incumplida delante; la compra entra por la condición B, que no decide el código.
- **No cierra** ninguno de los cuatro tickets `V90-*`: los cuatro tienen dueño, fecha y criterio.
- **No mueve el umbral.** Es lo único que esta fase podía haber hecho mal de verdad.

## Verificación

```
python scripts/check-fase.py 7              -> 10/10 tickets con su artefacto
python scripts/check-constancia.py --orden  -> 8 fases, 78 tickets, cerradas [0..7]
python scripts/check-rules.py               -> las 12 comprobaciones en verde
python scripts/compute-capacity.py          -> CAPACIDAD: 69.85
python scripts/check_versions.py            -> una sola versión: 4.3.8
bash scripts/preflight.sh                   -> en verde
bash scripts/verify.sh                      -> los 120 pasos en verde
bash scripts/tag-release.sh v4.3.8          -> se niega si algo no cuadra
```
