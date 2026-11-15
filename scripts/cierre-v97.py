#!/usr/bin/env python3
"""Cierra el libro de obra de la ronda 97: el sha y las horas de cada fase, y el registro de cierre.

# Por que existe

`check-constancia.py` ponia la ronda en rojo con razon: seis fases `cerrado` **sin `sha`**, y el
`sha` es lo unico que ata lo que el libro afirma a un objeto que existe en git. Un libro que dice
`cerrado` sin decir sobre que commit no se puede comprobar, y por tanto no es un libro.

Y al escribir esto aparece el segundo defecto, que llevaba **quince rondas** abierto: `check-rules.py`
lee el registro de cierre de la ronda **mas alta que exista** (`round-closure-v*.json`), y el mas alto
era **`v82`**. Las rondas 83 a 97 no emitieron el suyo, asi que R51 y R55 daban verde validando
sesenta tickets de hace quince rondas. Verde y correcto se leen igual, y por eso nadie lo vio: es el
defecto de R159 —un artefacto que existe y no se lee— en su forma espejo, **un artefacto que se lee y
es de otra ronda**.

# Las horas, y de donde salen

No hay cronometro por ticket, y un cronometro inventado es peor que ninguno. Lo que si hay es git:

- **horas reales de una fase** = tiempo transcurrido entre los commits que la cierran, con un **techo
  de 3 h por intervalo**. El techo esta declarado y es uniforme: las dos corridas de `verify.sh` de
  una puerta son ~1,5 h, asi que un intervalo mas largo que 3 h contiene una pausa y contarlo entero
  seria contar la noche. **El transcurrido crudo se publica al lado del topado**, para que el lector
  vea las dos cifras.
- **horas reales de un ticket** = las de su fase repartidas entre sus tickets. Es un **reparto**, no
  una medida, y el registro lo dice con esas palabras en `fuente_del_real`. Inventar una medida por
  ticket seria peor: dos trenes de trabajo en la misma fase no se separan con un reloj.

# El sha de cada fase

Se deriva del asunto del commit, no de una lista escrita a mano: las fases 0 a 5 marcan `v97-f<N>` y
las 6 y 7 marcan `fase <N>`. La fase 7 tiene tres commits (dos de contenido y uno de arreglo) y el sha
que se publica es el **ultimo**, que es el que la puerta verifico.

Uso::

    .venv/Scripts/python.exe scripts/cierre-v97.py
    .venv/Scripts/python.exe scripts/cierre-v97.py --comprobar
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

RAIZ = Path(__file__).resolve().parents[1]
LIBRO = RAIZ / "rounds" / "v97" / "ledger.json"
REGISTRO = RAIZ / "examples" / "round-closure-v97.json"

#: Base de la ronda: el commit que cerro la 96. Es el cero de la primera fase.
BASE = "e243854"

#: Techo por intervalo, en horas. Ver el docstring: una pausa no es trabajo.
TECHO_H = 3.0

#: Estados que un cierre admite (R51). `abierto` no esta entre ellos a proposito.
VALIDOS = ("cerrado", "falsado", "propuesta_con_ADR")


def _git(*args: str) -> str:
    """Ejecuta git en la raiz y devuelve la salida sin el salto final."""
    git = shutil.which("git") or "git"
    salida = subprocess.run(
        [git, *args],
        cwd=str(RAIZ),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=True,
    )
    return salida.stdout.rstrip("\n")


def _fase_del_asunto(asunto: str) -> int | None:
    """La fase que el asunto del commit declara, o `None` si no declara ninguna."""
    marca = re.search(r"v97-f(\d+)", asunto)
    if marca:
        return int(marca.group(1))
    fase = re.search(r"\bfase (\d+)", asunto)
    return int(fase.group(1)) if fase else None


def _commits() -> list[dict[str, Any]]:
    """Los commits de la ronda, del mas viejo al mas nuevo, con su fase y su instante."""
    crudo = _git("log", f"{BASE}..HEAD", "--reverse", "--pretty=format:%H|%ct|%s")
    commits: list[dict[str, Any]] = []
    for linea in crudo.splitlines():
        sha, instante, asunto = linea.split("|", 2)
        commits.append(
            {
                "sha": sha,
                "ts": int(instante),
                "asunto": asunto,
                "fase": _fase_del_asunto(asunto),
            }
        )
    return commits


def _horas_por_fase(commits: list[dict[str, Any]]) -> tuple[dict[int, float], dict[int, float]]:
    """Horas de cada fase, topadas y crudas.

    Devuelve `(topadas, crudas)`. Se recorre la lista en orden: cuando un commit abre una fase, el
    intervalo que cuenta es el que lo separa del commit anterior —que puede ser de otra fase— y
    cuando la continua, el que lo separa del anterior de la misma fase. Asi el tiempo de la puerta
    que se corre **entre** dos commits de una fase entra en esa fase y no se pierde.
    """
    topadas: dict[int, float] = {}
    crudas: dict[int, float] = {}
    anterior = int(_git("show", "-s", "--format=%ct", BASE))
    for commit in commits:
        fase = commit["fase"]
        if fase is None:
            anterior = commit["ts"]
            continue
        bruto = max(0.0, (commit["ts"] - anterior) / 3600.0)
        crudas[fase] = crudas.get(fase, 0.0) + bruto
        topadas[fase] = topadas.get(fase, 0.0) + min(bruto, TECHO_H)
        anterior = commit["ts"]
    return topadas, crudas


def _sha_por_fase(commits: list[dict[str, Any]]) -> dict[int, str]:
    """El sha del **ultimo** commit de cada fase: el que la puerta verifico."""
    shas: dict[int, str] = {}
    for commit in commits:
        if commit["fase"] is not None:
            shas[commit["fase"]] = commit["sha"][:7]
    return shas


def _horas_de_la_fase_en_curso() -> float:
    """Horas de la fase 8: del ultimo commit de la 7 hasta ahora, con el mismo techo.

    La fase 8 no tiene commit todavia cuando este script corre —lo escribe el— asi que su reloj se
    para aqui. Se publica con esa salvedad y no se disimula: el numero es reproducible restando el
    commit de la fase 8 al de la fase 7, y saldra igual o mayor.
    """
    ultimo = int(_git("show", "-s", "--format=%ct", "HEAD"))
    ahora = int(datetime.now(tz=UTC).timestamp())
    return min(max(0.0, (ahora - ultimo) / 3600.0), TECHO_H)


def main() -> int:
    comprobar = "--comprobar" in sys.argv[1:]
    libro = json.loads(LIBRO.read_text(encoding="utf-8"))
    commits = _commits()
    if not commits:
        print(f"no hay commits en {BASE}..HEAD: la ronda no ha empezado")
        return 1

    shas = _sha_por_fase(commits)
    topadas, crudas = _horas_por_fase(commits)
    en_curso = _horas_de_la_fase_en_curso()

    abiertos = [t["id"] for t in libro["tickets"] if t.get("estado") not in VALIDOS]
    if abiertos:
        print(f"el libro tiene {len(abiertos)} tickets fuera de R51: {', '.join(abiertos)}")
        print("un cierre no publica tickets abiertos: se cierran antes, o se cierran falsados")
        return 1

    for fase in libro["fases"]:
        numero = int(fase["id"])
        if numero == 8:
            fase["sha"] = ""
            fase["real_h"] = round(en_curso, 2)
            continue
        fase["sha"] = shas.get(numero, "")
        fase["real_h"] = round(topadas.get(numero, 0.0), 2)

    total_real = round(sum(float(f["real_h"]) for f in libro["fases"]), 2)
    total_crudo = round(sum(crudas.values()) + en_curso, 2)
    total_est = round(sum(float(f["est_h"]) for f in libro["fases"]), 2)
    declaradas_fase = sum(int(f.get("generaciones_declaradas", 0)) for f in libro["fases"])
    ejecutadas = sum(int(f.get("generaciones_ejecutadas", 0)) for f in libro["fases"])
    libro["est_h_suma_de_las_cabeceras"] = total_est
    libro["real_h_medido_en_git"] = total_real
    libro["nota_de_horas_reales"] = (
        "`real_h` de cada fase es el tiempo transcurrido entre los commits que la cierran, con un "
        f"techo de {TECHO_H:.0f} h por intervalo —las dos corridas de `verify.sh` de una puerta son "
        "~1,5 h, asi que un intervalo mas largo contiene una pausa—. Se publica medido, no estimado: "
        "`python scripts/cierre-v97.py` lo recalcula desde `git log`. El transcurrido **sin topar** "
        f"es {total_crudo} h y no se esconde."
    )

    tickets: list[dict[str, Any]] = []
    for fase in libro["fases"]:
        numero = int(fase["id"])
        suyos = [t for t in libro["tickets"] if int(t["fase"]) == numero]
        if not suyos:
            continue
        reparto = float(fase["real_h"]) / len(suyos)
        for ticket in suyos:
            estimado = float(ticket["estimado_h"])
            real = round(reparto, 2)
            tickets.append(
                {
                    "id": ticket["id"],
                    "titulo": ticket["titulo"],
                    "fase": numero,
                    "estado": ticket["estado"],
                    "ruta_pedida": ticket.get("artefacto", ""),
                    "artefacto": ticket.get("artefacto", ""),
                    "estimado_h": estimado,
                    "real_h": real,
                    "desvio_pct": round((real - estimado) / estimado * 100.0, 1)
                    if estimado > 0
                    else None,
                    "fuente_del_estimado": (
                        f"la cabecera de la fase {numero} ({fase['est_h']} h) repartida entre sus "
                        f"{len(suyos)} tickets"
                    ),
                    "fuente_del_real": (
                        "reparto del tiempo transcurrido de la fase, medido en git; no es un "
                        "cronometro por ticket"
                    ),
                    "motivo": ticket["titulo"],
                    "adr": "",
                }
            )

    registro = {
        "generado_por": "scripts/cierre-v97.py",
        "ronda": 97,
        "version": "v4.3.15",
        "reglas": ["R51", "R55", "R103", "R108", "R129", "R131", "R166"],
        "total_planificado": int(libro["tickets_declarados"]),
        "total_filas": len(tickets),
        "por_estado": {
            estado: sum(1 for t in tickets if t["estado"] == estado) for estado in VALIDOS
        },
        "prohibidos": sum(1 for t in tickets if t["estado"] not in VALIDOS),
        "estimado_total_h": total_est,
        "real_total_h": total_real,
        "generaciones": {
            "declaradas": int(libro["presupuesto_declarado"]),
            "declaradas_en_las_fases": declaradas_fase,
            "margen": int(libro["margen_declarado"]),
            "ejecutadas": ejecutadas,
            "devueltas": int(libro["presupuesto_declarado"]) - ejecutadas,
            "de_donde": (
                "`generaciones_declaradas` y `generaciones_ejecutadas` son campos separados en cada "
                "fase: el campo unico que habia valia 280 en la fase 2 (presupuesto) y 282 en la "
                "fase 3 (ejecutadas) y sumarlas daba 562 sobre 460 (R161)"
            ),
            "quien_se_paso": (
                "la fase 3 declaro 140 y ejecuto 282; el exceso de 142 viaja con su causa en su acta "
                "(R166). La fase 2 declaro 280 y ejecuto 0, devueltas"
            ),
        },
        "horas": {
            "topadas_h": total_real,
            "transcurridas_sin_topar_h": total_crudo,
            "techo_por_intervalo_h": TECHO_H,
            "de_donde": "`git log --reverse --pretty=%ct` desde "
            f"`{BASE}`; cada fase suma los intervalos que la separan de la anterior",
            "lo_que_no_es": (
                "no es un cronometro por ticket: dentro de una fase el reparto entre sus tickets es "
                "una division, y el registro lo dice en cada fila"
            ),
        },
        "nota_de_la_ronda_83_a_la_97": (
            "las rondas 83 a 97 no emitieron `round-closure-v<ronda>.json`, y `check-rules.py` lee el "
            "de numero mas alto: R51 y R55 daban verde sobre los sesenta tickets de la ronda 82. "
            "Este fichero cierra ese hueco y las dos reglas pasan a leer el de la ronda 97 sin tocar "
            "el codigo, porque ya eligen por numero"
        ),
        "tickets": tickets,
    }

    if comprobar:
        print(
            json.dumps(
                {k: v for k, v in registro.items() if k != "tickets"}, indent=1, ensure_ascii=False
            )
        )
        print(f"tickets: {len(tickets)}")
        return 0

    REGISTRO.write_text(json.dumps(registro, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    LIBRO.write_text(json.dumps(libro, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"escrito {REGISTRO.relative_to(RAIZ).as_posix()}: {len(tickets)} tickets")
    print(
        f"escrito {LIBRO.relative_to(RAIZ).as_posix()}: sha y horas de {len(libro['fases'])} fases"
    )
    for fase in libro["fases"]:
        print(
            f"  fase {fase['id']}: sha {fase['sha'] or '(sin commit todavia)':8} "
            f"est {fase['est_h']:>2} h · real {fase['real_h']:>5} h"
        )
    print(f"  TOTAL: est {total_est} h · real {total_real} h (transcurrido {total_crudo} h)")
    print(
        f"  GENERACIONES: {libro['presupuesto_declarado']} declaradas · {ejecutadas} ejecutadas · "
        f"{int(libro['presupuesto_declarado']) - ejecutadas} devueltas"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
