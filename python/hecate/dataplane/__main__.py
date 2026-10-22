"""Permite arrancar el plano de datos con ``python -m hecate.dataplane``.

El punto de entrada real vive en :mod:`hecate.dataplane.server`; este módulo solo
existe para que el arranque sea posible sin instalar el *console script*
``hecate-dataplane`` (útil durante el desarrollo y en el contenedor de verificación).
"""

from __future__ import annotations

from hecate.dataplane.server import main

if __name__ == "__main__":
    raise SystemExit(main())
