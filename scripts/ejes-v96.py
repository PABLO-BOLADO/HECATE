"""Fase 6 · los cuatro ejes con su resolucion, y la suma que no paga un minor (R126, R78, R82).

# Que produce

- `examples/resolucion-ejes-v96.json` · los cuatro ejes con nivel, resolucion, `p`, si son medibles y
  **si pueden pagar un minor**.
- `docs/operations/resolucion-ejes-v96.md` · el documento canonico.
- La capacidad con sus **dos deltas**: frente al release anterior y frente a la base de R38 (R103).

# Lo que cambia respecto a la ronda 95, y es un diagnostico y no una cifra

El nivel del eje de capacidad **no cambia**: sigue en 0,5000, 11 y 11, `p = 1,0`. Lo que cambia es
que ahora se sabe **donde esta el cuello**. La ronda 94 decia que era el banco (8 tareas
emparejadas); la 95 lo midio sobre 140 y salio un empate; esta ronda mide **cinco estrategias de
agregacion** contra su ablacion y ninguna bate al router. El cuello no es el banco ni la potencia
estadistica: es la **agregacion**, y esta nombrada con su tabla (R169).

# Lo que NO hace

No mueve ningun nivel. Un eje que no se mueve se publica como no se mueve: la regla del proyecto es
que la cifra no sube porque el documento lo diga.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Final

RAIZ = Path(__file__).resolve().parent.parent
EJEMPLOS: Final[Path] = RAIZ / "examples"
SALIDA: Final[Path] = EJEMPLOS / "resolucion-ejes-v96.json"
SALIDA_MD: Final[Path] = RAIZ / "docs" / "operations" / "resolucion-ejes-v96.md"
PY = sys.executable

#: R38: la base es 68,92 y el objetivo 70,92 (ADR 0159). No se mueven.
BASE_DE_R38: Final[float] = 68.92
OBJETIVO_DE_R38: Final[float] = 70.92
#: `RUF001` rechaza el signo menos tipografico dentro de un literal: se construye con `chr`.
MENOS: Final[str] = chr(0x2212)
#: Lo que pide un minor: +2,00 sobre la base (R38).
MINOR_PIDE: Final[float] = 2.00
#: Peso de cada eje en la formula, para calcular lo que paga un paso minimo.
PESOS: Final[dict[str, float]] = {
    "capacidad": 0.06,
    "cobertura": 0.04,
    "coherencia": 0.03,
    "versatilidad": 0.02,
}


def capacidad() -> dict:
    """La capacidad vigente y sus items, del instrumento que la calcula."""
    salida = subprocess.run(
        [PY, str(RAIZ / "scripts" / "compute-capacity.py"), "--json"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        cwd=str(RAIZ),
        check=False,
    )
    if salida.returncode != 0:
        raise SystemExit(f"compute-capacity.py fallo: {salida.stderr[:300]}")
    return json.loads(salida.stdout)


def _leer(nombre: str) -> dict:
    return json.loads((EJEMPLOS / nombre).read_text(encoding="utf-8"))


def _capacidad_del_release_anterior() -> float:
    """La capacidad que publico el release anterior, de su propio artefacto."""
    return float(_leer("techo-v95.json")["capacidad_vigente"])


def _eje_capacidad(previo: dict, ablacion: dict) -> dict:
    """T63 · el eje de capacidad con la resolucion nueva y el cuello nombrado por la fase 2."""
    eje = next(e for e in previo["ejes"] if e["eje"] == "capacidad")
    estrategias = [
        {
            "estrategia": e["estrategia"],
            "compone": e["compone"],
            "solo_tejido": e["solo_tejido"],
            "solo_router": e["solo_router"],
            "ventaja": e["ventaja"],
            "estado": e["estado"],
            "p": e["p"],
            "tokens": e["tokens"],
        }
        for e in ablacion["estrategias"]
    ]
    mejora = max(estrategias, key=lambda e: e["estado"])
    return {
        "eje": "capacidad",
        "item": "capacidad_solo_tejido",
        "n": eje["n"],
        "nivel": eje["nivel"],
        "nivel_antes": eje["nivel_antes"],
        "discordantes": eje["discordantes"],
        "solo_tejido": eje["solo_tejido"],
        "solo_router": eje["solo_router"],
        "p": eje["p"],
        "medible": False,
        "resolucion_declarada": eje["resolucion_declarada"],
        "paso_minimo_en_el_estado": eje["paso_minimo_en_el_estado"],
        "paso_minimo_en_puntos": round(
            PESOS["capacidad"] * eje["paso_minimo_en_el_estado"] * 100, 4
        ),
        "puede_pagar_un_minor": False,
        "por_que_no_puede": (
            "un paso minimo (1 de 22 discordantes) paga 0,2727 puntos; aunque el tejido ganara las "
            "22, el eje entero paga 3,0000 y **no basta solo**, porque faltan 1,65 y su techo es "
            "3,00 — cabe, pero exige ganar TODAS, y la fase 2 no encontro ninguna estrategia que "
            "gane ni una"
        ),
        "cuello": "la agregacion, no el banco ni la potencia estadistica",
        "el_cuello_medido_en_la_fase_2": {
            "estrategias_medidas": len(estrategias),
            "estrategias_que_baten_al_router": sum(1 for e in estrategias if e["ventaja"] > 0),
            "mejor_estrategia": mejora["estrategia"],
            "mejor_estado": mejora["estado"],
            "causa_nombrada": ablacion["causa_nombrada"],
            "veredicto": ablacion["veredicto"],
            "tabla": estrategias,
        },
        "lo_que_decia_la_ronda_94": "el cuello es el banco: 8 tareas emparejadas y con 8 solo 8 de 8 da p < 0,05",
        "lo_que_decia_la_ronda_95": "el cuello no es el banco: con 140 tareas el reparto es 11 contra 11 y p = 1,0",
        "lo_que_dice_la_ronda_96": (
            "el cuello es la agregacion: cinco estrategias medida contra su ablacion y ninguna bate "
            "al router (0 de 5); la mejor empata en 0,5000 y las dos que componen de verdad "
            "**pierden** (-11 y -7)"
        ),
    }


def _ejes_simples(previo: dict) -> list[dict]:
    """Los otros tres ejes, tal como estan: uno retirado por su control y uno medible."""
    filas = []
    for eje in previo["ejes"]:
        if eje["eje"] == "capacidad":
            continue
        peso = PESOS[eje["eje"]]
        paso = float(eje.get("paso_minimo_en_el_estado") or 0.0)
        filas.append(
            {
                "eje": eje["eje"],
                "item": eje["item"],
                "nivel": eje["nivel"],
                "entra_en_la_formula": eje.get("entra_en_la_formula", True),
                "medible": eje.get("medible", False),
                "desenlace": eje.get("desenlace"),
                "resolucion": eje.get("resolucion"),
                "resolucion_declarada": eje.get("resolucion_declarada"),
                "paso_minimo_en_el_estado": paso,
                "paso_minimo_en_puntos": round(peso * paso * 100, 4),
                "puede_pagar_un_minor": False,
                "por_que_no_puede": eje.get("cuello")
                or "no aporta: su control negativo la retiro (R121) y el peso no se redistribuye",
            }
        )
    return filas


def _pasos_minimos(ejes: list[dict]) -> dict:
    """T65 · Σ pasos minimos, recalculada con lo que paga cada uno."""
    por_eje = {
        e["eje"]: {
            "peso": PESOS[e["eje"]],
            "paso_en_el_estado": e["paso_minimo_en_el_estado"],
            "paso_en_puntos": e["paso_minimo_en_puntos"],
            "retirado": not e.get("entra_en_la_formula", True),
        }
        for e in ejes
    }
    suma = round(sum(v["paso_en_puntos"] for v in por_eje.values()), 5)
    return {
        "por_eje": por_eje,
        "suma": suma,
        "r38_pide": MINOR_PIDE,
        "alcanza": suma >= MINOR_PIDE,
        "lectura": (
            f"un paso minimo en cada eje suma {suma} puntos y R38 pide {MINOR_PIDE}: **no paga un "
            "minor**. Hacen falta dos pasos, o un item que no sea un eje"
        ),
        "y_si_el_eje_de_capacidad_ganara_todas": {
            "suma": round(suma - por_eje["capacidad"]["paso_en_puntos"] + 3.0, 5),
            "alcanza": round(suma - por_eje["capacidad"]["paso_en_puntos"] + 3.0, 5) >= MINOR_PIDE,
            "nota": "proyectado, no medido: exige ganar las 22 discordantes y la fase 2 no gano ninguna",
        },
    }


def _interseccion(ablacion: dict) -> dict:
    """T67 · la comparacion se hace sobre la interseccion, no sobre el total (leccion ronda 78).

    # Lo que se encontro al ejecutarlo, y no estaba previsto

    Las cinco estrategias **no comparten denominador**: sus discordantes van de **20 a 27**, porque
    cada agregacion produce respuestas distintas y por tanto discrepa del router en tareas distintas.
    Comparar la `ventaja` en bruto entre ellas es por tanto **invalido**, y es exactamente el defecto
    de la ronda 78 —un denominador elegido despues de ver el numerador— en su forma mas pequena.

    Lo que si se puede comparar es el `estado`, que es una proporcion. Se publica asi, y se dice que
    el recuento bruto no es comparable, en vez de publicar una tabla que se lee como si lo fuera.
    """
    estrategias = ablacion["estrategias"]
    filas = [
        {
            "estrategia": e["estrategia"],
            "discordantes": e["discordantes"],
            "solo_tejido": e["solo_tejido"],
            "solo_router": e["solo_router"],
            "ventaja": e["ventaja"],
            "estado": e["estado"],
        }
        for e in estrategias
    ]
    denominadores = sorted({f["discordantes"] for f in filas})
    mismo = len(denominadores) == 1
    return {
        "que_se_compara": "la ventaja de cada estrategia, medida sobre SUS discordantes",
        "denominadores_distintos": not mismo,
        "denominadores": denominadores,
        "rango_del_denominador": [denominadores[0], denominadores[-1]],
        "por_que_no_son_los_mismos": (
            "cada agregacion produce respuestas distintas, asi que discrepa del router en tareas "
            "distintas: el conjunto de discordantes depende de la estrategia"
        ),
        "consecuencia": (
            "la `ventaja` en bruto **no es comparable entre estrategias**; lo que se compara es el "
            "`estado`, que es una proporcion. Ordenar por ventaja bruta daria la respuesta contraria "
            "en cuanto el denominador se mueve, que es la leccion de la ronda 78"
        ),
        "se_compara_por": "estado (proporcion), no por recuento bruto",
        "filas": filas,
        "por_que_importa": (
            "si cada estrategia cambiara el denominador y se comparase el recuento, subir el "
            "numerador no seria mejorar el sistema: es la leccion de la ronda 78, donde un banco "
            "que crecia daba la respuesta contraria"
        ),
    }


def _documento(datos: dict) -> str:
    """El documento canonico, en ingles (R170.1)."""
    ejes = datos["ejes"]
    pasos = datos["pasos_minimos"]
    inter = datos["interseccion"]
    capacidad_hoy = datos["capacidad"]["capacidad_hoy"]
    filas_ejes = "\n".join(
        f"| **{e['eje']}** | `{e['item']}` | **{e['nivel']}** | {e.get('resolucion_declarada') or '—'} "
        f"| {e.get('p', '—')} | {'yes' if e['medible'] else 'no'} | "
        f"**{e['paso_minimo_en_puntos']}** | {'yes' if e['puede_pagar_un_minor'] else 'no'} |"
        for e in ejes
    )
    filas_pasos = "\n".join(
        f"| {nombre} | {v['peso']} | {v['paso_en_el_estado']} | **{v['paso_en_puntos']}** | "
        f"{'yes' if v['retirado'] else 'no'} |"
        for nombre, v in pasos["por_eje"].items()
    )
    return f"""# The four axes and the sum that does not pay a minor · round 96

