"""Comprueba el laboratorio Docker sin Docker.

# Qué verifica y por qué sin Docker

El laboratorio de `docker/` no se puede ejecutar en la máquina donde se escribió (no hay
Docker), y la regla del proyecto es que **la verificación obligatoria funcione sin conexión y
sin servicios externos**. Este script comprueba todo lo que se puede comprobar de un laboratorio
sin levantarlo:

1. Los dos scripts de shell no tienen errores de sintaxis (`bash -n`).
2. El `docker-compose.yml` es YAML válido y tiene la estructura que los scripts esperan:
   los servicios por nombre, la subred fija y un healthcheck por servicio.
3. Cada `build.dockerfile` referenciado por el compose existe.
4. Los nombres de servicio que busca `test-failover.sh` están en el compose y viceversa: un
   script que espera un servicio inexistente falla en la primera ejecución de alguien, no
   aquí.
5. Los puertos publicados son sólo de loopback: un laboratorio no debe exponerse a la red.
6. El `.dockerignore` existe y excluye `target/` y `.venv/`, porque sin él el contexto de build
   son 30 GB de artefactos y el build agota el disco antes de empezar.

Lo que **no** comprueba: que el build termine, que los contenedores arranquen ni que los siete
pasos del failover pasen. Eso está declarado como pendiente en `docs/benchmarks/docker-lab.md`,
y este script no debe fingir lo contrario.

Uso:
    .venv\\Scripts\\python.exe scripts/check_docker_lab.py
"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

root = Path(__file__).resolve().parent.parent
lab = root / "docker"
compose_file = lab / "docker-compose.yml"

SERVICES = ("dp-a", "dp-b", "node-a", "node-b")


def fail(message: str) -> None:
    """Informa de un fallo y termina con código 1."""
    print(f"x {message}", file=sys.stderr)
    raise SystemExit(1)


def _bash_funciona(binario: str) -> bool:
    """Dice si un `bash` sirve de verdad, ejecutándolo y no preguntándole al PATH.

    # Por qué no basta `shutil.which`

    En este equipo `shutil.which("bash")` devuelve `...\\WindowsApps\\bash.EXE`, el lanzador de
    WSL: existe, así que el `if found: return found` de la versión anterior lo aceptaba, y luego
    `bash -n` salía 1 **sin stderr**. El diagnóstico era «apply-netem.sh: bash -n falla» sobre un
    script correcto, es decir un guardián acusando a quien cumplió.

    La lección ya estaba escrita en el comentario de abajo —«con WSL instalado, `bash` del PATH es
    un intérprete Linux que no puede leer rutas de Windows»— y el código no la aplicaba: la
    comprobación se hacía con `is_file()` sobre la ruta de Git, nunca sobre el candidato del PATH.
    Ahora cada candidato tiene que ejecutar `true` y salir 0 **y leer un fichero del repositorio**:
    en este equipo el lanzador de WSL sale 0 con `true` y después no ve el script (`No such file or
    directory`), así que el `true` solo no basta.
    """
    sonda = Path(__file__).resolve().as_posix()
    try:
        if (
            subprocess.run(  # binario propio del sistema, sin entrada externa
                [binario, "-c", "true"],
                capture_output=True,
                text=True,
                check=False,
                timeout=30,
            ).returncode
            != 0
        ):
            return False
        return (
            subprocess.run(  # comprueba que el bash lee una ruta real de este arbol
                [binario, "-c", f"test -f '{sonda}'"],
                capture_output=True,
                text=True,
                check=False,
                timeout=30,
            ).returncode
            == 0
        )
    except (OSError, subprocess.SubprocessError):
        return False


def bash_binary() -> str:
    """Localiza un `bash` que **ejecute**, no uno que exista."""
    candidatos = [shutil.which("bash"), r"C:\Program Files\Git\bin\bash.exe"]
    for candidato in candidatos:
        if candidato and Path(candidato).is_file() and _bash_funciona(candidato):
            return candidato
    fail("no se encontró un bash que ejecute; instala Git for Windows o pon bash en el PATH")
    raise AssertionError("inalcanzable")


def check_syntax(script: Path, bash: str) -> None:
    """Comprueba la sintaxis de un script sin ejecutarlo.

    La ruta se pasa con `/` porque el `bash` de Git for Windows trata la barra invertida como
    escape: con `C:\\...\\apply-netem.sh` se comía las barras y acusaba al script de una ruta que
    no existía. Una ruta POSIX la lee cualquier bash.
    """
    result = subprocess.run(  # ruta propia del repositorio, sin entrada externa
        [bash, "-n", script.as_posix()],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        fail(f"{script.relative_to(root)}: bash -n falla\n{result.stderr.strip()}")
    print(f"  . {script.relative_to(root)}: sintaxis correcta")


def load_compose() -> dict[str, Any]:
    """Carga el compose con PyYAML."""
    try:
        import yaml  # noqa: PLC0415 - dependencia de desarrollo, se importa donde se usa
    except ImportError:
        fail("falta PyYAML: instala las dependencias de desarrollo (pyproject.toml → [dev])")
        raise AssertionError("inalcanzable") from None

    text = compose_file.read_text(encoding="utf-8")
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as error:
        fail(f"{compose_file.relative_to(root)} no es YAML válido: {error}")
        raise AssertionError("inalcanzable") from error
    if not isinstance(data, dict):
        fail(f"{compose_file.relative_to(root)} no declara un mapa de nivel superior")
        raise TypeError("el compose no es un mapa")
    return data


def check_services(data: dict[str, Any]) -> None:
    """Los servicios que los scripts esperan tienen que existir."""
    services = data.get("services")
    if not isinstance(services, dict):
        fail("el compose no declara `services`")
        return

    for name in SERVICES:
        if name not in services:
            fail(f"el compose no declara el servicio {name!r}, que test-failover.sh usa")
    print(f"  . servicios presentes: {', '.join(SERVICES)}")

    for name in SERVICES:
        if "healthcheck" not in services[name]:
            fail(f"el servicio {name!r} no tiene healthcheck; el script no sabría cuándo esperar")
    print("  . healthcheck en los cuatro servicios del pipeline")

    # Un `depends_on` que nombra un servicio inexistente es un error que Docker detecta, pero
    # aquí se detecta antes y con mejor mensaje.
    for name, service in services.items():
        depends = service.get("depends_on") or {}
        for dependency in depends:
            if dependency not in services:
                fail(f"{name!r} depende de {dependency!r}, que no existe")


def check_build_contexts(data: dict[str, Any]) -> None:
    """Cada Dockerfile referenciado tiene que existir en el disco."""
    services = data["services"]
    seen: set[str] = set()
    for name, service in services.items():
        build = service.get("build")
        if not isinstance(build, dict):
            continue
        dockerfile = build.get("dockerfile")
        if not isinstance(dockerfile, str):
            fail(f"{name!r} declara `build` sin `dockerfile`")
            return
        path = root / dockerfile
        if not path.is_file():
            fail(f"{name!r} usa {dockerfile}, que no existe")
        seen.add(dockerfile)
    for dockerfile in sorted(seen):
        print(f"  . {dockerfile}: existe")


def check_subnet(data: dict[str, Any]) -> None:
    """El laboratorio usa una subred fija, y se comprueba que está."""
    networks = data.get("networks") or {}
    lab_net = networks.get("lab") or {}
    config = (lab_net.get("ipam") or {}).get("config") or []
    if not config or "subnet" not in config[0]:
        fail("la red `lab` no declara subred; sin ella `tc` no tiene una interfaz predecible")
    subnet = config[0]["subnet"]
    if not re.fullmatch(r"\d+\.\d+\.\d+\.\d+/\d+", str(subnet)):
        fail(f"la subred {subnet!r} no parece una subred IPv4 con máscara")
    print(f"  . subred fija: {subnet}")


def check_loopback_ports(data: dict[str, Any]) -> None:
    """Los puertos publicados no pueden quedar abiertos a la red local."""
    for name, service in data["services"].items():
        for mapping in service.get("ports") or []:
            if ":" in str(mapping) and not str(mapping).startswith("127.0.0.1:"):
                fail(
                    f"{name!r} publica {mapping!r} fuera de loopback; un laboratorio no debe "
                    "exponerse a la red"
                )
    print("  . puertos publicados sólo en 127.0.0.1")


def check_script_expectations() -> None:
    """Los servicios que el script sondea tienen que ser los del compose."""
    script = (lab / "test-failover.sh").read_text(encoding="utf-8")
    referenced = set(re.findall(r"dp-[ab]|node-[ab]", script))
    missing = {name for name in referenced if name not in SERVICES}
    if missing:
        fail(f"test-failover.sh menciona servicios que el compose no declara: {sorted(missing)}")

    # Siete pasos es el contrato del prompt y del README. Si alguien añade o quita uno, el
    # documento y el script dejan de coincidir y hay que decirlo.
    steps = len(re.findall(r'^step "', script, flags=re.MULTILINE))
    if steps != 7:
        fail(f"test-failover.sh tiene {steps} pasos y el README y el prompt declaran 7")
    print(f"  . test-failover.sh: {steps} pasos, servicios coherentes")


def check_dockerignore() -> None:
    """Sin `.dockerignore`, el contexto de build son 30 GB."""
    path = root / ".dockerignore"
    if not path.is_file():
        fail("falta .dockerignore en la raíz; el contexto de build arrastraría target/ y .venv/")
    text = path.read_text(encoding="utf-8")
    for pattern in ("target/", ".venv/", "node_modules/"):
        if pattern not in text:
            fail(f".dockerignore no excluye {pattern!r}")
    print("  . .dockerignore excluye artefactos de compilación y entornos virtuales")


def main() -> int:
    """Ejecuta todas las comprobaciones estáticas del laboratorio."""
    print("laboratorio Docker · comprobaciones estáticas (sin Docker)")

    if not compose_file.is_file():
        fail(f"falta {compose_file.relative_to(root)}")

    bash = bash_binary()
    for name in ("apply-netem.sh", "test-failover.sh"):
        script = lab / name
        if not script.is_file():
            fail(f"falta {script.relative_to(root)}")
        check_syntax(script, bash)

    data = load_compose()
    check_services(data)
    check_build_contexts(data)
    check_subnet(data)
    check_loopback_ports(data)
    check_script_expectations()
    check_dockerignore()

    print("OK: laboratorio Docker coherente (no se ha ejecutado nada)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
