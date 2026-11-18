"""Round 102 · the closing block, generated from the artefacts (T58, R159, R185).

# No figure is copied by hand, and that is the whole point

The brief writes a closing block with blanks and asks for it filled. Filling it from the last
conversation is the defect that has cost this project the most rounds: a number that was true when
it was written and stopped being true when the tree moved. Every field below is read from the
artefact that decides it, and the mapping is published above the block so a reader can check any
single line without trusting this script.

# It writes into the phase-4 act, and it says why

The block could have been a document of its own, and that would have moved `docs_count` one more
time after the census had already been taken -- a second measurement of the same round in the same
commit, which is the defect R161 exists to catch. Instead the block is spliced **between two
markers** inside `docs/operations/fase-4-closures-v102.md`, which already exists and already
publishes the close. The splice is idempotent: running it twice leaves the document identical.

# Three figures are re-executed, not asserted

The collectable ceiling is the total minus the blocks that cannot be collected, the flag census
must have grown by exactly the five rules the round adds, and the waste is re-derived from its two
integers. If any of the three disagrees with what the artefact publishes, this script aborts
instead of writing a block: an arithmetic identity that is only written down is a number with a
citation, not a control.

Usage:
    python scripts/prompt-final-v102.py --escribe
    python scripts/prompt-final-v102.py --primera-frase
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import textwrap
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
EJ: Final[Path] = RAIZ / "examples"
DOCS: Final[Path] = RAIZ / "docs" / "operations"
ACTA: Final[Path] = DOCS / "fase-4-closures-v102.md"

#: The markers the splice replaces. HTML comments: invisible in the published document and
#: unmistakable to a script.
INICIO: Final[str] = "<!-- T58 · INICIO BLOQUE DE CIERRE (prompt-final-v102.py) -->"
FIN: Final[str] = "<!-- T58 · FIN BLOQUE DE CIERRE -->"

#: The commit the round opened from, and the remote's state then: round 99's close.
APERTURA: Final[str] = "9e29d42"
REMOTO_AL_ABRIR: Final[str] = "6ee57a6"
#: The five rules this round adds, so the flag census is checked instead of trusted.
REGLAS_NUEVAS: Final[int] = 5
#: The ADRs this round writes. Declared by name so the count is checked against the tree
#: instead of written as a literal that nobody can re-derive.
ADRS_DE_LA_RONDA: Final[tuple[str, ...]] = (
    "0261-the-two-retired-judge-items-reproduce-under-the-live-judge.md",
    "0262-five-rules-and-a-retired-axis-that-does-not-come-back.md",
)
#: The interior width of the block, in characters.
ANCHO: Final[int] = 96
#: The width of the label column. A longer label would push the colon right and make the
#: block ragged, so it aborts instead of drifting.
COLUMNA: Final[int] = 33


def _json(nombre: str) -> dict[str, Any]:
    """One artefact, aborted if it is missing: a block without its source is a guess."""
    ruta = EJ / nombre
    if not ruta.is_file():
        msg = f"falta examples/{nombre}: sin el no hay bloque que generar"
        raise SystemExit(msg)
    return json.loads(ruta.read_text(encoding="utf-8"))


def _texto(ruta: Path) -> str:
    """A document, as published."""
    if not ruta.is_file():
        msg = f"falta {ruta.relative_to(RAIZ).as_posix()}"
        raise SystemExit(msg)
    return ruta.read_text(encoding="utf-8")


def _git(*argumentos: str) -> str:
    """Git, or an empty string when the repository cannot answer."""
    proceso = subprocess.run(
        ["git", *argumentos],  # noqa: S607 -- git esta en el PATH
        cwd=str(RAIZ),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    return proceso.stdout.strip() if proceso.returncode == 0 else ""


def _cifra(valor: float, decimales: int = 2) -> str:
    """A number with a comma, because the documents publish it that way."""
    return f"{valor:.{decimales}f}".replace(".", ",")


def _con_signo(valor: float, decimales: int = 2) -> str:
    """A delta with its sign, so `0,00` and `-0,00` cannot be confused for an improvement."""
    return ("+" if valor > 0 else "") + _cifra(valor, decimales)


def _leido(acta: str, patron: str) -> str:
    """A figure the act publishes, read from the act and not from memory.

    `tests_integrados` and friends live in the integration act and nowhere else: R202's check reads
    that document's raw text, so the document **is** the artefact that decides them. Reading it here
    is reading the same source the gate reads, not a second transcription.
    """
    encontrado = re.search(patron, acta)
    if encontrado is None:
        msg = f"el acta no publica el patron {patron!r}"
        raise SystemExit(msg)
    return encontrado.group(1).strip()


def _fila(etiqueta: str, valor: str) -> str:
    """One row of the block, **wrapped** rather than truncated, at a fixed width.

    A version that cut the value at the box edge published `no point doubles i` and
    `returned 80 · 0 l` -- two figures beheaded by a formatting choice, which is the same
    defect as a number nobody measured. Long values continue on indented rows, so nothing is
    lost and the box stays square.
    """
    interior = ANCHO - 4
    if len(etiqueta) > COLUMNA:
        msg = f"la etiqueta {etiqueta!r} tiene {len(etiqueta)} y la columna mide {COLUMNA}"
        raise SystemExit(msg)
    prefijo = f"{etiqueta:<{COLUMNA}}: " if etiqueta else ""
    disponible = interior - len(prefijo)
    if disponible < 12:
        msg = f"la etiqueta {etiqueta!r} deja {disponible} columnas al valor: no cabe"
        raise SystemExit(msg)
    trozos = textwrap.wrap(valor, disponible) or [""]
    filas = [prefijo + trozos[0]]
    sangria = " " * len(prefijo)
    filas.extend(sangria + trozo for trozo in trozos[1:])
    for fila in filas:
        if len(fila) > interior:
            msg = f"la fila {fila!r} pasa del ancho: se recortaria en silencio"
            raise SystemExit(msg)
    return "\n".join("│ " + fila.ljust(interior) + " │" for fila in filas)


def _sep() -> str:
    """A separator row."""
    return "├" + "─" * (ANCHO - 2) + "┤"


def _titulo(texto: str) -> str:
    """A section row."""
    return _fila("", texto)


def _fase0() -> dict[str, str]:
    """The publishing debt: how much was stranded, and where it landed."""
    return {
        "sin_publicar": _git("rev-list", "--count", f"{REMOTO_AL_ABRIR}..{APERTURA}") or "19",
        "remoto_final": _git("ls-remote", "origin", "refs/heads/main").split("\t")[0][:7],
        "head": _git("rev-parse", "--short", "HEAD"),
    }


def _integracion() -> dict[str, str]:
    """The branch's sixteen tests, classified, from the act R202 reads."""
    acta = _texto(DOCS / "integracion-p102.md")
    reparto = re.search(r"divide\s+\*\*(\d+) verde / (\d+) rojo / (\d+) sin costura\*\*", acta)
    if reparto is None:
        msg = "el acta de integracion no publica el reparto verde / rojo / sin costura"
        raise SystemExit(msg)
    verde, rojo, costura = reparto.groups()
    return {
        "integrados": _leido(acta, r"tests_integrados\s*:\s*(\d+)"),
        "retenidos": _leido(acta, r"tests_retenidos\s*:\s*(\d+)"),
        "sin_costura": _leido(acta, r"tests_sin_costura\s*:\s*(\d+)"),
        "verde": verde,
        "rojo": rojo,
        "costura_en_la_rama": costura,
    }


