"""Construye el inventario de tickets con un verificador ejecutable por fila.

# Por qué existe

El prompt 69 publicó «121 tickets» en un documento y el prompt 70 habla de «158». Ninguna de las
dos cifras sale de una fuente que se pueda ejecutar. Este script produce
`docs/operations/ticket-inventory.json` con **una orden de shell por ticket**, y su compañero
`scripts/audit-tickets.py` las **ejecuta**. Un ticket cuya evidencia no exista en el árbol deja de
ser «cerrado» y pasa a ser un huérfano, que es lo único que hace honesto el recuento.

# De dónde salen los tickets

- **P64 a P68 (121)**: el título y el estado se leen de `docs/operations/backlog-p64-p68.md`, que
  ya los auditó contra el árbol en el prompt 69. El verificador se **deriva de la columna de
  evidencia**: si la evidencia cita un ADR, el verificador comprueba que ese ADR exista; si cita una
  ruta, que la ruta exista; si cita un commit, que el objeto esté en el repositorio.
- **P69 (30)**: los títulos vienen del prompt original y el estado se declara aquí, con la ruta que
  lo cierra.

# Por qué no lee los prompts

Los cinco `.txt` de los prompts 64 a 68 y el del 69 **no están versionados** (viven fuera del
repositorio, en la carpeta de trabajo del agente). Este script los lee una vez, con `--fuente`, y
escribe el JSON **dentro** del repositorio. A partir de ahí la fuente de verdad es el JSON
versionado: la auditoría no depende de que nadie conserve un `.txt`.

# Cómo se deriva un verificador

En este orden, porque el primero que aplica es el más específico:

1. `ADR NNNN` en la evidencia -> `ls docs/adr/NNNN-*.md`
2. una ruta entre comillas invertidas que exista -> `test -e <ruta>`
3. un nombre de fichero suelto entre comillas invertidas, buscado en `docs/research`,
   `docs/benchmarks` y `docs/operations` -> `test -e <ruta resuelta>`
4. un hash de 7 hexadecimales -> `git cat-file -e <hash>`
5. `metrica_NN` -> `git grep -l <nombre> -- crates`
6. un trabajo `B*`/`C*` -> la fila existe en `docs/operations/backlog.md`
7. nada de lo anterior -> se marca `necesita_verificador` y el script **falla**, en vez de inventar
   una comprobación que siempre pasaría.

Uso::

    .venv\\Scripts\\python.exe scripts/build-ticket-inventory.py \\
        --fuente C:\\Users\\josep\\Projects\\hecate-prompts
"""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
BACKLOG_P69 = RAIZ / "docs" / "operations" / "backlog-p64-p68.md"
DESTINO = RAIZ / "docs" / "operations" / "ticket-inventory.json"

ESTADOS_VALIDOS = frozenset({"cerrado", "falsado", "eliminado_con_ADR", "abierto_con_dueno"})

# Los 30 tickets del prompt 69, con el estado que les corresponde y la evidencia que los cierra.
# Se escribe a mano porque el prompt 69 no dejó un fichero de estado por ticket: dejó documentos.
# Cada fila tiene que poder señalar el documento o el ADR, y el auditor lo comprueba.
P69: dict[str, tuple[str, str]] = {
    "T01": ("cerrado", "`docs/operations/backlog-p64-p68.md`"),
    "T02": ("cerrado", "`docs/operations/backlog-classified.md`"),
    "T03": ("cerrado", "`docs/operations/backlog.md`"),
    "T04": ("eliminado_con_ADR", "ADR 0049"),
    "T05": ("eliminado_con_ADR", "ADR 0049"),
    "T06": ("eliminado_con_ADR", "ADR 0049"),
    "T07": ("eliminado_con_ADR", "ADR 0049"),
    "T08": ("eliminado_con_ADR", "ADR 0049"),
    "T09": ("cerrado", "`docs/benchmarks/thompson-vs-odar.md`"),
    "T10": ("eliminado_con_ADR", "ADR 0048"),
    "T11": ("cerrado", "`docs/operations/fase-1-closures.md`"),
    "T12": ("cerrado", "`docs/benchmarks/metrica-29-final.md`"),
    "T13": ("falsado", "ADR 0047 + `examples/hidden-signal.json`"),
    "T14": ("cerrado", "`docs/benchmarks/thompson-vs-odar.md`"),
    "T15": ("cerrado", "`docs/benchmarks/route-b-local.md`"),
    "T16": ("cerrado", "`crates/core/hecate-node/tests/pipeline.rs`"),
    "T17": ("cerrado", "`docs/operations/fase-2-closures.md`"),
    "T18": ("cerrado", "ADR 0048"),
    "T19": ("cerrado", "ADR 0050"),
    "T20": ("cerrado", "ADR 0046"),
    "T21": ("cerrado", "`docs/operations/arm64-cross-compile-v41.md`"),
    "T22": ("cerrado", "ADR 0048"),
    "T23": ("cerrado", "ADR 0050"),
    "T24": ("cerrado", "ADR 0049"),
    "T25": ("cerrado", "`docs/operations/fase-3-closures.md`"),
    "T26": ("cerrado", "`docs/operations/backlog.md`"),
    "T27": ("cerrado", "`scripts/check-rules.py`"),
    "T28": ("cerrado", "`docs/adr/0052-release-v40.md`"),
    "T29": ("cerrado", "`docs/operations/real-progress.md`"),
    "T30": ("cerrado", "`CHANGELOG.md`"),
}

