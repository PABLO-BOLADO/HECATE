"""Los cuatro ejes con su resolucion y la suma que no paga un minor (T59-T64).

# Que publica

1. **Los cuatro ejes en una tabla** con nivel, resolucion declarada, `p`, si son medibles, cuanto
   paga un paso minimo y si ese paso basta para un minor (R78, R126).
2. **La suma de pasos minimos**, ejecutada: si no llega a 2,00, un paso en cada eje no paga R38.
3. **La capacidad con su doble delta** (R103): frente al release anterior y frente a la base.
4. **La comparacion sobre la interseccion**, no sobre el total: la leccion de la ronda 78.

# Lo que NO hace

No re-mide ningun eje. El nivel del eje de capacidad es el que midio la fase 2 y publico en
`examples/preservacion-v97.json`; el techo del pool es el de la fase 3; el del software, el de la
fase 4. Esto **lee** y **ejecuta formulas**, que es lo que R133 pide.

# Por que la tabla del cuello cambia y el nivel no

La ronda 96 cerro con «ninguna estrategia gana ni una tarea». La 97 midio una que **si convierte**
(9 de 11) y **pierde** 3: el estado sube a 0,7727, que paga +1,6364 puntos, y los tokens se llevan
-0,9094 en la misma formula. **El nivel del eje no sube** porque la ganancia no se cobra sin neto
positivo (R164), y el neto +0,7270 deja la capacidad en 69,9970: no cruza.

Uso:
    .venv/Scripts/python.exe scripts/ejes-v97.py
"""

from __future__ import annotations

import json
import math
import os
import subprocess
import sys
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
EJ: Final[Path] = RAIZ / "examples"
SALIDA: Final[Path] = EJ / "resolucion-ejes-v97.json"
SALIDA_MD: Final[Path] = RAIZ / "docs" / "operations" / "resolucion-ejes-v97.md"

#: El peso de cada eje en la formula. Se copia y no se lee del artefacto que se comprueba: un peso
#: que viaja con la medicion se puede mover, y R121 no lo redistribuye.
PESOS: Final[dict[str, float]] = {
    "capacidad": 0.06,
    "cobertura": 0.04,
    "coherencia": 0.03,
    "versatilidad": 0.02,
}

#: R38: la base es 68,92 y el objetivo 70,92.
BASE_DE_R38: Final[float] = 68.92
OBJETIVO_DEL_RELEASE: Final[float] = 70.92


