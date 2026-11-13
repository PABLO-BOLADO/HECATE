"""Construye el contrato de generacion de la ronda 93 con sus TRES parametros (R154, ADR 0199).

El contrato de la ronda 92 declaraba uno: la instruccion. `max_tokens` y la plantilla vivian en el
codigo del arnes, sin huella y sin ADR, y el segundo es el que **trunca**.

Este script no inventa el tope: lo deriva del recuento de respuestas cortadas del volcado de la
ronda 92 (`scripts/cuenta-truncadas-v92.py`), que es una senal binaria y no una estimacion.
"""

from __future__ import annotations

import hashlib
import json
import pathlib

RAIZ = pathlib.Path("c:/Users/josep/OneDrive/Escritorio/HECATE")
INSTRUCCION = RAIZ / "examples" / "instruccion-sistema.txt"
VOLCADO_92 = RAIZ / "examples" / "calidad-banco-v92.json"
DESTINO = RAIZ / "examples" / "contrato-generacion-v93.json"

# El tope de la ronda 92, leido del volcado y no de memoria.
TOPE_92 = 96
# El tope de la ronda 93 es **el maximo que el producto puede entregar**: `MAX_TOKENS_CAP = 512`
# en `crates/core/hecate-node/src/ingress.rs`. No es una eleccion de comodidad: es el techo del
# sistema. Por encima de 512 el binario acota la peticion y no la atiende, asi que medir mas arriba
# seria medir una configuracion que no se puede ejecutar (R142).
#
# Se subio de 256 a 512 con una medicion delante: con 256 el brazo sin instruccion seguia
# truncando el **65,38 %** de sus respuestas (26 medidas), frente al 99,29 % con 96. El modelo no
# pide «poco mas»: pide el techo.
TOPE_93 = 512
TOPE_CAP_DEL_BINARIO = 512


def sha256_de(texto: str) -> str:
    """sha256 del texto **sin normalizar**: un salto final cambia la huella (R72)."""
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def truncadas_por_brazo() -> dict[str, dict[str, int | float]]:
    """Recuenta las truncadas del volcado de la ronda 92: `tokens >= tope` es el corte."""
    datos = json.loads(VOLCADO_92.read_text(encoding="utf-8"))
    tope = int(datos.get("max_tokens") or TOPE_92)
    salida: dict[str, dict[str, int | float]] = {}
    for gen in datos.get("generaciones") or []:
        brazo = str(gen.get("configuracion"))
        tokens = gen.get("tokens")
        if not isinstance(tokens, int):
            continue
        cuenta = salida.setdefault(brazo, {"n": 0, "truncadas": 0})
        cuenta["n"] = int(cuenta["n"]) + 1
        if tokens >= tope:
            cuenta["truncadas"] = int(cuenta["truncadas"]) + 1
    for cuenta in salida.values():
        n = int(cuenta["n"])
        cuenta["porcentaje"] = round(100.0 * int(cuenta["truncadas"]) / n, 2) if n else 0.0
    return salida


def main() -> int:
    instruccion = INSTRUCCION.read_text(encoding="utf-8")
    truncadas = truncadas_por_brazo()
    peor = max(truncadas.items(), key=lambda kv: float(kv[1]["porcentaje"]))

    conjunto = {
        "instruccion": instruccion,
        "max_tokens": TOPE_93,
        "plantilla": "completion-crudo",
    }
    huella_conjunto = sha256_de(json.dumps(conjunto, sort_keys=True, ensure_ascii=False))

    contrato = {
        "_que_es": (
            "El contrato de generacion de la ronda 93: TRES parametros, no uno. R154 y ADR 0199."
        ),
        "_por_que": (
            "La ronda 92 declaro la instruccion con huella y dejo fuera `max_tokens` y la "
            "plantilla. El segundo es el que trunca: un tope bajo no devuelve error, devuelve una "
            "respuesta a medias, y el arnes la puntua como respuesta."
        ),
        "_sitio_unico": "examples/instruccion-sistema.txt",
        "instruccion": instruccion,
        "instruccion_ausente": False,
        "sha256_instruccion": sha256_de(instruccion),
        "bytes_instruccion": len(instruccion.encode("utf-8")),
        "max_tokens": TOPE_93,
        "max_tokens_anterior": TOPE_92,
        "plantilla": "completion-crudo",
        "plantilla_detalle": (
            "El arnes manda `prompt` crudo a /v1/completions, sin plantilla de chat: la "
            "instruccion la aplica el binario, no el cliente. Dos plantillas distintas son dos "
            "sistemas distintos aunque compartan instruccion, y por eso la plantilla es un "
            "parametro."
        ),
        "sha256_conjunto": huella_conjunto,
        "_conjunto_canonico": conjunto,
        "_como_se_deriva_el_tope": (
            f"El brazo «{peor[0]}» trunco el {peor[1]['porcentaje']} % de sus respuestas con un "
            f"tope de {TOPE_92} (senal binaria: tokens >= max_tokens). Con 256 el mismo brazo "
            "seguia truncando el 65,38 % (26 medidas), asi que el tope va al techo del producto: "
            f"{TOPE_93} = MAX_TOKENS_CAP. Por encima, el binario acota la peticion y no la "
            "atiende: medir mas arriba seria medir una configuracion que no se puede ejecutar."
        ),
        "tope_es_el_techo_del_binario": TOPE_93 == TOPE_CAP_DEL_BINARIO,
        "_lo_que_el_binario_no_dice": (
            "`finish_reason` no aparece ni una vez en ingress.rs: el binario NO publica por que "
            "paro. El truncamiento se infiere de `tokens >= max_tokens`, que es exacto para «llego "
            "al tope» y conservador para el caso raro de una respuesta que acaba justo ahi."
        ),
        "truncamiento_de_la_ronda_92": {
            brazo: {
                "n": int(cuenta["n"]),
                "truncadas": int(cuenta["truncadas"]),
                "porcentaje": cuenta["porcentaje"],
                "tope": TOPE_92,
                "comparable": float(cuenta["porcentaje"]) <= 20.0,
            }
            for brazo, cuenta in sorted(truncadas.items())
        },
        "_umbral_de_comparabilidad": 20.0,
        "ronda_de_declaracion": 93,
        "consumidores": [
            {
                "nombre": "arnes",
                "ruta": "scripts/measure-banco-v93.py",
                "como": "lee los tres parametros del contrato y publica tokens de cada respuesta",
            },
            {
                "nombre": "binario",
                "ruta": "crates/core/hecate-node/src/ingress.rs",
                "como": "include_str! de la instruccion y `max_tokens` acotado a MAX_TOKENS_CAP",
            },
        ],
    }

    DESTINO.write_text(
        json.dumps(contrato, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    print(f"  . {DESTINO.relative_to(RAIZ)}: tres parametros, tope {TOPE_92} -> {TOPE_93}")
    print(f"  . sha256_conjunto = {huella_conjunto}")
    for brazo, cuenta in sorted(truncadas.items()):
        marca = "comparable" if float(cuenta["porcentaje"]) <= 20.0 else "NO COMPARABLE"
        print(
            f"  . {brazo:18s} n={cuenta['n']:4d} truncadas={cuenta['truncadas']:4d} "
            f"({cuenta['porcentaje']:5.2f} %) -> {marca}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
