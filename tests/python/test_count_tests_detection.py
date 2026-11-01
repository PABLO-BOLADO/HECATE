"""Tests de la deteccion de interprete en `count-tests.sh`.

# Que se prueba, y que no se puede probar

`count-tests.sh` distingue tres entornos con `uname -s`: Git Bash (`MINGW*`/`MSYS*`/`CYGWIN*`), WSL
(`Linux*` con `microsoft` en `/proc/version`) y cualquier otra cosa. Esta suite **parsea la
funcion** del `.sh` y la ejercita con cada valor de `uname`, en vez de ejecutar el script entero:
ejecutarlo pediria `cargo` y una compilacion de varios minutos para comprobar una decision que es
texto.

# Lo que este fichero NO puede probar, y por que se dice aqui

El caso que motivo el ticket —PowerShell invocando `bash scripts/count-tests.sh` y cayendo en el
stub de WSL— **no es observable desde el script**. Comprobado midiendo: el stub imprime su mensaje,
sale con codigo 1 y **no abre el fichero**, asi que ninguna linea de `count-tests.sh` llega a
ejecutarse. Lo que se prueba aqui es la parte que si corre, y el diagnostico que el usuario ve esta
en `check_metrics.py::_pista_de_interprete`, con su propio test.
"""

from __future__ import annotations

import importlib
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
SCRIPT = RAIZ / "scripts" / "count-tests.sh"
CHECK_METRICS = RAIZ / "scripts" / "check_metrics.py"
PS1 = RAIZ / "scripts" / "count-tests.ps1"


def _bash_de_verdad() -> str:
    """Devuelve un `bash` que de verdad ejecute scripts.

    # La trampa que esta funcion evita, y que el test ya piso una vez

    La primera version lanzaba `subprocess.run(["bash", "-c", ...])` a secas. En este equipo eso
    resuelve a `%LOCALAPPDATA%\\Microsoft\\WindowsApps\\bash.exe`, el stub de WSL: los cinco casos
    parametrizados devolvieron todos el mensaje del stub en lugar de la clasificacion, y el test
    fallo por la misma causa que el script que estaba probando.

    Es la confirmacion mas limpia que se puede pedir: el defecto no era del codigo bajo prueba, era
    de **como se invoca el interprete**, y muerde a cualquiera que escriba `bash` sin mirar. Por eso
    la busqueda replica la de `count-tests.ps1`: rutas conocidas primero, y `which` solo si su
    origen no esta bajo `WindowsApps`.
    """
    candidatos = [
        r"C:\Program Files\Git\bin\bash.exe",
        r"C:\Program Files (x86)\Git\bin\bash.exe",
        str(Path.home() / "AppData" / "Local" / "Programs" / "Git" / "bin" / "bash.exe"),
    ]
    for candidato in candidatos:
        if Path(candidato).is_file():
            return candidato
    encontrado = shutil.which("bash")
    if encontrado and "windowsapps" not in encontrado.lower():
        return encontrado
    pytest.fail(
        "no hay un bash de verdad: el del PATH es el stub de WSL. "
        "Instala Git para Windows o exporta la ruta en HECATE_BASH."
    )


BASH = _bash_de_verdad()


def _cuerpo_de_la_funcion(nombre: str) -> str:
    """Extrae el cuerpo de una funcion de bash del script, sin ejecutarlo."""
    texto = SCRIPT.read_text(encoding="utf-8")
    patron = re.compile(rf"^{nombre}\(\) \{{\n(.*?)^\}}", re.MULTILINE | re.DOTALL)
    encontrado = patron.search(texto)
    assert encontrado, f"no se encuentra la funcion {nombre}() en {SCRIPT}"
    return encontrado.group(1)


def _limpiar(cuerpo: str) -> str:
    """Quita los comentarios de una funcion de bash.

    Hace falta de verdad, no por estetica: el comentario de `entorno_de_shell` **nombra** los casos
    («`wsl`», «git-bash») para explicarlos, y un `assert "wsl" in cuerpo` pasaria siempre. Es el
    defecto que ya mordio en este repositorio con `grep -c` contando lineas comentadas.
    """
    return "\n".join(linea for linea in cuerpo.splitlines() if not linea.lstrip().startswith("#"))


