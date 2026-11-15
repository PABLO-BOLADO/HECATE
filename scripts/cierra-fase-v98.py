#!/usr/bin/env python3
"""Cierra una fase del libro de obra de la ronda 98 leyendo su acta (R51, R129, R131).

# Por que existe

`check-constancia.py` pone la ronda en rojo si una fase `cerrado` no dice el `sha` sobre el que se
cerro, y la ronda 97 lo pago seis veces. Aqui el `sha` **no se escribe**: se deriva del asunto del
commit (`v98-f<N>`), y las horas reales se derivan del reloj de git con un techo declarado, como en
la ronda 97.

# Lo que hace, y lo que no

| hace | no hace |
| --- | --- |
| marca los tickets con el estado y el artefacto del acta | no inventa estados que el acta no diga |
| marca la fase `cerrado` con su artefacto y su verificador | no cierra una fase cuyo acta falte |
| deriva el `sha` del commit y las horas de git | no escribe el `sha` de una fase sin commit |
| recalcula `siguiente_fase` | no decide cual es la siguiente: la primera no cerrada |

Uso::

    .venv/Scripts/python.exe scripts/cierra-fase-v98.py 0
    .venv/Scripts/python.exe scripts/cierra-fase-v98.py 0 --comprobar
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
LIBRO = RAIZ / "rounds" / "v98" / "ledger.json"

#: Base de la ronda: el commit que cerro la 97.
BASE = "2a3e7ef"

#: Techo por intervalo, en horas. Dos corridas de `verify.sh` son ~1,5 h: un intervalo mas largo
#: contiene una pausa y contarlo entero seria contar la noche.
TECHO_H = 3.0

VALIDOS = ("cerrado", "falsado", "propuesta_con_ADR")


def _git(*args: str) -> str:
    git = shutil.which("git") or "git"
    return subprocess.run(
        [git, *args],
        cwd=str(RAIZ),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=True,
    ).stdout.rstrip("\n")


def _acta(fase: int) -> Path:
    return RAIZ / "docs" / "operations" / f"fase-{fase}-closures-v98.md"


def _filas(acta: Path) -> list[dict[str, str]]:
    """Las filas `| **Txx** | estado | artefacto | ...` del acta."""
    filas: list[dict[str, str]] = []
    for linea in acta.read_text(encoding="utf-8", errors="replace").splitlines():
        limpia = linea.strip()
        if not limpia.startswith("| **T"):
            continue
        celdas = [c.strip() for c in limpia.strip("|").split("|")]
        if len(celdas) < 3:
            continue
        filas.append(
            {
                "ticket": re.sub(r"[*`]", "", celdas[0]).strip(),
                "estado": re.sub(r"[*`]", "", celdas[1]).strip().lower(),
                "artefacto": re.sub(r"[*`]", "", celdas[2]).strip(),
            }
        )
    return filas


def _sha_de_la_fase(fase: int) -> str:
    """El **ultimo** commit cuyo asunto declara `v98-f<fase>`, o vacio si no hay ninguno."""
    crudo = _git("log", f"{BASE}..HEAD", "--reverse", "--pretty=format:%h|%s")
    encontrados = [
        sha
        for sha, asunto in (linea.split("|", 1) for linea in crudo.splitlines())
        if re.search(rf"v98-f{fase}\b", asunto)
    ]
    return encontrados[-1] if encontrados else ""


def _horas(fases: list[dict[str, object]]) -> tuple[dict[int, float], dict[int, float]]:
    """Horas por fase: topadas y crudas, desde el `ctime` de los commits."""
    crudo = _git("log", f"{BASE}..HEAD", "--reverse", "--pretty=format:%ct|%s")
    topadas: dict[int, float] = {}
    crudas: dict[int, float] = {}
    anterior = int(_git("show", "-s", "--format=%ct", BASE))
    for linea in crudo.splitlines():
        instante, asunto = linea.split("|", 1)
        marca = re.search(r"v98-f(\d+)", asunto) or re.search(r"\bfase (\d+)", asunto)
        if not marca:
            anterior = int(instante)
            continue
        fase = int(marca.group(1))
        bruto = max(0.0, (int(instante) - anterior) / 3600.0)
        crudas[fase] = crudas.get(fase, 0.0) + bruto
        topadas[fase] = topadas.get(fase, 0.0) + min(bruto, TECHO_H)
        anterior = int(instante)
    return topadas, crudas


def _horas_en_curso(fase: int) -> float:
    """Horas de una fase sin commit todavia: del ultimo commit hasta ahora, con el mismo techo."""
    ultimo = int(_git("show", "-s", "--format=%ct", "HEAD"))
    ahora = int(datetime.now(tz=UTC).timestamp())
    return min(max(0.0, (ahora - ultimo) / 3600.0), TECHO_H)


def _marca_tickets(suyos: list[dict[str, object]], filas: dict[str, dict[str, str]]) -> list[str]:
    """Marca cada ticket con el estado y el artefacto de su acta, o devuelve los problemas.

    Se saca de `main` por el mismo motivo que `check-fase.py` saco `_comprobar_fila`: cuando `main`
    pasa de doce ramas, la que se olvida es siempre la que devuelve rojo.
    """
    problemas: list[str] = []
    if len(suyos) != len(filas):
        problemas.append(f"el libro tiene {len(suyos)} tickets, el acta {len(filas)}")
    for ticket in suyos:
        fila = filas.get(str(ticket["id"]))
        if not fila:
            problemas.append(f"{ticket['id']}: no aparece en el acta")
            continue
        if fila["estado"] not in VALIDOS:
            problemas.append(f"{ticket['id']}: estado «{fila['estado']}» no es de R51")
            continue
        if not (RAIZ / fila["artefacto"]).is_file():
            problemas.append(f"{ticket['id']}: el artefacto {fila['artefacto']} no existe")
            continue
        ticket["estado"] = fila["estado"]
        ticket["artefacto"] = fila["artefacto"]
    return problemas


def main() -> int:
    if len(sys.argv) < 2:
        print("uso: cierra-fase-v98.py <fase> [--comprobar]", file=sys.stderr)
        return 2
    fase = int(sys.argv[1])
    comprobar = "--comprobar" in sys.argv[1:]
    acta = _acta(fase)
    if not acta.is_file():
        print(
            f"falta el acta {acta.relative_to(RAIZ).as_posix()}: no se cierra lo que no se escribio"
        )
        return 1

    libro = json.loads(LIBRO.read_text(encoding="utf-8"))
    filas = {f["ticket"]: f for f in _filas(acta)}
    if not filas:
        print(f"el acta no tiene filas de ticket: {acta.relative_to(RAIZ).as_posix()}")
        return 1

    suyos = [t for t in libro["tickets"] if int(t["fase"]) == fase]
    problemas = _marca_tickets(suyos, filas)
    if problemas:
        for p in problemas:
            print(f"  x {p}")
        return 1

    topadas, crudas = _horas(libro["fases"])
    for registro in libro["fases"]:
        numero = int(registro["id"])
        if numero == fase:
            sha = _sha_de_la_fase(fase)
            registro["sha"] = sha
            registro["real_h"] = round(topadas.get(fase, _horas_en_curso(fase)), 2)
            registro["artefacto"] = acta.relative_to(RAIZ).as_posix()
            registro["verificado_con"] = f"python scripts/check-fase.py {fase}"
            registro["estado"] = "cerrado"

    abiertas = [int(f["id"]) for f in libro["fases"] if f.get("estado") != "cerrado"]
    libro["siguiente_fase"] = min(abiertas) if abiertas else None
    libro["cerrada"] = not abiertas
    total_real = round(sum(float(f.get("real_h", 0) or 0) for f in libro["fases"]), 2)
    libro["real_h_medido_en_git"] = total_real
    libro["nota_de_horas_reales"] = (
        "`real_h` de cada fase es el tiempo transcurrido entre los commits que la cierran, con un "
        f"techo de {TECHO_H:.0f} h por intervalo (dos corridas de `verify.sh` son ~1,5 h). "
        "Se deriva con `python scripts/cierra-fase-v98.py <fase>`; el transcurrido sin topar es "
        f"{round(sum(crudas.values()), 2)} h y no se esconde."
    )

    if comprobar:
        print(json.dumps({f["id"]: f.get("estado") for f in libro["fases"]}, indent=1))
        return 0

    LIBRO.write_text(json.dumps(libro, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    registro = next(f for f in libro["fases"] if int(f["id"]) == fase)
    print(
        f"fase {fase} cerrada: {len(suyos)} tickets, sha {registro['sha'] or '(sin commit)'}, "
        f"est {registro['est_h']} h · real {registro['real_h']} h"
    )
    print(f"siguiente fase: {libro['siguiente_fase']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
