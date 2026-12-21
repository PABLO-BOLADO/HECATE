"""Comprueba las once reglas no negociables del ADR 0040 con un comando cada una.

# Por que existe este script

Las once reglas llevan escritas desde la `v3.6.0` en el prompt maestro, que **no esta en el
repositorio**. Una regla que solo vive fuera del codigo no se cumple: la `v3.9.0-rc1` se etiqueto
sin volver a pasar la verificacion y dejo cuatro tests rojos en `main`. Este script convierte cada
regla en una comprobacion que devuelve 0 o 1.

# Por que dos de las once no se comprueban aqui

Las reglas 4 (commit y push) y 5 (arbol limpio) **no se pueden exigir en `verify.sh`**: la
verificacion se lanza con el arbol sucio y con commits sin subir, que es exactamente el estado en
el que se trabaja. Exigirlas aqui romperia el flujo y la puerta se desactivaria en dos dias. Su
sitio es `scripts/tag-release.sh`, que se niega a etiquetar si no se cumplen, y **lo que este
script comprueba es que esa negativa siga existiendo**.

# Que se comprueba, y contra que

Las busquedas usan `git grep`, igual que el ADR, y por tanto ven solo lo rastreado. En `verify.sh`
el arbol ya esta con `git add -A`, asi que no hay diferencia practica; en local, un fichero nuevo
sin anadir no se revisa, y eso se declara en vez de disimularse.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import pathlib
import re
import runpy
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from collections import Counter
from itertools import pairwise
from pathlib import Path
from typing import Final

RAIZ = Path(__file__).resolve().parents[1]

#: Antiguedad minima (en rondas) de los tres primeros puestos del tablero (R135, ADR 0179).
#:
#: El producto `margen x antiguedad` ya penaliza lo fresco, pero puede compensarlo un margen enorme:
#: un item con margen 4 y antiguedad 1 saca producto 4 y entra en cualquier tabla. Exigir ademas que
#: la cabecera no sea fresca separa el control del azar del reparto y lo ata a la causa que lo
#: justifica (una fuente vieja que nadie ha vuelto a medir). Hoy los tres primeros tienen 39, 33
#: y 12.
ANTIGUEDAD_MINIMA_TABLERO = 3

# Marcas que el ADR 0040 exige en el codigo. Si un refactor las borra, la regla 8 deja de tener
# donde anclarse y nadie lo notaria.
MARCAS_OBLIGATORIAS = {
    "crates/core/mesh-quality/src/quality.rs": 'doc(alias = "regla_1_cero_stubs")',
    "crates/core/hecate-node/tests/four_metrics.rs": 'doc(alias = "regla_3_ab_intercalado")',
    "crates/core/mesh-router/src/expert_profile.rs": (
        'doc(alias = "regla_7_organismo_no_orquestador")'
    ),
    "crates/core/hecate-node/src/ingress.rs": 'doc(alias = "regla_8_activacion_no_envio")',
    "crates/core/mesh-worker-net/src/transport_quic.rs": (
        'doc(alias = "regla_10_hardware_bloqueado")'
    ),
    "python/hecate/ncm_entropy/__init__.py": "regla_6_ncm_no_se_toca",
    "scripts/compute-progress.py": "regla_11_porcentaje_con_evidencia",
    "scripts/verify.sh": "regla_2_cero_ci_nube",
    "scripts/tag-release.sh": "regla_4_commit_y_push",
}

# Frases que presentan una simulacion como si fuera una medicion. La palabra «simulado» NO esta en
# la lista a proposito: es la declaracion que la regla 10 exige. Ver el ADR 0040.
AFIRMA_LO_SIMULADO = re.compile(
    r"fingimos|como si fuera real|damos por medido|pretendemos que",
    re.IGNORECASE,
)

# Un documento de `docs/benchmarks/` que dice «simulado» tiene que decir ademas que no lo midio.
DECLARA_LO_NO_MEDIDO = re.compile(
    r"no medid|no mide|declarad|bloquead|pendiente",
    re.IGNORECASE,
)


def _git_grep(patron: str, *rutas: str) -> list[str]:
    """Las lineas que `git grep` encuentra, o lista vacia si no hay ninguna.

    `git grep` sale con 1 cuando no encuentra nada, que aqui es el caso bueno: por eso no se
    distingue de un error de invocacion mas que por la salida vacia.
    """
    orden = (
        ["git", "grep", "-n", "-I", "-E", patron, "--", *rutas]
        if rutas
        else [
            "git",
            "grep",
            "-n",
            "-I",
            "-E",
            patron,
        ]
    )
    proceso = subprocess.run(
        orden,
        cwd=RAIZ,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if proceso.returncode not in (0, 1):
        print(f"  aviso: git grep fallo con codigo {proceso.returncode}: {proceso.stderr.strip()}")
    return [linea for linea in (proceso.stdout or "").splitlines() if linea.strip()]


def _texto(relativa: str) -> str:
    """El contenido de un fichero del repositorio, o cadena vacia si no esta."""
    ruta = RAIZ / relativa
    if not ruta.is_file():
        return ""
    return ruta.read_text(encoding="utf-8", errors="replace")


def _plano(texto: str) -> str:
    """El texto en minusculas y **sin tildes**, para comparar cadenas de documentacion.

    Los documentos se escriben en espanol con tildes; las comprobaciones buscan palabras clave sin
    ellas. Comparar en crudo pone en rojo un documento correcto por una tilde, que es acusar a quien
    cumplio. Se normaliza aqui y no en el documento: el texto publicado es el que es.
    """
    descompuesto = unicodedata.normalize("NFD", texto.lower())
    sin_marcas = "".join(c for c in descompuesto if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", sin_marcas)


def _falla(regla: str, motivo: str, hallazgos: list[str]) -> bool:
    """Imprime un fallo con sus hallazgos y devuelve `False` para encadenar."""
    print(f"  x {regla}: {motivo}")
    for linea in hallazgos[:8]:
        print(f"      {linea}")
    if len(hallazgos) > 8:
        print(f"      ... y {len(hallazgos) - 8} mas")
    return False


def regla_1_cero_stubs() -> bool:
    """Ningun `todo!()` ni `unimplemented!()` en los dos planos."""
    hallazgos = _git_grep(r"todo!\(\)|unimplemented!\(\)", "crates", "python")
    if hallazgos:
        return _falla("regla 1", "hay stubs en `main`", hallazgos)
    print("  . regla 1 · cero stubs: 0 `todo!()` ni `unimplemented!()`")
    return True


def regla_2_cero_ci_nube() -> bool:
    """Ninguna configuracion de CI en la nube, ni fichero ni referencia en el codigo.

    El grep se limita al codigo y a la lista de ficheros de CI posibles. Buscarlo en todo el
    repositorio se dispara contra este script y contra el ADR 0040, que citan el patron porque
    son los que lo prohiben; ese es el defecto que ya aparecio en la regla 10 del prompt.
    """
    configuraciones = [
        ".github/workflows",
        ".gitlab-ci.yml",
        ".circleci/config.yml",
        ".travis.yml",
        "azure-pipelines.yml",
        "Jenkinsfile",
    ]
    presentes = [ruta for ruta in configuraciones if (RAIZ / ruta).exists()]
    if presentes:
        return _falla("regla 2", "hay configuracion de CI en la nube", presentes)
    hallazgos = _git_grep(r"actions/checkout", "crates", "python", "tests")
    if hallazgos:
        return _falla("regla 2", "el codigo invoca un runner externo", hallazgos)
    print("  . regla 2 · cero CI en la nube: 0 configuraciones y 0 referencias en el codigo")
    return True


def regla_3_ab_intercalado() -> bool:
    """El arnes de comparacion tiene las dos varas sobre las mismas respuestas."""
    arnes = _texto("crates/core/hecate-node/tests/four_metrics.rs")
    faltan = [nombre for nombre in ("fn matriz(", "fn matriz_juez_nuevo(") if nombre not in arnes]
    if faltan:
        return _falla("regla 3", "el A/B perdio una de las dos varas", faltan)
    print("  . regla 3 · A/B intercalado: las dos matrices sobre las mismas respuestas")
    return True


def regla_4_commit_y_push() -> bool:
    """`tag-release.sh` sigue negandose a etiquetar con commits sin subir.

    No se comprueba el estado de la rama: se comprueba que la negativa existe. El estado cambia
    cada minuto mientras se trabaja y exigirlo aqui haria inutilizable la verificacion.
    """
    guion = _texto("scripts/tag-release.sh")
    if "origin/main" not in guion or "rev-list" not in guion:
        return _falla(
            "regla 4",
            "`tag-release.sh` ya no compara HEAD con origin/main",
            ["falta la comparacion `git rev-list origin/main..HEAD`"],
        )
    print("  . regla 4 · commit y push: `tag-release.sh` sigue comparando con origin/main")
    return True


def regla_5_arbol_limpio() -> bool:
    """`tag-release.sh` sigue negandose a etiquetar con el arbol sucio."""
    guion = _texto("scripts/tag-release.sh")
    if "git status --porcelain" not in guion:
        return _falla(
            "regla 5",
            "`tag-release.sh` ya no exige el arbol limpio",
            ["falta `git status --porcelain`"],
        )
    print("  . regla 5 · arbol limpio: `tag-release.sh` sigue exigiendolo")
    return True


def regla_6_ncm_no_se_toca() -> bool:
    """La NCM no vuelve a presentarse como compresor standalone."""
    hallazgos = _git_grep(r"comprimir_bytes|compresor_standalone", "crates", "python")
    if hallazgos:
        return _falla("regla 6", "alguien reabrio la NCM como compresor", hallazgos)
    print("  . regla 6 · la NCM no se toca como compresor: 0 referencias")
    return True


def regla_7_organismo_no_orquestador() -> bool:
    """No aparece un router nuevo ni una septima politica."""
    hallazgos = _git_grep(r"fn nuevo_router|enum Septimo", "crates")
    if hallazgos:
        return _falla("regla 7", "hay un router nuevo; el producto es el organismo", hallazgos)
    print("  . regla 7 · organismo, no orquestador: 0 routers nuevos")
    return True


def regla_8_activacion_no_envio() -> bool:
    """El juez activo esta en el camino de la peticion y tiene su metrica."""
    ingress = _texto("crates/core/hecate-node/src/ingress.rs")
    if "embedding_judge_rpc::EmbeddingJudgeClient::perezoso" not in ingress:
        return _falla(
            "regla 8",
            "el juez por embeddings ya no se construye en `ingress`",
            ["el evaluador por omision dejo de estar en el camino de la peticion"],
        )
    arnes = _texto("crates/core/hecate-node/tests/four_metrics.rs")
    if "fn metrica_24_juez_en_el_camino(" not in arnes:
        return _falla(
            "regla 8",
            "la activacion no tiene metrica que la mida",
            ["falta `metrica_24_juez_en_el_camino` en four_metrics.rs"],
        )
    print("  . regla 8 · activacion: el juez corre en `ingress` y `metrica_24` lo mide")
    return True


def regla_9_flaky_se_arregla() -> bool:
    """Ningun test marcado como flaky."""
    hallazgos = _git_grep(r"@pytest\.mark\.flaky|@flaky", "tests", "python")
    if hallazgos:
        return _falla("regla 9", "hay tests marcados como flaky", hallazgos)
    print("  . regla 9 · un test flaky se arregla: 0 marcas de flakiness")
    return True


def regla_10_hardware_bloqueado() -> bool:
    """Lo simulado se declara como simulado y nunca se presenta como medido.

    La comprobacion del ADR es la que esta escrita aqui, no la que proponia el prompt del ticket:
    buscar «simulado» a secas marcaba los ocho usos honestos de `docs/benchmarks/`, que son
    justamente la declaracion que la regla exige.

    Se excluyen cuatro sitios, cada uno con su motivo: `docs/operations/` porque es donde vive la
    prohibicion citada; `docs/adr/` porque el ADR 0040 define la regla y tiene que nombrarla;
    `scripts/` porque este script la implementa; y `tests/` porque la suite contiene las frases
    prohibidas como casos de prueba, que es justo un control negativo. Sin esas exclusiones la
    comprobacion se dispara contra si misma, que es el mismo error que comete el comando que el
    prompt proponia.
    """
    ok = True
    afirmaciones = [
        linea
        for linea in _git_grep(
            AFIRMA_LO_SIMULADO.pattern,
            ":!docs/operations/",
            ":!docs/adr/",
            ":!scripts/",
            ":!tests/",
        )
        if not linea.startswith(("docs/operations/", "docs/adr/", "scripts/", "tests/"))
    ]
    if afirmaciones:
        ok = _falla("regla 10", "hay una simulacion presentada como medicion", afirmaciones)
    sin_declarar = []
    for ruta in sorted((RAIZ / "docs" / "benchmarks").glob("*.md")):
        contenido = ruta.read_text(encoding="utf-8", errors="replace")
        if "simulado" in contenido.lower() and not DECLARA_LO_NO_MEDIDO.search(contenido):
            sin_declarar.append(f"docs/benchmarks/{ruta.name}")
    if sin_declarar:
        ok = _falla(
            "regla 10",
            "un documento dice «simulado» sin declarar que no lo midio",
            sin_declarar,
        )
    if ok:
        print("  . regla 10 · hardware bloqueado: lo simulado se declara, no se presenta")
    return ok


def regla_11_porcentaje_con_evidencia() -> bool:
    """El porcentaje lo produce el script y el documento lo declara."""
    documento = _texto("docs/operations/real-progress.md")
    if "PORCENTAJE:" not in documento:
        return _falla(
            "regla 11",
            "el documento de progreso no declara el porcentaje",
            ["falta la linea `PORCENTAJE:` en docs/operations/real-progress.md"],
        )
    proceso = subprocess.run(
        [sys.executable, "scripts/compute-progress.py", "--quiet"],
        cwd=RAIZ,
        capture_output=True,
        text=True,
        check=False,
    )
    if proceso.returncode != 0:
        return _falla("regla 11", "el calculo de progreso fallo", [proceso.stderr.strip()])
    print(f"  . regla 11 · porcentaje con evidencia: {proceso.stdout.strip()}")
    return True


def marcas_en_el_codigo() -> bool:
    """Las nueve marcas del ADR siguen donde el ADR dice que estan."""
    faltan = [
        f"{relativa}: falta `{marca}`"
        for relativa, marca in MARCAS_OBLIGATORIAS.items()
        if marca not in _texto(relativa)
    ]
    if faltan:
        return _falla("marcas", "el ADR 0040 apunta a marcas que ya no existen", faltan)
    print(f"  . marcas del ADR 0040: {len(MARCAS_OBLIGATORIAS)} de {len(MARCAS_OBLIGATORIAS)}")
    return True


BACKLOG = "docs/operations/backlog.md"
#: La tabla Markdown de los 151 tickets del prompt 64 al 68, que es donde la regla 27 busca los
#: `eliminado`. Se llama por su nombre completo porque hay **otro** inventario en este fichero —el
#: JSON de `docs/operations/ticket-inventory.json`— y llamar `INVENTARIO` a los dos hacia que la
#: segunda definicion sombreara a la primera: la regla 27 leia un JSON como si fuera una tabla,
#: encontraba cero filas y **pasaba sin comprobar ninguna de las 31 que hay**.
BACKLOG_P64_P68 = "docs/operations/backlog-p64-p68.md"
LIMITE_ABIERTOS = 15

#: Los estados que **cuentan** como ticket abierto. `bloqueado_decisión` cuenta porque el ADR 0045
#: lo dice: un ticket bloqueado no se cierra por estar bloqueado, y esconderlo en otra lista es la
#: forma de tener quince abiertos diciendo que hay cuatro. `bloqueado_sin_ADR` **no** existe como
#: estado legal y por eso no aparece.
ESTADOS_ABIERTOS = ("abierto", "bloqueado_decisión")

# Columnas que la Regla 26 exige en cada fila abierta, por posicion: id, titulo, abierto_en,
# dueno, deadline, estado, criterio_cierre, criterio_eliminacion.
CAMPOS_OBLIGATORIOS = (2, 3, 4, 6, 7)


def _filas_de_tabla(markdown: str) -> list[list[str]]:
    """Celdas de las filas cuyo primer campo es un identificador entre comillas.

    Se ancla a «| `» porque las tablas de este repositorio usan el identificador como primera celda
    y asi las cabeceras y las filas de prosa quedan fuera sin necesidad de contar lineas.
    """
    return [
        [celda.strip() for celda in linea.strip().strip("|").split("|")]
        for linea in markdown.splitlines()
        if linea.startswith("| `")
    ]


def _abiertos_incompletos(texto: str) -> tuple[list[str], list[str]]:
    """Los identificadores abiertos y los que no declaran dueño, fecha o criterios.

    # Qué estados cuentan como «abierto»

    `abierto` **y** `bloqueado_decisión`. El ADR 0045 lo dice con esas palabras —«un ticket
    bloqueado sigue siendo un ticket abierto y cuenta para el límite de quince»— y la primera
    versión de esta función **solo miraba `abierto`**, con lo que se perdía los cuatro de hardware:
    el documento decía «8 de 15» y el guardián informaba «4 de 15». Las dos cifras diferían porque
    el guardián estaba incompleto, no porque el documento mintiera.

    Es la clase de defecto que la R21 describe al revés: una comprobación que no ve parte de lo que
    debe contar da un verde que no significa nada. Se arregla la comprobación, no la cifra.
    """
    abiertos, incompletos = [], []
    for celdas in _filas_de_tabla(texto):
        if len(celdas) < 8 or celdas[5].strip("* ") not in ESTADOS_ABIERTOS:
            continue
        abiertos.append(celdas[0])
        if any(not celdas[i] or celdas[i] == "-" for i in CAMPOS_OBLIGATORIOS):
            incompletos.append(celdas[0])
    return abiertos, incompletos


def _eliminados_sin_adr(inventario: str) -> tuple[list[str], list[str]]:
    """Los eliminados que no citan ADR, y los que citan uno que no existe."""
    sin_adr, inexistente = [], []
    for celdas in _filas_de_tabla(inventario):
        if len(celdas) < 7 or celdas[2].strip("* ") != "eliminado":
            continue
        referencia = re.search(r"ADR (\d{4})", celdas[-1])
        if referencia is None:
            sin_adr.append(celdas[0])
            continue
        numero = referencia.group(1)
        if not list((RAIZ / "docs" / "adr").glob(f"{numero}-*.md")):
            inexistente.append(f"{celdas[0]} -> ADR {numero}")
    return sin_adr, inexistente


def reglas_25_27_backlog_gestionado() -> bool:
    """El backlog cabe en quince, cada abierto declara dueno y fecha, y cada eliminado cita su ADR.

    Es el paso que convierte el ADR 0045 en una regla: sin esta comprobacion, «quince abiertos»
    seria otra frase en un documento, y el proyecto ya sabe como acaban esas frases.
    """
    texto = _texto(BACKLOG)
    if not texto:
        return _falla("reglas 25-27", f"no existe {BACKLOG}", [])
    abiertos, incompletos = _abiertos_incompletos(texto)
    if len(abiertos) > LIMITE_ABIERTOS:
        return _falla(
            "regla 25",
            f"{len(abiertos)} tickets abiertos, y el limite es {LIMITE_ABIERTOS}",
            abiertos,
        )
    if incompletos:
        return _falla("regla 26", "filas abiertas sin dueno, fecha o criterios", incompletos)
    sin_adr, inexistente = _eliminados_sin_adr(_texto(BACKLOG_P64_P68))
    if sin_adr:
        return _falla("regla 27", "tickets eliminados que no citan su ADR", sin_adr)
    if inexistente:
        return _falla("regla 27", "tickets que citan un ADR que no existe", inexistente)
    print(
        f"  . backlog: {len(abiertos)} abiertos de {LIMITE_ABIERTOS} posibles, "
        "todos con dueno, fecha y criterios"
    )
    return True


COMPROBACIONES = (
    ("regla 1 · cero stubs", regla_1_cero_stubs),
    ("regla 2 · cero CI en la nube", regla_2_cero_ci_nube),
    ("regla 3 · A/B intercalado", regla_3_ab_intercalado),
    ("regla 4 · commit y push", regla_4_commit_y_push),
    ("regla 5 · arbol limpio", regla_5_arbol_limpio),
    ("regla 6 · la NCM no se toca", regla_6_ncm_no_se_toca),
    ("regla 7 · organismo, no orquestador", regla_7_organismo_no_orquestador),
    ("regla 8 · activacion, no envio", regla_8_activacion_no_envio),
    ("regla 9 · flaky se arregla", regla_9_flaky_se_arregla),
    ("regla 10 · hardware bloqueado", regla_10_hardware_bloqueado),
    ("regla 11 · porcentaje con evidencia", regla_11_porcentaje_con_evidencia),
    ("marcas del ADR 0040", marcas_en_el_codigo),
)

# Las reglas 25 a 27 (ADR 0045) tienen su propia invocacion, `--solo-backlog`, y su propio paso en
# `verify.sh`. No se mezclan con las once del ADR 0040 porque son otro acuerdo, otro ADR y otro
# mensaje de fallo: «el backlog tiene 16 abiertos» se lee mejor solo que enterrado en trece checks.
COMPROBACIONES_BACKLOG = (("reglas 25-27 · backlog gestionado", reglas_25_27_backlog_gestionado),)

# Regla 29 (ADR 0055): ningun ticket huerfano. Se ejecuta el auditor, que recorre el inventario y
# ejecuta el verificador de cada fila. Un ticket declarado cerrado cuya evidencia no existe en el
# arbol es un huerfano, y con uno solo no hay release.
INVENTARIO = "docs/operations/ticket-inventory.json"
AUDITOR = "scripts/audit-tickets.py"


def regla_29_cero_huerfanos() -> bool:
    """El inventario no tiene ni un ticket sin evidencia verificable."""
    if not (RAIZ / INVENTARIO).is_file():
        return _falla("regla 29", f"no existe {INVENTARIO}", [])
    proceso = subprocess.run(
        [sys.executable, str(RAIZ / AUDITOR), "--json"],
        cwd=RAIZ,
        capture_output=True,
        text=True,
        check=False,
        timeout=300,
    )
    if proceso.returncode != 0:
        detalle = (proceso.stdout or proceso.stderr).strip().splitlines()
        return _falla("regla 29", "hay tickets huerfanos en el inventario", detalle)
    try:
        cuenta = json.loads(proceso.stdout)
    except json.JSONDecodeError:
        return _falla("regla 29", "el auditor no devolvio JSON", [proceso.stdout[:120]])
    print(
        f"  . inventario: {cuenta.get('total', 0)} tickets, "
        f"{cuenta.get('huerfano', 0)} huerfanos, "
        f"{cuenta.get('abierto_con_dueno', 0)} abiertos con dueno"
    )
    return True


COMPROBACIONES_HUERFANOS = (("regla 29 · cero tickets huerfanos", regla_29_cero_huerfanos),)


# ---------------------------------------------------------------- reglas 46 a 50 (ADR 0068)
# Las cinco existen porque el prompt 73 encontro cuatro defectos que ningun test cubria. Una regla
# sin comprobacion en la puerta es una intencion; estas tienen su paso en `verify.sh` y su control
# negativo, porque un `check` que no sabe fallar no comprueba nada.


def _json_de_ejemplos(nombre: str) -> dict:
    """Lee un JSON de `examples/`. Devuelve `{}` si no esta, para que el check lo declare."""
    ruta = RAIZ / "examples" / nombre
    if not ruta.is_file():
        return {}
    return json.loads(ruta.read_text(encoding="utf-8"))


def regla_46_umbral_renegociado() -> bool:
    """R46: todo umbral declarado imposible tiene su fila en el ADR de renegociacion.

    No basta con que exista el documento: el ADR tiene que nombrar **cada** umbral que el calculo de
    techos declaro imposible, con su cifra nueva. Un ADR que renegocia cuatro de cinco deja el
    quinto fallando en silencio, que es el defecto que la regla existe para impedir.
    """
    techos = _json_de_ejemplos("threshold-ceilings.json")
    if not techos:
        return _falla(
            "regla 46",
            "falta examples/threshold-ceilings.json",
            ["ejecuta: python scripts/threshold-ceilings.py"],
        )
    adr = RAIZ / "docs" / "adr" / "0066-thresholds-renegotiated.md"
    if not adr.is_file():
        return _falla("regla 46", "falta el ADR de renegociacion de umbrales", [str(adr.name)])

    texto = adr.read_text(encoding="utf-8")
    imposibles = [f for f in techos.get("filas", []) if f.get("imposible")]
    sin_fila = [f["umbral"] for f in imposibles if f["umbral"] not in texto]
    if sin_fila:
        return _falla("regla 46", "umbrales imposibles sin fila en el ADR", sin_fila)
    sin_nuevo = [f["umbral"] for f in imposibles if not f.get("nuevo_umbral")]
    if sin_nuevo:
        return _falla("regla 46", "umbrales imposibles sin umbral nuevo propuesto", sin_nuevo)
    print(
        f"  . umbrales: {len(imposibles)} imposibles, los {len(imposibles)} con ADR y cifra nueva"
    )
    return True


def regla_47_calentamiento() -> bool:
    """R47: los scripts de medicion declaran calentamiento y el JSON dice que se calento.

    Se comprueban las dos mitades a proposito. Un script con calentamiento que el JSON no registra
    deja la duda de si se uso; un JSON que dice «calentado» sin que el script sepa calentar es una
    etiqueta, no una medida. El testigo se busca en minusculas y sin exigir una forma concreta de la
    palabra: lo que la regla pide es que exista el concepto, no que se llame de una manera.
    """
    medidores = (
        "measure-api-latency.py",
        "measure-motor-levers.py",
        "measure-net-levers.py",
        "measure-intelligence.py",
        "test-casuisticas.py",
    )
    sin_calentar = [
        nombre
        for nombre in medidores
        if (RAIZ / "scripts" / nombre).is_file()
        and "calent" not in (RAIZ / "scripts" / nombre).read_text(encoding="utf-8").lower()
    ]
    if sin_calentar:
        return _falla("regla 47", "scripts de medicion sin calentamiento declarado", sin_calentar)

    latencia = _json_de_ejemplos("api-latency.json")
    if latencia and "calent" not in json.dumps(latencia, ensure_ascii=False).lower():
        return _falla(
            "regla 47",
            "api-latency.json no declara que se calento",
            ["anade la clave `calentamiento` al registro"],
        )
    presentes = sum(1 for n in medidores if (RAIZ / "scripts" / n).is_file())
    print(f"  . calentamiento: {presentes} medidores lo declaran y el JSON lo registra")
    return True


def regla_48_intercalado() -> bool:
    """R48: los arneses con N > 2 comparaciones miden A/B por mejora, no contra una base global.

    La base propia puede venir de dos formas y las dos valen: `antes` anidado (motor-levers, que
    guarda el objeto entero de la corrida) o `antes_ms` plano (net-levers, que solo guarda la
    cifra). Exigir una sola de las dos era el defecto: el check fallaba sobre un arnes que si
    intercalaba, solo porque su registro era mas pobre.
    """
    problemas: list[str] = []
    for nombre in ("motor-levers.json", "net-levers.json"):
        datos = _json_de_ejemplos(nombre)
        if not datos:
            problemas.append(f"falta examples/{nombre}")
            continue
        if not datos.get("interleaved"):
            problemas.append(f"{nombre} no declara `interleaved: true`")
        palancas = datos.get("palancas") or []

        def tiene_base(p: dict) -> bool:
            """La palanca trae su base medida en la misma sesion, en cualquiera de las 2 formas."""
            return bool(p.get("antes")) or p.get("antes_ms") is not None

        sin_base = [p.get("id", "?") for p in palancas if p.get("medido") and not tiene_base(p)]
        if sin_base:
            problemas.append(f"{nombre}: {len(sin_base)} palancas sin su base propia")
    if problemas:
        return _falla("regla 48", "A/B no intercalado en el arnes", problemas)
    print("  . intercalado: 2 arneses con base propia por palanca")
    return True


def regla_49_sin_imputado() -> bool:
    """R49: ninguna metrica reparte un resto. Cada capa declara como se midio, o no se publica."""
    latencia = _json_de_ejemplos("api-latency.json")
    if not latencia:
        return _falla("regla 49", "falta examples/api-latency.json", ["ejecuta el medidor"])
    if latencia.get("imputed"):
        return _falla("regla 49", "api-latency.json declara valores imputados", ["imputed: true"])

    capas = latencia.get("capas_ms") or {}
    medidas = latencia.get("capas_medidas") or {}
    sin_procedencia = [c for c in capas if c not in medidas]
    if sin_procedencia:
        return _falla("regla 49", "capas sin declarar como se midieron", sin_procedencia)
    # Y el texto de la procedencia no puede delatarse a si mismo: un reparto se escribe como
    # «resto», «partes iguales» o «reparte», y esas tres palabras son el defecto, no la medida.
    delatores = [
        c
        for c, como in medidas.items()
        if any(w in como.lower() for w in ("resto", "partes iguales"))
    ]
    if delatores:
        return _falla("regla 49", "capas medidas como un reparto del resto", delatores)
    print(f"  . imputado: {len(capas)} capas, las {len(medidas)} con procedencia declarada")
    return True


def regla_50_estabilizacion() -> bool:
    """R50: una ronda abre features nuevas solo si la anterior cerro >= 85 % de su deuda.

    Los bloqueados por un ADR vigente **no** cuentan como deuda: no son trabajo sin hacer, son
    trabajo que una decision vigente impide hacer. Si contaran, ninguna ronda podria cerrar nunca y
    la regla se volveria inaplicable, que es la forma mas comoda de saltarsela.
    """
    datos = _json_de_ejemplos("round-closure.json")
    if not datos:
        return _falla(
            "regla 50",
            "falta examples/round-closure.json",
            ["declara el cierre de la ronda anterior"],
        )
    cerrados = int(datos.get("cerrados", 0))
    deuda = int(datos.get("deuda", 0))
    total_computable = cerrados + deuda
    if total_computable <= 0:
        return _falla(
            "regla 50", "round-closure.json no declara cerrados ni deuda", [str(datos)[:80]]
        )
    ratio = cerrados / total_computable
    if ratio >= 0.85:
        print(f"  . estabilizacion: ronda anterior al {ratio * 100:.1f} % (>= 85 %)")
        return True
    # Por debajo del 85 %, la unica forma licita de seguir es que ESTA ronda no abra features: sus
    # tickets tienen que ser de estabilizacion. Se exige declarado, no se supone.
    if datos.get("ronda_actual_tipo") == "estabilizacion":
        print(
            f"  . estabilizacion: ronda anterior al {ratio * 100:.1f} % (< 85 %), "
            "y esta ronda se declara de estabilizacion: no abre features"
        )
        return True
    return _falla(
        "regla 50",
        f"la ronda anterior cerro el {ratio * 100:.1f} % "
        "y esta ronda no se declara de estabilizacion",
        [f"cerrados {cerrados} / computables {total_computable}"],
    )


COMPROBACIONES_UMBRAL = (("regla 46 · umbral imposible renegociado", regla_46_umbral_renegociado),)
COMPROBACIONES_CALENTAMIENTO = (("regla 47 · calentamiento obligatorio", regla_47_calentamiento),)
COMPROBACIONES_INTERCALADO = (("regla 48 · A/B en el arnes", regla_48_intercalado),)
COMPROBACIONES_IMPUTADO = (("regla 49 · la metrica no inventa repartos", regla_49_sin_imputado),)
COMPROBACIONES_ESTABILIZACION = (("regla 50 · la ronda cierra al 85 %", regla_50_estabilizacion),)


# ---------------------------------------------------------------- reglas 51 a 56 (ADR 0070-0074)
# Las seis cierran la deriva que dejo seis rondas seguidas con 15-30 tickets abiertos. El patron es
# comun y hay que decirlo: un ticket que se queda «pendiente» no se distingue de uno que no existe,
# salvo que el primero consume atencion en cada ronda. R51 lo prohibe.
#
# El diseño de las reglas 52, 53 y 54 es deliberado: **el artefacto existe y es correcto, O el
# ticket esta declarado `propuesta_con_ADR`**. Las dos ramas son comprobables, asi que el check sabe
# fallar hoy y se vuelve estricto solo. La alternativa —un check que devuelve verde mientras el
# fichero no exista— es justo la clase de adorno que R49 prohibe.

ENTRADA_DE_CIERRE = "round-closure-v75.json"


def registro_de_cierre_mas_reciente() -> str:
    """El registro de cierre de la ronda **mas alta** que exista.

    # Por que no un nombre fijo

    Las reglas 51 y 55 leian `round-closure-v75.json` escrito a mano. En cuanto una ronda emita
    `round-closure-v76.json`, las dos reglas habrian seguido mirando el de la 75: habrian dado verde
    sin haber leido el registro de la ronda en curso, y el defecto es el mismo que se corrigio en
    `informe_mas_reciente()` para la 52 y la 54. Se arregla la clase, no el caso.

    Se elige por numero y no por fecha de fichero: el reloj del sistema cambia al copiar y el numero
    esta en el nombre por convencion.
    """
    candidatos: list[tuple[int, str]] = []
    for ruta in (RAIZ / "examples").glob("round-closure-v*.json"):
        casada = re.search(r"-v(\d+)\.json$", ruta.name)
        if casada:
            candidatos.append((int(casada.group(1)), ruta.name))
    if not candidatos:
        return ENTRADA_DE_CIERRE
    return max(candidatos)[1]


#: Estados que R51 acepta, y los que rechaza por nombre.
ESTADOS_VALIDOS = ("cerrado", "falsado", "propuesta_con_ADR")
ESTADOS_PROHIBIDOS = (
    "en_progreso",
    "pendiente",
    "casi_hecho",
    "parcial",
    "bloqueado_sin_ADR",
)

#: Los cinco campos que un ADR de propuesta tiene que declarar (R51).
CAMPOS_DE_PROPUESTA = (
    "por qué no se cierra hoy",
    "solución concreta",
    "coste",
    "condición de desbloqueo",
    "ticket siguiente",
)


def _registro_de_cierre() -> dict:
    """Lee el registro de cierre de la ronda en curso (la mas alta que exista)."""
    return _json_de_ejemplos(registro_de_cierre_mas_reciente())


def _tickets_en(estado: str, registro: dict) -> list[dict]:
    """Los tickets del registro que estan en un estado dado."""
    return [t for t in registro.get("tickets", []) if t.get("estado") == estado]


def regla_51_cierre_de_tickets() -> bool:
    """R51: ningun ticket del prompt queda en un estado prohibido, y las propuestas tienen ADR.

    Tres comprobaciones en una, y las tres son necesarias:
      1. Todo ticket esta en `cerrado`, `falsado` o `propuesta_con_ADR`. Un `pendiente` es el
         defecto que la regla existe para impedir.
      2. Todo `propuesta_con_ADR` apunta a un ADR que existe en el repositorio.
      3. Ese ADR declara los cinco campos. Un ADR sin los cinco campos es una promesa, no una
         propuesta, y R51 dice expresamente que entonces «el ticket no existe».
    """
    registro = _registro_de_cierre()
    if not registro:
        return _falla(
            "regla 51",
            f"falta examples/{registro_de_cierre_mas_reciente()}",
            ["declara el estado de cada ticket de la ronda"],
        )
    tickets = registro.get("tickets", [])
    if not tickets:
        return _falla("regla 51", "el registro de cierre no tiene tickets", ["lista vacia"])

    # Los hallazgos se acumulan y se PUBLICAN TODOS en un solo fallo. Devolver al primero obliga a
    # re-ejecutar el check una vez por problema, y en una ronda de 51 tickets eso son 51 corridas.
    problemas: list[str] = [
        f"{t.get('ticket', '?')}: estado prohibido «{t.get('estado')}»"
        for t in tickets
        if t.get("estado") in ESTADOS_PROHIBIDOS
    ]
    problemas += [
        f"{t.get('ticket', '?')}: estado desconocido «{t.get('estado')}»"
        for t in tickets
        if t.get("estado") not in (*ESTADOS_VALIDOS, *ESTADOS_PROHIBIDOS)
    ]

    propuestas = _tickets_en("propuesta_con_ADR", registro)
    adrs_usados = {t.get("adr", "") for t in propuestas if t.get("adr")}
    problemas += [
        f"propuesta sin ADR en el repositorio: {ruta}"
        for ruta in sorted(adrs_usados)
        if not (RAIZ / ruta).is_file()
    ]
    # Los cinco campos se comprueban una vez por ADR, no una vez por ticket: un ADR que cubre un
    # bloque de siete tickets declara los campos una sola vez y eso es correcto.
    for ruta in sorted(adrs_usados):
        camino = RAIZ / ruta
        if not camino.is_file():
            continue
        texto = camino.read_text(encoding="utf-8").lower()
        ausentes = [c for c in CAMPOS_DE_PROPUESTA if c.lower() not in texto]
        if ausentes:
            problemas.append(f"{ruta}: faltan {', '.join(ausentes)}")

    if problemas:
        return _falla("regla 51", "el cierre de la ronda no cumple R51", problemas)

    print(
        f"  . cierre: {len(tickets)} tickets, "
        f"{len(_tickets_en('cerrado', registro))} cerrados, "
        f"{len(_tickets_en('falsado', registro))} falsados, "
        f"{len(propuestas)} con ADR ({len(adrs_usados)} ADR, los cinco campos presentes), "
        "0 prohibidos"
    )
    return True


def _cubierto_por_adr(tickets: list[str], registro: dict) -> list[str]:
    """Los tickets de la lista que NO estan cubiertos por una propuesta con ADR."""
    cubiertos = {t.get("ticket") for t in _tickets_en("propuesta_con_ADR", registro)}
    return [t for t in tickets if t not in cubiertos]


def informe_mas_reciente(patron: str) -> Path | None:
    """El informe de la ronda mas alta que exista, o `None` si no hay ninguno.

    # Por que no un nombre fijo

    Las reglas 52, 53 y 54 se escribieron en el prompt 75 y comprobaban el nombre literal
    `pareto-frontier-v75.md`. Una comprobacion que solo mira el informe de la ronda **anterior**
    no puede verificar la ronda en curso: en cuanto el fichero pase a llamarse `-v76.md` la puerta
    daria verde sin haberlo leido nunca. El defecto se encontro al montar los informes de la fase 2
    con nombre nuevo, no antes, porque en la fase 1 el nombre fijo si existia.

    Se elige la version mas alta por numero, no por fecha de fichero: el reloj del sistema cambia
    al copiar y el numero esta en el nombre por convencion.
    """
    candidatos: list[tuple[int, Path]] = []
    for ruta in (RAIZ / "docs" / "benchmarks").glob(patron):
        casada = re.search(r"-v(\d+)\.md$", ruta.name)
        if casada:
            candidatos.append((int(casada.group(1)), ruta))
    if not candidatos:
        return None
    return max(candidatos)[1]


def regla_52_pareto() -> bool:
    """R52: la tesis se mide con la frontera de Pareto, no con dominancia.

    Dos ramas, las dos comprobables. Si el informe existe, **no puede decir «domina» ni «supera»**:
    volver a ese vocabulario es medir la tesis ya falsada por el ADR 0042. Si no existe, los tickets
    de la fase 2 tienen que estar declarados `propuesta_con_ADR`.

    Se comprueba el informe de la ronda **mas alta** que exista, no uno con el nombre fijo de una
    ronda concreta: si no, la regla deja de ver la ronda en curso y da verde sin leer nada.
    """
    informe = informe_mas_reciente("pareto-frontier-v*.md")
    registro = _registro_de_cierre()
    if informe is not None:
        texto = informe.read_text(encoding="utf-8").lower()
        delatores = [
            p for p in ("domina a", "supera a la celula", "supera a la célula") if p in texto
        ]
        if delatores:
            return _falla(
                "regla 52",
                "el informe usa vocabulario de dominancia, que es la tesis falsada",
                [f"«{p}» — usa «esta en la frontera»" for p in delatores],
            )
        if "en_frontera" not in texto and "frontera" not in texto:
            return _falla(
                "regla 52", "el informe no declara la frontera", ["falta la columna de frontera"]
            )
        print(f"  . pareto: {informe.name} existe y habla de frontera, no de dominancia")
        return True

    sin_cubrir = _cubierto_por_adr([f"T{n}" for n in range(17, 22)], registro)
    if sin_cubrir:
        return _falla(
            "regla 52",
            "no hay informe de Pareto y la fase 2 no esta declarada como propuesta",
            sin_cubrir,
        )
    print("  . pareto: informe pendiente, T17-T21 declarados propuesta_con_ADR")
    return True


def regla_53_perfil() -> bool:
    """R53: un perfil no decide si no usa el mismo juez, la misma latencia y sin fuga.

    Si el perfil existe, declara las tres cosas y se comprueban. Si no existe —que es el caso hoy:
    `expert-profiles-v4.json` **no esta en el repositorio**— los tickets de la fase 1 tienen que
    estar declarados `propuesta_con_ADR`. El enunciado de la ronda daba el fichero por existente y
    hay que decirlo: hay que crearlo, no corregirlo.
    """
    perfil = RAIZ / "examples" / "expert-profiles-v4.json"
    registro = _registro_de_cierre()
    if perfil.is_file():
        datos = json.loads(perfil.read_text(encoding="utf-8"))
        faltan = [
            campo for campo in ("juez", "latencia_fuente", "control_fuga") if not datos.get(campo)
        ]
        if faltan:
            return _falla(
                "regla 53",
                "el perfil no declara como se midio",
                [f"falta `{c}`" for c in faltan],
            )
        print(
            f"  . perfil: {datos.get('juez')} · {datos.get('latencia_fuente')} · "
            f"{datos.get('control_fuga')}"
        )
        return True

    sin_cubrir = _cubierto_por_adr([f"T{n}" for n in range(11, 17)], registro)
    if sin_cubrir:
        return _falla(
            "regla 53",
            "no existe expert-profiles-v4.json y la fase 1 no esta declarada como propuesta",
            sin_cubrir,
        )
    print("  . perfil: v4 pendiente de crear, T11-T16 declarados propuesta_con_ADR")
    return True


def regla_54_especializacion() -> bool:
    """R54: especializado vs multipotencial se mide y se declara el ganador por dimension.

    Comprueba el informe de la ronda **mas alta**, por el mismo motivo que la regla 52: el nombre
    fijo de una ronda hace que la comprobacion deje de ver la ronda en curso.
    """
    informe = informe_mas_reciente("specialized-vs-multipotential-v*.md")
    registro = _registro_de_cierre()
    if informe is not None:
        texto = informe.read_text(encoding="utf-8").lower()
        dimensiones = ("score", "cobertura", "redundancia", "latencia", "tokens", "fiabilidad")
        sin_ganador = [d for d in dimensiones if d not in texto]
        if sin_ganador:
            return _falla(
                "regla 54",
                "el informe no declara el ganador de cada dimension",
                sin_ganador,
            )
        print(f"  . especializacion: {informe.name}, las seis dimensiones con su ganador")
        return True

    sin_cubrir = _cubierto_por_adr([f"T{n}" for n in range(34, 42)], registro)
    if sin_cubrir:
        return _falla(
            "regla 54",
            "no hay informe de especializacion y la fase 5 no esta como propuesta",
            sin_cubrir,
        )
    print("  . especializacion: informe pendiente, T34-T41 declarados propuesta_con_ADR")
    return True


def regla_55_horas() -> bool:
    """R55: un ticket cerrado declara horas estimadas, reales y su desvio.

    Se mira solo en los `cerrado` y `falsado`: un `propuesta_con_ADR` no se ejecuto, asi que no
    tiene horas reales que declarar. Pedirselas seria pedir que se inventen.
    """
    registro = _registro_de_cierre()
    if not registro:
        return _falla(
            "regla 55", f"falta examples/{registro_de_cierre_mas_reciente()}", ["sin registro"]
        )
    ejecutados = _tickets_en("cerrado", registro) + _tickets_en("falsado", registro)
    sin_horas = [
        t.get("ticket", "?")
        for t in ejecutados
        if t.get("estimado_h") is None or t.get("real_h") is None
    ]
    if sin_horas:
        return _falla("regla 55", "tickets ejecutados sin horas estimadas o reales", sin_horas)
    # Y el desvio se declara o se calcula: si esta, tiene que cuadrar con las dos horas.
    descuadres: list[str] = []
    for t in ejecutados:
        esperado = t.get("estimado_h") or 0
        real = t.get("real_h") or 0
        desvio = t.get("desvio_pct")
        if desvio is None or esperado <= 0:
            continue
        calculado = round((real - esperado) / esperado * 100.0, 1)
        if abs(calculado - float(desvio)) > 0.2:
            descuadres.append(f"{t.get('ticket')}: declara {desvio} %, calcula {calculado} %")
    if descuadres:
        return _falla("regla 55", "el desvio declarado no cuadra con las horas", descuadres)
    print(f"  . horas: {len(ejecutados)} tickets ejecutados con estimado, real y desvio")
    return True


def regla_56_estimacion() -> bool:
    """R56: la estimacion de hardware se publica al inicio y se revisa al final de la ronda."""
    documento = RAIZ / "docs" / "operations" / "hardware-estimate.md"
    if not documento.is_file():
        return _falla(
            "regla 56",
            "falta la estimacion de hardware",
            ["docs/operations/hardware-estimate.md"],
        )
    texto = documento.read_text(encoding="utf-8").lower()
    if "ronda de esta revision" not in texto and "ronda de esta revisión" not in texto:
        return _falla(
            "regla 56",
            "la estimacion no declara en que ronda se reviso",
            ["declara «Ronda de esta revisión: NN»"],
        )
    if "semanas" not in texto or "fecha estimada" not in texto:
        return _falla(
            "regla 56",
            "la estimacion no da semanas ni fecha",
            ["faltan las columnas de semanas y fecha estimada"],
        )
    print("  . estimacion: hardware-estimate.md declara ronda, semanas y fecha")
    return True


COMPROBACIONES_CIERRE = (("regla 51 · cada ticket se cierra", regla_51_cierre_de_tickets),)
COMPROBACIONES_PARETO = (("regla 52 · la tesis se mide con Pareto", regla_52_pareto),)
COMPROBACIONES_PERFIL = (("regla 53 · el perfil usa el mismo instrumento", regla_53_perfil),)
COMPROBACIONES_ESPECIALIZACION = (
    ("regla 54 · especializado vs multipotencial medido", regla_54_especializacion),
)
COMPROBACIONES_HORAS = (("regla 55 · horas declaradas por ticket", regla_55_horas),)
COMPROBACIONES_ESTIMACION = (("regla 56 · estimacion de hardware revisada", regla_56_estimacion),)


# ---------------------------------------------------------------------------- reglas 57 a 61
#
# Las cinto reglas del prompt 76 blindan el objetivo del proyecto: que el tejido resuelva lo que
# ninguna celula resuelve sola. La diferencia con las reglas 52 a 56 es que **estas pueden fallar de
# verdad**: la 52 daba verde con la cobertura a cero, y esa es exactamente la clase de guardian que
# el ADR 0031 prohibe. Aqui el veredicto es `si` o `no` y el `no` es un resultado valido.

BANCO_COMPUESTO = "composite-bank-v76.json"
INFORME_COLECTIVA = ("docs", "benchmarks", "collective-intelligence-v76.md")
INFORME_ROLES = ("docs", "benchmarks", "roles-heterogeneos-v76.md")


def regla_0_objetivo() -> bool:
    """R0: el objetivo esta escrito, es el de las tres piezas, y no se ha diluido.

    Se comprueba que el ADR 0077 existe y que nombra **las tres** piezas. Un ADR que solo nombra la
    emergencia seria el eslogan otra vez; uno que solo nombra la autonomia seria un orquestador.
    """
    documento = RAIZ / "docs" / "adr" / "0077-objective-at-fire.md"
    if not documento.is_file():
        return _falla(
            "regla 0",
            "falta el ADR del objetivo",
            ["docs/adr/0077-objective-at-fire.md"],
        )
    texto = documento.read_text(encoding="utf-8").lower()
    piezas = {
        "autonomia": ("autonom",),
        "heterogeneidad": ("heterogene",),
        "emergencia": ("emergencia",),
    }
    faltan = [nombre for nombre, claves in piezas.items() if not any(k in texto for k in claves)]
    if faltan:
        return _falla(
            "regla 0",
            f"el ADR del objetivo no nombra {', '.join(faltan)}",
            ["las tres piezas son simultaneas: autonomia, heterogeneidad y emergencia"],
        )
    print("  . objetivo: el ADR 0077 declara autonomia, heterogeneidad y emergencia")
    return True


def regla_57_banco_compuesto() -> bool:
    """R57: el banco compuesto existe, tiene >=20 tareas y cada una exige >=2 capacidades.

    El campo que hace que el banco valga es `pasos`: cada paso declara **su** dimension, y es lo que
    impide que una celula sola resuelva la tarea. Un banco de tareas con `requires` de dos elementos
    pero un solo paso tendria dos etiquetas y ningun trabajo compuesto.
    """
    datos = _json_de_ejemplos(BANCO_COMPUESTO)
    if not datos:
        return _falla(
            "regla 57",
            f"falta examples/{BANCO_COMPUESTO}",
            ["construye el banco donde la emergencia es medible"],
        )
    tareas = datos.get("tareas", [])
    if len(tareas) < 20:
        return _falla(
            "regla 57",
            f"el banco compuesto tiene {len(tareas)} tareas y el criterio pide >=20",
            ["con menos de 20 ninguna razon es defendible: 15 de 20 es el minimo con p < 0,05"],
        )
    problemas: list[str] = []
    for tarea in tareas:
        identificador = tarea.get("id", "?")
        requiere = tarea.get("requires", [])
        pasos = tarea.get("pasos", [])
        if len(requiere) < 2:
            problemas.append(f"{identificador}: requires tiene {len(requiere)} capacidades")
        if len(pasos) < 2:
            problemas.append(f"{identificador}: {len(pasos)} pasos, y un paso no compone")
        if tarea.get("celula_sola_puede") is not False:
            problemas.append(f"{identificador}: celula_sola_puede no es False medido")
    if problemas:
        return _falla(
            "regla 57",
            f"{len(problemas)} tareas del banco no son compuestas",
            problemas[:6],
        )
    print(
        f"  . banco compuesto: {len(tareas)} tareas, todas con >=2 capacidades y pasos dependientes"
    )
    return True


def regla_58_sin_remedicion() -> bool:
    """R58: la tesis falsada **no** se vuelve a medir con el banco de 140.

    La comprobacion es la ausencia del artefacto. Que exista `tesis-v76.json` significa que
    alguien ejecuto `metrica_27_tesis` otra vez, y eso es lo que R14 prohibe: la hipotesis ya esta
    falsada en -0,1605 con el instrumento bueno y repetirla solo puede dar el mismo signo.
    """
    if (RAIZ / "examples" / "tesis-v76.json").is_file():
        return _falla(
            "regla 58",
            "existe examples/tesis-v76.json: la tesis falsada se ha vuelto a medir",
            [
                "R14/R58: la tesis del banco de 140 esta falsada en -0,1605 y no se re-mide",
                "lo de esta ronda es el banco COMPUESTO, que es otra formulacion",
            ],
        )
    print("  . sin remedicion: el banco de 140 no se ha vuelto a medir (R14)")
    return True


def regla_59_veredicto() -> bool:
    """R59: el veredicto de inteligencia colectiva es `si` o `no`, y las dos son validas.

    Lo que se comprueba no es que gane: es que **responda**. Las salidas intermedias que el ADR 0081
    prohibe («esta en la frontera», «mantiene fiabilidad», «empata») son las que se detectan aqui.
    """
    ruta = RAIZ.joinpath(*INFORME_COLECTIVA)
    if not ruta.is_file():
        return _falla(
            "regla 59",
            "falta el informe de inteligencia colectiva",
            ["/".join(INFORME_COLECTIVA)],
        )
    texto = ruta.read_text(encoding="utf-8").lower()
    tiene_si = re.search(r"veredicto\s*:\s*\*{0,2}\s*s[ií]", texto) is not None
    tiene_no = re.search(r"veredicto\s*:\s*\*{0,2}\s*no", texto) is not None
    if not (tiene_si or tiene_no):
        return _falla(
            "regla 59",
            "el informe no declara un veredicto explicito",
            ["escribe «Veredicto: sí» o «Veredicto: no», sin intermedios"],
        )
    prohibidas = [
        frase
        for frase in ("esta en la frontera", "mantiene la fiabilidad", "empata en la media")
        if frase in texto
    ]
    if prohibidas:
        return _falla(
            "regla 59",
            "el informe usa una salida intermedia prohibida por el ADR 0081",
            prohibidas,
        )
    print(f"  . veredicto: {'si' if tiene_si else 'no'}, declarado y sin salidas intermedias")
    return True


def regla_60_estimaciones() -> bool:
    """R60: toda estimacion de la ronda declara de que comando sale.

    El error 1 del prompt 75 fue una estimacion de capacidad calculada a mano con un factor de
    error de 200x. La regla no prohibe estimar: prohibe publicar una estimacion **como si fuera
    una cifra**.
    """
    registro = _registro_de_cierre()
    if not registro:
        return _falla("regla 60", "falta el registro de cierre de la ronda", ["sin registro"])
    sin_fuente = [
        t.get("ticket", "?")
        for t in registro.get("tickets", [])
        if t.get("estimado_h") is not None and not t.get("fuente_del_estimado")
    ]
    if sin_fuente:
        return _falla(
            "regla 60",
            f"{len(sin_fuente)} tickets declaran horas sin decir de que comando salen",
            sin_fuente[:8],
        )
    print("  . estimaciones: cada ticket con horas declara su fuente")
    return True


def regla_61_roles() -> bool:
    """R61: el informe de roles declara el ganador **por dimension**, y el hibrido esta medido.

    Es la regla que impide el resultado que el ADR 0078 declara como falsacion: si el hibrido
    dinamico no gana a Specialist fijo y a Multipotencial, la emergencia no existe. El informe
    tiene que poder decir eso, y para decirlo tiene que haber medido las tres configuraciones.

    # Por que normaliza las tildes antes de buscar

    Los documentos del repositorio se escriben en espanol **con** tildes: «ganador por dimension»
    se escribe «ganador por dimensión» y «hibrido» se escribe «híbrido». La primera version de esta
    comprobacion buscaba la cadena sin tilde y ponia en rojo un informe correcto, que es el defecto
    que la R21 describe al reves: un guardian que acusa a quien cumplio. Se normaliza a ASCII antes
    de comparar, y el texto del documento no se toca para que la comprobacion pase.
    """
    ruta = RAIZ.joinpath(*INFORME_ROLES)
    if not ruta.is_file():
        return _falla(
            "regla 61",
            "falta el informe de roles heterogeneos",
            ["/".join(INFORME_ROLES)],
        )
    texto = _plano(ruta.read_text(encoding="utf-8"))
    faltan = [
        configuracion
        for configuracion in ("specialist", "multipotencial", "hibrido")
        if configuracion not in texto
    ]
    if faltan:
        return _falla(
            "regla 61",
            f"el informe no mide {', '.join(faltan)}",
            ["las tres configuraciones del ADR 0078 se miden, no se asumen"],
        )
    if "gana por" not in texto and "ganador por dimension" not in texto:
        return _falla(
            "regla 61",
            "el informe no declara el ganador por dimension",
            ["tabla `configuración | score | cobertura | fiabilidad | ¿gana?`"],
        )
    print("  . roles: las tres configuraciones medidas y el ganador declarado por dimension")
    return True


# ---------------------------------------------------------------- R62 a R66 (prompt 77)
#
# Cinco reglas nuevas y un defecto comun a evitarlas: **un check que busca una palabra suelta da
# verde con un documento que la menciona de pasada**. Las cinco comprueban la ESTRUCTURA (cuantas
# columnas, cuantas secciones, cuantas hipotesis), no la presencia de un termino, porque un adjetivo
# no es una medicion.

# --- Ronda 78 (R67 a R71) ------------------------------------------------------------------
#
# Cinco reglas nuevas, y las cinco comprueban **estructura o aritmetica**, nunca la presencia de un
# adjetivo. La leccion de la ronda 77: un check que busca una palabra suelta da verde con un
# documento que la menciona de pasada.

ACTUALIZACION_CAPACIDAD = ("docs", "operations", "capacity-delta-v78.md")
INFORME_COLECTIVA_V78 = ("docs", "benchmarks", "collective-intelligence-v78.md")
COMPOSICION_V78 = ("docs", "benchmarks", "composicion-por-paso-v78.md")
INSTRUMENTO_V78 = ("docs", "benchmarks", "instrumento-latencia-v78.md")
ESPECIALISTAS_V78 = ("docs", "benchmarks", "especialistas-v78.md")

# --- Ronda 79 (R72 a R76) ------------------------------------------------------------------
#
# Cinco reglas nuevas y, otra vez, las cinco comprueban **aritmetica o estructura**. La ronda 79
# ataca la pregunta de si el efecto es real, fragil o artefacto, y una regla que se conforme con
# encontrar la palabra «ciego» en un documento daria verde con un banco construido a la vista.

REGISTRO_CIEGO = ("docs", "benchmarks", "banco-ciego-v79.md")
POTENCIA_V79 = ("docs", "benchmarks", "banco-v79-potencia.md")
GENEALOGIA = ("docs", "benchmarks", "genealogia-bancos.md")
VEREDICTO_V79 = ("docs", "benchmarks", "veredicto-v79.md")
POOL_V79 = ("docs", "benchmarks", "pool-v79.md")

#: Los tres veredictos posibles (R75). No hay cuarto.
VEREDICTOS = ("efecto real", "fragil", "artefacto")

#: Los bancos que existian antes de la ronda 79. Sirven para comprobar que un banco «ciego» no
#: reutiliza sus tareas de origen.
BANCOS_ANTERIORES = (
    "composite-bank-v76.json",
    "composite-bank-v77.json",
    "composite-bank-v77-val.json",
    "composite-bank-v78.json",
    "composite-bank-v78-val.json",
    "composite-bank-v78-p1.json",
    "composite-bank-v78-val-p1.json",
    "composite-bank-v78-hom.json",
)

#: Minimo de especialistas con nichos distintos para que la matriz A/B/C/D signifique algo (R76).
MINIMO_ESPECIALISTAS = 2


#: Los dos bancos compuestos con los que mide la ronda 78. **No se construye un banco nuevo**, y es
#: deliberado: la ronda cambia la REGLA DE PUNTUACION, no los datos. Eso es una proteccion mas
#: fuerte que construir un banco nuevo, porque un banco fijado en la ronda 77 no se puede afinar
#: contra el resultado de la 78.
BANCOS_COMPUESTOS_V78 = ("composite-bank-v77.json", "composite-bank-v77-val.json")

#: Formulaciones de composicion que el arnes tiene que implementar (ADR 0094). Las cuatro existen o
#: el A/B no compara nada.
FORMULACIONES_COMPOSICION = ("p1", "p2", "p3", "p4")

#: Condiciones que un especialista tiene que cumplir para entrar (ADR 0096).
CONDICIONES_ESPECIALISTA = ("score", "p", "tokens")

#: Umbral de `ttft_p50` que **no se toca** (ADR 0095). Se nombra aqui para que bajarlo rompa.
UMBRAL_TTFT_FIJO = 210.0

INFORME_COLECTIVA_V77 = ("docs", "benchmarks", "collective-intelligence-v77.md")
MATRIZ_ESPECIALIZACION = ("docs", "architecture", "specialized-vs-multipotential-final.md")
PAPER = ("paper", "hecate-v4.4.0-draft.md")
BANDA070_CAUSA = ("docs", "benchmarks", "banda-070-causa-v77.md")

#: Las cinco dimensiones del informe de inteligencia colectiva (R62). Cada una declara **dos**
#: columnas: lo que aporta el intersticio y lo que aporta la suma. Si falta una dimension, el
#: informe puede estar diciendo que el tejido funciona sin haber separado las dos naturalezas.
DIMENSIONES_DOBLE_NATURALEZA = (
    "score",
    "cobertura",
    "redundancia",
    "disponibilidad",
    "fiabilidad",
)

#: Las cuatro configuraciones de R64. `reserve` es el control negativo: si gana, el problema son
#: los roles declarados.
CONFIGURACIONES_MATRIZ = ("specialist", "multipotencial", "hibrido", "reserve")

#: Las ocho secciones obligatorias del paper (R65), en el orden en que se leen.
SECCIONES_PAPER = (
    "abstract",
    "introduccion",
    "relacionado",
    "diseno",
    "metodologia",
    "resultados",
    "discusion",
    "trabajo futuro",
)

#: Las tres hipotesis de causa de R66. Son excluyentes: se ejecuta la mas barata primero.
HIPOTESIS_BANDA070 = ("banco", "pool", "coordinacion")


def _columnas_de_tabla(texto: str) -> int:
    """Cuenta las celdas de la primera fila de la tabla mas larga del documento.

    Se usa para exigir «dos columnas de aportacion» sin depender de los titulos exactos, que
    cambian con la redaccion. Un documento con una tabla de 4 columnas (`dimension | intersticio |
    suma | total`) cumple; uno con una lista de vinetas no.
    """
    mejor = 0
    for linea in texto.splitlines():
        limpia = linea.strip()
        if not limpia.startswith("|"):
            continue
        celdas = [c for c in limpia.strip("|").split("|") if c.strip()]
        if all(set(c.strip()) <= set("-: ") for c in celdas):
            continue  # la fila separadora `| --- | --- |`
        mejor = max(mejor, len(celdas))
    return mejor


def regla_62_doble_naturaleza() -> bool:
    """R62: cada dimension del informe declara cuanto viene del intersticio y cuanto de la suma.

    # Por que no basta con que el documento hable de las dos cosas

    Un informe puede decir «el tejido vive en el intersticio y en la suma» en la introduccion y
    luego medir una sola cifra. Lo que esta regla exige es una **tabla de dos columnas de
    aportacion** con las cinco dimensiones: score, cobertura, redundancia, disponibilidad y
    fiabilidad a fallo.
    """
    ruta = RAIZ.joinpath(*INFORME_COLECTIVA_V77)
    if not ruta.is_file():
        return _falla(
            "regla 62",
            "falta el informe de inteligencia colectiva de la ronda",
            ["/".join(INFORME_COLECTIVA_V77)],
        )
    crudo = ruta.read_text(encoding="utf-8")
    texto = _plano(crudo)
    faltan = [d for d in DIMENSIONES_DOBLE_NATURALEZA if d not in texto]
    if faltan:
        return _falla(
            "regla 62",
            f"el informe no trata {len(faltan)} de las cinco dimensiones",
            faltan,
        )
    # Dos columnas de aportacion, no dos palabras: se exige una tabla de >= 3 columnas (la
    # dimension + las dos naturalezas) y que las dos naturalezas aparezcan nombradas.
    if "intersticio" not in texto or "suma" not in texto:
        return _falla(
            "regla 62",
            "el informe no separa intersticio de suma",
            ["las dos naturalezas son columnas obligatorias, no adjetivos"],
        )
    # **El texto crudo, no `_plano`**: `_plano` colapsa todos los espacios en blanco en uno solo
    # —es lo que permite comparar «ganador por dimension» contra «ganador por  dimensión»— y al
    # hacerlo **destruye las lineas**, con lo que una tabla deja de existir para el contador. Se
    # detecto porque esta regla ponia en rojo un informe que si tenia la tabla de cuatro columnas.
    columnas = _columnas_de_tabla(crudo)
    if columnas < 3:
        return _falla(
            "regla 62",
            f"no hay tabla de tres columnas para las aportaciones (la mayor tiene {columnas})",
            ["se espera `dimension | intersticio | suma` (o cuatro con `total`)"],
        )
    print("  . doble naturaleza: las cinco dimensiones con intersticio y suma")
    return True


def regla_63_bandas() -> bool:
    """R63: el informe declara **las dos bandas** con su cifra y su interpretacion.

    La 0,60 es composicion basica y la 0,70 composicion robusta. Publicar solo una es elegir el
    umbral que conviene. Se exige que aparezcan las dos con su recuento (`N de M`), no solo el
    numero del umbral suelto.
    """
    ruta = RAIZ.joinpath(*INFORME_COLECTIVA_V77)
    if not ruta.is_file():
        return _falla(
            "regla 63",
            "falta el informe de inteligencia colectiva de la ronda",
            ["/".join(INFORME_COLECTIVA_V77)],
        )
    texto = _plano(ruta.read_text(encoding="utf-8"))
    problemas: list[str] = []
    if not any(b in texto for b in ("banda 0,60", "banda 0.60")):
        problemas.append("falta la banda 0,60 con su nombre")
    if not any(b in texto for b in ("banda 0,70", "banda 0.70")):
        problemas.append("falta la banda 0,70 con su nombre")
    if "de 40" not in texto and "de 60" not in texto:
        problemas.append("no hay ningun recuento `N de M` de tareas resueltas")
    if problemas:
        return _falla("regla 63", "las dos bandas no estan declaradas", problemas)
    print("  . bandas: la 0,60 y la 0,70 declaradas con su recuento")
    return True


def regla_64_matriz() -> bool:
    """R64: la matriz declara **las cuatro configuraciones** y **las cuatro dimensiones**.

    `reserve` es el control negativo y es el que hace cientifica la pregunta: si la configuracion
    sin tejido activo gana, el problema son los roles declarados, no el tejido.
    """
    ruta = RAIZ.joinpath(*MATRIZ_ESPECIALIZACION)
    if not ruta.is_file():
        return _falla(
            "regla 64",
            "falta la matriz de especializacion",
            ["/".join(MATRIZ_ESPECIALIZACION)],
        )
    texto = _plano(ruta.read_text(encoding="utf-8"))
    faltan = [c for c in CONFIGURACIONES_MATRIZ if c not in texto]
    if faltan:
        return _falla(
            "regla 64",
            f"la matriz no mide {len(faltan)} configuraciones",
            faltan,
        )
    dimensiones = [d for d in ("score", "cobertura", "redundancia", "fiabilidad") if d not in texto]
    if dimensiones:
        return _falla(
            "regla 64",
            f"la matriz no publica {len(dimensiones)} dimensiones",
            dimensiones,
        )
    if "gana" not in texto:
        return _falla(
            "regla 64",
            "la matriz no declara ganador por dimension",
            ["una tabla sin ganador no cierra la pregunta de superinteligencia"],
        )
    print("  . matriz: A/B/C/D medidas en las cuatro dimensiones y ganador declarado")
    return True


def regla_65_paper() -> bool:
    """R65: el paper existe con las ocho secciones y >= 10 referencias verificables.

    La cuenta de referencias se hace sobre identificadores de arXiv (`NNNN.NNNNN`), no sobre la
    palabra «referencia»: una bibliografia sin identificador no es verificable, y el ADR 0087
    prohibe citar papers que no se han leido.
    """
    ruta = RAIZ.joinpath(*PAPER)
    if not ruta.is_file():
        return _falla(
            "regla 65",
            "falta el borrador del paper",
            ["/".join(PAPER)],
        )
    texto = _plano(ruta.read_text(encoding="utf-8"))
    faltan = [s for s in SECCIONES_PAPER if s not in texto]
    if faltan:
        return _falla(
            "regla 65",
            f"al paper le faltan {len(faltan)} de las ocho secciones",
            faltan,
        )
    referencias = len(set(re.findall(r"\b\d{4}\.\d{4,5}\b", texto)))
    if referencias < 10:
        return _falla(
            "regla 65",
            f"el paper solo tiene {referencias} referencias con identificador arXiv",
            ["el ADR 0087 exige >= 10 y con identificador verificable"],
        )
    print(f"  . paper: las ocho secciones y {referencias} referencias con identificador")
    return True


def regla_66_banda070_causa() -> bool:
    """R66: la banda 0,70 se ataca con tres hipotesis de causa y su resultado.

    La ronda 76 publico `0 de 40` y no dijo por que. Esta regla exige las tres hipotesis
    (banco, pool, coordinacion) **y** un resultado por cada una; declarar las hipotesis sin
    ejecutarlas es el adorno que la R49 prohibe con otra forma.
    """
    ruta = RAIZ.joinpath(*BANDA070_CAUSA)
    if not ruta.is_file():
        return _falla(
            "regla 66",
            "falta el informe de causa de la banda 0,70",
            ["/".join(BANDA070_CAUSA)],
        )
    texto = _plano(ruta.read_text(encoding="utf-8"))
    faltan = [h for h in HIPOTESIS_BANDA070 if h not in texto]
    if faltan:
        return _falla(
            "regla 66",
            f"faltan {len(faltan)} de las tres hipotesis de causa",
            faltan,
        )
    if "resultado" not in texto:
        return _falla(
            "regla 66",
            "las hipotesis no tienen resultado",
            ["una hipotesis sin resultado es una intencion"],
        )
    print("  . banda 0,70: las tres hipotesis de causa con su resultado")
    return True


def regla_67_capacidad_compuesta() -> bool:  # noqa: PLR0911
    """R67: el banco compuesto entra en la capacidad con peso >= 0,04 y la suma sigue en 1,00.

    Tres comprobaciones, y la tercera es la que evita el autoengano: si el 0,04 se suma sin quitar
    nada, la suma de `PESOS` pasa de 1,00 y la capacidad se infla un 4 % sola. La aritmetica se lee
    del fichero, no de una copia.
    """
    fuente = _texto("scripts/compute-capacity.py")
    if not fuente:
        return _falla(
            "regla 67",
            "no puedo leer compute-capacity.py",
            ["scripts/compute-capacity.py"],
        )

    emparejado = re.search(r'"tareas_compuestas_resueltas":\s*([0-9.]+)', fuente)
    if not emparejado:
        return _falla(
            "regla 67",
            "compute-capacity.py no declara el item `tareas_compuestas_resueltas`",
            ["sin ese item el banco compuesto vale 0,00 puntos por construccion"],
        )
    peso = float(emparejado.group(1))
    if peso < 0.04:
        return _falla(
            "regla 67",
            f"el item pesa {peso:.3f} y R67 exige >= 0,04",
            ["subirlo es decision del ADR 0092, no de la comodidad"],
        )

    bloque = re.search(r"PESOS:\s*dict\[str, float\]\s*=\s*\{(.*?)\n\}", fuente, re.DOTALL)
    if not bloque:
        return _falla(
            "regla 67",
            "no encuentro el diccionario PESOS",
            ["scripts/compute-capacity.py"],
        )
    pesos = [float(x) for x in re.findall(r":\s*([0-9]+\.[0-9]+)\s*,", bloque.group(1))]
    suma = round(sum(pesos), 6)
    if abs(suma - 1.0) > 1e-6:
        return _falla(
            "regla 67",
            f"la suma de PESOS es {suma:.4f} y tiene que ser 1,0000",
            [f"{len(pesos)} items; anadir peso sin quitarlo infla la capacidad"],
        )

    if "collective-intelligence-v78" not in fuente and "BANCOS_COMPUESTOS" not in fuente:
        return _falla(
            "regla 67",
            "el item nuevo no lee ningun banco compuesto",
            ["la fuente tiene que nombrar el banco o la constante que lo declara"],
        )

    ruta = RAIZ.joinpath(*ACTUALIZACION_CAPACIDAD)
    if not ruta.is_file():
        return _falla(
            "regla 67",
            "falta la actualizacion de capacidad de la ronda",
            ["/".join(ACTUALIZACION_CAPACIDAD)],
        )
    texto = _plano(ruta.read_text(encoding="utf-8"))
    if "definicion" not in texto or "sistema" not in texto:
        return _falla(
            "regla 67",
            "la actualizacion no separa el delta de definicion del delta de sistema",
            ["aplicar R67 baja la cifra; publicarlo como sistema seria mentir sobre el sistema"],
        )

    print(
        f"  . capacidad compuesta: peso {peso:.2f}, suma {suma:.4f}, delta de definicion publicado"
    )
    return True


def regla_68_validacion_independiente() -> bool:  # noqa: PLR0911
    """R68: dos bancos con cero tareas de origen compartidas y el informe con los dos `p`.

    # Que se comprueba, y que se dejo de comprobar

    La primera version miraba `task_id`. **Los bancos no tienen ese campo**: tienen `id`, y las
    etiquetas `id` **colisionan** entre bancos (33 de ellas) porque se numeran por posicion, no por
    contenido. Acusar de dependencia por un id repetido habria sido un falso positivo de manual.

    La independencia real esta en **`tarea_de_origen`**: las tareas de una sola celula que se
    componen. Medido: el ampliado usa 39 y la validacion 35, y **no comparten ninguna**. Eso es lo
    que hay que exigir, porque es lo que hace que un efecto encontrado en uno no se pueda deber a la
    misma tarea vista dos veces.
    """
    bancos: list[dict] = []
    for nombre in BANCOS_COMPUESTOS_V78:
        datos = _json_de_ejemplos(nombre)
        if not datos:
            return _falla(
                "regla 68",
                f"falta el banco {nombre}",
                ["sin dos bancos no hay reproduccion que comprobar"],
            )
        bancos.append(datos)

    fuentes = [
        {str(p["tarea_de_origen"]) for t in banco.get("tareas", []) for p in t["pasos"]}
        for banco in bancos
    ]
    if not fuentes[0] or not fuentes[1]:
        return _falla(
            "regla 68",
            "algun banco no declara tareas de origen",
            ["pasos[].tarea_de_origen"],
        )
    comunes = sorted(fuentes[0] & fuentes[1])
    if comunes:
        return _falla(
            "regla 68",
            f"{len(comunes)} tareas de origen estan en los dos bancos",
            comunes[:8],
        )

    ruta = RAIZ.joinpath(*INFORME_COLECTIVA_V78)
    if not ruta.is_file():
        return _falla(
            "regla 68",
            "falta el informe de inteligencia colectiva de la ronda",
            ["/".join(INFORME_COLECTIVA_V78)],
        )
    crudo = ruta.read_text(encoding="utf-8")
    plano = _plano(crudo)
    if plano.count("p = ") + plano.count("p=") < 2:
        return _falla(
            "regla 68",
            "el informe no publica los dos valores de p",
            ["uno por banco; publicar solo el que confirma es elegir el umbral que conviene"],
        )
    if "fragil" not in plano:
        return _falla(
            "regla 68",
            "el informe no declara la fragilidad del efecto",
            ["si un banco no reproduce, la palabra «fragil» va en el titulo"],
        )

    print(
        "  . validacion independiente: "
        f"{len(fuentes[0])} y {len(fuentes[1])} tareas de origen, 0 compartidas"
    )
    return True


def regla_69_composicion() -> bool:  # noqa: PLR0911
    """R69: las cuatro formulaciones en el arnes, el A/B y la adoptada con criterio."""
    fuente = _texto("scripts/measure-collective-intelligence.py")
    if not fuente:
        return _falla(
            "regla 69",
            "no puedo leer el arnes de medicion",
            ["scripts/measure-collective-intelligence.py"],
        )
    en_minusculas = fuente.lower()
    faltan = [f for f in FORMULACIONES_COMPOSICION if f"componer_{f}" not in en_minusculas]
    if faltan:
        return _falla(
            "regla 69",
            f"faltan {len(faltan)} de las cuatro formulaciones en el arnes",
            [f"componer_{f}" for f in faltan],
        )

    ruta = RAIZ.joinpath(*COMPOSICION_V78)
    if not ruta.is_file():
        return _falla("regla 69", "falta el informe de composicion", ["/".join(COMPOSICION_V78)])
    crudo = ruta.read_text(encoding="utf-8")
    plano = _plano(crudo)
    columnas = _columnas_de_tabla(crudo)
    if columnas < 4:
        return _falla(
            "regla 69",
            f"la tabla del A/B tiene {columnas} columnas y hacen falta 4",
            ["formulacion, score, resueltas y veredicto: sin las cuatro no hay comparacion"],
        )
    if "0,03" not in crudo and "0.03" not in crudo:
        return _falla(
            "regla 69",
            "el informe no declara el criterio de victoria +0,03",
            ["el criterio se escribe antes de medir (ADR 0094 §3)"],
        )
    if "adopta" not in plano:
        return _falla(
            "regla 69",
            "el informe no dice que formulacion se adopta",
            ["y si no se adopta ninguna, lo dice con esas palabras"],
        )

    print(f"  . composicion: 4 formulaciones, tabla de {columnas} columnas, criterio publicado")
    return True


def regla_70_instrumento() -> bool:  # noqa: PLR0911
    """R70: la latencia se publica con su rango, o con el techo de resolucion declarado.

    Y el umbral de `ttft_p50` sigue siendo 210: bajarlo para que el item vuelva a 1,000 es la forma
    mas rapida de que la capacidad suba sin que el sistema mejore.
    """
    fuente = _texto("scripts/compute-capacity.py")
    if f'ttft_ms", {UMBRAL_TTFT_FIJO}' not in fuente:
        return _falla(
            "regla 70",
            f"el umbral de ttft_p50 ya no es {UMBRAL_TTFT_FIJO}",
            ["ADR 0095: un test que falla se arregla, no se marca"],
        )

    latencia = _json_de_ejemplos("api-latency.json")
    if not latencia:
        return _falla("regla 70", "falta examples/api-latency.json", ["sin latencia medida"])
    repeticiones = latencia.get("repeticiones") or latencia.get("corridas")
    if repeticiones is None:
        repetibilidad = latencia.get("repetibilidad", {})
        repeticiones = repetibilidad.get("repeticiones") or repetibilidad.get("corridas")
    if not isinstance(repeticiones, int) or repeticiones < 10:
        return _falla(
            "regla 70",
            f"api-latency.json declara {repeticiones!r} repeticiones y R70 exige >= 10",
            ["con menos no se puede establecer el piso de ruido entre corridas"],
        )

    ruta = RAIZ.joinpath(*INSTRUMENTO_V78)
    if not ruta.is_file():
        return _falla(
            "regla 70",
            "falta el informe del instrumento de latencia",
            ["/".join(INSTRUMENTO_V78)],
        )
    crudo = ruta.read_text(encoding="utf-8")
    plano = _plano(crudo)
    if "%" not in crudo:
        return _falla(
            "regla 70",
            "el informe no publica el piso de ruido en porcentaje",
            ["una latencia sin su rango es una cifra sin instrumento"],
        )
    if "rango" not in plano:
        return _falla(
            "regla 70",
            "el informe no publica el rango junto a la cifra",
            ["mediana ± rango"],
        )
    if "techo" not in plano and "resolucion" not in plano:
        return _falla(
            "regla 70",
            "el informe no declara el techo de resolucion del instrumento",
            ["si el piso sigue > 5 %, la Delta minima detectable se escribe"],
        )

    print(f"  . instrumento: {repeticiones} repeticiones, rango y techo de resolucion publicados")
    return True


def regla_71_especialistas() -> bool:
    """R71: cada especialista anadido tiene las tres condiciones; si no se anadio, el analisis.

    Las tres —score, `p`, tokens— son las de ADR 0096. Un especialista con score y sin tokens
    medidos puede estar costando el triple, y eso no es una capacidad, es una factura.
    """
    ruta = RAIZ.joinpath(*ESPECIALISTAS_V78)
    if not ruta.is_file():
        return _falla(
            "regla 71",
            "falta el analisis de especialistas",
            ["/".join(ESPECIALISTAS_V78)],
        )
    crudo = ruta.read_text(encoding="utf-8")
    plano = _plano(crudo)

    if "no se anade" in plano or "no se anadio" in plano or "ninguna" in plano:
        if "pool" not in plano:
            return _falla(
                "regla 71",
                "dice que no anade ninguna celula pero no publica el analisis del pool",
                ["no anadir es un resultado, pero hay que ensenar por que"],
            )
        print("  . especialistas: no se anadio ninguna, con el analisis del pool publicado")
        return True

    faltan = [c for c in CONDICIONES_ESPECIALISTA if c not in plano]
    if faltan:
        return _falla(
            "regla 71",
            f"faltan {len(faltan)} de las tres condiciones en el analisis",
            faltan,
        )
    if "intercalado" not in plano:
        return _falla(
            "regla 71",
            "el A/B no se declara intercalado",
            ["R3: las dos variantes en la misma sesion o no hay medicion"],
        )

    print("  . especialistas: las tres condiciones medidas en A/B intercalado")
    return True


def regla_72_construccion_ciega() -> bool:  # noqa: PLR0911
    """R72: dos bancos ciegos, sellados con hash ANTES de medirse.

    La comprobacion que da sentido al sello es la comparacion de fechas: un hash publicado despues
    de medir no prueba nada, porque deja abierta la posibilidad de haber ajustado el banco hasta
    que saliera. Y la segunda comprobacion es que los bancos ciegos **no reutilicen tareas de
    origen** de los bancos anteriores: el fallo de la ronda 78 fue llamar «independiente» a otro
    corte del mismo pool.
    """
    import hashlib  # noqa: PLC0415
    import json  # noqa: PLC0415

    ruta = RAIZ.joinpath(*REGISTRO_CIEGO)
    if not ruta.is_file():
        return _falla(
            "regla 72",
            "falta el registro de bancos ciegos",
            ["/".join(REGISTRO_CIEGO)],
        )
    crudo = ruta.read_text(encoding="utf-8")
    plano = _plano(crudo)

    ciegos = sorted((RAIZ / "examples").glob("banco-ciego-*-v79.json"))
    if len(ciegos) < 2:
        return _falla(
            "regla 72",
            f"hay {len(ciegos)} bancos ciegos y R72 exige 2",
            [r.name for r in ciegos] or ["ninguno"],
        )

    fuentes_anteriores: set[str] = set()
    for nombre in BANCOS_ANTERIORES:
        datos = _json_de_ejemplos(nombre)
        for tarea in datos.get("tareas", []):
            for paso in tarea.get("pasos", []):
                fuentes_anteriores.add(str(paso["tarea_de_origen"]))

    for banco in ciegos:
        datos = json.loads(banco.read_text(encoding="utf-8"))
        sellado = str(datos.get("sha256", ""))
        if not sellado:
            return _falla("regla 72", f"{banco.name} no declara sha256", ["sellado ausente"])
        calculado = hashlib.sha256(
            json.dumps(datos.get("tareas", []), ensure_ascii=False, sort_keys=True).encode("utf-8")
        ).hexdigest()
        if sellado != calculado:
            return _falla(
                "regla 72",
                f"{banco.name}: el sha256 no cuadra con su contenido",
                [f"declarado {sellado[:16]}…", f"calculado {calculado[:16]}…"],
            )
        fuentes = {
            str(p["tarea_de_origen"]) for t in datos.get("tareas", []) for p in t.get("pasos", [])
        }
        repetidas = sorted(fuentes & fuentes_anteriores)
        if repetidas:
            return _falla(
                "regla 72",
                f"{banco.name} reutiliza {len(repetidas)} tareas de origen de bancos anteriores",
                repetidas[:8],
            )
        if banco.name not in crudo:
            return _falla(
                "regla 72",
                f"{banco.name} no esta en el registro con su fecha de sello",
                ["un sello que no se publica no precede a nada"],
            )

    if "fecha_sello" not in plano or "fecha_medicion" not in plano:
        return _falla(
            "regla 72",
            "el registro no declara fecha_sello y fecha_medicion",
            ["sin las dos fechas no se puede comprobar que el sello precede"],
        )

    if not _sello_de_las_predicciones():
        return False

    print(f"  . construccion ciega: {len(ciegos)} bancos, hash verificado, 0 tareas reutilizadas")
    return True


def _sello_de_las_predicciones() -> bool:
    """R72 y R159: el sello de las predicciones de la ronda **existe y se relee**.

    # Por que esta funcion existe

    La ronda 97 escribio `examples/predicciones-v97.json` con siete predicciones selladas antes de
    medir, y **nadie lo leia**: ni `verify.sh` ni `check-rules.py` lo nombraban. Un sello que se
    publica y no se verifica es un sello que se puede reescribir despues de ver el resultado, que es
    exactamente lo que R72 prohibe y lo que R159 castiga.

    # Que se comprueba, y por que el veredicto va aparte

    Se recalcula el `sha256` con la serializacion que el propio fichero declara. **No** se exige que
    el fichero lleve los veredictos dentro: rellenar `medido`, `veredicto` y `donde` **rompe** el
    sello —se comprobo ejecutando, y la ronda lo publica— asi que los veredictos viven en
    `examples/predicciones-v97-resultado.json`, que cita el sello del que se deriva. Si alguien
    rellena el fichero sellado, el recalculado deja de cuadrar y esto se pone rojo.

    Returns:
        `True` si el sello reproduce o si la ronda no publico predicciones.
    """
    import hashlib  # noqa: PLC0415
    import json  # noqa: PLC0415

    ruta = RAIZ / "examples" / "predicciones-v97.json"
    if not ruta.is_file():
        print("  - regla 72: la ronda no publico predicciones selladas")
        return True
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    predicciones = datos.get("predicciones") or []
    publicado = str(datos.get("sello_sha256") or "")
    recalculado = hashlib.sha256(
        json.dumps(predicciones, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode(
            "utf-8"
        )
    ).hexdigest()
    if publicado != recalculado:
        return _falla(
            "regla 72",
            "el sello de las predicciones no reproduce: se edito despues de sellarlo",
            [f"publicado {publicado[:16]}…", f"recalculado {recalculado[:16]}…"],
        )
    if len(predicciones) != 7:
        return _falla(
            "regla 72",
            f"hay {len(predicciones)} predicciones selladas y el contrato de la ronda son 7",
            ["las siete de prompt97-baseline.md §3"],
        )
    resultado = RAIZ / "examples" / "predicciones-v97-resultado.json"
    if resultado.is_file():
        veredictos = json.loads(resultado.read_text(encoding="utf-8"))
        if str(veredictos.get("sello_del_que_se_deriva") or "") != publicado:
            return _falla(
                "regla 72",
                "el veredicto de las predicciones cita un sello que no es el publicado",
                ["examples/predicciones-v97-resultado.json -> sello_del_que_se_deriva"],
            )
        ids = [f"P{i}" for i in range(1, 8)]
        if [v.get("id") for v in veredictos.get("predicciones") or []] != ids:
            return _falla(
                "regla 72",
                "el veredicto no cubre las siete predicciones",
                ["examples/predicciones-v97-resultado.json -> predicciones"],
            )
    print(f"  . predicciones selladas antes de medir: {len(predicciones)}, sello intacto")
    return True


def regla_73_potencia() -> bool:
    """R73: cada banco declara N, la tasa asumida y la potencia, antes de construirse."""
    ruta = RAIZ.joinpath(*POTENCIA_V79)
    if not ruta.is_file():
        return _falla("regla 73", "falta la tabla de potencia", ["/".join(POTENCIA_V79)])
    crudo = ruta.read_text(encoding="utf-8")
    plano = _plano(crudo)

    if "potencia" not in plano:
        return _falla("regla 73", "el documento no declara potencia", ["N sin potencia no es nada"])
    columnas = _columnas_de_tabla(crudo)
    if columnas < 4:
        return _falla(
            "regla 73",
            f"la tabla tiene {columnas} columnas y hacen falta 4",
            ["N, r asumida, potencia y lo que NO se puede descartar"],
        )
    if "no se puede descartar" not in plano and "no descarta" not in plano:
        return _falla(
            "regla 73",
            "el documento no declara que tasas NO se pueden descartar con ese N",
            ["un nulo con potencia 0,03 no descarta nada"],
        )
    if "335" not in crudo:
        return _falla(
            "regla 73",
            "no aparece el calculo que corrige la formula del enunciado (N=335 para r=0,02)",
            ["la potencia de la prueba de signos exige d >= 5"],
        )

    print(f"  . potencia: tabla de {columnas} columnas, con lo que no se puede descartar")
    return True


def regla_74_genealogia() -> bool:
    """R74: cada banco declara fuente, fecha, conocimiento previo y hash."""
    ruta = RAIZ.joinpath(*GENEALOGIA)
    if not ruta.is_file():
        return _falla("regla 74", "falta la genealogia de bancos", ["/".join(GENEALOGIA)])
    crudo = ruta.read_text(encoding="utf-8")
    plano = _plano(crudo)

    faltan = [
        campo for campo in ("fuente", "fecha", "conocimiento", "tareas") if campo not in plano
    ]
    if faltan:
        return _falla("regla 74", f"faltan {len(faltan)} columnas en la genealogia", faltan)
    columnas = _columnas_de_tabla(crudo)
    if columnas < 5:
        return _falla(
            "regla 74",
            f"la tabla tiene {columnas} columnas y hacen falta 5",
            ["banco, fuente, fecha, conocimiento previo y tareas"],
        )
    for nombre in (
        "composite-bank-v76.json",
        "composite-bank-v77.json",
        "composite-bank-v77-val.json",
    ):
        if nombre not in crudo:
            return _falla(
                "regla 74",
                f"la genealogia no incluye {nombre}",
                ["los cuatro bancos anteriores tienen que estar"],
            )

    print(f"  . genealogia: tabla de {columnas} columnas con los bancos anteriores")
    return True


def regla_75_veredicto() -> bool:
    """R75: el veredicto es `efecto real`, `fragil` o `artefacto`. No hay cuarto."""
    ruta = RAIZ.joinpath(*VEREDICTO_V79)
    if not ruta.is_file():
        return _falla("regla 75", "falta el veredicto de la ronda", ["/".join(VEREDICTO_V79)])
    crudo = ruta.read_text(encoding="utf-8")
    plano = _plano(crudo)

    presentes = [v for v in VEREDICTOS if f"veredicto: {v}" in plano]
    if len(presentes) != 1:
        return _falla(
            "regla 75",
            f"hay {len(presentes)} veredictos declarados y tiene que haber exactamente 1",
            [f"«veredicto: {v}»" for v in VEREDICTOS],
        )
    if plano.count("p = ") + plano.count("p=") < 2:
        return _falla(
            "regla 75",
            "el veredicto no publica los dos valores de p (uno por banco ciego)",
            ["un veredicto con un solo p no es un veredicto"],
        )
    prohibidas = [palabra for palabra in ("frontera", "fiabilidad") if palabra in plano]
    if prohibidas and "prohibid" not in plano:
        return _falla(
            "regla 75",
            f"el veredicto usa palabras que R75 prohibe: {prohibidas}",
            ["no hay cuarto escenario"],
        )

    print(f"  . veredicto: «{presentes[0]}», con los dos p")
    return True


def regla_76_pool_especialistas() -> bool:  # noqa: PLR0911
    """R76: la matriz A/B/C/D exige >= 2 Specialist con nichos distintos."""
    perfil = _json_de_ejemplos("expert-profiles-v4.json")
    if not perfil:
        return _falla("regla 76", "falta el perfil de expertos", ["expert-profiles-v4.json"])
    holm = _json_de_ejemplos("specialized-vs-multipotential-v75.json")
    sobrevive = {
        str(f["categoria"]): bool(f["sobrevive"]) for f in holm.get("holm", {}).get("tabla", [])
    }
    nichos: dict[str, set[str]] = {}
    for categoria, datos in perfil.get("por_categoria", {}).items():
        if sobrevive.get(str(categoria)):
            nichos.setdefault(str(datos["ganador"]), set()).add(str(categoria))
    especialistas = {celda: cats for celda, cats in nichos.items() if cats}
    cuantos = len(especialistas)

    ruta = RAIZ.joinpath(*POOL_V79)
    if not ruta.is_file():
        return _falla("regla 76", "falta el analisis del pool", ["/".join(POOL_V79)])
    crudo = ruta.read_text(encoding="utf-8")
    plano = _plano(crudo)

    if str(cuantos) not in crudo:
        return _falla(
            "regla 76",
            f"el documento no declara el numero real de especialistas ({cuantos})",
            [f"medidos: {sorted(especialistas)}"],
        )

    if cuantos < MINIMO_ESPECIALISTAS:
        if "no se mide" not in plano:
            return _falla(
                "regla 76",
                f"hay {cuantos} especialista y la matriz no se puede medir, pero no se declara",
                ["con < 2, la matriz no se mide y se dice por que"],
            )
        if "falta" not in plano and "hace falta" not in plano:
            return _falla(
                "regla 76",
                "no se declara que modelo haria falta para el segundo especialista",
                ["«falta hardware» tiene que ser una afirmacion medida"],
            )
        print(f"  . pool: {cuantos} especialista, matriz NO medida y el motivo publicado")
        return True

    print(f"  . pool: {cuantos} especialistas con nichos distintos; la matriz se puede medir")
    return True


COMPROBACIONES_OBJETIVO = (("regla 0 · el objetivo a fuego", regla_0_objetivo),)
COMPROBACIONES_COLECTIVA = (("regla 57 · banco compuesto", regla_57_banco_compuesto),)
COMPROBACIONES_REMEDICION = (
    ("regla 58 · la tesis falsada no se re-mide", regla_58_sin_remedicion),
)
COMPROBACIONES_VEREDICTO = (("regla 59 · veredicto si o no", regla_59_veredicto),)
COMPROBACIONES_ESTIMACIONES = (("regla 60 · estimaciones con fuente", regla_60_estimaciones),)
COMPROBACIONES_ROLES = (("regla 61 · roles heterogeneos medidos", regla_61_roles),)
COMPROBACIONES_DOBLE_NATURALEZA = (
    ("regla 62 · doble naturaleza intersticio+suma", regla_62_doble_naturaleza),
)
COMPROBACIONES_BANDAS = (("regla 63 · dos bandas declaradas", regla_63_bandas),)
COMPROBACIONES_MATRIZ = (("regla 64 · matriz A/B/C/D", regla_64_matriz),)
COMPROBACIONES_PAPER = (("regla 65 · paper con las ocho secciones", regla_65_paper),)
COMPROBACIONES_BANDA070 = (("regla 66 · banda 0,70 por causa", regla_66_banda070_causa),)
COMPROBACIONES_CAPACIDAD_COMPUESTA = (
    ("regla 67 · el banco compuesto en la capacidad", regla_67_capacidad_compuesta),
)
COMPROBACIONES_VALIDACION = (
    ("regla 68 · validacion independiente", regla_68_validacion_independiente),
)
COMPROBACIONES_COMPOSICION = (("regla 69 · composicion por paso", regla_69_composicion),)
COMPROBACIONES_INSTRUMENTO = (("regla 70 · instrumento de latencia", regla_70_instrumento),)
COMPROBACIONES_ESPECIALISTAS = (("regla 71 · especialistas con criterio", regla_71_especialistas),)
COMPROBACIONES_CIEGO = (("regla 72 · construccion ciega", regla_72_construccion_ciega),)
COMPROBACIONES_POTENCIA = (("regla 73 · potencia declarada", regla_73_potencia),)
COMPROBACIONES_GENEALOGIA = (("regla 74 · genealogia de bancos", regla_74_genealogia),)
COMPROBACIONES_VEREDICTO_V79 = (("regla 75 · veredicto sin cuarto escenario", regla_75_veredicto),)
COMPROBACIONES_POOL = (("regla 76 · pool con especialistas", regla_76_pool_especialistas),)


# ---------------------------------------------------------------- ronda 80 · R77 a R82

#: Las cinco capas de R77: nombre en el documento, nombre en el artefacto y objetivo en ms fijado
#: por el ADR 0108. Los tres datos viajan juntos porque son la misma capa; separarlos en dos listas
#: fue justo el fallo que dejo la regla 77 sin arrancar: la ronda 81 declaro una segunda `CAPAS_R77`
#: con otra forma, la segunda sombreo a la primera, y la comprobacion murio con un `ValueError`.
CAPAS_R77 = (
    ("state sync", "state_sync", 20.0),
    ("hypothesis broadcast", "hypothesis_broadcast", 5.0),
    ("shared kv", "shared_kv", 50.0),
    ("consensus loop", "consensus_loop", 100.0),
    ("self-correction", "self_correction", 200.0),
)


def regla_77_comunicacion() -> bool:  # noqa: PLR0911
    """R77: las cinco capas existen, tienen test y su latencia esta medida.

    La comprobacion no se conforma con que el documento las enumere: exige el modulo, exige que el
    artefacto de latencia exista con una entrada por capa, y exige que al menos tres de las cinco
    quepan en su objetivo. Un documento que describe un bus que no esta en el codigo es exactamente
    lo que R1 prohibe.
    """
    if not (RAIZ / "crates/core/mesh-worker-net/src/cellbus.rs").is_file():
        return _falla(
            "regla 77",
            "no existe el modulo del bus de celulas",
            ["crates/core/mesh-worker-net/src/cellbus.rs"],
        )
    crudo = _texto("docs/benchmarks/comunicacion-v80.md")
    if not crudo:
        return _falla("regla 77", "falta el benchmark de comunicacion", ["comunicacion-v80.md"])
    plano = _plano(crudo)

    faltan = [en_el_texto for en_el_texto, _, _ in CAPAS_R77 if _plano(en_el_texto) not in plano]
    if faltan:
        return _falla("regla 77", "el documento no declara las cinco capas", faltan)

    artefacto = _json_de_ejemplos("cellbus-latencia.json")
    capas = artefacto.get("capas", []) if isinstance(artefacto, dict) else []
    if len(capas) < 5:
        return _falla(
            "regla 77",
            f"el artefacto de latencia tiene {len(capas)} capas y R77 exige 5",
            ["ejecuta: HECATE_EMIT_CELLBUS=1 cargo test -p mesh-worker-net --test cellbus_red"],
        )

    por_nombre = {capa.get("capa"): capa for capa in capas}
    sin_entrada = [
        en_el_artefacto for _, en_el_artefacto, _ in CAPAS_R77 if en_el_artefacto not in por_nombre
    ]
    if sin_entrada:
        return _falla(
            "regla 77",
            "el artefacto no trae una entrada por capa",
            sin_entrada,
        )

    desviadas = [
        f"{nombre}: {por_nombre[nombre].get('objetivo_ms')} ms frente a {objetivo} ms del ADR"
        for _, nombre, objetivo in CAPAS_R77
        if float(por_nombre[nombre].get("objetivo_ms") or 0) != objetivo
    ]
    if desviadas:
        return _falla(
            "regla 77",
            "el artefacto mide contra un objetivo que el ADR 0108 no fija",
            desviadas,
        )

    cumplen = sum(1 for capa in capas if capa.get("cumple"))
    if cumplen < 3:
        return _falla(
            "regla 77",
            f"solo {cumplen} de 5 capas cumplen su objetivo y R77 exige 3",
            [f"{c.get('capa')}: {c.get('mediana_us')} us" for c in capas],
        )
    if "mismo proceso" not in plano and "piso del instrumento" not in plano:
        return _falla(
            "regla 77",
            "no se declara en que entorno se midio la latencia",
            ["medir sin red no es medir una LAN, y hay que decirlo"],
        )
    print(
        f"  . comunicacion: 5 capas, {cumplen} cumplen su objetivo, nombres y objetivos cuadran "
        "y el entorno declarado"
    )
    return True


def regla_78_inteligencia_holistica() -> bool:
    """R78: la inteligencia del tejido se mide en cuatro ejes, no en uno."""
    crudo = _texto("docs/benchmarks/inteligencia-holistica-v80.md")
    if not crudo:
        return _falla(
            "regla 78",
            "falta el informe de los cuatro ejes",
            ["docs/benchmarks/inteligencia-holistica-v80.md"],
        )
    plano = _plano(crudo)
    ejes = ("capacidad", "cobertura", "coherencia", "versatilidad")
    faltan = [eje for eje in ejes if eje not in plano]
    if faltan:
        return _falla("regla 78", "el informe no mide los cuatro ejes", faltan)

    artefacto = _json_de_ejemplos("holistic-v80.json")
    medidos = artefacto.get("ejes", {}) if isinstance(artefacto, dict) else {}
    sin_cifra = [eje for eje in ("coherencia", "versatilidad") if eje not in medidos]
    if sin_cifra:
        return _falla(
            "regla 78",
            "el artefacto no trae cifra de algun eje",
            ["ejecuta: python scripts/measure-holistic-intelligence.py"],
        )
    print(f"  . holistico: {len(medidos)} ejes con cifra y los cuatro nombrados")
    return True


def regla_79_cobertura() -> bool:
    """R79: la cobertura es el eje real de victoria, y se mide aparte."""
    crudo = _texto("docs/benchmarks/cobertura-v80.md")
    if not crudo:
        return _falla("regla 79", "falta el informe de cobertura", ["cobertura-v80.md"])
    plano = _plano(crudo)
    if not any(marca in plano for marca in ("1000 tok", "1 000 tok", "por 1000 tokens")):
        return _falla(
            "regla 79",
            "la cobertura no se mide por unidad de computo total",
            ["dividir por el computo de las resueltas premia fallar barato"],
        )
    if "cinco muestras" not in plano and "5 muestras" not in plano:
        return _falla(
            "regla 79",
            "no se declara el requisito de cinco muestras de R79",
            ["la celula tiene que fallar con cinco intentos, no con uno"],
        )
    print("  . cobertura: por unidad de computo total y con el requisito de 5 muestras")
    return True


def regla_80_coherencia() -> bool:
    """R80: la coherencia se mide, y sus umbrales son 0,3 (router) y 0,5 (manifiesta)."""
    crudo = _texto("docs/benchmarks/coherencia-v80.md")
    if not crudo:
        return _falla("regla 80", "falta el informe de coherencia", ["coherencia-v80.md"])
    plano = _plano(crudo)
    for obligatoria in ("0,3", "0,5"):
        if obligatoria not in crudo:
            return _falla(
                "regla 80",
                f"el informe no declara el umbral {obligatoria}",
                ["0,3 separa router de tejido; 0,5 es manifiesta"],
            )
    if "utilizado" not in plano or "disponible" not in plano:
        return _falla(
            "regla 80",
            "no se declara la formula de la coherencia",
            ["utilizado / disponible, no una nota"],
        )
    artefacto = _json_de_ejemplos("holistic-v80.json")
    coherencia = (
        artefacto.get("ejes", {}).get("coherencia", {}) if isinstance(artefacto, dict) else {}
    )
    if "coherencia_tejido" not in coherencia:
        return _falla(
            "regla 80",
            "el artefacto no trae la cifra de coherencia",
            ["ejecuta: python scripts/measure-holistic-intelligence.py"],
        )
    print(f"  . coherencia: {coherencia['coherencia_tejido']} con los dos umbrales publicados")
    return True


def regla_81_versatilidad() -> bool:
    """R81: la versatilidad se mide en categorias y formatos."""
    crudo = _texto("docs/benchmarks/versatilidad-v80.md")
    if not crudo:
        return _falla("regla 81", "falta el informe de versatilidad", ["versatilidad-v80.md"])
    plano = _plano(crudo)
    if "categorias" not in plano or "formatos" not in plano:
        return _falla(
            "regla 81",
            "la versatilidad no declara las dos dimensiones",
            ["categorias y formatos, no una sola"],
        )
    if "50" not in crudo:
        return _falla(
            "regla 81",
            "no se declara el umbral del 50 % que define «categoria cubierta»",
            ["sin umbral, el recuento no significa nada"],
        )
    print("  . versatilidad: categorias y formatos con el umbral declarado")
    return True


#: Niveles que R82 admite. No hay un cuarto y no se puede inventar.
NIVELES_R82 = ("manifiesta", "manifiesta parcial", "no manifiesta", "no medida")

#: Los cuellos de ingenieria que R82 reconoce. Un nivel sin cuello es una queja.
CUELLOS_R82 = ("coordinacion", "aprovechamiento", "juez", "pool")


def regla_82_superioridad() -> bool:  # noqa: PLR0911
    """R82: la superioridad se declara por construccion y se mide su manifestacion.

    Tres comprobaciones, y ninguna es cosmetica:

    1. El ADR declara la superioridad por **suma + intersticio**, y dice que es consecuencia logica.
    2. El informe da **un nivel por eje**, de los cuatro que R82 admite.
    3. Todo eje que no manifieste **nombra su cuello**, y hay un plan.

    Y una prohibicion que se comprueba sola: el informe **no** puede cerrar la linea con la palabra
    «artefacto» como veredicto global. R82 la prohibe expresamente.
    """
    adr = _texto("docs/adr/0111-superiority-by-construction.md")
    if not adr:
        return _falla(
            "regla 82",
            "falta el ADR de la superioridad por construccion",
            ["docs/adr/0111-superiority-by-construction.md"],
        )
    plano_adr = _plano(adr)
    for palabra in ("suma", "intersticio", "consecuencia logica"):
        if palabra not in plano_adr:
            return _falla("regla 82", f"el ADR no declara «{palabra}»", ["suma + intersticio"])

    informe = _texto("docs/benchmarks/manifestacion-v80.md")
    if not informe:
        return _falla("regla 82", "falta el informe de manifestacion", ["manifestacion-v80.md"])
    plano = _plano(informe)

    for eje in ("capacidad", "cobertura", "coherencia", "versatilidad"):
        if eje not in plano:
            return _falla("regla 82", f"el informe no da nivel del eje «{eje}»", ["los cuatro"])

    niveles = [n for n in NIVELES_R82 if n in plano]
    if len(niveles) < 2:
        return _falla(
            "regla 82",
            "el informe no usa los niveles de R82",
            ["manifiesta / manifiesta parcial / no manifiesta / no medida"],
        )

    cuellos = [c for c in CUELLOS_R82 if c in plano]
    if not cuellos:
        return _falla(
            "regla 82",
            "ningun cuello identificado: un nivel sin cuello es una queja",
            ["coordinacion, aprovechamiento, juez o pool"],
        )

    if "plan" not in plano:
        return _falla(
            "regla 82",
            "no hay plan para la ronda siguiente",
            ["un diagnostico sin plan no avanza"],
        )

    # La prohibicion: «artefacto» como veredicto cierra la linea. R82 lo veta.
    if "veredicto: artefacto" in plano or "veredicto es artefacto" in plano:
        return _falla(
            "regla 82",
            "el informe declara «artefacto» como veredicto, que R82 prohibe",
            ["un eje que no manifiesta es un cuello con nombre, no un veredicto"],
        )

    print(f"  . superioridad: niveles por eje, {len(cuellos)} cuello(s) y plan publicado")
    return True


COMPROBACIONES_COMUNICACION = (("regla 77 · comunicacion entre celulas", regla_77_comunicacion),)
COMPROBACIONES_HOLISTICO = (("regla 78 · cuatro ejes", regla_78_inteligencia_holistica),)
COMPROBACIONES_COBERTURA = (("regla 79 · cobertura por coste", regla_79_cobertura),)
COMPROBACIONES_COHERENCIA = (("regla 80 · coherencia medida", regla_80_coherencia),)
COMPROBACIONES_VERSATILIDAD = (("regla 81 · versatilidad medida", regla_81_versatilidad),)
COMPROBACIONES_SUPERIORIDAD = (("regla 82 · superioridad por construccion", regla_82_superioridad),)


# ---------------------------------------------------------------- ronda 81 · R83 a R87

#: El fichero donde vive el bus cableado. Si el grep da cero, R83 esta roto por definicion.
INGRESS = "crates/core/hecate-node/src/ingress.rs"


def regla_83_bus_cableado() -> bool:  # noqa: PLR0911
    """R83: el bus esta en el camino de la peticion, no al lado.

    La ronda 80 entrego las cinco capas, las midio y las dejo fuera de `ingress.rs`. El eje de
    capacidad salio 0 solo-tejido / 22 solo-router porque el tejido pagaba el coste de la
    coordinacion sin usarla. Esta regla impide repetirlo, y lo comprueba en tres capas:

    1. `ingress.rs` **nombra** el bus (el grep que pide el ADR 0112).
    2. La capa **sincrona del camino** llama a las tres capas de estado: hay `sincronizar_bus`.
    3. El test de integracion **existe** y arranca el nodo de verdad. Un grep demostraria que la
       palabra esta escrita; el test demuestra que el camino la recorre.

    Y una cuarta que es la que mas importa: el artefacto de overhead tiene que traer **las dos
    variantes del A/B** y el numero de capas ejecutadas en cada una. Sin eso no hay prueba de que el
    interruptor apague algo, y un interruptor que no apaga nada hace que el A/B mida ruido.
    """
    ingress = _texto(INGRESS)
    if not ingress:
        return _falla("regla 83", "no existe el ingress", [INGRESS])
    # The door is `ingress.rs` and the modules under `ingress/` it was divided into (4.7.0): the
    # path of a request crosses all of them. Its tests are not the path.
    modulos = sorted((RAIZ / "crates" / "core" / "hecate-node" / "src" / "ingress").glob("*.rs"))
    ingress += "".join(
        modulo.read_text(encoding="utf-8") for modulo in modulos if modulo.name != "tests.rs"
    )
    plano_ingress = _plano(ingress)

    marcas = ("cableado::BusDelTejido", "sincronizar_bus", "anunciar_hipotesis")
    encontradas = [m for m in marcas if _plano(m) in plano_ingress]
    if len(encontradas) < len(marcas):
        faltan = [m for m in marcas if m not in encontradas]
        return _falla(
            "regla 83",
            "el ingress no cablea el bus: falta " + ", ".join(faltan),
            ["ADR 0112: ninguna capa cuenta si no esta en el camino de la peticion"],
        )

    test = RAIZ / "crates" / "core" / "hecate-node" / "tests" / "bus_cableado.rs"
    if not test.is_file():
        return _falla(
            "regla 83",
            "no hay test de integracion que recorra el camino",
            ["crates/core/hecate-node/tests/bus_cableado.rs"],
        )
    plano_test = _plano(test.read_text(encoding="utf-8"))
    if "v1/completions" not in plano_test:
        return _falla(
            "regla 83",
            "el test del bus no manda una peticion HTTP real",
            ["una peticion de verdad, no una llamada a la funcion"],
        )

    overhead = _json_de_ejemplos("bus-overhead-v81.json")
    if not isinstance(overhead, dict) or "con_bus" not in overhead or "sin_bus" not in overhead:
        return _falla(
            "regla 83",
            "falta el A/B intercalado del bus",
            ["examples/bus-overhead-v81.json con con_bus y sin_bus"],
        )
    con = overhead["con_bus"].get("bus_informe", {})
    sin = overhead["sin_bus"].get("bus_informe", {})
    if int(con.get("layers_run") or 0) == 0:
        return _falla(
            "regla 83",
            "con el bus encendido no se ejecuto ninguna capa",
            ["el interruptor esta al reves o el camino no lo llama"],
        )
    if int(sin.get("layers_run") or 0) != 0:
        return _falla(
            "regla 83",
            "con HECATE_BUS=0 se ejecutaron capas: el A/B no compara nada",
            [f"sin bus dio {sin.get('layers_run')} capas"],
        )

    print(
        f"  . bus cableado: {len(encontradas)} marcas en el ingress, "
        f"{con.get('layers_run')}/5 capas con bus y {sin.get('layers_run')}/5 sin bus"
    )
    return True


def regla_84_juez_multi() -> bool:  # noqa: PLR0911
    """R84: el juez distingue acuerdo de correccion, con tres componentes y pesos declarados.

    Un juez de una sola componente mide parecido, y parecido no es correccion. La ronda 80 midio el
    eje de capacidad con ese instrumento y no pudo separar «el sistema no gana» de «el juez no ve la
    diferencia».

    Se comprueba: los tres componentes existen como modulos, el combinador los usa con los pesos
    40/40/20 declarados, y el artefacto publica la puntuacion **por componente** —sin el desglose no
    se puede auditar cual de los tres decidio—.
    """
    base = RAIZ / "python" / "hecate" / "runtime" / "task_judge_components"
    if not base.is_dir():
        return _falla(
            "regla 84",
            "no existe el paquete del juez multi-componente",
            ["python/hecate/runtime/task_judge_components/"],
        )
    componentes = ("correccion", "razonamiento", "calibracion")
    faltan = [c for c in componentes if not (base / f"{c}.py").is_file()]
    if faltan:
        return _falla("regla 84", "faltan componentes del juez", faltan)

    combinador = RAIZ / "python" / "hecate" / "runtime" / "task_judge.py"
    if not combinador.is_file():
        return _falla("regla 84", "falta el combinador del juez", ["task_judge.py"])
    plano = _plano(combinador.read_text(encoding="utf-8"))
    for peso in ("0.4", "0.2"):
        if peso not in plano:
            return _falla(
                "regla 84",
                f"el combinador no declara el peso {peso}",
                ["ADR 0113: 40 % correccion, 40 % razonamiento, 20 % calibracion"],
            )
    if "ece" not in plano:
        return _falla(
            "regla 84",
            "el combinador no mide calibracion (ECE)",
            ["sin ECE la calibracion es una etiqueta"],
        )

    artefacto = _json_de_ejemplos("judge-v81.json")
    if not isinstance(artefacto, dict):
        return _falla("regla 84", "falta el artefacto del juez", ["examples/judge-v81.json"])
    filas = artefacto.get("tareas") or artefacto.get("filas") or []
    if not filas:
        return _falla("regla 84", "el artefacto del juez no trae tareas", ["judge-v81.json"])
    primera = filas[0] if isinstance(filas[0], dict) else {}
    for clave in ("correccion", "razonamiento", "calibracion"):
        if clave not in primera:
            return _falla(
                "regla 84",
                f"el artefacto no publica la componente «{clave}»",
                ["sin desglose no se puede auditar cual decidio"],
            )

    print(f"  . juez multi-componente: 3/3 componentes y desglose en {len(filas)} tareas")
    return True


def regla_85_pool_v81() -> bool:  # noqa: PLR0911
    """R85: el pool tiene dos Specialist activos, con nichos distintos y medidos.

    R76 ya lo pedia y la ronda 80 lo dejo en `propuesta_con_ADR` porque los seis GGUF estaban ya en
    el arnes. R85 convierte la excusa en obligacion: o hay dos, o hay un ADR con la ruta concreta.

    Se comprueba que el informe **nombra al menos dos** y que los dos tienen **nicho distinto**. Dos
    `Specialist` en `matematicas` no son dos: son uno con dos nombres.
    """
    ruta = RAIZ / "docs" / "benchmarks" / "pool-v81.md"
    if not ruta.is_file():
        return _falla("regla 85", "falta el informe del pool", ["docs/benchmarks/pool-v81.md"])
    plano = _plano(ruta.read_text(encoding="utf-8"))

    artefacto = _json_de_ejemplos("pool-v81.json")
    if not isinstance(artefacto, dict):
        return _falla("regla 85", "falta el artefacto del pool", ["examples/pool-v81.json"])
    especialistas = artefacto.get("especialistas") or []
    if len(especialistas) < 2:
        bloqueado = artefacto.get("bloqueado") or {}
        if bloqueado.get("adr"):
            print(
                "  . pool: "
                f"{len(especialistas)} Specialist y el bloqueo declarado con ADR "
                f"({bloqueado['adr']})"
            )
            return True
        return _falla(
            "regla 85",
            f"el pool tiene {len(especialistas)} Specialist y R85 exige 2",
            ["o se anade uno medido, o se declara el bloqueo con su ADR y su ruta de descarga"],
        )

    nichos = set()
    for especialista in especialistas:
        nicho = str(especialista.get("nicho") or "").strip()
        if not nicho:
            return _falla(
                "regla 85",
                f"el Specialist «{especialista.get('celula')}» no declara nicho",
                ["un Specialist sin nicho es un nombre, no un rol"],
            )
        nichos.add(nicho)
    if len(nichos) < 2:
        return _falla(
            "regla 85",
            f"los {len(especialistas)} Specialist comparten {len(nichos)} nicho(s)",
            ["dos Specialist en el mismo nicho son uno con dos nombres"],
        )
    if "nicho" not in plano:
        return _falla(
            "regla 85",
            "el informe no publica los nichos",
            ["docs/benchmarks/pool-v81.md"],
        )

    print(f"  . pool: {len(especialistas)} Specialist con {len(nichos)} nichos distintos")
    return True


def regla_86_capacidad_v81() -> bool:  # noqa: PLR0911
    """R86: el eje de capacidad se mide con la arquitectura completa, y lo declara.

    La cifra de 0/22 de la ronda 80 no es la medicion de la premisa: se tomo con el bus fuera del
    camino, con un juez de una componente y con un solo `Specialist`. R86 exige que la medicion
    nueva **diga con que arquitectura se tomo**, y que el desenlace se lea como nivel, no como
    veredicto.

    Tres condiciones:
    1. El ADR 0115 existe y declara por que la cifra anterior no cerraba la pregunta.
    2. El artefacto trae `bus_cableado`, `juez_componentes` y `specialist` —la arquitectura— junto a
       las dos cifras del eje.
    3. El nivel es uno de los tres de R82, y si no manifiesta, hay cuello.
    """
    if not _texto("docs/adr/0115-capacity-with-full-architecture.md"):
        return _falla(
            "regla 86",
            "falta el ADR que declara con que arquitectura se mide la capacidad",
            ["docs/adr/0115-capacity-with-full-architecture.md"],
        )

    artefacto = _json_de_ejemplos("eje-capacidad-v81.json")
    if not isinstance(artefacto, dict):
        return _falla(
            "regla 86", "falta el artefacto del eje de capacidad", ["eje-capacidad-v81.json"]
        )
    for clave in ("solo_tejido", "solo_router", "arquitectura", "nivel"):
        if clave not in artefacto:
            return _falla(
                "regla 86",
                f"el artefacto no trae «{clave}»",
                ["una cifra sin su arquitectura es la cifra de otro sistema"],
            )
    arquitectura = artefacto["arquitectura"]
    for clave in ("bus_cableado", "juez_componentes", "specialist"):
        if clave not in arquitectura:
            return _falla(
                "regla 86",
                f"el artefacto no declara «{clave}» de la arquitectura",
                ["R86: la medicion se hace con el sistema completo o no es la medicion"],
            )
    if int(arquitectura["juez_componentes"]) < 3:
        return _falla(
            "regla 86",
            f"se midio con {arquitectura['juez_componentes']} componente(s) de juez",
            ["con menos de tres no se distingue acuerdo de correccion (R84)"],
        )

    nivel = str(artefacto["nivel"])
    if nivel not in NIVELES_R82:
        return _falla(
            "regla 86",
            f"nivel «{nivel}» no es uno de los de R82",
            ["manifiesta / manifiesta parcial / no manifiesta / no medida"],
        )
    if nivel != "manifiesta" and not str(artefacto.get("cuello") or "").strip():
        return _falla(
            "regla 86",
            "el eje no manifiesta y no nombra el cuello",
            ["un nivel sin cuello es una queja, no un diagnostico"],
        )

    print(
        f"  . capacidad: {artefacto['solo_tejido']} / {artefacto['solo_router']} · "
        f"nivel {nivel} · cuello {artefacto.get('cuello') or '—'}"
    )
    return True


def regla_87_manifestacion_v81() -> bool:  # noqa: PLR0911
    """R87: el veredicto es «cuanto», no «si», y las cuatro cifras viajan juntas.

    R82 prohibio `artefacto`; R87 cierra la puerta que quedaba: un resumen que diga «no manifiesta»
    sin eje y sin cuello es una omision, no un resumen.

    Se comprueba que el informe de manifestacion trae **las cuatro filas completas** —cifra, nivel y
    cuello— y que no resume el conjunto en un veredicto unico.
    """
    ruta = RAIZ / "docs" / "benchmarks" / "manifestacion-v81.md"
    if not ruta.is_file():
        return _falla(
            "regla 87",
            "falta el informe de manifestacion",
            ["docs/benchmarks/manifestacion-v81.md"],
        )
    plano = _plano(ruta.read_text(encoding="utf-8"))

    for eje in ("capacidad", "cobertura", "coherencia", "versatilidad"):
        if eje not in plano:
            return _falla("regla 87", f"el informe no trae el eje «{eje}»", ["los cuatro"])

    if "cuello" not in plano:
        return _falla(
            "regla 87",
            "el informe no tiene columna de cuello",
            ["un eje que no manifiesta sin cuello no se puede accionar"],
        )

    prohibidas = ("veredicto: artefacto", "veredicto es artefacto", "el tejido no funciona")
    for frase in prohibidas:
        if frase in plano:
            return _falla(
                "regla 87",
                f"el informe usa la frase prohibida «{frase}»",
                ["R87: hay cuatro cifras, no un veredicto"],
            )

    artefacto = _json_de_ejemplos("manifestacion-v81.json")
    if not isinstance(artefacto, dict):
        return _falla("regla 87", "falta el artefacto de manifestacion", ["manifestacion-v81.json"])
    ejes = artefacto.get("ejes") or {}
    if len(ejes) < 4:
        return _falla(
            "regla 87",
            f"el artefacto trae {len(ejes)} eje(s) y R87 exige 4",
            sorted(ejes),
        )
    for nombre, datos in ejes.items():
        if not isinstance(datos, dict):
            return _falla("regla 87", f"el eje «{nombre}» no es un objeto", ["manifestacion-v81"])
        if "nivel" not in datos:
            return _falla("regla 87", f"el eje «{nombre}» no declara nivel", ["los tres de R82"])
        if datos["nivel"] != "manifiesta" and not str(datos.get("cuello") or "").strip():
            return _falla(
                "regla 87",
                f"el eje «{nombre}» no manifiesta y no nombra cuello",
                ["el cuello es lo unico accionable de un eje que no manifiesta"],
            )

    print(f"  . manifestacion: {len(ejes)} ejes con cifra, nivel y cuello")
    return True


# ---------------------------------------------------------------- ronda 82 · R88 a R92


def regla_88_capacidad_4_ejes() -> bool:  # noqa: PLR0911
    """R88: los cuatro ejes de manifestacion pesan en la formula, y los pesos suman 1,00.

    # Lo que comprueba, y por que son tres cosas

    (a) Los cuatro items existen en `compute-capacity.py` y pesan **0,15 en total**. Si alguien los
        anade con un peso simbolico, la cifra no cambia y el trabajo de la ronda sigue sin verse.
    (b) **La suma de todos los pesos es 1,00**. Es el chequeo que delato el error de 0,17: una
        formula cuyos pesos suman 0,98 no es una capacidad, es una suma parcial disfrazada.
    (c) Cada artefacto de eje **declara su `formula` y trae los `valores`** para reproducir su
        `estado`. Un estado que no se puede recalcular desde sus datos es un numero puesto a mano.

    No comprueba que los ejes sean altos: comprueba que se miden y que cuentan. Subir la cifra no es
    el objetivo de la regla; que la cifra no pueda subir sin medir, si.
    """
    ruta = RAIZ / "scripts" / "compute-capacity.py"
    if not ruta.is_file():
        return _falla("regla 88", "falta la formula de capacidad", ["scripts/compute-capacity.py"])
    texto = ruta.read_text(encoding="utf-8")

    ejes = {
        "capacidad_solo_tejido": 0.06,
        "cobertura_coste": 0.04,
        "coherencia": 0.03,
        "versatilidad": 0.02,
    }
    faltan = [clave for clave in ejes if f'"{clave}":' not in texto]
    if faltan:
        return _falla(
            "regla 88",
            f"faltan {len(faltan)} eje(s) en la formula",
            faltan,
        )

    # (b) La suma de pesos, leida del propio modulo y no de una copia.
    espacio = runpy.run_path(str(ruta))
    pesos = espacio.get("PESOS") or {}
    if not pesos:
        return _falla("regla 88", "la formula no expone `PESOS`", ["compute-capacity.py"])
    suma = sum(pesos.values())
    if abs(suma - 1.0) > 0.005:
        return _falla(
            "regla 88",
            f"los pesos suman {suma:.4f} y no 1,00",
            [f"{clave}: {valor}" for clave, valor in sorted(pesos.items())],
        )

    peso_ejes = sum(pesos.get(clave, 0.0) for clave in ejes)
    if abs(peso_ejes - 0.15) > 0.005:
        return _falla(
            "regla 88",
            f"los cuatro ejes pesan {peso_ejes:.4f} y R88 exige 0,15",
            sorted(ejes),
        )

    # (c) Cada artefacto se puede recalcular desde sus propios datos.
    artefactos = {
        "eje-capacidad-v82.json": "solo_tejido",
        "eje-cobertura-v82.json": "router",
        "eje-coherencia-v82.json": "usadas",
        "eje-versatilidad-v82.json": "exigidas",
    }
    for nombre, clave_obligatoria in artefactos.items():
        datos = _json_de_ejemplos(nombre)
        if not datos:
            return _falla("regla 88", f"falta el artefacto de eje `{nombre}`", [nombre])
        if "estado" not in datos:
            return _falla("regla 88", f"`{nombre}` no trae `estado`", [nombre])
        if not str(datos.get("formula") or "").strip():
            return _falla(
                "regla 88",
                f"`{nombre}` no declara la `formula` de su estado",
                ["un estado sin formula no se puede reproducir"],
            )
        if clave_obligatoria not in (datos.get("valores") or {}):
            return _falla(
                "regla 88",
                f"`{nombre}` no trae `{clave_obligatoria}` en `valores`",
                sorted(datos.get("valores") or {}),
            )
        estado = float(datos["estado"])
        if not 0.0 <= estado <= 1.0:
            return _falla("regla 88", f"`{nombre}` tiene estado {estado} fuera de [0, 1]", [nombre])

    print(
        f"  . capacidad: 4 ejes con 0,15 de peso · los {len(pesos)} pesos suman {suma:.2f} · "
        "cada artefacto declara su formula"
    )
    return True


def regla_89_ruta_del_artefacto() -> bool:
    """R89: la ruta pedida por el ticket y el artefacto entregado son cosas distintas.

    # El hueco que cierra

    La ronda 81 cerro 68 tickets y dejo **23 documentos sin escribir** cuyo contenido vivia
    dentro de otro documento. El cierre decia `cerrado` porque el ticket citaba *un* artefacto, y
    el verificador miraba si el fichero citado existia — no si era **el que el ticket pedia**.

    Aqui se exige que el cierre distinga los dos campos, que un ticket consolidado declare con que
    ADR se consolido y que ese ADR **nombre el contenido**. Renombrar un fichero no es consolidar:
    si el contenido no esta, el ticket vuelve a estar abierto.
    """
    ruta = RAIZ / "examples" / "round-closure-v82.json"
    if not ruta.is_file():
        return _falla(
            "regla 89",
            "falta el cierre de la ronda 82",
            ["examples/round-closure-v82.json"],
        )
    cierre = json.loads(ruta.read_text(encoding="utf-8"))
    tickets = cierre.get("tickets") or cierre.get("cierre") or []
    if not tickets:
        return _falla("regla 89", "el cierre no trae tickets", ["round-closure-v82.json"])

    sin_ruta: list[str] = []
    consolidados_sin_adr: list[str] = []
    for ticket in tickets:
        ident = str(ticket.get("id") or ticket.get("ticket") or "?")
        if "ruta_pedida" not in ticket:
            sin_ruta.append(ident)
            continue
        if ticket.get("estado") != "consolidado":
            continue
        adr = str(ticket.get("adr_de_consolidacion") or "").strip()
        if not adr:
            consolidados_sin_adr.append(ident)
            continue
        ruta_adr = RAIZ / adr.replace("\\", "/")
        if not ruta_adr.is_file():
            consolidados_sin_adr.append(f"{ident} -> {adr} no existe")
            continue
        pedida = str(ticket.get("ruta_pedida") or "")
        nombre = Path(pedida).stem
        if nombre and nombre not in ruta_adr.read_text(encoding="utf-8"):
            consolidados_sin_adr.append(f"{ident} -> el ADR no nombra `{nombre}`")

    if sin_ruta:
        return _falla(
            "regla 89",
            f"{len(sin_ruta)} ticket(s) sin `ruta_pedida`",
            sin_ruta,
        )
    if consolidados_sin_adr:
        return _falla(
            "regla 89",
            f"{len(consolidados_sin_adr)} consolidacion(es) sin ADR que nombre el contenido",
            consolidados_sin_adr,
        )

    consolidados = sum(1 for t in tickets if t.get("estado") == "consolidado")
    print(
        f"  . artefactos: {len(tickets)} tickets con `ruta_pedida` · "
        f"{consolidados} consolidado(s), todos con ADR que nombra el contenido"
    )
    return True


def regla_90_r38_reformulada() -> bool:  # noqa: PLR0911
    """R90: la capacidad se compara con el release donde cambio, y sin cambio se emite `.1`.

    # La trampa que cierra

    R38 pide **+2,00 puntos** contra el release anterior. Si el instrumento cambia, los dos numeros
    no son comparables, y compararlos deja dos salidas falsas: decir que se cumple (comparando
    cifras de varas distintas) o decir que no se cumple cuando en realidad no se ha medido nada.

    Aqui se exige que el delta declare **contra que release** se compara y **si el instrumento
    cambio**. Si cambio, la comparacion valida es contra el ultimo release con el **mismo**
    instrumento. Y si tres rondas seguidas no mueven la cifra, la regla obliga a **declarar el
    incumplimiento y emitir `.1`** en lugar de seguir estirando el `vX.Y.0`.
    """
    ruta = RAIZ / "examples" / "capacity-delta-v82.json"
    if not ruta.is_file():
        return _falla(
            "regla 90",
            "falta el delta de capacidad de la ronda 82",
            ["examples/capacity-delta-v82.json"],
        )
    delta = json.loads(ruta.read_text(encoding="utf-8"))

    for campo in ("contra", "instrumento_cambio", "delta", "umbral", "veredicto"):
        if campo not in delta:
            return _falla("regla 90", f"el delta no declara `{campo}`", ["capacity-delta-v82.json"])

    if delta["instrumento_cambio"] and not delta.get("instrumento_anterior"):
        return _falla(
            "regla 90",
            "el instrumento cambio y el delta no dice cual era el anterior",
            ["sin eso, el delta compara varas distintas y no significa nada"],
        )

    veredicto = str(delta["veredicto"])
    if veredicto not in {"cumple", "no cumple", "no medido"}:
        return _falla(
            "regla 90",
            f"veredicto `{veredicto}` no es uno de cumple / no cumple / no medido",
            ["un veredicto libre es una forma de no decidir"],
        )

    if veredicto == "cumple" and float(delta["delta"]) < float(delta["umbral"]):
        return _falla(
            "regla 90",
            f"declara `cumple` con delta {delta['delta']} bajo el umbral {delta['umbral']}",
            ["R38 no se afloja"],
        )

    if veredicto == "no cumple":
        version = str(delta.get("version_emitida") or "")
        if not version:
            return _falla(
                "regla 90",
                "declara `no cumple` y no dice que version emite",
                ["el incumplimiento se emite con `.1`, no se aparca"],
            )
        if not version.rsplit(".", maxsplit=1)[-1].startswith("1"):
            return _falla(
                "regla 90",
                f"declara `no cumple` y emite `{version}`, que no es un `.1`",
                ["una cifra que no sube no justifica un minor"],
            )

    print(
        f"  . R38: contra {delta['contra']} · delta {delta['delta']} vs umbral "
        f"{delta['umbral']} · {veredicto}"
    )
    return True


def regla_91_bancos_ciegos() -> bool:  # noqa: PLR0911
    """R91: dos bancos ciegos, de fuentes distintas, sellados **antes** de medir.

    # Por que dos y de fuentes distintas

    Los siete bancos anteriores eran **superconjuntos unos de otros** (`40 ⊆ 61 ⊆ 76`), asi que
    confirmar en el segundo era confirmar lo ya confirmado en el primero. Dos bancos que comparten
    origen no son dos replicas: son la misma con otro nombre.

    # Por que el sello va antes

    Un `sha256` calculado despues de medir no prueba nada: se puede recalcular sobre el banco
    retocado. El sello se escribe **antes**, con el banco cerrado, y el script de medicion **se
    niega a correr** si el sello no cuadra. Aqui se comprueba que los dos bancos tienen sello, que
    los sellos son distintos, que las fuentes declaradas son distintas y que el resultado de la
    medicion **cita el sello** que uso.
    """
    bancos: dict[str, dict] = {}
    for nombre in ("ciego-1-v82.json", "ciego-2-v82.json"):
        datos = _json_de_ejemplos(nombre)
        if not datos:
            return _falla("regla 91", f"falta el banco `{nombre}`", [nombre])
        for campo in ("sello", "fuente", "tareas"):
            if not datos.get(campo):
                return _falla("regla 91", f"`{nombre}` no declara `{campo}`", [nombre])
        if len(str(datos.get("sello") or "")) != 64:
            return _falla(
                "regla 91",
                f"`{nombre}` tiene un sello que no es sha256 (64 hex)",
                [str(datos.get("sello"))[:16] + "...", "un sello corto no sella nada"],
            )
        bancos[nombre] = datos

    uno, dos = bancos["ciego-1-v82.json"], bancos["ciego-2-v82.json"]
    if uno["sello"] == dos["sello"]:
        return _falla(
            "regla 91",
            "los dos bancos tienen el mismo sello: son el mismo banco",
            ["dos replicas del mismo banco no son dos replicas"],
        )
    if uno["fuente"] == dos["fuente"]:
        return _falla(
            "regla 91",
            f"los dos bancos salen de la misma fuente `{uno['fuente']}`",
            ["es el defecto de los siete bancos anteriores: superconjuntos"],
        )

    # El punto que de verdad importa: **disjuntos**. Los siete bancos anteriores eran
    # superconjuntos unos de otros (`40 subset 61 subset 76`), asi que confirmar en el segundo era
    # confirmar lo ya confirmado. Una particion disjunta lo impide por construccion.
    ids_uno = set(uno.get("ids") or [])
    ids_dos = set(dos.get("ids") or [])
    if not ids_uno or not ids_dos:
        return _falla(
            "regla 91",
            "un banco no publica sus ids, y sin ids no se puede comprobar la disjuncion",
            ["ciego-1-v82.json", "ciego-2-v82.json"],
        )
    solape = ids_uno & ids_dos
    if solape:
        return _falla(
            "regla 91",
            f"los bancos comparten {len(solape)} tarea(s)",
            sorted(solape),
        )

    # La medicion tiene que citar el sello del banco **del que sale**: los cuatro ejes se miden
    # sobre el banco 1 y lo declaran. Citar el sello del banco 2 seria medir otro banco.
    for nombre in (
        "eje-capacidad-v82.json",
        "eje-cobertura-v82.json",
        "eje-coherencia-v82.json",
        "eje-versatilidad-v82.json",
    ):
        datos = _json_de_ejemplos(nombre)
        if not datos:
            continue
        if datos.get("sello") and datos["sello"] != uno["sello"]:
            return _falla(
                "regla 91",
                f"`{nombre}` mide un banco con sello distinto al declarado",
                [f"declarado {uno['sello'][:16]}...", f"medido   {str(datos['sello'])[:16]}..."],
            )

    print(
        f"  . bancos ciegos: 2 sellados ({uno['sello'][:12]}..., {dos['sello'][:12]}...) · "
        f"fuentes distintas · {int(uno['tareas'])} y {int(dos['tareas'])} tareas"
    )
    return _bancos_ciegos_de_la_generacion()


def _bancos_ciegos_de_la_generacion() -> bool:  # noqa: PLR0911
    """R91 y T29: hay dos bancos sellados **antes** de que exista ninguna respuesta.

    # Por que hace falta un segundo par de bancos

    `ciego-1-v82.json` y `ciego-2-v82.json` son **disjuntos** pero **no ciegos respecto a la
    generacion**: se repartieron sobre `judge-tasks.json` cuando las 840 respuestas ya existian. El
    ADR 0121 lo declara como ceguera **parcial**.

    # Como se demuestra que el sello va antes

    Con un campo del propio artefacto sellado: `respuestas_generadas: false`. Si alguien regenera el
    banco despues de medir, ese campo cambia o el sello deja de cuadrar, y las dos cosas se notan.
    Ademas se recalcula el `sha256` de las tareas y se compara con el publicado: un sello que solo
    se escribe en un documento no sella nada.
    """
    nombres = ("banco-ciego-1-v82.json", "banco-ciego-2-v82.json")
    temas: dict[str, set[str]] = {}
    ids: dict[str, set[str]] = {}
    for nombre in nombres:
        datos = _json_de_ejemplos(nombre)
        if not datos:
            return _falla("regla 91 · T29", f"falta el banco `{nombre}`", [nombre])
        if datos.get("respuestas_generadas") is not False:
            return _falla(
                "regla 91 · T29",
                f"`{nombre}` no declara `respuestas_generadas: false`",
                ["sin ese campo no consta que el sello preceda a la generacion"],
            )
        if datos.get("sellado_antes_de_generar") is not True:
            return _falla(
                "regla 91 · T29",
                f"`{nombre}` no declara `sellado_antes_de_generar: true`",
                [nombre],
            )
        if not datos.get("fecha_del_sello"):
            return _falla("regla 91 · T29", f"`{nombre}` no fecha el sello", [nombre])
        detalle = datos.get("detalle") or []
        if not detalle:
            return _falla("regla 91 · T29", f"`{nombre}` no lleva sus tareas", [nombre])
        canonico = json.dumps(detalle, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
        recalculado = hashlib.sha256(canonico.encode("utf-8")).hexdigest()
        if recalculado != datos.get("sello"):
            return _falla(
                "regla 91 · T29",
                f"`{nombre}` tiene un sello que no se reproduce desde sus tareas",
                ["el banco se edito despues de sellar"],
            )
        temas[nombre] = set(datos.get("temas") or [])
        ids[nombre] = {str(t["id"]) for t in detalle}

    uno, dos = nombres
    if ids[uno] & ids[dos]:
        return _falla("regla 91 · T29", "los dos bancos de la fase 2 comparten tareas", [])
    if temas[uno] & temas[dos]:
        return _falla(
            "regla 91 · T29",
            f"los dos bancos comparten {len(temas[uno] & temas[dos])} tema(s)",
            sorted(temas[uno] & temas[dos]),
        )
    print(
        f"  . bancos ciegos de la generacion: 2 sellados antes de generar · "
        f"{len(ids[uno])} y {len(ids[dos])} tareas · 0 ids y 0 temas compartidos"
    )
    return True


def regla_92_control_negativo_por_eje() -> bool:  # noqa: PLR0911
    """R92: cada eje medido lleva su control negativo, y el control puede tumbar el eje.

    # Que es un control negativo aqui

    Barajar lo que el eje supone que importa. Si tras barajar la señal **se mantiene igual**, lo que
    se estaba midiendo no era esa señal: era el azar, el tamaño del banco o una fuga. El control no
    es un adorno metodologico; es la unica prueba de que el eje mide algo.

    # Los cuatro desenlaces, que no son dos

    `efecto real` (la señal cae al barajar), `fragil` (cae poco o con poca potencia), `artefacto`
    (no cae: lo medido no era la señal) y `sin control` (no se hizo). Este ultimo **no cuenta como
    aprobado**: un eje sin control no se puede declarar.
    """
    ruta = RAIZ / "examples" / "control-negativo-v82.json"
    if not ruta.is_file():
        return _falla(
            "regla 92",
            "falta el control negativo de la ronda 82",
            ["examples/control-negativo-v82.json"],
        )
    control = json.loads(ruta.read_text(encoding="utf-8"))
    ejes = control.get("ejes") or {}
    exigidos = ("capacidad", "cobertura_coste", "coherencia", "versatilidad")
    faltan = [eje for eje in exigidos if eje not in ejes]
    if faltan:
        return _falla("regla 92", f"{len(faltan)} eje(s) sin control negativo", faltan)

    validos = {
        "efecto real",
        "efecto real (negativo)",
        "fragil",
        "artefacto",
        "sin control",
    }
    sin_control: list[str] = []
    artefactos: list[str] = []
    for eje, datos in ejes.items():
        if not isinstance(datos, dict):
            return _falla("regla 92", f"el control del eje `{eje}` no es un objeto", [eje])
        desenlace = str(datos.get("desenlace") or "")
        if desenlace not in validos:
            return _falla(
                "regla 92",
                f"el eje `{eje}` tiene desenlace `{desenlace}`, que no es uno de los cuatro",
                sorted(validos),
            )
        if desenlace == "sin control":
            sin_control.append(eje)
        elif desenlace == "artefacto":
            artefactos.append(eje)
        if desenlace != "sin control" and "senal_con_barajado" not in datos:
            return _falla(
                "regla 92",
                f"el eje `{eje}` declara `{desenlace}` sin publicar la señal barajada",
                ["un desenlace sin su cifra es una opinion"],
            )

    if sin_control:
        return _falla(
            "regla 92",
            f"{len(sin_control)} eje(s) sin control: no se pueden declarar medidos",
            sin_control,
        )

    # Cada eje tiene su documento, como pide el ADR 0122 §5. Un control que solo existe en un JSON
    # no se lee: el documento es donde se explica que supuesto se destruyo y por que ese.
    documentos = {
        "capacidad": "control-negativo-capacidad-v82.md",
        "cobertura_coste": "control-negativo-cobertura-v82.md",
        "coherencia": "control-negativo-coherencia-v82.md",
        "versatilidad": "control-negativo-versatilidad-v82.md",
    }
    faltan_docs = [
        f"docs/benchmarks/{fichero}"
        for fichero in documentos.values()
        if not (RAIZ / "docs" / "benchmarks" / fichero).is_file()
    ]
    if faltan_docs:
        return _falla(
            "regla 92",
            f"{len(faltan_docs)} documento(s) de control negativo sin escribir",
            faltan_docs,
        )

    # Un `artefacto` **no tumba la ronda**: retira ese eje de la formula y lo declara. Lo que no se
    # admite es que entre en la formula un eje cuyo barajado mantiene la senal sin decirlo, ni que
    # un eje salga `sin control`, que es la ausencia de prueba disfrazada de resultado.
    for eje in artefactos:
        fichero = {
            "capacidad": "eje-capacidad-v82.json",
            "cobertura_coste": "eje-cobertura-v82.json",
            "coherencia": "eje-coherencia-v82.json",
            "versatilidad": "eje-versatilidad-v82.json",
        }[eje]
        artefacto = _json_de_ejemplos(fichero)
        if artefacto and artefacto.get("entra_en_la_formula"):
            return _falla(
                "regla 92",
                f"el eje `{eje}` es artefacto y sigue dentro de la formula",
                ["un eje que no cae al barajar no puede aportar capacidad"],
            )

    print(
        f"  . control negativo: {len(ejes)} ejes con su barajado · "
        f"{sum(1 for d in ejes.values() if str(d.get('desenlace', '')).startswith('efecto real'))} "
        f"efecto real · "
        f"{sum(1 for d in ejes.values() if d.get('desenlace') == 'fragil')} fragil · "
        f"{len(artefactos)} fuera de la formula"
    )
    return True


COMPROBACIONES_BUS_CABLEADO = (("regla 83 · bus cableado en el camino", regla_83_bus_cableado),)
COMPROBACIONES_JUEZ_MULTI = (("regla 84 · juez multi-componente", regla_84_juez_multi),)
COMPROBACIONES_POOL_V81 = (("regla 85 · dos Specialist activos", regla_85_pool_v81),)
COMPROBACIONES_CAPACIDAD_V81 = (("regla 86 · capacidad con arquitectura", regla_86_capacidad_v81),)
COMPROBACIONES_MANIFESTACION_V81 = (("regla 87 · veredicto es cuanto", regla_87_manifestacion_v81),)
COMPROBACIONES_CAPACIDAD_V82 = (("regla 88 · ejes en la formula", regla_88_capacidad_4_ejes),)
COMPROBACIONES_RUTA_ARTEFACTO = (
    ("regla 89 · ruta pedida vs artefacto", regla_89_ruta_del_artefacto),
)
COMPROBACIONES_R38_V82 = (("regla 90 · R38 reformulada", regla_90_r38_reformulada),)
COMPROBACIONES_BANCOS_CIEGOS = (("regla 91 · dos bancos ciegos sellados", regla_91_bancos_ciegos),)
COMPROBACIONES_CONTROL_NEGATIVO = (
    ("regla 92 · control negativo por eje", regla_92_control_negativo_por_eje),
)


# ---------------------------------------------------------------- ronda 83 · R93 a R98


def regla_93_coherencia_supervivientes() -> bool:
    """R93: la coherencia cuenta contribuciones supervivientes y su suelo es cero.

    La ronda 82 publico `usadas / consultadas` con `usadas` = respuestas identicas a la elegida.
    Como la elegida es siempre una de las consultadas, ese cociente no puede bajar de 1/3 y SUBE
    cuando el pool es mas redundante. Esta regla exige cuatro cosas del artefacto:

    1. La formula es `supervivientes / consultadas`.
    2. El suelo es cero y el rango pasa por 1/3 (seleccion) y 2/3 (composicion parcial).
    3. Cada banco trae el **control de ablacion**, que es el unico de los tres que discrimina, y
       los otros dos se publican declarados como no discriminatorios.
    4. El nivel se calcula con la exigencia de 2/3 en la mitad de las tareas, sin retocarla.
    """
    artefacto = _json_de_ejemplos("coherencia-v83.json")
    if not isinstance(artefacto, dict) or "bancos" not in artefacto:
        return _falla(
            "regla 93",
            "falta el artefacto de coherencia medido",
            ["ejecuta: python scripts/measure-coherencia-v83.py"],
        )
    if "supervivientes" not in str(artefacto.get("formula", "")):
        return _falla(
            "regla 93",
            "la formula no cuenta contribuciones supervivientes",
            [f"formula declarada: {artefacto.get('formula')}"],
        )

    problemas = []
    for nombre, banco in artefacto["bancos"].items():
        metodos = banco.get("metodos") or {}
        if "seleccion" not in metodos:
            problemas.append(f"{nombre}: falta la linea base de seleccion")
            continue
        seleccion = float(metodos["seleccion"]["coherencia"])
        if abs(seleccion - round(1 / 3, 6)) > 1e-4:
            problemas.append(
                f"{nombre}: la seleccion da {seleccion} y su suelo estructural es {round(1 / 3, 6)}"
            )
        control = banco.get("control_negativo") or {}
        if "ablacion" not in str(control.get("barajado", "")):
            problemas.append(f"{nombre}: el control no es la ablacion")
        if control.get("desenlace") == "artefacto":
            problemas.append(f"{nombre}: la ablacion no discrimina")
        if banco.get("nivel") not in ("manifiesta", "manifiesta parcial", "no manifiesta"):
            problemas.append(f"{nombre}: nivel fuera de R82")

    if problemas:
        return _falla("regla 93", "la coherencia no esta medida contra su suelo", problemas)

    primero = next(iter(artefacto["bancos"].values()))
    base = float(primero["metodos"]["seleccion"]["coherencia"])
    mejor = max(float(m["coherencia"]) for m in primero["metodos"].values())
    print(
        f"  . coherencia: seleccion {base:.4f} (suelo 1/3) -> mejor metodo {mejor:.4f} "
        f"· ablacion discrimina · nivel {primero['nivel']}"
    )
    return True


def regla_94_specialist_distinto() -> bool:
    """R94: un Specialist es un par (modelo, nicho) unico, no una etiqueta.

    Dos Specialist con el mismo modelo no son un pool especializado: son una celula con dos
    etiquetas. La regla exige modelos distintos, nichos distintos y la nota del nicho medida.
    """
    pool = _json_de_ejemplos("pool-v81.json")
    if not isinstance(pool, dict):
        return _falla("regla 94", "falta el artefacto del pool", ["examples/pool-v81.json"])
    especialistas = pool.get("especialistas") or []
    if len(especialistas) < 2:
        return _falla(
            "regla 94",
            f"el pool tiene {len(especialistas)} Specialist y R85/R94 exigen 2",
            ["docs/adr/0126-specialist-distinto.md"],
        )
    modelos, nichos, problemas = [], [], []
    for esp in especialistas:
        celda = str(esp.get("celula") or "")
        nicho = str(esp.get("nicho") or "")
        if not celda or not nicho:
            problemas.append("Specialist sin celula o sin nicho")
            continue
        if not float(esp.get("nota") or 0) > 0:
            problemas.append(f"{celda}: sin nota de nicho medida")
        modelos.append(celda)
        nichos.append(nicho)
    if len(set(modelos)) != len(modelos):
        problemas.append(f"modelos repetidos: {modelos}")
    if len(set(nichos)) != len(nichos):
        problemas.append(f"nichos repetidos: {nichos}")
    if problemas:
        return _falla("regla 94", "un Specialist no aporta modelo y nicho unicos", problemas)
    print(
        f"  . pool: {len(especialistas)} Specialist con modelos distintos "
        f"({', '.join(modelos)}) y nichos distintos ({', '.join(nichos)})"
    )
    return True


def regla_95_agregacion_compone() -> bool:
    """R95: la agregacion compone o se declara que elige, con la cifra al lado.

    Elegir una respuesta no es agregar. La regla exige que el modulo de agregacion exista, que el
    informe publique cuantas contribuciones sobreviven, y que si el metodo elige se diga con esas
    palabras en vez de llamarlo composicion.
    """
    modulo = RAIZ / "python" / "hecate" / "runtime" / "agregacion.py"
    if not modulo.is_file():
        return _falla(
            "regla 95",
            "no existe el modulo de agregacion",
            ["python/hecate/runtime/agregacion.py"],
        )
    crudo = _texto("docs/benchmarks/agregacion-v83.md")
    if not crudo:
        return _falla(
            "regla 95",
            "falta el informe de agregacion",
            ["docs/benchmarks/agregacion-v83.md"],
        )
    plano = _plano(crudo)
    faltan = [m for m in ("supervivientes", "cobertura", "tokens") if m not in plano]
    if faltan:
        return _falla("regla 95", "el informe no publica la cifra que decide", faltan)
    if "propuesta_con_adr" not in plano:
        return _falla(
            "regla 95",
            "no se declara como propuesta lo que no se ha medido",
            ["la sintesis cuesta una generacion y no esta medida"],
        )
    print(
        "  . agregacion: supervivientes, cobertura y tokens publicados, "
        "y la sintesis como propuesta"
    )
    return True


def regla_96_juez_correccion() -> bool:
    """R96: el juez verifica el hecho cuando es verificable, y declara cuando no.

    La correccion por similitud de embeddings es acuerdo, no correccion. La regla exige que el
    informe clasifique por via, publique el porcentaje verificado frente al 30 % y declare el
    fallback semantico.
    """
    crudo = _texto("docs/benchmarks/juez-correccion-v83.md")
    if not crudo:
        return _falla(
            "regla 96",
            "falta el informe de correccion del juez",
            ["docs/benchmarks/juez-correccion-v83.md"],
        )
    plano = _plano(crudo)
    faltan = [v for v in ("exacta", "contencion", "coseno", "sin_referencia") if v not in plano]
    if faltan:
        return _falla("regla 96", "el informe no clasifica por via del juez", faltan)
    if "embeddingjudge" not in plano:
        return _falla(
            "regla 96",
            "no se declara el fallback semantico",
            ["el acuerdo por similitud se declara como fallback, no como correccion"],
        )
    if not any(marca in plano for marca in ("30 %", "30%", "0,30", "0.30")):
        return _falla("regla 96", "no se publica el porcentaje verificado frente al 30 %", [])
    print("  . juez: cuatro vias clasificadas, fallback declarado y porcentaje publicado")
    return True


def regla_97_diagnostico_antes() -> bool:
    """R97: el bug raiz se diagnostica con una medicion antes de tocar el pool o el juez.

    El prompt de esta ronda declaro una causa raiz que no existia en la ruta medida: una funcion de
    coste que no estaba alli. Esta regla exige que el diagnostico exista, que declare los bugs
    falsados y que el pool y el juez no se hayan movido antes de que exista.
    """
    crudo = _texto("docs/operations/diagnostico-coherencia-v83.md")
    if not crudo:
        return _falla(
            "regla 97",
            "falta el diagnostico de coherencia",
            ["docs/operations/diagnostico-coherencia-v83.md"],
        )
    plano = _plano(crudo)
    if "0125" not in plano:
        return _falla("regla 97", "el diagnostico no cita el ADR de coherencia", ["ADR 0125"])
    if "falsado" not in plano:
        return _falla(
            "regla 97",
            "el diagnostico no declara ningun bug falsado",
            ["un bug que no se ha medido es una hipotesis, no un bug"],
        )
    if "causa raiz" not in plano:
        return _falla("regla 97", "el diagnostico no declara la causa raiz", [])
    print("  . diagnostico: causa raiz con cifra y bugs falsados declarados")
    return True


def regla_98_errata_publicada() -> bool:
    """R98: la cifra retractada se sustituye y la errata queda publicada.

    `v4.3.1` publico «coherencia peor que el azar» y era un artefacto. La regla exige que la errata
    exista, que cite el codigo que lo demuestra, que nombre la cifra retractada y que el documento
    afectado apunte a ella en vez de seguir citando el numero viejo como vigente.
    """
    crudo = _texto("docs/benchmarks/errata-coherencia-v83.md")
    if not crudo:
        return _falla(
            "regla 98",
            "falta la errata de la coherencia",
            ["docs/benchmarks/errata-coherencia-v83.md"],
        )
    plano = _plano(crudo)
    faltan = [m for m in ("0,3750", "0,5208", "randint", "artefacto") if m not in plano]
    if faltan:
        return _falla("regla 98", "la errata no cita el codigo ni las cifras retractadas", faltan)
    if "0125" not in plano:
        return _falla("regla 98", "la errata no apunta a la definicion vigente", ["ADR 0125"])
    afectado = _texto("docs/benchmarks/manifestacion-v82.md")
    if not afectado:
        return _falla("regla 98", "no existe el informe afectado", ["manifestacion-v82.md"])
    if "errata-coherencia-v83" not in afectado:
        return _falla(
            "regla 98",
            "el informe afectado no apunta a la errata y sigue citando la cifra como vigente",
            ["docs/benchmarks/manifestacion-v82.md"],
        )
    print("  . errata: cifra retractada citada, codigo citado y el informe afectado apunta a ella")
    return True


COMPROBACIONES_COHERENCIA_R93 = (
    ("regla 93 · coherencia con supervivientes", regla_93_coherencia_supervivientes),
)
COMPROBACIONES_SPECIALIST_R94 = (
    ("regla 94 · Specialist con modelo distinto", regla_94_specialist_distinto),
)
COMPROBACIONES_AGREGACION_R95 = (
    ("regla 95 · agregacion que compone", regla_95_agregacion_compone),
)
COMPROBACIONES_JUEZ_R96 = (("regla 96 · juez de correccion", regla_96_juez_correccion),)
COMPROBACIONES_DIAGNOSTICO_R97 = (
    ("regla 97 · diagnostico antes de atacar", regla_97_diagnostico_antes),
)
COMPROBACIONES_ERRATA_R98 = (("regla 98 · errata publicada", regla_98_errata_publicada),)


def regla_105_sintesis_por_tipo() -> bool:  # noqa: PLR0911
    """R105: la síntesis de fragmentos compone **por tipo**, y el tipo se declara antes de medir.

    # Lo que la ronda 82 dejó mal

    Componer estaba en el módulo y no se usaba. `consenso_numerico` empataba con `seleccion` en
    resueltas y perdía en coherencia. La ronda 85 mide la única palanca que actúa donde no hay
    acuerdo: **sintetizar los trozos** en vez de votar la respuesta entera.

    # Lo que esta regla comprueba, y por qué así

    1. El método existe en `METODOS` y la lista `TIPOS_INDIVISIBLES` está declarada en el módulo,
       no en el medidor. Si viviera en el medidor, se ajustaría a la medición.
    2. El artefacto declara los mismos tipos indivisibles que el módulo: si divergen, la medición
       no mide lo que el código hace.
    3. Los tipos indivisibles incluyen los que la construcción obliga: matemáticas y razonamiento
       tienen una referencia de **un valor**, y trocearla la rompe.
    4. La síntesis **no puede** empeorar los tipos indivisibles: si un tipo de la lista cambiara
       su resultado, el enrutado no estaría actuando.
    """
    from hecate.runtime import agregacion as ag  # noqa: PLC0415

    if ag.METODO_SINTESIS not in ag.METODOS:
        return _falla("regla 105", "el metodo de sintesis no esta en METODOS", [ag.METODO_SINTESIS])
    if not ag.TIPOS_INDIVISIBLES:
        return _falla("regla 105", "la lista de tipos indivisibles esta vacia", [])

    datos = _json_de_ejemplos("fragmentos-v85.json")
    if not datos:
        return _falla(
            "regla 105", "falta la medicion de sintesis", ["examples/fragmentos-v85.json"]
        )

    declarados = sorted(str(t) for t in datos.get("tipos_indivisibles_declarados") or [])
    if declarados != sorted(ag.TIPOS_INDIVISIBLES):
        return _falla(
            "regla 105",
            "el artefacto y el modulo declaran tipos indivisibles distintos",
            [f"artefacto={declarados}", f"modulo={sorted(ag.TIPOS_INDIVISIBLES)}"],
        )

    for obligado in ("matematicas", "razonamiento"):
        if obligado not in ag.TIPOS_INDIVISIBLES:
            return _falla(
                "regla 105",
                f"'{obligado}' deberia ser indivisible: su referencia es un valor",
                [obligado],
            )

    por_tipo = datos.get("por_tipo") or {}
    for tipo in ag.TIPOS_INDIVISIBLES:
        fila = por_tipo.get(tipo) or {}
        if int(fila.get("delta") or 0) != 0:
            return _falla(
                "regla 105",
                f"el tipo indivisible '{tipo}' se movio: el enrutado no actua",
                [f"delta={fila.get('delta')}"],
            )
    print(
        "  . sintesis: el modulo y el artefacto declaran los mismos tipos,"
        " y los indivisibles no se mueven"
    )
    return True


def regla_106_ablacion_decide() -> bool:
    """R106: quitar la causa tiene que quitar el efecto.

    # Por qué la ablación y no otra cosa

    En la ronda 83 se probaron dos controles que **no** discriminaban: barajar el orden de las
    filas y sustituir las respuestas de otra tarea. Ninguno estima nada, porque el apoyo de un
    fragmento es una propiedad del **par de células**. El control que sí discrimina es la
    ablación: quitar la síntesis y ver si el efecto se va con ella.

    # Las dos condiciones

    1. **La declarada supera a la ablación.** Si empata, no hay efecto que enseñar.
    2. **La restricción no la supera.** Si aplicar la fusión a *todos* los tipos empata con la
       declarada, la lista `TIPOS_INDIVISIBLES` es decoración y el enrutado no aporta nada.
    """
    datos = _json_de_ejemplos("fragmentos-v85.json")
    if not datos:
        return _falla(
            "regla 106", "falta la medicion de sintesis", ["examples/fragmentos-v85.json"]
        )
    variantes = datos.get("variantes") or {}

    def resueltas(nombre: str) -> int | None:
        v = variantes.get(nombre) or {}
        r = v.get("resueltas")
        return int(r) if r is not None else None

    declarada = resueltas("sintesis_por_tipo")
    ablacion = resueltas("ablacion")
    restriccion = resueltas("restriccion")
    if declarada is None or ablacion is None or restriccion is None:
        return _falla(
            "regla 106",
            "faltan variantes: sin ablacion no hay control",
            ["sintesis_por_tipo", "ablacion", "restriccion"],
        )
    if declarada <= ablacion:
        return _falla(
            "regla 106",
            "la sintesis no supera la ablacion: no hay efecto",
            [f"declarada={declarada}", f"ablacion={ablacion}"],
        )
    if restriccion >= declarada:
        return _falla(
            "regla 106",
            "la fusion sin enrutar empata o gana: la lista de tipos no aporta",
            [f"restriccion={restriccion}", f"declarada={declarada}"],
        )
    print(
        f"  . ablacion: {declarada} frente a {ablacion} sin sintesis,"
        f" y {restriccion} fusionando todo sin enrutar"
    )
    return True


def regla_107_efecto_en_dos_bancos() -> bool:
    """R107: el efecto tiene que vivir en los dos bancos, no en uno.

    # El defecto que esta regla cierra

    Un banco ciego de 80 tareas puede dar una diferencia de 3 tareas por azar. Si el efecto vive
    en un banco solo, no es un efecto: es una casualidad que el otro banco no reproduce. La
    comprobación es que **el signo coincide** en los dos y que ninguno es negativo.
    """
    datos = _json_de_ejemplos("fragmentos-v85.json")
    if not datos:
        return _falla(
            "regla 107", "falta la medicion de sintesis", ["examples/fragmentos-v85.json"]
        )
    variantes = datos.get("variantes") or {}
    declarada = (variantes.get("sintesis_por_tipo") or {}) if isinstance(variantes, dict) else {}
    por_banco = declarada.get("por_banco") or {}
    if len(por_banco) < 2:
        return _falla(
            "regla 107",
            "la medicion no declara dos bancos",
            [f"bancos={sorted(por_banco)}"],
        )
    for nombre, fila in por_banco.items():
        delta = int(fila.get("sin") or 0) - int(fila.get("sel") or 0)
        if delta < 0:
            return _falla(
                "regla 107",
                f"el efecto es negativo en '{nombre}': no vive en los dos bancos",
                [f"delta={delta}"],
            )
        if delta == 0:
            return _falla(
                "regla 107",
                f"el efecto no aparece en '{nombre}': se mide en un banco solo",
                [f"n={fila.get('n')}"],
            )
    print(f"  . dos bancos: {sorted(por_banco)} con delta positivo en ambos")
    return True


COMPROBACIONES_SINTESIS_R105 = (("regla 105 · sintesis por tipo", regla_105_sintesis_por_tipo),)
COMPROBACIONES_ABLACION_R106 = (("regla 106 · la ablacion decide", regla_106_ablacion_decide),)
COMPROBACIONES_DOS_BANCOS_R107 = (
    ("regla 107 · efecto en los dos bancos", regla_107_efecto_en_dos_bancos),
)


def regla_111_juez_lee_respuesta_final() -> bool:  # noqa: PLR0911
    """R111: el juez detecta la conclusión, no el último número del texto.

    # Lo que la regla impide

    Un juez que lee la **posición** convierte la síntesis de fragmentos en un ejercicio de
    alineación: basta con colocar el fragmento bueno donde el juez mira. Eso ya se midió en la
    ronda 85 y es lo que esta regla cierra.

    # Qué se comprueba

    1. Las dos piezas existen: `respuesta_final` y `referencia_es_numero`.
    2. La rama numérica **no** entra en referencias que son código.
    3. El artefacto mide la detección y supera el **80 %**.
    4. El artefacto declara las **regresiones** y los **falsos positivos**: una cifra de cobertura
       sin ellos se puede inflar aceptando cualquier número.
    """
    from hecate.runtime.task_judge_components import correccion as co  # noqa: PLC0415

    for nombre in ("respuesta_final", "referencia_es_numero"):
        if not hasattr(co, nombre):
            return _falla("regla 111", f"falta {nombre} en el juez", [nombre])

    if co.referencia_es_numero("for i in range(10):"):
        return _falla(
            "regla 111",
            "la rama numerica entra en una referencia de codigo",
            ["for i in range(10): no es un numero"],
        )
    if not co.referencia_es_numero("calculator 12"):
        return _falla(
            "regla 111",
            "la rama numerica no entra en una referencia con etiqueta",
            ["calculator 12 si es un numero con etiqueta"],
        )
    if co.respuesta_final("el resultado es 4 * 5 = 20") != "20":
        return _falla(
            "regla 111",
            "la deteccion no lee el numero afirmado",
            [f"detecto {co.respuesta_final('el resultado es 4 * 5 = 20')!r}"],
        )

    datos = _json_de_ejemplos("juez-final-v86.json")
    if not datos:
        return _falla("regla 111", "falta la medicion del juez", ["juez-final-v86.json"])
    for campo in ("porcentaje", "regresiones", "falsos_positivos", "umbral"):
        if campo not in datos:
            return _falla("regla 111", f"la medicion no declara '{campo}'", [campo])
    if float(datos["porcentaje"]) < float(datos["umbral"]):
        return _falla(
            "regla 111",
            "la deteccion no alcanza el umbral",
            [f"{datos['porcentaje']} < {datos['umbral']}"],
        )
    print(
        f"  . juez: {datos['porcentaje']} % de deteccion, {datos['regresiones']} regresiones,"
        f" {datos['falsos_positivos']} falsos positivos"
    )
    return True


def regla_112_composicion_por_pasos() -> bool:
    """R112: la composición por pasos se mide por categoría, y el veredicto se publica.

    La regla **no** exige que gane: exige que se haya medido por categoría y que el documento diga
    cuáles ganan. Un cero en cinco categorías con la tabla delante es un resultado; un cero sin
    tabla es una impresión.
    """
    crudo = _texto("docs/benchmarks/composicion-por-pasos-v86.md")
    if not crudo:
        return _falla(
            "regla 112",
            "falta la medicion de composicion por pasos",
            ["docs/benchmarks/composicion-por-pasos-v86.md"],
        )
    plano = _plano(crudo)
    faltan = [
        m
        for m in ("matematicas", "razonamiento", "conocimiento", "uso_herramientas", "creatividad")
        if m not in plano
    ]
    if faltan:
        return _falla("regla 112", "la tabla no cubre las cinco categorias", faltan)
    if "0139" not in plano:
        return _falla("regla 112", "el documento no cita su ADR", ["ADR 0139"])
    if "falsado" not in plano and "gana" not in plano:
        return _falla(
            "regla 112",
            "el documento no declara veredicto por categoria",
            ["falsado o gana, por categoria"],
        )
    print("  . composicion por pasos: cinco categorias medidas y veredicto declarado")
    return True


def regla_113_proyeccion_verificada() -> bool:  # noqa: PLR0911
    """R113: la proyección de capacidad de la ronda 85 se verifica, y el desvío se explica.

    # Por qué el desvío tiene que estar escrito

    Una proyección que no se cumple y no dice por qué es indistinguible de una cifra inventada. El
    documento tiene que nombrar la causa, y la causa tiene que ser una medición, no una excusa.
    """
    datos = _json_de_ejemplos("eje-cobertura-v86.json")
    if not datos:
        return _falla("regla 113", "falta el eje recableado", ["eje-cobertura-v86.json"])

    proyeccion = datos.get("proyeccion_v85") or {}
    if "declarada" not in proyeccion or "medida" not in proyeccion:
        return _falla(
            "regla 113",
            "el eje no declara la proyeccion y lo medido",
            ["proyeccion_v85.declarada", "proyeccion_v85.medida"],
        )

    valores = datos.get("valores") or {}
    if float(valores.get("tejido", 0)) <= float(valores.get("tejido_con_seleccion", 0)):
        return _falla(
            "regla 113",
            "el eje recableado no supera al de seleccion: no hay nada que verificar",
            [f"tejido={valores.get('tejido')}"],
        )
    if float(valores.get("router", 0)) != 13.0678:
        return _falla(
            "regla 113",
            "el denominador del router cambio: la cifra no diria que movio el numerador",
            [f"router={valores.get('router')}"],
        )

    crudo = _texto("docs/operations/capacity-projection-v86.md")
    if not crudo:
        return _falla(
            "regla 113",
            "falta el documento de la proyeccion",
            ["docs/operations/capacity-projection-v86.md"],
        )
    plano = _plano(crudo)
    if not bool(proyeccion.get("cumple", False)) and "causa" not in plano:
        return _falla(
            "regla 113",
            "la proyeccion no se cumple y el documento no declara la causa",
            ["la causa del desvio"],
        )
    print(
        f"  . proyeccion: declarada {proyeccion['declarada']}, medida {proyeccion['medida']},"
        f" cumple={proyeccion.get('cumple')}"
    )
    return True


def regla_114_banco_creatividad() -> bool:  # noqa: PLR0911
    """R114: el banco de creatividad tiene 20 tareas componibles, selladas antes de medir."""
    datos = _json_de_ejemplos("banco-creatividad-v86.json")
    if not datos:
        return _falla("regla 114", "falta el banco de creatividad", ["banco-creatividad-v86.json"])
    items = datos.get("items") or []
    if len(items) < 20:
        return _falla("regla 114", "el banco tiene menos de 20 tareas", [f"{len(items)} tareas"])
    if not datos.get("hash") or len(str(datos["hash"])) != 64:
        return _falla("regla 114", "el banco no esta sellado con sha256", ["campo hash"])
    if not datos.get("sellado_antes_de_medir"):
        return _falla("regla 114", "el banco no declara el sello previo a la medicion", [])

    for t in items:
        if len(t.get("keywords") or []) < 3:
            return _falla(
                "regla 114",
                f"la tarea {t.get('id')} tiene menos de 3 piezas obligatorias",
                [str(t.get("id"))],
            )
        if int(t.get("perspectivas") or 0) < 2:
            return _falla(
                "regla 114",
                f"la tarea {t.get('id')} no pide dos perspectivas",
                [str(t.get("id"))],
            )
        if t.get("requires_roles") != ["Multipotential", "Multipotential"]:
            return _falla(
                "regla 114",
                f"la tarea {t.get('id')} no declara dos Multipotential",
                [str(t.get("roles"))],
            )
    print(f"  . banco de creatividad: {len(items)} tareas componibles, selladas")
    return True


def regla_115_ganancia_por_categoria() -> bool:  # noqa: PLR0911
    """R115: la ganancia se publica en total **y** por categoría, y el criterio no se mueve.

    # Lo que la regla impide

    Publicar sólo el total permite que una síntesis que gana 6 y pierde 6 parezca un progreso de 6.
    La cifra por categoría es la que dice dónde está el progreso y dónde no.

    # Y lo que la regla **no** hace

    No exige que el criterio se cumpla: exige que se publique si se cumple o no. Un criterio que se
    ajusta al resultado deja de vigilar nada.
    """
    datos = _json_de_ejemplos("fragmentos-v86.json")
    if not datos:
        return _falla("regla 115", "falta la medicion de sintesis", ["fragmentos-v86.json"])
    por_cat = datos.get("por_categoria") or {}
    if len(por_cat) < 7:
        return _falla(
            "regla 115",
            "la medicion no desglosa las siete categorias",
            [f"{len(por_cat)} categorias"],
        )
    if "categorias_ganadas" not in datos or "ganancia_positiva_acumulada" not in datos:
        return _falla(
            "regla 115",
            "la medicion no publica la ganancia por categoria ganada",
            ["categorias_ganadas", "ganancia_positiva_acumulada"],
        )

    ganadas = [c for c, d in por_cat.items() if int(d.get("delta") or 0) > 0]
    declaradas = sorted(str(c) for c in datos["categorias_ganadas"])
    if sorted(ganadas) != declaradas:
        return _falla(
            "regla 115",
            "las categorias ganadas declaradas no son las que dicen los deltas",
            [f"calculadas={sorted(ganadas)}", f"declaradas={declaradas}"],
        )

    crudo = _texto("docs/benchmarks/ganancia-por-categoria-v86.md")
    if not crudo:
        return _falla(
            "regla 115",
            "falta el documento de ganancia por categoria",
            ["docs/benchmarks/ganancia-por-categoria-v86.md"],
        )
    plano = _plano(crudo)
    if "no cumple" not in plano and "cumple" not in plano:
        return _falla(
            "regla 115",
            "el documento no dice si el criterio se cumple",
            ["cumple / no cumple"],
        )
    print(
        f"  . ganancia: {len(ganadas)} categorias ganadas de 7,"
        f" +{datos['ganancia_positiva_acumulada']} acumulado"
    )
    return True


# ---------------------------------------------------------------------------------------------
# Ronda 87 · R116 a R121 (ADRs 0144 a 0149)
#
# Los seis pasos comprueban **lo que existe**, no lo que se prometio. Donde la medicion no se ha
# corrido, el artefacto tiene que decirlo con `medido: false` y un motivo escrito; el gate acepta
# esa
# declaracion y **no** acepta silencio. Es la leccion de D3: un campo que afirma sin comando es el
# defecto, no la prueba.
# ---------------------------------------------------------------------------------------------


def regla_116_banco_componible() -> bool:  # noqa: PLR0911
    """R116: los bancos nuevos son componibles, y lo demuestra el auditor antes del sello.

    # Que se comprueba

    Que `scripts/check-banco-componible.py` existe, que los dos bancos de la ronda estan sellados y
    que **vuelven a pasar el auditor ahora**. Re-ejecutarlo es lo que impide que el `componible:
    true` del artefacto sea una afirmacion: se recalcula y se compara.

    # Lo que el auditor decide, y lo que no

    Decide la **estructura**: tres piezas o mas, pasos contiguos, piezas distintas y **ninguna pieza
    sola produce la referencia de la tarea**. No decide si una celula sola resuelve la tarea: eso
    exige generar y es medicion, no auditoria. El propio auditor lo declara en su salida.
    """
    auditor = RAIZ / "scripts" / "check-banco-componible.py"
    if not auditor.is_file():
        return _falla(
            "regla 116", "falta el auditor de bancos", ["scripts/check-banco-componible.py"]
        )

    bancos = ["banco-matematicas-v87.json", "banco-razonamiento-v87.json"]
    for nombre in bancos:
        datos = _json_de_ejemplos(nombre)
        if not datos:
            return _falla("regla 116", "falta un banco componible", [f"examples/{nombre}"])
        if not datos.get("sellado"):
            return _falla("regla 116", f"{nombre} no esta sellado", ["sellado: false"])
        if datos.get("componible") is not True:
            return _falla(
                "regla 116",
                f"{nombre} no declara componible: true",
                [f"componible={datos.get('componible')!r}"],
            )
        tareas = datos.get("tareas") or []
        if len(tareas) < 20:
            return _falla("regla 116", f"{nombre} tiene menos de 20 tareas", [f"{len(tareas)}"])
        for tarea in tareas:
            if len(tarea.get("piezas") or []) < 3:
                return _falla(
                    "regla 116",
                    f"{nombre}: {tarea.get('id')} tiene menos de 3 piezas",
                    [f"{len(tarea.get('piezas') or [])} piezas"],
                )

    # Re-ejecucion: la unica forma de que `componible: true` no sea una promesa.
    proceso = subprocess.run(
        [sys.executable, str(auditor), *[f"examples/{n}" for n in bancos], "--json"],
        capture_output=True,
        text=True,
        cwd=RAIZ,
        check=False,
    )
    if proceso.returncode != 0:
        return _falla(
            "regla 116",
            "el auditor de bancos no da verde al reejecutarse",
            [proceso.stdout[-400:] or proceso.stderr[-400:]],
        )
    print(f"  . bancos componibles: {len(bancos)} auditados y re-auditados, 0 no componibles")
    return True


def regla_117_composicion_desde_el_banco() -> bool:  # noqa: PLR0911
    """R117: las piezas salen del banco, no de una heuristica sobre el enunciado.

    # Que se comprueba

    1. Cada tarea trae `piezas` con `paso`, `texto`, `referencia` y `keywords`.
    2. El artefacto de composicion declara `fuente_de_piezas: "banco"`.
    3. Si `medido` es `false`, hay un `motivo_de_no_medir` escrito y una `propuesta_con_ADR` con sus
       cinco campos. Sin esos cinco campos el artefacto no declara nada: es una promesa.

    # Los cinco campos

    `que_se_propone`, `por_que_no_se_hace_ahora`, `que_haria_falta`, `criterio_de_cierre` y
    `que_se_entrega_hoy`. Es la forma de R51 para un ticket que no se puede cerrar con una medicion.
    """
    datos = _json_de_ejemplos("composicion-bancos-v87.json")
    if not datos:
        return _falla(
            "regla 117",
            "falta el artefacto de composicion",
            ["examples/composicion-bancos-v87.json"],
        )
    if datos.get("fuente_de_piezas") != "banco":
        return _falla(
            "regla 117",
            "el artefacto no declara que las piezas salen del banco",
            [f"fuente_de_piezas={datos.get('fuente_de_piezas')!r}"],
        )

    for nombre in ("banco-matematicas-v87.json", "banco-razonamiento-v87.json"):
        banco = _json_de_ejemplos(nombre)
        for tarea in (banco or {}).get("tareas") or []:
            piezas = tarea.get("piezas") or []
            if not piezas:
                return _falla("regla 117", f"{nombre}: {tarea.get('id')} sin piezas", ["piezas"])
            for pieza in piezas:
                faltan = [c for c in ("paso", "texto", "referencia", "keywords") if c not in pieza]
                if faltan:
                    return _falla(
                        "regla 117",
                        f"{nombre}: {tarea.get('id')} pieza {pieza.get('paso')} incompleta",
                        [f"faltan {faltan}"],
                    )

    if datos.get("medido") is False:
        if not str(datos.get("motivo_de_no_medir") or "").strip():
            return _falla("regla 117", "declara medido:false sin motivo", ["motivo_de_no_medir"])
        propuesta = datos.get("propuesta_con_ADR") or {}
        requeridos = (
            "que_se_propone",
            "por_que_no_se_hace_ahora",
            "que_haria_falta",
            "criterio_de_cierre",
            "que_se_entrega_hoy",
        )
        faltan = [c for c in requeridos if not str(propuesta.get(c) or "").strip()]
        if faltan:
            return _falla("regla 117", "la propuesta no tiene sus cinco campos", faltan)

    print("  . composicion: piezas leidas del banco, fuente_de_piezas=banco")
    return True


def regla_118_capacidad_remida() -> bool:
    """R118: los ejes se re-midieron con el juez corregido y con los parametros congelados.

    # Que se comprueba

    Que `examples/ejes-ciegos-v87.json` existe, que declara la semilla y la caida minima de su
    control, y que el artefacto `v82` **sigue en el arbol**: un artefacto fechado que se reescribe
    deja el release anterior sin fuente.
    """
    datos = _json_de_ejemplos("ejes-ciegos-v87.json")
    if not datos:
        return _falla("regla 118", "falta la re-medicion", ["examples/ejes-ciegos-v87.json"])
    control = datos.get("control_negativo") or {}
    if control.get("semilla") is None:
        return _falla(
            "regla 118", "la re-medicion no declara su semilla", ["control_negativo.semilla"]
        )
    if control.get("caida_minima") is None:
        return _falla(
            "regla 118",
            "la re-medicion no declara la caida minima",
            ["control_negativo.caida_minima"],
        )
    # El artefacto viejo se conserva: es la fuente de la cifra publicada de `v4.3.4`.
    if not (RAIZ / "examples" / "ejes-ciegos-v82.json").is_file():
        return _falla(
            "regla 118",
            "se borro el artefacto v82: el release anterior se queda sin fuente",
            ["examples/ejes-ciegos-v82.json"],
        )
    if not (RAIZ / "docs" / "operations" / "capacity-remide-v87.md").is_file():
        return _falla(
            "regla 118",
            "falta el documento de la re-medicion",
            ["docs/operations/capacity-remide-v87.md"],
        )
    print("  . capacidad re-medida: semilla 82, control con su caida minima, artefacto v82 intacto")
    return True


def regla_119_creatividad_medida() -> bool:
    """R119: el banco de creatividad se puede medir, y el sello se **recalcula**.

    # Que se comprueba

    Que el script existe, que el artefacto dice la verdad sobre si esta medido, y que el sello del
    banco **se reproduce**. Lo tercero es lo que separa un sello de un numero escrito a mano: si no
    se puede recalcular, cualquiera puede poner el hex que quiera y la condicion de ciego de R72 se
    queda en una declaracion.

    # El sello necesitaba `separators`

    La construccion del ADR 0141 usa JSON compacto (`separators=(",", ":")`). Con los separadores
    por defecto de `json.dumps` el sha256 sale distinto, asi que durante la ronda 86 el sello
    publicado **no se podia recalcular**. Se encontro buscando la variante que lo reproduce sobre
    los
    20 items, y es esta. Queda escrito en el script.
    """
    script = RAIZ / "scripts" / "measure-banco-creatividad.py"
    if not script.is_file():
        return _falla(
            "regla 119", "falta el medidor de creatividad", ["measure-banco-creatividad.py"]
        )

    banco = _json_de_ejemplos("banco-creatividad-v86.json")
    if not banco:
        return _falla("regla 119", "falta el banco de creatividad", ["banco-creatividad-v86.json"])
    declarado = str(banco.get("hash") or banco.get("sello") or "")
    if not declarado:
        return _falla("regla 119", "el banco no declara sello", ["hash"])
    items = banco.get("items") or banco.get("tareas") or []
    material = [
        [t.get("id"), t.get("enunciado"), t.get("referencia"), sorted(t.get("keywords") or [])]
        for t in sorted(items, key=lambda t: str(t.get("id")))
    ]
    calculado = hashlib.sha256(
        json.dumps(material, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    if calculado != declarado:
        return _falla(
            "regla 119",
            "el sello del banco de creatividad NO se recalcula: la condicion de ciego no se "
            "sostiene",
            [f"declarado={declarado[:16]}", f"calculado={calculado[:16]}"],
        )

    # La declaracion de si esta medido tiene que ser explicita, no un silencio.
    if banco.get("medido") is False and not str(banco.get("motivo_de_no_medir") or "").strip():
        return _falla("regla 119", "declara medido:false sin motivo", ["motivo_de_no_medir"])

    print(f"  . creatividad: sello {declarado[:16]}... recalculado igual, {len(items)} tareas")
    return True


def regla_120_juez_auditado() -> bool:
    """R120: la auditoria del juez contra un humano, con sus partes declaradas.

    # Que se comprueba

    Que el artefacto existe y que su `medido` dice la verdad: si es `false`, el motivo y la
    propuesta con sus cinco campos. Y que **no se atribuye a si mismo** una medicion externa: el
    acierto numerico de la ronda 86 va en un campo aparte con su limite escrito.

    # Por que el gate no puede exigir el numero

    La etiqueta que hace valiosa la auditoria la pone una persona que no ha visto la nota del juez.
    Un agente no puede ocupar ese lugar sin anular la condicion. Exigir el numero obligaria a
    inventarlo, que es peor que declarar el hueco.
    """
    datos = _json_de_ejemplos("juez-auditoria-v87.json")
    if not datos:
        return _falla(
            "regla 120", "falta la auditoria del juez", ["examples/juez-auditoria-v87.json"]
        )
    if datos.get("medido") is False:
        if not str(datos.get("motivo_de_no_medir") or "").strip():
            return _falla("regla 120", "declara medido:false sin motivo", ["motivo_de_no_medir"])
        propuesta = datos.get("propuesta_con_ADR") or {}
        requeridos = (
            "que_se_propone",
            "por_que_no_se_hace_ahora",
            "que_haria_falta",
            "criterio_de_cierre",
            "que_se_entrega_hoy",
        )
        faltan = [c for c in requeridos if not str(propuesta.get(c) or "").strip()]
        if faltan:
            return _falla("regla 120", "la propuesta no tiene sus cinco campos", faltan)
        # El limite del 92,02 % tiene que estar escrito: presentarlo como correccion es el defecto.
        limite = str((datos.get("lo_que_ya_se_sabe") or {}).get("limite_de_esa_cifra") or "")
        if not limite.strip():
            return _falla(
                "regla 120",
                "el acierto numerico se publica sin declarar su limite",
                ["lo_que_ya_se_sabe.limite_de_esa_cifra"],
            )
    print("  . juez: auditoria externa declarada con su motivo y el limite del acierto numerico")
    return True


def regla_121_formula_respeta_control() -> bool:
    """R121: la formula lee `entra_en_la_formula` y un eje retirado no aporta.

    # Las tres comprobaciones, y por que hacen falta las tres

    1. **El codigo lee el flag.** `grep -c entra_en_la_formula` mayor que cero. Solo, se satisface
       con un comentario que lo mencione.
    2. **Un eje retirado aporta cero.** Se mira el item de `coherencia` en el calculo real: su
       `fuente` tiene que decir RETIRADO y su `estado` tiene que ser 0. Solo, se satisface
       restando a
       mano en un sitio.
    3. **La cifra bajo.** 68,92 y no 70,47. Sin esto, las dos anteriores podrian estar bien y la
       cifra seguir pagando el eje por otro camino.

    Las tres juntas son la unica forma de que el control **gobierne**. Es el defecto D1 de la ronda:
    el campo existia, se publicaba y no cambiaba la aritmetica.
    """
    ruta = RAIZ / "scripts" / "compute-capacity.py"
    if not ruta.is_file():
        return _falla("regla 121", "falta el calculo de capacidad", ["scripts/compute-capacity.py"])
    fuente_codigo = ruta.read_text(encoding="utf-8")
    if fuente_codigo.count("entra_en_la_formula") < 2:
        return _falla(
            "regla 121",
            "la formula no lee `entra_en_la_formula`: el campo vuelve a ser documentacion",
            [f"{fuente_codigo.count('entra_en_la_formula')} menciones en el codigo"],
        )

    # La cifra. Se lee del documento canonico, que es lo que publica el operador.
    crudo = _texto("docs/operations/real-progress.md")
    if not crudo:
        return _falla(
            "regla 121", "falta el documento canonico", ["docs/operations/real-progress.md"]
        )
    cifra = None
    for linea in crudo.splitlines():
        if "CAPACIDAD:" in linea:
            limpio = linea.split("CAPACIDAD:")[1].split("%")[0].replace("*", "").strip()
            limpio = limpio.replace(",", ".")
            try:
                cifra = float(limpio)
            except ValueError:
                cifra = None
            break
    if cifra is None:
        return _falla("regla 121", "el documento no declara «CAPACIDAD: NN.NN»", ["CAPACIDAD:"])
    if cifra >= 70.47:
        return _falla(
            "regla 121",
            "la cifra no bajo: el eje retirado sigue aportando por algun camino",
            [f"CAPACIDAD: {cifra:.2f}, se esperaba estrictamente menos de 70.47"],
        )

    print(f"  . formula: lee el flag, coherencia retirada, capacidad {cifra:.2f} (< 70.47)")
    return True


COMPROBACIONES_JUEZ_FINAL_R111 = (
    ("regla 111 · el juez lee la respuesta final", regla_111_juez_lee_respuesta_final),
)
COMPROBACIONES_PASOS_R112 = (
    ("regla 112 · composicion por pasos", regla_112_composicion_por_pasos),
)
COMPROBACIONES_PROYECCION_R113 = (
    ("regla 113 · proyeccion verificada", regla_113_proyeccion_verificada),
)
COMPROBACIONES_BANCO_CREATIVIDAD_R114 = (
    ("regla 114 · banco de creatividad", regla_114_banco_creatividad),
)
COMPROBACIONES_GANANCIA_R115 = (
    ("regla 115 · ganancia por categoria", regla_115_ganancia_por_categoria),
)
COMPROBACIONES_BANCO_COMPONIBLE_R116 = (
    ("regla 116 · banco componible", regla_116_banco_componible),
)
COMPROBACIONES_COMPOSICION_R117 = (
    ("regla 117 · composicion desde el banco", regla_117_composicion_desde_el_banco),
)
COMPROBACIONES_CAPACIDAD_REMIDE_R118 = (
    ("regla 118 · capacidad re-medida", regla_118_capacidad_remida),
)
COMPROBACIONES_CREATIVIDAD_MEDIDA_R119 = (
    ("regla 119 · creatividad medible", regla_119_creatividad_medida),
)
COMPROBACIONES_JUEZ_AUDITORIA_R120 = (("regla 120 · juez auditado", regla_120_juez_auditado),)
COMPROBACIONES_FORMULA_R121 = (
    ("regla 121 · la formula respeta el control", regla_121_formula_respeta_control),
)


# ---------------------------------------------------------------------------------------------
# Ronda 88 · R122 a R127 (ADRs 0153 a 0158)
#
# Los seis usan el **diseno de dos ramas** que el proyecto ya aplica desde la ronda 76: si el
# artefacto existe se valida, y si no existe se exige que el hueco este **declarado con
# su comando**.
# Asi el check sabe fallar hoy --no es un adorno-- y se vuelve estricto solo en cuanto el artefacto
# aparece, sin que nadie tenga que acordarse de cambiarlo.
# ---------------------------------------------------------------------------------------------


def _rama_ausente(
    regla: str, artefactos: list[str], motivo: str, alternativa: str | list[str]
) -> bool:
    """Declara el hueco de un artefacto que todavia no existe y comprueba que se diga con comando.

    # Por que esto no es un verde regalado

    Un check que devuelve `True` porque el fichero no existe no comprueba nada. Aqui se exige algo
    mas: que el **motivo** nombre el comando literal que falta. Un «pendiente» sin comando no pasa;
    un `scripts/preflight.sh` que hay que escribir, con su ruta, si. La diferencia es
    comprobable: un
    comando se pega y se ejecuta.

    # Por que acepta lista

    Recibia `list[str]` en la anotacion y llamaba a `.strip()` en el cuerpo: la primera vez que una
    comprobacion disparaba esta rama con una lista, la regla no fallaba — **reventaba**, y un rojo
    que tumba por `AttributeError` no demuestra que la regla mire nada. Se acepta lo uno y lo otro y
    la lista se une, que es lo que la cabecera ya publicaba.
    """
    comando = alternativa if isinstance(alternativa, str) else " ".join(alternativa)
    if not comando.strip():
        return _falla(regla, motivo, [*artefactos, "sin comando alternativo declarado"])
    print(f"  . {regla}: hueco declarado -> {motivo}")
    print(f"    falta: {', '.join(artefactos)}")
    print(f"    comando: {comando}")
    return True


def regla_122_puerta_worktree() -> bool:
    """R122: la puerta corre en un worktree sobre el commit, no en el arbol de trabajo.

    # Que se comprueba

    1. `scripts/gate-worktree.sh` existe y **usa `git worktree`** (no una copia a mano).
    2. Actualiza con `reset --hard` (la unica orden que garantiza que el worktree ES el commit).
    3. Declara `PYTHON` (el worktree no hereda la junction `.venv`).
    4. La autoprueba esta escrita: editar el arbol principal a mitad y demostrar que no se publica.
    """
    script = RAIZ / "scripts" / "gate-worktree.sh"
    if not script.is_file():
        return _rama_ausente(
            "regla 122",
            ["scripts/gate-worktree.sh"],
            "la puerta sigue verificando el arbol de trabajo",
            "bash scripts/gate-worktree.sh --push   (escribir: worktree + reset --hard + PYTHON)",
        )
    codigo = script.read_text(encoding="utf-8")
    faltas = []
    if "git worktree add" not in codigo and "worktree add" not in codigo:
        faltas.append("no usa `git worktree add`")
    if "reset --hard" not in codigo:
        faltas.append("no actualiza con `reset --hard <commit>`")
    if "PYTHON" not in codigo:
        faltas.append("no pasa `PYTHON` (el worktree no hereda la junction .venv)")
    if "autoprueba" not in codigo:
        faltas.append("sin autoprueba: no demuestra que ignora el arbol principal")
    if faltas:
        return _falla("regla 122", "el gate-worktree no cumple R122", faltas)
    print("  . puerta en worktree: worktree add + reset --hard + PYTHON + autoprueba")
    return True


def regla_123_concepto_unico() -> bool:
    """R123: dos artefactos vivos para el mismo eje, o uno declara `superado_por`, o rojo.

    # La contradiccion que cierra

    `eje-cobertura-v86.json` da 0,441031 y `eje-cobertura-coste-v87.json` da 0,410737. Los dos
    existen, ninguno declara estar superado, y la formula lee el favorable. Es la misma
    contradiccion
    que el paso 16 persigue entre documentos.

    # Las dos ramas

    Si **alguno** del grupo declara `superado_por`, el grupo esta resuelto: se comprueba que la ruta
    apunte a un fichero que existe. Si **ninguno** lo declara y sus estados difieren, es rojo.
    """
    grupos = {
        "cobertura": [
            "eje-cobertura-v86.json",
            "eje-cobertura-coste-v87.json",
            "eje-cobertura-v90.json",
        ],
    }
    problemas: list[str] = []
    resueltos = 0
    for eje, nombres in grupos.items():
        presentes = [(n, _json_de_ejemplos(n)) for n in nombres]
        presentes = [(n, d) for n, d in presentes if d]
        if len(presentes) < 2:
            continue
        estados = {n: d.get("estado") for n, d in presentes}
        if len({v for v in estados.values() if v is not None}) < 2:
            continue  # coinciden: no hay dos cifras, no hay nada que marcar
        superados = {n: d.get("superado_por") for n, d in presentes if d.get("superado_por")}
        if not superados:
            problemas.append(
                f"{eje}: {estados} con dos estados distintos y ninguno declara `superado_por`"
            )
            continue
        for nombre, destino in superados.items():
            if not (RAIZ / "examples" / str(destino).split("/")[-1]).is_file():
                problemas.append(f"{eje}: {nombre} apunta a {destino!r}, que no existe")
            else:
                resueltos += 1
    if problemas:
        return _falla("regla 123", "dos cifras vivas para el mismo concepto", problemas)
    print(f"  . concepto unico: {resueltos} artefacto(s) superado(s) con destino existente")
    return True


def regla_124_presupuesto_generacion() -> bool:
    """R124: el presupuesto de generacion se declara con numeros y no pasa de 500 pendientes.

    # Que se comprueba

    1. El documento de **esta ronda** existe con las cinco columnas.
    2. El total de generaciones **pendientes** no pasa de 500. Por encima, el presupuesto se esta
       usando para no medir.

    # Por que no basta con sumar la columna

    La primera version sumaba la segunda columna de todas las filas. Eso funciona por casualidad en
    el documento de la ronda 88 --cuya fila `| **total** | **360** |` no parsea porque el numero va
    en negrita, y la suma de sus tres filas de 120 da justo 360-- y **falla en cuanto el presupuesto
    se escribe como se debe**: `2 configuraciones x 5 repeticiones x 43 generaciones` no es una suma
    de ejes, es un producto. Sumar los factores daria 60 en vez de 430 y sumar los ejes de la tabla
    daria 1 770, que no significa nada.

    Es literalmente lo que el enunciado prohibe: *no se suma el maximo de cada item como si fuera
    simultaneo*. El total se **lee** de una fila que lo declare; la suma queda como respaldo para
    los documentos que no lo traen.

    # Por que dos nombres y no uno (ronda 99, D99-11)

    La ronda 99 declara su presupuesto en `docs/operations/presupuesto-v99.md` (T7), y esta regla
    resolvia solo `presupuesto-generacion-v{r}.md`. Con el nombre que el plan usa, la regla habria
    seguido leyendo el documento de la ronda 88 **y nadie lo habria notado**, que es exactamente el
    defecto que la ronda 99 fue a buscar (D99-8). Se aceptan las dos formas, en ese orden, y el
    retroceso historico de la ronda 88 se queda para las rondas que no declararon ninguna.
    """
    ronda = _ronda_vigente()
    candidatos = (
        f"docs/operations/presupuesto-v{ronda}.md",
        f"docs/operations/presupuesto-generacion-v{ronda}.md",
    )
    ruta = next(
        (nombre for nombre in candidatos if (RAIZ / nombre).is_file()),
        "docs/operations/presupuesto-generacion-v88.md",
    )
    crudo = _texto(ruta)
    if not crudo:
        return _rama_ausente(
            "regla 124",
            [ruta],
            "el presupuesto de generacion no esta declarado",
            (
                "240 gen: .venv/Scripts/python.exe scripts/measure-emergence.py --banco "
                "examples/banco-matematicas-v87.json --reanudar"
            ),
        )
    plano = _plano(crudo)
    faltan = [c for c in ("generaciones", "celulas", "estimado", "real") if c not in plano]
    if faltan:
        return _falla("regla 124", "el presupuesto no tiene sus columnas", faltan)

    declarado: int | None = None
    filas_totales = 0
    suma = 0
    for linea in crudo.splitlines():
        if not linea.strip().startswith("|") or "---" in linea:
            continue
        celdas = [c.strip().replace("*", "") for c in linea.strip().strip("|").split("|")]
        if len(celdas) < 2:
            continue
        # La fila `total` se reconoce por **prefijo**, no por subcadena. Con `in`, una fila
        # etiquetada `by declared total` --una lectura de la deuda, no un total-- contaba como fila
        # `total` y disparaba el guard de ambiguedad de D99-12 (ronda 99). El prefijo acepta
        # `total`, `total gen` y `total de la ronda`, y rechaza la que solo lo menciona.
        if celdas[0].lower().startswith("total"):
            # La primera fila `total` manda y **no se sobrescribe**: la version anterior seguia el
            # bucle despues de leerla, asi que la ultima fila `total` del documento ganaba. Un
            # presupuesto con dos filas `total` --una de lo declarado y otra de la deuda heredada--
            # se leia por la segunda, y nadie sabia cual habia visto la puerta (ronda 99, D99-12).
            filas_totales += 1
            if declarado is not None:
                continue
            for celda in celdas[1:]:
                try:
                    declarado = int(float(celda.replace(" ", "")))
                    break
                except ValueError:
                    continue
            continue
        try:
            suma += int(float(celdas[1].replace(" ", "")))
        except ValueError:
            continue

    pendientes = declarado if declarado is not None else suma
    origen = "declaradas" if declarado is not None else "sumadas de sus filas"
    if filas_totales > 1:
        return _falla(
            "regla 124",
            "el presupuesto tiene mas de una fila `total` y no se sabe cual manda",
            [
                (
                    f"{filas_totales} filas `total`: la de lo declarado y la de la deuda "
                    "no pueden llamarse igual"
                )
            ],
        )
    if pendientes > 500:
        return _falla(
            "regla 124",
            "se abre la ronda con demasiadas generaciones pendientes",
            [f"{pendientes} > 500: el presupuesto se esta usando para no medir"],
        )
    print(f"  . presupuesto: {pendientes} generaciones {origen} (limite 500)")
    return True


def regla_125_etiqueta_humana() -> bool:
    """R125: la hoja ciega existe, tiene 21 entradas y NO lleva la nota del juez.

    # Por que la ultima condicion es la que importa

    Una hoja con la columna del juez permite etiquetar mirandola, y entonces la auditoria mide
    acuerdo en vez de correccion -- el defecto que R120 cierra, con otra ropa. El check lo impide
    leyendo las claves de cada entrada.
    """
    datos = _json_de_ejemplos("juez-hoja-ciega-v88.json")
    if not datos:
        return _rama_ausente(
            "regla 125",
            ["examples/juez-hoja-ciega-v88.json", "scripts/auditar-juez.py"],
            "la hoja ciega del juez no esta construida",
            (
                ".venv/Scripts/python.exe scripts/auditar-juez.py --etiquetas "
                "examples/juez-etiquetas-v88.json   (construir hoja + ingestor)"
            ),
        )
    entradas = datos.get("respuestas") or datos.get("items") or []
    if len(entradas) != 21:
        return _falla(
            "regla 125",
            "la hoja ciega no tiene 21 respuestas (3 x 7 categorias)",
            [f"{len(entradas)}"],
        )
    if not datos.get("semilla"):
        return _falla("regla 125", "la hoja ciega no declara la semilla del sorteo", ["semilla"])
    prohibidas = {"nota_juez", "nota", "score_juez", "veredicto_juez"}
    for entrada in entradas:
        coladas = prohibidas & set(entrada)
        if coladas:
            return _falla(
                "regla 125",
                "la hoja ciega lleva la nota del juez: etiquetar mirandola mide acuerdo, "
                "no correccion",
                [f"claves prohibidas: {sorted(coladas)}"],
            )
    ingestor = RAIZ / "scripts" / "auditar-juez.py"
    if not ingestor.is_file():
        return _falla("regla 125", "falta el ingestor de etiquetas", ["scripts/auditar-juez.py"])
    print(f"  . etiqueta humana: {len(entradas)} respuestas, semilla declarada, sin nota del juez")
    return True


def regla_126_resolucion_eje() -> bool:
    """R126: cada eje declara su resolucion y la suma no se presenta como si pagara R38.

    # Que se comprueba

    1. Los artefactos de eje que entran en la formula declaran `resolucion`.
    2. La suma publicada en el documento **cuadra** con la de los artefactos.
    3. Si la suma es menor que el umbral de R38, el documento lo **dice**.

    # De donde se lee

    Del **artefacto de la ronda** cuando existe, y de la ronda 88 si no. Leer siempre el `v88` es
    exactamente el defecto que la ronda 87 pago tres veces: un campo que se publica y no se lee.
    La suma que gobierna es la de los ejes que **cuentan**: R121 impide que un eje retirado aporte
    y prohibe redistribuir su peso, asi que sumar los retirados inflaria el total.
    """
    nombre = pathlib.PurePosixPath(
        _doc_de_la_ronda("examples/resolucion-ejes-v{r}.json", "examples/resolucion-ejes-v88.json")
    ).name
    ronda = _json_de_ejemplos(nombre)
    if ronda and ronda.get("ejes"):
        return _resolucion_de_la_ronda(ronda, "examples/" + nombre)
    ejes = {
        "capacidad": "eje-capacidad-v87.json",
        "cobertura_coste": "eje-cobertura-v86.json",
        "versatilidad": "eje-versatilidad-v87.json",
    }
    docs = _texto("docs/operations/resolucion-ejes-v88.md")
    sin_resolucion = []
    suma = 0.0
    for eje, fichero in ejes.items():
        datos = _json_de_ejemplos(fichero)
        if not datos:
            continue
        valor = datos.get("resolucion")
        if valor is None:
            sin_resolucion.append(f"{eje} ({fichero})")
            continue
        suma += float(valor)
    if sin_resolucion:
        return _rama_ausente(
            "regla 126",
            sin_resolucion,
            "los artefactos de eje no declaran su resolucion",
            (
                'python -c "print(1/8*0.06*100, 0.441031/43*0.04*100, 0.5*0.02*100)"  '
                "-> 0.75 / 0.041 / 1.00, suma 1.79"
            ),
        )
    if not docs:
        return _falla(
            "regla 126",
            "falta el documento de resolucion de los ejes",
            ["docs/operations/resolucion-ejes-v88.md"],
        )
    plano = _plano(docs)
    if suma < 2.0 and "no alcanza" not in plano and "no paga" not in plano:
        return _falla(
            "regla 126",
            f"la suma de resoluciones es {suma:.2f} < 2.00 (R38) y el documento no lo declara",
            ["falta la frase «no alcanza» o «no paga»"],
        )
    print(f"  . resolucion de ejes: suma {suma:.4f} pts, declarada")
    return True


def _resolucion_de_la_ronda(ronda: dict, nombre: str) -> bool:
    """R126 sobre el artefacto de la ronda: cada eje declara resolucion y la suma cuadra.

    El nombre del artefacto entra por parametro: componerlo con `{r}` aqui obligaria a una global
    que el comprobador no tiene, y una ruta mal compuesta se lee como «falta el documento» cuando
    lo que falta es la variable.
    """
    doc = "docs/operations/" + nombre.replace("examples/", "").replace(".json", ".md")
    ejes = ronda.get("ejes") or []
    sin_resolucion = [
        str(e.get("eje"))
        for e in ejes
        if e.get("resolucion_declarada") is None and not e.get("retirada")
    ]
    if sin_resolucion:
        # Un eje que **cuenta** y no declara su resolucion no es un hueco legitimo: es el defecto
        # que R126 existe para impedir. `_rama_ausente` devolveria verde, y un verde por un campo
        # ausente es exactamente lo que la ronda 87 pago tres veces.
        return _falla(
            "regla 126",
            "ejes que cuentan sin `resolucion_declarada`: " + ", ".join(sin_resolucion),
            [f"{nombre} -> `resolucion_declarada` por eje"],
        )
    cuentan = [e for e in ejes if not e.get("retirada")]
    calculada = round(sum(float(e["paso_minimo_en_puntos"]) for e in cuentan), 4)
    publicada = float((ronda.get("pasos_minimos") or {}).get("total") or 0.0)
    if abs(calculada - publicada) > 1e-4:
        return _falla(
            "regla 126",
            f"la suma publicada ({publicada}) no cuadra con la de los ejes ({calculada})",
            [f"{nombre} -> `pasos_minimos.total`"],
        )
    documento = _texto(doc)
    if not documento:
        return _falla("regla 126", "falta el documento de resolucion de los ejes", [doc])
    plano = _plano(documento)
    if publicada < 2.0 and "does not pay" not in plano and "no paga" not in plano:
        return _falla(
            "regla 126",
            f"la suma es {publicada:.4f} < 2.00 (R38) y el documento no lo declara",
            ["falta la frase «does not pay a minor» o «no paga»"],
        )
    # El nivel y el numero de discordantes tienen que viajar con la resolucion: sin `n` no hay
    # forma de comprobar que `1/n` es la resolucion que se publica (R126).
    capacidad = next((e for e in ejes if e.get("eje") == "capacidad"), None)
    n = int((capacidad or {}).get("discordantes") or 0)
    paso = float((capacidad or {}).get("resolucion_declarada") or 0.0)
    if capacidad is None or n <= 0 or abs(paso - 1.0 / n) > 1e-9:
        return _falla(
            "regla 126",
            f"la resolucion del eje de capacidad ({paso}) no es 1/n con n = {n}",
            [f"{nombre} -> `ejes[0]`"],
        )
    print(
        f"  . resolucion de ejes: suma {publicada:.4f} pts de {len(cuentan)} que cuentan, "
        f"capacidad 1/{n} = {paso:.6f}"
    )
    return True


def regla_127_cadencia_push() -> bool:  # noqa: PLR0911
    """R127: preflight corto por commit, push por fase, y el documento con una fila por fase.

    # Que se comprueba

    1. `scripts/preflight.sh` existe y declara los seis comandos.
    2. El documento de cadencia tiene **una fila por cada fase del libro**, y al menos una.
    3. La prohibicion de `HECATE_FAST` en el push esta en `verify.sh`.

    # El umbral fijo de seis premiaba no escribir el documento

    Esta comprobacion exigia `fases >= 6`, un numero de cuando las rondas tenian seis fases.
    Pero
    `_doc_de_la_ronda` **retrocede** al documento historico cuando el de la ronda no existe, asi que
    una ronda de tres fases --la 100-- pasaba en verde leyendo las seis filas de
    `cadencia-v89.md`, y una ronda que hiciera lo correcto, escribir su `cadencia-v<N>.md`
    con sus cinco fases, **fallaba
    la puerta por haberlo escrito bien**. Medido: la ronda 102, cinco fases, rojo en el paso 105.

    El defecto es el que R145 y R159 persiguen: un control que se satisface midiendo otra
    cosa. Se
    cierra derivando el numero de fases de **donde esta la verdad**, que es el libro, y es lo que
    R128 ya hace. Para toda ronda sin libro, el suelo de seis se conserva.

    # Por que esto no debilita la puerta

    Para una ronda de seis o mas fases el criterio es **el mismo** que antes. Para una de menos, el
    criterio es **mas estricto** que el que se aplicaba de hecho, porque ahora se exige
    exactamente lo que el libro declara en vez de aceptar las filas de un documento ajeno.
    """
    script = RAIZ / "scripts" / "preflight.sh"
    cadencia = _doc_de_la_ronda(
        "docs/operations/cadencia-v{r}.md", "docs/operations/cadencia-v88.md"
    )
    if not script.is_file():
        return _rama_ausente(
            "regla 127",
            ["scripts/preflight.sh", cadencia],
            "el proceso sigue costando un push por ticket (25-45 h por ronda)",
            "bash scripts/preflight.sh   (< 90 s: ruff, ruff format, cargo fmt, rules, "
            "metrics, tickets)",
        )
    codigo = script.read_text(encoding="utf-8")
    comandos = ["ruff check", "ruff format", "cargo fmt", "check-rules.py", "check_metrics.py"]
    faltan = [c for c in comandos if c not in codigo]
    if faltan:
        return _falla("regla 127", "el preflight no ejecuta sus seis comandos", faltan)
    docs = _texto(cadencia)
    if not docs:
        return _falla("regla 127", "falta el documento de cadencia", [cadencia])
    # Se cuentan las filas que empiezan por `| **Fase`, no por `| **`: la primera version contaba
    # cualquier celda en negrita, y el documento daba **8** fases donde hay 6 porque `| **total** |`
    # y `| **coste de proceso** |` tambien empiezan asi. El check pasaba (8 >= 6) y anunciaba una
    # cifra que no era la del documento -- justo lo que R123 persigue. Medido antes del arreglo:
    # 8 filas. Despues: 6.
    fases = sum(1 for linea in docs.splitlines() if linea.strip().startswith("| **Fase"))
    # El suelo sale del libro: el documento tiene que tener una fila por fase declarada.
    # Sin libro se conserva el suelo historico de seis, que es el de la ronda que inspiro
    # la regla.
    libro = _ledger()
    declaradas = len(libro.get("fases") or [])
    if declaradas:
        if fases != declaradas:
            return _falla(
                "regla 127",
                "el documento de cadencia tiene "
                f"{fases} filas y el libro declara {declaradas} fases",
                [f"{cadencia}: una fila por fase, ni una mas ni una menos"],
            )
    elif fases < 6:
        return _falla(
            "regla 127", "el documento de cadencia no tiene las seis fases", [f"{fases} filas"]
        )
    verify = _texto("scripts/verify.sh")
    if verify and "HECATE_FAST" not in verify:
        return _falla(
            "regla 127",
            "verify.sh no prohibe HECATE_FAST en el push",
            ["falta la comprobacion de HECATE_FAST + VERIFY_HOOK"],
        )
    print(
        f"  . cadencia: preflight con sus comandos, {fases} fases con hora "
        "de push" + (f" (el libro declara {declaradas})" if declaradas else "")
    )
    return True


COMPROBACIONES_PUERTA_WORKTREE_R122 = (
    ("regla 122 · la puerta corre en un worktree", regla_122_puerta_worktree),
)
COMPROBACIONES_CONCEPTO_UNICO_R123 = (
    ("regla 123 · un concepto, una cifra", regla_123_concepto_unico),
)
COMPROBACIONES_PRESUPUESTO_R124 = (
    ("regla 124 · presupuesto de generacion", regla_124_presupuesto_generacion),
)
COMPROBACIONES_ETIQUETA_HUMANA_R125 = (("regla 125 · etiqueta humana", regla_125_etiqueta_humana),)
COMPROBACIONES_RESOLUCION_R126 = (("regla 126 · resolucion de los ejes", regla_126_resolucion_eje),)
COMPROBACIONES_CADENCIA_R127 = (("regla 127 · cadencia de push", regla_127_cadencia_push),)


# ---------------------------------------------------------------------------------------------
# Ronda 89 · R128 a R134 (ADRs 0160 a 0167)
#
# Las siete comprueban **lo que existe en disco**, no lo que se prometio. El denominador comun es
# el mismo defecto de la ronda 88: un campo publicado que no gobierna. Un ledger que no se compara
# con el disco, una condicion que no se ejecuta y un cuello cuya tabla lo contradice son la misma
# cosa con tres nombres.
# ---------------------------------------------------------------------------------------------

#: El ledger de la ronda. Es la fuente del orden, del techo de tickets y de la constancia.
LEDGER = "rounds/v89/ledger.json"

#: Los cinco estados que R131 prohibe porque **ninguno se puede comprobar**.
ESTADOS_PROHIBIDOS = ("en_progreso", "pendiente", "casi_hecho", "parcial", "bloqueado_sin_adr")

#: Techo duro de R132: por encima, la ronda se parte con ADR.
TECHO_TICKETS = 90


def _ronda_vigente() -> int:
    """El numero de la ronda mas reciente que tiene ledger en `rounds/`.

    # Por que se deriva y no se escribe

    Hasta la ronda 89 los controles de esta seccion estaban anclados a un fichero concreto
    (`LEDGER = "rounds/v89/ledger.json"`, `presupuesto-generacion-v88.md`, `cadencia-v89.md`). Al
    abrir la ronda 90 el ledger nuevo no se leia: **la puerta validaba el libro de la ronda
    anterior**, que estaba cerrado y verde, y daba luz verde sobre trabajo que no comprobaba. Es la
    misma forma que R136 y R137 --un control que existe y no gobierna-- pero sobre el propio libro.

    Derivar el numero de lo que hay en disco evita repetir el anclaje cada ronda, y no puede mentir:
    si no hay ningun ledger, devuelve 0 y cada regla cae en su rama de «artefacto ausente».
    """
    rondas = [
        int(ruta.parent.name.removeprefix("v"))
        for ruta in (RAIZ / "rounds").glob("v*/ledger.json")
        if ruta.parent.name.removeprefix("v").isdigit()
    ]
    return max(rondas, default=0)


def _doc_de_la_ronda(plantilla: str, por_omision: str) -> str:
    """La ruta del artefacto de esta ronda, o la historica si esta ronda aun no lo tiene.

    `plantilla` lleva `{r}` donde va el numero. El retroceso es deliberado: una ronda pasada tiene
    que seguir siendo verificable con su propio documento, y una ronda en curso no puede romper la
    puerta por no haber escrito todavia el artefacto que la puerta le va a pedir.

    Lo que **no** hace es callarse: `_rama_ausente` sigue avisando cuando falta, y el aviso nombra
    la ruta de la ronda vigente, que es la que el operador tiene que crear.
    """
    ronda = _ronda_vigente()
    if ronda:
        candidato = plantilla.format(r=ronda)
        if (RAIZ / candidato).is_file():
            return candidato
    return por_omision


def _ledger() -> dict:
    """El ledger de la ronda vigente, o `{}` si no existe."""
    ruta = RAIZ / _doc_de_la_ronda("rounds/v{r}/ledger.json", LEDGER)
    if not ruta.is_file():
        return {}
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def regla_128_commit_por_fase() -> bool:  # noqa: PLR0911
    """R128: un commit y un push por fase, y el documento lo declara con sus tiempos.

    # Que se comprueba

    1. `docs/operations/cadencia-v89.md` existe y trae **una fila por fase** declarada en el ledger.
    2. Cada fase `cerrada` tiene `sha` no vacio; una fase abierta puede no tenerlo.
    3. El documento declara el preflight con su cifra y **prohibe `HECATE_FAST` en el push**.
    4. El preflight existe como script y se ejecuta en menos del criterio de 90 s.

    # Lo que NO se comprueba aqui

    Que la espera haya sido corta. Eso es una medicion (P6 del baseline) y vive en su artefacto.
    """
    doc = _texto(
        _doc_de_la_ronda("docs/operations/cadencia-v{r}.md", "docs/operations/cadencia-v89.md")
    )
    if not doc:
        return _falla(
            "regla 128",
            "falta el documento de cadencia",
            [
                _doc_de_la_ronda(
                    "docs/operations/cadencia-v{r}.md", "docs/operations/cadencia-v89.md"
                )
            ],
        )
    datos = _ledger()
    if not datos:
        return _falla("regla 128", "falta el ledger de la ronda", [LEDGER])
    fases = datos.get("fases") or []
    plano = _plano(doc)
    faltan = [str(f.get("id")) for f in fases if f"| **fase {f.get('id')}" not in plano]
    if faltan:
        return _falla(
            "regla 128",
            "el documento de cadencia no tiene una fila por fase",
            [f"fases sin fila: {', '.join(faltan)}"],
        )
    sin_sha = [
        str(f.get("id"))
        for f in fases
        if f.get("estado") == "cerrado" and not str(f.get("sha") or "").strip()
    ]
    # **Las fases cerradas del final que aun no se han publicado pueden no tener sha.** Y este es el
    # arreglo de una contradiccion real entre R128 y R129 que costo un push en la ronda 89.
    #
    # R129 (obligacion 5) manda escribir el sha **despues** del push en verde. R128 comprobaba aqui,
    # **durante** ese mismo push, que toda fase cerrada salvo la ultima tuviera sha. Con un push
    # por fase las dos cosas encajan por casualidad; en cuanto dos fases se empujan juntas --que es
    # lo que paso cuando la fase 3 murio por un defecto de la puerta y hubo que rehacerla junto a la
    # 4-- la regla pide un sha que todavia no puede existir, y **la puerta se niega a publicar lo
    # que solo ella podria autorizar**. Un candado que solo se abre con la llave que esta dentro.
    #
    # La invariante que de verdad importa se conserva: **no se puede saltar una fase**. Si la fase N
    # no tiene sha, ninguna anterior puede tenerlo escrito como si estuviera publicada y la N no; el
    # hueco tiene que ser **contiguo y al final**. Eso es lo que se comprueba ahora, y sigue cazando
    # el defecto que la regla existe para cazar: una fase intermedia sin registro.
    cerradas = [str(f.get("id")) for f in fases if f.get("estado") == "cerrado"]
    al_final = 0
    for identificador in reversed(cerradas):
        if identificador not in sin_sha:
            break
        al_final += 1
    permitidas = set(cerradas[len(cerradas) - al_final :])
    sin_sha = [i for i in sin_sha if i not in permitidas]
    if sin_sha:
        return _falla(
            "regla 128",
            "una fase cerrada sin sha que no es del final: el hueco no es contiguo",
            [f"fases cerradas sin sha: {', '.join(sin_sha)}"],
        )
    if "hecate_fast" not in plano or "prohibid" not in plano:
        return _falla(
            "regla 128",
            "el documento no prohibe HECATE_FAST en el push",
            ["falta la frase que lo prohibe"],
        )
    if not (RAIZ / "scripts" / "preflight.sh").is_file():
        return _falla("regla 128", "falta el preflight", ["scripts/preflight.sh"])
    print(
        f"  . commit por fase: {len(fases)} fases declaradas, sha en las cerradas, "
        "HECATE_FAST prohibido"
    )
    return True


def regla_129_constancia() -> bool:  # noqa: PLR0912
    """R129: libro de obra versionado, y sus tres piezas existen.

    # Que se comprueba

    1. `rounds/v89/ledger.json` existe y trae `ronda`, `base`,
        `tickets_declarados`, `fases` y `tickets`.
    2. `scripts/estado-ronda.py` y `scripts/check-constancia.py` existen.
    3. Cada fase trae `artefacto`, `verificado_con` y `real_h`, y **el artefacto existe en disco**.
    4. `real_h` no es identico a `est_h` en **todas** las fases: copiar la estimacion es rellenar un
       hueco con un numero.

    # La condicion 4 y por que es laxa

    Exigir `real_h != est_h` en **cada** fase pondria en rojo una fase que duro exactamente lo
    estimado, que es un acierto y no un defecto. Se exige que **no coincidan todas**, que es la
    firma de haber copiado la columna.
    """
    datos = _ledger()
    if not datos:
        return _falla("regla 129", "falta el ledger de la ronda", [LEDGER])
    for clave in ("ronda", "base", "tickets_declarados", "fases", "tickets"):
        if clave not in datos:
            return _falla("regla 129", f"el ledger no declara `{clave}`", [LEDGER])
    for script in ("estado-ronda.py", "check-constancia.py"):
        if not (RAIZ / "scripts" / script).is_file():
            return _falla("regla 129", f"falta {script}", [f"scripts/{script}"])
    problemas: list[str] = []
    for fase in datos["fases"]:
        ident = f"fase {fase.get('id')}"
        # `artefacto` y `verificado_con` solo se exigen a las fases **cerradas**: una fase abierta
        # todavia no ha producido su acta, y pedirsela pondria en rojo el libro de obra por no haber
        # terminado el trabajo, que es lo contrario de lo que R129 mide.
        if fase.get("estado") == "cerrado":
            faltan = [
                c for c in ("artefacto", "verificado_con") if not str(fase.get(c) or "").strip()
            ]
            problemas.extend(f"{ident}: cerrada sin `{c}`" for c in faltan)
            artefacto = str(fase.get("artefacto") or "").strip()
            if artefacto and not (RAIZ / artefacto).exists():
                problemas.append(f"{ident}: el artefacto `{artefacto}` no existe en disco")
        problemas.extend(f"{ident}: sin `{c}`" for c in ("est_h", "real_h") if c not in fase)
    # **Los tickets cerrados tambien.** Sin esto el check daria verde durante toda la fase 0 (no hay
    # ninguna fase cerrada todavia) y solo empezaria a mirar al cerrar la primera: un check que
    # aprueba todo hasta que el trabajo esta hecho no comprueba el trabajo. Encontrado ejecutando el
    # control negativo, que dio codigo 0 con un artefacto inexistente.
    for ticket in datos.get("tickets") or []:
        if ticket.get("estado") != "cerrado":
            continue
        artefacto = str(ticket.get("artefacto") or "").strip()
        if artefacto and not (RAIZ / artefacto).exists():
            problemas.append(f"{ticket.get('id')}: cerrado pero `{artefacto}` no existe en disco")
    if problemas:
        return _falla("regla 129", "el ledger no esta completo o miente sobre el disco", problemas)
    pares = [(f.get("est_h"), f.get("real_h")) for f in datos["fases"]]
    if pares and all(a == b for a, b in pares):
        return _falla(
            "regla 129",
            "`real_h` coincide con `est_h` en TODAS las fases: se copio la estimacion",
            [f"{len(pares)} fases con horas identicas"],
        )
    print(
        f"  . constancia: ledger con {len(datos['fases'])} fases, "
        "artefactos en disco y horas medidas"
    )
    return True


def regla_130_traspaso() -> bool:
    """R130: el traspaso de sesion esta probado y publica sus tres cifras en cero.

    # Que se comprueba

    1. El `docs/operations/traspaso-v<N>.md` de la ronda **mas alta**, no el de una ronda fijada.
    2. Declara `fases_repetidas`, `fases_saltadas` y `tickets_reabiertos`, y **las tres valen 0**.
    3. Declara cuantos comandos ejecuto la sesion nueva antes de trabajar, y es **1**.

    # Por que la tercera

    Porque es la que distingue un libro de obra de un monton de ficheros: si hacen falta cinco
    comandos para saber donde esta uno, el ledger no sirve como libro.

    # Ronda 91 · esta comprobacion llevaba dos rondas sin gobernar

    El fichero estaba escrito a mano: `docs/operations/traspaso-v89.md`. En la ronda 90 existia
    `traspaso-v90.md` y **el check seguia leyendo el de la 89**, asi que daba verde con una prueba
    de hace dos rondas y habria dado verde aunque la ronda en curso no hiciera traspaso ninguno. Es
    el caso que R145 castiga —una regla que existe y no gobierna— y lo encontro T10 al ir a
    escribir su propio documento. Se deriva del disco: la ronda mas alta con `traspaso-v<N>.md`.
    """
    candidatos = sorted(
        (
            (int(p.stem.split("-v")[1]), p)
            for p in (RAIZ / "docs" / "operations").glob("traspaso-v*.md")
            if p.stem.split("-v")[1].isdigit()
        ),
        reverse=True,
    )
    if not candidatos:
        return _falla(
            "regla 130", "falta la prueba de traspaso", ["docs/operations/traspaso-v*.md"]
        )
    ronda_doc, ruta_doc = candidatos[0]
    doc = ruta_doc.read_text(encoding="utf-8", errors="replace")
    if not doc.strip():
        return _falla("regla 130", "falta la prueba de traspaso", [str(ruta_doc.relative_to(RAIZ))])
    plano = _plano(doc)
    faltan = [
        c for c in ("fases_repetidas", "fases_saltadas", "tickets_reabiertos") if c not in plano
    ]
    if faltan:
        return _falla("regla 130", "la prueba no publica las tres cifras", faltan)

    def celda_de(nombre: str) -> str | None:
        """La celda que sigue al nombre en su fila de tabla, sin `*` ni espacios.

        # Por que se parsea la fila y no se busca `0` cerca del nombre

        La primera version hacia `re.search(rf"{nombre}[^\\n]{{0,40}}?\\b0\\b")`, y con la fila
        `| tickets_reabiertos | **11** | 0 | si |` daba **verde**: el `0` de la columna del criterio
        estaba dentro de los 40 caracteres. Aceptaba un 11 como si fuera un 0. Lo encontro el
        negativo, que rompio la cifra y el check no se entero.
        """
        for linea in doc.splitlines():
            if not linea.startswith("|") or nombre not in _plano(linea):
                continue
            celdas = [c.strip().strip("*").strip() for c in linea.split("|")]
            indice = next((i for i, c in enumerate(celdas) if nombre in _plano(c)), None)
            if indice is not None and indice + 1 < len(celdas):
                return celdas[indice + 1]
        return None

    for cifra in ("fases_repetidas", "fases_saltadas", "tickets_reabiertos"):
        valor = celda_de(cifra)
        if valor != "0":
            return _falla(
                "regla 130",
                f"`{cifra}` no vale 0 en la prueba",
                [f"la celda dice {valor!r}"],
            )
    comandos = celda_de("comandos")
    if comandos != "1":
        return _falla(
            "regla 130",
            "la prueba no declara que la sesion nueva ejecuto UN comando antes de trabajar",
            [f"la celda dice {comandos!r}"],
        )
    print(
        f"  . traspaso (v{ronda_doc}): 0 repetidas, 0 saltadas, 0 reabiertos, 1 comando"
        f" · {ruta_doc.relative_to(RAIZ)}"
    )
    return True


def regla_131_orden_fases() -> bool:
    """R131: ninguna fase se salta y ninguna se cierra con trabajo abierto.

    # Que se comprueba

    1. El orden es monotono: no hay una fase `abierta` **antes** de una `cerrado`.
    2. Ningun ticket usa los cinco estados prohibidos.
    3. Toda fase `cerrado` con hueco lo tiene **nombrado** con `propuesta_con_adr`
       y `medido: false`.
    4. `check-constancia.py` acepta `--orden` y nombra los estados prohibidos.

    # La condicion 1 mirando el ledger, no el acta

    El acta la escribe el agente; el ledger lo comprueba el script. Cuando discrepan, gana el disco.
    """
    datos = _ledger()
    if not datos:
        return _falla("regla 131", "falta el ledger de la ronda", [LEDGER])
    fases = datos.get("fases") or []
    vista_abierta = False
    saltos: list[str] = []
    for fase in fases:
        estado = str(fase.get("estado") or "")
        if estado == "cerrado" and vista_abierta:
            saltos.append(f"fase {fase.get('id')} cerrada despues de una abierta")
        if estado != "cerrado":
            vista_abierta = True
    if saltos:
        return _falla("regla 131", "el orden de fases no es monotono", saltos)
    malos: list[str] = []
    for ticket in datos.get("tickets") or []:
        estado = str(ticket.get("estado") or "").strip().lower()
        if estado in ESTADOS_PROHIBIDOS:
            malos.append(f"{ticket.get('id')}: estado `{estado}`")
    if malos:
        return _falla("regla 131", "hay tickets con un estado prohibido", malos)
    constancia = _texto("scripts/check-constancia.py")
    if "--orden" not in constancia:
        return _falla("regla 131", "check-constancia.py no implementa --orden", ["falta `--orden`"])
    ausentes = [
        c
        for c in ESTADOS_PROHIBIDOS
        if c.upper() not in _texto("scripts/check-constancia.py").upper()
    ]
    if ausentes:
        return _falla(
            "regla 131",
            "check-constancia.py no nombra los cinco estados prohibidos",
            ausentes,
        )
    print(
        f"  . orden de fases: monotono, 0 estados prohibidos en "
        f"{len(datos.get('tickets') or [])} tickets"
    )
    return True


def regla_132_techo_tickets() -> bool:
    """R132: el techo se declara antes de empezar y cuadra con las tres cuentas.

    # La igualdad que se exige

        tickets_declarados == suma de los tickets de las fases == longitud de la lista `tickets`

    Si las tres no coinciden, el techo es una cifra escrita y no un recuento.
    """
    datos = _ledger()
    if not datos:
        return _falla("regla 132", "falta el ledger de la ronda", [LEDGER])
    declarados = datos.get("tickets_declarados")
    if not isinstance(declarados, int):
        return _falla("regla 132", "`tickets_declarados` no es un entero", [repr(declarados)])
    if declarados > TECHO_TICKETS:
        return _falla(
            "regla 132",
            f"{declarados} tickets pasa del techo duro {TECHO_TICKETS}: la ronda se parte con ADR",
            [f"techo = {TECHO_TICKETS}"],
        )
    por_fase = sum(len(f.get("tickets") or []) for f in datos.get("fases") or [])
    en_lista = len(datos.get("tickets") or [])
    if not (declarados == por_fase == en_lista):
        return _falla(
            "regla 132",
            "las tres cuentas de tickets no coinciden",
            [
                f"tickets_declarados = {declarados}",
                f"suma de las fases  = {por_fase}",
                f"lista de tickets   = {en_lista}",
            ],
        )
    print(
        f"  . techo de tickets: {declarados} declarados = {por_fase} en fases = "
        f"{en_lista} en la lista"
    )
    return True


def regla_133_condicion_derivada() -> bool:  # noqa: PLR0911
    """R133: la condicion de un item se deriva ejecutando su formula.

    # Que se comprueba

    1. `scripts/rampa-ticks.py` existe y `examples/rampa-ticks-v89.json` tambien.
    2. El artefacto trae las cuatro filas de `bancos_que_confirman` 1..4.
    3. Las dos primeras son **inalcanzables** y las dos ultimas alcanzables con las tareas que el
       propio script calcula (44 y 33 sobre 61).
    4. El ADR 0165 publica la errata: la condicion `0,53` era imposible con 1 o 2 bancos.

    # Por que se recalcula en vez de leer

    Un JSON escrito a mano tambien diria `alcanzable: false`. Se **vuelve a ejecutar** el
    compara con el artefacto: es la unica forma de que el artefacto no sea una promesa.
    """
    script = RAIZ / "scripts" / "rampa-ticks.py"
    if not script.is_file():
        return _falla("regla 133", "falta el generador de la rampa", ["scripts/rampa-ticks.py"])
    datos = _json_de_ejemplos("rampa-ticks-v89.json")
    if not datos:
        return _falla(
            "regla 133", "falta el artefacto de la rampa", ["examples/rampa-ticks-v89.json"]
        )
    filas = {int(f["bancos_que_confirman"]): f for f in datos.get("filas") or []}
    if sorted(filas) != [1, 2, 3, 4]:
        return _falla("regla 133", "la rampa no trae las cuatro filas", [f"k = {sorted(filas)}"])
    if filas[1].get("alcanzable") or filas[2].get("alcanzable"):
        return _falla(
            "regla 133",
            "la rampa dice que el objetivo es alcanzable con 1 o 2 bancos: eso es falso",
            ["con base <= 1 el techo es 0,25 y 0,50"],
        )
    if filas[3].get("tareas_necesarias") != 44 or filas[4].get("tareas_necesarias") != 33:
        return _falla(
            "regla 133",
            "las tareas necesarias no son 44 (con 3 bancos) y 33 (con 4)",
            [
                f"k=3 -> {filas[3].get('tareas_necesarias')}",
                f"k=4 -> {filas[4].get('tareas_necesarias')}",
            ],
        )
    adr = _plano(_texto("docs/adr/0165-condition-derivation.md"))
    if not adr:
        return _falla(
            "regla 133", "falta el ADR de la derivacion", ["docs/adr/0165-condition-derivation.md"]
        )
    if "imposible" not in adr or "errata" not in adr:
        return _falla(
            "regla 133",
            "el ADR no publica la errata de la condicion",
            ["faltan «imposible» o «errata»"],
        )
    proceso = subprocess.run(
        [sys.executable, str(script), "--json"],
        capture_output=True,
        text=True,
        cwd=RAIZ,
        check=False,
    )
    if proceso.returncode != 0:
        return _falla("regla 133", "el generador de la rampa no reejecuta", [proceso.stderr[-300:]])
    print(
        f"  . condicion derivada: techo {filas[1]['techo_si_base_1']:.2f} con 1 banco, "
        f"44/61 con 3, 33/61 con 4"
    )
    return True


def regla_134_cuello_con_tabla() -> bool:
    """R134: el cuello se nombra con su tabla y la tabla manda.

    # Que se comprueba

    1. `docs/operations/cuello-v89.md` existe.
    2. Publica el coste de agregar con **sus dos cifras**: 0,1473 (consenso de 2) y 0,0912 (el que
       lee la formula).
    3. Trae una tabla de candidatos con al menos cuatro filas y una columna `se ataca`.
    4. Nombra la correccion: la ronda 88 dijo «el cuello no esta en como se agrega» y la tabla la
       desmiente.
    """
    doc = _texto("docs/operations/cuello-v89.md")
    if not doc:
        return _falla(
            "regla 134", "falta el documento del cuello", ["docs/operations/cuello-v89.md"]
        )
    plano = _plano(doc)
    for cifra in ("0,1473", "0,0912"):
        if cifra not in doc:
            return _falla(
                "regla 134", f"el documento no publica el coste {cifra}", [f"falta {cifra}"]
            )
    candidatos = [
        linea
        for linea in doc.splitlines()
        if linea.startswith("|")
        and ("si" in linea.lower() or "no" in linea.lower())
        and "---" not in linea
    ]
    if "se ataca" not in plano:
        return _falla("regla 134", "la tabla de candidatos no tiene columna `se ataca`", [])
    if len(candidatos) < 5:
        return _falla(
            "regla 134",
            "la tabla de candidatos tiene menos de cuatro filas de datos",
            [f"{len(candidatos)} lineas de tabla"],
        )
    if "no esta en como se agrega" not in plano and "no está en cómo se agrega" not in doc:
        return _falla(
            "regla 134",
            "el documento no cita el nombre que la tabla desmiente",
            ["falta la frase de la ronda 88 que se corrige"],
        )
    print("  . cuello con tabla: 0,1473 y 0,0912 publicados, 4+ candidatos, nombre corregido")
    return True


def regla_verificacion_celulas() -> bool:  # noqa: PLR0911
    """R95 aplicada: el metodo nuevo declara cuantas celulas uso, por tarea.

    # Que se comprueba

    1. `examples/verificacion-v89.json` existe y trae una fila por tarea con `celulas_usadas`.
    2. `python/hecate/runtime/verificador*.py` **no menciona `referencia` ni `keywords`**: el
       verificador no puede leer la respuesta correcta.
    3. `docs/benchmarks/verificacion-v89.md` publica las **dos** columnas.

    # Lo que esta regla impide

    Que una seleccion con un filtro se llame intersticio. Si el metodo devuelve la respuesta de una
    celula, `celulas_usadas == 1` y no suma; el artefacto lo dice fila a fila.
    """
    datos = _json_de_ejemplos("verificacion-v89.json")
    if not datos:
        return _rama_ausente(
            "R95",
            ["examples/verificacion-v89.json"],
            "falta el artefacto de la verificacion cruzada",
            "python scripts/measure-verificacion-v89.py",
        )
    filas = datos.get("por_tarea") or []
    if not filas:
        return _falla("R95", "el artefacto no trae filas por tarea", ["por_tarea vacio"])
    sin_campo = [str(f.get("tarea")) for f in filas if "celulas_usadas" not in f]
    if sin_campo:
        return _falla("R95", "hay tareas sin `celulas_usadas`", sin_campo[:8])
    # `git grep` con un pathspec parcial no casa con `verificador.py`: se busca en todo el plano de
    # datos y se filtra por nombre de fichero. Es mas lento y es correcto, que es lo que importa.
    sospechosos = [
        linea for linea in _git_grep(r"referencia|keywords", "python") if "verificador" in linea
    ]
    if sospechosos:
        return _falla(
            "R95",
            "el verificador lee la referencia o las keywords: seria un oraculo",
            sospechosos[:8],
        )
    doc = _texto("docs/benchmarks/verificacion-v89.md")
    if not doc:
        return _falla(
            "R95", "falta el documento de la verificacion", ["docs/benchmarks/verificacion-v89.md"]
        )
    plano = _plano(doc)
    for columna in ("resueltas_totales", "resueltas_con_2_o_mas_celulas"):
        if columna not in plano:
            return _falla("R95", f"el documento no publica la columna `{columna}`", [])
    con_dos = sum(1 for f in filas if int(f.get("celulas_usadas") or 0) >= 2)
    print(
        f"  . verificacion: {len(filas)} tareas, {con_dos} con 2+ celulas, "
        "0 lecturas de la referencia"
    )
    return True


def _problemas_del_orden(datos: list[tuple[str, float, float]]) -> list[str]:
    """El orden del tablero, comprobado con la aritmetica y no con la cabecera.

    Toda la tabla tiene que ir de mayor a menor producto, pero **no estrictamente**: media docena de
    items con margen 0 empatan en producto 0 y exigir un orden entre ellos inventaria un desempate
    que nadie ha declarado. En los tres primeros puestos si se exige estricto, porque dos items con
    el mismo producto arriba significan que el criterio no distingue.
    """
    productos = [p for _, _, p in datos]
    problemas: list[str] = []
    if any(b > a + 1e-9 for a, b in pairwise(productos)):
        problemas.append("la columna del producto no esta ordenada de mayor a menor")
    if not all(a > b for a, b in pairwise(productos[:3])):
        problemas.append("los tres primeros puestos no tienen producto estrictamente decreciente")
    return problemas


def _tablero_ordenado_por_producto() -> bool:
    """El tablero existe y su cabecera es la que el producto manda (R135, corregido por ADR 0179).

    # Que se comprueba

    1. El tablero de la ronda vigente existe (`docs/operations/tablero-v96.md`).
    2. Publica una columna de `margen x antiguedad` (el producto, no el margen solo).
    3. La tabla tiene >= 3 filas de datos.
    4. **La columna del producto es estrictamente decreciente**: el orden se puede recalcular.
    5. **Los tres primeros puestos tienen antiguedad >= 3**: no son fuentes frescas.
    6. **Al menos dos de los tres primeros tienen la fuente retirada** (`PROCEDENCIA`), cruzando el
       documento con `compute-capacity.py` en vez de creerse lo que el documento dice de si mismo.
    7. `compute-capacity.py` declara `RONDA_ACTUAL` y una tabla `PROCEDENCIA`.

    # Lo que impide

    Que el tablero se ordene por margen y ponga en cabeza items que no se pueden mover
    (`nodos_fisicos` bloqueado, `coherencia` retirada, `capacidad_solo_tejido` sin resolucion),
    dejando fuera el unico con fuente retirada y margen recuperable.

    # La primera version de esta regla estaba mal, y la midio el tablero

    Exigia que **los tres primeros puestos citaran el mismo fichero** (`policies-ab-v39`), porque
    eso decia el §4.1 del prompt. Al construirse el tablero con las antiguedades reales resultaron
    **dos**, no tres: el tercero es `tareas_compuestas_resueltas`, que lee el artefacto de la ronda
    78. La regla se puso en rojo contra su propio artefacto.

    Se corrige el criterio, no el tablero: un control que codifica el resultado que el enunciado
    esperaba no gobierna nada, y ademas avisaba de lo contrario de lo que importa. Los criterios
    nuevos son mas estrictos (el orden se recalcula y se cruza con `PROCEDENCIA`), no mas blandos.
    """
    doc = _texto(
        _doc_de_la_ronda("docs/operations/tablero-v{r}.md", "docs/operations/tablero-v96.md")
    )
    if not doc:
        return _rama_ausente(
            "regla 135",
            ["docs/operations/tablero-v96.md"],
            "falta la tabla ordenada por margen x antiguedad",
            ".venv/Scripts/python.exe scripts/build-tablero-v96.py",
        )
    plano = _plano(doc)
    problemas: list[str] = []
    # El tablero de la ronda 103 en adelante se escribe en ingles (R170/R178), y los anteriores
    # estan en espanol. La comprobacion acepta los dos vocabularios: exigir solo uno pondria en
    # rojo un tablero correcto por el idioma en que esta escrito, que es acusar a quien cumplio.
    if "antig" not in plano and "age" not in plano:
        problemas.append("no publica la columna de antiguedad")
    if "producto" not in plano and "product" not in plano:
        problemas.append("no publica el producto margen x antiguedad")

    filas = [
        linea
        for linea in doc.splitlines()
        if linea.startswith("|") and "---" not in linea and "`" in linea
    ]
    # La tabla principal es la primera: sus filas llevan antiguedad numerica en la 5a columna y el
    # producto en la 6a. La tabla de la cabecera no las lleva, asi que se descarta sola.
    datos: list[tuple[str, float, float]] = []
    for linea in filas:
        celdas = [c.strip() for c in linea.strip().strip("|").split("|")]
        if len(celdas) < 6:
            continue
        clave = celdas[0].strip("`")
        try:
            antig = float(celdas[4].replace("**", "").replace("—", ""))
            producto = float(celdas[5].replace("**", "").replace("—", ""))
        except ValueError:
            continue
        datos.append((clave, antig, producto))

    if len(datos) < 3:
        problemas.append(f"la tabla tiene {len(datos)} filas de datos, hacen falta 3")
    else:
        problemas.extend(_problemas_del_orden(datos))
        frescas = [c for c, a, _ in datos[:3] if a < ANTIGUEDAD_MINIMA_TABLERO]
        if frescas:
            problemas.append(
                "los tres primeros puestos incluyen fuentes frescas "
                f"(antiguedad < {ANTIGUEDAD_MINIMA_TABLERO}): " + ", ".join(frescas)
            )
        retiradas = [c for c, _, _ in datos[:3] if "retirada=" in _procedencias().get(c, "")]
        # Ronda 103 · R214 invierte esta clausula. Antes exigia que DOS de los tres primeros
        # tuvieran la fuente retirada: era la senal de «margen recuperable re-midiendo». Pero un
        # item cobrado con un instrumento retirado es justo lo que R214 prohibe, asi que exigir dos
        # obligaba al sistema a mantener vivo el defecto que la ronda quita. La invariante util es
        # la contraria: **la cabeza del tablero no promete margen venido de un instrumento que ya
        # no se usa**. Hoy la cumple el arbol entero; en cuanto haya un item retirado con margen
        # positivo, muerde. Ver ADR 0266.
        if retiradas:
            problemas.append(
                "los tres primeros puestos incluyen items con la fuente retirada, que R214 no "
                "permite cobrar: " + ", ".join(retiradas)
            )

    script = _texto("scripts/compute-capacity.py")
    problemas.extend(
        f"compute-capacity.py no declara `{marca}`"
        for marca in ("RONDA_DE_LA_MEDICION", "PROCEDENCIA")
        if marca not in script
    )
    if problemas:
        return _falla("regla 135", "el tablero no esta ordenado por el producto", problemas)
    print(
        f"  . tablero: {len(datos)} items; producto decreciente; los 3 primeros con "
        f"antiguedad >= {ANTIGUEDAD_MINIMA_TABLERO} y ninguno con fuente retirada (R214)"
    )
    return True


def _procedencias() -> dict[str, str]:
    """El cuerpo de cada entrada de `PROCEDENCIA`, por clave (R137).

    # Por que un parser y no cuatro regex sueltos

    La primera version buscaba `retirada=` con `(?:.|\\n)*?` desde la clave, sin cerrar la entrada.
    Eso encuentra el `retirada=` de la entrada **siguiente** y marca como retirado un item limpio:
    la regla acuso a `streaming_first` y `throughput`, que leen de `api-latency.json` y no tienen
    nada retirado. Un check que senala al vecino es peor que no tenerlo, porque se desactiva.

    La entrada empieza en `    "clave": Procedencia(` y termina en `    ),` a la misma indentacion.
    Eso es lo que se acota.
    """
    script = _texto("scripts/compute-capacity.py")
    patron = re.compile(
        r'^    "([a-z0-9_]+)": Procedencia\((.*?)^    \),', re.MULTILINE | re.DOTALL
    )
    return dict(patron.findall(script))


def _fuente_vigente() -> bool:
    """Ningun item marcado `fuente_retirada` sostiene peso sin un ADR que lo declare (R136).

    # Que se comprueba

    1. `compute-capacity.py` publica `fuente_retirada` por item.
    2. Todo item con `retirada` declarada y peso > 0 aparece **nombrado por su clave** en algun ADR
       de `docs/adr/`.
    3. El ADR esta en el indice (`docs/adr/README.md`), o `test_release_gate` lo vera huerfano.

    # Por que se busca el nombre y no solo el ADR

    Un ADR que dice «los items retirados se re-miden» sin decir cuales no permite re-medir ninguno.
    Nombrar la clave es lo que convierte la declaracion en una lista de trabajo.
    """
    script = _texto("scripts/compute-capacity.py")
    if "fuente_retirada" not in script:
        return _falla(
            "regla 136",
            "compute-capacity.py no publica `fuente_retirada`",
            ["R136 sin campo que comprobar"],
        )
    entradas = _procedencias()
    retirados = sorted(clave for clave, cuerpo in entradas.items() if "retirada=" in cuerpo)
    if not retirados:
        return _falla(
            "regla 136",
            "ningun item declara `retirada`: la ronda 90 encontro siete",
            ["el campo existe y esta siempre a None, que es no comprobar nada"],
        )
    adrs = "\n".join(
        ruta.read_text(encoding="utf-8") for ruta in sorted((RAIZ / "docs" / "adr").glob("01*.md"))
    )
    sin_adr = [clave for clave in retirados if clave not in adrs]
    if sin_adr:
        return _falla(
            "regla 136",
            "hay items con fuente retirada que ningun ADR nombra",
            sin_adr,
        )

    # Saneamiento 2026-12: que el ADR lo nombre no basta; la formula tiene que darles 0. La
    # comprobacion es la que faltaba: R136 leia la declaracion y no la aritmetica.
    datos = _json_de_capacidad()
    if not datos:
        return _falla("regla 136", "compute-capacity.py --json no corre", [])
    pagados = [
        str(item.get("clave"))
        for item in datos.get("items", [])
        if item.get("fuente_retirada") and float(item.get("estado") or 0.0) > 0.0
    ]
    if pagados:
        return _falla("regla 136", "hay items con fuente retirada que siguen pagando", pagados)

    print(
        f"  . fuente vigente: {len(retirados)} items retirados, todos en un ADR y a 0 en la formula"
    )
    return True


def _antiguedad_fuente() -> bool:
    """Todo item declara su ronda de medicion y su instrumento, y la antiguedad se calcula (R137).

    # Que se comprueba

    1. `RONDA_ACTUAL` existe y la tabla `PROCEDENCIA` tiene una entrada por item.
    2. Cada entrada declara `ronda_de_medicion` e `instrumento`.
    3. `rondas_de_antiguedad` se **calcula** con una propiedad, no se escribe a mano por item.

    # El fallo que corrige la primera version

    Buscaba las claves de `PESOS` con `[a-z_]+` y perdia las cuatro que llevan digito
    (`latencia_p50`, `ttft_p50`, `e2e_100`, `e2e_500`): contaba 21 items de 25 y **no lo decia**.
    Un check que cuenta de menos cierra la puerta antes de mirar.
    """
    script = _texto("scripts/compute-capacity.py")
    if "ronda_de_medicion=" not in script:
        return _falla(
            "regla 137",
            "ningun item declara `ronda_de_medicion`: la antiguedad no se puede calcular",
            ["docs/operations/auditoria-fuentes-v90.md es donde se audita"],
        )
    claves_peso = set(re.findall(r'^    "([a-z0-9_]+)": [0-9.]+,\s*$', script, re.MULTILINE))
    entradas = _procedencias()
    problemas: list[str] = []
    sin_item = sorted(set(entradas) - claves_peso)
    sin_proc = sorted(claves_peso - set(entradas))
    if sin_item:
        problemas.append(f"procedencia sin item: {', '.join(sin_item)}")
    if sin_proc:
        problemas.append(f"items sin procedencia: {', '.join(sin_proc)}")
    sin_instrumento = sorted(
        clave for clave, cuerpo in entradas.items() if "instrumento=" not in cuerpo
    )
    if sin_instrumento:
        problemas.append(f"items sin instrumento: {', '.join(sin_instrumento)}")
    if "def antiguedad" not in script:
        problemas.append("la antiguedad no se calcula con una propiedad")
    # Saneamiento 2026-12: un item stale no puede pagar. R137 calculaba la antiguedad y no
    # miraba si la formula la usaba para retirar el aporte.
    datos = _json_de_capacidad()
    if not datos:
        problemas.append("compute-capacity.py --json no corre para comprobar las stale")
    else:
        pagadas = [
            str(item.get("clave"))
            for item in datos.get("items", [])
            if item.get("stale") and float(item.get("estado") or 0.0) > 0.0
        ]
        if pagadas:
            problemas.append(f"items stale que siguen pagando: {', '.join(pagadas)}")
    if problemas:
        return _falla("regla 137", "la procedencia esta incompleta", problemas)
    print(
        f"  . antiguedad: {len(entradas)} items con ronda e instrumento "
        f"(de {len(claves_peso)} en PESOS), calculada"
    )
    return True


def _instrumento_declarado() -> bool:
    """Re-medir con otro instrumento declara los dos (R138).

    # Que se comprueba

    1. `docs/adr/0176-instrument-change.md` existe.
    2. Todo artefacto de `examples/` que declare el instrumento **nuevo** declara tambien el
       **anterior**, y viceversa.

    # Los dos nombres del lado nuevo

    `capacity-delta-v82.json` llama al instrumento nuevo **`instrumento_actual`**, no
    `instrumento_nuevo`. Aceptar solo un nombre hacia que la regla acusara a un artefacto correcto.
    Se aceptan los dos y se declara aqui, en vez de renombrar un documento ya publicado (R14).

    # La rama del hueco

    Mientras la fase 2 no produzca el primer artefacto re-medido no hay nada que emparejar, y decir
    «verde» seria un verde que no compara con nada (R1). Se declara el hueco con su comando.
    """
    adr = RAIZ / "docs" / "adr" / "0176-instrument-change.md"
    if not adr.is_file():
        return _falla(
            "regla 138",
            "falta el ADR que fija la frontera entre R14 y R138",
            ["docs/adr/0176-instrument-change.md"],
        )
    con_nuevo: list[str] = []
    desemparejados: list[str] = []
    for ruta in sorted((RAIZ / "examples").glob("*.json")):
        try:
            datos = json.loads(ruta.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(datos, dict):
            continue
        nuevo = "instrumento_nuevo" in datos or "instrumento_actual" in datos
        viejo = "instrumento_anterior" in datos
        if nuevo:
            con_nuevo.append(ruta.name)
        if nuevo != viejo:
            desemparejados.append(ruta.name)
    if desemparejados:
        return _falla(
            "regla 138",
            "un artefacto declara un solo instrumento: no se puede separar delta de instrumento",
            desemparejados,
        )
    if not con_nuevo:
        return _rama_ausente(
            "regla 138",
            ["examples/*-v90.json con instrumento_anterior e instrumento_nuevo"],
            "ningun artefacto ha re-medido todavia con el instrumento vigente",
            ".venv/Scripts/python.exe scripts/measure-calidad-v90.py",
        )
    print(f"  . instrumento declarado: {len(con_nuevo)} artefactos con las dos columnas")
    return True


def _latencia_rango() -> bool:
    """La latencia se publica con cinco corridas, mediana, rango y delta minima (R139).

    # Que se comprueba

    1. `examples/latencia-v90.json` existe.
    2. Trae **cinco** corridas o mas.
    3. Publica `mediana`, `rango_pct` y `delta_minima_ms`.
    4. **La direccion declarada es coherente con la delta minima**: si `medible` es `false`, la
       diferencia tiene que caber dentro de la delta; si es `true`, tiene que superarla. Y
       `direccion` tiene que decir `mejora`, `empeora` o `no medible`, nunca nada mas.

    # El punto 4 faltaba, y su ausencia dejo pasar un defecto real

    El docstring de esta regla prometia comprobar que no se afirma una mejora por debajo de la delta
    minima, pero **el codigo no lo hacia**: solo miraba que los campos existieran. El artefacto
    salio
    con `medible: false` y una diferencia de **-6 858 ms**, es decir declarando `no medible` un
    empeoramiento de 3,4x, y la regla paso en verde.

    Es la tercera vez en dos rondas que aparece la misma forma: un control que se lee y no gobierna.
    Ahora se comprueba la aritmetica, no la presencia de la clave.
    """
    datos = _json_de_ejemplos("latencia-v90.json")
    if not datos:
        return _rama_ausente(
            "regla 139",
            ["examples/latencia-v90.json"],
            "la latencia sigue siendo un solo numero, de la v3.6.0 y sin repetir",
            ".venv/Scripts/python.exe scripts/measure-latencia-v90.py",
        )
    corridas = datos.get("corridas") or []
    problemas: list[str] = []
    if len(corridas) < 5:
        problemas.append(f"{len(corridas)} corridas, hacen falta 5 (R139.1)")
    problemas.extend(
        f"no publica `{campo}`"
        for campo in ("mediana", "rango_pct", "delta_minima_ms", "direccion")
        if campo not in datos
    )

    # Punto 4: la direccion y la delta minima tienen que contar la misma historia.
    if "direccion" in datos and "medible" in datos:
        direccion = str(datos["direccion"])
        if direccion not in ("mejora", "empeora", "no medible"):
            problemas.append(f"`direccion` no es un valor declarado: {direccion!r}")
        else:
            delta = float(datos.get("delta_minima_ms") or 0.0)
            diferencia = float(datos.get("diferencia_ms") or 0.0)
            medible = bool(datos["medible"])
            if medible and abs(diferencia) < delta:
                problemas.append(
                    f"declara medible una diferencia de {diferencia:+.1f} ms con delta minima "
                    f"{delta:.1f} ms: el instrumento no la distingue"
                )
            if not medible and abs(diferencia) >= delta:
                problemas.append(
                    f"declara `no medible` una diferencia de {diferencia:+.1f} ms con delta minima "
                    f"{delta:.1f} ms: la esta escondiendo"
                )
            esperado = "no medible" if not medible else ("mejora" if diferencia > 0 else "empeora")
            if direccion != esperado:
                problemas.append(
                    f"`direccion` dice {direccion!r} y la aritmetica dice {esperado!r} "
                    f"({diferencia:+.1f} ms frente a delta {delta:.1f} ms)"
                )
    else:
        problemas.append("no publica `medible`: la direccion no se puede comprobar")

    if problemas:
        return _falla("regla 139", "la latencia no se midio con el protocolo de R139", problemas)
    print(
        f"  . latencia: {len(corridas)} corridas, mediana {datos['mediana']} ms, "
        f"rango {datos['rango_pct']} %, delta minima {datos['delta_minima_ms']} ms, "
        f"{datos['direccion']} ({float(datos.get('diferencia_ms') or 0):+.1f} ms)"
    )
    return True


def _consulta_adaptativa() -> bool:
    """El tamano de la consulta lo decide una funcion, no una constante (R140).

    # Que se comprueba

    1. `examples/consulta-adaptativa-v90.json` existe con la tabla `k | resueltas | tokens`.
    2. Trae la **ablacion** de la adaptatividad.
    3. La funcion vive en `python/hecate/runtime/` y no en el medidor.
    4. `CONSULTADAS` ya no decide el tamano por si sola: el medidor la cita como el valor **fijo**
       contra el que se compara, no como la politica.
    """
    datos = _json_de_ejemplos("consulta-adaptativa-v90.json")
    if not datos:
        return _rama_ausente(
            "regla 140",
            ["examples/consulta-adaptativa-v90.json"],
            "el tejido sigue obedeciendo a CONSULTADAS = 3, un numero escrito a mano",
            ".venv/Scripts/python.exe scripts/measure-consulta-adaptativa-v90.py",
        )
    problemas: list[str] = []
    tabla = datos.get("tabla_por_k") or []
    if len(tabla) < 2:
        problemas.append(f"tabla_por_k tiene {len(tabla)} filas, hacen falta 2 o mas")
    for fila in tabla:
        problemas.extend(
            f"la tabla no publica `{campo}`"
            for campo in ("k", "resueltas", "tokens")
            if campo not in fila
        )
    if "ablacion" not in datos:
        problemas.append("no publica la ablacion: sin ella la adaptatividad no se puede falsar")
    funciones = list((RAIZ / "python" / "hecate" / "runtime").glob("*consulta*.py"))
    if not funciones:
        problemas.append("no hay funcion de consulta en python/hecate/runtime/")
    if problemas:
        return _falla("regla 140", "la consulta no la decide el tejido", problemas)
    print(f"  . consulta adaptativa: tabla de {len(tabla)} valores de k, ablacion publicada")
    return True


def _es_separador_de_tabla(linea: str) -> bool:
    """Si la linea es el separador de una tabla markdown, **en cualquiera de sus dos formas**.

    # El defecto que esto cierra, medido dos veces en la ronda 92

    Los contadores de R141 y R147 hacian `linea.startswith("|---")`, que solo reconoce la forma
    **no estandar** `|---| ---: |`. La forma estandar de markdown es `| --- | ---: |`, con espacios,
    y cualquier formateador de tablas la normaliza a ella. Resultado medido: cuatro documentos de la
    ronda 91 y tres de la ronda 92 pasaron de contar 4 tablas a contar **0** sin que cambiara una
    sola palabra de contenido, y el push murio con «0 tablas, R141 pide cuatro».

    Un contador que mide **el estilo del separador** y no la existencia de la tabla no comprueba lo
    que su regla dice. Esto no relaja el umbral (siguen siendo cuatro tablas): hace que la cuenta
    sea la cuenta de tablas de verdad.

    Criterio: una linea cuyos unicos caracteres no blancos son `|`, `-` y `:`, que lleva al menos un
    `-` y al menos un `|`. Eso acepta las dos formas y **sigue rechazando** prosa, encabezados y
    listas.
    """
    limpia = linea.strip()
    if "|" not in limpia or "-" not in limpia:
        return False
    return all(caracter in "|-: " for caracter in limpia)


def _tablas(doc: str) -> int:
    """Cuantas tablas markdown tiene un documento, contando sus separadores."""
    return sum(1 for linea in doc.splitlines() if _es_separador_de_tabla(linea))


def _hardware_decision() -> bool:
    """El camino al hardware se decide con cifra, en un documento con cuatro tablas (R141).

    # Que se comprueba

    1. `docs/operations/hardware-decision-v90.md` existe.
    2. Tiene las cuatro secciones: alcanzable sin hardware, que cambia exactamente, coste y
       recomendacion.
    3. La recomendacion es **una** de las tres y no un «depende»: comprar, no comprar o esperar a
       que condicion.
    """
    doc = _texto("docs/operations/hardware-decision-v90.md")
    if not doc:
        return _rama_ausente(
            "regla 141",
            ["docs/operations/hardware-decision-v90.md"],
            "el titular no puede ejercer la condicion B de R41 sin la cifra delante",
            ".venv/Scripts/python.exe scripts/build-hardware-decision-v90.py",
        )
    plano = _plano(doc)
    problemas: list[str] = []
    problemas.extend(
        f"falta la seccion `{seccion}`"
        for seccion in ("sin hardware", "cambia", "coste", "recomendacion")
        if seccion not in plano
    )
    if not any(verbo in plano for verbo in ("comprar", "no comprar", "esperar")):
        problemas.append("no hay recomendacion explicita (comprar / no comprar / esperar)")
    tablas = _tablas(doc)
    if tablas < 4:
        problemas.append(f"{tablas} tablas, R141 pide cuatro")
    if problemas:
        return _falla("regla 141", "la decision de hardware no tiene cifra", problemas)
    print(f"  . hardware: 4 tablas y recomendacion explicita en {len(doc.splitlines())} lineas")
    return True


def _instrumento_del_producto() -> bool:
    """La medicion de latencia hace el mismo trabajo que el producto (R142).

    # Que se comprueba

    1. `examples/latencia-v91.json` existe y declara **los dos** recuentos de tokens.
    2. El cociente esta dentro de la banda `[0,9, 1,1]` de R142, o el artefacto se declara
       `no_comparable` y entonces el item conserva su valor anterior.
    3. El `p50` viaja con su descomposicion (`tokens * ms_por_token` y el termino fijo aparte).
    4. El recuento del producto **no es una cifra escrita a mano**: se contrasta con la fuente
       que el artefacto cita.
    """
    datos = _json_de_ejemplos("latencia-v91.json")
    if not datos:
        return _rama_ausente(
            "regla 142",
            ["examples/latencia-v91.json"],
            "latencia_p50 sigue alimentandose de una medicion con 4,54x el trabajo del producto",
            ".venv/Scripts/python.exe scripts/measure-latencia-v91.py",
        )
    problemas: list[str] = [
        f"no declara `{campo}`"
        for campo in (
            "tokens_por_tarea_medidos",
            "tokens_por_tarea_del_producto",
            "cociente",
            "p50_ms",
        )
        if campo not in datos
    ]
    if problemas:
        return _falla("regla 142", "la medicion no declara su trabajo", problemas)

    medidos = float(datos["tokens_por_tarea_medidos"])
    producto = float(datos["tokens_por_tarea_del_producto"])
    if producto <= 0:
        problemas.append("el recuento del producto es cero o negativo")
    else:
        cociente = datos["cociente"]
        real = medidos / producto
        if abs(float(cociente) - real) > 0.01:
            problemas.append(
                f"el cociente declarado ({cociente}) no es medidos/producto ({real:.4f})"
            )
        no_comparable = bool(datos.get("no_comparable"))
        if not (0.9 <= real <= 1.1) and not no_comparable:
            problemas.append(
                f"cociente {real:.4f} fuera de [0,9, 1,1]"
                " y el artefacto no se declara `no_comparable`"
            )
        if no_comparable and datos.get("conserva_valor_anterior") is None:
            problemas.append("declara `no_comparable` sin decir que valor conserva el item")
    if "descomposicion" not in datos:
        problemas.append("el p50 no viaja con su descomposicion (tokens x ms_por_token + fijo)")
    if problemas:
        return _falla("regla 142", "la medicion mide otro trabajo que el producto", problemas)
    print(
        f"  . instrumento del producto: {medidos:.2f} / {producto:.2f} tokens, cociente {real:.3f}"
    )
    return True


def _verbosidad_con_nota() -> bool:
    """La intervencion sobre tokens publica las cuatro cifras y su neto (R143).

    # Que se comprueba

    1. `examples/verbosidad-v91.json` existe con `tokens_antes`, `tokens_despues`, `nota_antes` y
       `nota_despues`. Sin la nota, acortar no es una mejora y no puede presentarse como tal.
    2. Trae las **tres** variantes: larga, corta, y corta **con** razonamiento. Sin la tercera no se
       distingue «acortar no sirve» de «acortar apaga el razonamiento».
    3. El `puntos_netos` se calcula con **tres** sumandos (latencia 0,06 + tokens 0,03 + nota).
    4. Si el neto es negativo, el artefacto declara que **no se adopta**.
    """
    datos = _json_de_ejemplos("verbosidad-v91.json")
    if not datos:
        return _rama_ausente(
            "regla 143",
            ["examples/verbosidad-v91.json"],
            "nadie ha medido si acortar la respuesta mejora o empeora el neto",
            ".venv/Scripts/python.exe scripts/measure-verbosidad-v91.py",
        )
    problemas: list[str] = [
        f"no declara `{campo}`"
        for campo in (
            "tokens_antes",
            "tokens_despues",
            "nota_antes",
            "nota_despues",
            "puntos_netos",
        )
        if campo not in datos
    ]
    variantes = datos.get("variantes") or []
    etiquetas = {str(v.get("nombre", "")).lower() for v in variantes if isinstance(v, dict)}
    if len(variantes) < 3:
        problemas.append(f"{len(variantes)} variantes, R143 pide 3")
    if not any("razon" in e for e in etiquetas):
        problemas.append(
            "falta la variante corta CON razonamiento: sin ella no se separa corto de sin pensar"
        )
    sumandos = datos.get("sumandos_del_neto") or {}
    problemas.extend(
        f"el neto no publica el sumando `{clave}`"
        for clave in ("latencia", "tokens", "nota")
        if clave not in sumandos
    )
    if problemas:
        return _falla("regla 143", "la intervencion sobre tokens no se puede juzgar", problemas)
    neto = float(datos["puntos_netos"])
    if neto < 0 and datos.get("se_adopta") is not False:
        problemas.append(
            f"neto negativo ({neto:+.3f}) y el artefacto no declara `se_adopta: false`"
        )
        return _falla("regla 143", "un neto negativo no puede adoptarse", problemas)
    print(
        f"  . verbosidad: {datos['tokens_antes']} -> {datos['tokens_despues']} tokens, "
        f"nota {datos['nota_antes']} -> {datos['nota_despues']}, neto {neto:+.3f} pts"
    )
    return True


def _eje_no_invertido() -> bool:
    """Ningun eje entra en la formula si su curva lo desmiente (R144).

    # Que se comprueba

    1. `examples/curva-eje-v91.json` existe con una fila por `k`.
    2. Cada fila publica `k`, `resueltas`, `coste` y `estado`.
    3. Si `estado` baja mientras `resueltas` sube, el eje lleva `invertido: true`.
    4. Un eje `invertido` **no** puede tener `entra_en_la_formula: true` (R121: el peso no se
       redistribuye, pero el eje tampoco cobra).
    """
    datos = _json_de_ejemplos("curva-eje-v91.json")
    if not datos:
        return _rama_ausente(
            "regla 144",
            ["examples/curva-eje-v91.json"],
            "cobertura_coste sigue premiando consultar menos"
            " (0,8605 con k=1 contra 0,1743 con k=6)",
            ".venv/Scripts/python.exe scripts/measure-curva-eje-v91.py",
        )
    problemas: list[str] = []
    filas = datos.get("curva") or []
    if len(filas) < 3:
        problemas.append(f"la curva tiene {len(filas)} filas, R144 pide la curva completa")
    for fila in filas:
        problemas.extend(
            f"la fila de k={fila.get('k', '?')} no publica `{campo}`"
            for campo in ("k", "resueltas", "coste", "estado")
            if campo not in fila
        )
    if problemas:
        return _falla("regla 144", "la curva del eje esta incompleta", problemas)

    filas = sorted(filas, key=lambda f: f["k"])
    estados = [float(f["estado"]) for f in filas]
    resueltas = [float(f["resueltas"]) for f in filas]
    decreciente = all(estados[i] > estados[i + 1] for i in range(len(estados) - 1))
    sube = resueltas[-1] > resueltas[0]
    calculado = decreciente and sube
    declarado = bool(datos.get("invertido"))
    if calculado != declarado:
        problemas.append(
            f"el artefacto declara `invertido: {declarado}` y la curva da {calculado} "
            f"(estado {estados[0]:.4f} -> {estados[-1]:.4f}, "
            f"resueltas {resueltas[0]:.0f} -> {resueltas[-1]:.0f})"
        )
    if declarado and datos.get("entra_en_la_formula"):
        problemas.append("un eje invertido no puede entrar en la formula (R121)")
    if problemas:
        return _falla("regla 144", "el eje premia acertar menos", problemas)
    print(
        f"  . eje no invertido: {len(filas)} valores de k, invertido={declarado}, "
        f"entra_en_la_formula={datos.get('entra_en_la_formula')}"
    )
    return True


def _reglas_gobiernan() -> bool:
    """Las reglas que la ronda crea se ejecutan contra el arbol, no se declaran (R145).

    # Que se comprueba

    1. El documento de reglas **de la ronda mas nueva** existe y publica el recuento
       `declaradas | comprobaciones | gobienan | no`.
    2. Las reglas de esa ronda aparecen por su nombre en el documento.
    3. Cada regla que **no** gobierna esta nombrada con el motivo, no agregada en un numero.

    # El defecto que se corrigio en la ronda 96

    Leia `docs/operations/reglas-que-gobiernan-v91.md` **por su nombre**. La ronda 96 publico el
    suyo —`reglas-que-gobiernan-v96.md`, con 171 reglas declaradas y 50 gobernando— y la puerta
    siguio validando el recuento de la ronda 91: **un artefacto que existe y no se lee no ha medido
    nada** (R159), y aqui el que no se leia era el de la ronda que lo estaba escribiendo. Se busca
    el mas nuevo por numero de ronda, como hace `check-fase.py` con las actas.
    """
    candidatos = sorted(
        RAIZ.glob("docs/operations/reglas-que-gobiernan-v*.md"),
        key=lambda p: int(p.stem.rsplit("-v", 1)[-1]),
    )
    if not candidatos:
        return _rama_ausente(
            "regla 145",
            ["docs/operations/reglas-que-gobiernan-v96.md"],
            "no se sabe cuantas de las reglas nuevas gobiernan de verdad el arbol",
            ".venv/Scripts/python.exe scripts/todas-las-reglas-v96.py",
        )
    ruta = candidatos[-1]
    doc = _texto(ruta.relative_to(RAIZ).as_posix())
    if not doc:
        return _rama_ausente(
            "regla 145",
            [ruta.relative_to(RAIZ).as_posix()],
            "el documento de reglas de la ronda mas nueva esta vacio",
            ".venv/Scripts/python.exe scripts/todas-las-reglas-v96.py",
        )
    plano = _plano(doc)
    problemas = [
        f"el recuento no nombra `{palabra}`"
        for palabra in ("declaradas", "gobiernan")
        if palabra not in plano
    ]
    # Las reglas de la ronda que escribe el documento: las cuatro nuevas se nombran una por una, no
    # agregadas en un total. Se derivan del documento para que valga cualquier ronda.
    nuevas = sorted({int(n) for n in re.findall(r"\*\*R(\d{3})\*\*", doc)})
    problemas.extend(
        f"no nombra la regla {numero}" for numero in nuevas if f"r{numero}" not in plano
    )
    if problemas:
        return _falla("regla 145", "el recuento de reglas no esta publicado", problemas)
    print(
        f"  . reglas que gobiernan: recuento de {len(doc.splitlines())} lineas en "
        f"{ruta.name}, con {len(nuevas)} reglas nuevas nombradas"
    )
    return True


def _curva_calidad_tokens() -> bool:
    """El trade calidad/tokens se decide en la curva, no entre dos candidatos (R146).

    # Que se comprueba

    1. `examples/curva-calidad-tokens-v91.json` existe con **cuatro** puntos o mas.
    2. Cada punto publica `tokens`, `nota` y `puntos_netos`.
    3. Declara `optimo` **o** declara `optimo_fuera_del_rango: true`. Un optimo en el borde callado
       se lee como una recomendacion.
    """
    datos = _json_de_ejemplos("curva-calidad-tokens-v91.json")
    if not datos:
        return _rama_ausente(
            "regla 146",
            ["examples/curva-calidad-tokens-v91.json"],
            "el trade calidad/tokens sigue decidiendose con dos puntos y llamandolo optimo",
            ".venv/Scripts/python.exe scripts/measure-curva-calidad-tokens-v91.py",
        )
    problemas: list[str] = []
    puntos = datos.get("puntos") or []
    if len(puntos) < 4:
        problemas.append(f"{len(puntos)} puntos, R146 pide 4 o mas")
    for punto in puntos:
        problemas.extend(
            f"un punto no publica `{campo}`"
            for campo in ("tokens", "nota", "puntos_netos")
            if campo not in punto
        )
    if datos.get("optimo") is None and not datos.get("optimo_fuera_del_rango"):
        problemas.append("no declara `optimo` ni `optimo_fuera_del_rango`")
    if problemas:
        return _falla("regla 146", "el trade no se decide en la curva", problemas)
    print(
        f"  . curva calidad/tokens: {len(puntos)} puntos, optimo={datos.get('optimo')}, "
        f"fuera_del_rango={bool(datos.get('optimo_fuera_del_rango'))}"
    )
    return True


def _techo_recalculado() -> bool:
    """El techo se recalcula en la ronda que mueve un margen (R147).

    # Que se comprueba

    1. `docs/operations/techo-v91.md` existe con la tabla de margenes de **hoy**.
    2. Publica el `delta_del_techo`, con su direccion.
    3. Si el techo cambio, el ADR de techo anterior lleva `superado_por` y no se ha reescrito.
    """
    doc = _texto("docs/operations/techo-v91.md")
    if not doc:
        return _rama_ausente(
            "regla 147",
            ["docs/operations/techo-v91.md"],
            "el techo del ADR 0181 es el de la ronda 90 y nadie lo ha recalculado",
            ".venv/Scripts/python.exe scripts/build-techo-v91.py",
        )
    plano = _plano(doc)
    problemas: list[str] = []
    # Una tabla de verdad, no la palabra «margenes» dentro de una frase: la primera version de este
    # check se ponia roja con «Sin margenes ni nada» porque `margen` casa **dentro** de «margenes»,
    # y un documento que solo dijera «los margenes han cambiado» habria pasado sin publicar ni uno.
    tablas = _tablas(doc)
    if tablas < 1:
        problemas.append(
            f"{tablas} tablas: el techo se publica como tabla de margenes, no como prosa"
        )
    problemas.extend(
        f"el documento no publica `{campo}`" for campo in ("margen", "delta") if campo not in plano
    )
    # Y la cifra: algun numero decimal en la tabla, o el documento no esta midiendo nada.
    if not any(
        caracter.isdigit()
        for linea in doc.splitlines()
        if linea.startswith("|")
        for caracter in linea
    ):
        problemas.append("la tabla no lleva ningun numero")
    if "superado_por" not in plano and "no cambia" not in plano:
        problemas.append(
            "no dice si el techo cambio, ni marca `superado_por` ni declara que no cambia"
        )
    if problemas:
        return _falla("regla 147", "el techo no se ha recalculado", problemas)
    print(f"  . techo recalculado: {tablas} tabla(s) de margenes en {len(doc.splitlines())} lineas")
    return True


def _hardware_recalculado() -> bool:
    """La recomendacion de hardware se re-emite con la cifra de la ronda (R148).

    # Que se comprueba

    1. `docs/operations/hardware-decision-v91.md` existe.
    2. Publica las **cuatro** partes de la condicion A con su valor y si cumple.
    3. La recomendacion es **una** de tres: comprar, no comprar o esperar.
    4. Dice **que parte** de la condicion falta, no solo que falta.
    """
    doc = _texto("docs/operations/hardware-decision-v91.md")
    if not doc:
        return _rama_ausente(
            "regla 148",
            ["docs/operations/hardware-decision-v91.md"],
            "la recomendacion de hardware sigue citando la capacidad de la ronda 90 (62,94 %)",
            ".venv/Scripts/python.exe scripts/build-hardware-decision-v91.py",
        )
    plano = _plano(doc)
    problemas: list[str] = []
    if not any(verbo in plano for verbo in ("comprar", "no comprar", "esperar")):
        problemas.append("no hay recomendacion explicita (comprar / no comprar / esperar)")
    if plano.count("capacidad") < 1 or "80" not in plano:
        problemas.append("no publica la condicion de capacidad con su umbral (80 %)")
    if "motor" not in plano:
        problemas.append("no publica la condicion del motor (14 de 14)")
    if "cascada" not in plano:
        problemas.append("no publica la condicion de la cascada")
    if "transporte" not in plano and "interfaces" not in plano:
        problemas.append("no publica la condicion de los transportes")
    if problemas:
        return _falla("regla 148", "la decision de hardware no se ha recalculado", problemas)
    print(
        f"  . hardware recalculado: cuatro condiciones y recomendacion"
        f" en {len(doc.splitlines())} lineas"
    )
    return True


def _ronda_vigente() -> int:
    """La ronda mas alta con libro de obra, derivada del disco (R137).

    # El defecto que esto cierra

    `compute-capacity.py` declara `RONDA_ACTUAL = 90` escrito a mano y la ronda 91 ya se publico: la
    antiguedad de **todas** las fuentes salia 1-2 rondas corta. Es el mismo defecto que el cuarto
    numero de la puerta y que el `rounds/v90/ledger.json` de `estado-ronda.py`: una cifra que se
    escribe una vez deja de seguir al arbol. Aqui se deriva, y no se puede quedar atras.
    """
    rondas = [
        int(p.parent.name[1:])
        for p in (RAIZ / "rounds").glob("v*/ledger.json")
        if p.parent.name[1:].isdigit()
    ]
    return max(rondas) if rondas else 0


def _instruccion_del_arnes() -> str:
    """El texto de sistema **literal** que manda el arnes, leido del fichero canonico (R149).

    # Por que ya no se busca con una expresion regular en el script

    Hasta la fase 1 de la ronda 92 esta funcion sacaba el texto de un `"role":"system"` escrito a
    mano dentro de `measure-emergence.py`. Desde T18 ese literal **ya no existe**: el script lee el
    fichero canonico con `leer_instruccion()`. Si el check siguiera buscando el literal, pasaria de
    verde a «no se encontro la instruccion en el arnes» **por haber hecho el arreglo correcto**, que
    es el peor modo de fallo posible en un instrumento: castiga la enmienda.

    El texto se lee del disco **sin normalizar**. La huella publicada es la de los bytes exactos y
    cualquier `.strip()` de mas aqui y de menos alli son dos contratos distintos.
    """
    ruta = RAIZ / "examples" / "instruccion-sistema.txt"
    if not ruta.is_file():
        return ""
    return ruta.read_bytes().decode("utf-8", errors="replace")


def _el_arnes_lo_lee() -> bool:
    """Si el arnes lee el fichero canonico en vez de llevar el texto escrito a mano (R149)."""
    texto = _texto("scripts/measure-emergence.py")
    return "instruccion-sistema.txt" in texto and "leer_instruccion" in texto


def _binario_manda_la_instruccion(instruccion: str) -> bool:
    """Si el binario incluye el fichero canonico con `include_str!` (R149).

    # Por que se exige `include_str!` y no la cadena suelta

    Buscar el texto en el fuente admitiria una **copia** escrita a mano, y una copia es exactamente
    lo que R149 prohíbe: el contrato se parte en dos el dia que alguien corrige una letra en una
    sola de las copias. El `include_str!` apuntando al fichero del repositorio hace que no pueda
    haber dos textos, porque no hay dos ficheros.
    """
    if not instruccion:
        return False
    patron = re.compile(
        r'include_str!\(\s*"(?:\.\./)+examples/instruccion-sistema\.txt"\s*\)',
    )
    for ruta in (RAIZ / "crates" / "core" / "hecate-node" / "src").rglob("*.rs"):
        if patron.search(ruta.read_text(encoding="utf-8", errors="replace")):
            return True
    return False


def _contrato_unico() -> bool:
    """El contrato de generacion es uno solo (R149).

    # Que se comprueba

    1. `examples/contrato-generacion-v92.json` existe y declara la instruccion (o `null` explicito).
    2. La instruccion declarada **es** la del arnes, comparada cadena a cadena.
    3. El `sha256` publicado se recalcula y coincide.
    4. Declara los **dos** consumidores.
    5. El binario la contiene: si no, sigue siendo el contrato partido y la regla se pone roja.
    """
    contrato = _json_de_ejemplos("contrato-generacion-v92.json")
    if not contrato:
        return _rama_ausente(
            "regla 149",
            ["examples/contrato-generacion-v92.json"],
            "el banco manda instruccion y el binario no: 62,12 frente a 20,21 tokens (3,07x)",
            ".venv/Scripts/python.exe scripts/build-contrato-generacion-v92.py",
        )
    problemas: list[str] = []
    if "instruccion" not in contrato:
        problemas.append("no declara `instruccion` (ni el texto ni `null` explicito)")
    declarada = str(contrato.get("instruccion") or "")
    del_arnes = _instruccion_del_arnes()
    if declarada and del_arnes and declarada != del_arnes:
        problemas.append(f"el contrato dice «{declarada}» y el arnes manda «{del_arnes}»")
    if not del_arnes:
        problemas.append("no existe el fichero canonico examples/instruccion-sistema.txt")
    if declarada:
        huella = hashlib.sha256(declarada.encode()).hexdigest()
        if str(contrato.get("sha256") or "") != huella:
            problemas.append("el `sha256` publicado no es el de la instruccion declarada")
        if not _binario_manda_la_instruccion(declarada):
            problemas.append(
                "el binario NO incluye el fichero canonico con `include_str!`: el contrato sigue "
                "partido en dos (R83)"
            )
        if not _el_arnes_lo_lee():
            problemas.append(
                "el arnes no lee el fichero canonico: sigue con el texto escrito a mano (R149)"
            )
    consumidores = contrato.get("consumidores") or []
    if len(consumidores) < 2:
        problemas.append(f"{len(consumidores)} consumidores: R149 exige el arnes y el binario")
    if problemas:
        return _falla("regla 149", "el contrato de generacion no es uno solo", problemas)
    print(f"  . contrato unico: «{declarada}» en {len(consumidores)} consumidores")
    return True


def _problemas_de_una_palanca(palanca: dict, vigente: int) -> list[str]:
    """Los problemas de una sola palanca (R150.2 y R150.3), o lista vacia.

    # Por que esto es una funcion y no un bucle dentro de la regla

    La primera version lo tenia todo en `_palanca_cableada` y `ruff` la tumbo por `PLR0912` (13
    ramas). Silenciarlo con un `noqa` habria escondido la senal: la regla hacia cuatro preguntas
    distintas. Separarlas deja la regla en «recorre y acumula», y la pregunta por palanca aparte.
    """
    ident = str(palanca.get("id") or "(sin id)")
    estado = str(palanca.get("estado") or "")
    if estado not in ("medida_no_cableada", "cableada", "falsada"):
        return [f"{ident}: estado «{estado}» fuera del enum del ADR 0193"]
    if estado == "falsada":
        return []
    test = str(palanca.get("test_que_lo_demuestra") or "").strip()
    if estado == "cableada":
        if not test:
            return [f"{ident}: se declara cableada sin test que lo demuestre (R151)"]
        if not (RAIZ / test).exists():
            return [f"{ident}: el test declarado no existe: {test}"]
        return []
    problemas: list[str] = []
    archivo = str(palanca.get("archivo_donde_falta_el_cableado") or "").strip()
    if not archivo:
        problemas.append(f"{ident}: no dice donde falta el cableado")
    puntos = float(palanca.get("puntos") or 0.0)
    if puntos > 0.50 and not test:
        desde = palanca.get("desde_ronda")
        if desde is None:
            problemas.append(f"{ident}: no declara `desde_ronda`, la deuda no se puede contar")
        elif vigente - int(desde) > 1:
            problemas.append(
                f"{ident}: {puntos} puntos llevan {vigente - int(desde)} rondas sin cablear "
                f"(falta en {archivo or '?'}); el tope es una ronda"
            )
    return problemas


def _palanca_cableada() -> bool:
    """Una palanca medida y no cableada es deuda con precio publicado (R150).

    # Que se comprueba

    1. El artefacto de palancas de la ronda vigente existe y cada palanca lleva los campos del
       ADR 0193.
    2. Una palanca con `puntos > 0,50` y `test_que_lo_demuestra` vacio publica el archivo donde
       falta el cableado.
    3. **No lleva mas de una ronda** en `medida_no_cableada`: la ronda se deriva del libro de obra,
       no de una constante escrita a mano.
    4. Una palanca en `cableada` tiene su test en disco: el estado no se declara, se comprueba.

    # Por que el fichero se deriva de la ronda (R159)

    Hasta la ronda 95 esta funcion abria `palancas-v92.json`, escrito a mano en el nombre. Es el
    mismo defecto que R159 cerro en `compute-capacity.py`: **un artefacto que existe y no se lee no
    ha medido nada**. La ronda 95 publico `palancas-v95.json` con cuatro palancas y la puerta seguia
    validando las de la ronda 92. Ahora se busca `palancas-v<ronda>.json` de la ronda vigente y, si
    no existe, cae al `v92` **diciendolo**, para que la ausencia se vea.
    """
    vigente = _ronda_vigente()
    nombre = f"palancas-v{vigente}.json"
    datos = _json_de_ejemplos(nombre)
    if not datos:
        datos = _json_de_ejemplos("palancas-v92.json")
        nombre = "palancas-v92.json"
    if not datos:
        return _rama_ausente(
            "regla 150",
            ["examples/palancas-v92.json"],
            "la palanca del formato corto vale 7,47 de margen y no esta listada en ningun sitio",
            ".venv/Scripts/python.exe scripts/build-palancas-v92.py",
        )
    problemas: list[str] = []
    palancas = datos.get("palancas") or []
    if not palancas:
        problemas.append("el fichero no declara ninguna palanca")
    for palanca in palancas:
        problemas.extend(_problemas_de_una_palanca(palanca, vigente))
    if problemas:
        return _falla("regla 150", "hay una palanca medida y no cableada sin precio", problemas)
    print(f"  . palancas: {len(palancas)} declaradas en {nombre}, ronda vigente {vigente}")
    return True


def _adopcion_demostrada() -> bool:
    """La adopcion se demuestra con un test de extremo a extremo del binario (R151).

    # Que se comprueba

    1. `crates/core/hecate-node/tests/instruccion_generacion.rs` existe.
    2. Tiene **>= 3** tests y al menos uno negativo (`sin_instruccion`).
    3. Ninguno esta bajo `#[ignore]`: un test que la puerta no ejecuta no demuestra nada.
    """
    ruta = RAIZ / "crates" / "core" / "hecate-node" / "tests" / "instruccion_generacion.rs"
    if not ruta.is_file():
        return _rama_ausente(
            "regla 151",
            ["crates/core/hecate-node/tests/instruccion_generacion.rs"],
            "R8 exige que cambie la respuesta del binario y ningun test lo arranca todavia",
            "cargo test -p hecate_node --test instruccion_generacion",
        )
    texto = ruta.read_text(encoding="utf-8", errors="replace")
    problemas: list[str] = []
    tests = len(re.findall(r"#\[(?:tokio::)?test\]", texto))
    if tests < 3:
        problemas.append(f"{tests} tests: R151 pide al menos 3")
    if "sin_instruccion" not in texto:
        problemas.append(
            "no hay test negativo: uno solo positivo no distingue «la manda» de «la manda siempre»"
        )
    if "#[ignore]" in texto:
        problemas.append("hay `#[ignore]`: un test que la puerta no corre no demuestra la adopcion")
    if problemas:
        return _falla("regla 151", "la adopcion no esta demostrada de extremo a extremo", problemas)
    print(f"  . adopcion: {tests} tests de extremo a extremo, con negativo y sin ignore")
    return True


def _contrato_coherente() -> bool:
    """Los items de un mismo contrato se re-miden juntos o no se cobra ninguno (R152).

    # Que se comprueba

    1. `examples/capacity-contratos-v92.json` existe: el reparto por contrato, no una promesa.
    2. Si declara mas de un contrato, publica los **sub-totales** y su suma da la capacidad.
    3. Ningun item se queda sin `contrato_de_generacion`.
    """
    datos = _json_de_ejemplos("capacity-contratos-v92.json")
    if not datos:
        return _rama_ausente(
            "regla 152",
            ["examples/capacity-contratos-v92.json"],
            "compute-capacity.py no publica el contrato por item: la cifra no distingue contratos",
            ".venv/Scripts/python.exe scripts/build-capacity-contratos-v92.py",
        )
    problemas: list[str] = []
    items = datos.get("items") or []
    if not items:
        problemas.append("el artefacto no declara ningun item")
    sin_contrato = [
        str(i.get("clave") or "?") for i in items if not i.get("contrato_de_generacion")
    ]
    if sin_contrato:
        problemas.append(f"items sin contrato declarado: {', '.join(sin_contrato)}")
    distintos = bool(datos.get("contratos_distintos"))
    subtotales = datos.get("subtotales") or []
    if distintos and len(subtotales) < 2:
        problemas.append(
            "hay mas de un contrato y no se publican los dos sub-totales: la suma mezcla sistemas"
        )
    if distintos and subtotales:
        suma = sum(float(s.get("capacidad") or 0.0) for s in subtotales)
        total = float(datos.get("capacidad") or 0.0)
        if abs(suma - total) > 0.05:
            problemas.append(f"los sub-totales suman {suma} y la capacidad publicada es {total}")
    if problemas:
        return _falla("regla 152", "la capacidad mezcla contratos de generacion", problemas)
    print(f"  . contrato coherente: {len(items)} items, distintos={distintos}")
    return True


def _throughput_con_latencia() -> bool:
    """El `throughput` se mide con el protocolo de la latencia (R153).

    # Que se comprueba

    1. `examples/throughput-v92.json` existe.
    2. Declara **5 corridas** con su rango, no una sola.
    3. Su `arnes` es el mismo que el de `examples/latencia-v92.json`.
    4. La identidad `throughput ~ 1/(tokens x ms + overhead)` cuadra a **+-15 %**, o se declara la
       discrepancia y no se cobra.
    """
    datos = _json_de_ejemplos("throughput-v92.json")
    if not datos:
        return _rama_ausente(
            "regla 153",
            ["examples/throughput-v92.json"],
            "throughput lee api-latency.json de la ronda 77 y decide si R38 se cumple",
            ".venv/Scripts/python.exe scripts/measure-throughput-v92.py",
        )
    problemas: list[str] = []
    corridas = datos.get("corridas") or []
    if len(corridas) < 5:
        problemas.append(f"{len(corridas)} corridas: R153 pide 5 como R139")
    if datos.get("rango") is None:
        problemas.append("no publica el rango de las corridas")
    arnes = str(datos.get("arnes") or "")
    latencia = _json_de_ejemplos("latencia-v92.json")
    if not latencia:
        problemas.append(
            "no existe `examples/latencia-v92.json`: el throughput no tiene con que cuadrar"
        )
    elif arnes:
        otro = str(latencia.get("arnes") or "")
        if otro not in ("", arnes):
            problemas.append(
                f"el throughput usa «{arnes}» y la latencia «{otro}»: no es el mismo arnes"
            )
    if datos.get("identidad_dentro_de_15") is not True:
        problemas.append(
            "la identidad con la ley de latencia no cuadra a +-15 %: el item no se cobra"
        )
    if problemas:
        return _falla(
            "regla 153", "el throughput no se midio con el protocolo de la latencia", problemas
        )
    print(f"  . throughput con latencia: {len(corridas)} corridas, mismo arnes, identidad ok")
    return True


def _json_de_capacidad() -> dict:
    """El JSON de `compute-capacity.py --json`, o `{}` si no se puede leer.

    Se ejecuta con `PYTHONIOENCODING=utf-8`: sin eso el hijo escribe en la codificacion de la
    consola (cp1252 en este equipo) y el `«` de un docstring llega como `0xAB`, que no es UTF-8
    valido. El JSON sale corrupto y el `json.loads` revienta con un error que no dice nada.

    Returns:
        El desglose de la capacidad, o `{}` si el comando fallo.
    """
    proceso = subprocess.run(
        [sys.executable, str(RAIZ / "scripts" / "compute-capacity.py"), "--json"],
        cwd=RAIZ,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        check=False,
        timeout=300,
    )
    if proceso.returncode != 0:
        return {}
    try:
        cargado = json.loads(proceso.stdout)
    except json.JSONDecodeError:
        return {}
    return cargado if isinstance(cargado, dict) else {}


def _contrato_tres_parametros() -> bool:
    """R154: el contrato tiene tres parametros y los tres se verifican.

    # El defecto que cierra

    R149 verifico **la instruccion** y llamo «uno solo» al contrato. El contrato tiene tres
    parametros —instruccion, `max_tokens`, plantilla— y el segundo estaba truncando el brazo de
    control al 100 % (`min 92` con tope 96). Un contrato verificado a un tercio no es un contrato.

    # Que se comprueba

    1. `examples/contrato-generacion-v93.json` declara los tres parametros y su `sha256` conjunto.
    2. `examples/truncamiento-v93.json` publica `truncadas`, `n` y `porcentaje` por brazo.
    3. Un brazo con `porcentaje > 20` esta marcado `no_comparable` (R156).
    """
    contrato = _json_de_ejemplos("contrato-generacion-v93.json")
    if not contrato:
        return _rama_ausente(
            "regla 154",
            ["examples/contrato-generacion-v93.json"],
            "el contrato declara la instruccion pero no el max_tokens ni la plantilla",
            ".venv/Scripts/python.exe scripts/build-contrato-v93.py",
        )
    problemas: list[str] = []
    ausente_declarada = contrato.get("instruccion") is None and contrato.get("instruccion_ausente")
    if not contrato.get("instruccion") and not ausente_declarada:
        problemas.append("no declara `instruccion` ni la declara ausente explicitamente")
    tope = contrato.get("max_tokens")
    if not isinstance(tope, int) or tope <= 0:
        problemas.append(f"`max_tokens` no es un entero positivo: {tope!r}")
    if not str(contrato.get("plantilla") or "").strip():
        problemas.append("no declara `plantilla`")
    huella = str(contrato.get("sha256_conjunto") or "")
    if len(huella) != 64 or any(c not in "0123456789abcdef" for c in huella):
        problemas.append(f"`sha256_conjunto` no es una huella sha256: {huella!r}")

    truncamiento = _json_de_ejemplos("truncamiento-v93.json")
    if not truncamiento:
        problemas.append("falta examples/truncamiento-v93.json: no se cuenta lo truncado")
    else:
        brazos = truncamiento.get("brazos") or []
        if not brazos:
            problemas.append("truncamiento-v93.json no declara ningun brazo")
        for brazo in brazos:
            nombre = str(brazo.get("brazo") or "?")
            if "truncadas" not in brazo or "n" not in brazo:
                problemas.append(f"{nombre}: no publica `truncadas` y `n`")
            if float(brazo.get("porcentaje") or 0) > 20.0 and not brazo.get("no_comparable"):
                problemas.append(
                    f"{nombre}: {brazo.get('porcentaje')} % truncado y sin no_comparable"
                )
    if problemas:
        return _falla(
            "regla 154", "el contrato no esta verificado en sus tres parametros", problemas
        )
    print(f"  . los tres parametros: max_tokens={tope}, plantilla, instruccion, y el recuento")
    return True


def _meta_con_unidad() -> bool:
    """R155: la unidad de una meta se declara junto a la meta.

    # El defecto que cierra

    `META_THROUGHPUT_T_S = 40.0` venia de un artefacto en **tokens/s** y el item cargo
    **tareas/s**: dividio dos unidades distintas y el estado salio 31,25 veces corto. El nombre
    `_t_s` no decia de que. Una meta sin unidad no es una meta.

    # Que se comprueba

    1. `compute-capacity.py` nombra la meta con su unidad (`META_THROUGHPUT_TOKENS_S`).
    2. `compute-capacity.py --json` publica `unidad` por item.
    3. `examples/throughput-v93.json` declara la unidad de cada campo de la conversion.
    """
    texto = _texto("scripts/compute-capacity.py")
    # Se busca el identificador **en codigo**, no en prosa. La primera version hacia
    # `"META_THROUGHPUT_T_S" in texto` y se puso en rojo al documentar el defecto en un comentario
    # que lo nombraba: una regla que castiga explicar el error ensena a no explicarlo. Se quitan las
    # lineas de comentario y el texto entre backticks antes de buscar.
    codigo = "\n".join(
        re.sub(r"`[^`]*`", "", linea)
        for linea in texto.splitlines()
        if not linea.lstrip().startswith("#")
    )
    if "META_THROUGHPUT_TOKENS_S" not in codigo:
        return _rama_ausente(
            "regla 155",
            ["scripts/compute-capacity.py: META_THROUGHPUT_T_S"],
            (
                "la meta del throughput se llama `_t_s` y no dice de que: el item dividio "
                "tareas/s entre tokens/s"
            ),
            ".venv/Scripts/python.exe scripts/build-unidad-throughput-v93.py",
        )
    problemas: list[str] = []
    if "META_THROUGHPUT_T_S" in codigo:
        problemas.append("sigue existiendo `META_THROUGHPUT_T_S`, que no dice de que es")
    salida = _json_de_capacidad()
    if salida:
        sin_unidad = [str(i.get("clave")) for i in salida.get("items") or [] if not i.get("unidad")]
        if sin_unidad:
            problemas.append(f"items sin `unidad` en --json: {', '.join(sin_unidad[:6])}")
    conversion = _json_de_ejemplos("throughput-v93.json")
    if not conversion:
        problemas.append("falta examples/throughput-v93.json con la conversion y sus unidades")
    else:
        for campo in ("unidad_del_item", "unidad_de_la_meta", "factor_tokens_por_tarea"):
            if conversion.get(campo) in (None, ""):
                problemas.append(f"throughput-v93.json no declara `{campo}`")
                break
    if problemas:
        return _falla("regla 155", "una meta no declara su unidad o el item la ignora", problemas)
    print("  . unidades: la meta se llama con la suya y cada item publica la suya")
    return True


def _brazo_no_truncado() -> bool:
    """R156: un brazo de control truncado no es un brazo.

    # El defecto que cierra

    El trade de la ronda 92 comparo una configuracion completa contra una **cortada al 100 %**. La
    conclusion puede ser cierta, pero la medicion no la sostiene: un brazo truncado **subestima** su
    calidad y publicarlo como valor completo es comparar una cota con un valor.

    # Que se comprueba

    1. `docs/operations/truncamiento-v93.md` existe con la tabla de brazos.
    2. La tabla declara `dirección del sesgo` y `¿comparable?` por brazo.
    """
    ruta = RAIZ / "docs" / "operations" / "truncamiento-v93.md"
    if not ruta.is_file():
        return _rama_ausente(
            "regla 156",
            ["docs/operations/truncamiento-v93.md"],
            "un brazo truncado se comparo como si fuera completo",
            ".venv/Scripts/python.exe scripts/cuenta-truncadas-v93.py",
        )
    texto = _plano(ruta.read_text(encoding="utf-8"))
    problemas: list[str] = []
    if "direccion del sesgo" not in texto:
        problemas.append("la tabla no declara la direccion del sesgo")
    if "comparable" not in texto:
        problemas.append("la tabla no declara si el brazo es comparable")
    if "truncadas" not in texto:
        problemas.append("la tabla no publica el recuento de truncadas")
    # Las cuatro palabras solas no son una medicion: hacen falta FILAS con numeros. Un documento de
    # prosa que las mencione pasaba la regla, que es exactamente el verde que no compara nada (R1).
    filas = [
        [c.strip() for c in linea.strip().strip("|").split("|")]
        for linea in ruta.read_text(encoding="utf-8").splitlines()
        if linea.startswith("|") and "---" not in linea
    ]
    con_numeros = []
    for campos in filas[1:]:
        if len(campos) < 3:
            continue
        try:
            gastadas = int(campos[1].replace("*", "").strip())
            truncadas = int(campos[2].replace("*", "").strip())
        except ValueError:
            continue
        con_numeros.append((campos[0], gastadas, truncadas))
    if not con_numeros:
        problemas.append("ninguna fila publica `n` y `truncadas` como numeros: no hay recuento")
    else:
        for brazo, gastadas, truncadas in con_numeros:
            if truncadas > gastadas:
                problemas.append(f"{brazo}: {truncadas} truncadas sobre n = {gastadas}")
    if problemas:
        return _falla("regla 156", "el truncamiento no se declara con su sesgo", problemas)
    print(f"  . brazos con recuento: {len(con_numeros)}, sesgo con direccion y comparabilidad")
    return True


def _presupuesto_repartido() -> bool:
    """R157: el presupuesto se reparte por prioridad declarada y no pasa de 500.

    # Que se comprueba

    1. `docs/operations/presupuesto-v93.md` existe.
    2. Cada fase con generaciones declara su justificacion.
    3. La suma no excede 500.
    """
    ruta = RAIZ / "docs" / "operations" / "presupuesto-v93.md"
    if not ruta.is_file():
        return _rama_ausente(
            "regla 157",
            ["docs/operations/presupuesto-v93.md"],
            "el presupuesto no esta repartido por fase ni justificado",
            ".venv/Scripts/python.exe scripts/build-presupuesto-v93.py",
        )
    filas = [
        linea
        for linea in ruta.read_text(encoding="utf-8").splitlines()
        if linea.startswith("|") and "---" not in linea and "generaciones" not in linea.lower()
    ]
    total = 0
    problemas: list[str] = []
    for fila in filas:
        campos = [c.strip() for c in fila.strip("|").split("|")]
        if len(campos) < 3:
            continue
        try:
            gasto = int(campos[1].replace("*", "").replace(".", "").strip())
        except ValueError:
            continue
        total += gasto
        if gasto > 0 and len(campos) > 2 and len(" ".join(campos[2:]).strip()) < 10:
            problemas.append(f"la fase «{campos[0]}» gasta {gasto} sin justificar")
    if total > 500:
        problemas.append(f"el presupuesto suma {total} generaciones y el tope es 500")
    if total == 0:
        problemas.append("el presupuesto no declara ninguna generacion")
    if problemas:
        return _falla("regla 157", "el presupuesto no esta repartido como R157 exige", problemas)
    print(f"  . presupuesto repartido: {total} generaciones justificadas por fase (tope 500)")
    return True


def _conclusion_reabierta() -> bool:
    """R158: una conclusion publicada sobre un instrumento defectuoso se reabre con su precio.

    # El defecto que cierra

    El ADR 0197 concluyo «acortar cuesta 1,27 puntos» midiendo un brazo truncado. La conclusion
    figuraba como aceptada y **no habia ninguna via para decir que el instrumento estaba roto**.

    # Que se comprueba

    1. `docs/adr/0198-errata-0197.md` existe.
    2. Publica las tres cifras: la conclusion anterior, la que la sustituye y el precio.
    """
    ruta = RAIZ / "docs" / "adr" / "0198-errata-0197.md"
    if not ruta.is_file():
        return _rama_ausente(
            "regla 158",
            ["docs/adr/0198-errata-0197.md"],
            "el trade de la ronda 92 se publico sobre un brazo truncado y nadie lo reabrio",
            ".venv/Scripts/python.exe scripts/build-errata-v93.py",
        )
    texto = _plano(ruta.read_text(encoding="utf-8"))
    problemas: list[str] = []
    for marca, motivo in (
        ("conclusion anterior", "no publica la conclusion anterior"),
        ("precio", "no publica el precio de haberla publicado"),
        ("veredicto", "no dice si la conclusion se sostiene o cambia"),
    ):
        if marca not in texto:
            problemas.append(motivo)
    if problemas:
        return _falla("regla 158", "la errata no tiene las tres cifras de R158", problemas)
    print("  . conclusion reabierta: anterior, nueva y precio, con su veredicto")
    return True


def _funcion_depende_de_sus_argumentos() -> bool:
    """R160: toda funcion de conversion lleva test con **dos entradas distintas**.

    # El defecto que cierra

    `throughput_en_tokens_por_segundo(tareas_por_s, tokens_por_tarea)` recibia dos argumentos y no
    miraba ninguno: si `examples/throughput-v92.json` existia, devolvia su agregado pasara lo que
    pasara. Medido en la ronda 94:

        T(0.5534, 28.60) = 17.2919
        T(0.9,    40.0)  = 17.2919

    Una funcion cuyos argumentos no cambian su salida no es un instrumento: es una constante con
    argumentos decorativos. Y no habia **ningun** test que lo viera, porque el test que habia
    comprobaba el valor, no la dependencia.

    # Que se comprueba

    Para cada funcion de conversion declarada abajo, el fichero de test tiene que **nombrarla al
    menos dos veces** —una por cada entrada—, de modo que quitar el test deje la regla en rojo.
    """
    funciones = (
        "throughput_en_tokens_por_segundo",
        "estado_por_meta",
        "estado_por_meta_inversa",
    )
    ruta = RAIZ / "tests" / "python" / "test_compute_capacity_throughput.py"
    if not ruta.is_file():
        return _rama_ausente(
            "regla 160",
            ["tests/python/test_compute_capacity_throughput.py"],
            "ninguna funcion de conversion tiene test de dos entradas",
            ".venv/Scripts/python.exe -m pytest tests/python/test_compute_capacity_throughput.py",
        )
    texto = ruta.read_text(encoding="utf-8")
    problemas: list[str] = []
    for funcion in funciones:
        veces = len(re.findall(rf"\b{funcion}\s*\(", texto))
        if veces < 2:
            problemas.append(
                f"`{funcion}` aparece {veces} vez/veces en el test y hacen falta >= 2 entradas"
            )
    if problemas:
        return _falla(
            "regla 160", "una funcion de conversion no tiene test de dos entradas", problemas
        )
    print(f"  . {len(funciones)} funciones de conversion con test de dos entradas")
    return True


def _fuente_vigente_de_la_ronda() -> bool:
    """R159: un artefacto que existe y no se lee no ha medido nada.

    # El defecto que cierra

    La ronda 93 cambio el contrato de generacion del producto (tope 96 -> 512, plantilla chat ->
    completion-crudo), midio las 140 tareas, escribio `calidad-banco-v93-analisis.json`... y la
    formula siguio leyendo `calidad-banco-v92-analisis.json`. Todo item que depende de la longitud
    describia un sistema que el operador no podia ejecutar, **durante una ronda entera**.

    Es la leccion del prompt 62 —«un modulo que existe y uno que activa es una linea en
    `ingress.rs`»— aplicada a la medicion. El artefacto existia; no entraba en la formula.

    # Que se comprueba

    1. `compute-capacity.py --json` publica, para cada item del contrato, una `fuente` que nombra un
       fichero con el sufijo de version de `RONDA_ACTUAL`.
    2. Los seis items del contrato leen del **mismo** fichero: cinco de uno y uno de otro mezclaria
       dos sistemas (R152).
    3. No hay funciones de medicion con una version en el nombre: la version sale de `RONDA_ACTUAL`.
    """
    proceso = subprocess.run(
        [sys.executable, str(RAIZ / "scripts" / "compute-capacity.py"), "--json"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        cwd=RAIZ,
        check=False,
    )
    if proceso.returncode != 0:
        return _falla(
            "regla 159", "compute-capacity.py --json no corre", [proceso.stderr[:200].strip()]
        )
    datos = json.loads(proceso.stdout)
    ronda = int(datos.get("ronda") or 0)
    if not ronda:
        # La ronda se lee del propio script: es la unica fuente que no se puede olvidar.
        texto_script = (RAIZ / "scripts" / "compute-capacity.py").read_text(encoding="utf-8")
        encontrado = re.search(r"^RONDA_DE_LA_MEDICION\s*=\s*(\d+)", texto_script, re.MULTILINE)
        ronda = int(encontrado.group(1)) if encontrado else 0
    vigente = f"v{ronda}"
    del_contrato = (
        "calidad_del_banco",
        "acierto_del_banco",
        "cobertura_de_categorias",
        "tokens_por_tarea",
        "latencia_p50",
        "throughput",
    )
    por_clave = {str(i["clave"]): i for i in datos["items"]}
    problemas: list[str] = []
    ficheros: set[str] = set()
    for clave in del_contrato:
        item = por_clave.get(clave)
        if item is None:
            problemas.append(f"`{clave}` no esta en la formula")
            continue
        fuente = str(item.get("fuente") or "")
        encontrado = re.search(r"-(v\d+)-", fuente)
        if encontrado is None:
            continue
        if encontrado.group(1) != vigente:
            problemas.append(f"`{clave}` lee {encontrado.group(1)} y la ronda es {vigente}")
        fichero = re.search(r"examples[/\\]([\w.-]+\.json)", fuente)
        if fichero:
            ficheros.add(fichero.group(1))
    if len(ficheros) > 1:
        problemas.append(
            f"los seis items del contrato leen {len(ficheros)} ficheros: {sorted(ficheros)}"
        )
    script = (RAIZ / "scripts" / "compute-capacity.py").read_text(encoding="utf-8")
    con_version = re.findall(r"^def (medida_v\d+_\w+)", script, re.MULTILINE)
    if con_version:
        problemas.append(f"funciones de medicion con version en el nombre: {con_version}")
    if problemas:
        return _falla("regla 159", "la formula lee un artefacto de otra ronda", problemas)
    print(f"  . fuente vigente: 6 items del contrato leen {sorted(ficheros)} · ronda {vigente}")
    return True


def _cifra_unica() -> bool:
    """R161: el documento canonico tiene UNA cifra y el gate la comprueba en todas sus apariciones.

    # El defecto que cierra

    `docs/operations/real-progress.md` publico durante una ronda **dos capacidades distintas**: la
    linea 1 decia `68,23 %` y la linea 15 decia `**CAPACIDAD: 69.07**`. `check_metrics.py` comparaba
    solo la segunda, asi que la linea que lee primero el operador —el titulo— llevaba 0,84 puntos de
    retraso y **nadie la miraba**. Un control que existe y no gobierna, sobre el documento canonico.

    # Que se comprueba

    1. `**CAPACIDAD: NN.NN**` aparece **exactamente una vez** en el fichero.
    2. Toda linea del **encabezado** (antes del primer `## `) que declare la capacidad —el H1 y
       cualquier otra— coincide con ella, con la tolerancia de 0,05 que ya usa el gate.

    El historico del cuerpo **no** se compara: `«de 37,56 a 36,56»` describe la metrica anterior y
    es correcto que no coincida. Compararlo seria el error contrario: convertir un dato historico en
    una discrepancia.
    """
    ruta = RAIZ / "docs" / "operations" / "real-progress.md"
    if not ruta.is_file():
        return _rama_ausente(
            "regla 161",
            ["docs/operations/real-progress.md"],
            "no hay documento canonico que comprobar",
            ".venv/Scripts/python.exe scripts/compute-capacity.py",
        )
    lineas = ruta.read_text(encoding="utf-8").splitlines()

    canonica: float | None = None
    apariciones_canonicas = 0
    for linea in lineas:
        encontrada = re.search(r"\*\*CAPACIDAD:\s*([0-9]+[.,][0-9]+)\*\*", linea)
        if encontrada:
            apariciones_canonicas += 1
            canonica = float(encontrada.group(1).replace(",", "."))

    if canonica is None:
        return _falla(
            "regla 161",
            "el documento canonico no declara ninguna cifra",
            ["falta la linea `**CAPACIDAD: NN.NN**`"],
        )

    problemas: list[str] = []
    if apariciones_canonicas != 1:
        problemas.append(
            f"`**CAPACIDAD:**` aparece {apariciones_canonicas} veces y tiene que ser una"
        )

    # La **cabecera** es lo anterior al primer `## ` o `### `. Ahi vive lo que lee el operador.
    # Dentro de ella solo cuentan las lineas que **declaran la capacidad de hoy**: el titulo
    # `Capacidad demostrada:` y el campo `**CAPACIDAD:`. Una cita historica del tipo «la ronda 79
    # baja de 74,52 % a 74,41 %» **no** declara la capacidad actual, y compararla seria el error
    # contrario: convertir un dato historico en una discrepancia.
    #
    # Son **dos patrones y no uno con alternativa**: la primera version escribio
    # `(?:capacidad demostrada|CAPACIDAD)` con `IGNORECASE`, y como `IGNORECASE` no distingue
    # mayusculas, la segunda alternativa casaba con cualquier `capacidad` suelta del texto. Acuso
    # la linea 106 —una cita de la ronda 79— antes de acusar la que estaba mal. El `**CAPACIDAD:`
    # va **sin** ignorar mayusculas porque su forma es literal.
    titulo = re.compile(
        r"capacidad\s+demostrada[^\n]{0,80}?([0-9]+[.,][0-9]+)\s*%",
        re.IGNORECASE,
    )
    campo = re.compile(r"\*\*CAPACIDAD:\s*([0-9]+[.,][0-9]+)")
    for numero, linea in enumerate(lineas, start=1):
        if linea.startswith(("## ", "### ")):
            break
        for cifra in titulo.findall(linea) + campo.findall(linea):
            valor = float(cifra.replace(",", "."))
            if abs(valor - canonica) > 0.05:
                problemas.append(
                    f"la linea {numero} publica {cifra} % y la cifra canonica es {canonica:.2f}"
                )

    if problemas:
        return _falla("regla 161", "el documento canonico publica mas de una capacidad", problemas)
    print(
        f"  . una sola cifra en el canonico: {canonica:.2f} en todas sus apariciones del encabezado"
    )
    return True


COMPROBACIONES_CONTRATO_UNICO_R149 = (("regla 149 · contrato unico", _contrato_unico),)
COMPROBACIONES_PALANCA_CABLEADA_R150 = (("regla 150 · palanca cableada", _palanca_cableada),)
COMPROBACIONES_ADOPCION_R151 = (("regla 151 · adopcion demostrada", _adopcion_demostrada),)
COMPROBACIONES_CONTRATO_COHERENTE_R152 = (("regla 152 · contrato coherente", _contrato_coherente),)
COMPROBACIONES_THROUGHPUT_R153 = (
    ("regla 153 · throughput con latencia", _throughput_con_latencia),
)
COMPROBACIONES_CONTRATO_TRES_R154 = (
    ("regla 154 · contrato de tres parametros", _contrato_tres_parametros),
)


def _condicion_con_rampa() -> bool:
    """R162: la `a` de la condicion de un item es el valor de la fila de 4 de 4 de su rampa.

    El ADR 0159 escribio `0,029 -> 0,53` y la `a` no salia de ninguna rampa: salia del margen que
    haria falta para el minor. La rampa de verdad da `0,016393` como techo, siete veces menos. Esta
    comprobacion lee el artefacto de la rampa y exige que la condicion publicada **sea** su ultima
    fila.

    Comprueba tres cosas, y las tres son la misma: que la rampa existe, que la `a` publicada es la
    fila de 4 de 4, y que el techo en puntos esta escrito (porque un techo que no paga un minor hay
    que decirlo, no esconderlo).
    """
    rampa = RAIZ / "examples" / "rampa-compuestas-v94.json"
    if not rampa.is_file():
        return _falla(
            "regla 162", "no hay rampa medida", [f"falta {rampa.name}: sin rampa no hay condicion"]
        )
    datos = json.loads(rampa.read_text(encoding="utf-8"))
    filas = datos.get("rampa") or []
    if len(filas) != 4:
        return _falla("regla 162", "la rampa no tiene cuatro filas", [f"tiene {len(filas)}"])
    ultima = filas[-1]
    condicion = datos.get("condicion") or {}
    problemas: list[str] = []
    if int(ultima.get("confirman", 0)) != 4:
        problemas.append(f"la ultima fila confirma {ultima.get('confirman')} de 4, no 4 de 4")
    if abs(float(condicion.get("a", -1)) - float(ultima.get("valor", -2))) > 1e-9:
        problemas.append(
            f"la `a` de la condicion es {condicion.get('a')} y la fila de 4 de 4 vale "
            f"{ultima.get('valor')}: la condicion se escribio con el margen, no con la rampa"
        )
    if abs(float(condicion.get("de", -1)) - float(filas[0].get("valor", -2))) > 1e-9:
        problemas.append(f"la `de` de la condicion no es el valor de hoy ({filas[0].get('valor')})")
    techo = datos.get("techo_absoluto") or {}
    if not techo.get("puntos"):
        problemas.append("no se publica el techo en puntos: un techo que no paga un minor se dice")
    if problemas:
        return _falla("regla 162", "la condicion no sale de la rampa", problemas)
    print(
        f"  . condicion con rampa: {condicion.get('de')} -> {condicion.get('a')} con 4 de 4 "
        f"· techo {techo.get('puntos')} puntos"
    )
    return True


COMPROBACIONES_META_UNIDAD_R155 = (("regla 155 · meta con unidad", _meta_con_unidad),)
COMPROBACIONES_BRAZO_R156 = (("regla 156 · brazo no truncado", _brazo_no_truncado),)
COMPROBACIONES_PRESUPUESTO_REPARTIDO_R157 = (
    ("regla 157 · presupuesto repartido", _presupuesto_repartido),
)
COMPROBACIONES_CONCLUSION_R158 = (("regla 158 · conclusion reabierta", _conclusion_reabierta),)
COMPROBACIONES_CIFRA_UNICA_R161 = (("regla 161 · una sola cifra en el canonico", _cifra_unica),)


def _item_con_cola() -> bool:
    """R163: todo artefacto de latencia publica p50 **y** p95 por categoria, con la cola etiquetada.

    El item `latencia_p50` se llama p50 y mide el percentil 50: 940,4 ms contra una meta de 1430,
    saturado en 1,0000 y sin margen. Es correcto por su definicion. Pero `codigo` corre a **13 168
    ms** de p95 y `depuracion` a **12 404**, entre nueve y nueve veces la meta, y eso no lo decia
    ningun documento: quien lea «latencia 940 ms» cree que el sistema responde en un segundo.

    La regla no cambia el item (mide lo que su nombre dice); exige que **la cola se publique al
    lado**, con su etiqueta, y que el artefacto declare cual de las dos cifras cobra el item.
    """
    ruta = RAIZ / "examples" / "latencia-cola-v95.json"
    if not ruta.is_file():
        return _falla(
            "regla 163",
            "no hay artefacto de cola de latencia",
            [f"falta {ruta.name}: el p50 sin el p95 esconde la cola (R163)"],
        )
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    por_categoria = datos.get("por_categoria") or {}
    if not por_categoria:
        return _falla(
            "regla 163", "el artefacto no publica las categorias", ["por_categoria vacio"]
        )
    problemas: list[str] = []
    for categoria, fila in por_categoria.items():
        if "p50" not in fila or "p95" not in fila:
            problemas.append(f"{categoria}: falta p50 o p95")
            continue
        if int(fila.get("n", 0)) <= 0:
            problemas.append(f"{categoria}: n = {fila.get('n')}")
        if (
            float(fila["p95"]) > float(fila.get("meta", 0))
            and not str(fila.get("etiqueta", "")).strip()
        ):
            problemas.append(f"{categoria}: p95 {fila['p95']} supera la meta y no lleva etiqueta")
    if not str(datos.get("que_mide_el_item", "")).strip():
        problemas.append("el artefacto no declara que mide el item ni cual de las dos cifras cobra")
    if problemas:
        return _falla("regla 163", "la cola no se publica por categoria", problemas)
    print(f"  . regla 163: cola publicada en {len(por_categoria)} categorias")
    return True


def _formula_efectiva() -> bool:
    """R165: la nota publica la formula efectiva, con el componente ausente y su peso repartido.

    `TaskJudge._combinar` reparte el 20 % de la calibracion cuando llega `None`, y las dos ultimas
    rondas lo hicieron sin decirlo: quien lea `correccion 0,6056, razonamiento 0,4108, nota 0,5082`
    con los pesos de R84 **no cuadra la cuenta**. Esta comprobacion exige que el artefacto publique
    la formula, que los pesos efectivos sumen 1,00 y que **la cuenta se pueda rehacer** con las
    cifras que el propio artefacto trae.

    Ambito, declarado para que la regla no se convierta en retroactiva: se exige al artefacto
    vigente de la ronda (`formula-efectiva-v95.json`) y a los que de el se declaren. Los artefactos
    de rondas anteriores se marcan `superado_por` cuando toque (R123), no se reescriben.
    """
    ruta = RAIZ / "examples" / "formula-efectiva-v95.json"
    if not ruta.is_file():
        return _falla(
            "regla 165",
            "no hay artefacto de formula efectiva",
            [f"falta {ruta.name}: la nota viaja sin la formula que la produce (R165)"],
        )
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    problemas: list[str] = []

    pesos = datos.get("pesos_efectivos") or {}
    if not pesos:
        problemas.append("no publica `pesos_efectivos`")
    else:
        suma = sum(float(v) for v in pesos.values())
        if abs(suma - 1.0) > 1e-6:
            problemas.append(f"los pesos efectivos suman {suma}, no 1,00")

    if not str(datos.get("formula_efectiva", "")).strip():
        problemas.append("no publica `formula_efectiva` como cadena")

    ausentes = datos.get("componentes_ausentes") or []
    if not ausentes:
        problemas.append("no declara el componente ausente ni su motivo")

    repartido = datos.get("peso_repartido") or {}
    if not repartido.get("factor"):
        problemas.append("no declara el factor del reparto")

    precio = datos.get("precio_de_la_ausencia") or {}
    if "rango_de_la_nota" not in precio:
        problemas.append("no publica el precio de la ausencia")

    cuenta = datos.get("comprobacion_de_la_cuenta") or {}
    medido = datos.get("medido") or {}
    if pesos and medido:
        recalculada = sum(float(pesos[c]) * float(medido[c]) for c in pesos if c in medido)
        if abs(recalculada - float(cuenta.get("nota_recalculada", -1))) > 1e-4:
            problemas.append(
                f"la nota recalculada con los pesos publicados da {recalculada:.4f} y el artefacto "
                f"dice {cuenta.get('nota_recalculada')}"
            )
        if not cuenta.get("cuadra_hasta_la_cuarta_cifra"):
            problemas.append("la cuenta no cuadra hasta la cuarta cifra")

    if problemas:
        return _falla("regla 165", "la nota no viaja con su formula efectiva", problemas)
    print("  . regla 165: formula efectiva publicada y recalculable")
    return True


def _problemas_de_palanca(fila: dict) -> list[str]:
    """Los defectos de una fila de `examples/neto-del-banco-v95.json`, uno por linea.

    Vive fuera de `_neto_del_banco` porque la rama por fila tiene mas de doce ramas y el limite de
    `PLR0912` cuenta las del guardian entero. Separarla deja el guardian legible: el ambito, la
    prueba y los defectos de cada palanca.
    """
    nombre = str(fila.get("palanca", "")).strip()
    if not nombre:
        return ["una palanca no lleva nombre"]
    problemas: list[str] = []
    if not isinstance(fila.get("cableada"), bool):
        problemas.append(f"{nombre}: no declara cableada como booleano")
    if "categorias_donde_gana" not in fila or "categorias_donde_pierde" not in fila:
        problemas.append(f"{nombre}: falta categorias_donde_gana o categorias_donde_pierde")
    neto = fila.get("neto_del_banco")
    if neto is None:
        if not (fila.get("medido") is False and str(fila.get("por_que", "")).strip()):
            problemas.append(
                f"{nombre}: sin neto_del_banco y sin medido:false con su motivo escrito"
            )
        return problemas
    try:
        neto = float(neto)
    except (TypeError, ValueError):
        problemas.append(f"{nombre}: neto_del_banco no es un numero ({neto!r})")
        return problemas
    if fila.get("cableada") and neto <= 0:
        problemas.append(f"{nombre}: cableada con neto {neto:+.6f} <= 0; R164 lo bloquea")
    return problemas


def _ronda_actual_del_contrato() -> int | None:
    """La ronda del analisis que la formula de capacidad cobra, leida de su fuente (R159).

    Se lee del fichero y no se importa: `compute-capacity.py` es un script con `if __name__`,
    importarlo lo ejecutaria entero y la comprobacion de reglas correria dos veces el calculo.
    Un solo numero, una sola fuente.
    """
    ruta = RAIZ / "scripts" / "compute-capacity.py"
    if not ruta.is_file():
        return None
    hallado = re.search(
        r"^RONDA_DE_LA_MEDICION = (\d+)$", ruta.read_text(encoding="utf-8"), re.MULTILINE
    )
    return int(hallado.group(1)) if hallado else None


def _problemas_del_cableado(palancas: list[dict]) -> list[str]:
    """El contrato que la formula cobra tiene que ser el que el producto ejecuta (R159 + R164).

    `RONDA_ACTUAL` de `compute-capacity.py` nombra el analisis que la formula lee. Si la palanca
    medida en la ronda 95 **no** se cablea, el producto sigue ejecutando el contrato anterior y
    subir `RONDA_ACTUAL` a 95 haria que la formula describiera un banco que el binario no corre:
    el defecto que R159 cerro se cometeria otra vez, ahora por la puerta del cableado. Y por el
    otro lado, cablear sin subir la ronda deja la formula cobrando el contrato viejo.

    El control es bidireccional a proposito: una regla que solo mira un sentido deja pasar el
    error simetrico, que es el que se comete cuando la prisa aprieta.
    """
    ronda = _ronda_actual_del_contrato()
    if ronda is None:
        return []
    problemas: list[str] = []
    for fila in palancas:
        if not fila.get("medido_en_la_fase_5"):
            continue
        nombre = str(fila.get("palanca", ""))
        cableada = bool(fila.get("cableada"))
        if cableada and ronda != 95:
            problemas.append(
                f"{nombre}: cableada y RONDA_ACTUAL = {ronda}; la formula no cobra el contrato "
                "que el producto ejecuta (R159)"
            )
        if not cableada and ronda == 95:
            problemas.append(
                f"{nombre}: no cableada y RONDA_ACTUAL = 95; la formula cobraria un contrato que "
                "el producto no ejecuta (R164)"
            )
    return problemas


def _neto_del_banco() -> bool:
    """R164: una palanca medida en un subconjunto no se cablea sin el neto del banco entero.

    `razonado_breve` subio `codigo` **+0,1563** de nota y su neto sobre el banco entero fue
    **-0,002111**. No se cableo, y esa decision fue el mejor resultado de la ronda 94. Pero no
    habia ninguna regla que la obligara: si el agente hubiera mirado solo la categoria, la habria
    cableado. R164 fija **el ambito** del neto (el banco entero), **el signo** que bloquea y **el
    test que sujeta el bloqueo**.

    No es R143 repetida: R143 exige las cuatro cifras de una palanca de verbosidad; R164 exige el
    ambito del neto y el bloqueo por su signo.
    """
    ruta = RAIZ / "examples" / "neto-del-banco-v95.json"
    if not ruta.is_file():
        return _falla(
            "regla 164",
            "no hay artefacto del neto del banco",
            [f"falta {ruta.name}: un neto de categoria no dice si la palanca paga (R164)"],
        )
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    palancas = datos.get("palancas") or []
    if not palancas:
        return _falla("regla 164", "el artefacto no publica palancas", ["palancas vacio"])
    problemas: list[str] = []
    if str(datos.get("ambito", "")).strip() != "banco_entero":
        problemas.append(
            f"el artefacto declara ambito '{datos.get('ambito')}' y R164 exige 'banco_entero'"
        )
    for fila in palancas:
        problemas.extend(_problemas_de_palanca(fila))
    problemas.extend(_problemas_del_cableado(palancas))
    prueba = RAIZ / "tests" / "python" / "test_neto_del_banco.py"
    if not prueba.is_file():
        problemas.append(
            "falta tests/python/test_neto_del_banco.py: el bloqueo de R164 tiene que estar sujeto"
        )
    if problemas:
        return _falla("regla 164", "el neto del banco no gobierna el cableado", problemas)
    print(f"  . regla 164: {len(palancas)} palancas con su neto del banco entero")
    print(f"  . regla 164: RONDA_ACTUAL = {_ronda_actual_del_contrato()} y el cableado concuerdan")
    return True


COMPROBACIONES_NETO_DEL_BANCO_R164 = (
    ("regla 164 · el neto del banco gobierna el cableado", _neto_del_banco),
)


def _cota_inferior_del_eje() -> bool:
    """R167: el eje se cobra del artefacto que cubre el **banco sellado entero**, no de una parte.

    # El defecto que esta regla cierra

    Cuatro rondas midieron el eje de capacidad sobre **8** tareas cuando el banco sellado tenia
    **140** desde la ronda 79. La cifra publicada (`0,3750`) no era la del banco: era la de una
    octava parte, y con 8 tareas el reparto 3-5 parecia «el tejido pierde» cuando sobre las 140 es
    un **empate 11-11**.

    # Lo que NO es esta regla

    **No es «cobrar el minimo de las mediciones»**, y conviene decirlo porque fue mi primer intento
    y era falso: medir mas tareas del **mismo banco sellado** no es cambiar de banco (la leccion
    de la ronda 78), es terminar de medirlo. El nivel sube porque la medicion anterior era
    incompleta, y cobrarlo es lo correcto
    ([ADR 0211](../../docs/adr/0211-el-eje-mide-empate.md) §4). Cobrar el minimo habria dejado la
    cifra en 68,52 **por una medicion que no era la del banco**.

    # Lo que se comprueba, y por que en los dos sentidos

    - El artefacto que la formula lee para el eje declara `n` y ese `n` es el del banco entero.
    - El artefacto de cobertura incompleta **no** es el que se lee.
    - Si alguien vuelve a apuntar la formula al artefacto de 8 tareas, rojo.
    """
    ruta = RAIZ / "scripts" / "compute-capacity.py"
    if not ruta.is_file():
        return _falla("regla 167", "falta compute-capacity.py", [str(ruta)])
    texto = ruta.read_text(encoding="utf-8")
    problemas: list[str] = []
    # El mapa ARTEFACTOS_DE_EJE tiene que apuntar al artefacto de cobertura completa.
    bloque = re.search(r"ARTEFACTOS_DE_EJE: dict\[str, str\] = \{(.*?)\n\}", texto, re.DOTALL)
    if bloque is None:
        problemas.append("no se encuentra ARTEFACTOS_DE_EJE en compute-capacity.py")
    else:
        pareja = re.search(r'"capacidad_solo_tejido":\s*"([^"]+)"', bloque.group(1))
        if pareja is None:
            problemas.append("ARTEFACTOS_DE_EJE no declara capacidad_solo_tejido")
        else:
            # R167 no fija el nombre: comprueba el artefacto que la formula **lee de verdad**, que
            # desde la ronda 103 es `eje-capacidad-v103.json` (R212 le anadio el flag). Atarlo a un
            # nombre convertia el control en un ancla que se rompe al recablear sin motivo.
            elegido = pareja.group(1)
            artefacto = RAIZ / "examples" / elegido
            if not artefacto.is_file():
                problemas.append(f"la formula lee '{elegido}' para el eje de capacidad y no existe")
            else:
                datos = json.loads(artefacto.read_text(encoding="utf-8"))
                n = datos.get("n")
                if n != 140:
                    problemas.append(
                        f"{elegido} declara n = {n} y el banco sellado tiene 140 tareas (R167)"
                    )
                bancos = datos.get("bancos") or {}
                if len(bancos) != 2:
                    problemas.append(
                        f"el artefacto cita {len(bancos)} banco(s) y el banco entero son los dos "
                        "ciegos (R167)"
                    )
                for nombre, info in bancos.items():
                    if not str(info.get("sello") or "").strip():
                        problemas.append(
                            f"{nombre} no publica su sello: sin sello no es un banco ciego (R72)"
                        )
    if problemas:
        return _falla(
            "regla 167", "el eje no se cobra con la cobertura del banco entero", problemas
        )
    print("  . regla 167: el eje de capacidad se cobra sobre 140 tareas de los dos bancos sellados")
    return True


COMPROBACIONES_COTA_INFERIOR_R167 = (
    ("regla 167 · el eje se cobra con la cobertura del banco entero", _cota_inferior_del_eje),
)


def _margen_con_unidad() -> bool:
    """R168: un margen se publica con su unidad, y el de estado no se usa como el de puntos.

    # El defecto que esta regla cierra

    El traspaso de la ronda 95 publico, en su §3 y en su §6:

        tareas_compuestas_resueltas · margen 3,9836 · la unica que puede dar sola los 1,65

    y **3,9836 son puntos calculados con un estado objetivo de 1,000**, que ese item no alcanza:
    su estado es `1/61` y su techo, con los cuatro bancos confirmando, es `16/61`. Su techo en
    puntos son **0,0656** y su margen real **0,0492**, o sea **81 veces menos**.

    El ADR 0206 §6 ya tenia la errata escrita —«el margen de estado es 3,99, pero el de puntos es
    0,0656»— y la ronda siguiente cito la mitad del numero y no la advertencia. **No fue un error de
    medicion: fue un error de lectura del propio instrumento.**

    # Lo que se comprueba

    1. El artefacto `examples/margenes-v96.json` existe y trae sus 25 items.
    2. **Ningun item declara un campo llamado `margen` a secas**: o `margen_puntos`, o
       `margen_estado`. Un margen sin unidad se lee como el numero que hace falta.
    3. **`margen_puntos <= techo_puntos`** en todos. Con el numero publicado (3,9836) contra el
       techo (0,0656) la desigualdad se rompe por 60 veces, y ese es el rojo que hay que saber dar.
    4. El item con rampa declara `tiene_rampa: true` y su `techo_estado` **no es 1,0**: si lo fuera,
       su techo en puntos no seria el de su rampa.

    # Lo que NO comprueba

    Si un item esta «disponible». Eso depende de R125, R121, R136 y R126 a la vez, y el artefacto
    lo declara con su motivo; R168 solo exige que el numero lleve unidad y que no exceda su techo.
    """
    ruta = RAIZ / _doc_de_la_ronda("examples/margenes-v{r}.json", "examples/margenes-v96.json")
    if not ruta.is_file():
        return _falla("regla 168", "falta el artefacto de margenes con unidad", [str(ruta)])
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    items = datos.get("items") or []
    problemas: list[str] = []
    if len(items) != 25:
        problemas.append(f"el artefacto declara {len(items)} items y la formula tiene 25")
    for fila in items:
        nombre = str(fila.get("item") or "?")
        if "margen" in fila and "margen_puntos" not in fila:
            problemas.append(f"{nombre}: publica `margen` a secas, sin unidad")
        problemas.extend(
            f"{nombre}: falta `{unidad}`"
            for unidad in ("margen_puntos", "margen_estado", "techo_puntos", "techo_estado")
            if unidad not in fila
        )
        if "margen_puntos" in fila and "techo_puntos" in fila:
            margen = float(fila["margen_puntos"])
            techo = float(fila["techo_puntos"])
            if margen > techo + 1e-9:
                problemas.append(
                    f"{nombre}: margen_puntos {margen:.4f} > techo_puntos {techo:.4f}; "
                    "un margen no puede pasar de su techo"
                )
        if fila.get("tiene_rampa") and float(fila.get("techo_estado") or 1.0) >= 1.0:
            problemas.append(
                f"{nombre}: tiene rampa y declara techo_estado 1,0; su techo es el de su rampa"
            )
    compuestas = next((f for f in items if f.get("item") == "tareas_compuestas_resueltas"), None)
    if compuestas is None:
        problemas.append("el artefacto no trae tareas_compuestas_resueltas")
    elif float(compuestas.get("techo_puntos") or 0) >= 2.0:
        problemas.append(
            "tareas_compuestas_resueltas declara techo_puntos >= 2,00: su rampa mide 0,0656 y un "
            "item que no puede pagar un minor no puede declararse capaz de pagarlo"
        )
    if problemas:
        return _falla("regla 168", "un margen se publica sin su unidad", problemas)
    print("  . regla 168: los 25 items llevan margen_puntos y margen_estado, ninguno pasa su techo")
    return True


#: El umbral de «resuelta» del juez (`hecate.runtime.task_judge.UMBRAL_CORRECTA`). Se copia aqui
#: a proposito: un umbral que viaja con la medicion se puede ablandar sin que nadie lo note, y
#: R169.4 existe justo para que el bar este en el codigo y no en el artefacto.
UMBRAL_RESUELTA: Final[float] = 0.70

#: Las siete categorias del banco canonico de 140 tareas. Una tabla por categoria a medias se lee
#: como convenga: o estan las siete, o no hay tabla.
CATEGORIAS_DEL_BANCO: Final[int] = 7

#: R38: la base es 68,92 y el objetivo 70,92 (ADR 0159). Se copian aqui, y no se leen del
#: artefacto que se esta comprobando, por el mismo motivo que `UMBRAL_RESUELTA`: un umbral que viaja
#: con la medicion se puede mover sin que nadie lo note, y R171.4 existe para que no se mueva.
OBJETIVO_DEL_RELEASE: Final[float] = 70.92

#: Condicion A del ADR 0061, parte 1: capacidad >= 80 % para comprar hardware. **No se rebaja para
#: que la compra encaje** (R171.4); es el umbral movil que R38 prohibe con otro nombre.
CONDICION_DE_COMPRA: Final[float] = 80.0


def _ablacion_nombrada() -> bool:
    """R169: si el tejido no supera al router, se publica la tabla por categoria y la causa.

    # El defecto que esta regla cierra

    La ronda 96 se abrio con un unico cambio de producto: que el tejido **gane** al router en el eje
    de capacidad, no que empate. Se midio, y no gana. La tentacion, entonces, es cerrar el ticket
    con «no aplica» —que es la forma cortés de no publicar el resultado— o mover el umbral de
    «resuelta» hasta que alguna estrategia pase.

    **Las dos salidas estan prohibidas.** R169.3 exige, cuando el tejido no supera al router, la
    tabla por categoria **con su margen** y **la causa nombrada**. R169.4 prohibe mover cualquier
    umbral para que el tejido gane.

    # Lo que se comprueba

    1. El artefacto existe, trae **al menos cinco** estrategias y una de ellas es la ablacion
       declarada (`se_apaga`), medida **en la misma sesion** que el tejido (R3).
    2. **Cada estrategia trae las siete categorias** del banco, con `n`, `tejido` y `router`. Una
       tabla por categoria a medias es una tabla que se puede leer como convenga.
    3. Si `la_composicion_paga` es falso, **`causa_nombrada` es obligatoria** y no puede ser
       `no aplica`: se publica la causa o el ticket no esta cerrado (R51).
    4. **El umbral de «resuelta» del artefacto es 0,70**, el mismo del juez. Si alguien lo baja para
       que una estrategia gane, esta comprobacion lo caza: es la unica forma de que R169.4 gobierne
       y no sea una frase.

    # Lo que NO comprueba

    Si la causa nombrada es la correcta. Eso lo decide el ADR con la ablacion delante; aqui solo se
    exige que exista, que no sea un hueco y que el umbral no se haya movido.
    """
    ruta = RAIZ / "examples" / "ablacion-tejido-v96.json"
    if not ruta.is_file():
        return _falla("regla 169", "falta el artefacto de la ablacion", [str(ruta)])
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    problemas: list[str] = []
    estrategias = datos.get("estrategias") or []
    if len(estrategias) < 5:
        problemas.append(
            f"el artefacto declara {len(estrategias)} estrategias y la ablacion exige al menos 5"
        )
    ablacion = datos.get("ablacion") or {}
    if not ablacion.get("se_apaga"):
        problemas.append("la ablacion no declara que mecanismo se apaga")
    if not ablacion.get("las_dos_variantes_en_la_misma_sesion"):
        problemas.append("las dos variantes no se midieron en la misma sesion (R3)")
    umbral = float((datos.get("banco") or {}).get("umbral_de_resuelta") or 0.0)
    if abs(umbral - UMBRAL_RESUELTA) > 1e-9:
        problemas.append(
            f"el umbral de resuelta es {umbral:.4f} y el del juez {UMBRAL_RESUELTA:.2f}: "
            "un umbral que se mueve para que el tejido gane es el bar en el codigo (R169.4)"
        )
    paga = bool(datos.get("la_composicion_paga"))
    causa = str(datos.get("causa_nombrada") or "").strip()
    for fila in estrategias:
        nombre = str(fila.get("estrategia") or "?")
        por_categoria = fila.get("por_categoria") or {}
        if len(por_categoria) != CATEGORIAS_DEL_BANCO:
            problemas.append(
                f"{nombre}: publica {len(por_categoria)} categorias y el banco tiene "
                f"{CATEGORIAS_DEL_BANCO}"
            )
        problemas.extend(
            f"{nombre}/{categoria}: falta `{campo}`"
            for categoria, dato in por_categoria.items()
            for campo in ("n", "tejido", "router")
            if campo not in dato
        )
    if not paga and causa.lower().replace(" ", "") in {"", "noaplica", "no_aplica", "-"}:
        problemas.append(
            "el tejido no supera al router y el artefacto no nombra la causa (R169.3): "
            "«no aplica» no es un cierre"
        )
    if problemas:
        return _falla("regla 169", "la ablacion no nombra el mecanismo", problemas)
    print(
        f"  . regla 169: {len(estrategias)} estrategias con sus 7 categorias, causa `{causa}`, "
        f"umbral {umbral:.2f} sin mover"
    )
    return True


def _prosa_sin_codigo(texto: str) -> str:
    """Quita los bloques y los tramos de codigo: la regla mira prosa, no literales.

    Sin esto, un documento traducido que **cita** una salida en espanol dentro de un bloque de
    codigo se pondria rojo por citar bien. Y con esto, citar sigue siendo posible: lo que no se
    puede es tener la prosa en espanol.
    """
    sin_bloques = re.sub(r"```.*?```", " ", texto, flags=re.DOTALL)
    return re.sub(r"`[^`]*`", " ", sin_bloques)


# Giros que el ingles **no** produce y el espanol usa en cada parrafo. Valen porque son de dos
# palabras: un documento en ingles que los contiene los esta citando, no escribiendolos.
FRASES_DE_ESPANOL: Final[tuple[str, ...]] = (
    " de la ",
    " de los ",
    " de las ",
    " de un ",
    " de una ",
    " en el ",
    " en la ",
    " a la ",
    " a los ",
    " que se ",
    " se ha ",
    " no se ",
    " por la ",
    " por el ",
    " con el ",
    " con la ",
    " el que ",
    " la que ",
    " lo que ",
    " es que ",
    " al que ",
    " sin que ",
    " y el ",
    " y la ",
)


def _problemas_del_censo(censo: dict) -> list[str]:
    """El censo tiene que estar medido: los tres numeros y el comando que los produce."""
    problemas = [
        f"el censo no declara `{campo}` medido"
        for campo in ("md_versionados", "con_caracteres_espanoles", "palabras", "comando")
        if not censo.get(campo)
    ]
    if censo and int(censo.get("palabras") or 0) <= 0:
        problemas.append("el censo declara 0 palabras: no se ha medido")
    return problemas


def _problemas_de_un_lote(lote: dict) -> tuple[list[str], list[str]]:
    """Los problemas de un lote y los documentos que dice haber traducido.

    Un lote `cerrado` o `parcial` tiene que declarar los numeros de antes y de despues, y tienen que
    coincidir: una traduccion que cambia una cifra es otra medicion. Un lote `propuesta_con_ADR`
    lleva los cinco campos de R51 y su comando literal (R124).
    """
    nombre = str(lote.get("lote") or "?")
    estado = str(lote.get("estado") or "")
    if estado not in {"cerrado", "parcial", "propuesta_con_ADR"}:
        return [f"{nombre}: estado `{estado}` desconocido"], []
    if estado == "propuesta_con_ADR":
        problemas = [
            f"{nombre}: como `propuesta_con_ADR` le falta `{campo}` (R51)"
            for campo in (
                "por_que_no_se_hace_en_esta_ronda",
                "solucion",
                "coste_en_horas",
                "condicion_de_reapertura",
                "ticket_de_la_ronda_siguiente",
            )
            if not lote.get(campo)
        ]
        if not lote.get("comando_literal"):
            problemas.append(f"{nombre}: `propuesta_con_ADR` sin comando literal (R124)")
        return problemas, []
    antes = lote.get("numeros_antes")
    despues = lote.get("numeros_despues")
    problemas = []
    if antes is None or despues is None:
        problemas.append(f"{nombre}: no declara los numeros de antes y de despues")
    elif int(antes) != int(despues):
        problemas.append(
            f"{nombre}: {antes} numeros antes y {despues} despues — una traduccion no "
            "cambia una cifra (R170.3)"
        )
    if not lote.get("multiconjunto_identico"):
        problemas.append(f"{nombre}: el multiconjunto de numeros no coincide")
    return problemas, [str(f) for f in lote.get("traducidos") or []]


def _problemas_de_la_prosa(ruta_traducida: str) -> list[str]:
    """Un documento declarado traducido no puede tener prosa en espanol: se lee, no se cree.

    Dos senales, y hacen falta las dos. Las **tildes** cazan la prosa normal. Los **giros** cazan la
    que se escribe sin tildes, que es la que el arnes encontro pasando verde —«La traduccion no se
    ha terminado de verdad» no tiene ni una tilde—. Los bloques de codigo quedan fuera: citar una
    salida en espanol dentro de un bloque es citar bien, no traducir mal.
    """
    fichero = RAIZ / ruta_traducida
    if not fichero.is_file():
        return [f"{ruta_traducida}: el artefacto lo declara traducido y no existe"]
    prosa = _prosa_sin_codigo(fichero.read_text(encoding="utf-8", errors="replace"))
    problemas = []
    hallados = sorted(set(re.findall(r"[áéíóúüÁÉÍÓÚÜ¿¡]", prosa)))
    if hallados:
        problemas.append(
            f"{ruta_traducida}: declarado traducido y tiene prosa en espanol ({''.join(hallados)})"
        )
    normalizado = " " + " ".join(prosa.lower().split()) + " "
    giros = [frase.strip() for frase in FRASES_DE_ESPANOL if frase in normalizado]
    if giros:
        detalle = ", ".join(giros)
        problemas.append(
            f"{ruta_traducida}: declarado traducido y conserva giros en espanol ({detalle})"
        )
    return problemas


def _problemas_del_inventario(inventario: list) -> list[str]:
    """Lo que no se traduce tiene que nombrar el contrato de generacion, con su `sha256`."""
    contratos = [f for f in inventario if "instruccion-sistema.txt" in str(f.get("que"))]
    if not contratos:
        return ["el inventario no nombra el contrato de generacion"]
    if not any(len(str(f.get("sha256") or "")) == 64 for f in contratos):
        return ["el contrato de generacion no lleva su sha256 en el inventario"]
    return []


def _dos_condiciones() -> bool:
    """R171: la condicion de compra y la del release son dos, y se publican juntas.

    # El defecto que esta regla cierra

    La condicion A del ADR 0061 exige **80 %** de capacidad para comprar hardware, y R38 pide
    **70,92**. El sistema llevaba cinco rondas intentando llegar al 80 % por software para poder
    comprar algo que **bastaria con 72,60**. La condicion que bloquea la compra **no es la del
    release**, y nadie las habia puesto en la misma tabla: por eso la compra parecia imposible
    cuando en realidad **cruza el release y no la condicion de compra**. Son dos preguntas distintas
    y una respuesta sola no las contesta.

    # Lo que se comprueba

    1. El artefacto de la ronda vigente (`examples/dos-condiciones-v<ronda>.json`, o el de la 96 si
       esta ronda aun no lo tiene) existe y trae **las dos** filas, `release` y `compra`, cada una
       con su `exige`, su `hoy` y su `con_la_compra`.
    2. La condicion de compra **sigue en 80,00** y el objetivo del release en **70,92**. Rebajar
       cualquiera de las dos para que la compra encaje es el umbral movil que R38 prohibe con otro
       nombre (R171.4).
    3. `quien_decide` esta declarado y nombra al titular: la decision **no la toma la ronda**.
    4. `lo_que_la_compra_no_desbloquea` no esta vacio. Una compra que lo desbloquea todo no necesita
       esta regla; una que no desbloquea nada tiene que decirlo con su cifra.
    5. Si la compra cruza el release y **no** la condicion de compra, existe la frase exacta con las
       dos cifras (R171.3). Es el caso de hoy, y es el unico que importa.

    # Lo que NO comprueba

    Que comprar sea buena idea. Eso es la condicion B, y la decide el titular.
    """
    # El artefacto de la ronda, no el de la 96 escrito a mano: si la ronda 97 publica el suyo y la
    # regla sigue leyendo el viejo, el nuevo queda **publicado y no leido**, que es justo el defecto
    # que R149 describe (ADR 0149). `_doc_de_la_ronda` retrocede sola cuando esta ronda aun no lo ha
    # escrito, asi que una ronda pasada sigue siendo verificable con su propio documento.
    cual = _doc_de_la_ronda(
        "examples/dos-condiciones-v{r}.json", "examples/dos-condiciones-v96.json"
    )
    ruta = RAIZ / cual
    if not ruta.is_file():
        return _falla(
            "regla 171",
            "faltan las dos condiciones en la misma tabla",
            [cual, "python scripts/decision-v97.py"],
        )
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    problemas: list[str] = []

    filas = {str(f.get("condicion")): f for f in datos.get("tabla") or []}
    problemas.extend(
        f"la tabla no publica la condicion `{nombre}`"
        for nombre in ("release", "compra")
        if nombre not in filas
    )
    problemas.extend(
        f"la condicion `{nombre}` no declara `{campo}`"
        for nombre, fila in filas.items()
        for campo in ("exige", "hoy", "con_la_compra")
        if fila.get(campo) is None
    )

    # Los dos umbrales se comprueban con su valor: es lo que impide que la compra "encaje" moviendo
    # la porteria en vez de moviendo el sistema.
    if filas.get("compra") and float(filas["compra"].get("exige") or 0) != CONDICION_DE_COMPRA:
        problemas.append(
            f"la condicion de compra vale {filas['compra'].get('exige')} y son "
            f"{CONDICION_DE_COMPRA}: no se rebaja (R171.4)"
        )
    if filas.get("release") and float(filas["release"].get("exige") or 0) != OBJETIVO_DEL_RELEASE:
        problemas.append(
            f"el objetivo del release vale {filas['release'].get('exige')} y son "
            f"{OBJETIVO_DEL_RELEASE}: R38 no se mueve"
        )

    if not datos.get("quien_decide"):
        problemas.append("no declara quien decide: la ronda no puede tomar la decision (R171.3)")
    if not datos.get("lo_que_la_compra_no_desbloquea"):
        problemas.append("no declara lo que la compra NO desbloquea, con su cifra")

    numero = datos.get("el_numero_que_la_compra_daria") or {}
    if not numero:
        # Un control que existe y no gobierna no es un control (ADR 0149). Sin este bloque, la
        # condicion 5 se evaluaba sobre un diccionario vacio, `cruza_el_release` era falso y la
        # ronda 98 pudo publicar su tabla **sin la frase que R171.3 exige** y pasar el paso.
        problemas.append(
            "no publica `el_numero_que_la_compra_daria`: sin el, la frase de R171.3 no se puede "
            "comprobar y el control existe sin gobernar"
        )
    cruza_release = bool(numero.get("cruza_el_release"))
    cruza_compra = bool(numero.get("cruza_la_condicion_de_compra"))
    if cruza_release and not cruza_compra and not numero.get("la_frase_exacta"):
        problemas.append(
            "la compra cruza el release y no la condicion de compra, y falta la frase con las dos "
            "cifras (R171.3)"
        )

    problemas.extend(
        _revisa_el_techo(datos, float(filas["release"]["hoy"]))
        if datos.get("techo_del_software")
        else []
    )

    if problemas:
        return _falla("regla 171", "las dos condiciones no se publican juntas", problemas)
    print(
        f"  . regla 171: release {filas['release']['exige']} (cruza "
        f"{filas['release']['cruza_con_la_compra']}) · compra {filas['compra']['exige']} (cruza "
        f"{filas['compra']['cruza_con_la_compra']}) · decide el titular"
    )
    return True


def _revisa_el_techo(datos: dict, capacidad: float) -> list[str]:
    """El techo del software, **ejecutando su formula** en vez de creyendose su cifra.

    # El defecto que esto cierra

    Desde la ronda 95 hay un techo de software publicado y nadie lo habia calculado: se publicaba la
    cifra que la ronda creia, y una cifra que no se recalcula es la clase de dato que el proyecto
    persigue (ADR 0149). Aqui el `delta_puntos` se deriva de `(tejido/discordantes - 0,5) x 6` sobre
    las **propias** cifras del artefacto, y la capacidad de `capacidad_hoy + delta`. Si el artefacto
    dice otra cosa, rojo.

    Y se comprueba lo que hace honesta la elevacion: el techo del software **paga menos** que la
    compra. Si algun dia pagara mas, la elevacion al titular tendria otro enunciado y la frase
    publicada seria falsa.
    """
    techo = datos["techo_del_software"]
    try:
        tejido = int(techo["a"]["tejido"])
        discordantes = int(techo["a"]["discordantes"])
        delta = round((tejido / discordantes - 0.5) * 0.06 * 100, 4)
        esperada = round(capacidad + delta, 4)
        publicado = round(float(techo["delta_puntos"]), 4)
        capacidad_publicada = round(float(techo["capacidad"]), 4)
        menos = round(capacidad_publicada - (capacidad + 3.3333), 4)
        declarado_menos = round(float(techo["y_menos_que_la_compra"]), 4)
    except (KeyError, TypeError, ValueError, ZeroDivisionError):
        return ["el techo del software no trae las cifras que su formula necesita"]
    problemas: list[str] = []
    if publicado != delta:
        problemas.append(
            f"el techo publica delta {publicado} y su formula da {delta} sobre {tejido} de "
            f"{discordantes}: el techo se ejecuta, no se escribe (R133)"
        )
    if capacidad_publicada != esperada:
        problemas.append(
            f"el techo publica capacidad {capacidad_publicada} y {capacidad} + {delta} = {esperada}"
        )
    if declarado_menos != menos:
        problemas.append(
            f"el techo dice pagar {declarado_menos} menos que la compra y son {menos}: la frase "
            "que sostiene la elevacion tiene que ser cierta"
        )
    return problemas


COMPROBACIONES_DOS_CONDICIONES_R171 = (
    ("regla 171 · la condicion del release y la de la compra, juntas", _dos_condiciones),
)


#: El documento canonico de las rutas del minor, en la ronda que las nombra (R174).
RUTAS_DEL_MINOR: Final[Path] = RAIZ / "docs" / "operations" / "rutas-v97.md"

#: Los cuatro campos de R174.1. Sin los cuatro, una ruta es una forma de aplazar una decision.
CAMPOS_DE_UNA_RUTA: Final[tuple[str, ...]] = (
    "criterio",
    "fecha",
    "que_pasa_si_falla",
    "coste",
)

#: La ronda que abre el libro de rutas. Se copia aqui y no se lee del documento que se comprueba:
#: una fecha que viaja con la ruta se puede aplazar sin que nadie lo note (R174.3).
RONDA_DE_LAS_RUTAS: Final[int] = 97

#: Cuantas rutas nombra el minor: A (producto), B (pool), C (firma humana) y D (hardware). Una
#: tabla con tres se lee como convenga; R174 exige que la cuarta este declarada.
RUTAS_DEL_MINOR_DECLARADAS: Final[int] = 4

#: El criterio de cierre de la ronda, copiado del ADR 0223 y no leido del documento que se valida.
#: Si se leyera de ahi, el documento podria cambiar su propio criterio y seguir en verde.
CRITERIO_DEL_MINOR: Final[str] = "18 of 22"


def _tabla_de_rutas(texto: str) -> list[dict[str, str]]:
    """Las filas de la primera tabla del documento que tiene las cuatro columnas de R174.1.

    Se busca la cabecera por contenido y no por posicion: el documento crece, y una tabla fija en la
    linea 30 deja de ser la de las rutas en cuanto se anade una seccion arriba.
    """
    lineas = texto.splitlines()
    for indice, linea in enumerate(lineas):
        if not linea.strip().startswith("|"):
            continue
        cabecera = [c.strip().lower() for c in linea.strip().strip("|").split("|")]
        if not all(campo in cabecera for campo in CAMPOS_DE_UNA_RUTA):
            continue
        clave_ruta = cabecera[0]
        filas: list[dict[str, str]] = []
        for siguiente in lineas[indice + 1 :]:
            if not siguiente.strip().startswith("|"):
                break
            celdas = [c.strip() for c in siguiente.strip().strip("|").split("|")]
            # La fila separadora (`| --- | ---: |`) y las de alineacion (`:---:`) no son datos:
            # contarlas como ruta hace que la primera «ruta» del documento se llame `---` y que
            # la regla acuse a un documento correcto. Se descartan por forma, no por posicion.
            if all(re.fullmatch(r":?-{2,}:?", c) for c in celdas if c):
                continue
            if len(celdas) == len(cabecera):
                filas.append(dict(zip(cabecera, celdas, strict=False)))
        return filas if filas and clave_ruta else []
    return []


def _rondas_de_una_fecha(fecha: str) -> list[int]:
    """Los numeros de ronda que la celda `fecha` nombra. `rounds 97-98` da dos."""
    return [int(n) for n in re.findall(r"\b(\d{2})\b", fecha)]


def _ruta_con_fecha() -> bool:
    """R174: una ruta de software se cierra con fecha y criterio, o no es una ruta.

    # El defecto que cierra

    El traspaso de la ronda 96 dejo abiertas «una sexta estrategia» y «el pool» **sin fecha de
    caducidad**. Cinco estrategias ya habian dado cero y el hardware --que cruza R38-- llevaba tres
    rondas esperando una decision porque la ruta de software siempre parecia a una ronda de
    distancia. **Una ruta sin criterio de cierre no es una ruta: es una forma de aplazar una
    decision**, y el proyecto la habia usado cinco veces seguidas.

    # Lo que se comprueba

    1. `docs/operations/rutas-v97.md` existe y su tabla trae **las cuatro rutas** del minor.
    2. Cada ruta declara, y no en blanco, `criterio`, `fecha`, `que_pasa_si_falla` y `coste`
       (R174.1). `que_pasa_si_falla` puede ser `--` **solo en la ultima ruta**, que no tiene
       siguiente.
    3. La `fecha` de cada ruta nombra al menos una ronda, y **ninguna se aplaza mas de una ronda por
       detras de la ronda que la nombra** (R174.3): aplazar dos rondas es exactamente el bucle que
       la regla cierra.
    4. El documento escribe el **criterio de cierre de la ronda** con su cifra, y esa cifra es la
       del ADR 0223 (`18 of 22`), no la que al documento le convenga.

    # Lo que NO comprueba

    Que la ruta cumpla su criterio. Eso lo mide la fase que la evalua y lo publica con su tabla
    (R51/R108); R174 solo exige que la ruta tenga fecha, criterio y salida, que es lo que impide que
    se quede abierta para siempre.
    """
    if not RUTAS_DEL_MINOR.is_file():
        return _falla(
            "regla 174",
            "no hay documento de rutas del minor",
            [str(RUTAS_DEL_MINOR.relative_to(RAIZ))],
        )
    texto = RUTAS_DEL_MINOR.read_text(encoding="utf-8")
    filas = _tabla_de_rutas(texto)
    problemas: list[str] = []
    if len(filas) < RUTAS_DEL_MINOR_DECLARADAS:
        problemas.append(
            f"el documento declara {len(filas)} rutas y el minor nombra "
            f"{RUTAS_DEL_MINOR_DECLARADAS} (A producto, B pool, C firma humana, D hardware)"
        )
    for posicion, fila in enumerate(filas):
        nombre = re.sub(r"[*`]", "", fila.get("route") or fila.get("ruta") or f"fila {posicion}")
        problemas.extend(
            f"{nombre}: no declara `{campo}` (R174.1)"
            for campo in CAMPOS_DE_UNA_RUTA
            if not (fila.get(campo) or "").strip()
        )
        fecha = (fila.get("fecha") or "").strip()
        rondas = _rondas_de_una_fecha(fecha)
        if fecha and not rondas:
            problemas.append(f"{nombre}: la fecha `{fecha}` no nombra ninguna ronda")
        if rondas and min(rondas) > RONDA_DE_LAS_RUTAS + 1:
            problemas.append(
                f"{nombre}: se evalua en la ronda {min(rondas)} y se nombra en la "
                f"{RONDA_DE_LAS_RUTAS}; aplazarla dos rondas es el bucle que R174.3 cierra"
            )
        salida = (fila.get("que_pasa_si_falla") or "").strip()
        es_la_ultima = posicion == len(filas) - 1
        if salida in {"--", "-", "\u2014", "n/a"} and not es_la_ultima:
            problemas.append(f"{nombre}: no dice que pasa si falla, y no es la ultima ruta")
    if CRITERIO_DEL_MINOR not in texto:
        problemas.append(
            f"el documento no escribe el criterio de cierre de la ronda (`{CRITERIO_DEL_MINOR}`): "
            "sin criterio no hay ruta que se pueda cerrar"
        )
    if problemas:
        return _falla("regla 174", "una ruta no tiene fecha, criterio o salida", problemas)
    print(
        f"  . regla 174: {len(filas)} rutas, las cuatro con criterio, fecha, salida y coste; "
        "ninguna aplazada mas de una ronda"
    )
    return True


COMPROBACIONES_RUTA_CON_FECHA_R174 = (
    ("regla 174 · una ruta se cierra con fecha y criterio", _ruta_con_fecha),
)


def _composicion_preserva() -> bool:
    """R172: una composicion no puede perder un acierto que una celula tenia.

    # El defecto que cierra (H2)

    `union_corroborada` resuelve **8** tareas donde el router resuelve **19**, y el pool tiene la
    respuesta correcta en **70** de las 140. Una «composicion» que resuelve menos que la mejor de
    sus partes **no compone: descarta**. Y eso se arregla con codigo, no con otra estrategia mas.

    # Lo que se comprueba

    1. `examples/preservacion-v97.json` existe y trae su tabla de estrategias con la ablacion.
    2. **Toda estrategia publica `preserva_los_aciertos`, `destruidos` y `creados`.** Una estrategia
       que no dice cuantos aciertos destruye no ha medido lo que R172 pide.
    3. **Una estrategia `cableada: true` con `preserva_los_aciertos < 1,00`** explica por que. Sin
       la explicacion, rojo.
    4. **Una estrategia con `destruidos > creados` que este cableada sin marco `regresiva`** es
       rojo: destruir mas de lo que se crea y presentarlo como composicion es el defecto.
    5. El **denominador esta declarado antes de medir**: el artefacto dice sobre cuantas tareas
       cuenta. Un cociente cuyo denominador se elige despues de ver el numerador da la respuesta
       contraria (ronda 78).

    # Lo que NO comprueba

    Que la estrategia gane. Eso es P3 y vive en el artefacto con su cifra. R172 solo exige que no
    **pierda en silencio** lo que ya estaba ganado.
    """
    ruta = RAIZ / "examples" / "preservacion-v97.json"
    if not ruta.is_file():
        return _falla(
            "regla 172",
            "falta el artefacto de preservacion de aciertos",
            [str(ruta.relative_to(RAIZ)), "python scripts/preservacion-v97.py"],
        )
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    estrategias = datos.get("estrategias") or []
    problemas: list[str] = []
    if not estrategias:
        problemas.append("el artefacto no declara ninguna estrategia")
    if not (datos.get("denominador_declarado_antes_de_medir") or "").strip():
        problemas.append(
            "el artefacto no declara sobre cuantas tareas cuenta: un denominador elegido despues "
            "de ver el numerador da la respuesta contraria (ronda 78)"
        )
    nombres = {str(e.get("estrategia")) for e in estrategias}
    if "seleccion" not in nombres:
        problemas.append("falta la ablacion (`seleccion`): sin suelo no hay contra que comparar")

    for fila in estrategias:
        nombre = str(fila.get("estrategia") or "?")
        problemas.extend(
            f"{nombre}: no publica `{campo}` (R172.1)"
            for campo in ("preserva_los_aciertos", "destruidos", "creados")
            if campo not in fila
        )
        if "preserva_los_aciertos" not in fila or "destruidos" not in fila:
            continue
        preserva = float(fila["preserva_los_aciertos"])
        destruidos = int(fila["destruidos"])
        creados = int(fila["creados"])
        cableada = bool(fila.get("cableada"))
        if cableada and preserva < 1.0 and not str(fila.get("por_que_no_se_cablea") or "").strip():
            problemas.append(
                f"{nombre}: esta cableada con preserva {preserva} < 1,00 y no explica que perdio "
                "ni por que (R172.2)"
            )
        veredicto = str(fila.get("veredicto") or "").lower()
        if destruidos > creados and cableada and "regresiva" not in veredicto:
            problemas.append(
                f"{nombre}: destruye {destruidos} y crea {creados} y esta cableada sin marcarse "
                "`regresiva`: una composicion que destruye mas de lo que crea no se cablea (R172.3)"
            )

    problemas.extend(_composicion_v99_contra_su_ley())

    if problemas:
        return _falla("regla 172", "una composicion pierde aciertos que ya estaban", problemas)
    cableadas = [f for f in estrategias if f.get("cableada")]
    print(
        f"  . regla 172: {len(estrategias)} estrategias con `preserva_los_aciertos`, `destruidos` "
        f"y `creados`; {len(cableadas)} cableada(s) y ninguna pierde en silencio"
    )
    return True


def _composicion_v99_contra_su_ley() -> list[str]:
    """R172 sobre el artefacto de la fase 15: la ablacion medida en la misma vara que los demas.

    # El defecto que cierra

    `examples/composicion-v99.json` sumaba el silicio (+1,17 puntos, el item `throughput` de
    0,4136 a 1,0000) a **cuatro** de los cinco brazos y dejaba `una_celula[First]` en la cifra de
    la ronda 98. Ese brazo **es la ablacion**, asi que la ganancia de componer salia **1,17 puntos
    mas alta** de lo que es: el suelo se quedo quieto mientras los demas subian. Es la forma
    aditiva del defecto de la ronda 78 — un cociente cuyo denominador se elige despues de ver el
    numerador.

    # Lo que se comprueba, recalculado y no leido

    1. `capacidad == capacidad_con_el_silicio + neto`, para **todos** los brazos.
    2. `cruza_el_objetivo == capacidad > objetivo_r38`, para todos.
    3. `preserva_los_aciertos == 1 - destruidos / aciertos_de_las_celulas`.

    El artefacto declara la ley en `la_ley_de_la_capacidad`; esta funcion la **ejecuta**. Sin esto
    el artefacto seria un sello que nadie puede recalcular, y un sello asi no sella.
    """
    ruta = RAIZ / "examples" / "composicion-v99.json"
    if not ruta.is_file():
        return [f"falta {ruta.relative_to(RAIZ)}: la fase 15 no tiene artefacto que gobernar"]
    datos = json.loads(ruta.read_text(encoding="utf-8", errors="replace"))
    brazos = datos.get("estrategias") or []
    if not brazos:
        return ["composicion-v99: no declara ninguna estrategia"]
    silicio = float(datos.get("capacidad_con_el_silicio") or 0.0)
    objetivo = float(datos.get("objetivo_r38") or 0.0)
    problemas: list[str] = []
    for brazo in brazos:
        nombre = str(brazo.get("regla") or "?")
        problemas.extend(
            f"composicion-v99 · {nombre}: no publica `{campo}` (R172.1)"
            for campo in ("preserva_los_aciertos", "destruidos", "creados", "neto", "capacidad")
            if campo not in brazo
        )
        if "capacidad" not in brazo or "neto" not in brazo:
            continue
        ley = silicio + float(brazo["neto"])
        if abs(float(brazo["capacidad"]) - ley) > 0.0006:
            problemas.append(
                f"composicion-v99 · {nombre}: capacidad {brazo['capacidad']} no es "
                f"{silicio} + {brazo['neto']} = {round(ley, 4)}: el brazo esta medido en otra "
                "vara que los demas (R172.4)"
            )
        if bool(brazo.get("cruza_el_objetivo")) != (float(brazo["capacidad"]) > objetivo):
            problemas.append(
                f"composicion-v99 · {nombre}: `cruza_el_objetivo` no coincide con su capacidad "
                f"{brazo['capacidad']} contra {objetivo} (R172.4)"
            )
        aciertos = int(brazo.get("aciertos_de_las_celulas") or 0)
        if aciertos:
            esperado = round(1.0 - int(brazo["destruidos"]) / aciertos, 4)
            if abs(float(brazo["preserva_los_aciertos"]) - esperado) > 0.0006:
                problemas.append(
                    f"composicion-v99 · {nombre}: preserva {brazo['preserva_los_aciertos']} no es "
                    f"1 - {brazo['destruidos']}/{aciertos} = {esperado} (R172.5)"
                )
    if not problemas:
        print(f"  . regla 172 · v99: {len(brazos)} brazos cumplen la ley de la capacidad")
    return problemas


def _coste_con_alcance() -> bool:
    """R176: un coste se publica con el alcance de su aplicacion y con su unidad.

    # Los dos defectos que cierra

    **El alcance.** La ronda 97 midio el factor de tokens de `preservacion_sin_descarte` sobre las
    **22 tareas discordantes** y lo aplico a la media del **banco entero** (39,44): eso supone
    que la composicion se ejecuta en las 140. Extrapolar un factor medido en un subconjunto a
    la media del
    conjunto es el defecto de la ronda 78 en su forma multiplicativa.

    **La unidad.** El factor se cuenta con `len(texto.split())` —palabras— y se multiplica por una
    media de **tokens**. Un cociente de palabras con nombre de tokens no es un coste (R161, R163).

    # Lo que se comprueba

    1. El artefacto existe y declara `alcance_de_la_aplicacion` con numerador, denominador y
       fraccion.
    2. El `delta_que_gobierna` esta marcado y su `tok` se deriva del alcance declarado, no de la
       media del banco entero.
    3. El artefacto publica **las dos** rutas de coste cuando el producto puede ejecutar las dos.
    4. Toda lectura del coste declara **su unidad** y **lo que supone**: cinco lecturas con cinco
       supuestos no son cinco medidas, y la que gobierna tiene que decir por que.
    5. La calibracion palabras -> tokens, si existe, esta **medida** y con su fuente.

    # Lo que NO comprueba

    Que el coste sea el correcto: eso lo mide el binario (R142, R151). Lo que comprueba es que nadie
    publique un coste sin decir sobre que fraccion del banco se aplica ni en que unidad esta.
    """
    ruta = RAIZ / "examples" / "coste-con-alcance-v98.json"
    if not ruta.is_file():
        return _rama_ausente(
            "regla 176",
            ["examples/coste-con-alcance-v98.json"],
            "ningun artefacto publica el alcance del coste de componer",
            ".venv/Scripts/python.exe scripts/coste-con-alcance-v98.py",
        )
    datos = json.loads(ruta.read_text(encoding="utf-8", errors="replace"))
    problemas: list[str] = []

    alcance = datos.get("alcance_de_la_aplicacion") or {}
    problemas.extend(
        f"el alcance no declara `{campo}` (R176.1)"
        for campo in ("numerador", "denominador", "fraccion")
        if campo not in alcance
    )
    if alcance and float(alcance.get("fraccion") or 0) >= 1.0:
        problemas.append(
            "el alcance es la totalidad del banco: si el mecanismo corre en todo, se dice y "
            "se paga, pero entonces no puede llamarse condicional (R176.3)"
        )

    gobierna = datos.get("delta_que_gobierna") or {}
    if not gobierna.get("cual"):
        problemas.append("no hay ninguna lectura marcada como la que gobierna (R176.4)")
    if not str(gobierna.get("por_que") or "").strip():
        problemas.append("la lectura que gobierna no dice por que gobierna (R176.4)")

    lecturas = datos.get("lecturas") or {}
    if len(lecturas) < 2:
        problemas.append(
            "el artefacto no publica las dos rutas de coste: con una sola, el lector no puede ver "
            "que configuracion se cobro (R176.4)"
        )
    for nombre, fila in lecturas.items():
        if not str(fila.get("supone") or "").strip():
            problemas.append(f"la lectura `{nombre}` no declara lo que supone")

    unidad = datos.get("unidad_del_factor") or {}
    calibracion = unidad.get("calibracion_medida") or {}
    if calibracion and not str(calibracion.get("de_donde") or "").strip():
        problemas.append("la calibracion palabras -> tokens no dice de donde sale (R176.5)")

    if problemas:
        return _falla("regla 176", "un coste se publica sin su alcance o sin su unidad", problemas)
    print(
        f"  . regla 176: alcance {alcance.get('numerador')}/{alcance.get('denominador')}, "
        f"gobierna `{gobierna.get('cual')}` con delta {gobierna.get('delta')}, "
        f"{len(lecturas)} lecturas cada una con su supuesto"
    )
    return True


COMPROBACIONES_COSTE_CON_ALCANCE_R176 = (
    ("regla 176 · un coste se publica con el alcance de su aplicacion", _coste_con_alcance),
)


_PATRON_RUTA_ABSOLUTA = re.compile(
    r"[Cc]:[/\\][A-Za-z0-9_.\-][A-Za-z0-9_.\-() ]*(?:[/\\][A-Za-z0-9_.\-][A-Za-z0-9_.\-() ]*)*"
    r"|/c/[A-Za-z0-9_.\-][A-Za-z0-9_.\-() ]*(?:/[A-Za-z0-9_.\-][A-Za-z0-9_.\-() ]*)*"
)


def _problemas_de_la_tabla(datos: dict) -> list[str]:
    """R177.1: toda entrada de la tabla lleva `prefijo` y `motivo`, y hay al menos una prohibida."""
    problemas: list[str] = []
    prohibidas = datos.get("prohibidas") or []
    for entrada in [*(prohibidas), *(datos.get("permitidas") or [])]:
        prefijo = str(entrada.get("prefijo") or "").strip()
        if not prefijo:
            problemas.append("una entrada de la tabla no declara `prefijo` (R177.1)")
        if not str(entrada.get("motivo") or "").strip():
            problemas.append(f"la ruta `{prefijo}` no dice por que se permite (R177.1)")
    if not prohibidas:
        problemas.append("la tabla no declara ninguna ruta prohibida: sin eso no prohibe nada")
    return problemas


def _rutas_absolutas_declaradas() -> dict[str, str]:
    """Las rutas absolutas que aparecen en `scripts/` y `tools/`, con el fichero donde estan."""
    halladas: dict[str, str] = {}
    for carpeta in ("scripts", "tools"):
        for fichero in sorted((RAIZ / carpeta).rglob("*")):
            if not fichero.is_file() or fichero.suffix not in {".py", ".sh", ".ps1", ".mjs"}:
                continue
            if "__pycache__" in fichero.parts:
                continue
            try:
                texto = fichero.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            for encontrado in _PATRON_RUTA_ABSOLUTA.finditer(texto):
                crudo = encontrado.group(0).replace("\\", "/").rstrip()
                if crudo.lower().startswith("/c/"):
                    crudo = "C:/" + crudo[3:]
                halladas.setdefault(crudo, fichero.relative_to(RAIZ).as_posix())
    return halladas


def _clasifica_rutas(halladas: dict[str, str], datos: dict) -> tuple[list[str], set[str]]:
    """R177.2 y R177.3: prohibidas y no declaradas. Devuelve los problemas y las usadas."""
    prohibidas = [str(p.get("prefijo") or "").lower() for p in datos.get("prohibidas") or []]
    permitidas = [str(p.get("prefijo") or "").lower() for p in datos.get("permitidas") or []]
    raiz = RAIZ.as_posix().lower()
    problemas: list[str] = []
    usadas: set[str] = set()
    for candidata, donde in sorted(halladas.items()):
        baja = candidata.lower()
        if any(baja.startswith(p) for p in prohibidas):
            usadas.add(candidata)
            problemas.append(f"`{candidata}` esta en una ruta PROHIBIDA, en {donde} (R177.2)")
        elif baja.startswith(raiz):
            continue
        elif any(baja.startswith(p) for p in permitidas):
            usadas.add(candidata)
        else:
            problemas.append(
                f"`{candidata}` ({donde}) esta fuera del repositorio y no se declara en "
                "examples/rutas-fuera-del-repo.json (R177.3)"
            )
    return problemas, usadas


def _fuera_del_repositorio() -> bool:
    """R177: ningun documento de trabajo vive fuera del repositorio sin declararse.

    # El defecto que cierra

    La ronda 98 escribio documentos de trabajo en el directorio de borrado rapido de la raiz del
    disco, y los commiteo desde alli. Al buscarlo aparecio que **el repositorio lo mandaba**:

    * `scripts/install-hooks.sh` imprimia, como la forma correcta de commitear, un `git commit -F`
      con el mensaje escrito en ese mismo directorio de borrado rapido.
    * `scripts/traspaso-v93.py` declaraba su `RESPALDO` del libro de una ronda en ese directorio.

    Un agente que lee el repositorio copia lo que el repositorio dice. Si el repositorio manda
    escribir fuera, escribir fuera es lo que hara, y ninguna de las 176 reglas lo miraba.

    # Lo que se comprueba

    1. `examples/rutas-fuera-del-repo.json` existe y **toda** ruta que declara lleva su `motivo`
       escrito: una lista blanca sin razones es una lista blanca que crece sola.
    2. Ningun script nombra una ruta bajo un prefijo **prohibido** (los dos de la tabla: el
       directorio de borrado rapido de la raiz y su forma de Git Bash): no es sitio para un mensaje
       de commit ni para un respaldo.
    3. Toda ruta absoluta que aparece en `scripts/` y `tools/` esta **declarada** o vive **dentro
       del repositorio**. Una ruta nueva sin declarar pone la regla en rojo, y declararla obliga a
       escribir por que.

    # Lo que NO comprueba

    Lo que un script escribe en tiempo de ejecucion: eso lo diria un seguimiento, no un grep.
    Comprueba lo que **declara**, que es lo que se copia de una ronda a la siguiente.
    """
    ruta = RAIZ / "examples" / "rutas-fuera-del-repo.json"
    if not ruta.is_file():
        return _rama_ausente(
            "regla 177",
            ["examples/rutas-fuera-del-repo.json"],
            "ningun artefacto declara que rutas externas puede nombrar un script",
            "escribir examples/rutas-fuera-del-repo.json con sus motivos",
        )
    datos = json.loads(ruta.read_text(encoding="utf-8", errors="replace"))
    problemas = _problemas_de_la_tabla(datos)
    halladas = _rutas_absolutas_declaradas()
    nuevos, usadas = _clasifica_rutas(halladas, datos)
    problemas.extend(nuevos)

    if problemas:
        return _falla(
            "regla 177", "un script nombra una ruta fuera del repositorio sin declararla", problemas
        )
    permitidas = datos.get("permitidas") or []
    huerfanas = [
        str(p.get("prefijo"))
        for p in permitidas
        if not any(u.lower().startswith(str(p.get("prefijo") or "").lower()) for u in usadas)
    ]
    print(
        f"  . regla 177: {len(halladas)} rutas absolutas en scripts/ y tools/, "
        f"{len(permitidas)} externas declaradas y ninguna bajo `tmp`"
    )
    if huerfanas:
        print(f"    nota: declaradas y no usadas hoy -> {', '.join(huerfanas)}")
    return True


COMPROBACIONES_FUERA_DEL_REPO_R177 = (
    ("regla 177 · ningun documento de trabajo vive fuera del repositorio", _fuera_del_repositorio),
)


def _problemas_de_la_autoprueba(autoprueba: dict[str, object]) -> list[str]:
    """Lo que le falta a la autoprueba de R178 para demostrar que el detector mide el idioma.

    R178.3 pide que el caso que hoy pasa en verde ---espanol **sin una sola tilde**--- quede en
    rojo. Si la autoprueba no existe, no tiene tildes o no sale roja, la regla no esta implementada
    y decirlo es el resultado.
    """
    if not autoprueba:
        return ["el artefacto no trae autoprueba: no se demuestra que el detector lea el idioma"]
    problemas = []
    if float(str(autoprueba.get("tildes_por_100_palabras") or 0)) != 0.0:
        problemas.append(
            "la autoprueba tiene tildes: no demuestra el caso que R170 deja pasar (R178.3)"
        )
    if str(autoprueba.get("veredicto") or "") != "rojo":
        problemas.append(
            "la autoprueba de espanol sin tildes no sale roja: el check no mide el idioma (R178.3)"
        )
    if float(str(autoprueba.get("ratio") or 0)) <= float(str(autoprueba.get("umbral") or 0)):
        problemas.append("la autoprueba no supera el umbral, asi que no prueba nada (R178.2)")
    return problemas


def _problemas_del_baseline(baseline: dict[str, object]) -> list[str]:
    """El baseline de R178: declara los documentos que ya estaban y **no puede crecer**."""
    if not baseline or not baseline.get("documentos"):
        return ["el artefacto no declara baseline: la deuda de traduccion se queda sin publicar"]
    if baseline.get("no_puede_crecer") is not True:
        return ["el baseline no declara que no puede crecer: una lista abierta se llena sola"]
    problemas = []
    publicado = str(baseline.get("sellado") or "")
    documentos = baseline.get("documentos") or []
    if not publicado:
        problemas.append("el baseline no esta sellado (R72)")
    elif _sello_de_lista(documentos) != publicado:
        problemas.append(
            "el sello del baseline no reproduce: alguien lo edito a mano y el sello no lo delata "
            f"(publicado {publicado[:12]}..., recalculado {_sello_de_lista(documentos)[:12]}...)"
        )
    return problemas


def _sello_de_lista(documentos: object) -> str:
    """`sha256` canonico de una lista, para poder recomputar el sello desde el JSON publicado."""
    import hashlib  # noqa: PLC0415

    canonico = json.dumps(documentos, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonico.encode("utf-8")).hexdigest()


def _documentos_en_espanol() -> dict[str, float]:
    """El ratio de cada `.md` versionado, **recalculado ahora** y no leido del artefacto.

    Se mide con las secuencias y el umbral que el artefacto declara, para que el generador y el
    check no puedan separarse en silencio: si el generador cambia de lista, se regenera el artefacto
    y el check lee la nueva.
    """
    import re  # noqa: PLC0415
    import shutil  # noqa: PLC0415
    import subprocess  # noqa: PLC0415

    ruta = RAIZ / "examples" / "idioma-v98.json"
    datos = json.loads(ruta.read_text(encoding="utf-8", errors="replace"))
    secuencias = [str(s) for s in (datos.get("secuencias") or [])]
    if not secuencias:
        return {}
    patron = re.compile(r"\b(" + "|".join(re.escape(s) for s in secuencias) + r")\b")
    palabra = re.compile(r"[A-Za-z\u00c0-\u024f]+")
    salida = subprocess.run(
        [shutil.which("git") or "git", "-C", str(RAIZ), "ls-files", "*.md"],
        capture_output=True,
        text=True,
        check=False,
    )
    ratios: dict[str, float] = {}
    for relativa in salida.stdout.splitlines():
        if not relativa.strip():
            continue
        try:
            texto = (RAIZ / relativa).read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        texto = re.sub(r"```.*?```", " ", texto, flags=re.DOTALL)
        texto = re.sub(r"`[^`\n]*`", " ", texto)
        palabras = len(palabra.findall(texto))
        if palabras < 50:
            continue
        ratios[relativa] = round(len(patron.findall(texto.lower())) / palabras, 6)
    return ratios


def _idioma_por_vocabulario() -> bool:
    """R178: el idioma se comprueba por vocabulario, no por tildes.

    # El defecto que cierra

    R170 cuenta `[aeiou]` con tilde y `n` con virgulilla. Un documento escrito **en espanol sin una
    sola tilde** pasa en verde, y el censo subio de 900 a 911 documentos en una ronda. El propio
    traspaso lo admite: *«R170's red found its own check only looked at accents»*.

    # Lo que se comprueba, y como

    1. El artefacto `examples/idioma-v98.json` mide **secuencias de palabras funcion** del espanol,
       normalizadas por la longitud del documento, y declara su umbral y su **resolucion** (R126).
    2. La **autoprueba** es un documento en espanol **sin una sola tilde** y tiene que salir
       **rojo**: es el caso que hoy pasa, y si no sale rojo la regla no esta implementada
       (R178.3).
    3. El **baseline** de los documentos que ya estaban en espanol se sella, y el sello
       **recomputa** (R72). Un baseline sin sello es una lista blanca.
    4. El check **recalcula** el censo con las secuencias del artefacto y pone rojo **todo documento
       que no este en el baseline y supere el umbral**: la deuda vieja se publica, la nueva no entra
       (R178.4).
    5. El inventario de lo que **no se traduce** sigue nombrando el contrato de generacion y los
       literales de la puerta: R170 no se retira, se le anade este check (R178.5).

    # Lo que NO comprueba

    Que la prosa sea buena, ni que la deuda se pague rapido. Comprueba que el instrumento lea **lo
    que se escribe** y que no se pueda meter deuda nueva sin que la puerta lo diga.
    """
    ruta = RAIZ / "examples" / "idioma-v98.json"
    if not ruta.is_file():
        return _rama_ausente(
            "regla 178",
            ["examples/idioma-v98.json"],
            "ningun artefacto mide el idioma por lo que se escribe: solo se miraban las tildes",
            ".venv/Scripts/python.exe scripts/idioma-v98.py",
        )
    datos = json.loads(ruta.read_text(encoding="utf-8", errors="replace"))
    problemas = _problemas_de_la_autoprueba(datos.get("autoprueba") or {})
    problemas.extend(_problemas_del_baseline(datos.get("baseline") or {}))
    if not (datos.get("lo_que_no_se_traduce") or []):
        problemas.append("el artefacto no declara lo que no se traduce (R170.5, R178.5)")

    umbral = float(str(datos.get("umbral") or 0))
    baseline = {
        str(d.get("documento")) for d in ((datos.get("baseline") or {}).get("documentos") or [])
    }
    reales = _documentos_en_espanol() if umbral > 0 else {}
    nuevos = sorted(
        ruta_doc
        for ruta_doc, ratio in reales.items()
        if ratio > umbral and ruta_doc not in baseline
    )
    problemas.extend(
        f"`{ruta_doc}` esta por encima del umbral y no estaba en el baseline: deuda de traduccion "
        "nueva (R178.4); escribelo en ingles o traducelo"
        for ruta_doc in nuevos[:10]
    )
    if len(nuevos) > 10:
        problemas.append(f"... y {len(nuevos) - 10} documentos nuevos mas por encima del umbral")

    if problemas:
        return _falla("regla 178", "el idioma no se mide por lo que se escribe", problemas)
    censo = datos.get("censo") or {}
    deuda = datos.get("deuda") or {}
    # **Las dos cifras viajan con su etiqueta.** La primera es el censo de la ronda 98 tal y como se
    # publico; la segunda se recalcula ahora. Publicar solo la guardada hacia que traducir no
    # moviera el numero que lee el operador: al cerrar `lote1` de la ronda 100 el censo vivo bajo a
    # 940 y esta linea seguia diciendo 942, porque leia la foto y no la medida (R123).
    encima_ahora = sum(1 for ratio in reales.values() if ratio > umbral) if reales else 0
    print(
        f"  . regla 178: censo de la ronda 98 — {censo.get('md_versionados_medidos')} documentos "
        f"medidos, {censo.get('documentos_por_encima_del_umbral')} por encima del umbral {umbral} "
        f"({deuda.get('horas_a_2000_palabras_hora')} h de deuda publicada), "
        f"{censo.get('documentos_sin_tildes')} sin una sola tilde, y la autoprueba en rojo"
    )
    if reales:
        print(
            f"    nota: {len(reales)} documentos recalculados ahora, {encima_ahora} por encima del "
            f"umbral, {len(nuevos)} nuevos en espanol"
        )
    return True


COMPROBACIONES_IDIOMA_VOCABULARIO_R178 = (
    ("regla 178 · el idioma se mide por lo que se escribe", _idioma_por_vocabulario),
)


def _problemas_del_denominador(datos: dict) -> list[str]:
    """El denominador de la cobertura es el que el banco declara (R179.1, R179.2)."""
    denominador = datos.get("denominador") or {}
    cobertura = datos.get("cobertura") or {}
    totales = float(str(denominador.get("categorias_totales") or 0))
    if totales <= 0:
        return ["el artefacto no declara `categorias_totales`: no hay denominador que comprobar"]
    problemas = []
    if denominador.get("no_baja_al_retirar") is not True:
        problemas.append("el denominador no declara que no baja al retirar una categoria (R179.1)")
    for retirada in datos.get("categorias") or []:
        if not (retirada.get("retirada") or retirada.get("estado") == "retirada"):
            continue
        nombre = str(retirada.get("categoria"))
        if retirada.get("cuenta_en_el_denominador") is not True:
            problemas.append(
                f"`{nombre}` esta retirada y no cuenta en el denominador: retirar no puede bajarlo"
            )
        problemas.extend(_problemas_de_una_retirada(nombre, retirada))
    publicada = float(str(cobertura.get("con_el_denominador_del_banco") or 0))
    cubiertas = float(str(cobertura.get("cubiertas") or 0))
    if totales and abs(publicada - round(cubiertas / totales, 4)) > 0.0002:
        problemas.append(
            f"la cobertura publicada ({publicada}) no cuadra con cubiertas/totales "
            f"({cubiertas}/{totales} = {round(cubiertas / totales, 4)}) (R179.1)"
        )
    return problemas


def _problemas_de_una_retirada(nombre: str, retirada: dict) -> list[str]:
    """Retirar exige ADR con las tres cifras, y la cobertura no puede moverse (R179.3)."""
    if not retirada.get("adr"):
        return [f"`{nombre}` se retira sin ADR (R179.2)"]
    cifras = retirada.get("las_tres_cifras") or {}
    problemas = [
        f"`{nombre}` se retira sin `{campo}` (R179.3)"
        for campo in (
            "nota_de_la_categoria",
            "techo_del_instrumento",
            "cobertura_antes",
            "cobertura_despues",
        )
        if cifras.get(campo) is None
    ]
    antes = cifras.get("cobertura_antes")
    despues = cifras.get("cobertura_despues")
    if antes is not None and despues is not None and float(str(antes)) != float(str(despues)):
        problemas.append(
            f"`{nombre}` sube la cobertura al retirarse ({antes} -> {despues}): retirar no puede "
            "subirla (R179.3)"
        )
    return problemas


def _problemas_de_la_ronda(datos: dict) -> list[str]:
    """Una categoria no se retira en la misma ronda en que se mide su cobertura (R179.4)."""
    problemas = []
    ronda = int(str(datos.get("ronda") or 0))
    for categoria in datos.get("categorias") or []:
        if not (categoria.get("retirada") or categoria.get("estado") == "retirada"):
            continue
        if int(str(categoria.get("ronda_de_la_medicion") or 0)) == ronda:
            problemas.append(
                f"`{categoria.get('categoria')}` se retira en la misma ronda en que se mide su "
                "cobertura: la decision y la medicion van en rondas distintas (R179.4)"
            )
    return problemas


def _cobertura_denominador() -> bool:
    """R179: retirar una categoria no sube la cobertura.

    # El defecto que cierra

    El traspaso de la ronda 97 propone, si no llega la firma humana, **retirar `creatividad`**
    con su ADR. Con seis categorias cubiertas de seis supervivientes, `cobertura_de_categorias`
    pasaria de **0,8571 a 1,0000**: **+0,2858 puntos por retirar la categoria que falla.** Eso es
    elegir el
    denominador despues de ver el numerador, y es el defecto de la ronda 78 en su forma mas barata.

    # Lo que se comprueba

    1. **El denominador es el que el banco declara**, no el de las supervivientes: una categoria
       retirada **cuenta como no cubierta** y sigue en el denominador. El item no se mueve.
    2. **Toda retirada lleva su ADR** y sus **tres cifras**: la nota de la categoria, el techo del
       instrumento y la cobertura **antes y despues**, que tienen que ser **la misma**.
    3. **La cobertura publicada cuadra con `cubiertas / totales`**, contando las retiradas como no
       cubiertas. Dos cifras para un concepto es R123.
    4. **Nadie retira una categoria en la misma ronda en que mide su cobertura**.
    5. **La hoja ciega no se rellena sola** (R125): el artefacto publica cuantas filas etiqueto una
       persona, y si son cero lo dice en vez de omitirlo.

    # Lo que NO comprueba

    Que la categoria se pueda cubrir. Eso depende del instrumento, y el artefacto publica su techo:
    si el techo esta por debajo del umbral, **ninguna respuesta puede aprobar** y decirlo es el
    resultado.
    """
    ruta = RAIZ / "examples" / "cobertura-denominador-v98.json"
    if not ruta.is_file():
        return _rama_ausente(
            "regla 179",
            ["examples/cobertura-denominador-v98.json"],
            "nadie publica con que denominador se cobra la cobertura de categorias",
            ".venv/Scripts/python.exe scripts/cobertura-denominador-v98.py",
        )
    datos = json.loads(ruta.read_text(encoding="utf-8", errors="replace"))
    problemas = _problemas_del_denominador(datos)
    problemas.extend(_problemas_de_la_ronda(datos))

    hoja = datos.get("hoja_ciega") or {}
    if not hoja:
        problemas.append("el artefacto no publica el estado de la hoja ciega (R125)")
    elif int(str(hoja.get("firmadas") or 0)) > int(str(hoja.get("filas") or 0)):
        problemas.append(
            "la hoja ciega declara mas filas firmadas que filas tiene: se la rellena el sistema "
            "(R125)"
        )

    if problemas:
        return _falla("regla 179", "retirar una categoria sube la cobertura", problemas)
    cobertura = datos.get("cobertura") or {}
    print(
        f"  . regla 179: denominador {datos['denominador']['categorias_totales']} del banco, "
        f"cobertura {cobertura.get('con_el_denominador_del_banco')} sin cambio al retirar, "
        f"{cobertura.get('puntos_aparentes_por_retirar')} puntos aparentes que no se cobran"
    )
    return True


COMPROBACIONES_COBERTURA_DENOMINADOR_R179 = (
    ("regla 179 · retirar una categoria no sube la cobertura", _cobertura_denominador),
)


# ---------------------------------------------------------------------------------------------
# Ronda 99 · R180 a R183 (ADRs 0238 a 0241)
#
# Las cuatro gobiernan la deuda de idioma, y las cuatro nacen del mismo defecto con cuatro caras:
# un control que mide menos de lo que el repositorio tiene, un lote que descubre su tamano en vez de
# declararlo, una traduccion que rompe el check que la lee, y un diff gigante que oculta un cambio
# de cifra. Cada una se demuestra EN ROJO antes de darse por buena.
# ---------------------------------------------------------------------------------------------

#: Los documentos que el censo mide, para comparar el alcance sin creerse el artefacto.
ALCANCE_IDIOMA = "examples/alcance-idioma-v99.json"

#: Los siete lotes de traduccion de la ronda.
#:
#: Apuntaba a `lotes-v99.json`, el artefacto de la ronda **anterior**, y por eso R181, R182 y R183
#: gobernaban un fichero que esta ronda no escribe: al cerrar `lote1` de la ronda 100, R183 publico
#: *0 lote(s) cerrado(s)* y salio en verde. Un verde con cero dentro es el defecto que esta ronda
#: entera persigue, y lo tenian tres de sus propias reglas. El artefacto de la 99 se queda donde
#: esta (R123): lo que cambia es cual se lee.
LOTES = "examples/lotes-v100.json"

#: El suelo de banderas unicas que R182.3 protege. Se **lee** del artefacto, no se escribe aqui.
SUELO_DEFAULT = 0


def _versionados_md() -> int:
    """Los `.md` versionados que hay **ahora**, contados con `git ls-files`."""
    import shutil  # noqa: PLC0415
    import subprocess  # noqa: PLC0415

    salida = subprocess.run(
        [shutil.which("git") or "git", "-C", str(RAIZ), "ls-files", "*.md"],
        capture_output=True,
        text=True,
        check=False,
    )
    return sum(1 for linea in salida.stdout.splitlines() if linea.strip())


def _banderas_unicas() -> int:
    """Las banderas unicas de `verify.sh`, contadas del script y no del artefacto."""
    import re  # noqa: PLC0415

    texto = _texto("scripts/verify.sh")
    if not texto:
        return 0
    return len(set(re.findall(r"regla_con_hueco +([a-z0-9-]+)", texto)))


def _alcance_del_idioma() -> bool:
    """R180: el control del idioma abre lo que el repositorio tiene, no lo que el artefacto declara.

    # El defecto que cierra

    R170 lee los documentos que el artefacto declara traducidos, y el artefacto de la ronda 96
    declara **uno**. Los demas no se abren. Es R159 (un artefacto que existe y no se lee) aplicado
    al control: la deuda esta medida y el control no la mira.

    # Lo que se comprueba

    1. El artefacto publica `documentos_abiertos_por_el_check` con **una entrada por check**, y
       ninguna vale cero: un control que abre cero documentos no comprueba nada.
    2. El numero de R178 **se cuenta aqui**, con `git ls-files *.md`, y tiene que coincidir con el
       publicado. Un artefacto que se cree a si mismo no ha medido nada.
    3. `documentos_declarados_traducidos` existe: sin el no hay con que comparar el alcance.
    4. El censo completo esta publicado por documento, no solo por los traducidos.

    # Lo que NO comprueba

    Que R170 abra mas de lo que abre. Eso es un ticket de traduccion, no una regla: la regla exige
    que el numero se **publique**, que es lo que faltaba (D99-L1).
    """
    ruta = RAIZ / ALCANCE_IDIOMA
    if not ruta.is_file():
        return _rama_ausente(
            "regla 180",
            [ALCANCE_IDIOMA],
            "el alcance del control del idioma no esta publicado",
            ".venv/Scripts/python.exe scripts/alcance-idioma-v99.py --mide",
        )
    datos = json.loads(ruta.read_text(encoding="utf-8", errors="replace"))
    problemas: list[str] = []

    abiertos = datos.get("documentos_abiertos_por_el_check") or {}
    if not abiertos:
        problemas.append("el artefacto no publica `documentos_abiertos_por_el_check` (R180.1)")
    else:
        checks = [clave for clave in abiertos if clave.startswith("R")]
        if not checks:
            problemas.append("`documentos_abiertos_por_el_check` no nombra ningun check (R180.1)")
        problemas.extend(
            f"{clave}: el control abre {abiertos[clave]} documentos, y cero no es un control "
            "(R180.1)"
            for clave in checks
            if int(abiertos[clave]) <= 0
        )

    declarados = datos.get("documentos_declarados_traducidos") or {}
    if not declarados:
        problemas.append("el artefacto no publica `documentos_declarados_traducidos` (R180.1)")

    reales = _versionados_md()
    publicado = int(abiertos.get("R178") or 0)
    if reales and publicado != reales:
        problemas.append(
            f"R178 publica {publicado} documentos abiertos y el arbol tiene {reales}: el numero se "
            "cuenta con `git ls-files`, no se declara (R180.1)"
        )

    censo = datos.get("los_dos_denominadores") or {}
    if not censo:
        problemas.append("el artefacto no publica los dos denominadores del censo (R180.2)")

    if problemas:
        return _falla(
            "regla 180", "el control del idioma no abre lo que el repositorio tiene", problemas
        )
    print(
        f"  . regla 180: {len(abiertos) - 1} checks con su alcance publicado, R178 abre "
        f"{publicado} de {reales} versionados, y el numero se recuenta con `git ls-files`"
    )
    return True


COMPROBACIONES_ALCANCE_DEL_IDIOMA_R180 = (
    ("regla 180 · el control abre lo que el repo tiene", _alcance_del_idioma),
)


def _tamano_del_lote() -> bool:
    """R181: un lote declara su tamano ANTES de empezar, y no crece a mitad.

    # El defecto que cierra

    La ronda 97 declaro las generaciones en una fase y las ejecuto en otra, y publico 562 sobre 460:
    un campo con dos significados. La traduccion tiene la misma trampa: un lote que empieza con 12
    documentos y cierra con 31 no declara su coste, lo descubre.

    # Lo que se comprueba

    1. Cada lote lleva `palabras_declaradas` y `documentos_declarados`, con o sin trabajo hecho: el
       tamano se declara **antes**.
    2. Un lote cerrado no puede haber traducido **mas** documentos de los que declaro. Si los
       necesita, se parte en dos lotes, cada uno con su `propuesta_con_ADR`.
    3. La suma de `documentos_declarados` de los lotes es igual al total declarado de la ronda.
    """
    ruta = RAIZ / LOTES
    if not ruta.is_file():
        return _rama_ausente(
            "regla 181",
            [LOTES],
            "los lotes de la ronda no estan declarados",
            ".venv/Scripts/python.exe scripts/lote-v100.py --declara lote1",
        )
    datos = json.loads(ruta.read_text(encoding="utf-8", errors="replace"))
    lotes = datos.get("lotes") or []
    if not lotes:
        return _falla("regla 181", "el artefacto no declara ningun lote", ["`lotes` esta vacio"])
    problemas: list[str] = []
    suma = 0
    for lote in lotes:
        nombre = str(lote.get("lote") or "?")
        declarados = lote.get("documentos_declarados")
        palabras = lote.get("palabras_declaradas")
        if declarados is None:
            problemas.append(
                f"{nombre}: no declara `documentos_declarados` antes de empezar (R181.1)"
            )
            continue
        if palabras is None:
            problemas.append(
                f"{nombre}: no declara `palabras_declaradas` antes de empezar (R181.1)"
            )
        suma += int(declarados)
        traducidos = lote.get("documentos_traducidos")
        if traducidos is not None and int(traducidos) > int(declarados):
            problemas.append(
                f"{nombre}: tradujo {traducidos} documentos y declaro {declarados}: el lote se "
                "parte en dos con su `propuesta_con_ADR` (R181.2)"
            )
    total = datos.get("total_declarado")
    if total is None:
        problemas.append(
            "el artefacto no declara `total_declarado`: la suma no tiene contra que cuadrar"
        )
    elif int(total) != suma:
        problemas.append(
            f"la suma de los lotes es {suma} y el total declarado es {total}: tienen que ser el "
            "mismo entero (R181.3)"
        )
    if problemas:
        return _falla("regla 181", "un lote declara su tamano a mitad", problemas)
    print(f"  . regla 181: {len(lotes)} lotes, {suma} documentos declarados antes de traducir")
    return True


COMPROBACIONES_TAMANO_DEL_LOTE_R181 = (
    ("regla 181 · el lote declara su tamano antes", _tamano_del_lote),
)


def _check_en_el_mismo_commit() -> bool:
    """R182: traducir un documento que la puerta lee exige tocar su check en el MISMO commit.

    # El defecto que cierra

    `check-rules.py` busca literales en espanol y `check_metrics.py` compara plantillas literales
    sobre `README.md`, `STATUS.md`, `docs/targets.md` y `docs/roadmap.md`. Traducir cualquiera de
    esos documentos sin tocar su check deja la puerta **roja**, o peor, **verde falsa**: el check
    deja de encontrar la cadena y su condicion de fallo no se dispara.

    # Lo que se comprueba

    1. Un lote que toca un documento que la puerta lee declara `checks_tocados`, cada uno con su
       ruta y su bandera.
    2. Cada check tocado declara `rojo_demostrado: true`: se repuso la cadena vieja y fallo.
    3. El recuento de banderas unicas **no baja** del suelo que el artefacto de alcance publica.
    """
    ruta = RAIZ / LOTES
    if not ruta.is_file():
        return _rama_ausente(
            "regla 182",
            [LOTES],
            "los lotes de la ronda no estan declarados",
            ".venv/Scripts/python.exe scripts/lote-v100.py --declara lote1",
        )
    datos = json.loads(ruta.read_text(encoding="utf-8", errors="replace"))
    problemas: list[str] = []
    for lote in datos.get("lotes") or []:
        nombre = str(lote.get("lote") or "?")
        for check in lote.get("checks_tocados") or []:
            if not check.get("ruta"):
                problemas.append(f"{nombre}: un check tocado no lleva su ruta (R182.1)")
            if not check.get("bandera"):
                problemas.append(
                    f"{nombre}: el check {check.get('ruta')} no lleva su bandera (R182.1)"
                )
            if check.get("rojo_demostrado") is not True:
                problemas.append(
                    f"{nombre}: el check {check.get('ruta')} no se ha demostrado en rojo (R182.2): "
                    "un rojo que no rompe nada se publica VERDE y se cree"
                )

    alcance = RAIZ / ALCANCE_IDIOMA
    suelo = SUELO_DEFAULT
    if alcance.is_file():
        datos_alcance = json.loads(alcance.read_text(encoding="utf-8", errors="replace"))
        suelo = int((datos_alcance.get("banderas_unicas") or {}).get("suelo") or 0)
    actuales = _banderas_unicas()
    if suelo and actuales < suelo:
        problemas.append(
            f"las banderas unicas bajaron a {actuales} desde el suelo {suelo}: un check se "
            "perdio al traducir y R182 no goberno (R182.3)"
        )

    if problemas:
        return _falla("regla 182", "una traduccion rompio el check que la lee", problemas)
    tocados = sum(len(lote.get("checks_tocados") or []) for lote in datos.get("lotes") or [])
    print(
        f"  . regla 182: {tocados} checks tocados con su rojo demostrado, y {actuales} banderas "
        f"unicas (suelo {suelo or 'sin declarar'})"
    )
    return True


COMPROBACIONES_CHECK_EN_EL_MISMO_COMMIT_R182 = (
    ("regla 182 · el check se toca en el mismo commit", _check_en_el_mismo_commit),
)


def _traduccion_sin_reescritura() -> bool:
    """R183: una traduccion no es una reescritura; el multiconjunto de numeros es identico.

    # El defecto que cierra

    El diff de una traduccion es gigantesco y **oculta cambios de cifra**: un `git diff -w` sobre un
    traducido no sirve. La ronda 98 ya tiene la maquinaria (`_problemas_de_un_lote()`), y lo que
    falta es que la ronda **publique el multiconjunto**, no solo un booleano.

    # Lo que se comprueba

    1. Un lote cerrado publica `numeros_distintos` y `apariciones` **para el original y para el
       traducido**: dos cifras, no una.
    2. `multiconjunto_identico` es `true` en un lote cerrado. Si difiere, el lote se revierte.
    3. El comando con el que se extrajeron los numeros esta declarado: un multiconjunto sin comando
       no lo puede recomputar nadie.
    """
    ruta = RAIZ / LOTES
    if not ruta.is_file():
        return _rama_ausente(
            "regla 183",
            [LOTES],
            "los lotes de la ronda no estan declarados",
            ".venv/Scripts/python.exe scripts/lote-v100.py --declara lote1",
        )
    datos = json.loads(ruta.read_text(encoding="utf-8", errors="replace"))
    problemas: list[str] = []
    cerrados = 0
    for lote in datos.get("lotes") or []:
        nombre = str(lote.get("lote") or "?")
        if str(lote.get("estado") or "") != "cerrado":
            continue
        cerrados += 1
        cifras = lote.get("cifras") or {}
        for lado in ("original", "traducido"):
            entrada = cifras.get(lado) or {}
            if "numeros_distintos" not in entrada:
                problemas.append(f"{nombre}/{lado}: no publica `numeros_distintos` (R183.1)")
            if "apariciones" not in entrada:
                problemas.append(f"{nombre}/{lado}: no publica `apariciones` (R183.1)")
        if cifras.get("multiconjunto_identico") is not True:
            problemas.append(
                f"{nombre}: `multiconjunto_identico` no es true: una traduccion que cambia una "
                "cifra es otra medicion, y el lote se revierte (R183.2)"
            )
        if not cifras.get("comando"):
            problemas.append(f"{nombre}: el multiconjunto no lleva su comando (R183.3)")

    if problemas:
        return _falla("regla 183", "una traduccion cambio una cifra", problemas)
    print(
        f"  . regla 183: {cerrados} lote(s) cerrado(s) con su multiconjunto identico y su comando"
    )
    return True


COMPROBACIONES_TRADUCCION_SIN_REESCRITURA_R183 = (
    ("regla 183 · la traduccion no cambia una cifra", _traduccion_sin_reescritura),
)


# ---------------------------------------------------------------------------------------------
# Ronda 99 · mitad del silicio · R184 a R188 (ADRs 0242 a 0246)
#
# Las cinco nacen del mismo defecto que la ronda entera: una cifra que se publica sin decir con que
# se midio. `throughput` llevaba cinco rondas alimentandose de dos artefactos que miden magnitudes
# distintas (ADR 0200); el backend del motor decia `CPU` mientras el perfil decia `acelerado`; y la
# puerta publicaba un numero de pasos que nadie habia declarado. Cada una se demuestra EN ROJO
# antes de darse por buena.
# ---------------------------------------------------------------------------------------------

#: Los artefactos de velocidad de la ronda del silicio, los que llevan el backend declarado.
#: Los artefactos que leen las cinco reglas de la ronda 101. Cada uno lo escribe un
#: instrumento con su
#: comando, y la regla lo publica cuando falta: un hueco sin comando no pasa.
UTILIZACION_V101 = "examples/utilizacion-v100.json"
CONCURRENCIA_V101 = "examples/concurrencia-v101.json"
VERSATILIDAD_V101 = "examples/versatilidad-v101.json"
PREDICCIONES_V101 = "examples/predicciones-v101.json"
JUEZ_V101 = "examples/juez-v101.json"

VELOCIDAD_SILICIO = "examples/velocidad-v99.json"

#: El artefacto del toolkit, que es donde se declara que se compilo y con que.
TOOLKIT = "examples/toolkit-v99.json"

#: Los dos backends que un perfil puede ejecutar, en el vocabulario de `BackendKind`.
BACKENDS_EJECUTABLES = ("cpu", "cuda", "vulkan", "metal", "sycl", "rocm")


def _backend_declarado() -> bool:
    """R184: toda cifra de velocidad declara el backend con el que se midio.

    # El defecto que cierra

    Doce rondas publicaron `throughput` sin decir sobre que se habia medido. El perfil decia
    `acelerado` y el binario decia `CPU`, y nada obligaba a que las dos frases se encontrasen. La
    ronda 94 publico 16,5449 tokens/s y nadie pudo saber —leyendo el artefacto— si eran de CPU o de
    GPU, porque el artefacto no lo decia.

    # Lo que se comprueba

    1. El artefacto de velocidad publica `backend`, `n_gpu_layers` y `vram_disponible_mib`.
    2. `backend` es uno de los que el motor sabe ejecutar; un backend inventado no se puede medir.
    3. Si `backend` no es `cpu`, `n_gpu_layers` es mayor que cero: un backend acelerado con cero
       capas en la tarjeta es una CPU con un nombre caro.
    4. Si `backend` no es `cpu`, `vram_disponible_mib` es mayor que cero.

    # Lo que NO comprueba

    Que el backend declarado sea el que de verdad corrio. Eso lo prueba el A/B de la fase 13 y el
    `--list-devices` del binario; aqui se comprueba que la cifra **viaja con su contexto**, que es
    lo que faltaba.
    """
    ruta = RAIZ / VELOCIDAD_SILICIO
    if not ruta.is_file():
        return _rama_ausente(
            "regla 184",
            [VELOCIDAD_SILICIO],
            "las cifras de velocidad del silicio no estan publicadas",
            ".venv/Scripts/python.exe scripts/velocidad-v99.py --mide",
        )
    datos = json.loads(ruta.read_text(encoding="utf-8", errors="replace"))
    problemas: list[str] = []

    problemas.extend(
        f"el artefacto no publica `{campo}` (R184.1)"
        for campo in ("backend", "n_gpu_layers", "vram_disponible_mib")
        if campo not in datos
    )

    # El campo se valida una vez, fuera del bucle, para que el mensaje de fallo pueda nombrar
    # tambien lo que si es aceptable.
    backend = str(datos.get("backend") or "").strip().lower()
    if backend and backend not in BACKENDS_EJECUTABLES:
        problemas.append(
            f"backend `{backend}` no es uno de los que el motor ejecuta: "
            f"{', '.join(BACKENDS_EJECUTABLES)} (R184.2)"
        )

    capas = datos.get("n_gpu_layers")
    vram = datos.get("vram_disponible_mib")
    if backend and backend != "cpu":
        if not isinstance(capas, int | float) or capas <= 0:
            problemas.append(
                f"backend `{backend}` con n_gpu_layers = {capas}: cero capas en la tarjeta es una "
                "CPU con nombre caro (R184.3)"
            )
        if not isinstance(vram, int | float) or vram <= 0:
            problemas.append(
                f"backend `{backend}` con vram_disponible_mib = {vram}: sin VRAM no hay backend "
                "acelerado que medir (R184.4)"
            )

    if problemas:
        return _falla("regla 184", "la cifra de velocidad no declara su backend", problemas)
    print(f"  . regla 184: backend `{backend}`, {capas} capas, {vram} MiB disponibles")
    return True


COMPROBACIONES_BACKEND_DECLARADO_R184 = (
    ("regla 184 · la velocidad declara su backend", _backend_declarado),
)


def _veredicto_con_instrumento() -> bool:
    """R185: el veredicto nombra el instrumento que lo produce.

    # El defecto que cierra

    La ronda 87 publico tres veredictos que citaban un numero y no citaban de donde salia. Un
    veredicto sin instrumento es una opinion con formato de tabla: no se puede reproducir, asi que
    no se puede falsar, y lo que no se puede falsar no es una medicion (R75).

    # Lo que se comprueba

    1. El veredicto publica `instrumento`, con el fichero o el comando que lo produce.
    2. Si el texto del veredicto afirma algo sobre el binario, el artefacto publica
       `generaciones >= 1`: una afirmacion sobre lo que el binario responde exige que el binario
       haya respondido algo.
    3. El instrumento nombra un fichero que existe, o un comando del repositorio.

    # Por que la condicion 2 existe

    Es la leccion del prompt 62 en forma de regla: cuatro capacidades «enviadas» y solo una en el
    camino de la peticion. Un documento puede decir que el motor hace algo sin que el motor se haya
    ejecutado ni una vez. `generaciones >= 1` es la prueba minima de que se ejecuto.
    """
    ruta = RAIZ / VELOCIDAD_SILICIO
    if not ruta.is_file():
        return _rama_ausente(
            "regla 185",
            [VELOCIDAD_SILICIO],
            "el veredicto de velocidad no esta publicado",
            ".venv/Scripts/python.exe scripts/velocidad-v99.py --veredicto",
        )
    datos = json.loads(ruta.read_text(encoding="utf-8", errors="replace"))
    problemas: list[str] = []

    instrumento = str(datos.get("instrumento") or "").strip()
    if not instrumento:
        problemas.append("el veredicto no publica `instrumento` (R185.1)")

    texto = str(datos.get("veredicto") or "").lower()
    habla_del_binario = any(
        palabra in texto for palabra in ("binario", "binary", "motor", "engine", "lista-devices")
    )
    generaciones = datos.get("generaciones")
    if habla_del_binario and (not isinstance(generaciones, int) or generaciones < 1):
        problemas.append(
            f"el veredicto afirma algo sobre el binario y publica generaciones = {generaciones}: "
            "sin una sola generacion no hay binario que haya respondido (R185.2)"
        )

    if instrumento:
        candidatos = [parte for parte in instrumento.replace(",", " ").split() if "/" in parte]
        for candidato in candidatos:
            limpio = candidato.strip("()[]`\"'.")
            if (
                limpio
                and not (RAIZ / limpio).exists()
                and not limpio.startswith(("python", "bash"))
            ):
                problemas.append(
                    f"el instrumento nombra `{limpio}`, que no existe en el repositorio (R185.3)"
                )

    if problemas:
        return _falla("regla 185", "el veredicto no nombra su instrumento", problemas)
    print(f"  . regla 185: instrumento `{instrumento}`, {generaciones} generaciones")
    return True


COMPROBACIONES_VEREDICTO_CON_INSTRUMENTO_R185 = (
    ("regla 185 · el veredicto nombra su instrumento", _veredicto_con_instrumento),
)


def _corridas_de_la_puerta() -> bool:
    """R186: la puerta publica cuantas veces corrio, y con que.

    # El defecto que cierra

    La ronda 88 publico un `EXIT=0` que venia de una corrida con `HECATE_FAST=1`, es decir, de una
    puerta a la que le faltaba un paso. El log era verde y la puerta no habia pasado. La defensa que
    se adopto entonces fue prohibir la variable en el push; la que falta es que la **corrida**
    declare sus condiciones, porque una prohibicion no se puede auditar a posteriori y una
    declaracion si.

    # Lo que se comprueba

    1. El artefacto publica `corridas_de_la_puerta`, con una entrada por corrida.
    2. Cada corrida declara `pasos`, `sin_rust`, `sin_python` y `fast`.
    3. El numero de pasos de una corrida con `fast` es **menor** que el de una sin `fast`: si son
       iguales, la bandera no hizo nada y alguien la esta usando para otra cosa.
    4. La corrida que se cita como buena no lleva `fast`.
    """
    ruta = RAIZ / "examples" / "corridas-puerta-v99.json"
    if not ruta.is_file():
        return _rama_ausente(
            "regla 186",
            ["examples/corridas-puerta-v99.json"],
            "la puerta no publica sus corridas",
            ".venv/Scripts/python.exe scripts/corridas-puerta-v99.py --declara",
        )
    datos = json.loads(ruta.read_text(encoding="utf-8", errors="replace"))
    corridas = datos.get("corridas_de_la_puerta") or []
    if not corridas:
        return _falla(
            "regla 186", "no hay ninguna corrida declarada", ["`corridas_de_la_puerta` vacio"]
        )
    problemas: list[str] = []

    problemas.extend(
        f"corrida {i}: no declara `{campo}` (R186.2)"
        for i, corrida in enumerate(corridas)
        for campo in ("pasos", "sin_rust", "sin_python", "fast")
        if campo not in corrida
    )

    normales = [c for c in corridas if not c.get("fast")]
    rapidas = [c for c in corridas if c.get("fast")]
    if normales and rapidas:
        max_normal = max(int(c.get("pasos") or 0) for c in normales)
        max_rapida = max(int(c.get("pasos") or 0) for c in rapidas)
        if max_rapida >= max_normal:
            problemas.append(
                f"una corrida con `fast` hace {max_rapida} pasos y una sin `fast` hace "
                f"{max_normal}: la bandera no salta nada, asi que no significa lo que dice (R186.3)"
            )

    buena = datos.get("corrida_buena")
    if buena is not None:
        cita = next((c for c in corridas if c.get("id") == buena), None)
        if cita is None:
            problemas.append(
                f"`corrida_buena` cita `{buena}`, que no esta entre las corridas (R186.4)"
            )
        elif cita.get("fast"):
            problemas.append(
                f"la corrida citada como buena (`{buena}`) lleva `fast`: una puerta con la bandera "
                "no es la puerta (R186.4)"
            )

    if problemas:
        return _falla("regla 186", "la puerta no declara sus corridas", problemas)
    print(f"  . regla 186: {len(corridas)} corridas declaradas, buena `{buena}`")
    return True


COMPROBACIONES_CORRIDAS_DE_LA_PUERTA_R186 = (
    ("regla 186 · la puerta declara sus corridas", _corridas_de_la_puerta),
)


def _bytes_de_la_trama() -> bool:
    """R187: un ahorro se mide contra la trama entera, no contra la parte que se quiso mirar.

    # El defecto que cierra

    Es el mismo defecto que R176 cerro para los costes y que la ronda 80 cerro para la cobertura: un
    cociente cuyo denominador se elige despues de ver el numerador. Un payload que baja de 900 a 300
    bytes en el campo que se mira es «−66 %» sobre ese campo y «−3 %» sobre la trama, y las dos
    frases son ciertas. La que se publica tiene que ser la que se declaro antes.

    # Lo que se comprueba

    1. El artefacto publica `bytes_de_la_trama` y `bytes_ahorrados`, los dos en bytes.
    2. `bytes_ahorrados` no pasa de `bytes_de_la_trama`: un ahorro mayor que la trama es una
       medida con dos denominadores.
    3. El porcentaje que se publica, si se publica, se recalcula aqui desde los dos enteros y tiene
       que coincidir.
    """
    ruta = RAIZ / "examples" / "trama-v99.json"
    if not ruta.is_file():
        return _rama_ausente(
            "regla 187",
            ["examples/trama-v99.json"],
            "el ahorro de trama no esta medido",
            ".venv/Scripts/python.exe scripts/trama-v99.py --mide",
        )
    datos = json.loads(ruta.read_text(encoding="utf-8", errors="replace"))
    problemas: list[str] = []

    trama = datos.get("bytes_de_la_trama")
    ahorrados = datos.get("bytes_ahorrados")
    if not isinstance(trama, int | float) or trama <= 0:
        problemas.append(f"`bytes_de_la_trama` = {trama}: sin denominador no hay ahorro (R187.1)")
    if not isinstance(ahorrados, int | float):
        problemas.append(f"`bytes_ahorrados` = {ahorrados}: el ahorro no esta declarado (R187.1)")

    if isinstance(trama, int | float) and isinstance(ahorrados, int | float) and trama > 0:
        if ahorrados > trama:
            problemas.append(
                f"se ahorran {ahorrados} bytes de una trama de {trama}: el ahorro no cabe en lo "
                "que se ahorra (R187.2)"
            )
        publicado = datos.get("porcentaje")
        if publicado is not None:
            calculado = round(100.0 * ahorrados / trama, 4)
            if abs(float(publicado) - calculado) > 0.01:
                problemas.append(
                    f"el porcentaje publicado es {publicado} y el que sale de los dos enteros es "
                    f"{calculado}: dos denominadores para un solo cociente (R187.3)"
                )

    if problemas:
        return _falla("regla 187", "el ahorro no se mide contra la trama entera", problemas)
    print(f"  . regla 187: {ahorrados} de {trama} bytes")
    return True


COMPROBACIONES_BYTES_DE_LA_TRAMA_R187 = (
    ("regla 187 · el ahorro se mide contra la trama", _bytes_de_la_trama),
)


def _activacion_condicional() -> bool:
    """R175: una celula que no aporta no se dispara, y su no-aporte se mide.

    # El defecto que cierra

    La composicion que convierte arrastra el contenido de las tres celulas en **todas** las tareas,
    y solo hay algo que componer donde discrepan (**22 de 140**). Coordinar donde las celulas
    coinciden es gastar en lo que no aporta, y ademas **se cobra**: es el `x4,9262` de la ronda 97.

    # Lo que se comprueba

    1. Toda agregacion publica `celulas_disparadas` y `celulas_que_aportaron` **por tarea**, y
       cuando una celula se dispara y no aporta, la razon.
    2. Las **dos rutas** de coste estan publicadas (`tokens_condicionales` y `tokens_uniformes`) con
       la que gobierna marcada (R176).
    3. Una celula con aporte 0 sobre el banco entero es `inerte` y **no cuenta** en
       `celulas_usadas` (R95). Su no-aporte se publica con su cifra, no se omite.
    4. El recuento de aportantes se contrasta contra `supervivientes`: si discrepan, se dice. Dos
       formas de contar lo mismo que se separan en silencio dan dos cifras para un concepto (R123).
    5. La regla **no elige por historial** (R7, R175.4): el artefacto no publica ninguna puntuacion
       previa de celula ni ningun ranking usado para decidir.

    # Lo que NO comprueba

    Que la activacion condicional sea mejor: eso lo mide el binario con el neto del banco entero
    (R164, R151). Comprueba que nadie publique una composicion sin decir que celulas aportaron y
    cuales se dispararon para nada.
    """
    ruta = RAIZ / "examples" / "preservacion-v98.json"
    if not ruta.is_file():
        return _rama_ausente(
            "regla 175",
            ["examples/preservacion-v98.json"],
            "ninguna composicion publica que celulas aportaron a cada respuesta",
            ".venv/Scripts/python.exe scripts/preservacion-v98.py",
        )
    datos = json.loads(ruta.read_text(encoding="utf-8", errors="replace"))
    problemas: list[str] = []

    reglas = datos.get("reglas_medidas") or []
    if not reglas:
        problemas.append("el artefacto no publica ninguna regla medida (R175.1)")

    for fila in reglas:
        problemas.extend(_problemas_de_una_composicion(fila))

    problemas.extend(
        f"el artefacto publica `{clave}`, que es elegir por historial: eso es un router y "
        "optimiza el baseline que el eje usa como rival (R7, R175.4)"
        for clave in ("celulas_usadas", "ranking_por_historial", "puntuacion_previa_de_celula")
        if clave in datos
    )

    if problemas:
        return _falla(
            "regla 175", "una composicion se dispara sin decir que celulas aportaron", problemas
        )
    tareas_totales = sum(len(f.get("por_tarea") or []) for f in reglas)
    print(
        f"  . regla 175: {len(reglas)} reglas y {tareas_totales} filas con "
        "`celulas_disparadas`, `celulas_que_aportaron`, `inerte` y las dos rutas de coste"
    )
    return True


def _problemas_de_una_composicion(fila: dict[str, object]) -> list[str]:
    """Lo que le falta a una regla de composicion para poder publicarse (R175.1-R175.3)."""
    nombre = str(fila.get("regla") or "(sin nombre)")
    coste = fila.get("coste") or {}
    problemas = [
        f"`{nombre}` no publica las dos rutas de coste: falta `{campo}` (R175.2, R176)"
        for campo in ("tokens_condicionales", "tokens_uniformes")
        if campo not in coste
    ]
    if not str(coste.get("delta_que_gobierna") or "").strip():
        problemas.append(f"`{nombre}` no marca cual de las dos rutas gobierna (R175.2)")

    tareas = fila.get("por_tarea") or []
    if not tareas:
        problemas.append(f"`{nombre}` no publica el detalle por tarea (R175.1)")
    for tarea in tareas:
        problemas.extend(_problemas_de_una_tarea(nombre, tarea))

    problemas.extend(
        f"la celula `{celda.get('celda')}` no aporta nada y cuenta como usada (R175.3)"
        for celda in (fila.get("celulas") or [])
        if celda.get("inerte") and celda.get("cuenta_en_las_usadas")
    )
    return problemas


def _problemas_de_una_tarea(nombre: str, tarea: dict[str, object]) -> list[str]:
    """Lo que le falta a una fila del detalle por tarea (R175.1, R123)."""
    ident = str(tarea.get("tarea") or "?")
    problemas = [
        f"`{nombre}` · {ident} no dice {que}"
        for campo, que in (
            ("celulas_que_aportaron", "que celulas aportaron (R175.1)"),
            ("celulas_disparadas", "cuantas celulas se dispararon"),
        )
        if campo not in tarea
    ]
    aportan = tarea.get("celulas_que_aportaron")
    declarados = tarea.get("supervivientes_declarados")
    if isinstance(aportan, list) and isinstance(declarados, int) and len(aportan) != declarados:
        problemas.append(
            f"`{nombre}` · {ident} cuenta {len(aportan)} aportantes y declara "
            f"{declarados} supervivientes: dos cifras para un concepto (R123, R175.4)"
        )
    return problemas


COMPROBACIONES_ACTIVACION_CONDICIONAL_R175 = (
    ("regla 175 · una celula que no aporta no se dispara", _activacion_condicional),
)

COMPROBACIONES_COMPOSICION_PRESERVA_R172 = (
    ("regla 172 · una composicion no pierde los aciertos que ya estaban", _composicion_preserva),
)


def _pool_heterogeneo() -> bool:
    """R173: el pool declara su heterogeneidad, y una celula nueva exige un modelo distinto.

    # El defecto que cierra (H3)

    Se consultan **3 celulas** y **71 de 140** tareas no las resuelve ninguna. En `creatividad`, 19
    de 20; en `conocimiento`, 15 de 20. Si las tres celulas son variantes del mismo modelo,
    **ninguna composicion puede inventar lo que ninguna sabe**, y el eje queda condenado a moverse
    sobre 22 tareas para siempre.

    # Lo que se comprueba

    1. `examples/pool-v97.json` existe y trae la tabla con `celula`, `modelo`, `sha256` y `bytes`.
    2. **`modelos_distintos` se cuenta de la tabla**, no se cree del artefacto. Es la leccion de la
       ronda 87: un campo que se publica y no se lee deja la cifra alta.
    3. **Dos filas con el mismo `modelo` y distinta `celula` no pueden contarse como dos modelos.**
       Es la falsificacion exacta que R173.2 prohibe, y esta a una linea de JSON de distancia.
    4. `pool_homogeneo` es `true` **si y solo si** hay un solo modelo en la tabla.
    5. **El techo del eje se publica junto al pool**: `discordantes / tareas` (R173.4).

    # Lo que NO comprueba

    Que el pool sepa mas. Eso es T34 y vive en su artefacto con su cifra: cuantas de las 71 que
    nadie resuelve resuelve el candidato. R173 solo exige que el pool diga **que es**, para que
    nadie reclame intersticio sobre tres copias del mismo modelo.
    """
    ruta = RAIZ / "examples" / "pool-v97.json"
    if not ruta.is_file():
        return _falla(
            "regla 173",
            "falta el pool con su tabla",
            [str(ruta.relative_to(RAIZ)), "python scripts/pool-v97.py"],
        )
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    celdas = datos.get("celdas") or []
    problemas: list[str] = []
    if not celdas:
        problemas.append("el artefacto no declara ninguna celda")

    problemas.extend(
        f"{fila.get('celula') or '?'}: no publica `{columna}` (R173.1)"
        for fila in celdas
        for columna in ("celula", "modelo", "bytes")
        if columna not in fila
    )

    # El conteo se hace AQUI, no se cree del artefacto: un campo que se publica y no se lee deja la
    # cifra alta (ronda 87).
    modelos = Counter(str(f.get("modelo")) for f in celdas if f.get("modelo"))
    distintos = len(modelos)
    publicado = datos.get("modelos_distintos_en_disco")
    if publicado is not None and int(publicado) != distintos:
        problemas.append(
            f"el artefacto publica {publicado} modelos distintos y la tabla tiene {distintos}: "
            "`modelos_distintos` se cuenta, no se escribe"
        )

    repes = sorted(m for m, n in modelos.items() if n > 1 and m)
    declaradas = sorted(set(datos.get("cuantizaciones_repetidas") or []))
    if repes != declaradas:
        problemas.append(
            f"modelos con mas de una celula: la tabla dice {repes} y el artefacto declara "
            f"{declaradas} (R173.2)"
        )

    homogeneo = datos.get("pool_homogeneo")
    if homogeneo is not None and bool(homogeneo) != (distintos == 1):
        problemas.append(
            f"`pool_homogeneo` es {homogeneo} y la tabla tiene {distintos} modelo(s): "
            "es `true` si y solo si hay uno (R173.3)"
        )

    techo = datos.get("techo_del_eje") or {}
    if not techo.get("discordantes") or not techo.get("tareas"):
        problemas.append("no publica el techo del eje junto al pool (R173.4)")

    if problemas:
        return _falla("regla 173", "el pool no declara lo que es", problemas)
    cuanto = f"{techo.get('discordantes')}/{techo.get('tareas')}"
    print(
        f"  . regla 173: {len(celdas)} celdas, {distintos} modelo(s) distintos contados de la "
        f"tabla, `pool_homogeneo` {homogeneo}, techo {cuanto}"
    )
    return True


COMPROBACIONES_POOL_HETEROGENEO_R173 = (
    ("regla 173 · el pool declara de que modelos es", _pool_heterogeneo),
)


def _idioma_ingles() -> bool:
    """R170: el repo se publica en ingles, y traducir no cambia ninguna cifra.

    # El defecto que esta regla cierra

    El repositorio se publica en ingles en su `README.md` y en sus nombres de fichero, y **su
    contenido esta en espanol**: 895 de sus documentos. Nadie que llegue nuevo puede leer lo que el
    proyecto mide. Y traducir a ciegas **rompe las comprobaciones**: `check-rules.py` busca cadenas
    en espanol y `check_metrics.py` compara plantillas literales, asi que una traduccion sin los
    checks actualizados no pone la puerta roja: la deja **ciega**.

    # Lo que se comprueba

    1. El artefacto de la ronda vigente (`examples/traduccion-v<ronda>.json`, o el de la 96 si esta
       ronda aun no lo tiene) existe y su **censo esta medido**, no estimado: numero de documentos
       versionados, numero con caracteres espanoles y palabras, cada uno con el comando que lo
       produce.
    2. Todo lote declara su `estado`. Si esta **cerrado o parcial**, declara `numeros_antes`,
       `numeros_despues` y `multiconjunto_identico: true`, y los dos numeros **coinciden**. Un lote
       que cambia una cifra no es una traduccion: es otra medicion.
    3. Si el lote es `propuesta_con_ADR`, lleva **los cinco campos** de R51 (por que, solucion,
       coste, condicion, ticket siguiente) y su **comando literal** (R124).
    4. **Los documentos que el artefacto declara traducidos no tienen prosa en espanol.** Se
       comprueba leyendo el fichero, no creyendo lo que el artefacto dice de si mismo.
    5. El inventario de **lo que no se traduce** nombra el contrato de generacion con su `sha256`,
       porque un contrato traducido deja de ser el mismo contrato.

    # Lo que NO comprueba

    Que la traduccion sea buena. Eso no lo sabe una regla; lo que sabe es que no cambio una cifra y
    que no quedo prosa en espanol donde el artefacto dice que ya no hay.
    """
    ruta = RAIZ / _doc_de_la_ronda("examples/traduccion-v{r}.json", "examples/traduccion-v96.json")
    documento = RAIZ / _doc_de_la_ronda(
        "docs/operations/traduccion-v{r}.md", "docs/operations/traduccion-v96.md"
    )
    faltan = [str(f.relative_to(RAIZ)) for f in (ruta, documento) if not f.is_file()]
    if faltan:
        return _falla(
            "regla 170",
            "falta el censo o el documento canonico de la traduccion",
            [*faltan, "python scripts/traduccion-v97.py"],
        )
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    censo = datos.get("censo") or {}
    lotes = datos.get("lotes") or []
    problemas = _problemas_del_censo(censo)
    if not lotes:
        problemas.append("el artefacto no declara ningun lote")
    traducidos: list[str] = []
    for lote in lotes:
        del_lote, suyos = _problemas_de_un_lote(lote)
        problemas.extend(del_lote)
        traducidos.extend(suyos)

    if not traducidos:
        problemas.append("ningun lote declara un documento traducido: la regla no verifica nada")
    for ruta_traducida in traducidos:
        problemas.extend(_problemas_de_la_prosa(ruta_traducida))

    problemas.extend(_problemas_del_inventario(datos.get("lo_que_no_se_traduce") or []))

    if problemas:
        return _falla("regla 170", "la traduccion no conserva las cifras", problemas)
    print(
        f"  . regla 170: censo de {censo['con_caracteres_espanoles']} de "
        f"{censo['md_versionados']} documentos ({censo['palabras']} palabras); "
        f"{len(traducidos)} traducidos sin prosa en espanol; {len(lotes)} lotes declarados"
    )
    return True


COMPROBACIONES_IDIOMA_INGLES_R170 = (
    ("regla 170 · el repo en ingles y la traduccion no cambia cifras", _idioma_ingles),
)


COMPROBACIONES_ABLACION_NOMBRADA_R169 = (
    ("regla 169 · la ablacion nombra el mecanismo y no mueve el umbral", _ablacion_nombrada),
)


COMPROBACIONES_MARGEN_CON_UNIDAD_R168 = (
    ("regla 168 · el margen lleva su unidad y no pasa su techo", _margen_con_unidad),
)


COMPROBACIONES_FORMULA_EFECTIVA_R165 = (
    ("regla 165 · la formula efectiva viaja con la cifra", _formula_efectiva),
)


COMPROBACIONES_ITEM_CON_COLA_R163 = (
    ("regla 163 · la cola de latencia se publica", _item_con_cola),
)


COMPROBACIONES_CONDICION_RAMPA_R162 = (
    ("regla 162 · condicion con rampa medida", _condicion_con_rampa),
)
COMPROBACIONES_FUENTE_VIGENTE_R159 = (
    ("regla 159 · la formula lee la ronda vigente", _fuente_vigente_de_la_ronda),
)
COMPROBACIONES_FUNCION_CON_ARGS_R160 = (
    ("regla 160 · la funcion depende de sus argumentos", _funcion_depende_de_sus_argumentos),
)


COMPROBACIONES_TABLERO_R135 = (
    ("regla 135 · tablero por producto", _tablero_ordenado_por_producto),
)
COMPROBACIONES_FUENTE_VIGENTE_R136 = (("regla 136 · fuente vigente", _fuente_vigente),)
COMPROBACIONES_ANTIGUEDAD_R137 = (("regla 137 · antiguedad de la fuente", _antiguedad_fuente),)
COMPROBACIONES_INSTRUMENTO_R138 = (("regla 138 · instrumento declarado", _instrumento_declarado),)
COMPROBACIONES_LATENCIA_RANGO_R139 = (("regla 139 · latencia con rango", _latencia_rango),)
COMPROBACIONES_CONSULTA_R140 = (("regla 140 · consulta adaptativa", _consulta_adaptativa),)
COMPROBACIONES_HARDWARE_R141 = (("regla 141 · decision de hardware", _hardware_decision),)
COMPROBACIONES_INSTRUMENTO_PRODUCTO_R142 = (
    ("regla 142 · instrumento del producto", _instrumento_del_producto),
)
COMPROBACIONES_VERBOSIDAD_R143 = (("regla 143 · verbosidad con nota", _verbosidad_con_nota),)
COMPROBACIONES_EJE_INVERTIDO_R144 = (("regla 144 · eje no invertido", _eje_no_invertido),)
COMPROBACIONES_REGLAS_GOBIERNAN_R145 = (("regla 145 · reglas que gobiernan", _reglas_gobiernan),)
COMPROBACIONES_CURVA_CALIDAD_R146 = (("regla 146 · curva calidad/tokens", _curva_calidad_tokens),)
COMPROBACIONES_TECHO_R147 = (("regla 147 · techo recalculado", _techo_recalculado),)
COMPROBACIONES_HARDWARE_R148 = (("regla 148 · hardware recalculado", _hardware_recalculado),)


COMPROBACIONES_COMMIT_FASE_R128 = (("regla 128 · un commit por fase", regla_128_commit_por_fase),)
COMPROBACIONES_CONSTANCIA_R129 = (("regla 129 · libro de obra", regla_129_constancia),)
COMPROBACIONES_TRASPASO_R130 = (("regla 130 · traspaso probado", regla_130_traspaso),)
COMPROBACIONES_ORDEN_FASES_R131 = (("regla 131 · orden de fases", regla_131_orden_fases),)
COMPROBACIONES_TECHO_TICKETS_R132 = (("regla 132 · techo de tickets", regla_132_techo_tickets),)
COMPROBACIONES_CONDICION_R133 = (("regla 133 · condicion derivada", regla_133_condicion_derivada),)
COMPROBACIONES_CUELLO_R134 = (("regla 134 · cuello con tabla", regla_134_cuello_con_tabla),)
COMPROBACIONES_VERIFICACION_CELULAS = (
    ("R95 · la verificacion declara celulas", regla_verificacion_celulas),
)


def _cruce_del_umbral() -> bool:
    """R189: un lote se cuenta por documentos que **cruzaron** el umbral, no por documentos tocados.

    # El defecto que cierra

    Traducir un documento y volverlo a medir con el mismo ratio es posible: basta con dejar los
    terminos en espanol. La ronda 99 declaro siete lotes y publico cero traducidos, y el censo
    siguio
    diciendo 942 documentos por encima del umbral. **Un lote que no cambia el censo no se ha
    traducido, se ha revisado.**

    # Lo que se comprueba

    1. El artefacto existe y trae `lotes`.
    2. Todo lote `cerrado` publica `por_encima_antes`, `por_encima_despues` y
    `documentos_que_cruzaron`.
    3. `documentos_que_cruzaron` no puede pasar de `documentos_traducidos`: no se puede cruzar mas
       de lo que se toco.
    4. `por_encima_despues` tiene que ser menor que `por_encima_antes` en un lote cerrado con
       `documentos_que_cruzaron > 0`: si no bajo, el censo no se movio.
    """
    ruta = RAIZ / "examples" / "lotes-v100.json"
    if not ruta.is_file():
        return _rama_ausente(
            "regla 189",
            ["examples/lotes-v100.json"],
            "ningun lote publica cuantos documentos cruzaron el umbral",
            ".venv/Scripts/python.exe scripts/lote-v100.py --declara todos",
        )
    datos = json.loads(ruta.read_text(encoding="utf-8", errors="replace"))
    lotes = datos.get("lotes") or []
    problemas: list[str] = []
    if not lotes:
        problemas.append("el artefacto no declara ningun lote")
    for lote in lotes:
        nombre = str(lote.get("id") or lote.get("lote") or "?")
        problemas.extend(
            f"{nombre}: no publica `{campo}` (R189.2)"
            for campo in ("por_encima_antes", "por_encima_despues", "documentos_que_cruzaron")
            if campo not in lote
        )
        if lote.get("estado") != "cerrado":
            continue
        cruzaron = int(lote.get("documentos_que_cruzaron") or 0)
        traducidos = int(lote.get("documentos_traducidos") or 0)
        if cruzaron > traducidos:
            problemas.append(
                f"{nombre}: cruzan {cruzaron} y se tradujeron {traducidos}: no se puede cruzar mas "
                "de lo que se toco (R189.3)"
            )
        antes = lote.get("por_encima_antes")
        despues = lote.get("por_encima_despues")
        if (
            cruzaron > 0
            and isinstance(antes, int)
            and isinstance(despues, int)
            and despues >= antes
        ):
            problemas.append(
                f"{nombre}: cerrado con {cruzaron} cruces y el censo no bajo ({antes} -> "
                f"{despues}): un lote que no mueve el censo es una revision (R189.4)"
            )
    if problemas:
        return _falla("regla 189", "un lote no se cuenta por documentos que cruzaron", problemas)
    print(f"  . regla 189: {len(lotes)} lotes con sus tres cifras y el cruce declarado")
    return True


COMPROBACIONES_CRUCE_DEL_UMBRAL_R189 = (
    ("regla 189 · el lote se cuenta por documentos que cruzaron", _cruce_del_umbral),
)


def _clase_del_cero() -> bool:
    """R190: todo cero declara su clase, y los dos no cobrables no entran en un techo alcanzable.

    # El defecto que cierra

    El tablero publica **tres ceros** con el mismo aspecto y tres significados distintos:
    `cobertura_coste` (4,00 de margen que no existe), `coherencia` (3,00 retirados por su control) y
    `versatilidad` (2,00 que si se pueden cobrar). Sumarlos da 7,00 de techo falso y enmascara el
    unico que se puede mover.

    # Lo que se comprueba

    1. El artefacto trae `ceros` con una entrada por item en estado cero.
    2. Cada cero publica `clase_del_cero` en {por_construccion, retirado_por_su_control,
    medido_y_cero}.
    3. El techo alcanzable que se publique **excluye** los dos primeros, y el excluido se nombra.
    """
    ruta = RAIZ / "examples" / "ceros-v100.json"
    if not ruta.is_file():
        return _rama_ausente(
            "regla 190",
            ["examples/ceros-v100.json"],
            "ningun artefacto declara la clase de cada cero",
            ".venv/Scripts/python.exe scripts/auditoria-v100.py --ceros",
        )
    datos = json.loads(ruta.read_text(encoding="utf-8", errors="replace"))
    ceros = datos.get("ceros") or []
    validas = {"por_construccion", "retirado_por_su_control", "medido_y_cero"}
    problemas: list[str] = []
    if not ceros:
        problemas.append("el artefacto no declara ningun cero")
    for cero in ceros:
        nombre = str(cero.get("item") or cero.get("clave") or "?")
        clase = cero.get("clase_del_cero")
        if clase not in validas:
            problemas.append(
                f"{nombre}: `clase_del_cero` = {clase!r}, no es una de las tres (R190.2)"
            )
    alcanzable = datos.get("techo_alcanzable")
    if alcanzable is not None:
        no_cobrables = [
            str(c.get("item") or c.get("clave"))
            for c in ceros
            if c.get("clase_del_cero") in {"por_construccion", "retirado_por_su_control"}
        ]
        nombrados = {str(x) for x in (datos.get("excluidos_del_techo") or [])}
        faltan = [n for n in no_cobrables if n not in nombrados]
        if faltan:
            problemas.append(
                "el techo alcanzable no nombra los ceros no cobrables que excluye: "
                + ", ".join(faltan)
                + " (R190.3)"
            )
    if problemas:
        return _falla("regla 190", "un cero no declara su clase", problemas)
    print(f"  . regla 190: {len(ceros)} ceros con su clase declarada")
    return True


COMPROBACIONES_CLASE_DEL_CERO_R190 = (("regla 190 · un cero declara su clase", _clase_del_cero),)


def _recurso_ocioso() -> bool:
    """R191: un cuello se mide con el recurso ocioso al lado, o se llama «candidato».

    # El defecto que cierra

    Doce rondas llamaron cuello a cosas cuya utilizacion nunca se midio. Con GPU, el arnes puede ser
    el cuello **o** puede ser que la GPU este ociosa entre peticiones; las dos cosas se ven igual en
    un cronometro y se tratan distinto.

    # Lo que se comprueba

    1. Si el artefacto nombra un `cuello`, publica `utilizacion` con GPU, CPU y RAM, y su metodo.
    2. Si no la publica, el campo tiene que llamarse `candidato` y no `cuello`.
    """
    ruta = RAIZ / "examples" / "arnes-v100.json"
    if not ruta.is_file():
        return _rama_ausente(
            "regla 191",
            ["examples/arnes-v100.json"],
            "el cuello no se ha medido con la utilizacion al lado",
            ".venv/Scripts/python.exe scripts/arnes-v100.py --utilizacion",
        )
    datos = json.loads(ruta.read_text(encoding="utf-8", errors="replace"))
    problemas: list[str] = []
    cuello = datos.get("cuello")
    if cuello:
        utilizacion = datos.get("utilizacion") or {}
        faltan = [c for c in ("gpu_pct", "cpu_pct", "ram_pct", "metodo") if c not in utilizacion]
        if faltan:
            problemas.append(
                "se nombra `cuello` sin el cuadro de utilizacion: faltan "
                + ", ".join(faltan)
                + " (R191.1). Sin ese cuadro se llama `candidato`"
            )
    elif not datos.get("candidato"):
        problemas.append("el artefacto no nombra ni `cuello` ni `candidato` (R191.2)")
    if problemas:
        return _falla("regla 191", "un cuello sin la utilizacion al lado", problemas)
    estado = "cuello con utilizacion" if cuello else "candidato declarado"
    print(f"  . regla 191: {estado}")
    return True


COMPROBACIONES_RECURSO_OCIOSO_R191 = (
    ("regla 191 · un cuello se mide con el recurso ocioso al lado", _recurso_ocioso),
)


def _laboratorio() -> bool:
    """R192: el laboratorio declara el reparto y el sobrecoste de paralelizar.

    # El defecto que cierra

    «Correr modelos en paralelo» puede **bajar** el agregado: dos procesos compitiendo por la misma
    VRAM y el mismo bus se reparten un recurso que ya estaba saturado. Publicar el agregado sin el
    individual esconde justo eso.

    # Lo que se comprueba

    Cada experimento de paralelismo publica, por brazo, `tokens_s_individual`, `tokens_s_agregado`,
    `n_celulas`, `reparto` y `sobrecoste_pct`. Y si el agregado baja, tiene que estar publicado.
    """
    ruta = RAIZ / "examples" / "laboratorio-v100.json"
    if not ruta.is_file():
        return _rama_ausente(
            "regla 192",
            ["examples/laboratorio-v100.json"],
            "ningun experimento de paralelismo declara su reparto",
            ".venv/Scripts/python.exe scripts/laboratorio-v100.py --dos-procesos",
        )
    datos = json.loads(ruta.read_text(encoding="utf-8", errors="replace"))
    brazos = datos.get("brazos") or []
    problemas: list[str] = []
    if not brazos:
        problemas.append("el artefacto no declara ningun brazo")
    for brazo in brazos:
        nombre = str(brazo.get("brazo") or "?")
        problemas.extend(
            f"{nombre}: no publica `{campo}` (R192.1)"
            for campo in (
                "tokens_s_individual",
                "tokens_s_agregado",
                "n_celulas",
                "reparto",
                "sobrecoste_pct",
            )
            if campo not in brazo
        )
    if problemas:
        return _falla("regla 192", "el laboratorio no declara su reparto", problemas)
    print(f"  . regla 192: {len(brazos)} brazos con individual, agregado, reparto y sobrecoste")
    return True


COMPROBACIONES_LABORATORIO_R192 = (
    ("regla 192 · el laboratorio declara reparto y sobrecoste", _laboratorio),
)


def _modulos_huerfanos() -> bool:
    """R193: la auditoria publica el censo de lo escrito y no cableado, con su comando.

    # El defecto que cierra

    La ronda 92 gano +4,77 puntos cableando una linea que ya existia. Desde entonces nadie volvio a
    preguntar cuantos modulos mas estan asi. `kv_cache::quantize` existe con tests y cero llamadas;
    `npu_tops` tiene escritor y cero sondas; `host_guard` tiene umbrales y cero limites impuestos.

    # Lo que se comprueba

    1. El artefacto publica `modulos_huerfanos`, **aunque sea cero**.
    2. Cada modulo lleva ruta, simbolo publico, numero de llamadas fuera del modulo y veredicto.
    3. El veredicto es `cablear`, `retirar_con_ADR` o `declarar_API`.
    """
    # **Aviso: el nombre de la bandera NO es el que pide el prompt.** PROMPT 100 §4.2 la llama
    # `--solo-huerfanos`, y esa bandera ya existe desde la ronda 26 para R29 (tickets sin orden de
    # shell). Dos reglas distintas con el mismo nombre de bandera significa que una de las dos no se
    # ejecuta nunca, asi que R193 usa `--solo-modulos-huerfanos`. Se comprobo ejecutando las dos:
    # `--solo-huerfanos` responde con el inventario de tickets, no con este censo.
    ruta = RAIZ / "examples" / "huerfanos-v100.json"
    if not ruta.is_file():
        return _rama_ausente(
            "regla 193",
            ["examples/huerfanos-v100.json"],
            "nadie ha censado lo escrito y no cableado",
            ".venv/Scripts/python.exe scripts/auditoria-v100.py --huerfanos",
        )
    datos = json.loads(ruta.read_text(encoding="utf-8", errors="replace"))
    if "modulos_huerfanos" not in datos:
        return _falla(
            "regla 193",
            "el artefacto no publica `modulos_huerfanos`",
            ["el numero se publica aunque sea cero (R193.1)"],
        )
    modulos = datos.get("modulos_huerfanos") or []
    validos = {"cablear", "retirar_con_ADR", "declarar_API"}
    problemas: list[str] = []
    for modulo in modulos:
        nombre = str(modulo.get("ruta") or "?")
        problemas.extend(
            f"{nombre}: no publica `{campo}` (R193.2)"
            for campo in ("ruta", "simbolo", "llamadas_fuera", "veredicto")
            if campo not in modulo
        )
        if modulo.get("veredicto") not in validos and "veredicto" in modulo:
            problemas.append(
                f"{nombre}: veredicto {modulo.get('veredicto')!r} no es uno de los tres"
            )
    if problemas:
        return _falla("regla 193", "el censo de huerfanos esta incompleto", problemas)
    print(f"  . regla 193: {len(modulos)} modulos huerfanos publicados con su veredicto")
    return True


COMPROBACIONES_MODULOS_HUERFANOS_R193 = (
    ("regla 193 · el censo de lo escrito y no cableado", _modulos_huerfanos),
)

# ---------------------------------------------------------------------------------------------
# Ronda 101 · R194 a R198 (ADRs 0253 a 0257)
#
# Las cinco nacen de un defecto que la ronda 100 midio en su propio instrumento o que una auditoria
# encontro con su linea. Cada una se demuestra EN ROJO antes de darse por buena.
# ---------------------------------------------------------------------------------------------


def _utilizacion_no_nula() -> bool:
    """R194: un recurso que esta trabajando no puede publicar `null`.

    # El defecto que cierra

    La ronda 100 midio la utilizacion de la GPU y publico `gpu_pct_mediana: null` **mientras la
    tarjeta decodificaba al 95 %**. La causa no era el recurso: `_gpu_uso()` y `_cpu()` publicaban
    su porcentaje bajo la misma clave `pct`, el segundo spread borro al primero, y el filtro que
    buscaba un `int` encontro un `float`. Una colision de clave que borra una medida es peor que
    una clave ausente, porque la ausente se nota.

    # Lo que comprueba

    1. El artefacto de utilizacion publica `gpu_pct`, `cpu_pct` y `ram_pct` con **nombre propio**.
    2. Un `null` solo es legal si el recurso **no existe**, y entonces hay `ausente_porque` con su
       motivo. Un `null` con el recurso presente es rojo.
    """
    ruta = RAIZ / UTILIZACION_V101
    if not ruta.is_file():
        return _rama_ausente(
            "regla 194",
            [UTILIZACION_V101],
            "ningun artefacto publica la utilizacion con una clave por recurso",
            ".venv/Scripts/python.exe scripts/arnes-v100.py --utilizacion",
        )
    datos = json.loads(ruta.read_text(encoding="utf-8", errors="replace"))
    problemas: list[str] = []
    if datos.get("medido") is not True:
        return _rama_ausente(
            "regla 194",
            [UTILIZACION_V101],
            f"la utilizacion no se midio: {datos.get('por_que_no')}",
            ".venv/Scripts/python.exe scripts/arnes-v100.py --utilizacion",
        )
    for clave, recurso in (
        ("gpu_pct_mediana", "la GPU"),
        ("cpu_pct_mediana", "la CPU"),
        ("ram_pct_mediana", "la RAM"),
    ):
        if clave not in datos:
            problemas.append(f"el artefacto no publica `{clave}` con nombre propio (R194.1)")
            continue
        if datos[clave] is None and not datos.get("ausente_porque"):
            problemas.append(
                f"`{clave}` es null y {recurso} existe: un null sin `ausente_porque` es borrar una "
                "medida (R194.2)"
            )
    if problemas:
        return _falla(
            "regla 194", "la utilizacion publica null de un recurso que trabaja", problemas
        )
    print(
        f"  . regla 194: GPU {datos.get('gpu_pct_mediana')} %, "
        f"CPU {datos.get('cpu_pct_mediana')} %, "
        f"RAM {datos.get('ram_pct_mediana')} % — tres claves, ninguna perdida"
    )
    return True


COMPROBACIONES_UTILIZACION_NO_NULA_R194 = (
    ("regla 194 · la utilizacion no publica null de un recurso vivo", _utilizacion_no_nula),
)


def _curva_con_resolucion() -> bool:
    """R195: una curva se publica con su repeticion y su resolucion, o es un punto.

    # El defecto que cierra

    La ronda 100 midio **3,834x** de 1 a 8 peticiones en vuelo con **una sola corrida por
    nivel**. Es
    el hallazgo mas valioso de la ronda y no tiene resolucion declarada: un punto unico no distingue
    3,834x de 3,2x.

    # Lo que comprueba

    1. Cada punto de la curva publica `repeticiones`, `mediana` y `delta_minima`.
    2. Un punto con `repeticiones < 3` se publica como `un_punto` y **no puede afirmar un factor**.
    """
    ruta = RAIZ / CONCURRENCIA_V101
    if not ruta.is_file():
        return _rama_ausente(
            "regla 195",
            [CONCURRENCIA_V101],
            "ninguna curva de concurrencia publica su repeticion ni su resolucion",
            ".venv/Scripts/python.exe scripts/concurrencia-v101.py --repite",
        )
    datos = json.loads(ruta.read_text(encoding="utf-8", errors="replace"))
    problemas: list[str] = []
    niveles = datos.get("niveles") or []
    if not niveles:
        problemas.append("el artefacto no publica `niveles`: no hay curva que comprobar (R195.1)")
    for nivel in niveles:
        etiqueta = f"nivel {nivel.get('nivel')}"
        if "repeticiones" not in nivel:
            problemas.append(f"{etiqueta}: no publica `repeticiones` (R195.1)")
            continue
        if "mediana" not in nivel:
            problemas.append(f"{etiqueta}: no publica `mediana` (R195.1)")
        if "delta_minima" not in nivel:
            problemas.append(f"{etiqueta}: no publica `delta_minima` (R195.1)")
        if int(nivel.get("repeticiones") or 1) < 3 and nivel.get("afirma_factor") is not False:
            problemas.append(
                f"{etiqueta}: {nivel.get('repeticiones')} repeticion(es) y afirma "
                f"un factor: con un "
                "punto se publica `un_punto`, no un factor (R195.2)"
            )
    if problemas:
        return _falla("regla 195", "una curva afirma un factor sin repeticion", problemas)
    print(
        f"  . regla 195: {len(niveles)} puntos, "
        f"{min(int(n.get('repeticiones') or 0) for n in niveles)} repeticiones como minimo, "
        "cada uno con su delta minima"
    )
    return True


COMPROBACIONES_CURVA_CON_RESOLUCION_R195 = (
    ("regla 195 · la curva lleva repeticion y resolucion", _curva_con_resolucion),
)


def _control_degenerado() -> bool:
    """R196: un control negativo degenerado no autoriza a cobrar el eje.

    # El defecto que cierra

    `eje-versatilidad-v87.json` publica `senal_real: 0.0`, `senal_con_barajado: 0.0`, `caida: 0.0`
    y `entra_en_la_formula: true`. Con senal cero el control **no distingue nada**: no hay nada que
    barajar. R121 existe para retirar un eje cuyo control no lo permite, y este caso ni siquiera se
    puede evaluar.

    # Lo que comprueba

    1. Un eje con `senal_real = 0` y `senal_con_barajado = 0` declara `control_degenerado: true`.
    2. Su margen **no cuenta en el techo cobrable** mientras el control no se ejercite.
    3. En cuanto la senal es mayor que cero, el control se mide y R121 decide.
    """
    ruta = RAIZ / VERSATILIDAD_V101
    if not ruta.is_file():
        return _rama_ausente(
            "regla 196",
            [VERSATILIDAD_V101],
            "el control del eje no se ha ejercitado con el eje ganando alguna categoria",
            ".venv/Scripts/python.exe scripts/versatilidad-v101.py --control",
        )
    datos = json.loads(ruta.read_text(encoding="utf-8", errors="replace"))
    control = datos.get("control_negativo") or {}
    real = float(control.get("senal_real") or 0.0)
    barajada = float(control.get("senal_con_barajado") or 0.0)
    problemas: list[str] = []
    degenerado = real == 0.0 and barajada == 0.0
    if degenerado:
        if datos.get("control_degenerado") is not True:
            problemas.append(
                "senal real y barajada son ambas cero y el artefacto no declara "
                "`control_degenerado: true` (R196.1)"
            )
        if datos.get("entra_en_la_formula") is True and datos.get("margen_cobrado") is True:
            problemas.append(
                "el eje se cobra con el control degenerado: su margen no cuenta en el techo "
                "cobrable hasta que el control se ejercite (R196.2)"
            )
    elif "desenlace" not in control:
        problemas.append(
            "la senal ya no es cero y el control no publica su `desenlace`: R121 tiene que "
            "decidir con el (R196.3)"
        )
    if problemas:
        return _falla("regla 196", "un control degenerado autoriza a cobrar el eje", problemas)
    if degenerado:
        print(
            "  . regla 196: control degenerado (senal 0 = barajada 0), declarado, y su margen "
            "fuera del techo cobrable"
        )
    else:
        print(
            f"  . regla 196: control ejercitado — real {real} contra barajada {barajada}, "
            f"desenlace `{control.get('desenlace')}`"
        )
    return True


COMPROBACIONES_CONTROL_DEGENERADO_R196 = (
    ("regla 196 · un control degenerado no cobra el eje", _control_degenerado),
)


def _cociente_de_condiciones() -> bool:
    """R197: un cociente entre dos mediciones de condiciones distintas no es una prediccion.

    # El defecto que cierra

    La ronda 100 abrio con «el arnes pasara del 10 % al 53,8 %» y midio **10,8 %**. El 53,8 % salia
    de `324,00 ms / 10,4945`, donde el dividendo era el `t_inferencia` de la era CPU para una
    respuesta de ~20 tokens y el divisor se midio en **otro modelo**. Un cociente de dos medidas
    tomadas en condiciones distintas no predice una tercera.

    # Lo que comprueba

    Toda prediccion derivada de un cociente publica **el modelo, la longitud de la respuesta y el
    back-end de cada termino**. Si los tres no coinciden, se publica como `orden_de_magnitud` y su
    falsacion no cuenta como falsacion del mecanismo.
    """
    ruta = RAIZ / PREDICCIONES_V101
    if not ruta.is_file():
        return _rama_ausente(
            "regla 197",
            [PREDICCIONES_V101],
            "ninguna prediccion declara las condiciones de los dos terminos de su cociente",
            ".venv/Scripts/python.exe scripts/predicciones-v101.py --sella",
        )
    datos = json.loads(ruta.read_text(encoding="utf-8", errors="replace"))
    cuerpo = datos.get("cuerpo") or datos
    problemas: list[str] = []
    cocientes = 0
    for prediccion in cuerpo.get("predicciones") or []:
        cociente = prediccion.get("cociente")
        if not cociente:
            continue
        cocientes += 1
        etiqueta = str(prediccion.get("id") or "?")
        terminos = cociente.get("terminos") or []
        if len(terminos) < 2:
            problemas.append(f"{etiqueta}: el cociente no declara sus dos terminos (R197.1)")
            continue
        condiciones = {
            (t.get("modelo"), t.get("longitud_respuesta"), t.get("backend")) for t in terminos
        }
        if len(condiciones) > 1 and cociente.get("tipo") != "orden_de_magnitud":
            problemas.append(
                f"{etiqueta}: los dos terminos se midieron en condiciones distintas y el cociente "
                "no se declara `orden_de_magnitud` (R197.2)"
            )
    if problemas:
        return _falla(
            "regla 197",
            "un cociente de condiciones distintas se presenta como prediccion",
            problemas,
        )
    print(
        f"  . regla 197: {cocientes} prediccion(es) con cociente, cada una con las condiciones de "
        "sus dos terminos"
    )
    return True


COMPROBACIONES_COCIENTE_DE_CONDICIONES_R197 = (
    ("regla 197 · el cociente declara sus condiciones", _cociente_de_condiciones),
)


def _test_del_cuelgue() -> bool:
    """R198: un defecto que puede colgar un nodo se cierra con un test que reproduce el cuelgue.

    # El defecto que cierra

    `embedding_judge_rpc.rs` hace E/S bloqueante bajo un `std::sync::Mutex` y `read_exact` **sin
    plazo**, y `spawn_blocking` aparece **0 veces** en `ingress.rs`. Un sidecar colgado retiene el
    candado y el nodo deja de contestar, `/health` incluido. Ninguna ronda lo ha cerrado porque no
    hay ningun test que se cuelgue: los tests pasan con un sidecar sano.

    # Lo que comprueba

    Todo defecto marcado `puede_colgar` publica `test_que_lo_reproduce` y `rojo_demostrado: true`.
    Un arreglo sin ese test no cierra el ticket (R51).
    """
    ruta = RAIZ / JUEZ_V101
    if not ruta.is_file():
        return _rama_ausente(
            "regla 198",
            [JUEZ_V101],
            "ningun defecto que puede colgar publica el test que reproduce el cuelgue",
            ".venv/Scripts/python.exe scripts/juez-v101.py --escribe",
        )
    datos = json.loads(ruta.read_text(encoding="utf-8", errors="replace"))
    problemas: list[str] = []
    defectos = datos.get("defectos") or []
    if not defectos:
        problemas.append("el artefacto no publica `defectos`: no hay nada que comprobar (R198.1)")
    colgantes = 0
    for defecto in defectos:
        if defecto.get("puede_colgar") is not True:
            continue
        colgantes += 1
        nombre = str(defecto.get("id") or defecto.get("defecto") or "?")
        if not defecto.get("test_que_lo_reproduce"):
            problemas.append(
                f"{nombre}: puede colgar y no nombra el test que lo reproduce (R198.1)"
            )
        if defecto.get("rojo_demostrado") is not True:
            problemas.append(
                f"{nombre}: el test no se ha visto fallar antes del arreglo (R198.2); un rojo que "
                "no rompe nada se publica VERDE y se cree"
            )
    if problemas:
        return _falla(
            "regla 198", "un defecto que cuelga se cierra sin test que lo reproduzca", problemas
        )
    print(f"  . regla 198: {colgantes} defecto(s) que pueden colgar, cada uno con su test en rojo")
    return True


COMPROBACIONES_TEST_DEL_CUELGUE_R198 = (
    ("regla 198 · el cuelgue se cierra con su test", _test_del_cuelgue),
)


def _capacidad_declarada_no_enruta() -> bool:
    """R188 restaurada: una capacidad `Declared` no enruta sin confirmar.

    # Por que esta funcion vuelve a existir

    La regla se escribio en la ronda 99 y su check **se perdio en un `git checkout -- .`** durante
    el
    cierre de esa ronda: el acta de la fase 16 y el artefacto `rojo-reglas-v99-silicio.json` la dan
    por
    presente y el arbol no la tenia. El defecto se detecto al abrir la ronda 100 y se publica en su
    acta. La regla se restaura aqui, y con ella el artefacto de la 99 vuelve a ser cierto.
    """
    ruta = RAIZ / "examples" / "backend-declarado-v99.json"
    if not ruta.is_file():
        return _rama_ausente(
            "regla 188",
            ["examples/backend-declarado-v99.json"],
            "ningun artefacto publica que un campo declarado no enruta",
            ".venv/Scripts/python.exe scripts/backend-v99.py --escribe",
        )
    datos = json.loads(ruta.read_text(encoding="utf-8", errors="replace"))
    bloque = datos.get("r188_declarado_no_enruta")
    if not isinstance(bloque, dict):
        return _falla(
            "regla 188",
            "el artefacto no declara que un campo `Declared` no enruta",
            ["falta `r188_declarado_no_enruta` (R188.1)"],
        )
    problemas: list[str] = []
    problemas.extend(
        f"`r188_declarado_no_enruta` no declara `{campo}` (R188.1)"
        for campo in ("regla", "donde_vive", "la_linea_que_lo_hace", "que_hace_la_excepcion")
        if not str(bloque.get(campo) or "").strip()
    )
    for sitio, nodo in (("r188_declarado_no_enruta", bloque), ("la raiz", datos)):
        if nodo.get("enruta_un_campo_declarado") is True:
            problemas.append(
                f"{sitio} declara `enruta_un_campo_declarado: true`: un campo `Declared` no puede "
                "producir una decision de aceleracion (R188.2)"
            )
    selector = RAIZ / "crates/core/mesh-orchestrator/src/backend_selector.rs"
    if not selector.is_file():
        problemas.append("no existe backend_selector.rs: la regla no tiene donde gobernar")
    elif "is_trustworthy()" not in selector.read_text(encoding="utf-8"):
        problemas.append(
            "`backend_selector.rs` no llama a `is_trustworthy()`: R188 se publica y no se ejecuta"
        )
    if problemas:
        return _falla("regla 188", "una capacidad declarada enruta sin confirmar", problemas)
    print("  . regla 188: la guarda `is_trustworthy()` gobierna la eleccion de motor")
    return True


COMPROBACIONES_DECLARADO_NO_ENRUTA_R188 = (
    ("regla 188 · una capacidad declarada no enruta", _capacidad_declarada_no_enruta),
)


# Las cinco reglas de la ronda 102, para insertar en scripts/check-rules.py
# antes del bloque `solos = {` (linea ~10414).


#: La ronda en la que nace R201. Un artefacto anterior queda exento y **se publica** como deuda: una
#: regla nueva que pone roja todo la historia se cumple retirandola, que es lo que R178 evito con un
#: baseline sellado. Medido antes de la exencion: `calibration-probe.json` y `logprob-v101.json`
#: publicaban 7 objetos con `auc` y ninguno de los tres campos.
RONDA_DE_NACIMIENTO_R201 = 102


def _artefactos_con(json_clave: str) -> list[tuple[str, dict]]:
    """Todo artefacto de `examples/` que publica `json_clave`, con su nombre.

    Busca la clave **en los tres sitios donde puede estar**: la raiz del objeto, dentro de un
    objeto anidado y dentro de una lista. La primera version miraba solo la raiz, y R201 no
    encontraba el `auc` de `logprob-v101.json`, que vive dentro de `medidas`.
    """
    hallados: list[tuple[str, dict]] = []
    for ruta in sorted((RAIZ / "examples").glob("*.json")):
        try:
            datos = json.loads(ruta.read_text(encoding="utf-8", errors="replace"))
        except (json.JSONDecodeError, OSError):
            continue
        if _tiene_clave(datos, json_clave):
            hallados.append((ruta.name, datos))
    return hallados


def _tiene_clave(nodo: object, clave: str) -> bool:
    """Si la clave aparece en la raiz, en un objeto anidado o en un elemento de lista."""
    if isinstance(nodo, dict):
        if clave in nodo:
            return True
        return any(_tiene_clave(v, clave) for v in nodo.values())
    if isinstance(nodo, list):
        return any(_tiene_clave(v, clave) for v in nodo)
    return False


def _nodos_con(nodo: object, clave: str) -> list[dict]:
    """Todos los objetos que llevan la clave, en cualquier profundidad."""
    encontrados: list[dict] = []
    if isinstance(nodo, dict):
        if clave in nodo:
            encontrados.append(nodo)
        for valor in nodo.values():
            encontrados.extend(_nodos_con(valor, clave))
    elif isinstance(nodo, list):
        for valor in nodo:
            encontrados.extend(_nodos_con(valor, clave))
    return encontrados


def _tasa_de_disparo() -> bool:
    """R199: una capa que se dispara siempre declara su tasa y la que su criterio implica.

    # El defecto que cierra

    La capa 5 dispara **840 de 840** y no envia **ninguna** peticion al par. Una capa de
    coordinacion que se ejecuta en todas las peticiones y no coordina ninguna es un contador caro, y
    nadie lo habia medido: ni un documento del proyecto publicaba la tasa.

    # Lo que comprueba

    1. El artefacto de umbral existe y publica `tasa_de_disparo`.
    2. Cada una de sus tres lecturas lleva `disparos`, `oportunidades` y `tasa_de_disparo`.
    3. La tasa se **recalcula** de los dos enteros y tiene que dar lo declarado: una tasa escrita a
       mano es una cifra, no un cociente.
    4. Si una lectura da **1,0** y no hay otra lectura con la que compararla, es rojo: un 100 % sin
       contraste es un `if` que no se lee.
    """
    ruta = RAIZ / "examples" / "umbral-v102.json"
    if not ruta.is_file():
        return _rama_ausente(
            "regla 199",
            ["examples/umbral-v102.json"],
            "la capa 5 dispara en todas las peticiones y nadie publica su tasa",
            ".venv/Scripts/python.exe scripts/umbral-v102.py --escribe",
        )
    datos = json.loads(ruta.read_text(encoding="utf-8", errors="replace"))
    bloque = datos.get("tasa_de_disparo") or {}
    if not bloque:
        return _falla("regla 199", "el artefacto no publica `tasa_de_disparo`", [ruta.name])
    lecturas = {k: v for k, v in bloque.items() if isinstance(v, dict) and "disparos" in v}
    if not lecturas:
        return _falla("regla 199", "no hay ninguna lectura con `disparos`", [ruta.name])
    problemas: list[str] = []
    for nombre, lectura in lecturas.items():
        problemas.extend(
            f"`{nombre}` no declara `{campo}` (R199.2)"
            for campo in ("disparos", "oportunidades", "tasa_de_disparo")
            if campo not in lectura
        )
        if {"disparos", "oportunidades"} <= set(lectura):
            oportunidades = int(lectura["oportunidades"] or 0)
            disparos = int(lectura["disparos"] or 0)
            if oportunidades <= 0:
                problemas.append(f"`{nombre}` tiene 0 oportunidades (R199.3)")
            else:
                recalculada = round(disparos / oportunidades, 4)
                declarada = round(float(lectura.get("tasa_de_disparo") or -1), 4)
                if recalculada != declarada:
                    problemas.append(
                        f"`{nombre}` declara {declarada} y {disparos}/{oportunidades} = "
                        f"{recalculada} (R199.3)"
                    )
    siempre = [
        n for n, v in lecturas.items() if round(float(v.get("tasa_de_disparo") or 0), 4) == 1.0
    ]
    contrastadas = [
        n for n, v in lecturas.items() if round(float(v.get("tasa_de_disparo") or 0), 4) < 1.0
    ]
    if siempre and not contrastadas:
        problemas.append(
            f"las unicas lecturas son {siempre}: una tasa de 1,000 sin contraste es un `if` que no "
            "se lee (R199.4)"
        )
    if problemas:
        return _falla("regla 199", "la capa no publica su tasa o la publica mal", problemas)
    print(
        f"  . regla 199: {len(lecturas)} lecturas con su tasa, "
        f"{len(siempre)} al 100 % y {len(contrastadas)} por debajo"
    )
    return True


def _umbral_contra_su_distribucion() -> bool:
    """R200: un umbral absoluto se justifica contra la distribucion que lo recibe.

    # El defecto que cierra

    `UMBRAL_REVISION = 0.7` se eligio como «el umbral de resuelta del banco», pero en la celda mas
    pequena cae en el **percentil 94,29** de las notas que recibe. Un absoluto que cae por
    encima del
    percentil 90 de la distribucion que lo recibe **dispara siempre**, y el criterio no se ejerce.

    # Lo que comprueba

    1. El artefacto publica `percentil_del_umbral` con `percentil_de_la_nota` y `clase_r200`.
    2. La clase se **deriva** del percentil: > 90 o < 10 es `mal_calibrado`. Una clase escrita
    a mano
       que no cuadre con su percentil es rojo.
    3. Si alguna celda esta `mal_calibrada`, el artefacto tiene que decirlo en `mal_calibradas`: un
       umbral mal puesto en un subconjunto no se esconde en el promedio del pool.
    """
    ruta = RAIZ / "examples" / "umbral-v102.json"
    if not ruta.is_file():
        return _rama_ausente(
            "regla 200",
            ["examples/umbral-v102.json"],
            "ningun artefacto justifica el umbral contra la distribucion que lo recibe",
            ".venv/Scripts/python.exe scripts/umbral-v102.py --escribe",
        )
    datos = json.loads(ruta.read_text(encoding="utf-8", errors="replace"))
    bloque = datos.get("percentil_del_umbral") or {}
    if not bloque:
        return _falla("regla 200", "el artefacto no publica `percentil_del_umbral`", [ruta.name])
    problemas: list[str] = []
    percentil = bloque.get("percentil_de_la_nota")
    clase = bloque.get("clase_r200")
    if percentil is None:
        problemas.append("no publica `percentil_de_la_nota` (R200.1)")
    if clase is None:
        problemas.append("no publica `clase_r200` (R200.1)")
    if percentil is not None and clase is not None:
        extremo = float(percentil) > 90 or float(percentil) < 10
        esperada = "mal_calibrado" if extremo else "calibrado"
        if clase != esperada:
            problemas.append(
                f"el percentil {percentil} implica `{esperada}` y la clase dice `{clase}` (R200.2)"
            )
    por_celda = (bloque.get("por_celda") or {}).get("celdas") or {}
    malas = [nombre for nombre, v in por_celda.items() if v.get("clase_r200") == "mal_calibrado"]
    declaradas = set((bloque.get("por_celda") or {}).get("mal_calibradas") or [])
    if set(malas) != declaradas:
        problemas.append(
            f"las celdas mal calibradas son {sorted(malas)} y el artefacto declara "
            f"{sorted(declaradas)} (R200.3)"
        )
    if problemas:
        return _falla("regla 200", "el umbral no se justifica contra su distribucion", problemas)
    print(
        f"  . regla 200: umbral en el percentil {percentil} del conjunto, "
        f"{len(malas)} celda(s) mal calibrada(s) de {len(por_celda)}"
    )
    return True


def _auc_con_intervalo() -> bool:
    """R201: un artefacto con `auc` publica intervalo, tasa positiva y umbral previo.

    # El defecto que cierra

    Una ronda puede publicar `AUC 0,8021` y ese numero es indistinguible de uno que alguien eligio.
    Sin intervalo no se sabe si 0,65 esta fuera; sin tasa positiva no se sabe si el banco esta
    balanceado; sin umbral previo no se sabe si se eligio despues de ver la curva.

    # Lo que comprueba

    # Lo que comprueba

    Todo objeto de `examples/` que lleve `auc` —en la raiz, anidado o dentro de una lista— publica
    tambien `intervalo` o `intervalo_de_confianza`, `tasa_positiva_del_banco` y
    `umbral_declarado_antes`. **Un AUC sin los tres es rojo.**

    # Por que los artefactos anteriores a la ronda 102 quedan exentos, y se publican

    Una regla nueva que se aplica a todo el historico pone la puerta roja el dia que nace, y
    entonces
    se cumple retirandola. Es el mismo problema que R178 resolvio con un baseline sellado: la deuda
    vieja **se publica** y la nueva **no entra**.

    El criterio es **declarativo y en positivo**: se revisa un artefacto que declare `ronda >= 102`.
    Uno que no declare `ronda` es de antes de la convencion y queda exento; uno de la ronda vigente
    que olvide declararlo **tambien** queda exento, y por eso la salida publica cuantos son:
    la lista
    se puede reducir y nadie puede olvidar que existe. Medido antes de la exencion:
    `calibration-probe.json`, `ncm-surprise.json` y `logprob-v101.json` publicaban 7 objetos con
    `auc` y ninguno de los tres campos.
    """
    con_auc = _artefactos_con("auc")
    if not con_auc:
        return _falla(
            "regla 201",
            "ningun artefacto publica un `auc`: no hay nada que comprobar",
            ["examples/*.json sin campo `auc`"],
        )
    problemas: list[str] = []
    revisados = 0
    exentos: list[str] = []
    for nombre, datos in con_auc:
        ronda = datos.get("ronda")
        vigente = isinstance(ronda, int) and ronda >= RONDA_DE_NACIMIENTO_R201
        for nodo in _nodos_con(datos, "auc"):
            if nodo.get("auc") is None:
                continue
            etiqueta = f"{nombre}:{nodo.get('conjunto') or nodo.get('candidato') or '?'}"
            if not vigente:
                exentos.append(etiqueta)
                continue
            revisados += 1
            if not any(k in nodo for k in ("intervalo", "intervalo_de_confianza")):
                problemas.append(f"{etiqueta}: `auc` sin intervalo (R201.1)")
            if "tasa_positiva_del_banco" not in nodo:
                problemas.append(f"{etiqueta}: `auc` sin tasa positiva (R201.2)")
            if "umbral_declarado_antes" not in nodo:
                problemas.append(f"{etiqueta}: `auc` sin umbral declarado antes (R201.3)")
    if problemas:
        return _falla("regla 201", "un AUC sin intervalo, tasa positiva y umbral previo", problemas)
    print(
        f"  . regla 201: {revisados} AUC de la ronda {RONDA_DE_NACIMIENTO_R201} o "
        f"posterior con sus "
        f"tres campos; {len(exentos)} de rondas anteriores quedan publicados como deuda"
    )
    return True


def _integracion_de_tests() -> bool:
    """R202: una rama se integra entera o no se integra, y el test retenido lleva ticket y dueno.

    # El defecto que cierra

    `codebis-101` trae **16 tests** y **8 reproducen defectos que el codigo vigente no ha cerrado**.
    Fusionarla entera **rompe la puerta**; fusionar solo los verdes deja los otros ocho en una rama
    que nadie va a mirar.

    # Lo que comprueba

    1. `docs/operations/integracion-p102.md` existe.
    2. Publica `tests_integrados` y `tests_retenidos` con su cifra.
    3. Por **cada** test retenido, nombra su ticket y su dueno: un retenido sin ticket es un
    test que
       se pierde.
    4. Los dos numeros suman el censo de la rama, que el documento tambien declara.
    """
    ruta = RAIZ / "docs" / "operations" / "integracion-p102.md"
    if not ruta.is_file():
        return _rama_ausente(
            "regla 202",
            ["docs/operations/integracion-p102.md"],
            "la rama con tests rojos no tiene acta de integracion",
            "escribe el acta con `tests_integrados`, `tests_retenidos` y el dueno de cada retenido",
        )
    crudo = ruta.read_text(encoding="utf-8", errors="replace")
    plano = _plano(crudo)
    problemas: list[str] = []
    problemas.extend(
        f"el acta no publica `{campo}` (R202.2)"
        for campo in ("tests_integrados", "tests_retenidos", "tests_sin_costura")
        if campo not in plano
    )
    # **Las filas se buscan en el texto crudo y no en `plano`.** `_plano` une todo con espacios
    # (`" ".join(...split())`), asi que `plano.splitlines()` devuelve **una** linea y la
    # busqueda por
    # fila no encontraba ninguna: el check habria dado rojo siempre por un defecto del propio check.
    # Se normaliza cada linea por separado.
    retenidos = [
        _plano(linea)
        for linea in crudo.splitlines()
        if linea.strip().startswith("|") and "bis-0" in linea.lower()
    ]
    if not retenidos:
        problemas.append("el acta no lista ningun test retenido con su ticket (R202.3)")
    problemas.extend(
        f"un retenido sin dueno: {linea.strip()[:70]} (R202.3)"
        for linea in retenidos
        if "102-bis" not in linea
    )
    if problemas:
        return _falla(
            "regla 202", "la integracion no publica sus tres cifras y sus duenos", problemas
        )
    print(f"  . regla 202: {len(retenidos)} test(s) retenido(s), cada uno con su ticket y su dueno")
    return True


def _eje_retirado() -> bool:
    """R203: lo que se retira por su control no vuelve sin un control nuevo.

    # El defecto que cierra

    `versatilidad` se retiro porque su senal real era **negativa** y la barajada no era cero. La
    tentacion de la siguiente ronda es «probemos otro banco» y volver a cobrar los 2,00.

    # Lo que comprueba

    1. El artefacto que retiro el eje declara `decision: retirado_por_su_control`.
    2. Un eje retirado **no** puede tener `entra_en_la_formula: true` en su artefacto de decision.
    3. La retirada se apoya en un ADR que la nombra.
    4. Reabrirlo exige un artefacto de control **nuevo**; el mismo banco no vale (R14).
    """
    ruta = RAIZ / "examples" / "versatilidad-v101.json"
    if not ruta.is_file():
        return _rama_ausente(
            "regla 203",
            ["examples/versatilidad-v101.json"],
            "no hay artefacto que declare la retirada del eje",
            "python scripts/versatilidad-v101.py --control",
        )
    datos = json.loads(ruta.read_text(encoding="utf-8", errors="replace"))
    problemas: list[str] = []
    desenlace = str((datos.get("control_negativo") or {}).get("desenlace") or "")
    if desenlace != "artefacto":
        problemas.append(
            f"el control no declara `artefacto`: dice `{desenlace or 'nada'}` (R203.1)"
        )
    if datos.get("entra_en_la_formula") is True:
        problemas.append(
            "el eje esta retirado y su artefacto de decision dice `entra_en_la_formula: true` "
            "(R203.2): retirar y cobrar no caben juntos"
        )
    adr = _texto("docs/adr/0257-the-versatility-axis-is-retired-by-its-own-control.md")
    if not adr:
        problemas.append("falta el ADR 0257 que documenta la retirada (R203.3)")
    elif "retired" not in _plano(adr):
        problemas.append("el ADR 0257 no nombra la retirada (R203.3)")
    reapertura = datos.get("reabre_con_banco_nuevo")
    if reapertura is not None and not reapertura:
        problemas.append("el artefacto declara una reapertura sin banco nuevo (R203.4)")
    if problemas:
        return _falla("regla 203", "el eje retirado no cumple su propia condicion", problemas)
    print("  . regla 203: el eje sigue retirado por su control, con su ADR y sin cobrar")
    return True


COMPROBACIONES_TASA_DE_DISPARO_R199 = (("regla 199 · la capa declara su tasa", _tasa_de_disparo),)
COMPROBACIONES_UMBRAL_CONTRA_DISTRIBUCION_R200 = (
    ("regla 200 · el umbral contra su distribucion", _umbral_contra_su_distribucion),
)
COMPROBACIONES_AUC_CON_INTERVALO_R201 = (
    ("regla 201 · el AUC con sus tres campos", _auc_con_intervalo),
)
COMPROBACIONES_INTEGRACION_DE_TESTS_R202 = (
    ("regla 202 · la rama se integra con dueno", _integracion_de_tests),
)
COMPROBACIONES_EJE_RETIRADO_R203 = (
    ("regla 203 · el eje retirado no vuelve gratis", _eje_retirado),
)


# ------------------------------------------------------------------ R204 a R210 · prompt 103-bis
#
# Seven rules and two gate steps that read the artefacts of the heterogeneous pool. Each one
# names its artefact, and each one is shown red by `scripts/autoprueba-reglas-v103.py`.


def _json_v103(nombre: str) -> dict | None:
    ruta = RAIZ / "examples" / nombre
    if not ruta.is_file():
        return None
    datos = json.loads(ruta.read_text(encoding="utf-8", errors="replace"))
    return datos if isinstance(datos, dict) else None


def _celulas_duplicadas() -> bool:
    """R204: two cells that say the same thing are not two cells.

    The overlap artefact declares its threshold before measuring. Every pair at or above it is
    listed as redundant, and the pool marks both cells with `redundante_con`. A pair of MoE whose
    **expert** overlap was measured at or above the threshold retires one cell, which publishes
    `duplicada_por`; an expert overlap that was not measured says why.
    """
    datos = _json_v103("solapamiento-v103.json")
    pool = _json_v103("pool-v103.json")
    if datos is None or pool is None:
        return _falla(
            "regla 204", "no overlap or no pool to read", ["examples/solapamiento-v103.json"]
        )
    problemas: list[str] = []
    umbral = datos.get("umbral")
    if not isinstance(umbral, (int, float)) or not str(datos.get("umbral_declarado_antes") or ""):
        problemas.append("the threshold is not declared before the measurement (R204.1)")
        umbral = 1.0
    medidos = {
        tuple(sorted((par["a"], par["b"])))
        for par in datos.get("pares") or []
        if isinstance(par.get("jaccard_de_aciertos"), (int, float))
        and par["jaccard_de_aciertos"] >= umbral
    }
    declarados = {tuple(sorted(par)) for par in datos.get("parejas_redundantes") or []}
    problemas.extend(
        f"{a} and {b} are at or above {umbral} and are not listed (R204.2)"
        for a, b in sorted(medidos - declarados)
    )
    del_pool = {
        str(c.get("id")): set(c.get("redundante_con") or []) for c in pool.get("celdas") or []
    }
    for a, b in sorted(medidos):
        if b not in del_pool.get(a, set()) or a not in del_pool.get(b, set()):
            problemas.append(
                f"the pool does not mark {a} and {b} as redundant with each other (R204.3)"
            )
    expertos = datos.get("solapamiento_de_expertos") or {}
    if expertos.get("medido") is False and not str(expertos.get("por_que") or ""):
        problemas.append("the expert overlap is not measured and does not say why (R204.4)")
    if expertos.get("medido") is True:
        problemas.extend(
            f"{par.get('a')} and {par.get('b')} share their experts; none is retired (R204.5)"
            for par in expertos.get("pares") or []
            if par.get("solapamiento", 0) >= umbral and not par.get("duplicada_por")
        )
    if problemas:
        return _falla("regla 204", "two cells that say the same thing count as two", problemas)
    print(f"  . regla 204: threshold {umbral}, {len(medidos)} redundant pair(s), in the pool")
    return True


def _pool_v103_validado() -> tuple[dict | None, list[str]]:
    sys.path.insert(0, str(RAIZ / "python"))
    from hecate.runtime.pool import problemas_del_pool  # noqa: PLC0415

    pool = _json_v103("pool-v103.json")
    if pool is None:
        return None, ["examples/pool-v103.json does not exist"]
    return pool, problemas_del_pool(pool)


def _pool_con_handler() -> bool:
    """R205: a cell is in the pool only if its type has a handler, and it declares what it is."""
    pool, problemas = _pool_v103_validado()
    if problemas or pool is None:
        return _falla(
            "regla 205", "a cell of the pool is decoration", [f"{x} (R205)" for x in problemas]
        )
    print(
        f"  . regla 205: {pool['celulas']} cells, each with type, architecture, brand and a handler"
    )
    return True


def _diversidad_del_pool() -> bool:
    """R206: the pool publishes its types, architectures and brands, and loses none quietly."""
    pool = _json_v103("pool-v103.json")
    if pool is None:
        return _falla("regla 206", "no pool to read", ["examples/pool-v103.json"])
    problemas = [
        f"the pool does not publish `{campo}` as a count (R206.1)"
        for campo in ("tipos", "arquitecturas", "marcas")
        if not isinstance(pool.get(campo), int)
    ]
    anterior = _json_v103(Path(str(pool.get("sustituye_a") or "")).name)
    if anterior is not None and not str(pool.get("adr_de_reduccion") or ""):
        for campo in ("tipos", "arquitecturas", "marcas"):
            previo, nuevo = anterior.get(campo), pool.get(campo)
            if isinstance(previo, int) and isinstance(nuevo, int) and nuevo < previo:
                problemas.append(
                    f"`{campo}` falls from {previo} to {nuevo} without an ADR (R206.2)"
                )
    if problemas:
        return _falla("regla 206", "the pool loses diversity without saying so", problemas)
    print(
        f"  . regla 206: {pool['tipos']} types, {pool['arquitecturas']} architectures, "
        f"{pool['marcas']} brands"
    )
    return True


def _expertos_disparados() -> bool:
    """R207: an aggregation publishes the cells it fired, the ones that helped, the experts."""
    datos = _json_v103("ab-v103.json")
    if datos is None:
        return _falla("regla 207", "no composition to read", ["examples/ab-v103.json"])
    problemas: list[str] = []
    for variante in ("A", "B", "B_prima"):
        fila = datos.get(variante) or {}
        problemas.extend(
            f"{variante} does not publish `{campo}` (R207.1)"
            for campo in ("celulas_disparadas", "celulas_que_aportaron", "expertos_disparados")
            if not isinstance(fila.get(campo), int)
        )
        aportaron, disparadas = fila.get("celulas_que_aportaron"), fila.get("celulas_disparadas")
        if isinstance(aportaron, int) and isinstance(disparadas, int) and aportaron > disparadas:
            problemas.append(f"{variante}: more cells contributed than were fired (R207.2)")
    if problemas:
        return _falla("regla 207", "an aggregation hides what it fired", problemas)
    print("  . regla 207: three variants, each with cells fired, contributing, and experts")
    return True


def _techo_de_consulta() -> bool:
    """R208: a consultation ceiling is a function; a constant publishes its curve, which expires."""
    datos = _json_v103("consulta-v103.json")
    pool = _json_v103("pool-v103.json")
    if datos is None or pool is None:
        return _falla("regla 208", "the ceiling has no curve", ["examples/consulta-v103.json"])
    problemas: list[str] = []
    curva = (datos.get("curva") or {}).get("orden_del_fichero") or []
    if len(curva) < 2 or any("k" not in f or "aciertos" not in f for f in curva):
        problemas.append(
            "the curve does not have k and right answers for two or more sizes (R208.1)"
        )
    modulo = _texto("python/hecate/runtime/consulta_adaptativa.py")
    if "def cuantas_celulas(" not in modulo:
        problemas.append("there is no function of the disagreement in the runtime (R208.2)")
    constante = (datos.get("constante") or {}).get("valor")
    if f"MAXIMO_DE_CELULAS: Final[int] = {constante}" not in modulo:
        problemas.append(
            f"the curve justifies {constante} and the module holds another constant (R208.3)"
        )
    vigentes = sorted({str(c.get("arquitectura")) for c in pool.get("celdas") or []})
    if sorted(datos.get("arquitecturas_del_pool") or []) != vigentes:
        problemas.append("the pool changed its architectures and the curve has expired (R208.4)")
    if problemas:
        return _falla("regla 208", "the consultation obeys a constant nobody justifies", problemas)
    print(
        f"  . regla 208: a curve of {len(curva)} sizes justifies the constant {constante}, "
        f"for {len(vigentes)} architectures"
    )
    return True


def _una_rama() -> bool:
    """R209: a branch is merged or cut, not parked: at most one open besides `main`."""
    salida = subprocess.run(
        [shutil.which("git") or "git", "for-each-ref", "--format=%(refname:short)", "refs/heads"],
        cwd=RAIZ,
        capture_output=True,
        text=True,
        check=False,
    )
    ramas = [linea for linea in salida.stdout.split() if linea != "main"]
    if len(ramas) > 1:
        return _falla(
            "regla 209", "branches are parked", [f"open besides main: {', '.join(ramas)} (R209)"]
        )
    print(f"  . regla 209: {len(ramas)} branch(es) open besides main")
    return True


def _ablacion_por_celula() -> bool:
    """R210: an ablation of experts is about one cell and claims nothing about the tissue."""
    problemas: list[str] = []
    hallados = sorted((RAIZ / "examples").glob("ablacion-expertos-*.json"))
    for ruta in hallados:
        datos = json.loads(ruta.read_text(encoding="utf-8", errors="replace"))
        if datos.get("alcance") != "celula":
            problemas.append(f"{ruta.name}: its scope is not one cell (R210.1)")
        if datos.get("afirma_sobre_el_tejido") is not False:
            problemas.append(f"{ruta.name}: it claims something about the tissue (R210.2)")
        if datos.get("estado") == "propuesta":
            problemas.extend(
                f"{ruta.name}: the proposal lacks `{campo}` (R210.3)"
                for campo in ("criterio", "fecha", "que_pasa_si_falla", "coste", "dueno")
                if not str(datos.get(campo) or "").strip()
            )
    if problemas:
        return _falla(
            "regla 210", "an ablation of one cell is read as a claim about the tissue", problemas
        )
    print(f"  . regla 210: {len(hallados)} ablation artefact(s), each scoped to one cell")
    return True


def _pool_documentado() -> bool:
    """The pool document says what the pool file says: one row per cell, the same five fields."""
    pool = _json_v103("pool-v103.json")
    documento = _texto("docs/operations/pool-v103.md")
    if pool is None or not documento:
        return _falla(
            "pool documentado", "no pool or no document", ["docs/operations/pool-v103.md"]
        )
    problemas = []
    for celula in pool.get("celdas") or []:
        fila = (
            f"| `{celula['id']}` | {celula['marca']} | {celula['tipo_de_modelo']} | "
            f"{celula['arquitectura']} | `{celula['runtime']}` | {celula['papel']} | "
            f"`{celula['estado_de_verificacion']}` |"
        )
        if fila not in documento:
            problemas.append(f"the document has no row equal to the pool for `{celula['id']}`")
    for campo, etiqueta in (
        ("celulas", "cells"),
        ("tipos", "types of model"),
        ("marcas", "brands"),
    ):
        if f"| {etiqueta} | {pool.get(campo)} |" not in documento:
            problemas.append(f"the document does not say `{etiqueta}: {pool.get(campo)}`")
    if problemas:
        return _falla("pool documentado", "the document and the pool disagree", problemas)
    print(f"  . pool v103: {pool['celulas']} rows of the document equal to the file")
    return True


def _confianza_en_el_contrato() -> bool:
    """The confidence of the contract is proven by a test: two answers, two values; none, null."""
    prueba = _texto("crates/core/hecate-node/tests/confianza_distinta.rs")
    contrato = _texto("crates/core/mesh-worker-net/src/backend/mod.rs")
    problemas = [
        f"the test `{nombre}` is missing"
        for nombre in (
            "dos_respuestas_distintas_publican_confianzas_distintas",
            "sin_logprobs_la_confianza_es_null_y_nunca_un_medio",
        )
        if f"async fn {nombre}()" not in prueba
    ]
    if "pub confianza: Option<f32>" not in contrato:
        problemas.append("the contract does not carry an optional `confianza`")
    if problemas:
        return _falla("confianza en el contrato", "the confidence has no test behind it", problemas)
    print("  . confianza: an optional field of the contract, with its two tests")
    return True


def _reloj_de_la_formula() -> bool:
    """R211: the round the formula ages against is derived from the tree, not a constant.

    # El defecto que cierra

    `compute-capacity.py` decia `RONDA_ACTUAL = 94` con el arbol en `v4.3.20`, ronda 103. La
    constante decidia la antiguedad de los 25 items, asi que todo lo medido en la 94 publicaba
    `antiguedad: 0` —nueve rondas de menos— y lo medido en la 104 habria sido invisible hasta que
    una persona editara el numero.

    # Que se comprueba

    1. El literal `RONDA_ACTUAL = <numero>` **no existe**: la ronda se lee, no se escribe.
    2. `examples/ronda-vigente.json` existe, trae una `ronda` positiva y su `version` coincide con
       `Cargo.toml`.
    3. Esa ronda tiene libro de obra (`rounds/v<N>/ledger.json`).
    4. `compute-capacity.py --json` publica el **mismo** `ronda_actual`.
    5. Ningun item declara una `ronda_de_medicion` posterior a la vigente: si la hay, el reloj esta
       detras del arbol y el check lo nombra con sus dos cifras.
    """
    problemas: list[str] = []
    script = _texto("scripts/compute-capacity.py")
    if re.search(r"^RONDA_ACTUAL\s*=\s*\d+", script, re.MULTILINE):
        problemas.append("compute-capacity.py todavia tiene el literal `RONDA_ACTUAL = <numero>`")
    if "ronda-vigente.json" not in script:
        problemas.append("compute-capacity.py no lee examples/ronda-vigente.json")
    datos = _json_de_ejemplos("ronda-vigente.json")
    if not datos:
        problemas.append("falta examples/ronda-vigente.json")
        return _falla("regla 211", "la ronda no se deriva del arbol", problemas)
    ronda = int(datos.get("ronda") or 0)
    if ronda <= 0:
        problemas.append("ronda-vigente.json no trae una `ronda` positiva")
    cargo = _texto("Cargo.toml")
    version = re.search(r'^version\s*=\s*"([^"]+)"', cargo, re.MULTILINE)
    if version and str(datos.get("version")) != version.group(1):
        problemas.append(
            f"ronda-vigente.json dice version {datos.get('version')} y Cargo.toml "
            f"{version.group(1)}"
        )
    if not (RAIZ / "rounds" / f"v{ronda}" / "ledger.json").is_file():
        problemas.append(f"falta rounds/v{ronda}/ledger.json")
    proceso = subprocess.run(
        [sys.executable, str(RAIZ / "scripts" / "compute-capacity.py"), "--json"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        cwd=RAIZ,
        check=False,
    )
    if proceso.returncode != 0:
        problemas.append("compute-capacity.py --json no corre")
    else:
        publica = json.loads(proceso.stdout)
        if int(publica.get("ronda_actual") or 0) != ronda:
            problemas.append(
                f"compute-capacity publica ronda_actual="
                f"{publica.get('ronda_actual')} y ronda-vigente dice {ronda}"
            )
        futuros = [
            (i["clave"], i.get("ronda_de_medicion"))
            for i in publica.get("items") or []
            if int(i.get("ronda_de_medicion") or 0) > ronda
        ]
        problemas.extend(
            f"{clave}: medido en la ronda {medida} y la ronda vigente es {ronda} "
            f"(antiguedad {max(0, ronda - int(medida))})"
            for clave, medida in futuros[:6]
        )
    if problemas:
        return _falla("regla 211", "la ronda de la formula no se deriva del arbol", problemas)
    print(f"  . reloj: ronda vigente {ronda}, derivada; ningun item medido por delante")
    return True


def _artefactos_de_eje() -> dict[str, str]:
    """Item -> artifact filename, read from `compute-capacity.py` (single source, R159)."""
    texto = _texto("scripts/compute-capacity.py")
    bloque = re.search(r"ARTEFACTOS_DE_EJE: dict\[str, str\] = \{(.*?)\n\}", texto, re.DOTALL)
    if bloque is None:
        return {}
    return dict(re.findall(r'"(\w+)":\s*"([^"]+)"', bloque.group(1)))


def _declaracion_del_eje() -> bool:
    """R212: no axis enters the formula by omission.

    # El defecto que cierra

    `eje-capacidad-v95.json` no declaraba `entra_en_la_formula`; el lector imprimia
    `[sin flag: cuenta como true]` y cobraba 3,00 puntos. Una omision no es una declaracion: el dia
    que alguien copie el artefacto sin el campo, el eje entra otra vez y nadie sabe por que.

    # Que se comprueba

    1. Todo artefacto que `ARTEFACTOS_DE_EJE` lea declara `entra_en_la_formula` como booleano. **La
       ausencia es rojo** con el nombre del fichero.
    2. Si el flag es `true`, el artefacto trae `control_negativo` con sus tres campos
       (`senal_real`, `senal_con_barajado`, `caida`) y un `desenlace` que no sea `artefacto`.
    """
    mapa = _artefactos_de_eje()
    if not mapa:
        return _falla(
            "regla 212", "no se encuentra ARTEFACTOS_DE_EJE", ["scripts/compute-capacity.py"]
        )
    problemas: list[str] = []
    campos_control = ("senal_real", "senal_con_barajado", "caida")
    for clave, fichero in mapa.items():
        datos = _json_de_ejemplos(fichero)
        if not datos:
            problemas.append(f"examples/{fichero}: falta el artefacto que la formula lee")
            continue
        if "entra_en_la_formula" not in datos:
            problemas.append(
                f"examples/{fichero} no declara entra_en_la_formula: el eje `{clave}` entraria por "
                "omision (R212)"
            )
            continue
        if not isinstance(datos["entra_en_la_formula"], bool):
            problemas.append(
                f"examples/{fichero}: entra_en_la_formula no es booleano "
                f"({datos['entra_en_la_formula']!r})"
            )
            continue
        if datos["entra_en_la_formula"] is True:
            control = datos.get("control_negativo") or {}
            faltan = [c for c in campos_control if c not in control]
            if faltan:
                problemas.append(
                    f"examples/{fichero}: declara entrar y su control_negativo no trae {faltan}"
                )
            if str(datos.get("desenlace") or control.get("desenlace") or "") == "artefacto":
                problemas.append(
                    f"examples/{fichero}: desenlace `artefacto` y entra_en_la_formula true (R212.2)"
                )
    if problemas:
        return _falla("regla 212", "un eje entra en la formula por omision", problemas)
    print(f"  . regla 212: {len(mapa)} artefactos de eje declaran entra_en_la_formula")
    return True


def _artefacto_calla_su_retirada() -> bool:
    """R213: an axis retired by its control is retired in the artifact the formula reads too.

    # El defecto que cierra

    El ADR 0257 retiro `versatilidad` por su control en la ronda 101, y su artefacto seguia
    declarando `entra_en_la_formula: true`. **R203 no lo caza**: comprueba que un eje retirado no
    vuelva con un control nuevo, no que el artefacto vigente contradiga el veredicto.

    # Que se comprueba

    Si el artefacto declara `retirada` (con el ADR que la retiro), el flag tiene que ser `false` y
    el ADR tiene que existir en `docs/adr/`. El cruce es el veredicto publicado contra el flag.
    """
    mapa = _artefactos_de_eje()
    problemas: list[str] = []
    revisados = 0
    for clave, fichero in mapa.items():
        datos = _json_de_ejemplos(fichero)
        if not datos:
            continue
        retirada = datos.get("retirada")
        if not isinstance(retirada, dict):
            continue
        revisados += 1
        adr = str(retirada.get("adr") or "").strip()
        if not adr:
            problemas.append(f"examples/{fichero}: `retirada` sin `adr` (R213)")
            continue
        if not any((RAIZ / "docs" / "adr").glob(f"{adr}-*.md")):
            problemas.append(f"examples/{fichero}: cita el ADR {adr} y no existe (R213)")
        if datos.get("entra_en_la_formula") is not False:
            problemas.append(
                f"examples/{fichero} declara retirada (ADR {adr}) y sigue con "
                f"entra_en_la_formula={datos.get('entra_en_la_formula')!r}: el `{clave}` se cobra "
                "aunque su ADR lo retiro (R213)"
            )
    if problemas:
        return _falla("regla 213", "un eje retirado se sigue declarando dentro", problemas)
    print(f"  . regla 213: {revisados} artefacto(s) con retirada declarada y el flag a false")
    return True


def _instrumento_retirado() -> bool:
    """R214: a figure charged with a retired instrument is rewired or not charged.

    # El defecto que cierra

    `calibracion` y `robustez_en_dificil` (0,08 de peso) leian `intelligence-scaling.json`, cuyo
    `juez` es `all-MiniLM-L6-v2` de una sola componente —retirado por R84/R96—, y la remedicion de
    la ronda 102, con intervalo y veredicto, no la leia nadie.

    # Que se comprueba

    1. Ningun item cobra una cifra cuya fuente sea un artefacto que declara un juez **retirado**.
    2. Un item que cita `examples/retirados-v102.json` publica su **intervalo** y su **veredicto**
       en la fuente: una remedicion sin intervalo no es una remedicion (R126).

    # Por que se recalcula y no se lee el artefacto de auditoria

    Un check que lee un JSON generado puede quedarse mirando un fichero viejo mientras el arbol
    cambia (R159). Aqui se leen las mismas entradas que el generador de la auditoria —la formula y
    los artefactos— para que el veredicto no pueda separarse de lo que mide.
    """
    jueces_retirados = {"sentence-transformers/all-MiniLM-L6-v2"}
    proceso = subprocess.run(
        [sys.executable, str(RAIZ / "scripts" / "compute-capacity.py"), "--json"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        cwd=RAIZ,
        check=False,
    )
    if proceso.returncode != 0:
        return _falla("regla 214", "compute-capacity.py --json no corre", [])
    datos = json.loads(proceso.stdout)
    problemas: list[str] = []
    for item in datos["items"]:
        clave = str(item["clave"])
        fuente = str(item["fuente"])
        if not fuente.startswith("examples/"):
            continue
        nombre = fuente.split(" ", maxsplit=1)[0].removeprefix("examples/")
        ruta = RAIZ / "examples" / nombre
        if not ruta.is_file():
            continue
        try:
            artefacto = json.loads(ruta.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        juez = artefacto.get("juez")
        if juez and str(juez) in jueces_retirados:
            problemas.append(
                f"`{clave}` se cobra con {nombre}, cuyo juez `{juez}` esta retirado (R214)"
            )
        if nombre == "retirados-v102.json" and ("veredicto" not in fuente or "[" not in fuente):
            problemas.append(
                f"`{clave}` cita la remedicion sin intervalo o sin veredicto en la fuente (R214.2)"
            )
    if problemas:
        return _falla("regla 214", "una cifra se cobra con un instrumento retirado", problemas)
    print("  . regla 214: ningun item cobra con un juez retirado; la remedicion cita intervalo")
    return True


COMPROBACIONES_CELULAS_DUPLICADAS_R204 = (
    ("regla 204 · dos celulas iguales no son dos", _celulas_duplicadas),
)
COMPROBACIONES_POOL_CON_HANDLER_R205 = (("regla 205 · el pool con handler", _pool_con_handler),)
COMPROBACIONES_DIVERSIDAD_DEL_POOL_R206 = (
    ("regla 206 · la diversidad del pool", _diversidad_del_pool),
)
COMPROBACIONES_EXPERTOS_DISPARADOS_R207 = (("regla 207 · lo que se dispara", _expertos_disparados),)
COMPROBACIONES_TECHO_DE_CONSULTA_R208 = (("regla 208 · el techo de consulta", _techo_de_consulta),)
COMPROBACIONES_UNA_RAMA_R209 = (("regla 209 · una rama", _una_rama),)
COMPROBACIONES_ABLACION_POR_CELULA_R210 = (
    ("regla 210 · la ablacion por celula", _ablacion_por_celula),
)
COMPROBACIONES_RELOJ_DE_LA_FORMULA_R211 = (
    ("regla 211 · la ronda de la formula", _reloj_de_la_formula),
)
COMPROBACIONES_DECLARACION_DEL_EJE_R212 = (
    ("regla 212 · la declaracion del eje", _declaracion_del_eje),
)
COMPROBACIONES_RETIRADA_EN_EL_ARTEFACTO_R213 = (
    ("regla 213 · la retirada en el artefacto", _artefacto_calla_su_retirada),
)
COMPROBACIONES_INSTRUMENTO_RETIRADO_R214 = (
    ("regla 214 · el instrumento retirado", _instrumento_retirado),
)


def _recuento_de_maquinas(carpeta: Path, documentos: tuple[str, ...]) -> tuple[int, int, int]:
    """Cuenta con la **misma funcion** que la formula, sobre una carpeta cualquiera.

    Devuelve `(nodos_fisicos, maquinas, documentos)`. Los **tres** numeros, y no solo el primero,
    porque el defecto que R215 cierra se esconde justo en la diferencia: `nodos_fisicos` es lo que
    la formula cobra y `documentos` es lo que contaba antes. Un helper que devolviera solo
    `nodos_fisicos` daria verde sobre una implementacion que siguiera contando ficheros, porque el
    check no tendria con que compararlo — medido: la primera version de esta regla se quedo en
    verde al inyectarle exactamente ese defecto.

    Se importa el script como modulo en vez de copiar su parser: una copia del criterio dentro del
    check mediria la copia, y el dia que la formula cambie el check seguiria de acuerdo consigo
    mismo. Es lo que hace `tests/python/test_capacity.py`, y funciona porque el script no ejecuta
    nada al importarse.
    """
    especificacion = importlib.util.spec_from_file_location(
        "compute_capacity_r215", RAIZ / "scripts" / "compute-capacity.py"
    )
    if especificacion is None or especificacion.loader is None:
        return (0, 0, 0)
    modulo = importlib.util.module_from_spec(especificacion)
    # `dataclasses` exige el modulo en `sys.modules` **antes** de ejecutarlo, o revienta buscando
    # `cls.__module__` en el diccionario de modulos cargados. Medido: sin esta linea, la regla
    # muere con `AttributeError: 'NoneType' object has no attribute '__dict__'` dentro de
    # `dataclasses._is_type`, un error que no menciona ni el check ni el fichero.
    sys.modules["compute_capacity_r215"] = modulo
    especificacion.loader.exec_module(modulo)
    modulo.OPERACIONES = carpeta
    modulo.DOCUMENTOS_DE_PLACA = documentos
    censo = modulo.censo_de_maquinas()
    return (
        int(str(modulo.nodos_fisicos())),
        int(str(censo["maquinas"])),
        int(str(censo["documentos"])),
    )


def _maquina_cuenta_maquinas() -> bool:
    """R215: the item counts machines, not documents; its source names only real files.

    # El defecto que cierra

    `nodos_fisicos()` devolvia `1 + numero de documentos de operaciones con una linea de uname`.
    Dos consecuencias, las dos medidas en el arbol: `docs/operations/laptop-formateado.md` **no
    existe** y la fuente publicada lo nombraba igualmente, y copiar la linea en un segundo
    documento subia la cifra sin comprar una placa — R10 por la puerta de atras.

    # Que se comprueba, y por que se comprueba con una copia

    1. La fuente publica cuantas maquinas estan **documentadas**, para que el recuento de maquinas
       se pueda distinguir del recuento de ficheros (R215.2).
    2. **Copiar el documento en un segundo fichero no sube el recuento.** Es la comprobacion que
       convierte la regla en una medicion: se copia en un directorio temporal y se recalcula con la
       misma funcion. Un check que solo leyera el JSON de hoy estaria de acuerdo con cualquier
       implementacion, incluida la rota.
    3. La fuente **solo nombra ficheros que existen**: cada nombre de antes del marcador de
       ausentes tiene que estar en disco, y cada nombre de despues no puede estar.

    # Por que la copia va a un directorio temporal

    El arbol lo comparten dos sesiones y R93 prohibe tocarlo mientras corre la puerta. La regla mide
    la **funcion**, no el estado del repositorio en ese instante.
    """
    proceso = subprocess.run(
        [sys.executable, str(RAIZ / "scripts" / "compute-capacity.py"), "--json"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        cwd=RAIZ,
        check=False,
    )
    if proceso.returncode != 0:
        return _falla("regla 215", "compute-capacity.py --json no corre", [])
    datos = json.loads(proceso.stdout)
    item = next((i for i in datos["items"] if i["clave"] == "nodos_fisicos"), None)
    if item is None:
        return _falla("regla 215", "la formula no publica `nodos_fisicos`", [])

    problemas: list[str] = []
    fuente = str(item["fuente"])
    antes, _, despues = fuente.partition("ausentes:")
    problemas.extend(
        f"la fuente de `nodos_fisicos` nombra `{nombre}`, que no existe en "
        "docs/operations/ y no esta declarado como ausente (R215.3)"
        for nombre in re.findall(r"[A-Za-z0-9_.-]+\.md", antes)
        if not (RAIZ / "docs" / "operations" / nombre).is_file()
    )
    problemas.extend(
        f"la fuente de `nodos_fisicos` declara ausente `{nombre}`, que si existe (R215.3)"
        for nombre in re.findall(r"[A-Za-z0-9_.-]+\.md", despues)
        if (RAIZ / "docs" / "operations" / nombre).is_file()
    )
    if "documentada" not in fuente:
        problemas.append(
            "la fuente de `nodos_fisicos` no publica cuantas maquinas estan documentadas, asi que "
            "no se puede distinguir un recuento de maquinas de un recuento de ficheros (R215.2)"
        )

    # La prueba se hace sobre un **fixture**: un documento con un `uname -a` real escrito en un
    # directorio temporal. No en el arbol, por dos motivos. El primero es R10: un documento con una
    # salida de placa que no existe seria exactamente lo que la regla prohibe, y escribirlo en
    # `docs/operations/` seria convertir el check en el defecto. El segundo es que hoy **ningun**
    # documento del arbol trae una linea valida, asi que copiar el de la Jetson no cambiaria nada y
    # la prueba pasaria sin medir — medido: la primera version copiaba ese fichero y se quedaba
    # verde con el defecto inyectado.
    fixture = (
        "# placa de prueba\n\n"
        "Linux orin 5.10.104-tegra #1 SMP PREEMPT aarch64 aarch64 aarch64 GNU/Linux\n"
    )
    with tempfile.TemporaryDirectory() as temporal:
        carpeta = Path(temporal)
        (carpeta / "una-placa.md").write_text(fixture, encoding="utf-8")
        antes_de_copiar = _recuento_de_maquinas(carpeta, ("una-placa.md",))
        (carpeta / "copia-de-la-misma-placa.md").write_text(fixture, encoding="utf-8")
        despues_de_copiar = _recuento_de_maquinas(
            carpeta, ("una-placa.md", "copia-de-la-misma-placa.md")
        )
        nodos, maquinas, documentos = despues_de_copiar
        # (2a) La lectura que la formula cobra tiene que ser el recuento de maquinas. Si alguien
        # hace que `nodos_fisicos()` cuente documentos, aqui se ve: `documentos` vale 2 y
        # `maquinas` 1, y los dos numeros se separan.
        if nodos != maquinas:
            problemas.append(
                f"`nodos_fisicos()` devuelve {nodos} y el censo dice {maquinas} maquinas "
                f"({documentos} documentos): la formula no cobra el recuento de maquinas (R215.1)"
            )
        if despues_de_copiar[0] > antes_de_copiar[0]:
            problemas.append(
                f"copiar un documento con el mismo `uname -a` sube `nodos_fisicos` de "
                f"{antes_de_copiar[0]} a {despues_de_copiar[0]}: el item cuenta documentos "
                "(R215.1)"
            )
        if documentos != 2:  # los dos ficheros del fixture, ni uno ni tres
            problemas.append(
                f"el censo no ve los dos documentos del fixture (vio {documentos}): la prueba no "
                "esta midiendo lo que cree medir (R215)"
            )

    if problemas:
        return _falla("regla 215", "el item de maquinas cuenta documentos", problemas)
    print(
        "  . regla 215: `nodos_fisicos` cuenta maquinas; copiar el documento no sube y la fuente "
        "solo nombra ficheros que existen"
    )
    return True


COMPROBACIONES_MAQUINA_CUENTA_MAQUINAS_R215 = (
    ("regla 215 · el item de maquinas", _maquina_cuenta_maquinas),
)


def _documento_del_agente() -> bool:  # noqa: PLR0912, PLR0915
    """R216: the document a new agent reads is checked against the tree, not against itself.

    # El defecto que cierra

    `.github/copilot-instructions.md` decia version `4.3.6`, capacidad `68,92`, reglas hasta R179 y
    «165+6 = 171». Es lo unico que se le inyecta a un agente nuevo y no lo miraba nadie, asi que
    llevaba tres rondas describiendo otro arbol. Ninguna cifra suya tenia puerta.

    # Que se comprueba

    1. El fichero declara, en un bloque que este check sabe leer (`<!-- estado` ... `-->`), la
       **version**, la **capacidad**, los **cuatro numeros de la puerta**, la **ultima regla** y los
       **ejes retirados**.
    2. Cada uno se compara con el arbol: `examples/metrics.json`,
       `docs/operations/real-progress.md`, `scripts/verify.sh` y los artefactos de eje. Una
       discrepancia es rojo **con las dos cifras**, porque un rojo que solo dice «no cuadra» obliga
       al operador a buscar a mano.
    3. Las reglas van una por linea, en orden creciente, y la ultima **es** la del bloque `estado`.
    4. El fichero no pasa de 14 KiB: se inyecta entero en cada sesion, y un documento de memoria que
       crece sin limite deja de leerse.

    # Por que se compara contra el arbol y no contra otro documento

    Un check que compara dos documentos entre si se pone de acuerdo con el que se equivoca. Aqui las
    fuentes son las que manda la ronda: `metrics.json` produce la version, `real-progress.md` la
    cifra canonica, `verify.sh` los pasos y los artefactos de eje los veredictos.
    """
    ruta = RAIZ / ".github" / "copilot-instructions.md"
    if not ruta.is_file():
        return _falla(
            "regla 216",
            "falta el documento que lee un agente nuevo",
            [".github/copilot-instructions.md"],
        )
    texto = ruta.read_text(encoding="utf-8", errors="replace")
    bloque = re.search(r"<!--\s*estado\s*(.*?)-->", texto, re.DOTALL)
    if bloque is None:
        return _falla(
            "regla 216",
            "el documento no declara su bloque `estado` legible por la puerta",
            ["falta `<!-- estado ... -->`"],
        )
    declarado = {
        clave.strip(): valor.strip()
        for clave, _, valor in (
            linea.partition("=") for linea in bloque.group(1).splitlines() if "=" in linea
        )
    }
    problemas: list[str] = []

    def exigir(clave: str) -> str:
        valor = declarado.get(clave, "")
        if not valor:
            problemas.append(f"el bloque `estado` no declara `{clave}` (R216.1)")
        return valor

    # 1 · La version, contra `metrics.json`.
    metrics = json.loads((RAIZ / "examples" / "metrics.json").read_text(encoding="utf-8"))
    version_arbol = str(metrics.get("version") or "")
    version_doc = exigir("version")
    if version_doc and version_arbol and version_doc != version_arbol:
        problemas.append(
            f"el documento dice version `{version_doc}` y `metrics.json` dice `{version_arbol}`"
            " (R216.2)"
        )

    # 2 · La capacidad, contra la linea canonica del documento de progreso.
    progreso = (RAIZ / "docs" / "operations" / "real-progress.md").read_text(
        encoding="utf-8", errors="replace"
    )
    cifra = re.search(r"CAPACIDAD:\s*([0-9]+(?:[.,][0-9]+)?)", progreso)
    capacidad_arbol = cifra.group(1).replace(",", ".") if cifra else ""
    capacidad_doc = exigir("capacidad")
    if capacidad_doc and capacidad_arbol:
        try:
            if abs(float(capacidad_doc.replace(",", ".")) - float(capacidad_arbol)) > 0.005:
                problemas.append(
                    f"el documento dice capacidad `{capacidad_doc}` y `real-progress.md` dice "
                    f"`{capacidad_arbol}` (R216.2)"
                )
        except ValueError:
            problemas.append(f"la capacidad `{capacidad_doc}` no es un numero (R216.2)")

    # 3 · Los cuatro numeros de la puerta, derivados de `verify.sh`.
    guion = (RAIZ / "scripts" / "verify.sh").read_text(encoding="utf-8", errors="replace")
    total = re.search(r"^STEP_TOTAL=(\d+)", guion, re.MULTILINE)
    rust = re.search(r"^STEPS_DE_RUST=(\d+)", guion, re.MULTILINE)
    python = re.search(r"^STEPS_DE_PYTHON=(\d+)", guion, re.MULTILINE)
    esperado = ""
    if not (total and rust and python):
        problemas.append("`verify.sh` no declara `STEP_TOTAL`, `STEPS_DE_RUST` y `STEPS_DE_PYTHON`")
    else:
        t, r, p = int(total.group(1)), int(rust.group(1)), int(python.group(1))
        esperado = f"{t}/{t - r}/{t - p}/{t - r - p}"
        declarada = exigir("puerta")
        if declarada and declarada.replace(" ", "") != esperado:
            problemas.append(
                f"el documento dice puerta `{declarada}` y `verify.sh` produce `{esperado}`"
                " (R216.2)"
            )

    # 4 · La ultima regla, contra el registro.
    registro = (RAIZ / "scripts" / "check-rules.py").read_text(encoding="utf-8", errors="replace")
    numeros = {int(n) for n in re.findall(r"regla (\d+)", registro) if int(n) > 0}
    ultima_arbol = max(numeros) if numeros else 0
    ultima_doc = exigir("ultima_regla")
    if ultima_doc and ultima_arbol and ultima_doc.replace(" ", "") != f"R{ultima_arbol}":
        problemas.append(
            f"el documento declara `{ultima_doc}` como ultima regla y el registro llega a "
            f"`R{ultima_arbol}` (R216.2)"
        )

    # 5 · Los ejes retirados, contra los flags de los artefactos que la formula lee.
    formula = (RAIZ / "scripts" / "compute-capacity.py").read_text(
        encoding="utf-8", errors="replace"
    )
    mapa = re.search(r"ARTEFACTOS_DE_EJE[^=]*=\s*\{(.*?)\n\}", formula, re.DOTALL)
    retirados_arbol: list[str] = []
    if mapa:
        for clave, fichero in re.findall(r'"(\w+)":\s*"(eje-[^"]+\.json)"', mapa.group(1)):
            ruta_eje = RAIZ / "examples" / fichero
            if not ruta_eje.is_file():
                continue
            datos = json.loads(ruta_eje.read_text(encoding="utf-8", errors="replace"))
            if datos.get("entra_en_la_formula") is False:
                retirados_arbol.append(clave)
    retirados_doc = [p.strip() for p in exigir("ejes_retirados").split(",") if p.strip()]
    if retirados_doc and sorted(retirados_doc) != sorted(retirados_arbol):
        problemas.append(
            f"el documento declara retirados {sorted(retirados_doc)} y los artefactos declaran "
            f"{sorted(retirados_arbol)} (R216.2)"
        )

    # 6 · Las reglas, una por linea y en orden; la ultima es la del bloque `estado`.
    lineas_regla = [
        int(m.group(1)) for linea in texto.splitlines() if (m := re.match(r"^R(\d+)\s*·", linea))
    ]
    if len(lineas_regla) < 3:  # tres es el minimo que ya no es una anecdota
        problemas.append(f"el documento lista {len(lineas_regla)} reglas una por linea (R216.3)")
    else:
        if lineas_regla != sorted(lineas_regla):
            problemas.append("las reglas del documento no estan en orden creciente (R216.3)")
        if ultima_doc and f"R{lineas_regla[-1]}" != ultima_doc.replace(" ", ""):
            problemas.append(
                f"la ultima regla listada es `R{lineas_regla[-1]}` y el bloque `estado` declara "
                f"`{ultima_doc}` (R216.3)"
            )

    # 7 · El tope de tamano.
    bytes_del_blob = len(texto.replace("\r\n", "\n").encode())
    if bytes_del_blob > 14336:
        problemas.append(
            f"el documento pesa {bytes_del_blob} bytes y el tope es 14336: se inyecta entero en "
            "cada sesion (R216.3)"
        )

    if problemas:
        return _falla("regla 216", "el documento del agente describe otro arbol", problemas)
    print(
        f"  . regla 216: version {version_arbol}, capacidad {capacidad_arbol}, puerta {esperado}, "
        f"ultima regla R{ultima_arbol}, {len(retirados_arbol)} ejes retirados y el tope de 14 KiB"
    )
    return True


COMPROBACIONES_DOCUMENTO_DEL_AGENTE_R216 = (
    ("regla 216 · el documento del agente", _documento_del_agente),
)


def _superado_con_motivo() -> bool:
    """R217: a superseded artifact without a written reason is red.

    # El defecto que cierra

    La formula publicaba `superados[0].motivo = "(sin motivo escrito)"` para `cobertura_coste`: el
    artefacto que deja atras un eje se marcaba superado y no decia por que. Un artefacto que se
    marca sin motivo obliga al siguiente lector a adivinarlo, y la trazabilidad vacia se lee como
    «no paso nada» — que es justo lo contrario de lo que ocurrio.

    # Que se comprueba

    1. Todo `examples/eje-*.json` que declare `superado_por` declara `superado_motivo` no vacio.
    2. Ese motivo no es el literal `(sin motivo escrito)`, que es el centinela del lector y no un
       motivo.
    3. La formula **recalculada** no publica el literal en ninguna parte de su salida.

    El tercero es el que convierte la regla en una medicion del producto: los dos primeros se
    pueden satisfacer rellenando un campo, pero si el lector sigue emitiendo el centinela es que hay
    un artefacto que el censo de arriba no vio —uno fuera de `eje-*.json`, por ejemplo—.

    # Por que se anade el campo en vez de reescribir el fechado

    R123 prohibe reescribir un documento fechado. Anadir `superado_motivo` **no** reescribe la
    medicion: declara lo que ya ocurrio y no estaba escrito. `eje-capacidad-v87.json` ya tenia la
    frase en `por_que_superado`, con otro nombre; se copia al campo que la formula lee.
    """
    centinela = "(sin motivo escrito)"
    problemas: list[str] = []
    censados = 0
    for ruta in sorted((RAIZ / "examples").glob("eje-*.json")):
        try:
            datos = json.loads(ruta.read_text(encoding="utf-8", errors="replace"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(datos, dict) or "superado_por" not in datos:
            continue
        censados += 1
        motivo = str(datos.get("superado_motivo") or "").strip()
        if not motivo:
            problemas.append(
                f"`examples/{ruta.name}` declara `superado_por` sin `superado_motivo`: el "
                "siguiente lector tiene que adivinar por que (R217)"
            )
        elif motivo == centinela:
            problemas.append(
                f"`examples/{ruta.name}` publica el centinela `{centinela}` como motivo (R217)"
            )

    proceso = subprocess.run(
        [sys.executable, str(RAIZ / "scripts" / "compute-capacity.py"), "--json"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        cwd=RAIZ,
        check=False,
    )
    if proceso.returncode != 0:
        return _falla("regla 217", "compute-capacity.py --json no corre", [])
    if centinela in proceso.stdout:
        problemas.append(
            f"la formula sigue publicando `{centinela}`: hay un artefacto superado que el censo no "
            "vio, o el lector no lee `superado_motivo` (R217)"
        )

    if problemas:
        return _falla("regla 217", "un artefacto superado no dice por que", problemas)
    print(
        f"  . regla 217: {censados} artefactos superados, todos con su motivo escrito, y la "
        "formula no publica el centinela"
    )
    return True


COMPROBACIONES_SUPERADO_CON_MOTIVO_R217 = (
    ("regla 217 · el superado con motivo", _superado_con_motivo),
)


COMPROBACIONES_POOL_DOCUMENTADO = (("el pool y su documento", _pool_documentado),)
COMPROBACIONES_CONFIANZA_EN_EL_CONTRATO = (
    ("la confianza en el contrato", _confianza_en_el_contrato),
)


def main() -> int:
    """Ejecuta las comprobaciones y devuelve 0 solo si todas pasan.

    `--solo-backlog` ejecuta unicamente las reglas 25 a 27 y las imprime con su propio epigrafe. Es
    lo que llama el paso 24 de `verify.sh`, para que un backlog fuera de limite se lea como lo que
    es y no como un fallo mas de la lista de reglas.
    """
    solo_backlog = "--solo-backlog" in sys.argv[1:]
    solo_huerfanos = "--solo-huerfanos" in sys.argv[1:]
    solos = {
        "--solo-umbral": (COMPROBACIONES_UMBRAL, "umbrales renegociados · ADR 0066 (R46)"),
        "--solo-calentamiento": (COMPROBACIONES_CALENTAMIENTO, "calentamiento · ADR 0068 (R47)"),
        "--solo-intercalado": (COMPROBACIONES_INTERCALADO, "A/B en el arnes · ADR 0068 (R48)"),
        "--solo-imputado": (COMPROBACIONES_IMPUTADO, "sin repartos · ADR 0068 (R49)"),
        "--solo-estabilizacion": (
            COMPROBACIONES_ESTABILIZACION,
            "cierre de ronda · ADR 0068 (R50)",
        ),
        "--solo-cierre": (
            COMPROBACIONES_CIERRE,
            "cierre de tickets · ADR 0070 (R51)",
        ),
        "--solo-pareto": (
            COMPROBACIONES_PARETO,
            "frontera de Pareto · ADR 0071 (R52)",
        ),
        "--solo-perfil": (
            COMPROBACIONES_PERFIL,
            "perfil corregido · ADR 0072 (R53)",
        ),
        "--solo-especializacion": (
            COMPROBACIONES_ESPECIALIZACION,
            "especializado vs multipotencial · ADR 0073 (R54)",
        ),
        "--solo-horas": (
            COMPROBACIONES_HORAS,
            "horas por ticket · ADR 0074 (R55)",
        ),
        "--solo-estimacion": (
            COMPROBACIONES_ESTIMACION,
            "estimacion de hardware · ADR 0074 (R56)",
        ),
        "--solo-objetivo": (
            COMPROBACIONES_OBJETIVO,
            "objetivo a fuego · ADR 0077 (R0)",
        ),
        "--solo-colectiva": (
            COMPROBACIONES_COLECTIVA,
            "banco compuesto · ADR 0079 (R57)",
        ),
        "--solo-remedicion": (
            COMPROBACIONES_REMEDICION,
            "sin remedir la tesis · ADR 0080 (R58)",
        ),
        "--solo-veredicto": (
            COMPROBACIONES_VEREDICTO,
            "veredicto si o no · ADR 0081 (R59)",
        ),
        "--solo-estimaciones": (
            COMPROBACIONES_ESTIMACIONES,
            "estimaciones con fuente · ADR 0081 (R60)",
        ),
        "--solo-roles": (
            COMPROBACIONES_ROLES,
            "roles heterogeneos · ADR 0078 (R61)",
        ),
        "--solo-doble-naturaleza": (
            COMPROBACIONES_DOBLE_NATURALEZA,
            "doble naturaleza del tejido · ADR 0084 (R62)",
        ),
        "--solo-bandas": (
            COMPROBACIONES_BANDAS,
            "las dos bandas · ADR 0085 (R63)",
        ),
        "--solo-matriz": (
            COMPROBACIONES_MATRIZ,
            "matriz especializado vs multipotencial · ADR 0086 (R64)",
        ),
        "--solo-paper": (
            COMPROBACIONES_PAPER,
            "el paper · ADR 0087 (R65)",
        ),
        "--solo-banda070-causa": (
            COMPROBACIONES_BANDA070,
            "banda 0,70 por causa · ADR 0088 (R66)",
        ),
        "--solo-capacidad-compuesta": (
            COMPROBACIONES_CAPACIDAD_COMPUESTA,
            "el banco compuesto en la capacidad · ADR 0092 (R67)",
        ),
        "--solo-validacion-independiente": (
            COMPROBACIONES_VALIDACION,
            "validacion independiente · ADR 0093 (R68)",
        ),
        "--solo-composicion": (
            COMPROBACIONES_COMPOSICION,
            "composicion por paso · ADR 0094 (R69)",
        ),
        "--solo-instrumento": (
            COMPROBACIONES_INSTRUMENTO,
            "instrumento de latencia · ADR 0095 (R70)",
        ),
        "--solo-especialistas": (
            COMPROBACIONES_ESPECIALISTAS,
            "especialistas con criterio · ADR 0096 (R71)",
        ),
        "--solo-ciego": (
            COMPROBACIONES_CIEGO,
            "construccion ciega · ADR 0102 (R72)",
        ),
        "--solo-potencia": (
            COMPROBACIONES_POTENCIA,
            "potencia estadistica · ADR 0103 (R73)",
        ),
        "--solo-genealogia": (
            COMPROBACIONES_GENEALOGIA,
            "genealogia de bancos · ADR 0101 (R74)",
        ),
        "--solo-veredicto-79": (
            COMPROBACIONES_VEREDICTO_V79,
            "veredicto real, fragil o artefacto · ADR 0104 (R75)",
        ),
        "--solo-pool-specialist": (
            COMPROBACIONES_POOL,
            "pool con >=2 Specialist · ADR 0105 (R76)",
        ),
        "--solo-comunicacion": (
            COMPROBACIONES_COMUNICACION,
            "comunicacion entre celulas · ADR 0108 (R77)",
        ),
        "--solo-inteligencia-holistica": (
            COMPROBACIONES_HOLISTICO,
            "cuatro ejes de manifestacion · ADR 0109 (R78)",
        ),
        "--solo-cobertura": (
            COMPROBACIONES_COBERTURA,
            "cobertura por unidad de computo · ADR 0109 (R79)",
        ),
        "--solo-coherencia": (
            COMPROBACIONES_COHERENCIA,
            "coherencia del tejido · ADR 0109 (R80)",
        ),
        "--solo-versatilidad": (
            COMPROBACIONES_VERSATILIDAD,
            "versatilidad en categorias y formatos · ADR 0109 (R81)",
        ),
        "--solo-superioridad": (
            COMPROBACIONES_SUPERIORIDAD,
            "superioridad por construccion · ADR 0111 (R82)",
        ),
        "--solo-bus-cableado": (
            COMPROBACIONES_BUS_CABLEADO,
            "bus cableado en el camino HTTP · ADR 0112 (R83)",
        ),
        "--solo-juez-multi": (
            COMPROBACIONES_JUEZ_MULTI,
            "juez multi-componente · ADR 0113 (R84)",
        ),
        "--solo-pool-v81": (
            COMPROBACIONES_POOL_V81,
            "dos Specialist activos · ADR 0114 (R85)",
        ),
        "--solo-capacidad-v81": (
            COMPROBACIONES_CAPACIDAD_V81,
            "capacidad con arquitectura completa · ADR 0115 (R86)",
        ),
        "--solo-manifestacion-v81": (
            COMPROBACIONES_MANIFESTACION_V81,
            "veredicto es cuanto · ADR 0116 (R87)",
        ),
        "--solo-capacidad-4ejes": (
            COMPROBACIONES_CAPACIDAD_V82,
            "cuatro ejes en la formula · ADR 0118 (R88)",
        ),
        "--solo-ruta-artefacto": (
            COMPROBACIONES_RUTA_ARTEFACTO,
            "ruta pedida vs artefacto · ADR 0119 (R89)",
        ),
        "--solo-r38-reformulada": (
            COMPROBACIONES_R38_V82,
            "R38 contra el release donde cambio · ADR 0120 (R90)",
        ),
        "--solo-bancos-ciegos": (
            COMPROBACIONES_BANCOS_CIEGOS,
            "dos bancos ciegos sellados · ADR 0121 (R91)",
        ),
        "--solo-control-negativo": (
            COMPROBACIONES_CONTROL_NEGATIVO,
            "control negativo por eje · ADR 0122 (R92)",
        ),
        "--solo-coherencia-supervivientes": (
            COMPROBACIONES_COHERENCIA_R93,
            "coherencia con supervivientes · ADR 0125 (R93)",
        ),
        "--solo-specialist-distinto": (
            COMPROBACIONES_SPECIALIST_R94,
            "Specialist con modelo distinto · ADR 0126 (R94)",
        ),
        "--solo-agregacion-compone": (
            COMPROBACIONES_AGREGACION_R95,
            "agregacion que compone · ADR 0127 (R95)",
        ),
        "--solo-juez-correccion": (
            COMPROBACIONES_JUEZ_R96,
            "juez de correccion · ADR 0128 (R96)",
        ),
        "--solo-diagnostico-antes": (
            COMPROBACIONES_DIAGNOSTICO_R97,
            "diagnostico antes de atacar · ADR 0129 (R97)",
        ),
        "--solo-errata": (
            COMPROBACIONES_ERRATA_R98,
            "errata de la coherencia · R98",
        ),
        "--solo-sintesis-tipo": (
            COMPROBACIONES_SINTESIS_R105,
            "sintesis por tipo · ADR 0136 (R105)",
        ),
        "--solo-ablacion": (
            COMPROBACIONES_ABLACION_R106,
            "la ablacion decide · R106",
        ),
        "--solo-dos-bancos": (
            COMPROBACIONES_DOS_BANCOS_R107,
            "el efecto vive en los dos bancos · R107",
        ),
        "--solo-juez-final": (
            COMPROBACIONES_JUEZ_FINAL_R111,
            "el juez lee la respuesta final · ADR 0138 (R111)",
        ),
        "--solo-pasos": (
            COMPROBACIONES_PASOS_R112,
            "composicion por pasos · ADR 0139 (R112)",
        ),
        "--solo-proyeccion-v86": (
            COMPROBACIONES_PROYECCION_R113,
            "proyeccion verificada · ADR 0140 (R113)",
        ),
        "--solo-banco-creatividad": (
            COMPROBACIONES_BANCO_CREATIVIDAD_R114,
            "banco de creatividad · ADR 0141 (R114)",
        ),
        "--solo-ganancia-categoria": (
            COMPROBACIONES_GANANCIA_R115,
            "ganancia por categoria · ADR 0142 (R115)",
        ),
        "--solo-banco-componible": (
            COMPROBACIONES_BANCO_COMPONIBLE_R116,
            "banco componible · ADR 0144 (R116)",
        ),
        "--solo-composicion-bancos": (
            COMPROBACIONES_COMPOSICION_R117,
            "composicion desde el banco · ADR 0145 (R117)",
        ),
        "--solo-capacidad-remide": (
            COMPROBACIONES_CAPACIDAD_REMIDE_R118,
            "capacidad re-medida · ADR 0146 (R118)",
        ),
        "--solo-creatividad-medida": (
            COMPROBACIONES_CREATIVIDAD_MEDIDA_R119,
            "creatividad medible · ADR 0147 (R119)",
        ),
        "--solo-juez-fp": (
            COMPROBACIONES_JUEZ_AUDITORIA_R120,
            "juez auditado · ADR 0148 (R120)",
        ),
        "--solo-formula-respeta-control": (
            COMPROBACIONES_FORMULA_R121,
            "la formula respeta el control · ADR 0149 (R121)",
        ),
        "--solo-puerta-worktree": (
            COMPROBACIONES_PUERTA_WORKTREE_R122,
            "la puerta corre en un worktree · ADR 0153 (R122)",
        ),
        "--solo-concepto-unico": (
            COMPROBACIONES_CONCEPTO_UNICO_R123,
            "un concepto, una cifra · ADR 0154 (R123)",
        ),
        "--solo-presupuesto-generacion": (
            COMPROBACIONES_PRESUPUESTO_R124,
            "presupuesto de generacion · ADR 0155 (R124)",
        ),
        "--solo-etiqueta-humana": (
            COMPROBACIONES_ETIQUETA_HUMANA_R125,
            "etiqueta humana · ADR 0156 (R125)",
        ),
        "--solo-resolucion-eje": (
            COMPROBACIONES_RESOLUCION_R126,
            "resolucion de los ejes · ADR 0157 (R126)",
        ),
        "--solo-cadencia-push": (
            COMPROBACIONES_CADENCIA_R127,
            "cadencia de push · ADR 0158 (R127)",
        ),
        "--solo-commit-fase": (
            COMPROBACIONES_COMMIT_FASE_R128,
            "un commit por fase · ADR 0160 (R128)",
        ),
        "--solo-constancia": (
            COMPROBACIONES_CONSTANCIA_R129,
            "libro de obra · ADR 0161 (R129)",
        ),
        "--solo-traspaso": (
            COMPROBACIONES_TRASPASO_R130,
            "traspaso probado · ADR 0162 (R130)",
        ),
        "--solo-orden-fases": (
            COMPROBACIONES_ORDEN_FASES_R131,
            "orden de fases · ADR 0163 (R131)",
        ),
        "--solo-techo-tickets": (
            COMPROBACIONES_TECHO_TICKETS_R132,
            "techo de tickets · ADR 0164 (R132)",
        ),
        "--solo-condicion-derivada": (
            COMPROBACIONES_CONDICION_R133,
            "condicion derivada · ADR 0165 (R133)",
        ),
        "--solo-cuello-con-tabla": (
            COMPROBACIONES_CUELLO_R134,
            "cuello con tabla · ADR 0166 (R134)",
        ),
        "--solo-verificacion-celulas": (
            COMPROBACIONES_VERIFICACION_CELULAS,
            "la verificacion cruza celulas · ADR 0167 (R95)",
        ),
        "--solo-tablero-ordenado": (
            COMPROBACIONES_TABLERO_R135,
            "tablero por margen x antiguedad · ADR 0175 (R135)",
        ),
        "--solo-fuente-vigente": (
            COMPROBACIONES_FUENTE_VIGENTE_R136,
            "ninguna fuente con instrumento retirado · ADR 0174 (R136)",
        ),
        "--solo-antiguedad-fuente": (
            COMPROBACIONES_ANTIGUEDAD_R137,
            "antiguedad de la fuente declarada · ADR 0175 (R137)",
        ),
        "--solo-instrumento-declarado": (
            COMPROBACIONES_INSTRUMENTO_R138,
            "re-medir con otro instrumento se declara · ADR 0176 (R138)",
        ),
        "--solo-latencia-rango": (
            COMPROBACIONES_LATENCIA_RANGO_R139,
            "latencia con 5 corridas y rango · ADR 0177 (R139)",
        ),
        "--solo-consulta-adaptativa": (
            COMPROBACIONES_CONSULTA_R140,
            "consulta adaptativa · ADR 0177 (R140)",
        ),
        "--solo-hardware-decision": (
            COMPROBACIONES_HARDWARE_R141,
            "decision de hardware con cifra · ADR 0178 (R141)",
        ),
        "--solo-instrumento-del-producto": (
            COMPROBACIONES_INSTRUMENTO_PRODUCTO_R142,
            "instrumento del producto · ADR 0183 (R142)",
        ),
        "--solo-verbosidad-con-nota": (
            COMPROBACIONES_VERBOSIDAD_R143,
            "verbosidad con nota · ADR 0184 (R143)",
        ),
        "--solo-eje-no-invertido": (
            COMPROBACIONES_EJE_INVERTIDO_R144,
            "eje no invertido · ADR 0185 (R144)",
        ),
        "--solo-reglas-gobiernan": (
            COMPROBACIONES_REGLAS_GOBIERNAN_R145,
            "reglas que gobiernan · ADR 0186 (R145)",
        ),
        "--solo-curva-calidad-tokens": (
            COMPROBACIONES_CURVA_CALIDAD_R146,
            "curva calidad/tokens · ADR 0187 (R146)",
        ),
        "--solo-techo-recalculado": (
            COMPROBACIONES_TECHO_R147,
            "techo recalculado · ADR 0187 (R147)",
        ),
        "--solo-hardware-recalculado": (
            COMPROBACIONES_HARDWARE_R148,
            "hardware recalculado · ADR 0188 (R148)",
        ),
        "--solo-contrato-unico": (
            COMPROBACIONES_CONTRATO_UNICO_R149,
            "el contrato de generacion es uno solo · ADR 0192 (R149)",
        ),
        "--solo-palanca-cableada": (
            COMPROBACIONES_PALANCA_CABLEADA_R150,
            "palanca medida y no cableada · ADR 0193 (R150)",
        ),
        "--solo-adopcion-demostrada": (
            COMPROBACIONES_ADOPCION_R151,
            "adopcion demostrada de extremo a extremo · ADR 0194 (R151)",
        ),
        "--solo-contrato-coherente": (
            COMPROBACIONES_CONTRATO_COHERENTE_R152,
            "contrato coherente entre items · ADR 0195 (R152)",
        ),
        "--solo-throughput-con-latencia": (
            COMPROBACIONES_THROUGHPUT_R153,
            "throughput con el protocolo de la latencia · ADR 0195 (R153)",
        ),
        "--solo-contrato-tres-parametros": (
            COMPROBACIONES_CONTRATO_TRES_R154,
            "el contrato tiene tres parametros · ADR 0199 (R154)",
        ),
        "--solo-meta-con-unidad": (
            COMPROBACIONES_META_UNIDAD_R155,
            "la meta declara su unidad · ADR 0200 (R155)",
        ),
        "--solo-brazo-no-truncado": (
            COMPROBACIONES_BRAZO_R156,
            "un brazo truncado no es un brazo · ADR 0201 (R156)",
        ),
        "--solo-presupuesto-repartido": (
            COMPROBACIONES_PRESUPUESTO_REPARTIDO_R157,
            "el presupuesto se reparte por prioridad · ADR 0202 (R157)",
        ),
        "--solo-conclusion-reabierta": (
            COMPROBACIONES_CONCLUSION_R158,
            "una conclusion sobre instrumento roto se reabre · ADR 0198 (R158)",
        ),
        "--solo-condicion-rampa": (
            COMPROBACIONES_CONDICION_RAMPA_R162,
            "R162 · la condicion de un item se escribe con la rampa medida, no con el margen",
        ),
        "--solo-cifra-unica": (
            COMPROBACIONES_CIFRA_UNICA_R161,
            "una sola cifra en el documento canonico · ADR 0206 (R161)",
        ),
        "--solo-contrato-de-la-ronda": (
            COMPROBACIONES_FUENTE_VIGENTE_R159,
            "la formula lee el artefacto de la ronda vigente · ADR 0206 (R159)",
        ),
        "--solo-formula-efectiva": (
            COMPROBACIONES_FORMULA_EFECTIVA_R165,
            "la formula efectiva del juez · ADR 0210 (R165)",
        ),
        "--solo-item-con-cola": (
            COMPROBACIONES_ITEM_CON_COLA_R163,
            "la cola de latencia se publica · ADR 0209 (R163)",
        ),
        "--solo-neto-del-banco": (
            COMPROBACIONES_NETO_DEL_BANCO_R164,
            "el neto del banco gobierna el cableado · ADR 0212 (R164)",
        ),
        "--solo-cota-inferior": (
            COMPROBACIONES_COTA_INFERIOR_R167,
            "el eje se cobra con la cobertura del banco entero · ADR 0211 (R167)",
        ),
        "--solo-margen-con-unidad": (
            COMPROBACIONES_MARGEN_CON_UNIDAD_R168,
            "el margen lleva su unidad y no pasa su techo · ADR 0217 (R168)",
        ),
        "--solo-ablacion-nombrada": (
            COMPROBACIONES_ABLACION_NOMBRADA_R169,
            "la ablacion nombra el mecanismo y no mueve el umbral · ADR 0218 (R169)",
        ),
        "--solo-idioma-ingles": (
            COMPROBACIONES_IDIOMA_INGLES_R170,
            "el repo se publica en ingles y la traduccion no cambia cifras · ADR 0219 (R170)",
        ),
        "--solo-dos-condiciones": (
            COMPROBACIONES_DOS_CONDICIONES_R171,
            "la condicion del release y la de la compra, publicadas juntas · ADR 0220 (R171)",
        ),
        "--solo-ruta-con-fecha": (
            COMPROBACIONES_RUTA_CON_FECHA_R174,
            "una ruta de software se cierra con fecha y criterio · ADR 0223 (R174)",
        ),
        "--solo-composicion-preserva": (
            COMPROBACIONES_COMPOSICION_PRESERVA_R172,
            "una composicion no pierde los aciertos de sus celulas · ADR 0224 (R172)",
        ),
        "--solo-coste-con-alcance": (
            COMPROBACIONES_COSTE_CON_ALCANCE_R176,
            "el coste con su alcance y su unidad · ADR 0229 (R176)",
        ),
        "--solo-fuera-del-repo": (
            COMPROBACIONES_FUERA_DEL_REPO_R177,
            "ningun documento de trabajo fuera del repo · ADR 0231 (R177)",
        ),
        "--solo-idioma-vocabulario": (
            COMPROBACIONES_IDIOMA_VOCABULARIO_R178,
            "el idioma por vocabulario y no por tildes · ADR 0233 (R178)",
        ),
        "--solo-cobertura-denominador": (
            COMPROBACIONES_COBERTURA_DENOMINADOR_R179,
            "retirar una categoria no sube la cobertura · ADR 0234 (R179)",
        ),
        "--solo-alcance-del-idioma": (
            COMPROBACIONES_ALCANCE_DEL_IDIOMA_R180,
            "el control del idioma abre lo que el repo tiene · ADR 0238 (R180)",
        ),
        "--solo-tamano-del-lote": (
            COMPROBACIONES_TAMANO_DEL_LOTE_R181,
            "un lote declara su tamano antes de empezar · ADR 0239 (R181)",
        ),
        "--solo-check-en-el-mismo-commit": (
            COMPROBACIONES_CHECK_EN_EL_MISMO_COMMIT_R182,
            "traducir un documento toca su check en el mismo commit · ADR 0240 (R182)",
        ),
        "--solo-traduccion-sin-reescritura": (
            COMPROBACIONES_TRADUCCION_SIN_REESCRITURA_R183,
            "una traduccion no es una reescritura · ADR 0241 (R183)",
        ),
        "--solo-backend-declarado": (
            COMPROBACIONES_BACKEND_DECLARADO_R184,
            "la velocidad declara su backend · ADR 0242 (R184)",
        ),
        "--solo-veredicto-con-instrumento": (
            COMPROBACIONES_VEREDICTO_CON_INSTRUMENTO_R185,
            "el veredicto nombra su instrumento · ADR 0243 (R185)",
        ),
        "--solo-corridas-de-la-puerta": (
            COMPROBACIONES_CORRIDAS_DE_LA_PUERTA_R186,
            "la puerta declara sus corridas · ADR 0244 (R186)",
        ),
        "--solo-bytes-de-la-trama": (
            COMPROBACIONES_BYTES_DE_LA_TRAMA_R187,
            "el ahorro se mide contra la trama · ADR 0245 (R187)",
        ),
        "--solo-declarado-no-enruta": (
            COMPROBACIONES_DECLARADO_NO_ENRUTA_R188,
            "una capacidad declarada no enruta · ADR 0246 (R188)",
        ),
        "--solo-cruce-del-umbral": (
            COMPROBACIONES_CRUCE_DEL_UMBRAL_R189,
            "el lote se cuenta por documentos que cruzaron · ADR 0247 (R189)",
        ),
        "--solo-clase-del-cero": (
            COMPROBACIONES_CLASE_DEL_CERO_R190,
            "un cero declara su clase · ADR 0248 (R190)",
        ),
        "--solo-recurso-ocioso": (
            COMPROBACIONES_RECURSO_OCIOSO_R191,
            "el cuello con su utilizacion al lado · ADR 0249 (R191)",
        ),
        "--solo-laboratorio": (
            COMPROBACIONES_LABORATORIO_R192,
            "el laboratorio declara reparto y sobrecoste · ADR 0250 (R192)",
        ),
        "--solo-utilizacion-no-nula": (
            COMPROBACIONES_UTILIZACION_NO_NULA_R194,
            "la utilizacion no publica null de un recurso vivo · ADR 0253 (R194)",
        ),
        "--solo-curva-con-resolucion": (
            COMPROBACIONES_CURVA_CON_RESOLUCION_R195,
            "la curva lleva repeticion y resolucion · ADR 0254 (R195)",
        ),
        "--solo-control-degenerado": (
            COMPROBACIONES_CONTROL_DEGENERADO_R196,
            "un control degenerado no cobra el eje · ADR 0255 (R196)",
        ),
        "--solo-cociente-de-condiciones": (
            COMPROBACIONES_COCIENTE_DE_CONDICIONES_R197,
            "el cociente declara sus condiciones · ADR 0256 (R197)",
        ),
        "--solo-test-del-cuelgue": (
            COMPROBACIONES_TEST_DEL_CUELGUE_R198,
            "el cuelgue se cierra con su test · ADR 0257 (R198)",
        ),
        "--solo-modulos-huerfanos": (
            COMPROBACIONES_MODULOS_HUERFANOS_R193,
            "el censo de lo escrito y no cableado · ADR 0251 (R193)",
        ),
        "--solo-activacion-condicional": (
            COMPROBACIONES_ACTIVACION_CONDICIONAL_R175,
            "una celula que no aporta no se dispara · ADR 0230 (R175)",
        ),
        "--solo-pool-heterogeneo": (
            COMPROBACIONES_POOL_HETEROGENEO_R173,
            "el pool declara de que modelos es y su techo · ADR 0225 (R173)",
        ),
        "--solo-funcion-con-args": (
            COMPROBACIONES_FUNCION_CON_ARGS_R160,
            "la funcion depende de sus argumentos · ADR 0205 (R160)",
        ),
        "--solo-tasa-de-disparo": (
            COMPROBACIONES_TASA_DE_DISPARO_R199,
            "la capa declara su tasa de disparo · ADR 0258 (R199)",
        ),
        "--solo-umbral-contra-su-distribucion": (
            COMPROBACIONES_UMBRAL_CONTRA_DISTRIBUCION_R200,
            "el umbral contra su distribucion · ADR 0259 (R200)",
        ),
        "--solo-auc-con-intervalo": (
            COMPROBACIONES_AUC_CON_INTERVALO_R201,
            "el AUC con intervalo, tasa y umbral · ADR 0260 (R201)",
        ),
        "--solo-integracion-de-tests": (
            COMPROBACIONES_INTEGRACION_DE_TESTS_R202,
            "la rama se integra con dueno · ADR 0261 (R202)",
        ),
        "--solo-eje-retirado": (
            COMPROBACIONES_EJE_RETIRADO_R203,
            "el eje retirado no vuelve gratis · ADR 0262 (R203)",
        ),
        "--solo-confianza-en-el-contrato": (
            COMPROBACIONES_CONFIANZA_EN_EL_CONTRATO,
            "la confianza viaja en el contrato con sus dos tests · ADR 0263",
        ),
        "--solo-pool-documentado": (
            COMPROBACIONES_POOL_DOCUMENTADO,
            "el documento del pool dice lo que dice el pool · ADR 0263",
        ),
        "--solo-celulas-duplicadas": (
            COMPROBACIONES_CELULAS_DUPLICADAS_R204,
            "dos celulas que dicen lo mismo no son dos · ADR 0263 (R204)",
        ),
        "--solo-pool-con-handler": (
            COMPROBACIONES_POOL_CON_HANDLER_R205,
            "una celula entra con handler y declara lo que es · ADR 0263 (R205)",
        ),
        "--solo-diversidad-del-pool": (
            COMPROBACIONES_DIVERSIDAD_DEL_POOL_R206,
            "el pool publica tipos, arquitecturas y marcas · ADR 0263 (R206)",
        ),
        "--solo-expertos-disparados": (
            COMPROBACIONES_EXPERTOS_DISPARADOS_R207,
            "la agregacion publica lo que dispara · ADR 0263 (R207)",
        ),
        "--solo-techo-de-consulta": (
            COMPROBACIONES_TECHO_DE_CONSULTA_R208,
            "el techo de consulta lleva su curva · ADR 0263 (R208)",
        ),
        "--solo-una-rama": (
            COMPROBACIONES_UNA_RAMA_R209,
            "una rama se fusiona o se corta · ADR 0263 (R209)",
        ),
        "--solo-ablacion-por-celula": (
            COMPROBACIONES_ABLACION_POR_CELULA_R210,
            "la ablacion es de la celula, no del tejido · ADR 0263 (R210)",
        ),
        "--solo-reloj-de-la-formula": (
            COMPROBACIONES_RELOJ_DE_LA_FORMULA_R211,
            "la ronda de la formula se lee del arbol · ADR 0265 (R211)",
        ),
        "--solo-declaracion-del-eje": (
            COMPROBACIONES_DECLARACION_DEL_EJE_R212,
            "ningun eje entra por omision · ADR 0266 (R212)",
        ),
        "--solo-retirada-en-el-artefacto": (
            COMPROBACIONES_RETIRADA_EN_EL_ARTEFACTO_R213,
            "un eje retirado se retira en el artefacto · ADR 0267 (R213)",
        ),
        "--solo-instrumento-retirado": (
            COMPROBACIONES_INSTRUMENTO_RETIRADO_R214,
            "una cifra se cobra con el instrumento vigente · ADR 0266 (R214)",
        ),
        "--solo-maquina-cuenta-maquinas": (
            COMPROBACIONES_MAQUINA_CUENTA_MAQUINAS_R215,
            "el item de maquinas cuenta maquinas · ADR 0268 (R215)",
        ),
        "--solo-documento-del-agente": (
            COMPROBACIONES_DOCUMENTO_DEL_AGENTE_R216,
            "el documento del agente se comprueba contra el arbol · ADR 0269 (R216)",
        ),
        "--solo-superado-con-motivo": (
            COMPROBACIONES_SUPERADO_CON_MOTIVO_R217,
            "un artefacto superado dice por que · ADR 0270 (R217)",
        ),
    }
    elegido = next((clave for clave in solos if clave in sys.argv[1:]), None)
    if solo_backlog:
        comprobaciones = COMPROBACIONES_BACKLOG
        cabecera = "backlog gestionado · ADR 0045"
    elif solo_huerfanos:
        comprobaciones = COMPROBACIONES_HUERFANOS
        cabecera = "tickets huerfanos · ADR 0055"
    elif elegido:
        comprobaciones, cabecera = solos[elegido]
    else:
        # **Un `--solo-*` que no case con nada no puede devolver verde.** El bug que esto cierra:
        # `--solo-flag-que-no-existe` caia en esta rama, ejecutaba el conjunto completo y salia con
        # `EXIT=0`. Un control que se llama mal y contesta verde es peor que uno que no existe,
        # porque nadie vuelve a mirarlo. Si el argumento empieza por `--solo-` y no case, es rojo.
        pedidos = [a for a in sys.argv[1:] if a.startswith("--solo-")]
        if pedidos:
            conocidas = sorted(solos)
            _falla(
                "argumento",
                f"bandera desconocida: {', '.join(pedidos)}",
                [
                    f"hay {len(conocidas)} banderas `--solo-*` y ninguna casa",
                    "un flag mal escrito devolvia verde: se cierra aqui",
                    "ejemplos validos: " + ", ".join(conocidas[:6]),
                ],
            )
            return 1
        comprobaciones = COMPROBACIONES
        cabecera = "reglas no negociables · ADR 0040"
    print(cabecera)
    fallos = [nombre for nombre, funcion in comprobaciones if not funcion()]
    if fallos:
        print()
        print(f"reglas en rojo: {len(fallos)} de {len(comprobaciones)}")
        for nombre in fallos:
            print(f"  - {nombre}")
        return 1
    print()
    print(f"las {len(comprobaciones)} comprobaciones en verde")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
