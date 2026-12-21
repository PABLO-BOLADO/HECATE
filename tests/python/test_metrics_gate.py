"""La puerta de métricas: detecta una cifra falsa y el sincronizador la corrige.

Estos tests existen por lo que pasó de verdad en la `v3.2.0`: `STATUS.md` publicó la versión
`3.1.0` con la `3.2.0` etiquetada y `README.md` decía `326` tests de Python cuando había `317`.
Ninguna de las dos cosas rompía un test — una cifra desfasada no es un error de compilación, es una
afirmación falsa que se lee como un dato — y por eso hace falta una puerta que la busque.

Se prueba sobre un **árbol mínimo de verdad**, con su `Cargo.toml`, su `verify.sh`, su `docs/` y su
repositorio git, y no sobre el repositorio real. Dos motivos: el real tarda segundos en recorrerlo,
y un test que mutila el `STATUS.md` del proyecto para comprobar que se detecta la mutilación es un
test que puede dejarlo mutilado.

Los scripts se importan de `scripts/` porque `pyproject.toml` ya lo pone en `pythonpath`, y por eso
`check_metrics.main()` y `sync_metrics.main()` aceptan una raíz distinta.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from typing import TYPE_CHECKING

import check_metrics
import pytest
import sync_metrics

if TYPE_CHECKING:
    from pathlib import Path

VERSION = "1.2.3"
NEXT_VERSION = "1.3.0"

STATUS = """# Estado

| Propiedad | Valor | Cómo se mide |
| --- | --- | --- |
| Rust tests **defined** | **100** | `cargo test --list` |
| Rust tests **run by default** | **97**, 0 failures | `cargo test` |
| Ignored Rust tests | **3** | `#[ignore]` |
| Python tests | **50**, 0 failures | `pytest` |
| Verification steps | **3**, all green | `scripts/verify.sh` |
| Documents | **8** `.md` files under `docs/` | `git ls-files` |
| Control-plane crates | **1** | `crates/core/*/Cargo.toml` |
| Published version | **1.2.3** | `Cargo.toml` |
| Next planned version | **1.3.0** | derivada |
"""

README = """# Proyecto

**100 Rust tests defined (97 run by default, 3 `#[ignore]`) and 50 Python tests**, con
verificación local.
(`just check`, `scripts/verify.sh`, `pre-push`). Version **1.2.3**, MIT license.

```
│   ├── verify.sh                 # 3 steps: Rust + Python + SCM + docs + lab
```

```bash
./scripts/verify.sh                # 3 steps, Rust + Python + docs
```

| 11 | `cargo test --workspace` | **100 tests**: unit, integration and doctests. |