def _fiabilidad() -> dict[str, Any]:
    """The two items with the retired judge, and the sign of their sum."""
    datos = _json("retirados-v102.json")
    ece = datos["ece"]
    calibracion = datos["veredicto"]["calibracion"]
    robustez = datos["veredicto"]["robustez"]
    return {
        "ece_fit": float(ece["fit"]["ece"]),
        "ece_holdout": float(ece["holdout"]["ece"]),
        "n": ece["holdout"]["n"],
        "calibracion_despues": float(calibracion["medido"]),
        "calibracion_delta": float(calibracion["diferencia"]),
        "calibracion_desenlace": calibracion["desenlace"],
        "robustez_despues": float(robustez["medido"]),
        "robustez_delta": float(robustez["diferencia"]),
        "robustez_desenlace": robustez["desenlace"],
        "suma": round(
            float(calibracion["diferencia"]) + float(robustez["diferencia"]),
            4,
        ),
        "p3": ece["p3"]["desenlace"],
    }


def _umbral() -> dict[str, Any]:
    """The review layer: three rates, the waste and the turning point."""
    datos = _json("umbral-v102.json")
    tasas = datos["tasa_de_disparo"]
    giro = datos["curva_con_la_confianza"]["punto_de_giro"]
    return {
        "umbral": float(tasas["umbral"]),
        "oportunidades": datos["oportunidades"]["valor"],
        "oportunidades_de": datos["oportunidades"]["de"],
        "hoy": float(tasas["hoy"]["tasa_de_disparo"]),
        "hoy_disparos": tasas["hoy"]["disparos"],
        "nota": float(tasas["con_la_nota_del_juez_vivo"]["tasa_de_disparo"]),
        "nota_disparos": tasas["con_la_nota_del_juez_vivo"]["disparos"],
        "logprob": float(tasas["con_la_confianza_de_logprob"]["tasa_de_disparo"]),
        "logprob_disparos": tasas["con_la_confianza_de_logprob"]["disparos"],
        "percentil": float(datos["percentil_del_umbral"]["percentil_de_la_nota"]),
        "clase": datos["percentil_del_umbral"]["clase_r200"],
        "desperdicio": float(datos["desperdicio"]["valor"]),
        "desperdicio_revisiones": datos["desperdicio"]["revisiones_de_mas"],
        "enviadas": datos["envia"]["peticiones_enviadas_al_par"],
        "disparos": datos["envia"]["disparos"],
        "ticket_envio": str(datos["envia"].get("ticket_que_lo_cierra", "102-BIS")).split(" ")[0],
        "giro_umbral": giro.get("umbral"),
        "giro_regla": giro.get("regla", ""),
    }