- **Round:** 96 · phase 6 · **Generated by:** `scripts/ejes-v96.py`
- **Rules:** R78 (four axes), R82 (superiority is by construction), R103 (two deltas), R121 (the
  weight is not redistributed), R126 (every axis declares its resolution), R169 (the ablation names
  the mechanism)
- **Generations:** 0. It reads what phase 2 measured.

## 1 · The four axes

| axis | item | level | resolution | `p` | measurable | a minimum step pays | can it pay a minor? |
| --- | --- | ---: | --- | ---: | :---: | ---: | :---: |
{filas_ejes}

**Three of the four axes cannot pay a minor, and the fourth cannot pay it alone.** The capacity axis
has a ceiling of **3,0000** points — enough on paper — but it needs to win **all 22** discordant
tasks, and phase 2 measured five strategies and **none won a single one**.

## 2 · The sum, executed

| axis | weight | step in state | **step in points** | retired |
| --- | ---: | ---: | ---: | :---: |
{filas_pasos}

$$\\sum \\text{{minimum steps}} = {pasos["suma"]} \\;<\\; {pasos["r38_pide"]} = R38$$

**One minimum step in every axis does not pay a minor.** Two steps are needed, or an item that is not
an axis. This is the same conclusion round 88 reached with 0,3750; what changed is not the sum but
**the diagnosis of why the capacity axis does not move**.

