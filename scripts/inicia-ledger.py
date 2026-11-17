"""Escribe `rounds/v<NN>/ledger.json` a partir del plan de fases declarado del prompt.

# Por que existe este script

El §6 y el arranque de los prompts 94, 95 y 96 mandan:

    .venv/Scripts/python.exe scripts/estado-ronda.py --iniciar 96 --fases 10 --tickets 88
    .venv/Scripts/python.exe scripts/estado-ronda.py --hecho T12

`scripts/estado-ronda.py` es de **solo lectura**: su `main()` no lee ningun argumento de escritura
(cero apariciones de `--iniciar`, `--hecho`, `--fases` y `--tickets`). Lo documentaron las rondas
94 y 95 en su propio libro, y la 96 lo encontro por tercera vez.

La ronda 95 se salvo escribiendo `scripts/inicia-ledger-v95.py`. **Un script por ronda con el mismo
cuerpo es deuda disfraza de herramienta**, asi que este fichero sustituye a ese y a los que vengan:
el plan de cada ronda es **un dato** (`PLANES`), no un script. Para abrir la ronda 97 basta anadir
una entrada; si la ronda no esta en `PLANES`, el script **se niega** y dice que falta, en vez de
inventar una lista vacia.

# Lo que comprueba antes de escribir

1. La suma del reparto cuadra con `tickets_declarados`, y el numero de fases con `fases_declaradas`.
   Un libro de obra cuyo reparto no cuadra no es un libro de obra (defecto nº5 de la casa).
2. La suma de generaciones por fase cuadra con `presupuesto_declarado`.
3. Los ids de los tickets son contiguos desde T1 y no se repiten (R130: 0 repetidos, 0 saltados).

Cualquiera de las tres falla con codigo 1 y no escribe nada.

# Los estados

`abierto` y `cerrado` son los unicos que usa el generador. R131 prohibe `pendiente`. Al cerrar, el
estado es `cerrado` si la hipotesis se confirmo, `falsado` si se midio y no, y `propuesta_con_ADR`
si no se ejecuto. R51: los tres, con su tabla o con sus cinco campos.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent

# (fase, titulo, est_h, generaciones, [titulos de los tickets en orden])
FASE96 = list[tuple[int, str, float, int, list[str]]]

PLANES: dict[int, dict[str, object]] = {
    101: {
        "base": "v4.3.17 (3a87168)",
        "fases_declaradas": 7,
        "tickets_declarados": 72,
        "presupuesto_declarado": 80,
        "margen_declarado": 0,
        "sufijo": "v101",
        "reparto_declarado_en_el_prompt": [8, 16, 10, 10, 14, 6, 8],
        "nota_de_presupuesto": (
            "El §9.2 del prompt declara 80 generaciones nuevas y 40 heredadas gastadas: 120 "
            "en total. El T6 del mismo prompt dice 220 gastadas y 760 devueltas, y el §9.1 "
            "dice 40 gastadas y 940 devueltas. Gana el §9.1, que es el unico que razona "
            "bloque a bloque, y la contradiccion se publica en "
            "docs/operations/desacuerdo-p101.md. El libro declara las 80 NUEVAS porque las "
            "40 heredadas se cuentan en el libro de la ronda 100, que no se reescribe (R123)"
        ),
        "nota_hallazgo_ledger": (
            "El T8 del prompt 101 manda `python scripts/estado-ronda.py --ronda 101`, y ese "
            "script es de SOLO LECTURA: su `main()` no lee un solo argumento de escritura. Es "
            "la cuarta ronda con el mismo comando inexistente. El libro se abre con este "
            "generico, que ya existe desde la ronda 96 y toma el plan como dato"
        ),
        "nota_de_conteo": (
            "El prompt declara 72 tickets en siete fases y su §7 los escribe uno a uno: "
            "8+16+10+10+14+6+8 = 72, y los rangos van de T1 a T72 sin saltos ni repetidos. "
            "El reparto del libro coincide con el del prompt, que es lo que R130 comprueba"
        ),
        "fases": [
            (
                0,
                "Baseline, the budget closed and the predictions",
                4,
                0,
                [
                    "The thirteen figures, reproduced one by one",
                    "The disagreement between the prompt and the tree, before a line is touched",
                    "The twelve plan debts, with their order reproduced",
                    "The collectable and software ceilings, with versatilidad named",
                    "The 1412 against 1422 Rust tests, resolved or declared",
                    "The 980 budget, closed to zero",
                    "The seven predictions, sealed",
                    "The round-101 book, without touching round 100's",
                ],
            ),
            (
                1,
                "The tissue against the best cell",
                16,
                40,
                [
                    "The ablation, re-measured before anything is added",
                    "The starting delta, with its resolution",
                    "The specialist, with its niche declared before it is built",
                    "The specialist, built and in the pool",
                    "Its 40 answers in the two banks -- 40 generations",
                    "The tissue, recomposed with the new cell",
                    "Who is the best cell now?",
                    "The delta per category and the count of categories won",
                    "The negative control, exercised for the first time",
                    "R121 decides: the axis pays or is retired",
                    "The axis ADR, with its table",
                    "The R196 check, demonstrated red",
                    "real-progress.md with the new figure or with the fall",
                    "The name of the mechanism, in the act's row",
                    "The partial: if P1 holds and P2 does not, the axis does not pay",
                    "The phase publishes its own shortfall",
                ],
            ),
            (
                2,
                "The judge that can hang a node",
                10,
                0,
                [
                    "The hang, reproduced with its test",
                    "The deadline on the read",
                    "The I/O out of the async runtime",
                    "The test that proves /health answers with a hung sidecar",
                    "The scoring, from three calls to one",
                    "The score, computed once and carried",
                    "The reviewer, chosen by something other than the alphabet",
                    "The local quality id, which probably never finds",
                    "The judge artefact, with the utilisation alongside",
                    "The R194 check, demonstrated red",
                ],
            ),
            (
                3,
                "n_probs: the confidence that is a constant today",
                8,
                0,
                [
                    "The body to the engine, with what it does not carry today",
                    "n_probs requested and read, without changing the contract",
                    "The mean log-probability, as a measure of confidence",
                    "The AUC against resuelta, over the 840 rows that exist -- 0 generations",
                    "The risk-coverage curve",
                    "The two discarded candidates, named and measured",
                    "The verdict: n_probs serves the contract or it does not",
                    "What round 102 will need, written and not started",
                    "The artefact, with its backend and its model",
                    "The R197 check, demonstrated red",
                ],
            ),
            (
                4,
                "The two-node pre-flight",
                16,
                0,
                [
                    "The replicated-read ids, with their collision reproduced",
                    "The id, with the node inside",
                    "The sidecar path, resolved at run time",
                    "Two nodes, two judges: the test that proves it",
                    "The schema of the text between nodes: the proposal, with its ADR",
                    "The version, demanded and rejected when it does not match",
                    "The peer's https, with its decision",
                    "The two-node test that proves the isolation",
                    "The Jetson plan, with its four fields",
                    "The command that is needed on day one, literal",
                    "The list of what the Jetson unblocks, with its price",
                    "The multi-node artefact, with what reproduced and what did not",
                    "The R198 check, demonstrated red",
                    "The phase closes with the four verdicts",
                ],
            ),
            (
                5,
                "The speed that is already saturated, and what can be charged",
                6,
                40,
                [
                    "The ADR of the regime change of the latency artefact",
                    "The three that are missing, measured with the GPU or declared",
                    "ttft_p50: 60,2 ms against a target of 150",
                    "streaming_first: the same number, and that is why it is not charged",
                    "The concurrency curve, with repetition",
                    "The R195 check, demonstrated red",
                ],
            ),
            (
                6,
                "The closure and the release",
                6,
                0,
                [
                    "The seven predictions, one per row, read from their artefact",
                    "The ticket counter, generated from the book",
                    "The language census, measured and not touched",
                    "The closing capacity and the distribution of what was missing",
                    "The four gate numbers, in the same commit",
                    "The handover, with owner, date and criterion",
                    "The release decision, with the arithmetic in front",
                    "The tag, checked with git ls-remote",
                ],
            ),
        ],
    },
    96: {
        "base": "v4.3.13 (d954cff)",
        "fases_declaradas": 9,
        "tickets_declarados": 86,
        "presupuesto_declarado": 460,
        "margen_declarado": 40,
        "reparto_declarado_en_el_prompt": [8, 8, 12, 12, 12, 10, 8, 8, 8],
        "nota_de_conteo": (
            "El prompt declara 88 tickets y 10 fases, pero las fases escritas en su §7 son nueve "
            "(0 a 8) y sus rangos T1-T86 suman 86. Gana el arbol: `tickets_declarados` 86 y "
            "`fases_declaradas` 9. La discrepancia esta en docs/operations/desacuerdo-p96.md §4."
        ),
        "nota_hallazgo_ledger": (
            "El §6 y el T3 del prompt 96 mandan `estado-ronda.py --iniciar 96 --fases 10 "
            "--tickets 88`. Ese script es de SOLO LECTURA y no acepta escritura: es la tercera "
            "ronda con el mismo comando inexistente. Esta vez el generador es generico y queda en "
            "el arbol como `scripts/inicia-ledger.py`, con el plan de cada ronda como dato."
        ),
        "fases": [
            (
                0,
                "La base, la puerta y el contador",
                7,
                0,
                [
                    "Baseline con las trece cifras y los tres hechos demostrados",
                    "Los tres hechos, con su comando",
                    "El libro de obra de la ronda 96",
                    "Enumerar las reglas del arbol y contrastarlas con el prompt",
                    "Las siete predicciones, selladas antes de medir",
                    "`preflight.sh` en verde, cronometrado y sabiendo fallar",
                    "El contador de reglas sube en uno y no hay colision de banderas",
                    "ADR 0217 · la errata del margen y la causa del bucle",
                ],
            ),
            (
                1,
                "H1 · el margen, con su unidad",
                6,
                0,
                [
                    "La rampa de `tareas_compuestas_resueltas`, ejecutada",
                    "El campo con su unidad en todos los artefactos (R168)",
                    "La comprobacion `--solo-margen-con-unidad`, y su rojo",
                    "La errata formal del traspaso 95, con su tabla",
                    "`tareas_compuestas_resueltas` fuera de la lista del minor",
                    "El tablero reordenado por margen de puntos, no por el de estado",
                    "`audit-tickets.py` sin huerfanos",
                    "El margen de los 25 items, en una tabla con dos columnas de unidad",
                ],
            ),
            (
                2,
                "H2 · que el tejido gane",
                14,
                280,
                [
                    "El diagnostico del empate, antes de tocar nada",
                    "El mecanismo nuevo, declarado antes de codificar",
                    "La ablacion, definida antes de medir",
                    "Sellar los dos bancos ciegos y el compuesto antes de medir",
                    "Medir la linea base: tejido contra router, 140 tareas",
                    "Implementar el mecanismo en `agregacion.py`",
                    "Medir el mecanismo sobre las 140",
                    "La ablacion, medida en la misma tanda",
                    "Contrastar P2: victorias sobre los 22 discordantes",
                    "Contrastar P3: el coste en tokens",
                    "Contrastar P4: la ablacion nombra la causa",
                    "Publicar `examples/ablacion-tejido-v96.json`",
                ],
            ),
            (
                3,
                "Las dos fuentes retiradas",
                12,
                140,
                [
                    "El juez con los tres componentes, incluida la calibracion",
                    "La formula efectiva con los tres componentes",
                    "Re-medir `calidad_del_banco` con el juez completo",
                    "Re-medir `tokens_por_tarea` con el juez vigente",
                    "Publicar las dos con `fuente_retirada: false` o con la bajada",
                    "Contrastar P5",
                    "R165 en `check-rules.py`, con su rojo",
                    "R168 en `check-rules.py`, con su rojo",
                    "R169 en `check-rules.py`, con su rojo",
                    "El presupuesto ejecutado de la fase (R166)",
                    "`docs/operations/formula-v96.md`",
                    "ADR 0218 · las dos fuentes re-medidas",
                ],
            ),
            (
                4,
                "La traduccion al ingles, por lotes",
                12,
                0,
                [
                    "El censo de documentos en espanol, medido y no estimado",
                    "El inventario de lo que NO se traduce, con su sha256",
                    "El extractor de numeros, para comparar antes y despues",
                    "Lote 1 · vision y arquitectura",
                    "Lote 2 · operaciones y techo",
                    "Lote 3 · ADR de las rondas 86-90",
                    "Lote 4 · ADR de las rondas 91-96",
                    "Lote 5 · benchmarks y paper",
                    "Los checks que buscan literales en espanol, actualizados y en rojo",
                    "`--solo-idioma-ingles`, con su rojo",
                    "El recuento de comprobaciones antes y despues",
                    "ADR 0219 · la traduccion no es una reescritura",
                ],
            ),
            (
                5,
                "La decision del hardware",
                8,
                0,
                [
                    "Las dos condiciones en la misma tabla (R171)",
                    "El coste y la holgura por punto",
                    "Lo que la compra NO desbloquea",
                    "La hoja ciega de `creatividad`, emitida y sellada",
                    "La opcion de software, proyectada y etiquetada como proyeccion",
                    "R171 en `check-rules.py`, con su rojo",
                    "`docs/operations/techo-v96.md`",
                    "ADR 0220 · la decision que se eleva al titular",
                    "`examples/palancas-v96.json`",
                    "El backlog, con quince abiertos como maximo",
                ],
            ),
            (
                6,
                "Los ejes y la capacidad",
                6,
                0,
                [
                    "El eje de capacidad con su resolucion nueva",
                    "Los cuatro ejes en una tabla",
                    "Sigma de pasos minimos, recalculada en las dos unidades",
                    "La capacidad con el mecanismo, y sus dos delta",
                    "La comparacion sobre la interseccion, no sobre el total",
                    "`docs/operations/resolucion-ejes-v96.md`",
                    "ADR 0221 · el estado de la manifestacion",
                    "`real-progress.md` con la cifra nueva",
                ],
            ),
            (
                7,
                "La cascada y el release",
                7,
                0,
                [
                    "La cascada, en el orden exacto y despues del ultimo documento",
                    "Decision de release, con las dos delta",
                    "ADR 0222 · decision de release, con las siete predicciones por fila",
                    "Publicar las falsadas con su tabla (R108)",
                    "`docs/operations/prompt96-final.md`",
                    "`check-fase.py 8` en verde",
                    "La puerta desde el worktree, sobre el commit",
                    "La etiqueta, despues de la puerta en verde",
                ],
            ),
            (
                8,
                "La deuda y el traspaso",
                6,
                0,
                [
                    "`check-constancia.py` sobre la ronda 95",
                    "La deuda del traspaso 95, una por una",
                    "Las etiquetas humanas: cuantas quedan (R125)",
                    "`audit-tickets.py` sin huerfanos",
                    "`docs/operations/reglas-que-gobiernan-v96.md` (R145)",
                    "El censo de idioma, otra vez, despues de la traduccion",
                    "El libro de obra en verde y las horas reales",
                    "Traspaso a la ronda 97",
                ],
            ),
        ],
    },
    97: {
        "base": "v4.3.14 (e243854)",
        "sufijo": "v97",
        "fases_declaradas": 9,
        "tickets_declarados": 82,
        "presupuesto_declarado": 460,
        "margen_declarado": 40,
        "reparto_declarado_en_el_prompt": [8, 8, 12, 10, 10, 10, 8, 8, 8],
        "nota_de_conteo": (
            "El prompt declara 86 tickets y 10 fases (cabecera del §7, linea de cierre y §0.3), y "
            "su reparto escrito `8+8+12+10+10+10+8+8+6+6 = 86` es correcto sobre fases que NO "
            "estan escritas: las escritas son nueve (0 a 8) y sus rangos T1-T82 suman 82. Los dos "
            "ultimos sumandos (6 + 6) se fundieron en una fase 8 de ocho tickets. Gana el arbol: "
            "`tickets_declarados` 82 y `fases_declaradas` 9. Cuarto prompt seguido con el mismo "
            "defecto (94, 95, 96, 97). Documentado en docs/operations/desacuerdo-p97.md §2."
        ),
        "nota_de_horas": (
            "El §7 declara 42 h y el T81 manda comparar contra 42, pero las nueve cabeceras de "
            "fase suman 59 h (5+4+10+8+7+9+5+6+5) y 42 no sale de ellas: 42 = 82 x 0,51, mientras "
            "que el factor que el mismo parrafo declara es 0,20. La ronda 96 sumo las cabeceras "
            "([7,6,14,12,12,8,6,7,6] = 78) y esa es la serie contra la que se compara. `est_h` "
            "suma 59 y las dos cifras declaradas se publican al lado. Desacuerdo-p97 §3."
        ),
        "nota_hallazgo_ledger": (
            "El §6 y el T3 del prompt 97 mandan `estado-ronda.py --iniciar 97 --fases 10 "
            "--tickets 86`. Ese script es de SOLO LECTURA y no acepta escritura: es la CUARTA "
            "ronda con el mismo comando inexistente (94, 95, 96, 97). El generador generico que "
            "la ronda 96 dejo en el arbol, `scripts/inicia-ledger.py`, sirve anadiendo el plan "
            "como dato y ya no clava el sufijo del acta de la ronda anterior."
        ),
        "fases": [
            (
                0,
                "La base, la puerta y el contador",
                5,
                0,
                [
                    "Baseline con las trece cifras y los tres hechos demostrados",
                    "Los tres hechos, con su comando",
                    "El libro de obra de la ronda 97",
                    "Enumerar las 171 reglas y contrastarlas",
                    "Las siete predicciones, selladas antes de medir",
                    "`preflight.sh` en verde, cronometrado y sabiendo fallar",
                    "El contador de reglas sube en uno, demostrado",
                    "ADR 0223 · la aritmetica del minor y las dos rutas",
                ],
            ),
            (
                1,
                "H1 · la aritmetica, con su errata",
                4,
                0,
                [
                    "La tabla del eje, ejecutada de 11 a 22 victorias",
                    "La errata del traspaso 96, publicada con su precio",
                    "El criterio de cierre de la ronda, escrito: 18 de 22",
                    "`rutas-v97.md` con las cuatro rutas (R174)",
                    "R174 en `check-rules.py`, con su rojo",
                    "Los margenes con su unidad, re-verificados (R168)",
                    "`audit-tickets.py` sin huerfanos",
                    "El tablero ordenado por margen real y disponibilidad (R135)",
                ],
            ),
            (
                2,
                "H2 · la composicion que no destruye",
                10,
                280,
                [
                    "El analisis de las 11 victorias del tejido y las 11 del router",
                    "El diagnostico de la destruccion (R97)",
                    "La hipotesis de conversion, declarada antes de codificar",
                    "La ablacion, definida antes de medir (R106/R169)",
                    "Sellar el volcado y los dos bancos antes de medir (R72)",
                    "La linea base reproducida sobre las 140",
                    "La composicion no destructiva en `agregacion.py`",
                    "Medirla sobre las 140",
                    "La ablacion medida (R106)",
                    "`examples/preservacion-v97.json` (R172)",
                    "Contrastar P2, P3 y P4, cada una con su cifra",
                    "R172 en `check-rules.py`, con su rojo",
                ],
            ),
            (
                3,
                "H3 · el pool, por primera vez",
                8,
                140,
                [
                    "El inventario del pool, con su tabla (R173)",
                    "¿Es homogeneo? La cifra y la consecuencia",
                    "El techo del eje, publicado junto al pool",
                    "Que modelo anadiria heterogeneidad, con su tamano en disco",
                    "El candidato sobre las 140, si existe en disco",
                    "¿El candidato resuelve tareas que ninguno resuelve?",
                    "Contrastar P5",
                    "`examples/pool-v97.json` (R173)",
                    "R173 en `check-rules.py`, con su rojo",
                    "El presupuesto ejecutado de la fase (R166)",
                ],
            ),
            (
                4,
                "La decision con fecha",
                7,
                0,
                [
                    "Las dos condiciones, con la cifra de esta ronda (R171)",
                    "Lo que la compra NO desbloquea",
                    "El estado de la ruta A al cerrar la fase 2",
                    "El estado de la ruta B",
                    "La hoja ciega de `creatividad`, emitida y sellada (R125)",
                    "Lo que el eje daria con las 71 sin resolver resueltas",
                    "`examples/dos-condiciones-v97.json`",
                    "R174 aplicada: la decision que se eleva",
                    "ADR 0224 · la ruta de software se cierra o se extiende, con fecha",
                    "El backlog en 15 o menos, con dueno, fecha y criterio",
                ],
            ),
            (
                5,
                "La traduccion: un lote, entero",
                9,
                0,
                [
                    "El censo actualizado (R170)",
                    "El coste real de los cinco lotes",
                    "El lote 1, elegido por valor para un lector externo",
                    "El extractor de numeros del lote, antes de traducir",
                    "Traducir el ADR 0217 con el multiconjunto identico",
                    "Traducir el ADR 0218 con el multiconjunto identico",
                    "Traducir el README de operaciones",
                    "Los checks con literales en espanol, probados en rojo",
                    "El recuento de comprobaciones antes y despues",
                    "ADR 0225 · la traduccion medida, no prometida",
                ],
            ),
            (
                6,
                "Los ejes y la capacidad",
                5,
                0,
                [
                    "El eje con su resolucion nueva",
                    "Los cuatro ejes en una tabla",
                    "Sigma de pasos minimos, recalculada",
                    "La capacidad con su doble delta (R103)",
                    "La comparacion sobre la interseccion, no sobre el total",
                    "`docs/operations/resolucion-ejes-v97.md`",
                    "ADR 0226 · el estado de la manifestacion, sin artefacto global",
                    "`real-progress.md` con la cifra nueva",
                ],
            ),
            (
                7,
                "La cascada y el release",
                6,
                0,
                [
                    "La cascada, en el orden exacto y despues del ultimo documento",
                    "Decision de release, con las dos delta",
                    "ADR 0227 · decision de release, con las siete predicciones por fila",
                    "Publicar las falsadas con su tabla (R108)",
                    "`docs/operations/prompt97-final.md`",
                    "`check-fase.py 8` en verde",
                    "La puerta desde el worktree, sobre el commit",
                    "La etiqueta, despues de la puerta en verde",
                ],
            ),
            (
                8,
                "La deuda y el cierre",
                5,
                0,
                [
                    "`check-constancia.py` sobre la ronda 96",
                    "La deuda del traspaso 96, una por una (las nueve)",
                    "Las etiquetas humanas: cuantas quedan (R125)",
                    "`audit-tickets.py` con cero huerfanos",
                    "`docs/operations/reglas-que-gobiernan-v97.md` (R145)",
                    "El censo de idioma, otra vez",
                    "El libro de obra en verde y las horas reales",
                    "El traspaso, con generaciones declaradas y ejecutadas (R166)",
                ],
            ),
        ],
    },
    98: {
        "ronda": 98,
        "base": "v4.3.15 (2a3e7ef)",
        "sufijo": "v98",
        "tickets_declarados": 84,
        "fases_declaradas": 10,
        "presupuesto_declarado": 240,
        "generaciones_por_fase": 200,
        "margen_declarado": 40,
        "reparto_declarado_en_el_prompt": [8, 8, 12, 10, 8, 8, 8, 8, 8, 6],
        "nota_de_conteo": (
            "El prompt declara 84 tickets y 10 fases, y su reparto `8+8+12+10+8+8+8+8+8+6` suma 84 "
            "sobre diez fases escritas (0 a 9, rangos T1-T84). Es el primer prompt en cuatro "
            "rondas cuyo reparto cuadra con las fases que trae: la ronda 97 declaro 86 sobre "
            "nueve fases. Se comprueba, no se cree: `_validar()` aborta si no suma."
        ),
        "nota_de_horas": (
            "El §7 declara 52 h `ya con el factor aplicado` y el §10 suma 61 h "
            "(5+6+8+10+6+5+6+5+6+4). Ninguna de las dos sale del factor que el mismo parrafo "
            "declara: 84 x 0,21 = 17,6 h. Gana la tabla, que si es una suma: `est_h` total 61. "
            "Desacuerdo-p98 §4 (D1)."
        ),
        "nota_hallazgo_ledger": (
            "El §6 y el T3 del prompt 98 mandan `estado-ronda.py --iniciar 98 --fases 10 "
            "--tickets 84`. Ese script es de SOLO LECTURA: su docstring lo dice y sus unicos "
            "argumentos son `--ronda` y `--json`. Es la QUINTA ronda con el mismo comando "
            "inexistente (94, 95, 96, 97, 98). Se usa este generador, que toma el plan como dato."
        ),
        "fases": [
            (
                0,
                "La base, la puerta y el contador",
                5,
                0,
                [
                    "Baseline con las trece cifras y los tres hechos demostrados",
                    "Los tres hechos, con su comando",
                    "El libro de obra de la ronda 98",
                    "Enumerar las 174 reglas y contrastarlas",
                    "Las siete predicciones, selladas antes de medir",
                    "`preflight.sh` en verde, cronometrado y sabiendo fallar",
                    "El contador de reglas sube en uno, demostrado",
                    "ADR 0229 · el alcance del coste y la articulacion de la ronda",
                ],
            ),
            (
                1,
                "H1 · el coste con su alcance",
                6,
                0,
                [
                    "Los tokens, tarea por tarea, en las dos rutas",
                    "Las dos cuentas, ejecutadas",
                    "El campo `alcance_de_la_aplicacion` en los artefactos (R176)",
                    "La comprobacion `--solo-coste-con-alcance`, y su rojo",
                    "La errata del 69,9970",
                    "La tabla de 11 a 22 victorias, con el coste condicional",
                    "El umbral `tok <= 51,03`, con su margen",
                    "`margenes-v98.json` con los 25 items y su disponibilidad",
                ],
            ),
            (
                2,
                "H2 · un acierto destruido menos",
                8,
                0,
                [
                    "Las 3 tareas destruidas, una por una, con su texto",
                    "La hipotesis de la destruccion, declarada antes de codificar",
                    "La regla nueva de preservacion, declarada antes de medir",
                    "La ablacion, definida antes de medir (R106)",
                    "Sellar el volcado y los dos bancos antes de medir (R72)",
                    "Recomponer con la regla nueva (0 generaciones, R138)",
                    "Medir: destruidos, conversiones y tokens",
                    "`examples/preservacion-v98.json` con el alcance declarado (R176)",
                    "Contrastar P2, P3 y P4, cada una con su cifra",
                    "R175 en `check-rules.py`, con su rojo",
                    "La ruta condicional, medida frente a la uniforme",
                    "ADR 0230 · la preservacion que no destruye",
                ],
            ),
            (
                3,
                "La activacion condicional en el binario",
                10,
                60,
                [
                    "El punto exacto de insercion en `ingress.rs`",
                    "Implementar la activacion condicional",
                    "Los tres tests de extremo a extremo (R151)",
                    "Medir en el binario: 60 generaciones",
                    "La concurrencia, con su delta minima declarada antes (ADR 0097)",
                    "Publicar la interferencia con su cifra o con su `no medible`",
                    "El neto del banco entero en el binario (R164)",
                    "Contrastar P5",
                    "Si P5 falla: revertir y publicar",
                    "ADR 0231 · lo que el binario hace y lo que no",
                ],
            ),
            (
                4,
                "H3 · el idioma por vocabulario",
                6,
                0,
                [
                    "El censo, despues del ultimo commit de la fase (R177.4)",
                    "El check por vocabulario, con su umbral calibrado",
                    "El rojo obligatorio: un documento en espanol SIN tildes",
                    "R177 en `check-rules.py`, con su rojo",
                    "Un lote traducido",
                    "El multiconjunto de numeros, identico por fichero (R170.3)",
                    "Los checks que buscan literales en espanol, actualizados",
                    "ADR 0232 · el idioma se mide por lo que se escribe",
                ],
            ),
            (
                5,
                "`creatividad` · firma o retirada",
                5,
                0,
                [
                    "La hoja ciega, emitida y sellada (R125)",
                    "El ingestor que se niega a una etiqueta que no venga de la hoja",
                    "Si no hay firma: retirada con ADR y SIN subir la cobertura (R178)",
                    "R178 en `check-rules.py`, con su rojo",
                    "La cobertura con el denominador correcto, publicada",
                    "La nota de `creatividad` con su techo, otra vez medida",
                    "La decision declarada y su efecto en la cifra",
                    "ADR 0233 · retirar no es arreglar",
                ],
            ),
            (
                6,
                "Las tres rutas y la calibracion",
                6,
                140,
                [
                    "Las dos condiciones, con la cifra de esta ronda (R171)",
                    "El coste por punto",
                    "El techo del software, republicado",
                    "La calibracion del juez, medida (140 generaciones)",
                    "La cota de la calibracion, actualizada con su medida",
                    "Las cuatro rutas en una tabla, sin adjetivos",
                    "ADR 0234 · la decision que se eleva por cuarta ronda",
                    "El backlog, <= 15 con dueno, fecha y criterio",
                ],
            ),
            (
                7,
                "Los ejes y la capacidad",
                5,
                0,
                [
                    "El eje con su resolucion, de las fases 2 y 3",
                    "Los cuatro ejes en una tabla",
                    "La suma de pasos minimos, con su recalculo",
                    "La capacidad con su doble delta (R103) y el delta de sistema",
                    "La comparacion sobre la interseccion, no sobre el total",
                    "`docs/operations/resolucion-ejes-v98.md`",
                    "ADR 0235 · el estado de la manifestacion, con veredicto por eje",
                    "`real-progress.md` con la cifra nueva (R161)",
                ],
            ),
            (
                8,
                "La cascada y el release",
                6,
                0,
                [
                    "La cascada, en el orden exacto, despues del ultimo documento",
                    "Decision de release, con las dos delta",
                    "ADR 0236 · decision de release, con las siete predicciones por fila",
                    "Publicar las falsadas con su tabla (R108)",
                    "`docs/operations/prompt98-final.md` con los enteros leidos del ledger",
                    "`check-fase.py 9` en verde",
                    "La puerta desde el worktree, sobre el commit",
                    "El tag, despues de la puerta en verde",
                ],
            ),
            (
                9,
                "La deuda y el traspaso",
                4,
                0,
                [
                    "`check-constancia.py` sobre la ronda 98",
                    "Las cuatro del agente del traspaso 97, una por una",
                    "`audit-tickets.py` con cero huerfanos",
                    "`docs/operations/reglas-que-gobiernan-v98.md` (R145)",
                    "El libro de obra en verde y las horas reales",
                    "El traspaso, con generaciones declaradas y ejecutadas (R166)",
                ],
            ),
        ],
    },
}


def _elegir_ronda(argv: list[str]) -> int | None:
    if "--ronda" in argv:
        i = argv.index("--ronda")
        if i + 1 >= len(argv):
            print("--ronda necesita un numero", file=sys.stderr)
            return None
        try:
            return int(argv[i + 1])
        except ValueError:
            print(f"--ronda no es un entero: {argv[i + 1]}", file=sys.stderr)
            return None
    return max(PLANES) if PLANES else None


def _validar(plan: dict[str, object]) -> list[str]:
    """Los tres enteros del libro tienen que cuadrar con la lista, o no es un libro de obra.

    Devuelve la lista de problemas en vez de salir al primero: quien llama los imprime todos
    juntos, que es lo que hace utilizable un guardián (misma salida que `check-rules.py`).
    """
    fases_plan = plan["fases"]
    assert isinstance(fases_plan, list)
    declaradas = plan["fases_declaradas"]
    tickets_declarados = plan["tickets_declarados"]
    presupuesto = plan["presupuesto_declarado"]
    margen = plan["margen_declarado"]
    reparto = [len(f[4]) for f in fases_plan]
    problemas: list[str] = []
    if len(fases_plan) != declaradas:
        problemas.append(f"fases escritas {len(fases_plan)} != declaradas {declaradas}")
    if sum(reparto) != tickets_declarados:
        problemas.append(f"el reparto {reparto} suma {sum(reparto)} != {tickets_declarados}")
    generado = sum(f[3] for f in fases_plan)
    if generado + margen != presupuesto:
        faltan = f"{generado} + {margen} != {presupuesto}"
        problemas.append(f"las generaciones no cuadran: {faltan}")
    return problemas


def main() -> int:
    argv = sys.argv[1:]
    ronda = _elegir_ronda(argv)
    if ronda is None:
        return 1
    plan = PLANES.get(ronda)
    if plan is None:
        faltan = ", ".join(str(r) for r in sorted(PLANES))
        print(f"la ronda {ronda} no esta en PLANES (hay: {faltan})", file=sys.stderr)
        print("anade su plan como dato; no escribas otro script por ronda", file=sys.stderr)
        return 1

    problemas = _validar(plan)
    if problemas:
        for p in problemas:
            print(f"  x {p}", file=sys.stderr)
        return 1

    fases_plan = plan["fases"]
    assert isinstance(fases_plan, list)
    tickets_declarados = plan["tickets_declarados"]
    declaradas = plan["fases_declaradas"]
    presupuesto = plan["presupuesto_declarado"]
    generado = sum(f[3] for f in fases_plan)
    margen = plan["margen_declarado"]
    reparto = [len(f[4]) for f in fases_plan]

    # El nombre del acta viaja en el plan: la ronda 96 lo llevaba clavado en este bucle y una
    # segunda ronda habria escrito actas con el sufijo de la anterior, que es un artefacto que
    # existe y no se lee (R159).
    sufijo = str(plan.get("sufijo", f"v{ronda}"))

    fases: list[dict[str, object]] = []
    tickets: list[dict[str, object]] = []
    contador = 0
    for fase, titulo, est_h, gen, titulos in fases_plan:
        ids = []
        for titulo_ticket in titulos:
            contador += 1
            tid = f"T{contador}"
            ids.append(tid)
            tickets.append(
                {
                    "id": tid,
                    "fase": fase,
                    "titulo": titulo_ticket,
                    "estado": "abierto",
                    "artefacto": f"docs/operations/fase-{fase}-closures-{sufijo}.md",
                    "comando": f"python scripts/check-fase.py {fase}",
                    "estimado_h": round(est_h / len(titulos), 2),
                }
            )
        fases.append(
            {
                "id": fase,
                "titulo": f"Fase {fase} · {titulo}",
                "tickets": ids,
                "estado": "abierto",
                "artefacto": f"docs/operations/fase-{fase}-closures-{sufijo}.md",
                "verificado_con": f"python scripts/check-fase.py {fase}",
                "est_h": est_h,
                # R129 exige la clave en todas las fases; `None` declara "aun no medida", que es
                # distinto de un cero y de copiar la estimacion.
                "real_h": None,
                "generaciones": gen,
                "sha": "",
            }
        )

    ids_esperados = [f"T{i}" for i in range(1, tickets_declarados + 1)]
    obtenidos = [t["id"] for t in tickets]
    if obtenidos != ids_esperados:
        print("los ids no son contiguos desde T1: R130 falla", file=sys.stderr)
        return 1

    libro = {
        "ronda": ronda,
        "base": plan["base"],
        "tickets_declarados": tickets_declarados,
        "fases_declaradas": declaradas,
        "reparto_declarado_en_el_prompt": plan["reparto_declarado_en_el_prompt"],
        "reparto_contado_en_el_libro": reparto,
        "presupuesto_declarado": presupuesto,
        "generaciones_por_fase": generado,
        "margen_declarado": margen,
        "nota_de_estados": (
            "Los tickets y las fases no empezados usan `abierto`, no `pendiente`: R131 prohibe "
            "`pendiente`. Al cerrar, `cerrado` si la hipotesis se confirmo, `falsado` si se midio "
            "y no, `propuesta_con_ADR` si no se ejecuto. R51: los tres con su tabla o sus campos."
        ),
        "nota_de_comandos": (
            "Cada ticket nace con el comando de la puerta de su fase y el acta de su fase como "
            "artefacto. Al cerrarlo se sustituyen por el artefacto propio y su comando literal, "
            "que es lo que R29 exige."
        ),
        "nota_hallazgo_ledger": plan["nota_hallazgo_ledger"],
        "nota_de_conteo": plan["nota_de_conteo"],
        "nota_de_horas": plan.get("nota_de_horas"),
        "est_h_suma_de_las_cabeceras": sum(f[2] for f in fases_plan),
        "siguiente_fase": 0,
        "cerrada": False,
        "fases": fases,
        "tickets": tickets,
    }

    destino = RAIZ / "rounds" / f"v{ronda}" / "ledger.json"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(libro, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"escrito {destino.relative_to(RAIZ)}")
    print(f"fases {len(fases)} · tickets {len(tickets)} · generaciones {generado} + {margen}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