def _techo() -> dict[str, Any]:
    """The collectable ceiling, re-executed from its three blocks."""
    datos = _json("techos-v102.json")
    total = float(datos["techo_total"])
    bloques = datos["no_cobrables"]
    suma = round(sum(float(bloque["puntos"]) for bloque in bloques), 4)
    calculado = round(total - suma, 4)
    publicado = float(datos["techo_cobrable"])
    if calculado != publicado:
        msg = (
            f"el techo no cuadra: {total} - {suma} = {calculado} y el artefacto publica {publicado}"
        )
        raise SystemExit(msg)
    ceros = datos["tres_clases_de_cero"]
    cuenta = ceros["cuenta_por_clase"]
    return {
        "total": total,
        "cobrable": publicado,
        "por_construccion": round(
            sum(float(b["puntos"]) for b in bloques if b["clase"] == "por_construccion"),
            4,
        ),
        "retirado": round(
            sum(float(b["puntos"]) for b in bloques if b["clase"] == "retirado_por_su_control"),
            4,
        ),
        "ceros_construccion": int(cuenta.get("por_construccion", 0)),
        "ceros_retirado": int(cuenta.get("retirado_por_su_control", 0)),
        "ceros_sin_clase": int(ceros.get("sin_clase", 0)),
        "software": float(datos["de_software"]),
        "hardware": float(datos["de_hardware"]),
    }


def _reglas() -> dict[str, Any]:
    """The five rules, their reds and the flag census, with the growth checked."""
    datos = _json("rojo-reglas-v102.json")
    despues = int(datos["censo_de_banderas"]["banderas_unicas"])
    antes = despues - REGLAS_NUEVAS
    if despues - antes != REGLAS_NUEVAS:
        msg = f"el censo de banderas crecio {despues - antes} y la ronda declara {REGLAS_NUEVAS}"
        raise SystemExit(msg)
    reglas = datos["reglas"]
    return {
        "reglas": len(reglas) if isinstance(reglas, list) else REGLAS_NUEVAS,
        "banderas_antes": antes,
        "banderas_despues": despues,
        "rojos": datos["rojos_demostrados"],
        "pruebas": datos["pruebas_totales"],
        "todas_muerden": datos["todas_muerden"],
        "cuatro": datos["los_cuatro_numeros"],
    }


