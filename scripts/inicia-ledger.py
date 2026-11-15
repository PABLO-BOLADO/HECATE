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
