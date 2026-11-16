#!/usr/bin/env python3
"""Demuestra que cada regla nueva de la ronda 98 sabe fallar, y restaura (R1, R176-R178).

# Por que existe

Una comprobacion que no se ha visto en rojo no es una comprobacion: es una linea que devuelve
`True`. Cada ronda desde la 87 paga un script como este, y siempre encuentra algo — la ronda 96
descubrio que su check de idioma **solo miraba tildes** porque su propio rojo de prosa sin tildes
seguia en verde.

# Como funciona

Cada caso **rompe** un artefacto (o un documento), ejecuta la bandera de su regla, comprueba que el
codigo de salida **no** es cero, y restaura el original **en bytes** dentro de un `finally`. Una
restauracion que devuelve CRLF deja el fichero modificado sin que cambie un caracter (ADR 0031).

Uso::

    .venv/Scripts/python.exe scripts/rojo-reglas-v98.py
    .venv/Scripts/python.exe scripts/rojo-reglas-v98.py --solo-coste-con-alcance
"""

from __future__ import annotations

import json
import pathlib
import subprocess
import sys
from collections.abc import Callable

RAIZ = pathlib.Path(__file__).resolve().parent.parent
PY = sys.executable

COSTE = RAIZ / "examples" / "coste-con-alcance-v98.json"
PRESERVACION = RAIZ / "examples" / "preservacion-v98.json"
IDIOMA = RAIZ / "examples" / "idioma-v98.json"
COBERTURA = RAIZ / "examples" / "cobertura-denominador-v98.json"


def corre(bandera: str) -> tuple[int, str]:
    """Ejecuta una bandera de `check-rules.py` y devuelve `(codigo, ultima linea util)`."""
    resultado = subprocess.run(
        [PY, str(RAIZ / "scripts" / "check-rules.py"), bandera],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        cwd=str(RAIZ),
        check=False,
    )
    lineas = [ln for ln in (resultado.stdout + resultado.stderr).splitlines() if ln.strip()]
    return resultado.returncode, (lineas[-1] if lineas else "(sin salida)")


