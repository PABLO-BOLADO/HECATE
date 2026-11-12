"""Construye `rounds/v93/ledger.json` y aborta si las tres cuentas de R132 no cuadran.

El libro es el que manda (R129): no se escribe `tickets_declarados` a mano, se cuenta. Este script
declara el reparto que el §6 del prompt escribe en sus cabeceras, cuenta el que resulta de sus
rangos, y aborta si el total no es el mismo. Es la misma lección que el cuarto número de la puerta:
la cabecera dice 8 en la fase 3 y 8 en la fase 9, y los rangos dan 9 y 7.
"""

from __future__ import annotations

import json
import pathlib

RAIZ = pathlib.Path("c:/Users/josep/OneDrive/Escritorio/HECATE")
DESTINO = RAIZ / "rounds" / "v93" / "ledger.json"

FASES: list[tuple[int, str, list[tuple[str, float]]]] = [
    (
        0,
        "Baseline, el contrato completo y las cinco reglas",
        [
            ("Baseline fisico, las doce cifras y las tres hipotesis", 1.0),
            ("Las siete predicciones escritas antes de medir", 0.5),
            ("ADR 0198 · la errata del ADR 0197 y el precio de haberla publicado", 1.0),
            ("ADR 0199 · el contrato tiene tres parametros y los tres se verifican", 1.0),
            ("ADR 0200 · la meta declara su unidad", 0.75),
            ("ADR 0201 y 0202 · el brazo truncado y el presupuesto repartido", 1.0),
            ("R154 a R158 en check-rules, verify.sh 137 y docs/verify.md", 2.0),
            ("Ledger de la ronda, presupuesto repartido y palancas", 0.75),
            ("Traspaso probado: cortar, abrir y reanudar", 1.0),
        ],
    ),
    (
        1,
        "Los tres parametros caracterizados",
        [
            ("El contrato de la ronda 92: que declara y que deja fuera", 0.5),
            ("El tope de max_tokens de la ronda 92, leido del binario", 0.5),
            ("finish_reason no esta en el volcado: el corte es invisible", 0.75),
            ("build-contrato-v93.py con los tres parametros y su sha256_conjunto", 1.5),
            ("La plantilla como tercer parametro, no como detalle del arnes", 0.75),
            ("El tope nuevo y su justificacion en tokens por tarea", 0.75),
            ("El arnes publica finish_reason en cada respuesta", 1.0),
            ("examples/contrato-generacion-v93.json con su huella", 0.75),
        ],
    ),
    (
        2,
        "La unidad del throughput",
        [
            ("La constante pasa a META_THROUGHPUT_TOKENS_S", 0.5),
            ("El estado del item con la misma unidad arriba y abajo", 0.75),
            ("El factor 31,25 recalculado desde el artefacto, no citado", 1.0),
            ("La correccion del enunciado: 17,2259 es una corrida, 17,2919 el agregado", 0.5),
            ("Campo unidad en los 25 items de compute-capacity.py --json", 1.25),
            ("examples/throughput-v93.json con la conversion completa", 0.75),
            ("P1 contrastada contra la banda 0,4323 +- 0,02", 0.5),
            ("La capacidad con la unidad corregida, medida", 0.75),
            ("ADR 0200 cerrado con la cifra y la subida publicadas", 0.5),
        ],
    ),
    (
        3,
        "El brazo truncado, re-medido",
        [
            ("Medidor con el contrato nuevo y un tope que no corta", 1.5),
            ("Las 140 tareas del brazo sin instruccion", 2.5),
            ("Las 35 de la cola del brazo con instruccion", 1.0),
            ("cuenta-truncadas-v93.py: finish_reason contado, no estimado", 1.25),
            ("examples/truncamiento-v93.json con truncadas y n por brazo", 0.75),
            ("P3 contrastada: el porcentaje truncado del brazo con instruccion", 0.5),
            ("P2 contrastada: la nota del brazo sin instruccion sin corte", 0.75),
            ("La interseccion sin truncamiento, si el umbral del 20 % la exige", 1.0),
            ("docs/operations/truncamiento-v93.md con la direccion del sesgo", 1.0),
        ],
    ),
    (
        4,
        "Contrato definitivo y formato por categoria",
        [
            ("El trade re-emitido sobre la interseccion o sobre el banco entero", 1.25),
            ("Nota y tokens del trade, con su tasa de corte al lado", 0.75),
            ("El formato por categoria: que plantilla pide cada una", 1.0),
            ("El contrato definitivo, sellado y con los tres parametros", 1.0),
            ("ADR 0198 con el veredicto medido, no con el que se esperaba", 0.75),
            ("El delta de capacidad del trade, recalculado", 0.75),
            ("La comparacion sobre la interseccion y no entre bancos distintos", 0.75),
            ("El acta de la fase con las cuatro cifras", 0.5),
        ],
    ),
    (
        5,
        "Los cuatro bancos compuestos",
        [
            ("El medidor compuesto con el contrato nuevo", 1.5),
            ("Banco 1, re-medido", 2.0),
            ("Banco 2, re-medido", 2.0),
            ("Banco 3, re-medido", 2.0),
            ("Banco 4, re-medido", 2.0),
            ("P4 contrastada: dos confirmaciones o mas de los cuatro bancos", 0.75),
            ("P5 contrastada: la base del cuello de 7/61 a 10/61 o mas", 0.75),
            ("El sello del banco, recalculable con sha256", 1.0),
            ("La interseccion de los cuatro bancos, publicada", 0.75),
            ("El acta de la fase con las 244 generaciones ejecutadas", 0.5),
        ],
    ),
    (
        6,
        "El item compuesto y la deuda V90-4",
        [
            ("tareas_compuestas_resueltas con la cifra de hoy", 1.0),
            ("El margen del item, recalculado", 0.75),
            ("V90-4 cerrada con tabla o falsada con tabla", 1.0),
            ("La condicion del item 0,029 -> 0,53, con su valor y su distancia", 0.75),
            ("El delta de capacidad del item compuesto", 0.75),
            ("La ablacion de composicion (R106), no el barajado", 1.25),
            ("El acta y el cierre de la deuda con su sha", 0.5),
            ("ADR del item compuesto y de su cuello", 1.0),
        ],
    ),
    (
        7,
        "Capacidad, ejes y tablero",
        [
            ("La capacidad de la ronda, medida contra la base de R38", 1.0),
            ("Los cuatro ejes con su resolucion declarada", 1.0),
            ("Coherencia sigue retirada por su control, y se dice", 0.5),
            ("La manifestacion de los cuatro ejes", 1.0),
            ("El tablero por margen x antiguedad, recalculado", 1.0),
            ("RONDA_ACTUAL a 93 y la antiguedad de todas las fuentes", 1.0),
            ("El techo de R38 con la cifra de hoy, no con la de la ronda 92", 0.75),
            ("El acta de la fase", 0.5),
        ],
    ),
    (
        8,
        "Auditoria de conclusiones y huecos",
        [
            ("Las conclusiones de la ronda 92, una por una", 1.0),
            ("Cuales se sostienen y cuales se reabren, con su criterio", 1.0),
            ("Los huecos declarados que siguen abiertos", 0.75),
            ("La deuda del ledger de la 92: la fase 9 sin sha", 0.5),
            ("Reglas creadas contra reglas que gobiernan", 1.0),
            ("El hardware: la recomendacion re-emitida con la capacidad de hoy", 0.75),
            ("Las siete predicciones contrastadas, sin redondear", 1.0),
            ("El acta de la auditoria", 0.5),
        ],
    ),
    (
        9,
        "Techo, hardware y release",
        [
            ("El techo recalculado con la cifra final", 0.75),
            ("La decision de hardware con la capacidad de hoy", 0.75),
            ("ADR 0203 · la decision de release", 1.0),
            ("CHANGELOG y version, con el numero que toca", 0.5),
            ("real-progress con la cifra final y su fuente por fila", 0.75),
            ("El bloque de cierre de la seccion 7", 0.5),
            ("El tag y la puerta en verde sobre el commit", 1.0),
        ],
    ),
]