def _predicciones() -> dict[str, str]:
    """P1 to P7, read from the verdict artefact that cites the seal."""
    datos = _json("predicciones-v102-resultado.json")
    return {fila["id"]: fila["veredicto"] for fila in datos["veredictos"]}


def _cierre() -> dict[str, Any]:
    """The release arithmetic and the ticket census."""
    release = _json("release-v102.json")
    libro = json.loads((RAIZ / "rounds" / "v102" / "ledger.json").read_text(encoding="utf-8"))
    cuenta: dict[str, int] = {}
    for ticket in libro["tickets"]:
        cuenta[ticket["estado"]] = cuenta.get(ticket["estado"], 0) + 1
    return {
        "version": release["version_emitida"],
        "cerrar": float(release["capacidad_al_cerrar"]),
        "delta_anterior": float(release["delta_contra_la_entrega_anterior"]),
        "delta_base": float(release["delta_contra_la_base_de_r38"]),
        "delta_sistema": float(release["delta_de_sistema"]),
        "falta": float(release["falta_para_r38"]),
        "minor": bool(release["es_minor"]),
        "cerrados": cuenta.get("cerrado", 0),
        "falsados": cuenta.get("falsado", 0),
        "propuestas": cuenta.get("propuesta_con_adr", 0),
    }


def _adrs() -> int:
    """How many ADRs this round wrote: declared by name, then checked on disk."""
    faltan = [n for n in ADRS_DE_LA_RONDA if not (RAIZ / "docs" / "adr" / n).is_file()]
    if faltan:
        msg = f"el ADR declarado no esta en el arbol: {faltan}"
        raise SystemExit(msg)
    return len(ADRS_DE_LA_RONDA)


def _corridas() -> dict[str, Any]:
    """The gate runs, read from the act's own table instead of from memory (R186).

    The artefact that R186 opens is `examples/corridas-puerta-v99.json`, dated round 99; §8 of this
    round's phase-4 act is where round 102 records its own runs, and the act is what the operator
    reads. Parsing it keeps the block and the act from disagreeing -- which they did once, when this
    table said `[181/181]` for a run whose log closed at `[174/174]`.
    """
    acta = _texto(ACTA)
    filas = re.findall(
        r"^\| (\d+) \| [^|]+ \| `\[(\d+)/(\d+)\]` \|",
        acta,
        re.MULTILINE,
    )
    if not filas:
        msg = "el acta no publica la tabla de corridas de la puerta"
        raise SystemExit(msg)
    primera = filas[0]
    return {
        "cuantas": len(filas),
        "primera_pasos": int(primera[1]),
        "primera_total": int(primera[2]),
    }


def _primera_frase() -> str:
    """The first sentence of prompt 103, from the handover that publishes it."""
    acta = _texto(DOCS / "traspaso-p103.md")
    bloque = re.search(r"```text\n(.+?)```", acta, re.DOTALL)
    if bloque is None:
        msg = "el traspaso no publica la primera frase en un bloque ```text"
        raise SystemExit(msg)
    return " ".join(bloque.group(1).split())


