"""Tests de la segunda puerta de release (`scripts/check-release-gate.py`).

# Qué se prueba, y por qué de esta forma

La puerta existe porque tres releases seguidos publicaron cifras cuyo corpus se había movido sin
que nadie lo dijera. Un gate que nunca se ha visto fallar no es un gate: eso es lo que el ADR 0031
dejó escrito después de descubrir que el guardián de `count-tests.sh` no podía fallar.

Así que estos tests hacen las dos cosas:

1. **Comprueban que la puerta pasa** en el estado actual del repositorio.
2. **La ven fallar** con un repositorio de mentira que tiene una cifra sin procedencia y un ADR
   huérfano. Si algún día deja de detectarlos, estos tests fallan antes que la release.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import ModuleType

import pytest

RAIZ = Path(__file__).resolve().parents[2]
SCRIPT = RAIZ / "scripts" / "check-release-gate.py"


def _modulo() -> ModuleType:
    """Carga el script como módulo para reutilizar su detección, no una copia."""
    especificacion = importlib.util.spec_from_file_location("puerta_release", SCRIPT)
    assert especificacion is not None
    assert especificacion.loader is not None
    modulo = importlib.util.module_from_spec(especificacion)
    especificacion.loader.exec_module(modulo)
    return modulo


def _repo_falso(base: Path, documentos: dict[str, str]) -> Path:
    """Un repositorio mínimo con los documentos pedidos y un índice de ADR."""
    for relativa, contenido in documentos.items():
        ruta = base / relativa
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(contenido, encoding="utf-8")
    (base / "docs" / "adr").mkdir(parents=True, exist_ok=True)
    return base


def test_el_gate_esta_en_verde_en_el_repositorio() -> None:
    modulo = _modulo()
    assert modulo.cifras_sin_procedencia() == []
    assert modulo.adrs_huerfanos() == []


def test_el_manifiesto_congelado_existe_donde_el_gate_lo_busca() -> None:
    # La puerta cita una ruta concreta. Si el manifiesto se mueve, la puerta se vuelve decorativa
    # sin fallar: seguiría exigiendo que los documentos citen un fichero que ya no está.
    modulo = _modulo()
    assert (RAIZ / modulo.MANIFIESTO).is_file()


def test_detecta_una_cifra_sin_procedencia(tmp_path: Path) -> None:
    modulo = _modulo()
    _repo_falso(tmp_path, {"docs/informe.md": "El NCM hace **2,720 bits/byte**.\n"})
    faltas = modulo.cifras_sin_procedencia(tmp_path)
    assert len(faltas) == 1
    assert faltas[0][0] == "docs/informe.md"
    assert faltas[0][1] == 1


def test_acepta_una_cifra_que_cita_el_manifiesto(tmp_path: Path) -> None:
    modulo = _modulo()
    _repo_falso(
        tmp_path,
        {
            "docs/informe.md": (
                "El NCM hace **2,720 bits/byte** sobre el conjunto congelado en "
                "`examples/ncm-test-manifest.txt`.\n"
            )
        },
    )
    assert modulo.cifras_sin_procedencia(tmp_path) == []


def test_acepta_una_cifra_que_no_es_del_ncm(tmp_path: Path) -> None:
    # «2 bits/byte» describe el empaquetado de una cuantización, no una compresión del corpus.
    # Sin la exención, el gate obligaría a citar un manifiesto que no tiene nada que ver.
    modulo = _modulo()
    _repo_falso(
        tmp_path,
        {
            "docs/otro.md": "Cuantización int4 con empaquetado 2 bits/byte.\n",
            "docs/informe.md": "NCM: 2,720 bits/byte sin manifiesto.\n",
        },
    )
    faltas = modulo.cifras_sin_procedencia(tmp_path)
    assert [falta[0] for falta in faltas] == ["docs/informe.md"]


def test_detecta_un_adr_huerfano(tmp_path: Path) -> None:
    modulo = _modulo()
    _repo_falso(
        tmp_path,
        {
            "docs/adr/README.md": "| [0001](0001-uno.md) | Uno |\n",
            "docs/adr/0001-uno.md": "# 0001 · Uno\n",
            "docs/adr/0099-nadie-lo-cita.md": "# 0099 · Huérfano\n",
        },
    )
    assert modulo.adrs_huerfanos(tmp_path) == ["0099-nadie-lo-cita.md"]


def test_el_indice_de_adr_no_se_exige_a_si_mismo(tmp_path: Path) -> None:
    # `README.md` no tiene que aparecer en su propio índice, y exigirlo rompería la puerta en
    # cada ejecución: es la forma más rápida de que alguien la desactive.
    modulo = _modulo()
    _repo_falso(tmp_path, {"docs/adr/README.md": "vacío\n"})
    assert modulo.adrs_huerfanos(tmp_path) == []


@pytest.mark.parametrize("razon", ["", "   ", "\n"])
def test_una_exencion_sin_razon_es_un_fallo(razon: str, monkeypatch: pytest.MonkeyPatch) -> None:
    modulo = _modulo()
    monkeypatch.setattr(modulo, "EXENTOS", {"docs/x.md": razon})
    assert modulo.exenciones_vacias() == ["docs/x.md"]


def test_las_exenciones_reales_escriben_su_razon() -> None:
    modulo = _modulo()
    assert modulo.exenciones_vacias() == []


def test_toda_exencion_apunta_a_un_fichero_que_existe() -> None:
    # Una exención sobre un fichero que ya no está es una grieta tapada con una nota caducada:
    # si el fichero vuelve, la exención lo silencia sin que nadie la revise.
    modulo = _modulo()
    for relativa in modulo.EXENTOS:
        assert (RAIZ / relativa).is_file(), (
            f"la exención de {relativa} apunta a un fichero inexistente"
        )


def _medicion(base: Path, rutas: dict[str, str]) -> None:
    """Escribe un `examples/ncm-entropy.json` con las huellas de los documentos dados.

    Las huellas se calculan con `modulo.huella`, la misma que usa el guardia, y no con
    `hashlib.sha256` sobre los bytes crudos. En Windows `write_text` escribe CRLF y el guardia
    normaliza a LF: hashear aquí sin normalizar hace que el test espere una huella que el guardia
    nunca va a calcular, y entonces mide el sistema de ficheros en vez de la detección de deriva.
    """
    modulo = _modulo()
    filas = []
    for relativa, contenido in rutas.items():
        ruta = base / relativa
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(contenido, encoding="utf-8")
        filas.append(
            {
                "ruta": relativa,
                "sha256": modulo.huella(ruta.read_bytes()),
            }
        )
    (base / "examples").mkdir(parents=True, exist_ok=True)
    (base / "examples" / "ncm-entropy.json").write_text(
        json.dumps({"documentos": filas}), encoding="utf-8"
    )


def test_sin_medicion_no_hay_nada_que_comprobar(tmp_path: Path) -> None:
    # Un repositorio sin medición no puede tener una cifra desactualizada: devolver un fallo aquí
    # rompería la puerta en cualquier clon limpio.
    modulo = _modulo()
    assert modulo.cifra_desactualizada(tmp_path) == []


def test_detecta_un_documento_cambiado_despues_de_medir(tmp_path: Path) -> None:
    modulo = _modulo()
    _medicion(tmp_path, {"docs/adr/0001.md": "contenido original\n"})
    assert modulo.cifra_desactualizada(tmp_path) == []

    (tmp_path / "docs" / "adr" / "0001.md").write_text("contenido nuevo\n", encoding="utf-8")
    assert modulo.cifra_desactualizada(tmp_path) == ["docs/adr/0001.md"]


def test_un_documento_nuevo_junto_al_medido_no_invalida_la_cifra(tmp_path: Path) -> None:
    # La cifra describe el conjunto congelado. Un documento que no está en la medición no la
    # invalida: si lo hiciera, la puerta fallaría en cada ADR nuevo.
    modulo = _modulo()
    _medicion(tmp_path, {"docs/adr/0001.md": "medido\n"})
    (tmp_path / "docs" / "adr" / "0002.md").write_text("no medido\n", encoding="utf-8")
    assert modulo.cifra_desactualizada(tmp_path) == []