# Lo que el §6 del prompt escribe en sus CABECERAS. La fase 3 dice 8 y sus rangos dan 9; la fase 9
# dice 8 y sus rangos dan 7. Los dos errores se compensan y el total es 84 igualmente.
DECLARADO_EN_EL_PROMPT = [9, 8, 9, 8, 8, 10, 8, 8, 8, 8]
TECHO = 90


def main() -> int:
    tickets: list[dict[str, object]] = []
    fases: list[dict[str, object]] = []
    numero = 1
    for fase_id, titulo, filas in FASES:
        ids: list[str] = []
        horas = 0.0
        for texto, estimado in filas:
            tid = f"T{numero}"
            ids.append(tid)
            horas += estimado
            tickets.append(
                {
                    "id": tid,
                    "fase": fase_id,
                    "titulo": texto,
                    "estado": "abierto",
                    "artefacto": f"docs/operations/fase-{fase_id}-closures-v93.md",
                    "comando": f"bash scripts/check-fase.py {fase_id}",
                    "estimado_h": estimado,
                }
            )
            numero += 1
        fases.append(
            {
                "id": fase_id,
                "titulo": f"Fase {fase_id} · {titulo}",
                "tickets": ids,
                "estado": "abierto",
                "artefacto": f"docs/operations/fase-{fase_id}-closures-v93.md",
                "verificado_con": (
                    f"python scripts/check-fase.py {fase_id} && python scripts/check-constancia.py"
                ),
                "est_h": round(horas, 2),
                "real_h": None,
                "sha": None,
            }
        )

    reparto = [len(f["tickets"]) for f in fases]
    total = len(tickets)

    # Las tres cuentas de R132, comprobadas ANTES de escribir el fichero.
    if sum(reparto) != total:
        raise SystemExit(f"el reparto {reparto} suma {sum(reparto)} y hay {total} tickets")
    if sum(DECLARADO_EN_EL_PROMPT) != total:
        raise SystemExit(
            f"las cabeceras del prompt suman {sum(DECLARADO_EN_EL_PROMPT)} y hay {total} tickets"
        )
    if total > TECHO:
        raise SystemExit(f"{total} tickets pasa del techo duro {TECHO}")

    datos = {
        "ronda": 93,
        "base": "v4.3.10 (8d2e898)",
        "tickets_declarados": total,
        "nota_de_conteo": (
            "El §6 del prompt 93 declara 9 + 8 + 9 + 8 + 8 + 10 + 8 + 8 + 8 + 8 = 84 en sus "
            "cabeceras, pero sus propios rangos dan 9 en la fase 3 (T27-T35) y 7 en la fase 9 "
            "(T78-T84). Los dos errores se compensan y el total es 84, que es lo que importa; el "
            "libro cuenta los rangos y no la cabecera, igual que el cuarto numero de la puerta "
        ),
        "reparto_declarado_en_el_prompt": DECLARADO_EN_EL_PROMPT,
        "reparto_contado_en_el_libro": reparto,
        "nota_de_comandos": (
            "Cada ticket nace con el comando de la puerta de su fase y el acta de su fase como "
            "artefacto. Al cerrarlo se sustituyen por el artefacto propio y su comando literal, "
            "que es lo que R29 exige y lo que `estado-ronda.py` imprime para reanudar (R130). El "
            "inventario de R29 es `docs/operations/ticket-inventory.json`, no este libro."
        ),
        "siguiente_fase": 0,
        "fases": fases,
        "tickets": tickets,
        "cerrada": False,
    }

    DESTINO.parent.mkdir(parents=True, exist_ok=True)
    DESTINO.write_text(
        json.dumps(datos, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    print(f"  . {DESTINO.relative_to(RAIZ)}: {total} tickets, {len(fases)} fases")
    print(f"  . reparto contado: {reparto} = {total}")
    print(f"  . cabeceras del prompt: {DECLARADO_EN_EL_PROMPT} = {sum(DECLARADO_EN_EL_PROMPT)}")
    print(f"  . horas estimadas: {sum(f['est_h'] for f in fases):.2f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