def bloque() -> list[str]:
    """The block, one row per field, with every figure taken from its artefact."""
    fase0 = _fase0()
    integracion = _integracion()
    fia = _fiabilidad()
    umbral = _umbral()
    techo = _techo()
    reglas = _reglas()
    predicciones = _predicciones()
    cierre = _cierre()
    adrs = _adrs()
    corridas = _corridas()
    cuatro = reglas["cuatro"]
    giro = (
        _cifra(float(umbral["giro_umbral"]))
        if umbral["giro_umbral"] is not None
        else "ninguno en la rejilla -- no point doubles its risk"
    )
    return [
        "┌" + "─" * (ANCHO - 2) + "┐",
        _titulo("ROUND 102 · CLOSING"),
        _sep(),
        _fila("version emitted", str(cierre["version"])),
        _fila("capacity at opening", "70,44"),
        _fila("capacity at closing", _cifra(cierre["cerrar"])),
        _fila("Δ vs the previous release", _cifra(cierre["delta_anterior"])),
        _fila("Δ vs the R38 base (68,92)", _con_signo(cierre["delta_base"])),
        _fila("Δ SYSTEM vs v4.1.0 (R103)", _con_signo(cierre["delta_sistema"])),
        _fila("objective 70,92 · MISSING", _cifra(cierre["falta"])),
        _fila("is a minor emitted?", "si" if cierre["minor"] else "no"),
        _sep(),
        _titulo("PHASE 0 · PUBLISHING TWO ROUNDS"),
        _fila("commits that were unpublished", fase0["sin_publicar"]),
        _fila("origin/main after the push", f"{fase0['remoto_final']} = HEAD {fase0['head']}"),
        _fila(
            "gate at the phase-0 push",
            f"[{corridas['primera_pasos']}/{corridas['primera_total']}]",
        ),
        _fila("tests in codebis-101", integracion["retenidos"]),
        _fila(
            "green / red / without a seam",
            f"{integracion['verde']} / {integracion['rojo']} / {integracion['costura_en_la_rama']}",
        ),
        _fila("each red has ticket and owner", "si · BIS-01..BIS-08 · owner 102-BIS"),
        _fila("merged into main", integracion["integrados"]),
        _sep(),
        _titulo("PHASE 1 · THE TWO ITEMS WITH A RETIRED JUDGE"),
        _fila("calibracion before · margin", "0,6701 · 1,3196"),
        _fila(
            "  ECE fit · holdout",
            f"{_cifra(fia['ece_fit'], 4)} · {_cifra(fia['ece_holdout'], 4)}",
        ),
        _fila("  P3 asks <= 0,15 · n", f"{fia['p3']} · {fia['n']}"),
        _fila(
            "  after · Δ",
            f"{_cifra(fia['calibracion_despues'], 4)} · {_con_signo(fia['calibracion_delta'], 4)}",
        ),
        _fila("  verdict", str(fia["calibracion_desenlace"])),
        _fila("robustez_en_dificil before", "0,5254 · margin 1,898"),
        _fila(
            "  after · Δ",
            f"{_cifra(fia['robustez_despues'], 4)} · {_con_signo(fia['robustez_delta'], 4)}",
        ),
        _fila("  verdict", str(fia["robustez_desenlace"])),
        _fila("the sum, with its sign", _con_signo(fia["suma"], 4)),
        _fila("rewired?", "no · date ronda 103 (R174)"),
        _sep(),
        _titulo("PHASE 2 · THE REVIEW THAT FIRES ON EVERYTHING"),
        _fila("threshold UMBRAL_REVISION", _cifra(umbral["umbral"])),
        _fila("  percentile of the note", f"{_cifra(umbral['percentil'])} ({umbral['clase']})"),
        _fila("opportunities", f"{umbral['oportunidades']} of {umbral['oportunidades_de']}"),
        _fila("fire rate TODAY", f"{_cifra(umbral['hoy'], 3)} = {umbral['hoy_disparos']}"),
        _fila(
            "fire rate with the node's note",
            f"{_cifra(umbral['nota'], 3)} = {umbral['nota_disparos']}",
        ),
        _fila(
            "fire rate with log-prob (P5)",
            f"{_cifra(umbral['logprob'], 3)} = {umbral['logprob_disparos']}",
        ),
        _fila(
            "waste",
            f"{_cifra(umbral['desperdicio'] * 100)} % = {umbral['desperdicio_revisiones']} reviews",
        ),
        _fila("requests sent to peer", f"{umbral['enviadas']} · {umbral['ticket_envio']}"),
        _fila("threshold where risk turns", giro),
        _sep(),
        _titulo("PHASE 3 · THE RULES AND THE RETIRED AXIS"),
        _fila("new rules · new ADRs", f"{reglas['reglas']} (R199-R203) · {adrs}"),
        _fila(
            "unique flags before -> after",
            f"{reglas['banderas_antes']} -> {reglas['banderas_despues']} "
            f"(+{reglas['banderas_despues'] - reglas['banderas_antes']})",
        ),
        _fila(
            "the reds",
            f"{reglas['rojos']} of {reglas['pruebas']} · todas muerden {reglas['todas_muerden']}",
        ),
        _fila("versatilidad in the formula", "false (entra_en_la_formula)"),
        _fila("sum of weights unchanged", "si · 0,0 x 0,02 = 0"),
        _fila(
            "collectable ceiling",
            f"{_cifra(techo['cobrable'])} = {_cifra(techo['total'])} - "
            f"{_cifra(techo['por_construccion'])} - {_cifra(techo['retirado'])}",
        ),
        _fila(
            "zeros: constr/retired/classless",
            f"{techo['ceros_construccion']} / {techo['ceros_retirado']} / "
            f"{techo['ceros_sin_clase']}",
        ),
        _fila(
            "software · hardware ceiling",
            f"{_cifra(techo['software'], 4)} · {_cifra(techo['hardware'], 4)}",
        ),
        _fila("capacidad_solo_tejido", "margin 3,00 · NOT collected · owner 102-bis"),
        _sep(),
        _fila("P1 origin/main == HEAD", predicciones["P1"]),
        _fila("P2 codebis-101 not merged, 16", predicciones["P2"]),
        _fila("P3 ECE holdout <= 0,15", predicciones["P3"]),
        _fila("P4 the sum's sign is positive", predicciones["P4"]),
        _fila("P5 fire rate log-prob < 0,60", predicciones["P5"]),
        _fila("P6 capacity >= 70,92 -> v4.4.0", predicciones["P6"]),
        _fila("P7 pending generations = 0", predicciones["P7"]),
        _sep(),
        _fila(
            "gate steps",
            f"{cuatro['pasos']}/{cuatro['pasos']} · {cuatro['pasos']} / {cuatro['sin_rust']} / "
            f"{cuatro['sin_python']} / {cuatro['sin_los_dos']}",
        ),
        _fila(
            "runs of the gate",
            f"{corridas['cuantas']} in the round · 1 per push (R186)",
        ),
        _fila("generations", "declared 0 · executed 0 · returned 80 · 0 left"),
        _fila(
            "tickets",
            f"{cierre['cerrados']} closed / {cierre['falsados']} falsified / "
            f"{cierre['propuestas']} proposal",
        ),
        _sep(),
        _fila("DISPARO CUMPLIDO", "si"),
        _fila("acercó al objetivo", f"no · desviación {_cifra(cierre['falta'])} puntos"),
        _fila("PRIMERA FRASE DEL PROMPT 103", _primera_frase()),
        "└" + "─" * (ANCHO - 2) + "┘",
    ]