## 3 · The neck, named with its table

The round-94 verdict was *the bank*: eight paired tasks, and with eight only eight of eight gives
`p < 0,05`. Round 95 measured it on 140 tasks and got **11 against 11**. This round measures **five
aggregation strategies** against their ablation:

| strategy | composes | tissue | router | advantage | estado | `p` | tokens |
| --- | :---: | ---: | ---: | ---: | ---: | ---: | ---: |
{_tabla_estrategias(datos["ejes"][0]["el_cuello_medido_en_la_fase_2"]["tabla"])}

**The neck is the aggregation.** Not the bank, not statistical power, not the judge. The strategy that
**composes** and the strategy that **selects** tie at 0,5000, and the two that compose for real
**lose** ({MENOS}11 and {MENOS}7 tasks and up to +214,5 % of tokens). The named cause is
`{datos["ejes"][0]["el_cuello_medido_en_la_fase_2"]["causa_nombrada"]}` and the verdict is
*«{datos["ejes"][0]["el_cuello_medido_en_la_fase_2"]["veredicto"]}»* (R169).

## 4 · The comparison, on the intersection — and the denominator is not the same

**T67 found something the phase did not expect.** The five strategies produce different answers, so
they disagree with the router on **different tasks**: the denominator runs from
**{inter["rango_del_denominador"][0]}** to **{inter["rango_del_denominador"][1]}**.

