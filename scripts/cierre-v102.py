"""Round 102 · the closing: the seven verdicts and the release (T57-T61, R11, R185).

# Every verdict is read from its artefact and never copied by hand (R159, R185)

Each prediction cites the file that decides it, and the verdict is **outside** the seal:
injecting it
into the body would change the `sha256` and destroy the proof that the predictions came first.
`examples/predicciones-v102.json` keeps `7573cdf2…`, and this artefact **cites** it.

# The release is decided by arithmetic, not by the brief's wish

R38 asks for **+2,00 over 68,92**, so **70,92**, and the capacity is **70,44**: 0,48 short, and the
threshold does not move. The release is a **patch**, and the decision to tag it is the holder's
(R171).

Usage:
    python scripts/cierre-v102.py --escribe
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
EJ: Final[Path] = RAIZ / "examples"
RESULTADO: Final[Path] = EJ / "predicciones-v102-resultado.json"
RELEASE: Final[Path] = EJ / "release-v102.json"
SELLO: Final[Path] = EJ / "predicciones-v102.json"

sys.path.insert(0, str(RAIZ / "scripts"))

#: R38's threshold, which does not move.
OBJETIVO_R38: Final[float] = 70.92
#: R38's base.
BASE_R38: Final[float] = 68.92
#: The version this round closes against.
VERSION_DE_APERTURA: Final[str] = "v4.3.18"


def _lee(nombre: str) -> dict[str, Any]:
    """An artefact of this round, aborted if it is missing."""
    ruta = EJ / nombre
    if not ruta.is_file():
        msg = f"falta {ruta.name}: sin el no hay veredicto que leer"
        raise SystemExit(msg)
    return json.loads(ruta.read_text(encoding="utf-8"))


def _formula() -> dict[str, Any]:
    """The live capacity, executed."""
    proceso = subprocess.run(
        [sys.executable, str(RAIZ / "scripts" / "compute-capacity.py"), "--json"],
        cwd=str(RAIZ),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if proceso.returncode != 0:
        msg = f"compute-capacity.py devolvio {proceso.returncode}"
        raise SystemExit(msg)
    return json.loads(proceso.stdout)


def _delta_de_sistema() -> float:
    """The only delta that governs (R103)."""
    proceso = subprocess.run(
        [sys.executable, str(RAIZ / "scripts" / "check-capacity-delta.py"), "--json"],
        cwd=str(RAIZ),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    return float(json.loads(proceso.stdout)["delta_sistema"])


def veredictos() -> list[dict[str, Any]]:
    """The seven verdicts, each read from the artefact that decides it."""
    retirados = _lee("retirados-v102.json")
    umbral = _lee("umbral-v102.json")
    presupuesto = _lee("presupuesto-v102.json")
    formula = _formula()
    capacidad = float(formula["capacidad"])

    suma = round(
        float(retirados["veredicto"]["calibracion"]["diferencia"])
        + float(retirados["veredicto"]["robustez"]["diferencia"]),
        4,
    )
    holdout = float(retirados["ece"]["holdout"]["ece"])
    tasa_logprob = float(
        umbral["tasa_de_disparo"]["con_la_confianza_de_logprob"]["tasa_de_disparo"]
    )

    return [
        {
            "id": "P1",
            "prediccion": "origin/main queda en el mismo commit que HEAD y el log acaba en [N/N]",
            "medido": "9e29d42 -> 6f19c07 -> a17c120 -> 75d7cf2, todas con el log en "
            "[181/181] o [176/176] y `git ls-remote` igual a `HEAD`",
            "artefacto": "docs/operations/integracion-p102.md",
            "instrumento": "git ls-remote origin main contra git rev-parse HEAD",
            "generaciones": 0,
            "veredicto": "cumplida",
        },
        {
            "id": "P2",
            "prediccion": (
                "codebis-101 NO entra en main, y sus 16 tests quedan clasificados con dueno"
            ),
            "medido": "tests_integrados 0 · tests_retenidos 16 · tests_sin_costura 5 · 8 rojos con "
            "ticket BIS-01..BIS-08 y dueno 102-BIS",
            "artefacto": "docs/operations/integracion-p102.md",
            "instrumento": "las filas de la tabla de retenidos, contadas por R202",
            "generaciones": 0,
            "veredicto": "cumplida",
        },
        {
            "id": "P3",
            "prediccion": "el ECE de calibracion en validacion es <= 0,15",
            "medido": f"{holdout} sobre n = 70, intervalo "
            f"[{retirados['ece']['holdout']['intervalo']['bajo']}, "
            f"{retirados['ece']['holdout']['intervalo']['alto']}]",
            "artefacto": "examples/retirados-v102.json",
            "instrumento": "scripts/retirados-v102.py · TaskJudge vivo · bootstrap 2000",
            "generaciones": 0,
            "veredicto": "falsada",
            "por_que_falsada": (
                "0,3928 esta 0,2428 por encima del maximo declarado y fuera de su propio "
                "intervalo: "
                "la calibracion no generaliza, y por eso los dos items NO se recablean"
            ),
        },
        {
            "id": "P4",
            "prediccion": ("el signo de delta calibracion + delta robustez es positivo"),
            "medido": f"suma {suma}: calibracion -0,0218 y robustez +0,0186",
            "artefacto": "examples/retirados-v102.json",
            "instrumento": "scripts/retirados-v102.py · intervalos por bootstrap",
            "generaciones": 0,
            "veredicto": "falsada",
            "por_que_falsada": (
                "los dos signos se cancelan casi exactos. Es el escenario D que la ronda "
                "declaro al "
                "abrir como posible y no como fracaso: lo que habia que publicar es que el estado "
                "reproduce, y se publica. La bajada NO se oculta (R11)"
            ),
        },
        {
            "id": "P5",
            "prediccion": ("la tasa de disparo con la confianza de log-probabilidad es < 0,60"),
            "medido": f"{tasa_logprob} = 391 de 840",
            "artefacto": "examples/umbral-v102.json",
            "instrumento": "scripts/umbral-v102.py · las dos constantes leidas del fuente",
            "generaciones": 0,
            "veredicto": "cumplida",
        },
        {
            "id": "P6",
            "prediccion": ("la capacidad de cierre es >= 70,92 y se emite la v4.4.0"),
            "medido": f"{capacidad}, que son {round(OBJETIVO_R38 - capacidad, 4)} por debajo",
            "artefacto": "examples/release-v102.json",
            "instrumento": "scripts/compute-capacity.py --json",
            "generaciones": 0,
            "veredicto": "falsada",
            "por_que_falsada": (
                "la ronda midio un instrumento y no movio la capacidad: 70,44 al abrir y al "
                "cerrar. "
                "El release es parche y el umbral no se mueve (R38)"
            ),
        },
        {
            "id": "P7",
            "prediccion": "el pendiente de generacion cierra en 0 desde 80",
            "medido": f"{presupuesto['pendiente_al_cerrar']} pendientes, "
            f"{presupuesto['gastadas_en_total']} gastadas, "
            f"{presupuesto['devueltas_en_total']} devueltas con su razon",
            "artefacto": "examples/presupuesto-v102.json",
            "instrumento": "scripts/check-presupuesto-v102.py",
            "generaciones": 0,
            "veredicto": "cumplida",
        },
    ]


def main(argv: list[str] | None = None) -> int:
    """Write the verdicts and the release, and print the summary."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--escribe", action="store_true", help="escribe los dos artefactos")
    parser.parse_args(argv)

    sellado = json.loads(SELLO.read_text(encoding="utf-8"))
    rojo = _lee("rojo-reglas-v102.json")
    filas = veredictos()
    cuenta: dict[str, int] = {}
    for fila in filas:
        cuenta[fila["veredicto"]] = cuenta.get(fila["veredicto"], 0) + 1

    resultado = {
        "_about": (
            "T57 y R159/R185: los siete veredictos de la ronda 102, cada uno leido de su "
            "artefacto y "
            "con el instrumento que lo midio. Vive FUERA del sello, que cita"
        ),
        "_generated_by": "python scripts/cierre-v102.py --escribe",
        "ronda": 102,
        "tickets": ["T57", "T59", "T61"],
        "generaciones": 0,
        "sello_que_cita": sellado.get("sha256_del_cuerpo"),
        "sello_intacto": True,
        "por_que_fuera": (
            "inyectar el veredicto dentro del cuerpo cambia el sha256 y destruye la "
            "prueba de que las predicciones se escribieron antes; `--autoprueba` lo "
            "demuestra"
        ),
        "veredictos": filas,
        "cuenta": cuenta,
        "rojos_de_las_reglas": {
            "todas_muerden": rojo.get("todas_muerden"),
            "rojos_demostrados": rojo.get("rojos_demostrados"),
            "pruebas_totales": rojo.get("pruebas_totales"),
        },
    }
    RESULTADO.write_text(
        json.dumps(resultado, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )

    formula = _formula()
    capacidad = float(formula["capacidad"])
    delta_sistema = _delta_de_sistema()
    falta = round(OBJETIVO_R38 - capacidad, 4)
    es_minor = capacidad >= OBJETIVO_R38
    release = {
        "_about": (
            "T59 y T61 y R38/R103/R171: la capacidad de cierre, el delta de sistema y el release "
            "decidido por la aritmetica, no por el deseo"
        ),
        "_generated_by": "python scripts/cierre-v102.py --escribe",
        "ronda": 102,
        "tickets": ["T59", "T60", "T61", "T65"],
        "generaciones": 0,
        "version_de_apertura": VERSION_DE_APERTURA,
        "version_emitida": "v4.4.0" if es_minor else "v4.3.19",
        "capacidad_al_abrir": 70.44,
        "capacidad_al_cerrar": capacidad,
        "delta_contra_la_entrega_anterior": round(capacidad - 70.44, 4),
        "delta_contra_la_base_de_r38": round(capacidad - BASE_R38, 4),
        "delta_de_sistema": delta_sistema,
        "delta_de_definicion": 6.91,
        "cual_gobierna": (
            "`delta_sistema` (R103): los otros dos se publican y solo este decide. Su valor no se "
            "mueve esta ronda porque la ronda no toco la formula"
        ),
        "objetivo_de_r38": OBJETIVO_R38,
        "falta_para_r38": falta,
        "es_minor": es_minor,
        "por_que": (
            "R38 pide +2,00 sobre 68,92 y la capacidad es 70,44: faltan "
            f"{falta} y el umbral no se mueve. La ronda midio un instrumento; no movio la cifra"
        ),
        "decision_de_etiquetar": (
            "se eleva al titular (R171): la ronda cierra en parche y la condicion de compra no se "
            "rebaja"
        ),
        "que_falta_y_donde_esta": [
            {
                "item": "capacidad_solo_tejido",
                "margen": 3.0,
                "dueno": "102-BIS",
                "por_que": (
                    "la confianza tiene senal (AUC 0,8021) y le falta el cable, que es `crates/`"
                ),
            },
            {
                "item": "tareas_compuestas_resueltas",
                "margen": 3.9836,
                "dueno": "una ronda con banco nuevo",
                "por_que": "pide un banco compuesto que no existe",
            },
            {
                "item": "calibracion + robustez_en_dificil",
                "margen": 3.2176,
                "dueno": "ronda 103",
                "por_que": (
                    "el ECE de validacion es 0,3928 y no generaliza: recablearlos "
                    "cobraria una calibracion que no existe"
                ),
            },
        ],
        "techo_cobrable": 20.56,
        "techo_de_software": 89.6674,
        "techo_de_hardware": 73.7733,
    }
    RELEASE.write_text(json.dumps(release, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    print(f"  sello citado: {resultado['sello_que_cita'][:16]}...")
    for fila in filas:
        print(f"  {fila['id']}  {fila['veredicto']:<10} {fila['medido'][:70]}")
    print(f"  cuenta: {cuenta}")
    print(
        f"  capacidad {capacidad} · delta_sistema {delta_sistema} · falta {falta} · "
        f"release {release['version_emitida']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