# Los estados que **cambiaron** al medir en el prompt 70. El inventario de base registra lo que se
# sabia en el prompt 69; estas filas ya no valen «abierto» porque la medicion las cerro. Se
# declaran con su estado y su evidencia nuevos, y el auditor los comprueba como cualquier otro.
ESTADO_ACTUALIZADO: dict[str, tuple[str, str]] = {
    # B1 splitwise y B3 pipeline: los dos atacan el reparto de CPU, y el cuello medido es la memoria
    # (un solo nodo ya tarda 2294 ms de los 2186 del par). ADR 0053 los elimina con esa cifra.
    "P67-15": ("eliminado_con_ADR", "ADR 0053"),
    "P68-08": ("eliminado_con_ADR", "ADR 0053"),
    "P67-17": ("eliminado_con_ADR", "ADR 0053"),
    "P68-10": ("eliminado_con_ADR", "ADR 0053"),
    # B2 batch distribuido: medido con inferencia real, -4,7 %.
    "P67-16": ("cerrado", "`docs/benchmarks/route-b-real-v41.md`"),
    "P68-09": ("cerrado", "`docs/benchmarks/route-b-real-v41.md`"),
    # B4: medido y falsado contra su umbral.
    "P67-18": ("falsado", "ADR 0053"),
    # B5: la decision de no comprar, escrita con la cifra.
    "P67-19": ("cerrado", "`docs/operations/via-b-cost-benefit-v41.md`"),
    # C1: binario ARM64 real con zig.
    "P68-14": ("cerrado", "`docs/operations/arm64-cross-compile-v41.md`"),
    # C2: QEMU para Windows no trae emulacion de usuario aarch64.
    "P68-15": ("eliminado_con_ADR", "ADR 0054"),
    # C6: ring compila con zig, asi que el cambio de proveedor criptografico no hace falta.
    "P68-17": ("eliminado_con_ADR", "ADR 0054"),
    # C5: Docker sigue sin motor.
    "P64-23": ("eliminado_con_ADR", "ADR 0051"),
    "P67-14": ("eliminado_con_ADR", "ADR 0051"),
    # Los planes de placa siguen siendo trabajo real con dueno: no cambian de estado.
    "P67-24": ("abierto_con_dueno", "C3 en `docs/operations/backlog.md`"),
    "P67-25": ("abierto_con_dueno", "C4 en `docs/operations/backlog.md`"),
    "P68-16": ("abierto_con_dueno", "C3 en `docs/operations/backlog.md`"),
    "P68-20": ("abierto_con_dueno", "C4 en `docs/operations/backlog.md`"),
    "P64-22": ("cerrado", "`docs/operations/arm64-cross-compile-v41.md`"),
    "P67-20": ("cerrado", "`docs/operations/arm64-cross-compile-v41.md`"),
}

RUTAS_DE_BUSQUEDA = ("docs/research", "docs/benchmarks", "docs/operations", "docs/adr", "scripts")

# Siete filas tienen una evidencia que **no cita ninguna ruta**: dicen «falsado con la cifra» o
# «A/B vigente» y nada más. Derivar un verificador de esa prosa obligaría a inventarlo, y un
# verificador inventado es peor que ninguno: pasaria siempre. Se declaran a mano, y cada uno
# comprueba el objeto real que sostiene la afirmación.
VERIFICADOR_EXPLICITO: dict[str, str] = {
    # La perplejidad de la NCM como senal de dificultad se midio y salio azar. La cifra vive en el
    # registro del instrumento, no en un documento de benchmarks.
    "P64-11": "test -e examples/ncm-surprise.json",
    "P65-05": "test -e examples/ncm-surprise.json",
    # «4 enviadas, 1 activa» es la conclusion del ADR 0042, no de un documento suelto.
    "P64-26": "ls docs/adr/0042-*.md >/dev/null 2>&1",
    # La version que no se emitio se comprueba al reves: existe la que si salio.
    "P64-32": "git rev-parse -q --verify refs/tags/v3.9.0",
    # La medicion parcial de la via B con dos procesos mock.
    "P68-11": "test -e docs/benchmarks/route-b-local.md",
    # El criterio de contabilidad incremental que se cumple hasta en 21,5 tokens.
    "P68-21": "test -e docs/operations/prompt68-baseline.md",
    # El A/B intercalado vigente son las metricas del arnes, no un documento.
    "P68-29": "git grep -q 'fn metrica_21' -- crates/core/hecate-node/tests/four_metrics.rs",
}

