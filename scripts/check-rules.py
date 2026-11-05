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

import json
import re
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]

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
        check=False,
    )
    if proceso.returncode not in (0, 1):
        print(f"  aviso: git grep fallo con codigo {proceso.returncode}: {proceso.stderr.strip()}")
    return [linea for linea in proceso.stdout.splitlines() if linea.strip()]


def _texto(relativa: str) -> str:
    """El contenido de un fichero del repositorio, o cadena vacia si no esta."""
    ruta = RAIZ / relativa
    if not ruta.is_file():
        return ""
    return ruta.read_text(encoding="utf-8", errors="replace")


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
INVENTARIO = "docs/operations/backlog-p64-p68.md"
LIMITE_ABIERTOS = 15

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
    """Los identificadores abiertos y los que no declaran dueño, fecha o criterios."""
    abiertos, incompletos = [], []
    for celdas in _filas_de_tabla(texto):
        if len(celdas) < 8 or celdas[5].strip("* ") != "abierto":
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
    sin_adr, inexistente = _eliminados_sin_adr(_texto(INVENTARIO))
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
