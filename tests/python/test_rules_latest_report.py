"""Tests del selector de informe más reciente de `scripts/check-rules.py`.

# Por qué existe este fichero

Las reglas 52 y 54 comprobaban un fichero con el nombre **fijo** de la ronda en que se escribieron
(`pareto-frontier-v75.md`, `specialized-vs-multipotential-v75.md`). En cuanto un informe se llame
igual pero con otra versión —`-v76.md`, `-v77.md`—, la puerta da **verde sin haber leído nada del
informe en curso**: vuelve a la rama «informe pendiente» y sólo comprueba que los tickets estén
declarados como propuesta.

Eso es la clase de defecto que el ADR 0031 dejó escrita: **un guardián que no puede fallar no es un
guardián**. Se encontró al escribir los informes de la fase 2 con nombre nuevo, no antes, porque en
la fase 1 el nombre fijo sí existía.

Los nombres de ronda de estos tests (`-v76.md`, `-v77.md`) son **arbitrarios a propósito**: lo que
se comprueba es la elección por número, no que exista una ronda con ese número.

Estos tests fijan las dos propiedades que lo arreglan:

1. se elige la ronda **más alta**, no la primera que aparezca ni la última por fecha del sistema;
2. si no hay ninguno, devuelve `None` y la regla cae a su rama de «pendiente», que es la honesta.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import pytest

RAIZ = Path(__file__).resolve().parents[2]
SCRIPT = RAIZ / "scripts" / "check-rules.py"


def _modulo() -> ModuleType:
    """Carga `scripts/check-rules.py` como módulo, sin ejecutar `main()`."""
    especificacion = importlib.util.spec_from_file_location("check_rules_informes", SCRIPT)
    assert especificacion is not None
    assert especificacion.loader is not None
    modulo = importlib.util.module_from_spec(especificacion)
    especificacion.loader.exec_module(modulo)
    return modulo


def _benchmarks(base: Path) -> Path:
    """El directorio de informes de un repositorio de mentira."""
    destino = base / "docs" / "benchmarks"
    destino.mkdir(parents=True)
    return destino


def test_se_elige_la_ronda_mas_alta_y_no_la_primera(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Con la 75 y la 76 en el árbol, la puerta tiene que leer la 76."""
    modulo = _modulo()
    monkeypatch.setattr(modulo, "RAIZ", tmp_path)
    informes = _benchmarks(tmp_path)
    (informes / "pareto-frontier-v75.md").write_text("viejo", encoding="utf-8")
    (informes / "pareto-frontier-v76.md").write_text("nuevo", encoding="utf-8")

    elegido = modulo.informe_mas_reciente("pareto-frontier-v*.md")

    assert elegido is not None
    assert elegido.name == "pareto-frontier-v76.md"


def test_la_ronda_mas_alta_es_un_numero_y_no_un_orden_de_fichero(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`v100` es posterior a `v99`, y alfabéticamente sería anterior.

    Se elige por número porque el nombre lo lleva por convención; ordenar por texto pondría `v100`
    antes que `v99` y la puerta leería el informe de hace diez rondas.
    """
    modulo = _modulo()
    monkeypatch.setattr(modulo, "RAIZ", tmp_path)
    informes = _benchmarks(tmp_path)
    (informes / "pareto-frontier-v99.md").write_text("noventa y nueve", encoding="utf-8")
    (informes / "pareto-frontier-v100.md").write_text("cien", encoding="utf-8")

    elegido = modulo.informe_mas_reciente("pareto-frontier-v*.md")

    assert elegido is not None
    assert elegido.name == "pareto-frontier-v100.md"


def test_sin_informes_devuelve_none_y_no_un_fichero_inventado(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Sin informes, la regla cae a la rama de «pendiente» y no a un `Path` inexistente."""
    modulo = _modulo()
    monkeypatch.setattr(modulo, "RAIZ", tmp_path)
    _benchmarks(tmp_path)

    assert modulo.informe_mas_reciente("pareto-frontier-v*.md") is None


def test_un_nombre_sin_numero_de_ronda_se_ignora(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Un `pareto-frontier.md` sin sufijo no es el informe de ninguna ronda y no se elige."""
    modulo = _modulo()
    monkeypatch.setattr(modulo, "RAIZ", tmp_path)
    informes = _benchmarks(tmp_path)
    (informes / "pareto-frontier.md").write_text("sin ronda", encoding="utf-8")
    (informes / "pareto-frontier-v76.md").write_text("con ronda", encoding="utf-8")

    elegido = modulo.informe_mas_reciente("pareto-frontier-v*.md")

    assert elegido is not None
    assert elegido.name == "pareto-frontier-v76.md"


def test_no_se_mezclan_los_dos_informes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """El patrón de Pareto no puede elegir el informe de especialización, que también es `-vNN`."""
    modulo = _modulo()
    monkeypatch.setattr(modulo, "RAIZ", tmp_path)
    informes = _benchmarks(tmp_path)
    (informes / "specialized-vs-multipotential-v99.md").write_text("otro", encoding="utf-8")
    (informes / "pareto-frontier-v76.md").write_text("el bueno", encoding="utf-8")

    elegido = modulo.informe_mas_reciente("pareto-frontier-v*.md")

    assert elegido is not None
    assert elegido.name == "pareto-frontier-v76.md"
