"""Errores del paquete de asignación de modelos.

Se aísla en su propio módulo para que `catalog` y `profiles` puedan compartir el tipo sin
depender uno del otro: el catálogo necesita el perfil sólo para las anotaciones de tipo, y el
perfil no necesita el catálogo en absoluto.
"""

from __future__ import annotations


class ModelZooError(ValueError):
    """Error de catálogo, variante, perfil o selección."""