Lo que queda vive en el roadmap, que es la **source of truth for numbering**.
The current version is **1.2.3** and the next
is **1.3.0**.
"""

VERIFY_SH = """#!/usr/bin/env bash
STEP_TOTAL=3
STEPS_DE_RUST=1
STEPS_DE_PYTHON=1
section "uno"
section "dos"
section "tres"
[[ "$SKIP_RUST" == "1" ]] && STEP_TOTAL=2
"""

#: `docs/verify.md`. Desde la ronda 97 los cuatro números de la puerta están **gobernados**: hasta
#: entonces se escribían a mano en ocho sitios y llevaban tres rondas atrás del árbol. El árbol de
#: prueba los declara aquí para que las reglas se **ejerzan** en vez de saltarse.
#:
#: Con tres pasos y unos restos de 1 y 1, los derivados son 2 / 2 / 1: los dos restos se leen de
#: `STEPS_DE_RUST` y `STEPS_DE_PYTHON` de este mismo `verify.sh`, no del repositorio real (R160).
VERIFY_MD = (
    "# Verificación local\n"
    "\n"
    "> **Los cuatro números viajan juntos y el cuarto se deriva**: **3 / 2 / 2 / 1**.\n"
    "> cuarto es `3 \u2212 1 \u2212 1`. Escrito a mano se quedó atrás tres rondas seguidas.\n"
    "\n"
    "| Variable | Uso |\n"
    "| --- | --- |\n"
    "| `SKIP_RUST` | `1` omite los pasos del plano de control y el chequeo de toolchain: "
    "quedan **2**. |\n"
    "| `SKIP_PYTHON` | `1` omite los pasos del plano de datos: quedan **2**. "
    "Con los dos a `1`, quedan **1** (3 \u2212 1 \u2212 1). |\n"
)

#: `.github/copilot-instructions.md`, la cabecera que leen los agentes.
#:
#: Ronda 103 (R170, R182, R216): el documento real se reescribio en ingles porque es lo unico que se
#: le inyecta a un agente nuevo, y `check_metrics.py` cambio sus cuatro `Rule` en el mismo commit.
#: **Este fixture es el otro lado del mismo contrato**: escribe la forma nueva, y por eso las reglas
#: se ejercen. La primera vez que se cambio el check y no el fixture, los nueve tests de este
#: fichero se pusieron rojos y el push de la ronda 103 murio en el paso 4 — que es exactamente lo
#: que un fixture desactualizado tiene que hacer: obligar a mover los dos lados juntos.
COPILOT_MD = (
    "# Instructions for agents\n"
    "\n"
    "**`bash scripts/verify.sh`**, **3 steps**, local: **3 / 2 / 2 / 1** "
    "(the last three omit Rust, Python,\n"
    "and both: \u22121, \u22121 and \u22121\u22121). **The four figures travel together**: "
    "adding a "
    "step without\nrenumbering all four is an invented figure (`3 \u2212 1 \u2212 1 = 1`).\n"
    "\n"
    "| document | why |\n"
    "| --- | --- |\n"
    "| [`docs/verify.md`](../docs/verify.md) | the 3 steps and what each one checks |\n"
)

ROADMAP = """# Roadmap

| Campo | Valor |
| --- | --- |
| Versión actual | **`1.2.3`** (tag `v1.2.3`) |
| Siguiente versión | **`1.3.0`** (sin fase planificada) |
"""

#: §1 de `docs/targets.md`. Su encabezado dice que «se revisa en cada release» y hasta la
#: `v3.4.0` no lo vigilaba nadie: el documento iba 24 tests de Rust por detrás del recuento.
TARGETS = """# Targets and gaps

## 1. Where the project stands

