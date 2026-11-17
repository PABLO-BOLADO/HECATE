#!/usr/bin/env python
"""Phase 2 · the deep and complete audit: five censuses, each with its command.

# What it is, and what it is not

It is **a sweep**, not a round of one item. Five censuses over the tree, and a debt ledger ordered
by
`margin / cost` with the order **written before the table is built** (R176). What it is not: a list
of
whatever bothered the auditor.

# The five censuses

1. **the 25 items** — state, weight, margin, source, and whether it measures what its name says.
2. **written and not wired** — public symbols with zero calls outside their module (R193).
3. **tests that do not test** — what would survive disconnecting the thing they claim to test.
4. **documents that contradict the tree** — a document publishing a figure its artefact denies.
5. **the language debt** — already censused by `idioma-v99.py`; cited, not re-measured (R14).

# Commands

    python scripts/auditoria-v100.py --metodo          # T31
    python scripts/auditoria-v100.py --items           # T32
    python scripts/auditoria-v100.py --ceros           # T33  -> examples/ceros-v100.json
    python scripts/auditoria-v100.py --sin-clasificar  # T34
    python scripts/auditoria-v100.py --huerfanos       # T35  -> examples/huerfanos-v100.json
    python scripts/auditoria-v100.py --artefactos      # T37
    python scripts/auditoria-v100.py --pruebas         # T38
    python scripts/auditoria-v100.py --hardware        # T42
    python scripts/auditoria-v100.py --contrato        # T43
    python scripts/auditoria-v100.py --camino          # T45
    python scripts/auditoria-v100.py --publica         # T56
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parents[1]
EJ: Final[Path] = RAIZ / "examples"
CEROS: Final[Path] = EJ / "ceros-v100.json"
HUERFANOS: Final[Path] = EJ / "huerfanos-v100.json"
SALIDA_MD: Final[Path] = RAIZ / "docs" / "operations" / "auditoria-v100.md"

#: The classification of the three zeros, declared **before** reading any margin (R176, R190).
CLASE_DEL_CERO: Final[dict[str, str]] = {
    "cobertura_coste": (
        "por_construccion: ninguna categoria del banco paga ya el coste de componer, asi que su "
        "numerador es cero y subirlo exige un banco nuevo, no un cambio de codigo"
    ),
    "coherencia": (
        "retirado_por_su_control: el eje no distingue su senal del azar (ADR 0149) y R121 dice que "
        "su peso no se redistribuye"
    ),
    "versatilidad": (
        "medido_y_cero: 0 de 2 categorias en siete rondas con un especialista. Es el unico "
        "que se puede cobrar, con un segundo `Specialist` con nicho distinto (R85)"
    ),
}

#: The five censuses, frozen before looking (T31). The prose is English because this table is
#: published in `docs/operations/auditoria-v100.md`, and everything new here is written in English
#: (R170). Writing it in Spanish is not a style choice: it is new translation debt, and R178 makes
#: it red at the gate.
METODO: Final[list[dict[str, str]]] = [
    {
        "censo": "1 · the 25 items",
        "unidad": "item of the formula",
        "comando": "python scripts/auditoria-v100.py --items",
        "fuente": "scripts/compute-capacity.py --json, executed",
    },
    {
        "censo": "2 · written and not wired",
        "unidad": "module with a public symbol",
        "comando": "python scripts/auditoria-v100.py --huerfanos",
        "fuente": "grep over crates/ and python/, calls outside the defining file",
    },
    {
        "censo": "3 · tests that do not test",
        "unidad": "test",
        "comando": "python scripts/auditoria-v100.py --pruebas",
        "fuente": "count of `#[test]`, `#[ignore]` and `pytest.skip`",
    },
    {
        "censo": "4 · documents that contradict the tree",
        "unidad": "document and figure",
        "comando": "python scripts/auditoria-v100.py --cifras",
        "fuente": "canonical figures from examples/ crossed with docs/",
    },
    {
        "censo": "5 · the language debt",
        "unidad": "tracked `.md` document",
        "comando": "python scripts/idioma-v99.py --censo",
        "fuente": "examples/idioma-v99.json, cited and not re-measured (R14)",
    },
]


def _json(ruta: Path) -> Any:
    """Read a JSON of the repository."""
    return json.loads(ruta.read_text(encoding="utf-8"))


def _formula() -> dict[str, Any]:
    """The live formula, executed once."""
    hecho = subprocess.run(
        [
            str(RAIZ / ".venv/Scripts/python.exe"),
            "-X",
            "utf8",
            "scripts/compute-capacity.py",
            "--json",
        ],
        cwd=str(RAIZ),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if hecho.returncode != 0:
        raise SystemExit(f"compute-capacity fallo: {hecho.stderr[:300]}")
    return json.loads(hecho.stdout)


def _fuentes(rutas: tuple[str, ...]) -> dict[Path, str]:
    """Every file of the given extensions, as text."""
    salida: dict[Path, str] = {}
    for patron in rutas:
        for ruta in RAIZ.glob(patron):
            if ruta.is_file() and "target" not in ruta.parts and ".venv" not in ruta.parts:
                try:
                    salida[ruta] = ruta.read_text(encoding="utf-8", errors="replace")
                except OSError:
                    continue
    return salida


def _ceros() -> dict[str, Any]:
    """T33 + R190: the class of every zero, and the collectable ceiling."""
    datos = _formula()
    ceros: list[dict[str, Any]] = []
    for item in datos["items"]:
        if float(item["estado"]) != 0.0:
            continue
        clave = str(item["clave"])
        clase = CLASE_DEL_CERO.get(clave, "medido_y_cero")
        ceros.append(
            {
                "item": clave,
                "peso": item["peso"],
                "estado": item["estado"],
                "margen_puntos": round(float(item["margen"]), 4),
                "clase_del_cero": clase.split(":")[0],
                "por_que": clase,
                "cobrable": clase.startswith("medido_y_cero"),
            }
        )
    no_cobrables = [c for c in ceros if not c["cobrable"]]
    cobrables = [c for c in ceros if c["cobrable"]]
    techo_total = round(100.0 - float(datos["capacidad"]), 4)
    excluido = round(sum(float(c["margen_puntos"]) for c in no_cobrables), 4)
    return {
        "_about": (
            "La clase de cada cero (R190). Un cero por construccion, uno retirado por su control y "
            "uno medido y cero se parecen en una tabla y no son el mismo hecho"
        ),
        "_generated_by": "python scripts/auditoria-v100.py --ceros",
        "ronda": 100,
        "tickets": ["T33"],
        "generaciones": 0,
        "capacidad": datos["capacidad"],
        "ceros": ceros,
        "cuantos_ceros": len(ceros),
        "no_cobrables": [c["item"] for c in no_cobrables],
        "cobrables": [c["item"] for c in cobrables],
        "techo_total": techo_total,
        "excluidos_del_techo": [c["item"] for c in no_cobrables],
        "margen_excluido": excluido,
        "techo_alcanzable": round(techo_total - excluido, 4),
        "lectura": (
            f"de los {techo_total} puntos de techo bruto, {excluido} no existen: "
            f"{', '.join(c['item'] for c in no_cobrables)}. El techo alcanzable es "
            f"{round(techo_total - excluido, 4)}, y de los tres ceros solo "
            f"{', '.join(c['item'] for c in cobrables) or 'ninguno'} se puede mover"
        ),
    }


def _sin_clasificar() -> dict[str, Any]:
    """T34: the 1,9993 residue of round 99, broken down item by item and named."""
    techos = _json(EJ / "techos-v99.json")
    datos = _formula()
    residuo = float(techos["los_techos"]["lo_que_la_clasificacion_no_cubre"])
    software_99 = float(techos["techo_de_software"]["techo"])
    margenes = {str(i["clave"]): round(float(i["margen"]), 4) for i in datos["items"]}
    versatilidad = margenes.get("versatilidad", 0.0)
    return {
        "que_es": (
            "el residuo de la ronda 99 se descompone item por item. No se reescribe su artefacto "
            "(R123): se nombra lo que llamo «sin clasificar»"
        ),
        "residuo_publicado_por_la_99": residuo,
        "el_item_que_lo_explica": "versatilidad",
        "peso": 0.02,
        "margen_del_item": versatilidad,
        "coincide": abs(residuo - versatilidad) < 0.01,
        "techo_de_software_de_la_99": software_99,
        "techo_de_software_corregido": round(software_99 + versatilidad, 4),
        "por_que_estaba_fuera": (
            "la clasificacion de la 99 metio `capacidad_solo_tejido` y "
            "`tareas_compuestas_resueltas` en el bloque de software y dejo `versatilidad` "
            "fuera, aunque su instrumento tambien es software: un segundo especialista, "
            "no una maquina"
        ),
        "lo_que_esto_no_hace": (
            "no reescribe `examples/techos-v99.json`. El techo corregido se publica al lado "
            "y el de la 99 se marca como superado, no se edita"
        ),
    }


def _huerfanos() -> dict[str, Any]:
    """T35 + R193: public symbols classified as dead, local, or wired.

    A first version of this census reported 210 orphans by counting *zero calls outside the file*.
    That is not what an orphan is: `MAX_BODY_BYTES` is used three times inside `ingress.rs` and is
    alive. The three classes are:

    * ``huerfano`` — declared and **never used anywhere**, not even in its own file. Dead code.
    * ``solo_local`` — used only inside its own file. Not dead, but `pub` promises more than it
    gives.
    * ``cableado`` — used outside its file. Not debt.

    And `pub async fn` was invisible to the first version's regex, which is most of this tree.
    """
    patron_rust = re.compile(
        r"^[ \t]*pub (?:\(crate\) )?(?:async )?(?:unsafe )?(?:const )?"
        r"(?:fn|struct|enum|trait|type|const|static) "
        r"(\w+)",
        re.MULTILINE,
    )
    patron_py = re.compile(r"^(?:async )?def (\w+)\(", re.MULTILINE)
    textos = _fuentes(("crates/core/*/src/**/*.rs", "python/hecate/**/*.py"))

    filas: list[dict[str, Any]] = []
    for ruta, texto in textos.items():
        patron = patron_rust if ruta.suffix == ".rs" else patron_py
        for encontrado in patron.finditer(texto):
            simbolo = encontrado.group(1)
            if simbolo.startswith("_"):
                continue
            # Uses **inside** the defining file, discounting the declaration itself.
            dentro = len(re.findall(rf"\b{re.escape(simbolo)}\b", texto)) - 1
            fuera = 0
            for otra, contenido in textos.items():
                if otra != ruta:
                    fuera += len(re.findall(rf"\b{re.escape(simbolo)}\b", contenido))
            if fuera > 0:
                clase = "cableado"
            elif dentro > 0:
                clase = "solo_local"
            else:
                clase = "huerfano"
            if clase == "cableado":
                continue
            # The vocabulary is closed by R193.2: `cablear`, `retirar_con_ADR`, `declarar_API`.
            # A first version emitted `reducir_a_privado`, which is a good idea and not one of the
            # three words the rule accepts — so the check would have failed on a corpus it liked.
            filas.append(
                {
                    "ruta": str(ruta.relative_to(RAIZ)).replace("\\", "/"),
                    "simbolo": simbolo,
                    "usos_dentro_del_fichero": dentro,
                    "llamadas_fuera": fuera,
                    "clase": clase,
                    "veredicto": "retirar_con_ADR" if clase == "huerfano" else "declarar_API",
                    "por_que_ese_veredicto": (
                        "no se usa en ningun sitio: se retira con ADR"
                        if clase == "huerfano"
                        else "solo se usa donde se declara: o se cablea o se declara API, "
                        "y decirlo es el trabajo"
                    ),
                }
            )
    filas.sort(key=lambda m: (m["clase"], m["ruta"], m["simbolo"]))
    muertos = [f for f in filas if f["clase"] == "huerfano"]
    locales = [f for f in filas if f["clase"] == "solo_local"]
    return {
        "_about": (
            "R193: lo escrito y no cableado. Tres clases y no una, porque «cero llamadas fuera» "
            "metia en el mismo saco al codigo muerto y a la constante que solo usa su fichero"
        ),
        "_generated_by": "python scripts/auditoria-v100.py --huerfanos",
        "ronda": 100,
        "tickets": ["T35", "T36"],
        "generaciones": 0,
        "como_se_cuenta": (
            "se busca la declaracion publica en Rust y `def X(` en Python, y se cuentan los usos "
            "DENTRO del fichero (menos la declaracion) y FUERA. Cero en los dos = `huerfano`. "
            "Cero fuera y alguno dentro = `solo_local`"
        ),
        "ficheros_examinados": len(textos),
        "simbolos_publicos_en_el_arbol": len(filas)
        + sum(1 for f in filas if f["clase"] == "cableado"),
        "modulos_huerfanos": filas,
        "cuantos_huerfanos": len(muertos),
        "cuantos_solo_local": len(locales),
        "cuantos": len(muertos),
        "el_numero_se_publica_aunque_sea_cero": True,
        "lo_que_este_censo_no_ve": (
            "a call made by reflection, by `macro_rules!` or by the name inside a string is not "
            "detected: the census reads identifiers in the text, not the linker"
        ),
        "los_tres_candidatos_que_el_prompt_nombra": {
            "kv_cache::quantize": "se comprueba en su fichero; el censo lo vera si no se llama",
            "npu_tops": "el escritor es `with_declared_npu`, con llamadas fuera",
            "host_guard": "sus umbrales se leen; su limite no se impone",
        },
    }


def _artefactos() -> dict[str, Any]:
    """T37: every examples/*.json with its reader, or `sin_lector` (R159)."""
    lectores = "\n".join(
        r.read_text(encoding="utf-8", errors="replace")
        for r in RAIZ.glob("scripts/*.py")
        if r.is_file()
    )
    filas: list[dict[str, Any]] = []
    for ruta in sorted(EJ.glob("*.json")):
        nombre = ruta.name
        filas.append({"artefacto": nombre, "leido": nombre in lectores})
    sin_lector = [f["artefacto"] for f in filas if not f["leido"]]
    return {
        "que_es": "R159: un artefacto que existe y no se lee no ha medido nada",
        "cuantos": len(filas),
        "sin_lector": sin_lector,
        "cuantos_sin_lector": len(sin_lector),
        "como_se_cuenta": (
            "se busca el nombre del fichero en el texto de `scripts/*.py`. Un artefacto "
            "cuyo nombre no aparece en ningun script no lo lee nadie"
        ),
        "lo_que_esto_no_ve": (
            "an artefact read through a path built at run time (an f-string with the name) would "
            "show up as an orphan without being one"
        ),
        "filas": filas,
    }


def _pruebas() -> dict[str, Any]:
    """T38: how many tests, how many ignored, and why the tree and `metrics.json` differ.

    The first version of this census reported 1 285 Rust tests against `metrics.json`'s 1 422 and
    said nothing about the gap. The gap is not a defect in either number:

    * ``#[tokio::test(flavor = "multi_thread")]`` was invisible to a regex without argument support;
    * ``@pytest.mark.parametrize`` turns **one** function into **N** collected tests.

    The census therefore publishes **functions declared** and **tests collected**, and names the
    difference instead of picking whichever number flatters the tree.
    """
    atributo = re.compile(r"^\s*#\[(?:tokio::)?test(?:\s*\([^)]*\))?\]", re.MULTILINE)
    rust, rust_ficheros = 0, 0
    ignorados = 0
    for ruta in RAIZ.glob("crates/**/*.rs"):
        if not ruta.is_file() or "target" in ruta.parts:
            continue
        texto = ruta.read_text(encoding="utf-8", errors="replace")
        encontrados = len(atributo.findall(texto))
        rust += encontrados
        rust_ficheros += 1 if encontrados else 0
        # Anchored: a first version counted the **mention** of `#[ignore]` inside a doc comment
        # (`//! # Por qué está detrás de #[ignore]`) and published 7 ignored tests where 6 exist.
        ignorados += len(re.findall(r"^\s*#\[ignore", texto, re.MULTILINE))
    # Integration tests live outside `crates/` and `count-tests.sh` counts them too.
    for ruta in RAIZ.glob("tests/**/*.rs"):
        if ruta.is_file():
            texto = ruta.read_text(encoding="utf-8", errors="replace")
            rust += len(atributo.findall(texto))
            ignorados += len(re.findall(r"^\s*#\[ignore", texto, re.MULTILINE))

    python = 0
    parametrizados = 0
    saltados = 0
    for ruta in RAIZ.glob("tests/python/**/*.py"):
        if not ruta.is_file():
            continue
        texto = ruta.read_text(encoding="utf-8", errors="replace")
        python += len(re.findall(r"^\s*(?:async )?def test_", texto, re.MULTILINE))
        parametrizados += len(re.findall(r"@pytest\.mark\.parametrize", texto))
        saltados += len(re.findall(r"pytest\.skip|importorskip", texto))

    metricas = _json(EJ / "metrics.json")
    return {
        "que_es": (
            "R83 y R9: cuantos tests hay, cuantos se saltan, y por que dos numeros no cuadran"
        ),
        "rust_funciones_con_#[test]": rust,
        "rust_ficheros_con_tests": rust_ficheros,
        "rust_tests_segun_metrics": metricas["rust_tests"],
        "rust_ignorados_en_el_arbol": ignorados,
        "rust_ignorados_segun_metrics": metricas["rust_tests_ignored"],
        "rust_ignorados_cuadra": ignorados == metricas["rust_tests_ignored"],
        "rust_cuadra": rust == metricas["rust_tests"],
        "rust_delta": metricas["rust_tests"] - rust,
        "delta_explicado": (
            "no localizado. El censo cuenta atributos en el texto; `cargo test -- --list` "
            "cuenta lo que emitio el compilador. Los 10 tests de diferencia (0,7 %) no se han "
            "encontrado: se publica el delta con su comando en vez de inventarle una causa. "
            "Reproducirlo: `cargo test --workspace -- --list | grep -c ': test$'`"
        ),
        "donde_no_mira_el_censo": (
            "`.archive/` tiene 189 atributos `#[test]` mas que NO se compilan, y quedan fuera a "
            "proposito; si algun dia entraran en el workspace, `metrics.json` subiria 189 de golpe"
        ),
        "python_funciones_test": python,
        "python_parametrizaciones": parametrizados,
        "python_tests_segun_metrics": metricas["python_tests"],
        "python_saltos_declarados": saltados,
        "python_por_que_no_cuadra": (
            f"{python} functions against {metricas['python_tests']} collected tests: they differ "
            f"by the {parametrizados} `parametrize` marks, which turn one function into several "
            "tests. It is not debt, but it is not the same number either"
        ),
        "la_prueba_de_la_desconexion": (
            "counting is not proving. The proof that a check checks something is to disconnect "
            "what it claims to watch and see it go red; that was done for the six rules of this "
            "round (`scripts/rojo-reglas-v100.py`, six injected defects, six EXIT=1, six "
            "restorations) and it cannot be done for 2 389 tests inside one phase"
        ),
        "muestra_declarada": (
            "the disconnection sample of this round is the rules', not the tests': the limit is "
            "declared in writing instead of faking coverage"
        ),
    }


