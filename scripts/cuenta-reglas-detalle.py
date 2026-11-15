"""Cuenta cuantas comprobaciones tiene `check-rules.py` y cuantas de ellas exigen `solos`.

Es el censo que sostiene la cifra de R175: cuantas reglas existen, cuantas gobierno de verdad
(estan invocadas desde la puerta **y** desde el agente) y cuantas solo viven en uno de los dos
sitios. Se calcula leyendo el diccionario `solos` del propio `check-rules.py`, no una lista escrita
a mano, para que anadir una comprobacion nueva no deje el censo mintiendo.

Uso::

    .venv/Scripts/python.exe scripts/cuenta-reglas-detalle.py
"""

from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
FUENTE = RAIZ / "scripts" / "check-rules.py"

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

spec = importlib.util.spec_from_file_location("cr", FUENTE)
if spec is None or spec.loader is None:
    msg = f"no se pudo cargar {FUENTE}"
    raise SystemExit(msg)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

src = FUENTE.read_text(encoding="utf-8")
inicio = src.index("    solos = {")
fin = src.index("\n    }\n", inicio)
bloque = src[inicio:fin]

pares = re.findall(
    r'"(--solo-[a-z0-9-]+)":\s*\(\s*(COMPROBACIONES_[A-Z0-9_]+)\s*,',
    bloque,
)
claves = [p[0] for p in pares]
mapa = dict(pares)
print(f"banderas registradas en `solos` : {len(claves)}")
print(f"pares con su tupla              : {len(pares)}")

verify = Path("scripts/verify.sh").read_text(encoding="utf-8")
en_puerta = list(dict.fromkeys(re.findall(r"check-rules\.py (--solo-[a-z0-9-]+)", verify)))
print(f"invocaciones --solo- en verify.sh: {len(en_puerta)}")

fuera = [c for c in claves if c not in en_puerta]
print(f"registradas que la puerta NO invoca: {len(fuera)}")
for c in fuera:
    tupla = mapa[c]
    n = len(getattr(m, tupla, ()))
    print(f"  - {c:44} {tupla:54} ({n} comprobaciones)")

invocadas_sin_registro = [c for c in en_puerta if c not in claves]
print(f"invocadas y no registradas: {len(invocadas_sin_registro)}")
for c in invocadas_sin_registro:
    print(f"  - {c}")

tot_reg = sum(len(getattr(m, t, ())) for t in mapa.values())
print(f"comprobaciones en las banderas  : {tot_reg}")
ejecutadas = len(m.COMPROBACIONES) + sum(
    len(getattr(m, mapa[c], ())) for c in en_puerta if c in mapa
)
print(f"comprobaciones que la puerta ejecuta: {ejecutadas}")
