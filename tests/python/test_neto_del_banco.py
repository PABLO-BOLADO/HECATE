"""Tests de R164 · el neto del banco gobierna el cableado.

# Que se comprueba, y por que

La ronda 94 subio `codigo` **+0,1563** de nota con `razonado_breve` y su neto sobre el banco
entero fue **-0,002111**: no se cableo, y esa decision fue el mejor resultado de la ronda. Pero
**ninguna regla la obligaba**; si el agente hubiera mirado solo la categoria, la habria cableado.

R164 convierte esa decision en una puerta. Estos tests la sujetan por los dos lados:

1. **En verde**: el artefacto vivo del repositorio declara su ambito y ninguna palanca con neto
   no positivo figura como `cableada`.
2. **En rojo**: un artefacto con una palanca `cableada: true` y `neto_del_banco <= 0` —o con el
   ambito de una categoria— **falla**. Un guardian que solo se prueba en verde no es un guardian
   (la `v3.6.0` publico un `check_metrics.py` que daba verde sin comparar nada).
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import ModuleType

import pytest  # noqa: TC002  # solo se usa en anotaciones de los tests

RAIZ = Path(__file__).resolve().parents[2]
SCRIPT = RAIZ / "scripts" / "check-rules.py"
ARTEFACTO = RAIZ / "examples" / "neto-del-banco-v95.json"


def _modulo() -> ModuleType:
    """Carga `scripts/check-rules.py` como módulo, sin ejecutar `main()`."""
    especificacion = importlib.util.spec_from_file_location("check_rules", SCRIPT)
    assert especificacion is not None
    assert especificacion.loader is not None
    modulo = importlib.util.module_from_spec(especificacion)
    especificacion.loader.exec_module(modulo)
    return modulo


def _arbol(
    tmp_path: Path,
    palanca: dict[str, object],
    ambito: str = "banco_entero",
    ronda: int | None = None,
) -> Path:
    """Escribe un árbol mínimo con el artefacto y el test del bloqueo, y devuelve su raíz.

    `ronda`, si se pasa, escribe tambien `scripts/compute-capacity.py` con ese
    `RONDA_DE_LA_MEDICION`: el acoplamiento entre el cableado y el contrato que la
    formula cobra solo se puede probar si el arbol de prueba tiene las dos piezas.
    """
    (tmp_path / "examples").mkdir()
    (tmp_path / "tests" / "python").mkdir(parents=True)
    datos = {"ambito": ambito, "palancas": [palanca]}
    (tmp_path / "examples" / "neto-del-banco-v95.json").write_text(
        json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (tmp_path / "tests" / "python" / "test_neto_del_banco.py").write_text(
        "# el bloqueo de R164\n", encoding="utf-8"
    )
    if ronda is not None:
        (tmp_path / "scripts").mkdir()
        (tmp_path / "scripts" / "compute-capacity.py").write_text(
            f"RONDA_DE_LA_MEDICION = {ronda}\n", encoding="utf-8"
        )
    return tmp_path


def _palanca(**cambios: object) -> dict[str, object]:
    """Palanca completa y válida; cada test estropea solo el campo que quiere probar."""
    base: dict[str, object] = {
        "palanca": "razonado_breve",
        "neto_del_banco": -0.002111,
        "categorias_donde_gana": ["codigo"],
        "categorias_donde_pierde": [],
        "cableada": False,
    }
    base.update(cambios)
    return base


def _veredicto(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, **cambios: object) -> bool:
    """Ejecuta la regla sobre un árbol mínimo con la palanca que pida el test."""
    modulo = _modulo()
    monkeypatch.setattr(modulo, "RAIZ", _arbol(tmp_path, _palanca(**cambios)))
    return modulo._neto_del_banco()  # noqa: SLF001


def test_el_artefacto_vivo_declara_el_banco_entero() -> None:
    """El artefacto del repositorio existe y declara el ámbito que R164 exige."""
    assert ARTEFACTO.is_file(), "falta examples/neto-del-banco-v95.json"
    datos = json.loads(ARTEFACTO.read_text(encoding="utf-8"))
    assert datos.get("ambito") == "banco_entero"


def test_la_regla_pasa_en_el_repositorio_actual() -> None:
    """`_neto_del_banco()` en verde sobre el árbol real."""
    assert _modulo()._neto_del_banco() is True  # noqa: SLF001


def test_una_palanca_cableada_con_neto_negativo_falla(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """El control negativo: `cableada: true` con neto <= 0 es lo que R164 bloquea."""
    assert _veredicto(tmp_path, monkeypatch, cableada=True) is False


def test_una_palanca_cableada_con_neto_cero_falla(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Cero no es positivo: `neto <= 0` bloquea, no solo el negativo."""
    assert _veredicto(tmp_path, monkeypatch, neto_del_banco=0.0, cableada=True) is False


