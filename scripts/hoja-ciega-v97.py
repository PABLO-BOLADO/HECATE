"""T43 · la hoja ciega de `creatividad` de la ronda 97, emitida y sellada, sin una sola etiqueta.

# Que hace y que no hace

**Emite** la hoja: las 20 filas de `creatividad`, con su enunciado, la respuesta del tejido, la
referencia y tres campos vacios (`etiqueta`, `motivo`, `persona`). **Sella** las filas con `sha256`
sobre la serializacion canonica y comprueba que el sello publicado en la ronda 95 **se recalcula**:
un sello que no se puede recalcular no sella.

**No rellena la etiqueta.** R125: la etiqueta humana la pone una persona, y mientras no la haya el
hueco sigue. Rellenarla aqui convertiria una medida en la opinion del agente, que es exactamente lo
que la regla existe para impedir — y ademas daria por pagada una ruta que no ha pagado nada.

# Por que el sello es el mismo que el de la ronda 95

Porque **las filas son las mismas**. El sello no se recalcula sobre un contenido nuevo: se recalcula
sobre el contenido que ya estaba sellado, y si no coincide el script aborta. Una hoja re-sellada
despues de ver un resultado no es ciega (R72), asi que la unica forma honesta de emitir la hoja de
esta ronda es no tocar ni una fila.

Uso:
    .venv/Scripts/python.exe scripts/hoja-ciega-v97.py
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
EJ: Final[Path] = RAIZ / "examples"
ORIGEN: Final[Path] = EJ / "hoja-ciega-creatividad-v95.json"
SALIDA: Final[Path] = EJ / "hoja-ciega-creatividad-v97.json"

#: Los separadores de la serializacion canonica. Sin ellos el `sha256` no reproduce el valor
#: publicado, y entonces el sello lo pudo escribir cualquiera a mano (leccion de la ronda 88).
SEPARADORES: Final[tuple[str, str]] = (",", ":")


def sella(filas: list[dict[str, Any]]) -> str:
    """El `sha256` de las filas, con la serializacion canonica del proyecto."""
    crudo = json.dumps(filas, ensure_ascii=False, sort_keys=True, separators=SEPARADORES)
    return hashlib.sha256(crudo.encode("utf-8")).hexdigest()


def main() -> int:
    """Escribe la hoja de la ronda 97 con el sello verificado y las etiquetas vacias.

    Returns:
        Cero si todo fue bien.
    """
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    previa = json.loads(ORIGEN.read_text(encoding="utf-8"))
    filas = previa["filas"]
    recalculado = sella(filas)
    if recalculado != previa["sha256_de_las_filas"]:
        raise SystemExit(
            f"el sello de la ronda 95 no se reproduce: publicado "
            f"{previa['sha256_de_las_filas'][:16]}… y recalculado {recalculado[:16]}…. El sello no "
            "sella, y una hoja cuyo sello no se recalcula no es ciega"
        )
    firmadas = sum(1 for fila in filas if str(fila.get("persona") or "").strip())
    etiquetadas = sum(1 for fila in filas if str(fila.get("etiqueta") or "").strip())
    documento: dict[str, Any] = {
        "generado_por": "scripts/hoja-ciega-v97.py",
        "ronda": 97,
        "ticket": "T43",
        "regla": "R125 · la etiqueta humana no la pone el sistema",
        "que_es": (
            "hoja ciega para que una persona etiquete las respuestas de esta categoria. La "
            "etiqueta NO la pone el sistema (R125)"
        ),
        "categoria": previa["categoria"],
        "n": previa["n"],
        "instrucciones": previa["instrucciones"],
        "lo_que_no_lleva_a_proposito": previa.get("lo_que_no_lleva_a_proposito"),
        "sha256_de_las_filas": recalculado,
        "sello_verificado": True,
        "por_que_el_sello_es_el_mismo": (
            "las filas son las mismas que se sellaron en la ronda 95 y el sello se **recalcula** "
            "sobre ellas antes de escribir. Una hoja re-sellada despues de ver un resultado no es "
            "ciega (R72)"
        ),
        "filas_selladas": len(filas),
        "filas_etiquetadas_por_una_persona": etiquetadas,
        "filas_firmadas": firmadas,
        "estado": "emitida y sin firmar",
        "lo_que_no_hace_el_sistema": (
            "no rellena `etiqueta`, `motivo` ni `persona`. Mientras no haya una persona, la ruta C "
            "paga 0,0000 puntos y el hueco se publica como hueco"
        ),
        "filas": filas,
    }
    SALIDA.write_text(
        json.dumps(documento, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n"
    )
    print(f"=== la hoja ciega · {documento['categoria']} · {documento['n']} filas ===")
    print(f"  sello {recalculado}")
    print("  sello verificado contra el publicado: si")
    print(f"  etiquetadas por una persona: {etiquetadas} · firmadas: {firmadas}")
    print(f"  estado: {documento['estado']} (R125: la etiqueta la pone una persona)")
    print(f"  . {SALIDA.name} escrito")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