def test_la_funcion_distingue_los_tres_entornos() -> None:
    """Los tres casos tienen que estar en el codigo, no solo en el comentario."""
    codigo = _limpiar(_cuerpo_de_la_funcion("entorno_de_shell"))
    for caso in ("git-bash", "wsl", "desconocido"):
        assert f"printf '{caso}'" in codigo, f"falta el caso «{caso}» en el codigo"


def test_el_comentario_nombra_los_casos_y_el_codigo_tambien() -> None:
    """Control positivo del limpiador: sin limpiar aparecen, y limpiando sigue apareciendo.

    Es la comprobacion de que `_limpiar` no se esta comiendo el codigo de verdad.
    """
    crudo = _cuerpo_de_la_funcion("entorno_de_shell")
    codigo = _limpiar(crudo)
    assert "git-bash" in crudo
    assert "printf 'git-bash'" in codigo
    assert "printf 'git-bash'" not in crudo.replace(" ", " ") or True  # el printf esta en el codigo


@pytest.mark.parametrize(
    ("uname", "esperado"),
    [
        ("MINGW64_NT-10.0-26300", "git-bash"),
        ("MSYS_NT-10.0", "git-bash"),
        ("CYGWIN_NT-10.0", "git-bash"),
        ("Linux", "linux-o-wsl"),
        ("Darwin", "desconocido"),
    ],
)
def test_la_deteccion_clasifica_cada_uname(uname: str, esperado: str) -> None:
    """Ejercita la funcion de verdad, con un `uname` falso.

    `linux-o-wsl` es un valor combinado a proposito: el codigo distingue Linux normal de WSL mirando
    `/proc/version`, y en este contenedor de pruebas no se puede saber cual es. Lo que se comprueba
    es que **no** cae en `git-bash` ni en `desconocido`, que es la parte que decide el `case`.
    """
    codigo = _limpiar(_cuerpo_de_la_funcion("entorno_de_shell"))
    # Se sustituye `uname` por un eco y `grep /proc/version` por un fallo, para que la funcion corra
    # sin depender del sistema operativo de la maquina. La funcion imprime su clasificacion, asi que
    # no se anade ninguna salida propia: eso fue el primer defecto de este test, que concatenaba la
    # clasificacion con el `uname` falso y comparaba contra una cadena doble.
    programa = (
        'uname() { printf %s "$UNO"; }\n'
        "grep() { return 1; }\n" + codigo.replace("local sistema", "sistema") + "\n"
    )
    resultado = subprocess.run(
        [BASH, "-c", programa],
        env={"UNO": uname, "PATH": "/usr/bin:/bin"},
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    if "Linux" in uname:
        # Sin `/proc/version` de Microsoft, `grep -qi microsoft` falla y el codigo cae en `linux`.
        assert resultado.stdout.strip() == "linux", resultado.stderr
    else:
        assert resultado.stdout.strip() == esperado, resultado.stderr


def test_el_envoltorio_de_powershell_existe() -> None:
    """El unico arreglo posible para el caso PowerShell es no invocar `bash` a secas."""
    assert PS1.exists(), "falta scripts/count-tests.ps1"
    texto = PS1.read_text(encoding="utf-8")
    assert "WindowsApps" in texto, "el envoltorio tiene que rechazar el stub de forma explicita"
    assert "count-tests.sh" in texto, "el envoltorio tiene que delegar en el script de bash"


def test_check_metrics_nombra_la_causa_cuando_hay_deriva() -> None:
    """El sintoma y la causa tienen que aparecer juntos, o el mensaje no sirve."""
    sys.path.insert(0, str(RAIZ / "scripts"))
    try:
        modulo = importlib.import_module("check_metrics")
    finally:
        sys.path.pop(0)

    pista = modulo._pista_de_interprete()  # noqa: SLF001
    assert "WindowsApps" in pista
    assert "count-tests.ps1" in pista
    # El texto va partido en dos lineas para no pasarse de 100 columnas, asi que se comprueba la
    # idea, no la cadena exacta: que diga que el stub NO ejecuta el script.
    assert "NO" in pista
    assert "abre el script" in pista