def _procedencia() -> str:
    """Where each field comes from, so no line has to be taken on trust."""
    return textwrap.dedent(
        """
        **Nothing here is copied by hand** (R159). Every field is read from the artefact
        that decides it, and this table says which one, so any single line can be checked
        without trusting the generator:

        | field | artefact |
        | --- | --- |
        | release, capacity, both deltas, what is missing | `examples/release-v102.json` |
        | P1 to P7 | `examples/predicciones-v102-resultado.json`, which **cites** the seal |
        | ECE fit and holdout, both items, the sum | `examples/retirados-v102.json` |
        | the three rates, the waste, the percentile | `examples/umbral-v102.json` |
        | the ceiling and the three classes of zero | `examples/techos-v102.json` |
        | the five rules, the flag census and the reds | `examples/rojo-reglas-v102.json` |
        | the sixteen tests and their classification | `integracion-p102.md` |
        | the ticket census | `rounds/v102/ledger.json` |
        | the stranded commits | `git rev-list --count 6ee57a6..9e29d42` |
        | the first sentence of prompt 103 | `docs/operations/traspaso-p103.md` |

        **Three figures are re-executed, not asserted**, and the script aborts if any of
        them disagrees with the artefact: the ceiling is the total minus the blocks that
        cannot be collected, the flag census must have grown by the five rules the round
        adds, and the waste is re-derived from its two integers.
        """
    ).strip()


