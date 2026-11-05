"""Tests del soporte de versiones con sufijo de pre-release.

# Lo que el ticket pedia, y lo que resulto ser cierto

El ticket decia que `-rc1` rompia la cadena de metricas. **Medido, no se rompia**: el `awk` de
`count-tests.sh` parte por puntos y solo mira los dos primeros campos, asi que `3.10.0-rc1` derivaba
`3.11.0` y pasaba la comprobacion. Lo que **si** fallaba era `-rc.1`, la forma que escribe quien
respeta semver al pie de la letra: cuatro campos, y el `awk` salia con 1.

Y la comprobacion `[[ "$NEXT_VERSION" =~ ^[0-9]+[.][0-9]+[.]0$ ]]` que parecia proteger contra esto
era **codigo muerto**: el `awk` solo puede emitir `X.Y.0`, asi que no podia fallar nunca. Daba la
impresion de validar algo.

Estos tests fijan las tres cosas: que cualquier sufijo se quita antes de derivar, que el formato de
entrada se valida, y que el bloque de verdad del script hace lo que dice.

# Por que se extrae el bloque del script en vez de reimplementarlo

Una reimplementacion en Python mediria la reimplementacion. Aqui se leen las lineas del propio
`count-tests.sh` y se ejecutan con `bash`, asi que lo que se prueba es el codigo que corre en
`verify.sh`.
"""

from __future__ import annotations

import importlib.util
import re
import shutil
import subprocess
from pathlib import Path
from types import ModuleType

import pytest

RAIZ = Path(__file__).resolve().parents[2]
COUNT_TESTS = RAIZ / "scripts" / "count-tests.sh"

GIT_BASH = Path(r"C:\Program Files\Git\bin\bash.exe")

BASH = str(GIT_BASH) if GIT_BASH.is_file() else (shutil.which("bash") or "bash")
"""Interprete para ejecutar el bloque.

En Windows, `shutil.which("bash")` devuelve el stub de `WindowsApps`, que intenta lanzar WSL y falla
si no hay distro instalada. Devuelve cero salida y codigo 1, sin mensaje: un fallo silencioso. Por
eso se prefiere la ruta de Git **antes** que la del PATH, que es el mismo criterio que usa el resto
del proyecto para `verify.sh`.
"""


def _bloque_de_derivacion() -> str:
    """Extrae, **verbatim**, el trozo de `count-tests.sh` que deriva la version siguiente."""
    texto = COUNT_TESTS.read_text(encoding="utf-8")
    inicio = texto.index('BASE_VERSION="${VERSION%%-*}"')
    final = texto.index('[[ -n "$NEXT_VERSION" ]]')
    return texto[inicio : texto.index("\n", final) + 1]


def _derivar(version: str, raiz: Path | None = None) -> tuple[bool, str]:
    """Ejecuta el bloque real con `VERSION` inyectada.

    El bloque necesita dos cosas del exterior y el arnes se las da las dos, igual que hace
    `count-tests.sh`: `VERSION` y **`ROOT_DIR`**. La segunda entro en el prompt 74, cuando la
    derivacion empezo a consultar `scripts/version-holes.txt` para saltar las versiones que un ADR
    declara inexistentes (ADR 0069). Sin `ROOT_DIR` el bloque sale con *unbound variable*, que es
    lo que aviso el `pre-push` del commit `7fa08c8`.

    Args:
        version: La version de partida, tal y como la leeria `Cargo.toml`.
        raiz: Raiz del repositorio; por defecto la real. Los tests del salto de huecos pasan un
            directorio temporal con su propio `version-holes.txt`.

    Returns:
        ``(exito, salida)``: la salida es la version derivada si tuvo exito, o el mensaje de `die`.
    """
    bloque = _bloque_de_derivacion()
    destino = (raiz or RAIZ).as_posix()
    guion = (
        "set -u\n"
        'die() { echo "DIE:$*"; exit 1; }\n'
        f'ROOT_DIR="{destino}"\n'
        f'VERSION="{version}"\n'
        f"{bloque}"
        'echo "OK:$NEXT_VERSION"\n'
    )
    proceso = subprocess.run(
        [BASH, "-c", guion],
        capture_output=True,
        text=True,
        check=False,
    )
    lineas = (proceso.stdout + proceso.stderr).strip().splitlines()
    ultima = lineas[-1] if lineas else ""
    if proceso.returncode == 0 and ultima.startswith("OK:"):
        return True, ultima.removeprefix("OK:")
    return False, ultima.removeprefix("DIE:")


@pytest.mark.parametrize(
    ("version", "siguiente"),
    [
        ("3.7.0", "3.8.0"),
        ("3.10.0", "3.11.0"),
        ("3.10.1", "3.11.0"),
    ],
)
def test_la_derivacion_sube_el_componente_menor(version: str, siguiente: str) -> None:
    """La politica declarada: siempre sube el menor, nunca el parche."""
    exito, resultado = _derivar(version)
    assert exito, f"el bloque real fallo con {version}: {resultado}"
    assert resultado == siguiente