| Property | Value |
| --- | --- |
| Rust tests | **100** defined, **97** run by default, 3 `#[ignore]` |
| Python tests | **50** |
| Verification gates | **3**, all green, local only |
| Control plane | **1** crates, Rust + Tokio |
| Architecture decisions | **1** ADRs under `docs/adr/` |
| Data plane | Python + PyTorch, Protobuf contract |
| Release | `v1.2.3`, MIT |
"""


#: Variables con las que este proyecto apunta git a `C:/Users/josep/Projects/hecate-git` cuando el
#: árbol de trabajo vive en OneDrive. Se limpian en los subprocesos del test: heredarlas haría que
#: el `git add` del árbol de prueba escribiera en el **repositorio real**. Pasó de verdad en la
#: primera ejecución de estos tests y `git add -A` llegó a recorrer el repo de verdad antes de
#: fallar con un fichero ilegible de OneDrive.
GIT_ENV_LEAKS = frozenset(
    {"GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY", "GIT_COMMON_DIR"}
)


def git(root: Path, *args: str) -> None:
    """Ejecuta git en el árbol de prueba, con el entorno saneado.

    Raises:
        AssertionError: Si el comando falla. Sin el índice, `tracked_files` devuelve ``None`` y la
            comprobación de documentos se salta en silencio, que es justo lo que no se quiere.
    """
    exe = shutil.which("git")
    assert exe is not None, "hace falta git para preparar el árbol de prueba"
    entorno = {clave: valor for clave, valor in os.environ.items() if clave not in GIT_ENV_LEAKS}
    result = subprocess.run(
        [exe, *args],
        cwd=root,
        capture_output=True,
        check=False,
        env=entorno,
        text=True,
    )
    assert result.returncode == 0, result.stderr


def build_tree(root: Path) -> Path:
    """Crea un repositorio mínimo coherente con sus métricas.

    Args:
        root: Directorio vacío donde construir el árbol.

    Returns:
        La misma raíz, con todo escrito.
    """
    (root / "scripts").mkdir(parents=True)
    (root / "docs").mkdir()
    (root / "examples").mkdir()
    (root / "crates" / "core" / "nucleo").mkdir(parents=True)

    (root / "Cargo.toml").write_text(
        f'[workspace.package]\nversion = "{VERSION}"\n', encoding="utf-8", newline=""
    )
    (root / "scripts" / "verify.sh").write_text(VERIFY_SH, encoding="utf-8", newline="")
    (root / "STATUS.md").write_text(STATUS, encoding="utf-8", newline="")
    (root / "README.md").write_text(README, encoding="utf-8", newline="")
    (root / "CITATION.cff").write_text(
        f"cff-version: 1.2.0\nversion: {VERSION}\n", encoding="utf-8", newline=""
    )
    (root / "CHANGELOG.md").write_text(
        f"# Historial\n\n## [Unreleased]\n\n## [{VERSION}] - 2026-10-29\n\n- Algo.\n",
        encoding="utf-8",
        newline="",
    )
    (root / "docs" / "roadmap.md").write_text(ROADMAP, encoding="utf-8", newline="")
    (root / "docs" / "targets.md").write_text(TARGETS, encoding="utf-8", newline="")
    (root / "docs" / "verify.md").write_text(VERIFY_MD, encoding="utf-8", newline="")
    (root / ".github").mkdir()
    (root / ".github" / "copilot-instructions.md").write_text(
        COPILOT_MD, encoding="utf-8", newline=""
    )
    (root / "docs" / "adr").mkdir()
    (root / "docs" / "adr" / "0001-una-decision.md").write_text(
        "# 0001 · Una decisión\n", encoding="utf-8", newline=""
    )
    # El índice no es una decisión y no debe contar como ADR.
    (root / "docs" / "adr" / "README.md").write_text("# ADR\n", encoding="utf-8", newline="")
    (root / "docs" / "uno.md").write_text("# Uno\n", encoding="utf-8", newline="")
    (root / "docs" / "dos.md").write_text("# Dos\n", encoding="utf-8", newline="")
    (root / "crates" / "core" / "nucleo" / "Cargo.toml").write_text(
        '[package]\nname = "nucleo"\n', encoding="utf-8", newline=""
    )
    # El banco de calidad, con sus dos macros y una tarea comentada: la comentada **no** cuenta, y
    # ese es justo el defecto que tuvo la primera version del gate.
    (root / "crates" / "core" / "mesh-quality" / "src").mkdir(parents=True)
    (root / "crates" / "core" / "mesh-quality" / "src" / "benchmark_quality.rs").write_text(
        "pub const TAREAS: &[Tarea] = &[\n"
        '    tarea!("m01", "p", "r", [], Matematicas),\n'
        '    tarea!("m02", "p", "r", [], Matematicas),\n'
        '    tarea_con_herramienta!("h01", "p", "r", [], UsoHerramientas, "calc"),\n'
        '    // tarea!("m03", "p", "r", [], Matematicas),\n'
        "];\n",
        encoding="utf-8",
        newline="",
    )
    (root / "docs" / "benchmarks").mkdir()
    (root / "docs" / "benchmarks" / "quality.md").write_text(
        "# Banco: **3 tareas** de prueba\n", encoding="utf-8", newline=""
    )
    (root / "examples" / "metrics.json").write_text(
        json.dumps(
            {
                "version": VERSION,
                "next_version": NEXT_VERSION,
                "rust_tests": 100,
                "rust_tests_run_default": 97,
                "rust_tests_ignored": 3,
                "python_tests": 50,
                "verify_steps": 3,
                "verify_steps_without_rust": 2,
                "docs_count": 8,
                "adr_count": 1,
                "control_plane_crates": 1,
                "quality_bench_tasks": 3,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
        newline="",
    )

    git(root, "init", "-q")
    git(root, "add", "-A")
    return root


@pytest.fixture
def arbol(tmp_path: Path) -> Path:
    """Árbol de prueba recién construido, coherente y versionado."""
    return build_tree(tmp_path / "repo")


def test_un_arbol_coherente_pasa(arbol: Path) -> None:
    assert check_metrics.main(arbol) == 0


def test_una_cifra_de_tests_desfasada_se_detecta(
    arbol: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    status = arbol / "STATUS.md"
    status.write_text(
        STATUS.replace("| Python tests | **50**", "| Python tests | **326**"),
        encoding="utf-8",
        newline="",
    )

    assert check_metrics.main(arbol) == 1

    salida = capsys.readouterr()
    assert "STATUS.md" in salida.err
    assert "326" in salida.err
    assert "50" in salida.err


def test_el_sincronizador_corrige_y_la_puerta_vuelve_a_pasar(arbol: Path) -> None:
    status = arbol / "STATUS.md"
    status.write_text(
        STATUS.replace("| Python tests | **50**", "| Python tests | **326**"),
        encoding="utf-8",
        newline="",
    )
    assert check_metrics.main(arbol) == 1

    assert sync_metrics.main(arbol) == 0
    assert "| Python tests | **50**" in status.read_text(encoding="utf-8")
    assert check_metrics.main(arbol) == 0


def test_el_sincronizador_no_reescribe_un_fichero_que_ya_esta_al_dia(arbol: Path) -> None:
    status = arbol / "STATUS.md"
    antes = status.read_bytes()
    marca = status.stat().st_mtime_ns

    assert sync_metrics.main(arbol) == 0

    assert status.read_bytes() == antes
    assert status.stat().st_mtime_ns == marca, "no se toca lo que ya está bien"


def test_el_sincronizador_respeta_los_finales_de_linea_lf(arbol: Path) -> None:
    # La regla del proyecto es `eol=lf`. Escribir con el `\n` por omisión de Windows convertiría
    # el fichero entero en CRLF y un diff de cinco líneas sería un diff de seiscientas.
    status = arbol / "STATUS.md"
    status.write_text(
        STATUS.replace("| Python tests | **50**", "| Python tests | **326**"),
        encoding="utf-8",
        newline="",
    )

    assert sync_metrics.main(arbol) == 0

    assert b"\r\n" not in status.read_bytes()


def test_una_version_publicada_desfasada_se_detecta(arbol: Path) -> None:
    status = arbol / "STATUS.md"
    status.write_text(
        STATUS.replace("| Published version | **1.2.3**", "| Published version | **1.1.0**"),
        encoding="utf-8",
        newline="",
    )

    assert check_metrics.main(arbol) == 1


def test_un_changelog_adelantado_a_la_version_se_detecta(arbol: Path) -> None:
    changelog = arbol / "CHANGELOG.md"
    changelog.write_text(
        "# Historial\n\n## [Unreleased]\n\n## [9.9.9] - 2026-11-01\n\n"
        f"## [{VERSION}] - 2026-10-29\n",
        encoding="utf-8",
        newline="",
    )

    assert check_metrics.main(arbol) == 1


def test_un_roadmap_que_declara_otra_siguiente_version_se_detecta(arbol: Path) -> None:
    roadmap = arbol / "docs" / "roadmap.md"
    roadmap.write_text(ROADMAP.replace("**`1.3.0`**", "**`7.0.0`**"), encoding="utf-8", newline="")

    assert check_metrics.main(arbol) == 1
    assert sync_metrics.main(arbol) == 0
    assert "**`1.3.0`**" in roadmap.read_text(encoding="utf-8")


def test_un_roadmap_que_declara_otra_version_actual_se_detecta(arbol: Path) -> None:
    """La fila «Versión actual» del roadmap también se comprueba, y hasta la `v4.0.4` no se hacía.

    Es el caso real: el roadmap dice de sí mismo que **manda sobre la numeración**, y su fila de
    versión actual decía `3.0.0` cuando el proyecto iba por la `4.0.4`. Cinco minors de desfase que
    ninguna puerta miraba, porque sólo se vigilaba la fila de «Siguiente versión». Un documento que
    manda y no se comprueba manda mal.

    Se comprueban las dos mitades de la fila: la cifra **y** la etiqueta. Arreglar sólo la cifra
    dejaría la contradicción dentro de la misma línea.
    """
    roadmap = arbol / "docs" / "roadmap.md"
    roadmap.write_text(
        ROADMAP.replace("**`1.2.3`** (tag `v1.2.3`)", "**`3.0.0`** (tag `v3.0.0`)"),
        encoding="utf-8",
        newline="",
    )

    assert check_metrics.main(arbol) == 1
    assert sync_metrics.main(arbol) == 0
    texto = roadmap.read_text(encoding="utf-8")
    assert "**`1.2.3`** (tag `v1.2.3`)" in texto
    assert "3.0.0" not in texto


def test_una_version_hueco_se_salta_al_derivar_la_siguiente() -> None:
    """La lista de huecos del ADR 0069 se respeta en los DOS derivadores.

    Sin esto, la lista podría estar mal escrita y nadie se enteraría: `count-tests.sh` escribiría el
    número equivocado en `metrics.json`, `sync_metrics.py` lo copiaría al roadmap, y la puerta —que
    re-deriva con la misma lista— daría verde. Es exactamente el patrón del `3.10.0`: **dos fuentes
    de acuerdo en un error**. Por eso el test comprueba la derivación **contra un valor esperado
    escrito a mano**, no contra lo que devuelva el otro script.

    Se prueba sobre la función pura y sobre el fichero real de huecos, para que el test falle si
    alguien vacía `scripts/version-holes.txt` sin tocar el ADR.
    """
    assert check_metrics.versiones_inexistentes() == frozenset({"4.1.0"}), (
        "la lista de huecos cambió: si es a propósito, corrige el ADR 0069 en el mismo commit"
    )
    # `4.0.4` + menor = `4.1.0`, que está declarada inexistente -> `4.2.0`.
    assert check_metrics.siguiente_version("4.0.4") == "4.2.0"
    # Y sin hueco de por medio, la derivación es la de siempre.
    assert check_metrics.siguiente_version("4.2.0") == "4.3.0"
    # Una versión con forma inesperada no inventa expectativa.
    assert check_metrics.siguiente_version("no-es-una-version") == ""


def test_unos_targets_desfasados_se_detectan_y_se_corrigen(
    arbol: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # El caso real: `docs/targets.md` declaró 910 tests de Rust durante dos releases mientras el
    # recuento era 934. Ninguna puerta lo veía porque el fichero no estaba en `rules_for`.
    targets = arbol / "docs" / "targets.md"
    targets.write_text(
        TARGETS.replace("**100** defined", "**910** defined"),
        encoding="utf-8",
        newline="",
    )

    assert check_metrics.main(arbol) == 1

    salida = capsys.readouterr()
    assert "targets.md" in salida.err
    assert "910" in salida.err

    assert sync_metrics.main(arbol) == 0
    assert "**100** defined" in targets.read_text(encoding="utf-8")
    assert check_metrics.main(arbol) == 0


def test_las_puertas_de_targets_se_sincronizan_sin_tocar_la_prosa(arbol: Path) -> None:
    # Sólo se sustituye la cifra. El texto que la rodea es prosa del autor y reescribirlo sería
    # pedirle al sincronizador que invente.
    targets = arbol / "docs" / "targets.md"
    targets.write_text(
        TARGETS.replace("**3**, all green", "**99**, all green").replace(
            "**1** crates", "**8** crates"
        ),
        encoding="utf-8",
        newline="",
    )

    assert sync_metrics.main(arbol) == 0

    despues = targets.read_text(encoding="utf-8")
    assert "| Verification gates | **3**, all green, local only |" in despues
    assert "| Control plane | **1** crates, Rust + Tokio |" in despues
    assert "| Release | `v1.2.3`, MIT |" in despues, "la fila de release no se toca"


def test_un_patron_que_ya_no_casa_se_informa_en_vez_de_inventar(arbol: Path) -> None:
    # Si alguien reescribe la fila y la cifra deja de estar donde la regla la busca, el
    # sincronizador no puede adivinar: tiene que decirlo, o la cifra se queda sin vigilancia.
    status = arbol / "STATUS.md"
    status.write_text(
        STATUS.replace("| Python tests | **50**, 0 failures |", "| Pruebas de Python | 50 |"),
        encoding="utf-8",
        newline="",
    )

    assert sync_metrics.main(arbol) == 1


def test_un_metrics_json_que_no_cuadra_con_el_arbol_se_detecta(arbol: Path) -> None:
    # El otro fallo silencioso: alguien escribe metrics.json a mano y describe un repositorio que
    # ya no existe. Se re-deriva `verify_steps` del propio `verify.sh` para detectarlo.
    metrics = arbol / "examples" / "metrics.json"
    datos = json.loads(metrics.read_text(encoding="utf-8"))
    datos["verify_steps"] = 19
    metrics.write_text(json.dumps(datos, indent=2) + "\n", encoding="utf-8", newline="")

    assert check_metrics.main(arbol) == 1


def test_sin_git_las_cifras_derivables_se_declaran_no_comprobables(
    arbol: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # Sin git no se pueden contar los documentos versionados. La respuesta correcta es decir que
    # no se puede comprobar; ni dar por bueno lo declarado, ni inventar un cero que haría fallar
    # la puerta por una carencia del entorno y no por una cifra falsa.
    monkeypatch.setattr(check_metrics, "tracked_files", lambda _root: None)
    declared = json.loads((arbol / "examples" / "metrics.json").read_text(encoding="utf-8"))

    derivado = check_metrics.derive(arbol, declared)
    assert derivado["docs_count"] is None
    assert derivado["adr_count"] is None

    assert check_metrics.main(arbol) == 0
    assert "no comprobable" in capsys.readouterr().out


def test_los_adr_se_cuentan_sin_incluir_el_indice(arbol: Path) -> None:
    # `docs/adr/README.md` es el índice y no una decisión. Contarlo haría que añadir un enlace al
    # índice pareciera añadir un ADR.
    declared = json.loads((arbol / "examples" / "metrics.json").read_text(encoding="utf-8"))

    derivado = check_metrics.derive(arbol, declared)

    assert derivado["adr_count"] == 1


def test_un_adr_nuevo_sin_declararlo_se_detecta(
    arbol: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # Añadir `docs/adr/0002-...` cambia la cifra derivada; si `targets.md` no se entera, la puerta
    # tiene que decirlo. Es el fallo de método que la tabla de §1 arrastraba con los tests.
    (arbol / "docs" / "adr" / "0002-otra-decision.md").write_text(
        "# 0002 · Otra decisión\n", encoding="utf-8", newline=""
    )
    git(arbol, "add", "-A")

    assert check_metrics.main(arbol) == 1

    salida = capsys.readouterr()
    assert "adr_count" in salida.err or "ADR" in salida.err


def test_una_tarea_de_banco_que_desaparece_se_detecta(
    arbol: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Si el banco encoge y el documento no, la puerta lo dice.

    # Por qué este test existe

    El banco creció de 100 a 140 tareas en el prompt 48 y **ninguna puerta lo vio**: `quality.md`
    siguió diciendo cien durante tres releases. Un documento que declara más tareas de las que el
    código tiene está publicando una medición sobre un banco que ya no existe.

    Se comprueba además el caso que la primera versión del gate **no** detectaba: una tarea
    comentada. `grep -c` cuenta líneas, así que `// tarea!(...)` seguía sumando.
    """
    banco = arbol / "crates" / "core" / "mesh-quality" / "src" / "benchmark_quality.rs"
    texto = banco.read_text(encoding="utf-8")
    banco.write_text(
        texto.replace('    tarea!("m02"', '    // tarea!("m02"'), encoding="utf-8", newline=""
    )

    assert check_metrics.main(arbol) == 1

    salida = capsys.readouterr()
    assert "quality_bench_tasks" in salida.err
    assert "139" in salida.err or "2" in salida.err, (
        f"el gate tiene que decir la cifra real del banco, y dijo: {salida.err}"
    )
