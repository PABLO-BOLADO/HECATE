#!/usr/bin/env python3
"""Construye y verifica el manifiesto del corpus: `examples/ncm-corpus-split.json`.

Es el ticket 1 del prompt 46. Existe porque el reparto anterior se recalculaba en vivo y **escribir
documentación lo movía**: añadir cinco documentos cambió el recuento de 114 a 119 y el
`top1_sin_espacio` del mismo checkpoint congelado pasó de 12,34 % a 10,70 % sin tocar una línea de
código del modelo.

La regla y su justificación están en `hecate.ncm_tokenizer.corpus`; aquí sólo se escribe el fichero
y se comprueba que cuadra.

Uso:
    python scripts/build-corpus-split.py           # escribe el manifiesto
    python scripts/build-corpus-split.py --check   # verifica sin escribir (para verify.sh)
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "python"))

from hecate.ncm_tokenizer.corpus import (  # noqa: E402
    MANIFIESTO,
    MANIFIESTO_TEST,
    NOMBRES,
    congelar_test,
    construir_manifiesto,
    editados,
    guardar_manifiesto,
    leer_test_congelado,
    verificar,
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="verifica el manifiesto en vez de escribirlo; es lo que se usa en las puertas",
    )
    parser.add_argument(
        "--congelar-test",
        action="store_true",
        help=(
            f"escribe {MANIFIESTO_TEST} con el conjunto de test que dicta el hash AHORA. "
            "Operacion de una sola vez: despues, test es esa lista y ningun documento nuevo entra"
        ),
    )
    argumentos = parser.parse_args()

    if argumentos.congelar_test:
        destino = congelar_test(RAIZ)
        lineas = [
            linea
            for linea in destino.read_text(encoding="utf-8").splitlines()
            if linea.strip() and not linea.startswith("#")
        ]
        print(f"escrito {destino.relative_to(RAIZ)} con {len(lineas)} documentos")
        for linea in lineas:
            print(f"  {linea}")
        print(
            "\nA partir de ahora `test` es esa lista. Regenera el manifiesto con\n"
            "  python scripts/build-corpus-split.py\n"
            "y vuelve a medir el NCM: la cifra definitiva es la que salga de aqui."
        )
        return 0

    if not argumentos.check:
        destino = guardar_manifiesto(RAIZ)
        manifiesto = construir_manifiesto(RAIZ)
        recuento = manifiesto["recuento"]
        congelado = leer_test_congelado(RAIZ) is not None
        print(f"escrito {destino.relative_to(RAIZ)}")
        print(f"  test congelado: {'si' if congelado else 'NO (modo compatibilidad)'}")
        assert isinstance(recuento, dict)
        for nombre in NOMBRES:
            print(f"  {nombre:<12} {recuento[nombre]:>3} documentos")
        total = sum(int(valor) for valor in recuento.values())  # type: ignore[arg-type]
        print(f"  {'total':<12} {total:>3} documentos")
        print(f"\nregla: {manifiesto['regla']}")
        print(
            "\nRecuerda: al fijar el split cambian las cifras publicadas del prompt 45. Hay que "
            "reentrenar y volver a medir antes de comparar nada."
        )
        return 0

    problemas = verificar(RAIZ)
    if problemas:
        print(f"el manifiesto {MANIFIESTO} no cuadra con el arbol:", file=sys.stderr)
        for problema in problemas:
            print(f"  - {problema}", file=sys.stderr)
        print(
            "\nSi has anadido documentos a proposito, regenera el manifiesto con:\n"
            "  python scripts/build-corpus-split.py\n"
            "y vuelve a medir: las cifras anteriores dejan de ser comparables.",
            file=sys.stderr,
        )
        return 1
    print(f"{MANIFIESTO}: cubre todo el corpus, sin solapes y con las particiones en su cubo")
    cambiados = editados(RAIZ)
    if cambiados:
        print(
            f"  aviso: {len(cambiados)} documento(s) editados desde que se fijo el split. La "
            "particion no cambia, pero el texto que ve el modelo si: una cifra publicada antes se "
            "midio sobre otro corpus.",
            file=sys.stderr,
        )
        for ruta in cambiados:
            print(f"    ~ {ruta}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