def rojo_de_artefacto(
    ruta: pathlib.Path, bandera: str, etiqueta: str, mutar: Callable[[dict], None]
) -> bool:
    """Aplica `mutar` a un artefacto JSON, comprueba que la regla lo caza y restaura.

    La restauracion va en un `finally` y en bytes: una restauracion que devuelve CRLF deja el
    fichero «modificado» sin que cambie un solo caracter.
    """
    if not ruta.is_file():
        print(f"  x {etiqueta}: falta {ruta.relative_to(RAIZ)}")
        return False
    original = ruta.read_bytes()
    datos = json.loads(original)
    mutar(datos)
    ruta.write_text(
        json.dumps(datos, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n"
    )
    try:
        codigo, cola = corre(bandera)
    finally:
        ruta.write_bytes(original)
    if ruta.read_bytes() != original:
        print(f"  x {etiqueta}: el artefacto NO se restauro byte a byte")
        return False
    correcto = codigo != 0
    print(f"  {'ok' if correcto else 'FALLO'} {etiqueta}: rojo (rc={codigo}) y restaurado")
    if correcto:
        print(f"     {cola}")
    return correcto


# --- R176 · el coste con su alcance y su unidad ------------------------------------------------


def _sin_alcance(datos: dict) -> None:
    datos.pop("alcance_de_la_aplicacion", None)


def _alcance_total(datos: dict) -> None:
    datos["alcance_de_la_aplicacion"] = {"numerador": 140, "denominador": 140, "fraccion": 1.0}


def _sin_lectura_que_gobierna(datos: dict) -> None:
    datos["delta_que_gobierna"] = {"delta": -0.3}


def _gobierna_sin_por_que(datos: dict) -> None:
    datos["delta_que_gobierna"]["por_que"] = ""


def _una_sola_ruta(datos: dict) -> None:
    datos["lecturas"] = {"uniforme_ronda_97": datos["lecturas"]["uniforme_ronda_97"]}


def _lectura_sin_supuesto(datos: dict) -> None:
    datos["lecturas"]["consistente_por_palabras"]["supone"] = ""


def _calibracion_sin_fuente(datos: dict) -> None:
    datos["unidad_del_factor"]["calibracion_medida"]["de_donde"] = ""


CASOS_R176: list[tuple[str, Callable[[dict], None]]] = [
    ("quitar el alcance de la aplicacion", _sin_alcance),
    ("declarar alcance total y llamarlo condicional", _alcance_total),
    ("no marcar cual lectura gobierna", _sin_lectura_que_gobierna),
    ("la que gobierna sin decir por que", _gobierna_sin_por_que),
    ("publicar una sola ruta de coste", _una_sola_ruta),
    ("una lectura sin declarar lo que supone", _lectura_sin_supuesto),
    ("la calibracion sin su fuente", _calibracion_sin_fuente),
]


# --- R175 · una celula que no aporta no se dispara -------------------------------------------


def _sin_aportantes(datos: dict) -> None:
    datos["reglas_medidas"][1]["por_tarea"][0].pop("celulas_que_aportaron", None)


def _sin_disparadas(datos: dict) -> None:
    datos["reglas_medidas"][1]["por_tarea"][0].pop("celulas_disparadas", None)


def _inerte_cuenta_como_usada(datos: dict) -> None:
    datos["reglas_medidas"][1]["celulas"][0].update({"inerte": True, "cuenta_en_las_usadas": True})


def _supervivientes_descuadrados(datos: dict) -> None:
    tarea = datos["reglas_medidas"][1]["por_tarea"][0]
    tarea["supervivientes_declarados"] = len(tarea["celulas_que_aportaron"]) + 1


def _elige_por_historial(datos: dict) -> None:
    datos["celulas_usadas"] = ["qwen2.5-3b"]


def _una_sola_ruta_de_composicion(datos: dict) -> None:
    datos["reglas_medidas"][1]["coste"].pop("tokens_uniformes", None)


def _gobierna_sin_marcar_en_la_composicion(datos: dict) -> None:
    datos["reglas_medidas"][1]["coste"].pop("delta_que_gobierna", None)


CASOS_R175: list[tuple[str, Callable[[dict], None]]] = [
    ("quitar `celulas_que_aportaron` de una tarea", _sin_aportantes),
    ("quitar `celulas_disparadas` de una tarea", _sin_disparadas),
    ("contar como usada una celula inerte", _inerte_cuenta_como_usada),
    ("aportantes que no cuadran con `supervivientes`", _supervivientes_descuadrados),
    ("elegir por historial (`celulas_usadas`)", _elige_por_historial),
    ("publicar una sola ruta de coste", _una_sola_ruta_de_composicion),
    ("no marcar cual ruta gobierna", _gobierna_sin_marcar_en_la_composicion),
]


# --- R178 · el idioma por vocabulario, no por tildes ------------------------------------------


def _autoprueba_en_verde(datos: dict) -> None:
    datos["autoprueba"]["veredicto"] = "verde"


def _autoprueba_con_tildes(datos: dict) -> None:
    datos["autoprueba"]["tildes_por_100_palabras"] = 4.5


def _baseline_sin_sello(datos: dict) -> None:
    datos["baseline"].pop("sellado", None)


def _baseline_editado_a_mano(datos: dict) -> None:
    datos["baseline"]["documentos"].append(
        {"documento": "inventado.md", "palabras": 900, "secuencias": 30, "ratio": 0.033}
    )


def _baseline_puede_crecer(datos: dict) -> None:
    datos["baseline"]["no_puede_crecer"] = False


def _documento_en_espanol_fuera_del_baseline(datos: dict) -> None:
    """El caso central de R178.4: un documento en espanol que el baseline no declara.

    Se quita del baseline uno de los que **si** estan por encima del umbral. El check recalcula el
    censo con `git ls-files`, lo encuentra sin declarar y tiene que poner rojo. Es exactamente lo
    que pasaria al anadir un documento nuevo en espanol, sin tocar el indice de git.
    """
    fuera = max(datos["baseline"]["documentos"], key=lambda d: float(d["ratio"]))
    datos["baseline"]["documentos"] = [
        d for d in datos["baseline"]["documentos"] if d["documento"] != fuera["documento"]
    ]


def _sin_lo_que_no_se_traduce(datos: dict) -> None:
    datos["lo_que_no_se_traduce"] = []


CASOS_R178: list[tuple[str, Callable[[dict], None]]] = [
    ("la autoprueba sin tildes sale en verde", _autoprueba_en_verde),
    ("la autoprueba lleva tildes y no prueba el caso", _autoprueba_con_tildes),
    ("el baseline sin sellar", _baseline_sin_sello),
    ("editar el baseline a mano", _baseline_editado_a_mano),
    ("un baseline que puede crecer", _baseline_puede_crecer),
    ("un documento en espanol fuera del baseline", _documento_en_espanol_fuera_del_baseline),
    ("no declarar lo que no se traduce", _sin_lo_que_no_se_traduce),
]


# --- R179 · retirar una categoria no sube la cobertura ------------------------------------------


def _baja_el_denominador(datos: dict) -> None:
    """El defecto exacto del traspaso 97: retirar baja el denominador y la cobertura sube."""
    for categoria in datos["categorias"]:
        if categoria["estado"] == "no_cubierta":
            categoria["estado"] = "retirada"
            categoria["retirada"] = True
            categoria["cuenta_en_el_denominador"] = False
            categoria["adr"] = "docs/adr/0234-retirar-no-es-arreglar.md"
            categoria["las_tres_cifras"] = {
                "nota_de_la_categoria": categoria["nota"],
                "techo_del_instrumento": categoria["techo_del_instrumento"],
                "cobertura_antes": 0.8571,
                "cobertura_despues": 0.8571,
            }
    datos["denominador"]["categorias_totales"] = 6


def _retirada_sin_adr(datos: dict) -> None:
    for categoria in datos["categorias"]:
        if categoria["estado"] == "no_cubierta":
            categoria["estado"] = "retirada"
            categoria["retirada"] = True
            categoria["adr"] = ""
            categoria["las_tres_cifras"] = {
                "nota_de_la_categoria": categoria["nota"],
                "techo_del_instrumento": categoria["techo_del_instrumento"],
                "cobertura_antes": 0.8571,
                "cobertura_despues": 0.8571,
            }


def _retirada_sin_las_tres_cifras(datos: dict) -> None:
    for categoria in datos["categorias"]:
        if categoria["estado"] == "no_cubierta":
            categoria["estado"] = "retirada"
            categoria["retirada"] = True
            categoria["adr"] = "docs/adr/0234-retirar-no-es-arreglar.md"
            categoria["las_tres_cifras"] = {"nota_de_la_categoria": categoria["nota"]}


def _la_retirada_sube_la_cobertura(datos: dict) -> None:
    for categoria in datos["categorias"]:
        if categoria["estado"] == "no_cubierta":
            categoria["estado"] = "retirada"
            categoria["retirada"] = True
            categoria["adr"] = "docs/adr/0234-retirar-no-es-arreglar.md"
            categoria["las_tres_cifras"] = {
                "nota_de_la_categoria": categoria["nota"],
                "techo_del_instrumento": categoria["techo_del_instrumento"],
                "cobertura_antes": 0.8571,
                "cobertura_despues": 1.0,
            }


def _retirar_en_la_ronda_de_la_medicion(datos: dict) -> None:
    for categoria in datos["categorias"]:
        if categoria["estado"] == "no_cubierta":
            categoria["estado"] = "retirada"
            categoria["retirada"] = True
            categoria["adr"] = "docs/adr/0234-retirar-no-es-arreglar.md"
            categoria["ronda_de_la_medicion"] = datos["ronda"]
            categoria["las_tres_cifras"] = {
                "nota_de_la_categoria": categoria["nota"],
                "techo_del_instrumento": categoria["techo_del_instrumento"],
                "cobertura_antes": 0.8571,
                "cobertura_despues": 0.8571,
            }


def _cobertura_que_no_cuadra(datos: dict) -> None:
    datos["cobertura"]["con_el_denominador_del_banco"] = 0.9


def _hoja_rellenada_por_el_sistema(datos: dict) -> None:
    datos["hoja_ciega"]["firmadas"] = datos["hoja_ciega"]["filas"] + 1


CASOS_R179: list[tuple[str, Callable[[dict], None]]] = [
    ("bajar el denominador al retirar", _baja_el_denominador),
    ("retirar sin ADR", _retirada_sin_adr),
    ("retirar sin las tres cifras", _retirada_sin_las_tres_cifras),
    ("que la retirada suba la cobertura", _la_retirada_sube_la_cobertura),
    ("retirar en la ronda de la medicion", _retirar_en_la_ronda_de_la_medicion),
    ("una cobertura que no cuadra con cubiertas/totales", _cobertura_que_no_cuadra),
    ("una hoja ciega rellenada por el sistema", _hoja_rellenada_por_el_sistema),
]


def _una_regla(
    solo: str | None,
    bandera: str,
    titulo: str,
    ruta: pathlib.Path,
    casos: list[tuple[str, Callable[[dict], None]]],
) -> tuple[int, list[bool]]:
    """Demuestra los rojos de **una** bandera y comprueba que tras restaurar vuelve al verde.

    Devuelve cuantos casos se intentaron y los resultados. Se extrajo a una funcion porque cuatro
    copias del mismo bloque dejaban `main` con catorce ramas y el lint lo tumbaba (PLR0912); una
    regla nueva no deberia costar una refactorizacion de la funcion que las orquesta.
    """
    print(f"\n=== {titulo} ===")
    resultados: list[bool] = []
    intentados = 0
    for etiqueta, mutar in casos:
        if solo and solo != bandera:
            continue
        intentados += 1
        resultados.append(rojo_de_artefacto(ruta, bandera, etiqueta, mutar))

    if not solo or solo == bandera:
        codigo, cola = corre(bandera)
        print(f"\ntras restaurar: rc={codigo}")
        print(f"  {cola}")
        resultados.append(codigo == 0)
    return intentados, resultados


def main() -> int:
    # La salida de `check-rules.py` trae acentos y el terminal de Windows usa cp1252: sin esto, el
    # script muere imprimiendo un rojo que **si** se cazo. Un rojo que no se puede imprimir no se
    # puede demostrar.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    solo = next((a for a in sys.argv[1:] if a.startswith("--solo-")), None)

    resultados: list[bool] = []
    intentados = 0
    for bandera, titulo, ruta, casos in (
        (
            "--solo-coste-con-alcance",
            "ROJO DE R176 · el coste con su alcance y su unidad",
            COSTE,
            CASOS_R176,
        ),
        (
            "--solo-activacion-condicional",
            "ROJO DE R175 · una celula que no aporta no se dispara",
            PRESERVACION,
            CASOS_R175,
        ),
        (
            "--solo-idioma-vocabulario",
            "ROJO DE R178 · el idioma por vocabulario, no por tildes",
            IDIOMA,
            CASOS_R178,
        ),
        (
            "--solo-cobertura-denominador",
            "ROJO DE R179 · retirar una categoria no sube la cobertura",
            COBERTURA,
            CASOS_R179,
        ),
    ):
        cuantos, suyos = _una_regla(solo, bandera, titulo, ruta, casos)
        intentados += cuantos
        resultados.extend(suyos)

    if all(resultados):
        print(f"\n{intentados} rojos demostrados y restaurados; la regla vuelve a estar en verde")
        return 0
    print(f"\n{intentados} rojos intentados y alguno NO se cazo: la puerta tiene un hueco")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
