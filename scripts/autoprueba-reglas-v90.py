"""Prueba a la inversa de las siete reglas nuevas de la ronda 90 (R1, R135-R141).

# Por que existe

Una comprobacion que solo se ha visto en verde no se sabe si sabe fallar. Esta ronda anade siete
reglas y **cada una se prueba rompiendo lo que vigila**, en un subproceso y sin tocar el arbol: se
carga `check-rules.py` con `importlib`, se sustituye la funcion que lee el artefacto por una que
devuelve el artefacto roto, y se exige que la regla devuelva `False`.

# Lo que NO se hace

No se muta ningun fichero del repositorio. La ronda 74 pago caro un control negativo que borro
un ADR
que no estaba en git; desde entonces los controles destructivos no se ejecutan sobre el arbol.

Uso::

    .venv/Scripts/python.exe scripts/autoprueba-reglas-v90.py
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
CHECK = RAIZ / "scripts" / "check-rules.py"


def _cargar(preludio: str, funcion: str) -> tuple[int, str]:
    """Carga `check-rules.py`, aplica `preludio` y ejecuta `funcion`.

    Returns:
        El codigo de salida (0 si la regla dice que si, 1 si dice que no) y la salida impresa.
    """
    codigo = (
        "import importlib.util, sys;"
        f"spec = importlib.util.spec_from_file_location('cr', r'{CHECK}');"
        "cr = importlib.util.module_from_spec(spec);"
        "sys.modules['cr'] = cr;"
        "spec.loader.exec_module(cr);"
        f"{preludio}"
        f"sys.exit(0 if cr.{funcion}() else 1)"
    )
    proceso = subprocess.run(
        [sys.executable, "-c", codigo],
        capture_output=True,
        text=True,
        encoding="utf-8",
        cwd=RAIZ,
        check=False,
    )
    return proceso.returncode, (proceso.stdout or "") + (proceso.stderr or "")


def _arbol_huerfano() -> Path:
    """Un arbol minimo con un artefacto que declara un solo instrumento (para R138)."""
    raiz = Path(tempfile.mkdtemp(prefix="hecate-r138-"))
    (raiz / "docs" / "adr").mkdir(parents=True)
    (raiz / "docs" / "adr" / "0176-instrument-change.md").write_text("# ADR\n", encoding="utf-8")
    (raiz / "examples").mkdir()
    (raiz / "examples" / "solo-nuevo.json").write_text(
        json.dumps({"instrumento_nuevo": "juez de 3 componentes"}),
        encoding="utf-8",
    )
    return raiz


# (nombre, preludio, funcion, descripcion del roto)
CASOS: list[tuple[str, str, str, str]] = [
    (
        "R135",
        "cr._texto = lambda ruta: 'antiguedad producto\\n| a | b |\\n|---|---|\\n| x | y |\\n'",
        "_tablero_ordenado_por_producto",
        "tablero con una sola fila de datos",
    ),
    (
        "R135b",
        (
            "cr._texto = lambda ruta: ("
            "'| item | peso | estado | margen | antig. | producto | fuente |\\n'"
            "'| --- | --- | --- | --- | --- | --- | --- |\\n'"
            "'| `a` | 1 | 1 | 1 | 20 | 10.0 | x |\\n'"
            "'| `b` | 1 | 1 | 1 | 20 | 40.0 | x |\\n'"
            "'| `c` | 1 | 1 | 1 | 20 | 5.0 | x |\\n'"
            ")"
        ),
        "_tablero_ordenado_por_producto",
        "tablero desordenado: la fila con producto 40 esta por debajo de la de 10",
    ),
    (
        "R135c",
        (
            "cr._texto = lambda ruta: ("
            "'| item | peso | estado | margen | antig. | producto | fuente |\\n'"
            "'| --- | --- | --- | --- | --- | --- | --- |\\n'"
            "'| `a` | 1 | 1 | 1 | 0 | 90.0 | x |\\n'"
            "'| `b` | 1 | 1 | 1 | 1 | 40.0 | x |\\n'"
            "'| `c` | 1 | 1 | 1 | 20 | 5.0 | x |\\n'"
            ")"
        ),
        "_tablero_ordenado_por_producto",
        "la cabecera son fuentes frescas (antiguedad 0 y 1)",
    ),
    (
        "R136",
        "cr._procedencias = lambda: {}",
        "_fuente_vigente",
        "ninguna fuente declara su retirada",
    ),
    (
        "R137",
        "cr._texto = lambda ruta: ''",
        "_antiguedad_fuente",
        "ningun item declara ronda de medicion",
    ),
    (
        "R139",
        "cr._json_de_ejemplos = lambda *_a, **_k: {'corridas': [1, 2], 'mediana': 1}",
        "_latencia_rango",
        "dos corridas y sin delta minima",
    ),
    (
        "R139b",
        # El caso que la regla prometia cazar y no cazaba: un empeoramiento de 6 858 ms declarado
        # `no medible` con una delta minima de 461,8. Es el defecto real de la fase 3.
        (
            "cr._json_de_ejemplos = lambda *_a, **_k: {"
            "'corridas': [9545.2, 9419.6, 9881.4, 9717.2, 9784.8], "
            "'mediana': 9717.2, 'rango_pct': 4.75, 'delta_minima_ms': 461.8, "
            "'diferencia_ms': -6858.1, 'medible': False, 'direccion': 'no medible'}"
        ),
        "_latencia_rango",
        "declara `no medible` un empeoramiento de 6 858 ms (delta minima 461,8)",
    ),
    (
        "R139c",
        (
            "cr._json_de_ejemplos = lambda *_a, **_k: {"
            "'corridas': [1.0, 1.1, 0.9, 1.0, 1.05], "
            "'mediana': 100.0, 'rango_pct': 4.75, 'delta_minima_ms': 10.0, "
            "'diferencia_ms': 850.0, 'medible': True, 'direccion': 'empeora'}"
        ),
        "_latencia_rango",
        "direccion incoherente: `empeora` con diferencia positiva",
    ),
    (
        "R140",
        "cr._json_de_ejemplos = lambda *_a, **_k: {'tabla_por_k': []}",
        "_consulta_adaptativa",
        "tabla por k vacia y sin ablacion",
    ),
    (
        "R141",
        "cr._texto = lambda ruta: 'un documento sin ninguna de las cuatro secciones\\n'",
        "_hardware_decision",
        "documento sin secciones ni recomendacion",
    ),
]


def main() -> int:
    """Ejecuta los controles negativos y el positivo de cada uno."""
    fallos = 0
    negativos = 0
    positivos = 0
    print("controles negativos (se espera 1 = la regla sabe fallar)")

    for nombre, preludio, funcion, roto in CASOS:
        codigo, salida = _cargar(preludio, funcion)
        negativos += 1
        marca = "OK" if codigo == 1 else "MAL"
        print(f"  {marca} {nombre}: {roto} -> codigo={codigo} (se espera 1)")
        if codigo != 1:
            fallos += 1
            print(f"      la regla no detecto el roto. Salida: {salida.strip()[:200]}")

    # R138 necesita un arbol de verdad: se le cambia la raiz por uno temporal con un artefacto que
    # declara instrumento nuevo y no el anterior.
    raiz = _arbol_huerfano()
    codigo, salida = _cargar(
        f"cr.RAIZ = __import__('pathlib').Path(r'{raiz}')", "_instrumento_declarado"
    )
    marca = "OK" if codigo == 1 else "MAL"
    negativos += 1
    print(f"  {marca} R138: artefacto con instrumento nuevo y sin el anterior -> codigo={codigo}")
    if codigo != 1:
        fallos += 1
        print(f"      la regla no detecto el roto. Salida: {salida.strip()[:200]}")

    print()
    print("controles positivos (se espera 0 = verde sobre el arbol real)")
    for nombre, funcion in (
        ("R135", "_tablero_ordenado_por_producto"),
        ("R136", "_fuente_vigente"),
        ("R137", "_antiguedad_fuente"),
        ("R138", "_instrumento_declarado"),
        ("R139", "_latencia_rango"),
        ("R140", "_consulta_adaptativa"),
        ("R141", "_hardware_decision"),
    ):
        codigo, salida = _cargar("", funcion)
        positivos += 1
        marca = "OK" if codigo == 0 else "MAL"
        print(f"  {marca} {nombre} -> codigo={codigo} (se espera 0)")
        if codigo != 0:
            fallos += 1
            print(f"      la regla no esta verde. Salida: {salida.strip()[:200]}")

    print()
    if fallos:
        print(f"autoprueba en ROJO: {fallos} casos mal")
        return 1
    print(f"autoprueba en verde: {negativos} negativos detectados y {positivos} positivos limpios")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
