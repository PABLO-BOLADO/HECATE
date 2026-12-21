"""Deja constancia de la medicion de tests que acaba de hacer `scripts/verify.sh`.

Uso::

    python scripts/tests-verdes.py <destino> <ejecutados_pytest> <cargo_ok>

Escribe un JSON con `medido: true`, la ronda vigente de `examples/ronda-vigente.json`, el estado
de `cargo test` y el recuento de pytest que la propia puerta ya leyo. La puerta lo escribe en
`target/tests-verdes.json`, fuera del arbol versionado, para no ensuciar git.

Para publicar la medicion (y que `scripts/compute-capacity.py` la lea en el item
`tests_en_verde`) se copia a `examples/tests-verdes.json` y se commitea. El saneamiento de 2026-12
lo exige asi porque el item devolvia `1.0` escrito a mano: una medicion que no se guarda no se
puede distinguir de una constante.
"""

from __future__ import annotations

import datetime as dt
import json
import pathlib
import sys

RAIZ = pathlib.Path(__file__).resolve().parents[1]


def main(argv: list[str]) -> int:
    """Escribe el JSON en `argv[1]`; devuelve 0 si lo escribio y 1 si faltan argumentos."""
    if len(argv) < 4:
        print(__doc__, file=sys.stderr)
        return 1
    destino = pathlib.Path(argv[1])
    ejecutados = int(argv[2])
    cargo = argv[3]
    ronda_path = RAIZ / "examples" / "ronda-vigente.json"
    ronda = None
    if ronda_path.is_file():
        ronda = json.loads(ronda_path.read_text(encoding="utf-8")).get("ronda")
    datos = {
        "medido": True,
        "generado_por": "scripts/verify.sh",
        "ronda": ronda,
        "cargo": cargo,
        "ejecutados": ejecutados,
        "fallidos": 0,
        "fecha": dt.datetime.now(tz=dt.UTC).date().isoformat(),
    }
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(datos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"  . medicion de tests en {destino}")
    print("    para publicarla: copiala a examples/tests-verdes.json y commitearla")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