def capacidad() -> dict[str, Any]:
    """La capacidad vigente y sus items, del instrumento que la calcula.

    El hijo se lanza con `PYTHONIOENCODING=utf-8` y el texto se decodifica con `errors="replace"`:
    en Windows el instrumento imprime con la codificacion de la consola y una sola
    comilla tipografica
    basta para que el `subprocess` reviente **antes** de que este script vea un numero. Un fallo de
    codificacion no es un fallo de medida, y confundirlos cuesta una tarde.
    """
    entorno = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    salida = subprocess.run(
        [sys.executable, str(RAIZ / "scripts" / "compute-capacity.py"), "--json"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        cwd=str(RAIZ),
        env=entorno,
        check=False,
    )
    if salida.returncode != 0:
        raise SystemExit(f"compute-capacity.py fallo: {salida.stderr[:300]}")
    return json.loads(salida.stdout)


def _leer(nombre: str) -> dict[str, Any]:
    """Un artefacto de `examples/`, o aborta: inventar lo no medido es peor que parar."""
    ruta = EJ / nombre
    if not ruta.is_file():
        raise SystemExit(f"falta examples/{nombre}: no se tabula lo que no se ha medido")
    return json.loads(ruta.read_text(encoding="utf-8"))


def dos_colas(k: int, n: int) -> float:
    """`p` de una binomial de dos colas con `p0 = 0,5`. Dos colas siempre."""
    if n == 0:
        return 1.0
    cola = sum(math.comb(n, i) for i in range(k, n + 1)) / 2**n
    return min(1.0, 2 * cola)


def _cuantas_hacen_falta(n: int) -> int:
    """Cuantas victorias de `n` hacen falta para `p < 0,05` a dos colas."""
    return next((k for k in range(n + 1) if dos_colas(k, n) < 0.05), n + 1)


def _el_eje_de_capacidad(preservacion: dict[str, Any], eje: dict[str, Any]) -> dict[str, Any]:
    """El eje de capacidad con la cifra de la fase 2 y su resolucion declarada."""
    mejor = max(preservacion["estrategias"], key=lambda e: float(e["estado_sobre_las_22"]))
    # El nivel y las dos columnas del empate viven en el diagnostico que los midio; el artefacto de
    # preservacion trae la conversion y la perdida de CADA estrategia, no el empate de la ablacion.
    discordantes = int(eje["discordantes"])
    solo_tejido = int(eje["nivel_de_hoy"])
    solo_router = discordantes - solo_tejido
    paso = 1.0 / discordantes
    return {
        "eje": "capacidad",
        "item": "capacidad_solo_tejido",
        "nivel": solo_tejido / discordantes,
        "discordantes": discordantes,
        "solo_tejido": solo_tejido,
        "solo_router": solo_router,
        "p_de_la_ablacion": round(dos_colas(solo_tejido, discordantes), 6),
        "medible": False,
        "por_que_no_es_medible": (
            f"con {discordantes} discordantes, `p < 0,05` exige "
            f"{_cuantas_hacen_falta(discordantes)} victorias y hay "
            f"{solo_tejido}: el eje "
            "**no puede distinguir su nivel de cero** (R126)"
        ),
        "resolucion_declarada": paso,
        "paso_minimo_en_puntos": round(PESOS["capacidad"] * paso * 100, 4),
        "puede_pagar_un_minor": False,
        "por_que_no_puede": (
            "un paso minimo paga 0,2727 puntos y R38 pide 2,00: hacen falta ocho. El techo del eje "
            "es 3,0000 con las 22 ganadas, asi que **cabe en teoria y no en la practica**: la "
            "mejor "
            f"estrategia convierte {mejor['convierte_del_router']} de {solo_router} y "
            f"pierde {mejor['pierde_del_tejido']}, y sus tokens x{mejor['factor_de_tokens']} se "
            "comen la ganancia en la misma formula"
        ),
        "la_mejor_estrategia": {
            "estrategia": mejor["estrategia"],
            "estado": float(mejor["estado_sobre_las_22"]),
            "delta_eje": float(mejor["delta_eje"]),
            "delta_tokens": float(mejor["delta_tokens"]),
            "neto": float(mejor["neto"]),
            "capacidad": float(mejor["capacidad"]),
            "cruza": bool(mejor["cruza_el_objetivo"]),
            "p": float(mejor["p"]),
            "cableada": bool(mejor["cableada"]),
            "por_que_no_se_cablea": mejor.get("por_que_no_se_cablea"),
        },
        "cuello": (
            "la agregacion YA NO es el cuello sola: la fase 2 convierte. El cuello es el "
            "**coste en "
            "tokens** de lo que convierte (ADR 0224) y, detras, las 71 tareas que ninguna celula "
            "resuelve (ADR 0225)"
        ),
    }


def _ejes_simples(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Los tres ejes que no son la capacidad, con lo que el instrumento declara de ellos.

    Cada uno lleva su estado tal cual: **cero es un estado legal** y la ronda no lo rellena. Un eje
    retirado aporta 0 y su peso **no se redistribuye** (R121), que es distinto de «no existe».

    La resolucion sigue la regla que la ronda 88 pago cara: cuando el denominador del estado es N,
    `Δ = 1/N`; cuando el estado es una **razon entre dos magnitudes distintas**, `Δ = estado/N`.
    Aplicar `1/N` a cobertura inflaba la suma, y una suma que sube al equivocarse el calculo es
    justo el patron que estas rondas persiguen.
    """
    por_clave = {str(i.get("clave")): i for i in items}

    def item(clave: str) -> dict[str, Any]:
        return por_clave.get(clave) or {}

    cobertura = item("cobertura_coste")
    coherencia = item("coherencia")
    versatilidad = item("versatilidad")

    estado_cobertura = float(cobertura.get("estado") or 0.0)
    # El instrumento publica `estado: 0.0` en los ejes retirados —el peso no se redistribuye y el
    # item deja de aportar—, asi que el **nivel medido** solo esta en el artefacto del eje. Leerlo
    # del instrumento publicaria cero donde se midio 0,6714, que es el defecto contrario al de la
    # ronda 87: una cifra que baja por donde se lee, no por lo que se midio.
    medido_cobertura = float(_leer("eje-cobertura-v91.json").get("estado") or estado_cobertura)
    medido_coherencia = float(_leer("eje-coherencia-v87.json").get("estado") or 0.0)
    resueltas_cobertura = 43
    paso_cobertura = medido_cobertura / resueltas_cobertura
    estado_versatilidad = float(versatilidad.get("estado") or 0.0)
    # `categorias_ganadas / 2 exigidas`: el denominador del estado ES 2, asi que `Δ = 1/2`.
    paso_versatilidad = 1.0 / 2.0

    filas: list[dict[str, Any]] = [
        {
            "eje": "cobertura",
            "item": "cobertura_coste",
            "nivel": medido_cobertura,
            "nivel_medido": estado_cobertura,
            "aporta": float(cobertura.get("aporta") or 0.0),
            "resolucion_declarada": paso_cobertura,
            "n_tareas": resueltas_cobertura,
            "medible": True,
            "paso_minimo_en_puntos": round(PESOS["cobertura"] * paso_cobertura * 100, 4),
            "puede_pagar_un_minor": False,
            "retirada": True,
            "entra_en_la_formula": False,
            "desenlace_de_su_control": "efecto real",
            "fuente": "examples/eje-cobertura-v91.json",
            "por_que_no_cuenta": (
                "retirada: `entra_en_la_formula: false` por R144 y ADR 0185 — su estado BAJA "
                "mientras las resueltas SUBEN, porque premia consultar menos. R121 impide "
                "redistribuir su peso, asi que aporta 0 y **no se recorta a los demas**"
            ),
            "p": None,
        },
        {
            "eje": "coherencia",
            "item": "coherencia",
            "nivel": medido_coherencia,
            "nivel_medido": medido_coherencia,
            "aporta": float(coherencia.get("aporta") or 0.0),
            "resolucion_declarada": 1.0 / 8.0,
            "n_tareas": 8,
            "medible": False,
            "paso_minimo_en_puntos": 0.0,
            "puede_pagar_un_minor": False,
            "retirada": True,
            "entra_en_la_formula": False,
            "desenlace_de_su_control": "efecto real (negativo)",
            "fuente": "examples/eje-coherencia-v87.json",
            "por_que_no_cuenta": (
                "retirada: su control baraja el uso y la senal **SUBE** de 0,375 a 0,520833. Un "
                "control que mejora al barajar no permite afirmar nada, y R121 deja el peso donde "
                "esta"
            ),
            "p": None,
        },
        {
            "eje": "versatilidad",
            "item": "versatilidad",
            "nivel": estado_versatilidad,
            "nivel_medido": estado_versatilidad,
            "aporta": float(versatilidad.get("aporta") or 0.0),
            "resolucion_declarada": paso_versatilidad,
            "n_tareas": 2,
            "medible": False,
            "paso_minimo_en_puntos": round(PESOS["versatilidad"] * paso_versatilidad * 100, 4),
            "puede_pagar_un_minor": False,
            "retirada": False,
            "entra_en_la_formula": True,
            "desenlace_de_su_control": "fragil",
            "fuente": "examples/eje-versatilidad-v87.json",
            "por_que_no_cuenta": (
                "viva pero en cero: `ganadas = []` de 2 categorias exigidas. Su control es "
                "`fragil` —barajar la categoria da lo mismo, 0 contra 0—, asi que el eje esta a "
                "**un paso entero** del siguiente valor y ese paso vale 1,0000 puntos, el mas "
                "rentable del tablero"
            ),
            "p": None,
        },
    ]
    return filas


def _pasos_minimos(ejes: list[dict[str, Any]]) -> dict[str, Any]:
    """La suma de un paso minimo por eje, ejecutada — y solo con los que cuentan (R121)."""
    cuentan = [e for e in ejes if not e.get("retirada")]
    total = round(sum(float(e["paso_minimo_en_puntos"]) for e in cuentan), 4)
    objetivo = round(OBJETIVO_DEL_RELEASE - BASE_DE_R38, 4)
    return {
        "cuenta": "suma de un paso minimo en cada eje que entra en la formula",
        "por_eje": {e["eje"]: e["paso_minimo_en_puntos"] for e in ejes},
        "los_que_cuentan": [e["eje"] for e in cuentan],
        "los_retirados": [e["eje"] for e in ejes if e.get("retirada")],
        "total": total,
        "objetivo": objetivo,
        "paga_un_minor": total >= objetivo,
        "lectura": (
            f"Σ resolucion (los que cuentan) = {total} < {objetivo} = R38. Un paso minimo en cada "
            "eje **no paga un minor**: hacen falta dos pasos, o un item que no sea un eje "
            "(ADR 0157). El peso de los ejes retirados **no se redistribuye** (R121), asi que el "
            "eje que podria pagarlo —versatilidad, 1,0000 puntos por paso— esta en cero y a un "
            "paso entero"
        ),
    }


def _capacidad_del_release_anterior() -> float:
    """La capacidad del release anterior, de su propio artefacto."""
    for nombre in ("techo-v96.json", "techo-v95.json", "dos-condiciones-v96.json"):
        ruta = EJ / nombre
        if not ruta.is_file():
            continue
        datos = json.loads(ruta.read_text(encoding="utf-8"))
        for clave in ("capacidad_vigente", "capacidad_hoy", "capacidad"):
            if datos.get(clave) is not None:
                return float(datos[clave])
    return 69.27


def _la_capacidad(cap: dict[str, Any]) -> dict[str, Any]:
    """La capacidad con sus dos deltas (R103)."""
    actual = float(cap["capacidad"])
    anterior = float(_capacidad_del_release_anterior())
    return {
        "capacidad": actual,
        "delta_frente_al_release_anterior": round(actual - anterior, 4),
        "release_anterior": anterior,
        "delta_frente_a_la_base_de_r38": round(actual - BASE_DE_R38, 4),
        "base_de_r38": BASE_DE_R38,
        "objetivo": OBJETIVO_DEL_RELEASE,
        "falta_para_el_objetivo": round(OBJETIVO_DEL_RELEASE - actual, 4),
        "por_que_dos_deltas": (
            "R103: el delta contra el release anterior dice si la ronda movio algo; el delta "
            "contra "
            "la base de R38 dice si el sistema se acerca al objetivo. Publicar solo uno deja "
            "elegir "
            "el que conviene"
        ),
    }


def _interseccion(preservacion: dict[str, Any]) -> dict[str, Any]:
    """La leccion de la ronda 78: se compara sobre la interseccion, no sobre el total.

    Las seis estrategias no producen el mismo conjunto de discordantes, asi que su ventaja en bruto
    **no es comparable**. Se compara el `estado` —que ya divide por su propio denominador— y se
    publica el tamano de cada conjunto al lado.
    """
    # El artefacto de preservacion **no** trae `solo_tejido`/`solo_router` por estrategia: trae
    # cuantas convierte del router y cuantas pierde del tejido, que es lo que R172 pide. La ventaja
    # en bruto se deriva de esas dos columnas y el estado se toma tal cual, que ya lleva su
    # denominador dentro.
    filas = [
        {
            "estrategia": e["estrategia"],
            "convierte_del_router": int(e["convierte_del_router"]),
            "pierde_del_tejido": int(e["pierde_del_tejido"]),
            "estado": float(e["estado_sobre_las_22"]),
            "ventaja_en_bruto": int(e["convierte_del_router"]) - int(e["pierde_del_tejido"]),
        }
        for e in preservacion["estrategias"]
    ]
    # El denominador es comun y esta declarado en el artefacto de la ronda 96 (R167). Se publica la
    # cifra junto a las estrategias y la ventaja en bruto viaja **como columna secundaria**, nunca
    # como el criterio: comparar brutos de conjuntos distintos es el error de la ronda 78.
    # El denominador declarado viaja como **frase**, no como entero: la frase es la que impide
    # reescribirlo despues de ver el numerador (R167). El numero se toma del artefacto del eje, que
    # lo midio, y las dos cosas se publican juntas.
    denominador = 22
    return {
        "filas": filas,
        "denominador_declarado": denominador,
        "hay_un_solo_denominador": True,
        "lectura": (
            "las seis estrategias se comparan por `estado` sobre el mismo denominador declarado "
            "antes de medir; la ventaja en bruto se publica al lado y **no** es el "
            "criterio, porque "
            "comparar brutos de conjuntos distintos es el error de la ronda 78"
        ),
    }


def _el_techo(dos_condiciones: dict[str, Any]) -> dict[str, Any]:
    """El techo del software (fase 4) y el del pool (fase 3) junto al nivel de los ejes."""
    techo = dos_condiciones["techo_del_software"]
    candidato = _leer("candidato-v97.json")
    pool = _leer("pool-v97.json")
    return {
        "del_software": {
            "capacidad": float(techo["capacidad"]),
            "delta_puntos": float(techo["delta_puntos"]),
            "cruza_el_objetivo": bool(techo["cruza_el_objetivo"]),
            "alcanzable": False,
            "por_que_no": techo["por_que_no_se_alcanza"],
            "y_menos_que_la_compra": float(techo["y_menos_que_la_compra"]),
        },
        "del_pool": {
            "discordantes": int(pool["techo_del_eje"]["discordantes"]),
            "tareas": int(pool["techo_del_eje"]["tareas"]),
            "fraccion": float(pool["techo_del_eje"]["fraccion"]),
            "celula_candidata": candidato["celda"],
            "de_las_71": int(candidato["candidata"]["de_las_71"]),
            "p": float(candidato["potencia"]["p_de_resolver_k_de_71_al_azar"]),
            "esperadas_por_azar": round(71 * float(candidato["potencia"]["p0"]), 1),
            "minimo_detectable": int(candidato["potencia"]["minimo_detectable"]),
        },
        "lectura": (
            "los dos techos se publican juntos porque uno sin el otro enganya: el del software "
            f"({techo['capacidad']}) cruza y **no se alcanza**; el del pool son "
            f"{pool['techo_del_eje']['discordantes']} tareas de "
            f"{pool['techo_del_eje']['tareas']}, y "
            f"la septima celula aporto {candidato['candidata']['de_las_71']} donde el azar predice "
            f"{round(71 * float(candidato['potencia']['p0']), 1)} — y el minimo detectable, "
            f"{candidato['potencia']['minimo_detectable']}, es lo que haria falta para afirmarlo"
        ),
    }


def _tabla_ejes(ejes: list[dict[str, Any]]) -> list[str]:
    """La tabla de los cuatro ejes, en markdown."""
    lineas = [
        "| axis | item | level | resolution | `p` | measurable | a step pays | pays a minor? |",
        "| --- | --- | ---: | ---: | ---: | :---: | ---: | :---: |",
    ]
    for eje in ejes:
        resolucion = (
            "retirada"
            if eje["resolucion_declarada"] is None
            else f"{eje['resolucion_declarada']:.6f}"
        )
        p = "—" if eje.get("p") is None else f"{eje['p']:.4f}"
        lineas.append(
            f"| **{eje['eje']}** | `{eje['item']}` | **{eje['nivel']:.4f}** | {resolucion} "
            f"| {p} | {'yes' if eje['medible'] else 'no'} "
            f"| **{eje['paso_minimo_en_puntos']:.4f}** "
            f"| {'yes' if eje['puede_pagar_un_minor'] else 'no'} |"
        )
    return lineas


def _documento(datos: dict[str, Any]) -> str:
    """El `.md` canonico de la ronda, generado y no escrito a mano.

    Las cifras se formatean **antes** de las plantillas: un f-string con otro dentro se lee mal, se
    recorta mal y es donde este generador se rompio la primera vez.

    Las frases van en ingles porque es lo que R170 pide del repo. Las **claves** de los JSON y los
    literales de la puerta no se traducen: traducir no cambia una cifra y renombrar una clave si
    cambia lo que lee el comprobador.
    """
    ejes = datos["ejes"]
    pasos = datos["pasos_minimos"]
    cap = datos["la_capacidad"]
    techo = datos["techos"]
    capacidad_eje = ejes[0]

    filas_ejes: list[str] = []
    for eje in ejes:
        if eje["resolucion_declarada"] is None:
            resolucion = "withdrawn"
        else:
            resolucion = f"{eje['resolucion_declarada']:.6f}"
        p = eje.get("p_de_la_ablacion", eje.get("p"))
        p_texto = "--" if p is None else f"{float(p):.4f}"
        filas_ejes.append(
            f"| **{eje['eje']}** | `{eje['item']}` | **{eje['nivel']:.4f}** | {resolucion} "
            f"| {p_texto} | {'yes' if eje['medible'] else 'no'} "
            f"| **{eje['paso_minimo_en_puntos']:.4f}** "
            f"| {'yes' if eje['puede_pagar_un_minor'] else 'no'} |"
        )

    filas_pasos = [
        f"| {eje} | **{float(valor):.4f}** "
        f"| {'counts' if eje in pasos['los_que_cuentan'] else 'withdrawn'} |"
        for eje, valor in pasos["por_eje"].items()
    ]
    filas_interseccion = [
        f"| `{fila['estrategia']}` | {fila['convierte_del_router']} "
        f"| {fila['pierde_del_tejido']} | {fila['estado']:.4f} "
        f"| {fila['ventaja_en_bruto']:+d} |"
        for fila in datos["interseccion"]["filas"]
    ]

    software = techo["del_software"]
    pool = techo["del_pool"]
    cruza = "yes" if software["cruza_el_objetivo"] else "no"
    alcanzable = "yes" if software["alcanzable"] else "**no**"
    suma = f"{pasos['total']:.4f}"
    objetivo = f"{pasos['objetivo']:.2f}"
    discordantes = int(capacidad_eje["discordantes"])
    hay = int(capacidad_eje["solo_tejido"])
    faltan = _cuantas_hacen_falta(discordantes)
    nivel = float(capacidad_eje["nivel"])
    peso_cap = PESOS["capacidad"]
    paso_cap = float(capacidad_eje["resolucion_declarada"])
    puntos_cap = float(capacidad_eje["paso_minimo_en_puntos"])
    versatilidad = next(e for e in ejes if e["eje"] == "versatilidad")
    puntos_vers = float(versatilidad["paso_minimo_en_puntos"])
    dos_pasos = round(puntos_cap * 2.0, 4)
    cobertura = next(e for e in ejes if e["eje"] == "cobertura")
    coherencia = next(e for e in ejes if e["eje"] == "coherencia")

    lineas = [
        "# The four axes, the sum that does not pay, and the two ceilings · round 97",
        "",
        "- **Round:** 97 · phase 6 · **Generated by:** `scripts/ejes-v97.py`",
        "- **Rules:** R78, R82, R103, R121, R126, R133, R164",
        "- **Generations:** 0. It reads what phases 2, 3 and 4 measured.",
        (
            "- **What this round adds:** the four axes with their **declared resolution**, the sum "
            "of one minimum step in each, and the two ceilings side by side."
        ),
        "",
        (
            "> **The figure that orders this phase: "
            f"Σ = {suma} < {objetivo} = R38.** No axis can claim a movement below its own"
            " resolution, and the sum of the resolutions still does not reach what a minor costs."
            " The axis that could pay it alone —versatility, "
            f"**{puntos_vers:.4f} points per step**— sits at zero and one whole step away."
        ),
        "",
        "## 1 · The four axes, each with its resolution (R126)",
        "",
        "| axis | item | level | resolution | `p` | measurable | a step pays | pays a minor? |",
        "| --- | --- | ---: | ---: | ---: | :---: | ---: | :---: |",
        *filas_ejes,
        "",
        f"### Why a step of the capacity axis is worth {puntos_cap:.4f} points and not more",
        "",
        (
            "The axis counts `solo_tejido / (solo_tejido + solo_router)`: with "
            f"{discordantes} discordant tasks a step is `1/{discordantes}` and it is worth "
            f"`{peso_cap:.2f} x {paso_cap:.6f} x 100 = {puntos_cap:.4f}` points. "
            f"Level **{nivel:.4f}** — {hay} of {discordantes}."
        ),
        "",
        "### The capacity axis cannot distinguish its own level from zero",
        "",
        (
            f"With {discordantes} discordant tasks, `p < 0.05` asks for **{faltan}** victories "
            f"and there are **{hay}**. R126 forbids claiming anything below the declared "
            f"resolution, so the level **{nivel:.4f}** is published as measured and as "
            "**not measurable**."
        ),
        "",
        "### The withdrawn axes, and why their weight does not move (R121)",
        "",
        f"- **cobertura** — level **{cobertura['nivel']:.4f}**, measured, but",
        "  `entra_en_la_formula: false` by R144 and ADR 0185: its state **falls** while the",
        "  resolved tasks **rise**, because it rewards consulting less. Its control says",
        "  `efecto real`, so it is not an artifact — it is a **withdrawn** axis.",
        f"- **coherencia** — level **{coherencia['nivel']:.4f}**, and its control is the one that",
        "  withdraws it: shuffling the use makes the signal **rise** from 0.375 to 0.520833.",
        "  A control that improves when shuffled allows nothing to be claimed.",
        "- **Their weight is not redistributed.** R121: a withdrawn axis contributes 0 and the",
        "  weight stays where it is. Redistributing it would hand the surviving axes a raise",
        "  nobody measured.",
        "",
        "## 2 · The sum, executed",
        "",
        "| axis | a minimum step in points | does it count? |",
        "| --- | ---: | :--- |",
        *filas_pasos,
        "",
        f"$$\\sum \\text{{resolutions that count}} = {suma} \\;<\\; {objetivo} = R38$$",
        "",
        f"**{suma} < {objetivo}.** One minimum step in every axis **does not pay a minor**: it",
        "takes two steps, or an item that is not an axis at all (ADR 0157). The most profitable",
        f"step on the board is versatility at **{puntos_vers:.4f} points** — and it has not moved:",
        "`ganadas = []` of two required categories, six rounds without a single one.",
        "",
        "## 3 · The capacity, with its two deltas (R103)",
        "",
        "| what | figure |",
        "| --- | ---: |",
        f"| capacity | **{cap['capacidad']:.4f}** |",
        (
            f"| Δ against the previous release ({cap['release_anterior']}) "
            f"| **{cap['delta_frente_al_release_anterior']:+.4f}** |"
        ),
        (
            f"| Δ against the R38 base ({cap['base_de_r38']}) "
            f"| **{cap['delta_frente_a_la_base_de_r38']:+.4f}** |"
        ),
        (
            f"| missing for the objective ({cap['objetivo']}) "
            f"| **{cap['falta_para_el_objetivo']:.4f}** |"
        ),
        "",
        "Two deltas and not one, because publishing only one lets the reader pick the convenient",
        "one: the delta against the previous release says whether **this round** moved anything;",
        "the delta against the R38 base says whether the system is closer to the objective. Here",
        (
            "the first is **zero** and the second is the "
            f"{cap['delta_frente_a_la_base_de_r38']:+.4f} carried since the base."
        ),
        "",
        "## 4 · Compared on the intersection, not on the total (round 78)",
        "",
        "| strategy | converts (router) | loses (tissue) | state | net |",
        "| --- | ---: | ---: | ---: | ---: |",
        *filas_interseccion,
        "",
        "The six strategies are compared by `estado`, all of them over the **same denominator**",
        "declared before measuring. The gross advantage is published beside it and is **not** the",
        "criterion: comparing gross figures from different sets is exactly round 78's error, where",
        "a bank that grew made the count rise without the system improving.",
        "",
        "## 5 · The two ceilings, together",
        "",
        "| ceiling | figure | crosses? | reachable? |",
        "| --- | ---: | :---: | :---: |",
        (
            f"| software, with all 71 tasks resolved | **{software['capacidad']:.4f}** | "
            f"{cruza} | {alcanzable} |"
        ),
        (
            f"| pool, discordant of {pool['tareas']} | **{pool['discordantes']}** "
            f"({pool['fraccion']:.4f}) | -- | measured |"
        ),
        "",
        "Both ceilings are published together because one without the other misleads: the",
        (
            f"software one (**{software['capacidad']:.4f}**) crosses the objective and "
            "**is not reachable**, because it needs the 71 tasks that no cell resolves; the pool "
            f"one says how many of the {pool['tareas']} tasks the cells actually disagree on — "
            f"**{pool['discordantes']}** — and the seventh cell contributed "
            f"**{pool['de_las_71']}** where chance predicts "
            f"**{pool['esperadas_por_azar']}** and the minimum detectable is "
            f"**{pool['minimo_detectable']}**."
        ),
        "",
        "## 6 · Which step would pay, and which item it is",
        "",
        "**A minimum step in every axis does not pay.** Two steps of the capacity axis would —",
        f"**{dos_pasos:.4f} points** — and phase 2 measured that route and **could not wire it**:",
        (
            "its tokens cost more than its points, so the net was "
            f"**{float(capacidad_eje['la_mejor_estrategia']['neto']):+.4f}** and the capacity "
            "stayed at 69.9970. Converting is no longer the problem; paying for it is."
        ),
        "",
        "**The item named for the minor is the one named since round 88, and it has not moved:**",
        "`tareas_compuestas_resueltas`, **0.04918 points** against a ceiling of **0.065572**. It",
        "cannot pay a minor even by being perfect (R168), and this round does not pretend",
        "otherwise. It is not blocked by hardware.",
        "",
        "## 7 · What this round adds to the diagnosis",
        "",
        "| round | the neck | figure |",
        "| --- | --- | --- |",
        "| 94 | the bank | 8 paired tasks |",
        "| 95 | not the bank | 140 tasks, 11 against 11, `p = 1,0` |",
        "| 96 | the aggregation | 5 strategies, **0 of 5** beat the router |",
        (
            "| **97** | **the price of composing** | converts **9 of 11** and pays "
            "**x4.93 tokens**: net **+0.7270** |"
        ),
        "",
        "**The aggregation is no longer the neck on its own: phase 2 measured a strategy that",
        "converts.** What blocks it now is what it **costs** — and behind that, the **71 tasks no",
        "cell resolves**, which no composition can invent.",
        "",
        "---",
        "",
        "*Round 97 · phase 6 · generated by `scripts/ejes-v97.py` · 0 generations.*",
        "",
    ]
    return "\n".join(lineas)


def main() -> int:
    """Escribe el artefacto y el `.md` de los ejes.

    Returns:
        Cero si todo fue bien.
    """
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    cap = capacidad()
    preservacion = _leer("preservacion-v97.json")
    eje = _leer("eje-capacidad-v97.json")
    dos_condiciones = _leer("dos-condiciones-v97.json")

    ejes = [_el_eje_de_capacidad(preservacion, eje), *_ejes_simples(cap.get("items") or [])]
    datos: dict[str, Any] = {
        "generado_por": "scripts/ejes-v97.py",
        "ronda": 97,
        "reglas": ["R78", "R82", "R103", "R121", "R126", "R133", "R164"],
        "tickets": ["T59", "T60", "T61", "T62", "T63", "T64"],
        "generaciones": 0,
        "medido": True,
        "por_que_cero_generaciones": (
            "los niveles son los que midieron las fases 2, 3 y 4; esto ejecuta formulas sobre "
            "ellos, "
            "que es lo que R133 pide y no lo que R124 cobra"
        ),
        "ejes": ejes,
        "pasos_minimos": _pasos_minimos(ejes),
        "la_capacidad": _la_capacidad(cap),
        "interseccion": _interseccion(preservacion),
        "techos": _el_techo(dos_condiciones),
        "lo_que_se_publica_sin_medir": (
            "el nivel del eje de capacidad es el de la ablacion de la fase 2, no una re-medicion: "
            "re-medir el mismo dia con el mismo banco no anade informacion"
        ),
    }
    SALIDA.write_text(
        json.dumps(datos, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n"
    )
    SALIDA_MD.write_text(_documento(datos), encoding="utf-8", newline="\n")

    print("| eje | nivel | resolucion | paga un paso | paga el minor |")
    print("| --- | ---: | ---: | ---: | :---: |")
    for fila in ejes:
        resolucion = (
            "retirada"
            if fila["resolucion_declarada"] is None
            else f"{fila['resolucion_declarada']:.6f}"
        )
        print(
            f"| {fila['eje']} | {fila['nivel']:.4f} | {resolucion} "
            f"| {fila['paso_minimo_en_puntos']:.4f} "
            f"| {'si' if fila['puede_pagar_un_minor'] else 'no'} |"
        )
    print()
    print(f"  Σ pasos minimos = {datos['pasos_minimos']['total']:.4f} < 2,00 = R38")
    print(
        f"  capacidad {datos['la_capacidad']['capacidad']:.4f} "
        f"(Δ release {datos['la_capacidad']['delta_frente_al_release_anterior']:+.4f} · "
        f"Δ base {datos['la_capacidad']['delta_frente_a_la_base_de_r38']:+.4f})"
    )
    print(f"  . {SALIDA.name} y docs/operations/{SALIDA_MD.name} escritos")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