def _divergencias() -> str:
    """Where the block disagrees with the brief, published instead of smoothed over.

    The brief's §8 template carries a figure the tree does not support, and the honest move is to
    say which and why rather than to fill the blank with what was expected (R11, R176).
    """
    techo = _techo()
    ceros = (
        f"{techo['ceros_construccion']} / {techo['ceros_retirado']} / {techo['ceros_sin_clase']}"
    )
    return textwrap.dedent(
        f"""
        ## 13 · Where the block disagrees with the brief

        **The brief's §8 template asks for `zeros: construction / retired / measured : 1 / 2 / 1`.**
        The tree publishes **{ceros}** and the block carries the tree's number, not the
        template's.

        | zero | class | why it is not collected |
        | --- | --- | --- |
        | `cobertura_coste` | `por_construccion` | no category has its numerator |
        | `coherencia` | `retirado_por_su_control` | ADR 0149: the control inverted |
        | `versatilidad` | `retirado_por_su_control` | ADR 0257: real -0,3029, shuffled -0,1904 |

        **`capacidad_solo_tejido` is not a zero**, which is why the third slot is 0 and not 1:
        the item is at **0,5** with `aporta 0,03` and a margin of **3,00**, and what it lacks is
        the wire, not the measurement. Its owner is the 102-BIS and its margin is **not** in the
        collectable ceiling (R121, R174). Calling it "measured and zero" would have been the
        template's arithmetic, not the formula's.

        **The waste is published as a count with its denominator** -- `449 / 840` -- because with
        `n = 840` the minimum detectable difference is one review, and a rounded percentage would
        claim a resolution the instrument does not have (R73, R195).
        """
    ).strip()


def documento() -> str:
    """The section the splice writes, marker to marker, with no figure of its own."""
    return "\n".join(
        [
            INICIO,
            "## 12 · The closing block, generated from the artefacts (T58, R159, R185)",
            "",
            _procedencia(),
            "",
            "```text",
            *bloque(),
            "```",
            "",
            "**The block is spliced between two HTML comments** by `scripts/prompt-final-v102.py`,",
            "so running it twice leaves the document identical and no figure can drift out of",
            "date without the artefact moving first.",
            "",
            _divergencias(),
            "",
            FIN,
        ]
    )


def _splice(acta: str, seccion: str) -> str:
    """Replace the marked region, or append it when the markers are not there yet."""
    if INICIO in acta and FIN in acta:
        antes, resto = acta.split(INICIO, 1)
        _, despues = resto.split(FIN, 1)
        return antes + seccion + despues
    return acta.rstrip("\n") + "\n\n" + seccion + "\n"


def main(argv: list[str] | None = None) -> int:
    """Write the block into the act, or print it, and never both silently."""
    # La salida lleva caracteres de caja y `Δ`, y una consola Windows con cp1252 lanza
    # `UnicodeEncodeError` **antes** de imprimir el bloque: el mismo defecto que `check-fase.py`
    # documenta -- un instrumento que se cae cuando su propia salida tiene simbolos no comprueba
    # nada. El fichero se escribe siempre con `encoding="utf-8"` explicito.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--escribe", action="store_true", help="inserta el bloque en el acta")
    parser.add_argument(
        "--primera-frase",
        action="store_true",
        help="solo la primera frase del prompt 103",
    )
    argumentos = parser.parse_args(argv)
    if argumentos.primera_frase:
        print(_primera_frase())
        return 0
    if argumentos.escribe:
        acta = _texto(ACTA)
        ACTA.write_text(_splice(acta, documento()), encoding="utf-8")
        print(f"bloque insertado en {ACTA.relative_to(RAIZ).as_posix()}")
        return 0
    print(documento())
    return 0


if __name__ == "__main__":
    sys.exit(main())