def test_una_palanca_cableada_con_neto_positivo_pasa(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """El otro lado del control: el mismo artefacto con el signo cambiado da verde."""
    assert _veredicto(tmp_path, monkeypatch, neto_del_banco=0.4123, cableada=True) is True


def test_el_ambito_de_una_categoria_falla(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Un neto medido en dos categorías no es el neto del banco (el error de la ronda 80)."""
    modulo = _modulo()
    monkeypatch.setattr(modulo, "RAIZ", _arbol(tmp_path, _palanca(), ambito="codigo+depuracion"))
    assert modulo._neto_del_banco() is False  # noqa: SLF001


def test_sin_neto_hace_falta_el_motivo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """`medido: false` es un estado legal; sin motivo escrito, es un hueco (R124)."""
    sin_motivo = {"neto_del_banco": None, "medido": False, "por_que": ""}
    assert _veredicto(tmp_path, monkeypatch, **sin_motivo) is False


def test_sin_neto_y_con_motivo_pasa(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """El motivo escrito convierte el hueco en una declaración."""
    pendiente = {
        "neto_del_banco": None,
        "medido": False,
        "por_que": "la fase 5 mide el ganador sobre las 140 tareas",
    }
    assert _veredicto(tmp_path, monkeypatch, **pendiente) is True


def test_sin_el_test_del_bloqueo_falla(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """El bloqueo tiene que estar sujeto por un test, no solo escrito en un JSON."""
    modulo = _modulo()
    raiz = _arbol(tmp_path, _palanca())
    (raiz / "tests" / "python" / "test_neto_del_banco.py").unlink()
    monkeypatch.setattr(modulo, "RAIZ", raiz)
    assert modulo._neto_del_banco() is False  # noqa: SLF001


def test_una_palanca_no_cableada_con_la_ronda_subida_falla(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """El error que cierra T55: subir `RONDA_DE_LA_MEDICION` sin cablear el contrato (R159)."""
    modulo = _modulo()
    raiz = _arbol(tmp_path, _palanca(medido_en_la_fase_5=True), ronda=95)
    monkeypatch.setattr(modulo, "RAIZ", raiz)
    assert modulo._neto_del_banco() is False  # noqa: SLF001


def test_una_palanca_cableada_con_la_ronda_vieja_falla(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """El error simétrico: cablear y dejar la fórmula cobrando el contrato anterior."""
    modulo = _modulo()
    cableada = _palanca(neto_del_banco=0.4123, cableada=True, medido_en_la_fase_5=True)
    monkeypatch.setattr(modulo, "RAIZ", _arbol(tmp_path, cableada, ronda=94))
    assert modulo._neto_del_banco() is False  # noqa: SLF001


def test_cableada_y_con_la_ronda_subida_pasa(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """El caso coherente: neto positivo, cableada, y la fórmula leyendo esa misma ronda."""
    modulo = _modulo()
    cableada = _palanca(neto_del_banco=0.4123, cableada=True, medido_en_la_fase_5=True)
    monkeypatch.setattr(modulo, "RAIZ", _arbol(tmp_path, cableada, ronda=95))
    assert modulo._neto_del_banco() is True  # noqa: SLF001