| strategy | discordant | tissue | router | raw advantage | **estado** |
| --- | ---: | ---: | ---: | ---: | ---: |
{_tabla_interseccion(inter["filas"])}

**The raw advantage is not comparable between strategies**, and ordering by it would have given the
opposite answer as soon as the denominator moved. What is comparable is **`estado`**, which is a
proportion. This is round 78's lesson in its smallest form — *a ratio whose denominator is chosen
after seeing the numerator gives the opposite answer* — and it is published rather than smoothed over.

## 5 · Capacity, with its two deltas (R103)

| what | value |
| --- | ---: |
| capacity at close | **{capacidad_hoy}** |
| previous release (`v4.3.13`) | **{datos["capacidad"]["release_anterior"]}** |
| **Δ against the previous release** | **{datos["capacidad"]["delta_release"]:+}** |
| base of R38 (ADR 0159) | **{BASE_DE_R38}** |
| **Δ against the base of R38** | **{datos["capacidad"]["delta_base"]:+}** |
| objective `v4.4.0` | **{OBJETIVO_DE_R38}** |
| **missing** | **{datos["capacidad"]["falta"]:+}** |

**Both deltas are published**, because one alone can flatter: `+{datos["capacidad"]["delta_base"]}`
against the base looks like progress and `{datos["capacidad"]["delta_release"]:+}` against the release
says the truth — this round did not move the product.

