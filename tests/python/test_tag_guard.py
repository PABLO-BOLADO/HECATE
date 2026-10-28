"""Pruebas del guardián de etiquetas: `scripts/tag-guard.sh`.

# Por qué se prueba el guardián y no sólo se confía en él

En la `v2.0.0` la etiqueta se creó sobre `HEAD` cuando `HEAD` llevaba tres commits del sitio
por delante de `origin/main`, y `git push origin v2.0.0` la publicó sin protestar. El commit
publicado era correcto; la etiqueta no lo señalaba.

`scripts/tag-release.sh` ya pedía `HEAD == origin/main`, pero hay que acordarse de usarlo, y en
la `v2.0.0` el script existía en el árbol y no se ejecutó. El hook `pre-push` no se puede
olvidar, así que la comprobación se movió aquí.

# El error que estas pruebas ya no dejan pasar

La primera versión del guardián leía los campos de git al revés — `<sha> <sha> <ref> <sha>` en
vez de `<ref> <sha> <ref> <sha>` — y comparaba el **nombre** del ref contra el sha publicado.
Sus pruebas pasaban porque construían las líneas con la misma suposición equivocada: dos copias
del mismo error se dan la razón. El fallo apareció al empujar la etiqueta real.

Por eso las líneas se construyen aquí con el formato documentado por git y hay una prueba que
fija la línea capturada de un `git push` auténtico, incluido el detalle de que el sha de una
etiqueta anotada es el del objeto etiqueta y no el del commit.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent.parent
GUARDIAN = RAIZ / "scripts" / "tag-guard.sh"

PUBLICADO = "a" * 40
ANTERIOR = "b" * 40
OBJETO_ETIQUETA = "c" * 40
CERO = "0" * 40


def bash() -> str:
    """Localiza un intérprete de bash utilizable.

    Returns:
        La ruta al ejecutable.

    Raises:
        pytest.skip: Si no hay bash en el sistema.
    """
    encontrado = shutil.which("bash") or shutil.which("bash.exe")
    if encontrado is not None:
        return encontrado
    for candidato in (
        Path("C:/Program Files/Git/bin/bash.exe"),
        Path("C:/Program Files/Git/usr/bin/bash.exe"),
    ):
        if candidato.is_file():
            return str(candidato)
    pytest.skip("no hay bash disponible para probar el guardián")
    raise AssertionError("inalcanzable")


def ejecutar(
    refs: list[str], publicado: str | None = PUBLICADO
) -> subprocess.CompletedProcess[str]:
    """Ejecuta el guardián con las líneas de ref indicadas en stdin.

    Args:
        refs: Líneas con el formato que git pasa a `pre-push`.
        publicado: Commit que el guardián debe tomar como publicado.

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


def sha_de(rev: str) -> str:
    """Resuelve una revisión git a su sha.

    Args:
        rev: Revisión a resolver, como `HEAD` o `HEAD~1`.

    Returns:
        El sha completo, o cadena vacía si git no está disponible.
    """
    git = shutil.which("git")
    if git is None:
        return ""
    resultado = subprocess.run(
        [git, "rev-parse", rev],
        cwd=RAIZ,
        capture_output=True,
        text=True,
        check=False,
    )
    return resultado.stdout.strip()


def linea(ref: str, sha_local: str, sha_remoto: str = CERO) -> str:
    """Construye una línea de ref con el formato real de `git pre-push`.

    git escribe **el nombre del ref primero** y su sha después, en los dos sentidos:

        <ref local> <sha local> <ref remoto> <sha remoto>

    Args:
        ref: Nombre completo del ref, igual en local y en remoto.
        sha_local: Sha local del ref (objeto etiqueta si es anotada).
        sha_remoto: Sha que el remoto tiene ahora para ese ref.

    Returns:
        La línea lista para stdin.
    """
    return f"{ref} {sha_local} {ref} {sha_remoto}"


def test_la_linea_de_ejemplo_es_la_que_escribe_git() -> None:
    """Fija el formato con la línea capturada de un `git push` auténtico.

    Si alguien vuelve a invertir los campos, esta prueba lo dice antes de que falle un push.
    """
    capturada = (
        "refs/tags/v2.1.0 367a295f425887af41f5513f32a103349de15a29 "
        "refs/tags/v2.1.0 0000000000000000000000000000000000000000"
    )
    assert linea("refs/tags/v2.1.0", "367a295f425887af41f5513f32a103349de15a29") == capturada


def test_el_mensaje_nombra_la_etiqueta_y_no_el_ref() -> None:
    """Si los campos se leen al revés, el mensaje diría «apunta a refs/ta…».

    Ocurrió de verdad: el rechazo imprimía los siete primeros caracteres de `refs/tags/v2.1.0`.
    """
    resultado = ejecutar([linea("refs/tags/v2.1.0", ANTERIOR)])
    assert resultado.returncode == 1
    assert "refs/tags" not in resultado.stderr
    assert ANTERIOR[:7] in resultado.stderr


def test_una_etiqueta_sobre_un_commit_no_publicado_se_rechaza() -> None:
    """El caso de la v2.0.0: la etiqueta apunta a un commit que no es lo publicado."""
    resultado = ejecutar([linea("refs/tags/v2.1.0", ANTERIOR)])
    assert resultado.returncode == 1
    assert "v2.1.0" in resultado.stderr
    assert "no es el commit publicado" in resultado.stderr


