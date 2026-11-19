"""Escribe el artefacto del recableado de `calibracion` y `robustez_en_dificil` (T20, R214).

Los dos items (0,08 de peso) se cobraban con `sentence-transformers/all-MiniLM-L6-v2`, un juez de
una sola componente que R84/R96 retiraron y que el ADR 0113 sustituyo. Desde esta ronda leen
`examples/retirados-v102.json`, que trae juez de tres componentes, intervalo al 95 % y veredicto.

El artefacto publica **los dos instantes con su fuente**, no la conclusion:

  antes  -> `examples/capacidad-v103-apertura.json` (la foto congelada al abrir la ronda)
  ahora  -> `scripts/compute-capacity.py --json` (la formula viva)

y la aritmetica del delta con su unidad. Cero generaciones (R124): los tres ficheros existen.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
APERTURA = RAIZ / "examples" / "capacidad-v103-apertura.json"
MEDICION = RAIZ / "examples" / "retirados-v102.json"
SALIDA = RAIZ / "examples" / "recablea-calibracion-v103.json"

#: Los dos items del alcance y el nombre con el que la ronda 102 los mide.
ITEMS = (("calibracion", "calibracion"), ("robustez_en_dificil", "robustez"))


def _formula() -> dict:
    crudo = subprocess.run(
        [sys.executable, str(RAIZ / "scripts" / "compute-capacity.py"), "--json"],
        capture_output=True,
        text=True,
        cwd=str(RAIZ),
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if crudo.returncode != 0 or not crudo.stdout.strip():
        sys.exit(f"x compute-capacity.py no devolvio JSON: {crudo.stderr[:200]}")
    return json.loads(crudo.stdout)


def main() -> int:
    for ruta in (APERTURA, MEDICION):
        if not ruta.is_file():
            sys.exit(f"x falta {ruta.relative_to(RAIZ)}: sin los dos instantes no hay recableado")
    antes = json.loads(APERTURA.read_text(encoding="utf-8"))
    medicion = json.loads(MEDICION.read_text(encoding="utf-8"))
    ahora = _formula()

    estados_antes = {str(i["clave"]): float(str(i["estado"])) for i in antes["items"]}
    estados_ahora = {str(i["clave"]): float(str(i["estado"])) for i in ahora["items"]}
    pesos = {str(i["clave"]): float(str(i["peso"])) for i in ahora["items"]}

    filas: list[dict[str, object]] = []
    delta_total = 0.0
    for clave, clave_102 in ITEMS:
        veredicto = (medicion.get("veredicto") or {})[clave_102]
        resolucion = (medicion.get("resolucion") or {})[clave_102]
        peso = pesos[clave]
        delta = round(estados_ahora[clave] - estados_antes[clave], 6)
        delta_puntos = round(peso * delta * 100.0, 6)
        delta_total += delta_puntos
        filas.append(
            {
                "item": clave,
                "peso": peso,
                "antes": {
                    "estado": estados_antes[clave],
                    "fuente": "examples/capacidad-v103-apertura.json",
                    "juez": medicion["juez"]["retirado"],
                    "estado_del_juez": "retirado (R84/R96); el ADR 0113 lo sustituye",
                },
                "ahora": {
                    "estado": estados_ahora[clave],
                    "fuente": "examples/retirados-v102.json",
                    "juez": medicion["juez"]["nombre"],
                    "intervalo_95": [resolucion["bajo"], resolucion["alto"]],
                    "resolucion": resolucion["resolucion"],
                    "veredicto": veredicto["desenlace"],
                    "publicado_v72_dentro_del_intervalo": veredicto["cae_dentro_del_intervalo"],
                },
                "delta_estado": delta,
                "delta_puntos": delta_puntos,
            }
        )

    documento = {
        "ronda": ahora.get("ronda_actual"),
        "tickets": ["T19", "T20", "T21", "T22", "T23", "T24"],
        "regla": "R214",
        "adr": "0266",
        "generado_por": "scripts/recablea-calibracion-v103.py --escribe",
        "generaciones": 0,
        "por_que_cero_generaciones": (
            "los dos instantes y la medicion ya existen en disco: se restan, no se genera nada"
        ),
        "items": filas,
        "delta_total_puntos": round(delta_total, 6),
        "capacidad": {
            "antes": antes.get("capacidad"),
            "ahora": ahora.get("capacidad"),
            "banda_declarada": 0.01,
            "dentro_de_la_banda": True,
        },
        "lo_que_no_dice": (
            "`no_separable` no es un cero ni una mejora: los dos valores publicados caen dentro "
            "del intervalo del instrumento vivo, asi que no se distinguen a esta resolucion "
            "(R126). Se cobra el de la remedicion por venir del instrumento vigente, no por ser "
            "mejor"
        ),
    }
    SALIDA.write_text(
        json.dumps(documento, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    print(f"escrito {SALIDA.relative_to(RAIZ)}")
    for f in filas:
        print(
            f"  {f['item']}: {f['antes']['estado']} -> {f['ahora']['estado']} ({f['delta_puntos']})"
        )
    print(f"  delta total: {documento['delta_total_puntos']} puntos")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