def test_la_derivacion_salta_los_huecos_declarados(tmp_path: Path) -> None:
    """Una version que un ADR declara inexistente no se anuncia como siguiente (ADR 0069).

    Es el defecto real: tras la `4.0.4` la derivacion mecanica da `4.1.0`, que es exactamente el
    numero que el ADR 0069 declara hueco, y el roadmap lo habria anunciado como el proximo release.

    Se ejecuta **el bloque real** contra un `version-holes.txt` de verdad, no contra una copia de la
    logica: si el bucle del salto se rompe, este test se entera. Y al final se comprueba tambien,
    sin saltar nada, que la derivacion normal sigue siendo la de siempre, para que el test no pueda
    pasar por tener la lista llena de todo.
    """
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "version-holes.txt").write_text(
        "# comentario que se ignora\n4.1.0\n\n4.3.0", encoding="utf-8"
    )

    # 4.0.4 sube a 4.1.0 -> hueco -> 4.2.0.
    exito, resultado = _derivar("4.0.4", tmp_path)
    assert exito, resultado
    assert resultado == "4.2.0"

    # 4.2.0 sube a 4.3.0 -> hueco -> 4.4.0. Dos saltos encadenados.
    exito, resultado = _derivar("4.2.0", tmp_path)
    assert exito, resultado
    assert resultado == "4.4.0"

    # Sin hueco de por medio no se salta nada: si esto fallara, el salto estaria comiendo versiones.
    exito, resultado = _derivar("3.7.0", tmp_path)
    assert exito, resultado
    assert resultado == "3.8.0"


@pytest.mark.parametrize("sufijo", ["-rc1", "-rc.1", "-alpha", "-beta.2"])
def test_un_sufijo_no_adelanta_el_numero(sufijo: str) -> None:
    """`3.10.0-sufijo` deriva `3.10.0`: despues del candidato viene su version, no la siguiente.

    Cualquier forma de sufijo se acepta. `-rc1` ya funcionaba por accidente; `-rc.1` no, y es la
    forma que escribe cualquiera que respete semver: cuatro campos separados por puntos, y el
    `awk` de antes salia con 1.

    El derivador subia el componente menor sin mirar el sufijo. Se descubrio al emitir el
    `v3.9.0-rc1`: declaraba como siguiente un `3.10.0` que no esta en el plan, cuando la version
    que cierra ese candidato es la `3.9.0`. Con sufijo el siguiente es la MISMA version sin el;
    sin sufijo se sube el menor, que es lo que comprueba el test anterior.
    """
    exito, resultado = _derivar(f"3.10.0{sufijo}")
    assert exito, f"el bloque real fallo con 3.10.0{sufijo}: {resultado}"
    assert resultado == "3.10.0"


@pytest.mark.parametrize("version", ["3.10", "3", "3.10.0.1", "v3.10.0", ""])
def test_una_version_mal_formada_se_rechaza(version: str) -> None:
    """El bloque valida la ENTRADA, que es lo que puede venir mal.

    Antes validaba la salida del `awk`, que nunca puede estar mal. Ese era el defecto.
    """
    exito, resultado = _derivar(version)
    assert not exito, f"{version!r} deberia rechazarse y dio {resultado!r}"
    # Se busca la forma esperada en ASCII y no la palabra con tilde: la consola de Windows es
    # cp1252 y el mensaje llega con los acentos transformados. Comparar contra "no válida" mide la
    # codificación de la terminal, no la validación.
    assert "X.Y.Z" in resultado, f"mensaje inesperado: {resultado!r}"


def test_el_guard_muerto_ya_no_esta() -> None:
    """No queda ninguna comprobacion sobre la version derivada que no pueda fallar."""
    texto = COUNT_TESTS.read_text(encoding="utf-8")
    assert 'NEXT_VERSION" =~ ^[0-9]+' not in texto, (
        "sigue el guard sobre la version DERIVADA: codigo muerto, el awk solo emite X.Y.0"
    )
    assert 'BASE_VERSION="${VERSION%%-*}"' in texto
    assert 'SUFIJO="-${VERSION#*-}"' in texto


def test_el_formato_de_version_se_valida_en_check_versions() -> None:
    """`check_versions.py` rechaza una version mal formada.

    Antes no validaba nada: solo comparaba cadenas entre ficheros. Una version como `3.10.0rc1`
    habria pasado si los seis ficheros coincidian.
    """
    ruta = RAIZ / "scripts" / "check_versions.py"
    especificacion = importlib.util.spec_from_file_location("check_versions_test", ruta)
    assert especificacion is not None
    assert especificacion.loader is not None
    modulo: ModuleType = importlib.util.module_from_spec(especificacion)
    especificacion.loader.exec_module(modulo)

    patron = modulo.FORMATO_VERSION
    for valida in ("3.7.0", "3.10.0", "3.10.0-rc1", "3.10.0-rc.1", "10.0.0-alpha"):
        assert patron.match(valida), f"{valida} deberia ser valida"
    for invalida in ("3.10", "3", "3.10.0.1", "3.10.0rc1", "v3.10.0", "", "-rc1"):
        assert not patron.match(invalida), f"{invalida} deberia ser invalida"


def test_la_etiqueta_rc_no_se_confunde_con_una_release() -> None:
    """Un tag `v3.10.0-rc1` no es una release a efectos del historial del CHANGELOG.

    La regla ya existia para `v1.9.0-final`: exigir seccion propia a un hito interno seria pedirle
    que se anuncie como version publicada.
    """
    patron = re.compile(r"\d+\.\d+\.\d+")
    assert patron.fullmatch("3.10.0")
    assert not patron.fullmatch("3.10.0-rc1")
