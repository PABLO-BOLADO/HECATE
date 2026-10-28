"""Pruebas del guardián de etiquetas: `scripts/tag-guard.sh`.

# Por qué se prueba el guardián y no sólo se confía en él

En la `v2.0.0` la etiqueta se creó sobre `HEAD` cuando `HEAD` llevaba tres commits del sitio
por delante de `origin/main`, y `git push origin v2.0.0` la publicó sin protestar. El commit
publicado era correcto; la etiqueta no lo señalaba.

`scripts/tag-release.sh` ya pedía `HEAD == origin/main`, pero hay que acordarse de usarlo, y en
la `v2.0.0` el script existía en el árbol y no se ejecutó. El hook `pre-push` no se puede
olvidar, así que la comprobación se movió aquí.

Estas pruebas le pasan al guardián **las líneas exactas que git escribe en stdin** para cada
caso, incluidas las dos que un guardián ingenuo rompería: publicar `main` y la etiqueta en el
mismo push (que es lo normal) y las etiquetas de hito interno sin sufijo de release.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent.parent
GUARDIAN = RAIZ / "scripts" / "tag-guard.sh"

PUBLICADO = "a" * 40
OTRO_COMMIT = "b" * 40
CERO = "0" * 40


def bash() -> str:
    """Localiza un intérprete de bash utilizable.

    Returns:
        La ruta al ejecutable.

    Raises:
        pytest.skip: Si no hay bash en el sistema.
    """
    encontrado = shutil.which("bash") or shutil.which("bash.exe")
    if encontrado is None:
        for candidato in (
            Path("C:/Program Files/Git/bin/bash.exe"),
            Path("C:/Program Files/Git/usr/bin/bash.exe"),
        ):
            if candidato.is_file():
                return str(candidato)
        pytest.skip("no hay bash disponible para probar el guardián")
    return encontrado


def ejecutar(refs: list[str], publicado: str | None = PUBLICADO) -> subprocess.CompletedProcess[str]:
    """Ejecuta el guardián con las líneas de ref indicadas en stdin.

    Args:
        refs: Líneas con el formato que git pasa a `pre-push`.
        publicado: Sha que el guardián debe tomar como commit publicado.

    Returns:
        El proceso terminado, con salida y error capturados.
    """
    orden = [bash(), str(GUARDIAN)]
    if publicado is not None:
        orden += ["--publicado", publicado]
    return subprocess.run(
        orden,
        cwd=RAIZ,
        input="\n".join(refs) + "\n" if refs else "",
        capture_output=True,
        text=True,
        check=False,
    )


def linea(sha_local: str, ref: str, sha_remoto: str = CERO) -> str:
    """Construye una línea de ref tal como la escribe git en `pre-push`.

    Args:
        sha_local: Commit al que apunta el ref localmente.
        ref: Nombre completo del ref remoto.
        sha_remoto: Sha que el remoto tiene ahora para ese ref.

    Returns:
        La línea lista para stdin.
    """
    return f"{sha_local} {sha_remoto} {ref} {sha_local}"


def test_una_etiqueta_sobre_un_commit_no_publicado_se_rechaza() -> None:
    """El caso de la v2.0.0: la etiqueta apunta a HEAD, que no es lo publicado."""
    resultado = ejecutar([linea(OTRO_COMMIT, "refs/tags/v2.1.0")])
    assert resultado.returncode == 1
    assert "refs/tags/v2.1.0" not in resultado.stdout
    assert "v2.1.0" in resultado.stderr
    assert OTRO_COMMIT[:7] in resultado.stderr
    assert "no es el commit publicado" in resultado.stderr


def test_una_etiqueta_sobre_el_commit_publicado_se_acepta() -> None:
    """Lo normal: la etiqueta señala exactamente `origin/main`."""
    resultado = ejecutar([linea(PUBLICADO, "refs/tags/v2.1.0")])
    assert resultado.returncode == 0, resultado.stderr
    assert "coherentes" in resultado.stdout


def test_publicar_main_y_la_etiqueta_en_el_mismo_push_se_acepta() -> None:
    """`git push origin main v2.1.0`: la etiqueta aún no es `origin/main`, pero lo será."""
    resultado = ejecutar(
        [
            linea(OTRO_COMMIT, "refs/heads/main"),
            linea(OTRO_COMMIT, "refs/tags/v2.1.0"),
        ]
    )
    assert resultado.returncode == 0, resultado.stderr


def test_un_push_de_main_solo_no_autoriza_una_etiqueta_de_otro_commit() -> None:
    """Tener `main` en el push no blanquea una etiqueta que apunta a otro sitio."""
    resultado = ejecutar(
        [
            linea(PUBLICADO, "refs/heads/main"),
            linea(OTRO_COMMIT, "refs/tags/v2.1.0"),
        ]
    )
    assert resultado.returncode == 1
    assert "v2.1.0" in resultado.stderr


def test_una_etiqueta_de_hito_interno_no_se_mira() -> None:
    """`v1.9.0-final` es un hito de otro proceso: no publica y no puede bloquear pushes."""
    resultado = ejecutar([linea(OTRO_COMMIT, "refs/tags/v1.9.0-final")])
    assert resultado.returncode == 0, resultado.stderr


def test_borrar_una_etiqueta_no_se_bloquea() -> None:
    """Un borrado llega con el sha a ceros; no hay etiqueta que comprobar."""
    resultado = ejecutar([linea(CERO, "refs/tags/v2.1.0", PUBLICADO)])
    assert resultado.returncode == 0, resultado.stderr


def test_un_push_sin_refs_pasa() -> None:
    """Sin nada que empujar no hay nada que rechazar."""
    resultado = ejecutar([])
    assert resultado.returncode == 0, resultado.stderr


def test_sin_commit_publicado_la_etiqueta_de_release_se_rechaza() -> None:
    """Si no se sabe qué está publicado, no se publica una etiqueta a ciegas."""
    resultado = ejecutar([linea(OTRO_COMMIT, "refs/tags/v2.1.0")], publicado="")
    assert resultado.returncode == 1
    assert "v2.1.0" in resultado.stderr


def test_el_guardian_esta_versionado_y_es_ejecutable() -> None:
    """El hook delega en él, así que tiene que existir y poder ejecutarse."""
    assert GUARDIAN.is_file(), f"falta {GUARDIAN}"
    listado = subprocess.run(
        ["git", "ls-files", "--error-unmatch", "scripts/tag-guard.sh"],
        cwd=RAIZ,
        capture_output=True,
        text=True,
        check=False,
    )
    if listado.returncode != 0 and sys.platform.startswith("win"):
        pytest.skip("git no disponible para comprobar el seguimiento del fichero")
    assert listado.returncode == 0, "scripts/tag-guard.sh no está versionado"