FILA_BACKLOG = re.compile(
    r"^\| `(P\d\d-\d\d)` \|(.*)\| \*\*(\w+)\*\* \| (\S+) \| (\S+) \| (\S+) \| (.*) \|$"
)


def _existe(relativa: str) -> bool:
    return (RAIZ / relativa).is_file()


def _resolver(nombre: str) -> str | None:
    """Ruta del repositorio para un nombre citado, o `None` si no se encuentra."""
    if _existe(nombre):
        return nombre
    for carpeta in RUTAS_DE_BUSQUEDA:
        candidato = f"{carpeta}/{nombre}"
        if _existe(candidato):
            return candidato
    return None


def verificar_desde_evidencia(evidencia: str, trabajo: str) -> str | None:
    """Deriva la orden de shell que comprueba la evidencia, o `None` si no se puede derivar."""
    adr = re.search(r"ADR (\d{4})", evidencia)
    if adr is not None:
        numero = adr.group(1)
        return f"ls docs/adr/{numero}-*.md >/dev/null 2>&1"

    if trabajo not in ("-", "—", ""):
        return f"grep -q '^| `{trabajo}`' docs/operations/backlog.md"

    for cita in re.findall(r"`([^`]+)`", evidencia):
        resuelta = _resolver(cita)
        if resuelta is not None:
            return f"test -e {resuelta}"
        if re.fullmatch(r"[0-9a-f]{7,40}", cita):
            return f"git cat-file -e {cita}^{{commit}}"

    metrica = re.search(r"(metrica_\d+\w*)", evidencia)
    if metrica is not None:
        return f"git grep -l {metrica.group(1)} -- crates >/dev/null"

    return None


def leer_backlog_p69() -> list[dict]:
    """Las 121 filas de los prompts 64 a 68 con su estado observado y su evidencia."""
    filas = []
    for linea in BACKLOG_P69.read_text(encoding="utf-8").splitlines():
        coincidencia = FILA_BACKLOG.match(linea)
        if coincidencia is None:
            continue
        ident, titulo, estado, _codigo, _test, trabajo, evidencia = coincidencia.groups()
        filas.append(
            {
                "id": ident,
                "prompt": int(ident[1:3]),
                "titulo": titulo.strip().replace("\\|", "|"),
                "estado_observado": estado,
                "trabajo": trabajo,
                "evidencia": evidencia.strip(),
            }
        )
    return filas


def leer_p69(fuente: Path) -> list[dict]:
    """Los 30 tickets del prompt 69, con su título original."""
    datos = json.loads((fuente / "p69.json").read_text(encoding="utf-8"))
    filas = []
    for numero, titulo in datos:
        clave = f"T{int(numero):02d}"
        estado, evidencia = P69[clave]
        filas.append(
            {
                "id": f"P69-{clave}",
                "prompt": 69,
                "titulo": titulo,
                "estado_observado": estado,
                "trabajo": "-",
                "evidencia": evidencia,
            }
        )
    return filas


def main() -> int:
    """Escribe el inventario y falla si alguna fila no tiene verificador derivable."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fuente", required=True, help="carpeta con tickets.json y p69.json")
    args = parser.parse_args()

    filas = leer_backlog_p69() + leer_p69(Path(args.fuente))
    sin_verificador = []
    for fila in filas:
        observado = fila["estado_observado"]
        # `bloqueado` y `abierto` son la misma cosa para la Regla 29: trabajo con dueño. Lo que
        # cambia es la causa, no el estado del inventario.
        fila["estado"] = (
            "abierto_con_dueno"
            if observado in ("bloqueado", "abierto")
            else ("eliminado_con_ADR" if observado == "eliminado" else observado)
        )
        # Lo que la medicion del prompt 70 cambio, manda sobre lo que se sabia en el 69.
        if fila["id"] in ESTADO_ACTUALIZADO:
            fila["estado"], fila["evidencia"] = ESTADO_ACTUALIZADO[fila["id"]]
            fila["trabajo"] = "-"
        if fila["estado"] not in ESTADOS_VALIDOS:
            raise SystemExit(f"estado no valido en {fila['id']}: {fila['estado']}")
        fila["verificador"] = VERIFICADOR_EXPLICITO.get(fila["id"]) or verificar_desde_evidencia(
            fila["evidencia"], fila["trabajo"]
        )
        if fila["verificador"] is None:
            sin_verificador.append(fila["id"])

    if sin_verificador:
        print("sin verificador derivable:", len(sin_verificador))
        for ident in sin_verificador:
            print("  ", ident)
        return 1

    DESTINO.write_text(
        json.dumps({"tickets": filas}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    cuenta = Counter(fila["estado"] for fila in filas)
    print(f"inventario -> {DESTINO.relative_to(RAIZ)}")
    print(f"total {len(filas)} tickets, {dict(cuenta)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