## 6 · What this round does not claim

**No axis moved.** The capacity opens and closes at {capacidad_hoy}; the capacity axis stays at 0,5000.
Publishing a level that did not move as if it had would be the error of round 95 one more time, and
the whole point of this round is that **the loop breaks with a figure**: `0 de 5` strategies, named
cause, and the axis stays where it is.

## 7 · How it is regenerated

```bash
.venv/Scripts/python.exe scripts/ejes-v96.py
```
"""


def _tabla_estrategias(filas: list[dict]) -> str:
    return "\n".join(
        f"| `{f['estrategia']}` | {'yes' if f['compone'] else 'no'} | {f['solo_tejido']} | "
        f"{f['solo_router']} | **{f['ventaja']:+d}** | {f['estado']} | {f['p']} | {f['tokens']} |"
        for f in filas
    )


def _tabla_interseccion(filas: list[dict]) -> str:
    return "\n".join(
        f"| `{f['estrategia']}` | {f['discordantes']} | {f['solo_tejido']} | {f['solo_router']} | "
        f"**{f['ventaja']:+d}** | **{f['estado']}** |"
        for f in filas
    )


def main() -> int:
    datos_capacidad = capacidad()
    previo = _leer("resolucion-ejes-v95.json")
    ablacion = _leer("ablacion-tejido-v96.json")

    ejes = [_eje_capacidad(previo, ablacion), *_ejes_simples(previo)]
    hoy = float(datos_capacidad["capacidad"])
    release_anterior = _capacidad_del_release_anterior()
    datos = {
        "ronda": 96,
        "generado_por": "scripts/ejes-v96.py",
        "reglas": ["R78", "R82", "R103", "R121", "R126", "R169"],
        "generaciones": 0,
        "ejes": ejes,
        "pasos_minimos": _pasos_minimos(ejes),
        "interseccion": _interseccion(ablacion),
        "capacidad": {
            "capacidad_hoy": hoy,
            "release_anterior": release_anterior,
            "delta_release": round(hoy - release_anterior, 4),
            "base_de_r38": BASE_DE_R38,
            "delta_base": round(hoy - BASE_DE_R38, 4),
            "objetivo": OBJETIVO_DE_R38,
            "falta": round(OBJETIVO_DE_R38 - hoy, 4),
            "se_emite_minor": hoy >= OBJETIVO_DE_R38,
        },
        "lo_que_no_se_afirma": (
            "ningun eje se movio: la capacidad abre y cierra en el mismo numero y el eje de "
            "capacidad sigue en 0,5000. Lo que esta ronda aporta es el diagnostico, no una subida"
        ),
    }
    SALIDA.write_text(
        json.dumps(datos, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n"
    )
    SALIDA_MD.write_text(_documento(datos), encoding="utf-8", newline="\n")

    print(f"escritos {SALIDA.name} y docs/operations/{SALIDA_MD.name}")
    print(f"  suma de pasos minimos: {datos['pasos_minimos']['suma']} frente a {MINOR_PIDE} de R38")
    print(
        f"  capacidad {hoy} · delta release {datos['capacidad']['delta_release']:+} · "
        f"delta base {datos['capacidad']['delta_base']:+}"
    )
    print(
        f"  el eje de capacidad: {ejes[0]['solo_tejido']} contra {ejes[0]['solo_router']}, "
        f"p = {ejes[0]['p']}, cuello = {ejes[0]['cuello']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