def test_una_etiqueta_sobre_el_commit_publicado_se_acepta() -> None:
    """Con un sha real del repositorio, la etiqueta correcta pasa."""
    sha = sha_de("HEAD")
    if not sha:
        pytest.skip("git no disponible para resolver HEAD")
    resultado = ejecutar([linea("refs/tags/v9.9.9", sha)], publicado=sha)
    assert resultado.returncode == 0, resultado.stderr
    assert "coherentes" in resultado.stdout


def test_una_etiqueta_sobre_un_ancestro_del_publicado_se_acepta() -> None:
    """Recolocar una etiqueta histórica sobre un commit de `main` es legítimo.

    Ese commit ya está en `main` y por tanto ya pasó estas puertas cuando `main` lo publicó. Sin
    esta condición, corregir la etiqueta `v1.4.0` —que apuntaba a un commit fuera de `main`—
    obligaba a saltarse el hook con `--no-verify`.
    """
    publicado = sha_de("HEAD")
    ancestro = sha_de("HEAD~1")
    if not publicado or not ancestro:
        pytest.skip("git no disponible para resolver HEAD y HEAD~1")
    resultado = ejecutar([linea("refs/tags/v1.4.0", ancestro)], publicado=publicado)
    assert resultado.returncode == 0, resultado.stderr
    assert "coherentes" in resultado.stdout


def test_un_commit_ajeno_a_la_historia_sigue_rechazandose() -> None:
    """La condición de ancestro no blanquea un commit que no está en `main`.

    Es el fallo de la v2.0.0: allí los commits estaban **por delante** de `origin/main`, y un
    commit por delante no es ancestro de la punta. Se construye un commit de verdad, con
    `commit-tree`, para que el rechazo no dependa de que un sha inventado no exista.
    """
    git = shutil.which("git")
    if git is None:
        pytest.skip("git no está en el PATH")
    publicado = sha_de("HEAD")
    if not publicado:
        pytest.skip("git no disponible para resolver HEAD")

    arbol = subprocess.run(
        [git, "rev-parse", "HEAD^{tree}"],
        cwd=RAIZ,
        capture_output=True,
        text=True,
        check=False,
    ).stdout.strip()
    if not arbol:
        pytest.skip("no se pudo resolver el árbol de HEAD")

    suelto = subprocess.run(
        [git, "commit-tree", arbol, "-m", "commit suelto para probar el guardián"],
        cwd=RAIZ,
        capture_output=True,
        text=True,
        check=False,
    ).stdout.strip()
    if not suelto:
        pytest.skip("git commit-tree no devolvió un sha")

    resultado = ejecutar([linea("refs/tags/v9.9.9", suelto)], publicado=publicado)
    assert resultado.returncode == 1
    assert "v9.9.9" in resultado.stderr
    assert "tampoco es ancestro" in resultado.stderr


def test_publicar_main_y_la_etiqueta_en_el_mismo_push_se_acepta() -> None:
    """`git push origin main v2.1.0`: la etiqueta aún no es `origin/main`, pero lo será."""
    resultado = ejecutar(
        [
            linea("refs/heads/main", ANTERIOR),
            linea("refs/tags/v2.1.0", ANTERIOR),
        ]
    )
    assert resultado.returncode == 0, resultado.stderr


def test_un_push_de_main_solo_no_autoriza_una_etiqueta_de_otro_commit() -> None:
    """Tener `main` en el push no blanquea una etiqueta que apunta a otro sitio."""
    resultado = ejecutar(
        [
            linea("refs/heads/main", PUBLICADO),
            linea("refs/tags/v2.1.0", ANTERIOR),
        ]
    )
    assert resultado.returncode == 1
    assert "v2.1.0" in resultado.stderr


def test_una_etiqueta_de_hito_interno_no_se_mira() -> None:
    """`v1.9.0-final` es un hito de otro proceso: no publica y no puede bloquear pushes."""
    resultado = ejecutar([linea("refs/tags/v1.9.0-final", ANTERIOR)])
    assert resultado.returncode == 0, resultado.stderr


def test_borrar_una_etiqueta_no_se_bloquea() -> None:
    """Un borrado llega con el sha a ceros; no hay etiqueta que comprobar."""
    resultado = ejecutar([linea("refs/tags/v2.1.0", CERO, PUBLICADO)])
    assert resultado.returncode == 0, resultado.stderr


def test_un_push_sin_refs_pasa() -> None:
    """Sin nada que empujar no hay nada que rechazar."""
    resultado = ejecutar([])
    assert resultado.returncode == 0, resultado.stderr


def test_sin_commit_publicado_la_etiqueta_de_release_se_rechaza() -> None:
    """Si no se sabe qué está publicado, no se publica una etiqueta a ciegas."""
    resultado = ejecutar([linea("refs/tags/v2.1.0", ANTERIOR)], publicado="")
    assert resultado.returncode == 1
    assert "v2.1.0" in resultado.stderr


def test_el_guardian_esta_versionado() -> None:
    """El hook delega en él, así que tiene que existir y estar versionado."""
    assert GUARDIAN.is_file(), f"falta {GUARDIAN}"
    git = shutil.which("git")
    if git is None:
        pytest.skip("git no está en el PATH para comprobar el seguimiento del fichero")
    listado = subprocess.run(
        [git, "ls-files", "--error-unmatch", "scripts/tag-guard.sh"],
        cwd=RAIZ,
        capture_output=True,
        text=True,
        check=False,
    )
    assert listado.returncode == 0, "scripts/tag-guard.sh no está versionado"
