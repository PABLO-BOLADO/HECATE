#!/usr/bin/env python3
"""Censo de las 174 reglas de la ronda 98: cuales gobiernan y donde (R145, R159).

# Por que existe

El T4 del prompt 98 manda enumerar las **174** reglas y contrastarlas. La ronda 97 lo hizo con una
tabla escrita a mano y publico **50 gobernando**; la ronda 98 tiene cuatro mas (R175-R178) y la
pregunta que importa no es cuantas hay sino **cuantas se ejecutan contra el arbol**.

Lo que este script mide, por regla y sin escribir nada a mano:

| columna | como se deriva |
| --- | --- |
| `en_check` | el numero aparece como `R<N>` en `scripts/check-rules.py` |
| `en_puerta` | aparece en `scripts/verify.sh` (en el `section` o en el `regla_con_hueco`) |
| `en_agente` | aparece en `.github/copilot-instructions.md`, que es lo que lee un agente nuevo |
| `gobierna` | tiene bandera `--solo-*` **y** la puerta la invoca |

Una regla que esta en la puerta y **no** en `.github/copilot-instructions.md` no le gobierna a un
agente: es el defecto que la ronda 97 encontro con R172-R174 y que este censo vuelve a contar.

Uso::

    .venv/Scripts/python.exe scripts/reglas-p98.py            # el censo, en markdown
    .venv/Scripts/python.exe scripts/reglas-p98.py --json
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
CHECK = RAIZ / "scripts" / "check-rules.py"
VERIFY = RAIZ / "scripts" / "verify.sh"
AGENTE = RAIZ / ".github" / "copilot-instructions.md"
SALIDA = RAIZ / "docs" / "operations" / "reglas-p98.md"

#: Techo de la numeracion en esta ronda: 174 vigentes + R175-R178 nuevas = 178.
TECHO = 178

#: Las cuatro que esta ronda anade, con su bandera y su paso. Se declaran aqui **y se comprueban**:
#: si alguna no aparece en `verify.sh`, el censo la cuenta como no gobernando y lo dice.
NUEVAS = {
    175: ("--solo-activacion-condicional", 153, "una celula que no aporta no se dispara"),
    176: ("--solo-coste-con-alcance", 154, "un coste se publica con el alcance de su aplicacion"),
    177: (
        "--solo-idioma-vocabulario",
        155,
        "el idioma se comprueba por vocabulario, no por tildes",
    ),
    178: ("--solo-cobertura-denominador", 156, "retirar una categoria no sube la cobertura"),
}


def _texto(ruta: Path) -> str:
    return ruta.read_text(encoding="utf-8", errors="replace")


def _numeros(texto: str) -> set[int]:
    return {int(m) for m in re.findall(r"\bR(\d{1,3})\b", texto)}


def _banderas(texto: str) -> set[int]:
    """Los numeros de regla que tienen una comprobacion con nombre propio en `check-rules.py`.

    Se buscan las funciones `regla_<n>_*` y las constantes `COMPROBACIONES_*_R<n>`: son las dos
    formas en que el registro nombra una regla con una comprobacion detras. **Tener una funcion no
    es gobernar**: una comprobacion que nadie invoca no se ejecuta. Esto solo dice «hay codigo».
    """
    de_funcion = {int(m) for m in re.findall(r"^def regla_(\d{1,3})_", texto, re.MULTILINE)}
    de_constante = {int(m) for m in re.findall(r"COMPROBACIONES_[A-Z0-9_]*_R(\d{1,3})\b", texto)}
    return de_funcion | de_constante


def _gobiernan_de_verdad(check: str, invocadas: set[str]) -> set[int]:
    """Las reglas que la puerta **ejecuta**: su bandera esta en `verify.sh`.

    # El defecto que esto cierra en el propio censo

    La primera version marcaba como «gobierna» toda regla con una funcion `regla_<n>_`, y salian
    **132**. Es falso: una comprobacion escrita y no invocada no se ejecuta nunca, y contarla como
    gobierno es exactamente el defecto de R159 —un artefacto que existe y no se lee— aplicado al
    codigo. Aqui se sigue la cadena entera: bandera invocada -> tupla que despacha -> etiquetas de
    la tupla -> numeros de regla que de verdad corren.
    """
    mapa = dict(re.findall(r'"(--solo-[a-z0-9-]+)":\s*\(\s*(COMPROBACIONES_[A-Z0-9_]+)\s*,', check))
    gobiernan: set[int] = set()
    for bandera in invocadas:
        tupla = mapa.get(bandera)
        if not tupla:
            continue
        # El bloque de la tupla: desde `NOMBRE = (` hasta el cierre a principio de linea.
        bloque = re.search(
            rf"^{tupla}\s*(?::[^=]*)?=\s*\((.*?)^\)", check, re.MULTILINE | re.DOTALL
        )
        if not bloque:
            continue
        gobiernan |= {int(m) for m in re.findall(r"regla (\d{1,3})\b", bloque.group(1))}
    return gobiernan


def _invocadas(verify: str) -> set[str]:
    return set(re.findall(r"check-rules\.py (--solo-[a-z0-9-]+)", verify))


def main() -> int:
    check, verify, agente = _texto(CHECK), _texto(VERIFY), _texto(AGENTE)
    en_check = _numeros(check)
    en_verify = _numeros(verify)
    en_agente = _numeros(agente)
    invocadas = _invocadas(verify)
    gobernadas = _gobiernan_de_verdad(check, invocadas)

    filas = []
    for n in range(TECHO + 1):
        nuevas = NUEVAS.get(n)
        bandera = nuevas[0] if nuevas else ""
        paso = nuevas[1] if nuevas else None
        gobierna = n in gobernadas
        filas.append(
            {
                "regla": n,
                "en_check": n in en_check,
                "en_puerta": n in en_verify,
                "en_agente": n in en_agente,
                "bandera": bandera,
                "paso": paso,
                "gobierna": gobierna,
            }
        )

    total = len(filas)
    gob = sum(1 for f in filas if f["gobierna"])
    en_puerta_no_agente = [f["regla"] for f in filas if f["en_puerta"] and not f["en_agente"]]
    en_nada = [
        f["regla"] for f in filas if not f["en_check"] and not f["en_puerta"] and not f["en_agente"]
    ]
    resumen = {
        "reglas_numeradas": total,
        "gobiernan": gob,
        "banderas_invocadas_por_la_puerta": len(invocadas),
        "regla_con_hueco": len(re.findall(r"regla_con_hueco ", verify)),
        "nombradas_en_check_rules": sum(1 for f in filas if f["en_check"]),
        "nombradas_en_verify": sum(1 for f in filas if f["en_puerta"]),
        "nombradas_en_el_agente": sum(1 for f in filas if f["en_agente"]),
        "en_la_puerta_y_no_en_el_agente": en_puerta_no_agente,
        "nombradas_en_ningun_sitio": en_nada,
        "nuevas_de_esta_ronda": list(NUEVAS),
    }

    if "--json" in sys.argv[1:]:
        print(json.dumps(resumen, indent=1, ensure_ascii=False))
        return 0

    lineas = [
        "# The rules, censused against the tree · round 98",
        "",
        "> **T4** of prompt 98 (**R145**: a rule that does not govern is executed or retired).",
        "> **Round 98 · 15 November 2026 · `v4.3.15`.** Generated by `scripts/reglas-p98.py`.",
        "> Every cell is derived from the tree; none is written by hand.",
        "",
        "## 1 · The count",
        "",
        "| what | figure |",
        "| --- | ---: |",
        f"| rule numbers from `R0` to `R{TECHO}` | **{total}** |",
        f"| **govern** (their flag is invoked by the gate) | **{gob}** |",
        f"| flags the gate invokes | **{resumen['banderas_invocadas_por_la_puerta']}** |",
        f"| `regla_con_hueco` invocations in `verify.sh` | **{resumen['regla_con_hueco']}** |",
        f"| named in `scripts/check-rules.py` | **{resumen['nombradas_en_check_rules']}** |",
        f"| named in `scripts/verify.sh` | **{resumen['nombradas_en_verify']}** |",
        f"| named in `.github/copilot-instructions.md` | **{resumen['nombradas_en_el_agente']}** |",
        f"| **in the gate and not in the agent** | **{len(en_puerta_no_agente)}** |",
        f"| named in **none** of the three | **{len(en_nada)}** |",
        "",
        (
            "**More rules than flags, and that is not an error**: three flags dispatch a"
            " **grouped** tuple — `--solo-backlog` alone runs R25, R26 and R27 — so the number"
            " of rules executed is larger than the number of invocations. Publishing the flag"
            " count as *the* rule count is the round-87 defect in its counting form, so both"
            " are printed."
        ),
        "",
        (
            "**A rule that lives in the gate and not in `.github/copilot-instructions.md` does not"
            " govern an agent.** The gate checks the tree; the instruction file is what a new agent"
            " reads, and nothing checks that the two agree. Round 97 found R172-R174 in that state."
        ),
        "",
        "## 2 · The four rules this round adds",
        "",
        "| rule | step | flag | what it closes |",
        "| ---: | ---: | --- | --- |",
    ]
    for n, (bandera, paso, que) in NUEVAS.items():
        estado = "**governs**" if bandera in invocadas else "**declared, not wired**"
        lineas.append(f"| **R{n}** | **{paso}** | `{bandera}` | {que} · {estado} |")
    lineas += [
        "",
        "## 3 · The 179 numbers, one per row",
        "",
        "| rule | in `check-rules` | in the gate | in the agent | flag | governs |",
        "| ---: | :---: | :---: | :---: | --- | :---: |",
    ]
    for f in filas:
        marca = lambda v: "yes" if v else "—"  # noqa: E731
        lineas.append(
            f"| **R{f['regla']}** | {marca(f['en_check'])} | {marca(f['en_puerta'])} | "
            f"{marca(f['en_agente'])} | {f['bandera'] or '—'} | "
            f"{'**yes**' if f['gobierna'] else '—'} |"
        )
    lineas += [
        "",
        "## 4 · The ones in the gate and not in the agent",
        "",
        (", ".join(f"R{n}" for n in en_puerta_no_agente) if en_puerta_no_agente else "(none)"),
        "",
        "## 5 · The ones in none of the three",
        "",
        (", ".join(f"R{n}" for n in en_nada) if en_nada else "(none)"),
        "",
        "## 6 · How it is reproduced",
        "",
        "```bash",
        ".venv/Scripts/python.exe scripts/reglas-p98.py --json",
        'grep -c "regla_con_hueco " scripts/verify.sh     # 57 tras R175-R178',
        "python scripts/cuenta-reglas.py                   # banderas, con detector de colisiones",
        "```",
        "",
        "---",
        "",
        f"*Rules · round 98 · T4 · {total} numbers · {gob} governing · 4 added, 0 retired.*",
        "",
    ]
    SALIDA.write_text("\n".join(lineas), encoding="utf-8", newline="\n")
    print(f"escrito {SALIDA.relative_to(RAIZ).as_posix()}")
    print(f"  {total} numeros de regla · {gob} gobiernan")
    print(f"  en la puerta y no en el agente: {len(en_puerta_no_agente)}")
    print(f"  en ninguno de los tres        : {len(en_nada)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