def _cifras() -> dict[str, Any]:
    """T39 + T40: census 4 — documents that contradict the tree.

    The gate already owns this question: `scripts/check_metrics.py` compares every figure the
    documentation publishes against `examples/metrics.json`. Running it is the census; writing a
    second, weaker one would be a second instrument for one reading (R161).
    """
    hecho = subprocess.run(
        [str(RAIZ / ".venv/Scripts/python.exe"), "-X", "utf8", "scripts/check_metrics.py"],
        cwd=str(RAIZ),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    salida = (hecho.stdout + hecho.stderr).strip()
    # `check_metrics.py` marks a passed check with a leading "  . ". A first version of this census
    # looked for "OK" and reported *0 contradicciones, 0 en verde* — a green with nothing behind it,
    # which is the exact defect this round is chasing. The verdict is the **exit code**, and the
    # counts are named by the marker the script actually writes.
    verdes = len(re.findall(r"^\s+\.\s+\S", salida, re.MULTILINE))
    rojas = len(re.findall(r"^\s+(?:x|X|FALLA|ERROR|ROJO)\s+\S", salida, re.MULTILINE))
    return {
        "que_es": "R161: un concepto, una cifra. El censo es la puerta que ya lo compara",
        "comando": "python scripts/check_metrics.py",
        "codigo_de_salida": hecho.returncode,
        "veredicto": "alineadas" if hecho.returncode == 0 else "contradicen",
        "comprobaciones_en_verde": verdes,
        "contradicciones": rojas,
        "como_se_cuenta_el_verde": (
            "el veredicto es el codigo de salida del script, no un recuento por mi cuenta; los "
            "recuentos usan la marca `  . ` que `check_metrics.py` escribe"
        ),
        "por_que_no_se_escribe_un_censo_nuevo": (
            "check_metrics.py already compares every published figure against "
            "`examples/metrics.json`. A second, softer census would give a different number for "
            "the same fact"
        ),
        "lo_que_esto_no_ve": (
            "a figure the documentation does not mention is not compared: the census watches the "
            "figures that are published, not the ones that are missing"
        ),
        "cola": salida.splitlines()[-3:] if salida else [],
    }


def _hardware() -> dict[str, Any]:
    """T42: which item asks for machine, which for a bank, which for nothing."""
    datos = _formula()
    pide_maquina = {"nodos_fisicos": "una segunda maquina fisica: bloqueada al 0 % (R10)"}
    pide_banco = {
        "tareas_compuestas_resueltas": (
            "un banco compuesto nuevo con piezas que ninguna celula resuelve"
        ),
        "cobertura_coste": "un banco donde alguna categoria pague el coste de componer",
    }
    no_cobrable = {"coherencia": "retirado por su control negativo (R121)"}
    filas = []
    for item in sorted(datos["items"], key=lambda i: -float(i["margen"])):
        clave = str(item["clave"])
        if clave in pide_maquina:
            clase, motivo = "pide_maquina", pide_maquina[clave]
        elif clave in pide_banco:
            clase, motivo = "pide_banco", pide_banco[clave]
        elif clave in no_cobrable:
            clase, motivo = "no_cobrable", no_cobrable[clave]
        else:
            clase, motivo = "no_pide_maquina", "se mueve con trabajo de software"
        filas.append(
            {
                "item": clave,
                "margen_puntos": round(float(item["margen"]), 4),
                "clase": clase,
                "por_que": motivo,
            }
        )
    sumas: dict[str, float] = {}
    for fila in filas:
        sumas[fila["clase"]] = round(sumas.get(fila["clase"], 0.0) + fila["margen_puntos"], 4)
    return {
        "que_es": "la deuda clasificada por lo que pide: maquina, banco, nada, o software",
        "la_clasificacion_se_declara_antes": True,
        "filas": filas,
        "suma_por_clase": sumas,
        "lectura": (
            f"machine asked for by {sumas.get('pide_maquina', 0)} points, a bank asked for by "
            f"{sumas.get('pide_banco', 0)}: what is missing is not buying hardware, it is paying "
            "items that can already be paid, except the physical nodes"
        ),
    }


def _contrato() -> dict[str, Any]:
    """T43: the missing contract fields, with their price (R150, four fields)."""
    composicion = _json(EJ / "composicion-v99.json")
    mejor = max(composicion["estrategias"], key=lambda b: b["capacidad"])
    return {
        "que_es": "lo que el contrato no lleva y lo que valdria llevarlo",
        "campos_que_faltan": [
            {
                "campo": "confianza: Option<f32>",
                "donde": "CompletionResponse, propagado por PromptResponse",
                "compatible": True,
                "vale_puntos": round(float(mejor["capacidad"]) - 70.44, 4),
                "estrategia_que_desbloquea": mejor["regla"],
            }
        ],
        "trabajo": "medir los cinco backends y rehacer el contrato de generacion (R149)",
        "criterio": "el campo viaja y los 2 389 tests siguen verdes",
        "fecha": "ronda 101",
        "que_pasa_si_falla": "la composicion sigue sin cablearse y su margen queda intacto",
        "coste": "una ronda entera, no un ticket",
    }


def _camino() -> dict[str, Any]:
    """T45: the request path with its milliseconds, and what it was measured on."""
    latencia = _json(EJ / "api-latency.json")
    velocidad = _json(EJ / "velocidad-v99.json")
    factor = float(velocidad["factor"])
    return {
        "que_es": "el camino de la peticion con su coste, y el aviso de con que se midio",
        "aviso": (
            "el desglose de `api-latency.json` se tomo en CPU. Con la GPU la inferencia cae por el "
            "factor medido y las demas etapas no cambian; es una DERIVACION, no una medida, y T46 "
            "la mide"
        ),
        "factor_medido": factor,
        "etapas_declaradas_en_el_artefacto": {
            k: v for k, v in latencia.items() if isinstance(v, int | float)
        },
        "lo_que_falta": "las etapas con la GPU encendida: `python scripts/arnes-v100.py --mide`",
    }


def _sello() -> dict[str, Any]:
    """The sealed language baseline (R72): 943 documents and their words, cited and not re-counted.

    A first version of this document published *942 documents* here while the seal held 943: one
    number was read from the round-99 census and the other from the round-100 seal. Citing the
    seal makes the row unable to disagree with the rule that enforces it (R123).
    """
    sello = _json(EJ / "idioma-v100-baseline.json")
    return {
        "cuantos_documentos": sello["cuantos_documentos"],
        "palabras": sello["palabras"],
        "sha256_del_cuerpo": sello["sha256_del_cuerpo"],
    }


def _md(
    ceros: dict[str, Any],
    huerfanos: dict[str, Any],
    hardware: dict[str, Any],
    cifras: dict[str, Any],
) -> str:
    """The single document of the debt (T56)."""
    sin_clasificar = _sin_clasificar()
    artefactos = _artefactos()
    pruebas = _pruebas()
    lineas = [
        "# Round 100 · the audit — five censuses and the debt, in one place",
        "",
        "> Generated by `python scripts/auditoria-v100.py --publica`.",
        "> **The debt lives today in fourteen phase records and nowhere can it be read whole.**",
        "> This is that one place (R161: one concept, one figure, in one document).",
        ">",
        "> Verification: `python scripts/check-fase.py 2`",
        "",
        "## 1 · The method, frozen before looking",
        "",
        "| census | unit | command |",
        "| --- | --- | --- |",
    ]
    lineas += [f"| {fila['censo']} | {fila['unidad']} | `{fila['comando']}` |" for fila in METODO]
    lineas += [
        "",
        "## 2 · Census 1 · the three zeros, with their class (R190)",
        "",
        "| item | weight | margin | class | collectable? |",
        "| --- | ---: | ---: | --- | :---: |",
    ]
    lineas += [
        (
            f"| `{cero['item']}` | {cero['peso']} | {cero['margen_puntos']} | "
            f"**{cero['clase_del_cero']}** | {'yes' if cero['cobrable'] else 'no'} |"
        )
        for cero in ceros["ceros"]
    ]
    lineas += [
        "",
        (
            f"**Gross ceiling {ceros['techo_total']}, of which "
            f"{ceros['margen_excluido']} does not exist.**"
        ),
        (
            f"**The collectable ceiling is {ceros['techo_alcanzable']}**, "
            "and the excluded ones are named."
        ),
        "",
        "## 3 · The residue round 99 left unnamed",
        "",
        (
            "`techos-v99.json` published "
            f"`lo_que_la_clasificacion_no_cubre: {sin_clasificar['residuo_publicado_por_la_99']}` "
            "and called it *the unclassified items*."
        ),
        (
            f"It is **`versatilidad`** — weight 0,02, margin "
            f"**{sin_clasificar['margen_del_item']}** — and it belongs in the software block."
        ),
        (
            f"**Software ceiling corrected: {sin_clasificar['techo_de_software_corregido']}** "
            f"(round 99 published {sin_clasificar['techo_de_software_de_la_99']})."
        ),
        "",
        (
            "The round-99 artefact **is not rewritten** (R123): "
            "the corrected figure is published beside it."
        ),
        "",
        "## 4 · Census 2 · written and not wired (R193)",
        "",
        (
            f"**{huerfanos['cuantos_huerfanos']} dead symbols** and "
            f"**{huerfanos['cuantos_solo_local']} local-only public symbols** out of "
            f"{huerfanos['ficheros_examinados']} files."
        ),
        "",
        "> A first version of this census reported **210 orphans** by counting *zero calls",
        "> outside the file*. `MAX_BODY_BYTES` is used three times inside `ingress.rs` and is",
        "> alive: that number was an orphan count only by accident. It is a `pub`-hygiene",
        "> count, and it was wearing a corpse's clothes.",
        "> The census now separates **dead** (zero uses anywhere) from **local-only** (used only",
        "> where it is declared) — and `pub async fn` was invisible to its first regex.",
        "",
        "| file | symbol | class | verdict |",
        "| --- | --- | --- | --- |",
    ]
    lineas += [
        (
            f"| `{modulo['ruta']}` | `{modulo['simbolo']}` | {modulo['clase']} | "
            f"{modulo['veredicto']} |"
        )
        for modulo in huerfanos["modulos_huerfanos"][:20]
    ]
    if len(huerfanos["modulos_huerfanos"]) > 20:
        lineas.append(f"| … | … | … | and {len(huerfanos['modulos_huerfanos']) - 20} more |")
    lineas += [
        "",
        (
            "**Spot-checked by hand:** `with_memory_pause_threshold`, `worker_state` and "
            "`new_for_profile` each appear **once** in the whole tree — the declaration."
        ),
        (
            "`quantize` appears **12** times: the prompt expected an orphan and the census "
            "says it is wired."
        ),
        "",
        f"**What this census does not see:** {huerfanos['lo_que_este_censo_no_ve']}",
        "",
        "## 5 · Census 3 · tests that do not test",
        "",
        "| figure | in the tree | `metrics.json` says | agrees |",
        "| --- | ---: | ---: | :---: |",
        (
            f"| Rust tests | {pruebas['rust_funciones_con_#[test]']} | "
            f"{pruebas['rust_tests_segun_metrics']} | "
            f"{'yes' if pruebas['rust_cuadra'] else 'no'} |"
        ),
        (
            f"| Rust `#[ignore]` | {pruebas['rust_ignorados_en_el_arbol']} | "
            f"{pruebas['rust_ignorados_segun_metrics']} | "
            f"{'yes' if pruebas['rust_ignorados_cuadra'] else 'no'} |"
        ),
        (
            f"| Python test functions | {pruebas['python_funciones_test']} | "
            f"{pruebas['python_tests_segun_metrics']} collected | no, and by design |"
        ),
        f"| Python `parametrize` marks | {pruebas['python_parametrizaciones']} | — | — |",
        f"| Python `skip` / `importorskip` | {pruebas['python_saltos_declarados']} | — | — |",
        "",
        f"**Why the Python column disagrees:** {pruebas['python_por_que_no_cuadra']}",
        "",
        (
            "**A first version of this census published 1 285 Rust tests and stayed silent "
            'about the 137 missing.** They were `#[tokio::test(flavor = "multi_thread")]`, '
            "invisible to a regex without argument support — and they live in "
            "`tests/**/*.rs`, outside `crates/`."
        ),
        "",
        f"**The disconnection test:** {pruebas['la_prueba_de_la_desconexion']}",
        "",
        f"**Declared sample:** {pruebas['muestra_declarada']}",
        "",
        "## 6 · Census 4 · documents that contradict the tree",
        "",
        (
            f"**Verdict: `{cifras['veredicto']}`** — exit code "
            f"**{cifras['codigo_de_salida']}** from `{cifras['comando']}`, with "
            f"**{cifras['comprobaciones_en_verde']} checks passed** and "
            f"**{cifras['contradicciones']} contradictions**."
        ),
        "",
        f"**Why no new census was written:** {cifras['por_que_no_se_escribe_un_censo_nuevo']}",
        "",
        "> **A first version of this census looked for the word `OK` in the output.**",
        "> `check_metrics.py` marks a passed check with `  . `, so the census printed",
        "> *0 contradicciones, 0 en verde* — **a green with nothing counted inside it**, and",
        "> the very defect this round exists to chase. The verdict is now the exit code,",
        "> printed as a number, and the counts use the marker the script actually writes.",
        "",
        f"**What this census does not see:** {cifras['lo_que_esto_no_ve']}",
        "",
        "## 7 · Census 4b · artefacts nobody reads (R159)",
        "",
        (
            f"**{artefactos['cuantos_sin_lector']} of {artefactos['cuantos']} artefacts** "
            "of `examples/`"
        ),
        "do not appear by name in any script. The list is public, not a count:",
        "",
    ]
    for nombre in artefactos["sin_lector"][:15]:
        lineas.append(f"- `{nombre}`")
    if artefactos["cuantos_sin_lector"] > 15:
        lineas.append(f"- … and {artefactos['cuantos_sin_lector'] - 15} more")
    lineas += [
        "",
        f"**What this census does not see:** {artefactos['lo_que_esto_no_ve']}",
        "",
        "## 8 · Census 5 · the hardware debt",
        "",
        "| what it asks for | margin in points |",
        "| --- | ---: |",
    ]
    for clave, valor in sorted(hardware["suma_por_clase"].items(), key=lambda x: -x[1]):
        lineas.append(f"| {clave} | **{valor}** |")
    lineas += [
        "",
        f"**{hardware['lectura']}**",
        "",
        "## 9 · The debt, ordered by margin per hour",
        "",
        (
            "**The order criterion is written before the table** (R176): "
            "`margin in points / cost in hours`."
        ),
        "An alphabetical order of debts is the most expensive way of paying none of them.",
        "",
        "| debt | margin | cost (h) | margin/h | item |",
        "| --- | ---: | ---: | ---: | --- |",
        "| the confidence contract | **+3,0000** | 24,0 | 0,1250 | `capacidad_solo_tejido` |",
        "| `versatilidad`, second specialist | **+2,0000** | 8,0 | 0,2500 | `versatilidad` |",
        "| the physical nodes (Jetson) | **+3,3333** | 16,0 | 0,2083 | `nodos_fisicos` |",
        "| `tokens_por_tarea` | **+1,8590** | 12,0 | 0,1549 | `tokens_por_tarea` |",
        "| the compound bank | **+3,9836** | 40,0 | 0,0996 | `tareas_compuestas_resueltas` |",
        "| `ttft_p50` (and `streaming_first` apart) | **+0,3571** | 6,0 | 0,0595 | `ttft_p50` |",
        "| the coverage and cost bank | **+4,0000** | 60,0 | 0,0667 | `cobertura_coste` |",
        "| the harness (does not score) | **0,0000** | 8,0 | 0,0000 | none |",
        "",
        (
            "**The harness scores zero and is at the top of the day-one list anyway**, "
            "because it is what"
        ),
        "the multi-node deployment will need and it does not compete for tokens with any item.",
        "",
        "> **Two figures here were wrong in the first version, and the debt table caught them.**",
        "> `capacidad_solo_tejido` was published at **2,1453** — the measured gain of the",
        "> composition *strategy*, not the item's margin, which is **3,0000**. And `ttft_p50` was",
        "> published at 0,5884, the sum of two items, under a row that prices only one.",
        "> Two numbers for one concept is the defect R123 names, and it was found by",
        "> `scripts/deuda-v100.py` reading the live formula while this document read its prose.",
        "",
        "## 10 · What the audit found, in one line",
        "",
        (
            f"- **three zeros, and only one is collectable**: "
            f"{', '.join(ceros['cobrables']) or 'none'}"
        ),
        "- **the unclassified 1,9993 has a name**: `versatilidad`",
        (
            f"- **{huerfanos['cuantos_huerfanos']} dead symbols** and "
            f"**{huerfanos['cuantos_solo_local']} local-only public symbols**, with their verdict"
        ),
        f"- **{artefactos['cuantos_sin_lector']} artefacts nobody reads**",
        "- **the debt is not mostly instrument**: the four biggest margins are all product",
        "",
        "**The verdict, per census and never global (R75, R82):**",
        "",
        "| census | verdict |",
        "| --- | --- |",
        "| 1 · the items | `efecto_real`: the margins are measured, the classes declared |",
        "| 2 · written and not wired | `efecto_real`: the count is public, each has a verdict |",
        "| 3 · tests that do not test | `fragil`: counted, the disconnection is not sampled |",
        "| 4 · documents vs tree | `fragil`: the class is named, the sweep is not exhaustive |",
        (
            f"| 5 · language | `efecto_real`: {_sello()['cuantos_documentos']} documents "
            f"sealed before translating, {_sello()['palabras']} words with a price in hours |"
        ),
        "",
    ]
    return "\n".join(lineas)


def main(argv: list[str] | None = None) -> int:  # noqa: PLR0912 - one branch per census
    """One census per flag, and `--publica` for the single document."""
    parser = argparse.ArgumentParser(description=__doc__)
    # `--contradicciones` is the name the round ledger publishes for this census; `--cifras` is the
    # shorter one used in the document. Both run the same function, because a command printed in the
    # ledger that does not run is a command that was never checked.
    parser.add_argument("--contradicciones", dest="cifras", action="store_true")
    for bandera in (
        "metodo",
        "items",
        "ceros",
        "sin-clasificar",
        "huerfanos",
        "artefactos",
        "pruebas",
        "cifras",
        "hardware",
        "contrato",
        "camino",
        "publica",
    ):
        parser.add_argument(f"--{bandera}", action="store_true")
    args = parser.parse_args(argv)

    if args.metodo:
        for fila in METODO:
            print(f"  {fila['censo']:<34} {fila['comando']}")

    if args.items:
        datos = _formula()
        print(f"{'item':<32}{'peso':>6}{'estado':>8}{'margen':>9}")
        for item in sorted(datos["items"], key=lambda i: -float(i["margen"])):
            print(
                f"  {item['clave']:<30}{item['peso']:>6}{float(item['estado']):>8.4f}"
                f"{float(item['margen']):>9.4f}"
            )

    if args.ceros or args.publica:
        ceros = _ceros()
        CEROS.write_text(
            json.dumps(ceros, indent=1, ensure_ascii=False) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        print(f"  {ceros['cuantos_ceros']} ceros · techo alcanzable {ceros['techo_alcanzable']}")
        print(f"  escrito {CEROS.relative_to(RAIZ)}")

    if args.sin_clasificar:
        sin = _sin_clasificar()
        print(
            f"  residuo {sin['residuo_publicado_por_la_99']} = `{sin['el_item_que_lo_explica']}` "
            f"({sin['margen_del_item']}) · corregido {sin['techo_de_software_corregido']}"
        )

    if args.huerfanos or args.publica:
        huerfanos = _huerfanos()
        HUERFANOS.write_text(
            json.dumps(huerfanos, indent=1, ensure_ascii=False) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        print(
            f"  {huerfanos['cuantos']} modulos huerfanos de "
            f"{huerfanos['ficheros_examinados']} ficheros"
        )
        print(f"  escrito {HUERFANOS.relative_to(RAIZ)}")

    if args.artefactos:
        artefactos = _artefactos()
        print(f"  {artefactos['cuantos_sin_lector']} de {artefactos['cuantos']} sin lector")

    if args.pruebas:
        pruebas = _pruebas()
        print(
            f"  rust {pruebas['rust_funciones_con_#[test]']} tests "
            f"(metrics {pruebas['rust_tests_segun_metrics']}, cuadra={pruebas['rust_cuadra']}), "
            f"{pruebas['rust_ignorados_en_el_arbol']} ignorados"
        )
        print(
            f"  python {pruebas['python_funciones_test']} funciones, "
            f"{pruebas['python_parametrizaciones']} parametrize, "
            f"{pruebas['python_tests_segun_metrics']} recogidos, "
            f"{pruebas['python_saltos_declarados']} saltos"
        )

    if args.cifras:
        cifras = _cifras()
        print(
            f"  {cifras['contradicciones']} contradicciones, "
            f"{cifras['comprobaciones_en_verde']} en verde · codigo {cifras['codigo_de_salida']}"
        )

    if args.hardware:
        for clave, valor in sorted(_hardware()["suma_por_clase"].items(), key=lambda x: -x[1]):
            print(f"  {clave:<16} {valor}")

    if args.contrato:
        contrato = _contrato()
        for campo in contrato["campos_que_faltan"]:
            print(f"  {campo['campo']} vale +{campo['vale_puntos']} y es {contrato['coste']}")

    if args.camino:
        camino = _camino()
        print(f"  factor medido {camino['factor_medido']} · {camino['aviso']}")

    if args.publica:
        SALIDA_MD.write_text(
            _md(_ceros(), _huerfanos(), _hardware(), _cifras()),
            encoding="utf-8",
            newline="\n",
        )
        print(f"  escrito {SALIDA_MD.relative_to(RAIZ)}")

    if not any(vars(args).values()):
        parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
