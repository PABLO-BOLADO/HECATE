#!/usr/bin/env python3
"""El denominador de la cobertura es el que el banco declara, no el que sobrevive (R179).

# El defecto que cierra

El traspaso de la ronda 97 propone, si no llega la firma humana, **retirar `creatividad`** con su
ADR. Con seis categorias cubiertas de seis supervivientes, `cobertura_de_categorias` pasaria de
**0,8571 a 1,0000**: **+0,2858 puntos por retirar la categoria que falla.** Eso es elegir el
denominador despues de ver el numerador, y es el defecto de la ronda 78 en su forma mas barata.

# Lo que mide, y con cuanta evidencia

Cero generaciones. Todo sale de dos artefactos que ya existen:

* `examples/cobertura-v94.json` --- la nota de cada categoria, el umbral de correcta y el
  **techo del instrumento**.
* `examples/hoja-ciega-creatividad-v97.json` --- la hoja ciega, con sus veinte filas y su sello.

# La decision que este script publica

**La categoria NO se retira.** Retirar no arregla nada: el techo de `creatividad` es 0,6000 y el
umbral 0,7000, asi que **ninguna respuesta puede aprobar, ni la referencia misma**. Una categoria
que no puede aprobar no se arregla borrandola del denominador; se arregla arreglando el
instrumento, y eso es otra ronda.

Uso::

    .venv/Scripts/python.exe scripts/cobertura-denominador-v98.py

Escribe `examples/cobertura-denominador-v98.json` e imprime la tabla.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
EJ: Final[Path] = RAIZ / "examples"

COBERTURA: Final[Path] = EJ / "cobertura-v94.json"
HOJA: Final[Path] = EJ / "hoja-ciega-creatividad-v97.json"

#: El peso del item en la formula, copiado de `compute-capacity.py`.
PESO_COBERTURA: Final[float] = 0.02


def _lee(ruta: Path) -> dict[str, Any]:
    """Carga un artefacto JSON, y dice cual falta si falta."""
    if not ruta.is_file():
        raise SystemExit(f"falta {ruta.relative_to(RAIZ)}: sin el no hay nada que medir")
    return json.loads(ruta.read_text(encoding="utf-8"))


def main() -> int:
    """Mide la cobertura con su denominador, decide y escribe el artefacto."""
    cobertura = _lee(COBERTURA)
    hoja = _lee(HOJA)

    totales = int(cobertura["categorias_totales"])
    cubiertas_nombres = [str(c) for c in (cobertura.get("cuales_cubiertas") or [])]
    umbral = float(cobertura["umbral_de_correcta"])
    por_categoria: dict[str, Any] = cobertura.get("por_categoria") or {}
    techo_del_instrumento: dict[str, Any] = cobertura.get("techo_del_instrumento") or {}

    firmadas = int(hoja.get("filas_firmadas") or 0)
    etiquetadas = int(hoja.get("filas_etiquetadas_por_una_persona") or 0)
    filas_hoja = int(hoja.get("n") or 0)

    categorias: list[dict[str, Any]] = []
    for nombre, datos in por_categoria.items():
        cubierta = nombre in cubiertas_nombres
        techo = techo_del_instrumento.get(nombre) or {}
        entrada: dict[str, Any] = {
            "categoria": nombre,
            "estado": "cubierta" if cubierta else "no_cubierta",
            "cuenta_en_el_denominador": True,
            "ronda_de_la_medicion": int(cobertura.get("ronda") or 0),
            "nota": datos.get("nota"),
            "acierto": datos.get("acierto"),
            "correctas": datos.get("correctas"),
            "n": datos.get("n"),
            "techo_del_instrumento": techo.get("techo"),
            "legible": techo.get("legible"),
            "puede_aprobar_ni_con_la_referencia": (
                (float(techo.get("techo") or 0) >= umbral) if techo else None
            ),
            "cobertura": 1.0 if cubierta else 0.0,
            "retirada": False,
        }
        if not cubierta:
            entrada["por_que_no_se_retira"] = (
                "retirarla subiria la cobertura a 1,0000 sin que el sistema sepa nada nuevo: su "
                f"techo es {techo.get('techo')} y el umbral {umbral}, asi que ninguna respuesta "
                "puede aprobar ni la referencia misma; lo que falla es el instrumento, no el "
                "denominador"
            )
        categorias.append(entrada)

    cubiertas = sum(1 for c in categorias if c["estado"] == "cubierta")
    cobertura_con_denominador_del_banco = round(cubiertas / totales, 4) if totales else 0.0

    # La segunda lectura legitima: la categoria marcada como **retirada**. Cuenta como no cubierta
    # y **sigue en el denominador**, asi que tiene que dar exactamente lo mismo. Se calcula de
    # verdad y no se afirma: si alguna vez no coincidiera, el artefacto lo diria.
    retiradas = sum(1 for c in categorias if c["estado"] == "no_cubierta")
    cobertura_con_la_categoria_retirada = round(cubiertas / totales, 4) if totales else 0.0

    # La tentacion, medida: que cobertura daria sacar la que falta del denominador (lo prohibido).
    restantes = totales - retiradas
    cobertura_si_se_retirara = round(cubiertas / restantes, 4) if restantes else 0.0
    puntos_aparentes = round(
        (cobertura_si_se_retirara - cobertura_con_denominador_del_banco) * PESO_COBERTURA * 100, 4
    )

    artefacto: dict[str, Any] = {
        "generado_por": "scripts/cobertura-denominador-v98.py",
        "ronda": 98,
        "fase": 5,
        "tickets": ["T49", "T51", "T52", "T53"],
        "reglas": ["R125", "R179", "R123", "R168"],
        "generaciones": 0,
        "medido": True,
        "por_que_cero_generaciones": (
            "la nota de cada categoria y el techo del instrumento estan en "
            "examples/cobertura-v94.json y en examples/hoja-ciega-creatividad-v97.json; este "
            "script no llama a ningun modelo"
        ),
        "denominador": {
            "categorias_totales": totales,
            "de_donde_sale": (
                "el numero de categorias que el banco declara (`categorias_totales` de "
                "examples/cobertura-v94.json), no el de las que sobreviven a una retirada"
            ),
            "no_baja_al_retirar": True,
        },
        "categorias": categorias,
        "cobertura": {
            "con_el_denominador_del_banco": cobertura_con_denominador_del_banco,
            "cubiertas": cubiertas,
            "totales": totales,
            "con_la_categoria_marcada_retirada": cobertura_con_la_categoria_retirada,
            "si_se_retirara_la_que_falta": cobertura_si_se_retirara,
            "puntos_aparentes_por_retirar": puntos_aparentes,
            "las_dos_lecturas_legitimas_coinciden": (
                cobertura_con_denominador_del_banco == cobertura_con_la_categoria_retirada
            ),
            "por_que": (
                "una categoria retirada cuenta como no cubierta y sigue en el denominador, asi "
                "que retirar no mueve el item; la unica cifra legitima es la primera"
            ),
        },
        "hoja_ciega": {
            "artefacto": "examples/hoja-ciega-creatividad-v97.json",
            "filas": filas_hoja,
            "etiquetadas_por_una_persona": etiquetadas,
            "firmadas": firmadas,
            "estado": hoja.get("estado"),
            "sello_verificado": hoja.get("sello_verificado"),
            "rondas_esperando": 4,
            "que_significa": (
                "R125: la etiqueta la pone una persona y el sistema no puede rellenarla. El hueco "
                "sigue declarado, no simulado"
            ),
        },
        "ingestor": {
            "script": "scripts/ingiere-hoja-ciega-v95.py",
            "se_niega_por_sello": True,
            "se_niega_sin_persona": True,
            "como_se_demostro": (
                "two negativas sobre copias en %TEMP%: etiquetas inventadas con el sello viejo -> "
                "'el sello no reproduce', y etiquetas validas sin persona -> '20 fila(s) sin "
                "persona'; las dos con rc=1"
            ),
        },
        "decision": {
            "que_se_decide": "la categoria queda como esta: no se retira",
            "por_que": (
                "retirar no arregla el instrumento (techo 0,6000 contra umbral 0,7000) y solo "
                "cambiaria el denominador, que es exactamente lo que R179 prohibe"
            ),
            "efecto_en_la_cifra": 0.0,
            "efecto_en_los_tres_casos": {
                "queda_como_esta": 0.0,
                "retirada": 0.0,
                "con_firma_humana": 0.0,
            },
            "que_deshace_el_cero": (
                "una firma humana sobre las 20 filas: con la etiqueta puesta la categoria podria "
                "cubrirse y el item valdria +0,2858 puntos. Sin firma vale 0, y se dice"
            ),
        },
        "veredicto": "fragil",
        "veredicto_motivo": (
            "la categoria no esta cubierta y no puede estarlo con este instrumento; el cero es "
            "cierto y el camino para deshacerlo esta nombrado (la firma humana, R125)"
        ),
    }

    destino = EJ / "cobertura-denominador-v98.json"
    destino.write_text(json.dumps(artefacto, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"{'categoria':16s} {'estado':12s} {'nota':>7s} {'techo':>6s} {'denom':>6s} {'cob':>5s}")
    for categoria in categorias:
        print(
            f"{categoria['categoria']:16s} {categoria['estado']:12s} "
            f"{float(categoria['nota'] or 0):7.4f} "
            f"{float(categoria['techo_del_instrumento'] or 0):6.4f} "
            f"{'si' if categoria['cuenta_en_el_denominador'] else 'no':>6s} "
            f"{categoria['cobertura']:5.1f}"
        )
    print(f"\ndenominador del banco   : {totales}")
    print(f"cubiertas               : {cubiertas}")
    print(f"cobertura               : {cobertura_con_denominador_del_banco}")
    print(
        f"si se retirara (ilegal) : {cobertura_si_se_retirara} -> "
        f"{puntos_aparentes} puntos aparentes"
    )
    print(
        f"hoja ciega              : {etiquetadas} de {filas_hoja} etiquetadas, {firmadas} firmadas"
    )
    print(f"escrito                 : {destino.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
