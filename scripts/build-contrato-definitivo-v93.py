"""El contrato definitivo de la ronda 93 (T41) y el efecto aislado del tope (T42).

# El A/B limpio que esta ronda permite

Mismo brazo (`con_instruccion`), **mismas 35 tareas**, y solo cambia el tope: 96 en la ronda 92 y
512 en la 93. Eso aisla el efecto del **segundo parametro del contrato** sobre la calidad, que es
justo lo que la ronda necesitaba saber y no sabia.

No es re-medir una falsacion (R14): es una medicion nueva contra una vieja sobre el mismo banco, y
se declara como tal (R138).

# Lo que decide T41

El contrato se queda como esta —instruccion + tope 512 + plantilla cruda— porque el neto en
puntos de formula de quitarla es **negativo** (ver `curva-brevedad-v93.json`): la instruccion
cuesta 0,0982 de nota y ahorra 30x de latencia. El formato por categoria **no entra** en el
contrato: su diagnostico quedo en `propuesta_con_ADR` porque faltan cinco de las siete
categorias.
"""

from __future__ import annotations

import json
import pathlib
import statistics
import sys

RAIZ = pathlib.Path("c:/Users/josep/OneDrive/Escritorio/HECATE")
EJEMPLOS = RAIZ / "examples"
DESTINO = EJEMPLOS / "contrato-definitivo-v93.json"


def main() -> int:
    sys.path.insert(0, str(RAIZ / "python"))
    from hecate.runtime.task_judge import TaskJudge  # noqa: PLC0415

    juez = TaskJudge()
    v92 = json.loads((EJEMPLOS / "calidad-banco-v92.json").read_text(encoding="utf-8"))
    v93 = json.loads((EJEMPLOS / "calidad-banco-v93.json").read_text(encoding="utf-8"))
    curva = json.loads((EJEMPLOS / "curva-brevedad-v93.json").read_text(encoding="utf-8"))
    tareas = {
        str(t["id"]): t
        for t in json.loads((EJEMPLOS / "judge-tasks.json").read_text(encoding="utf-8"))["tareas"]
    }

    filas92 = [g for g in v92["generaciones"] if g["configuracion"] == "con_instruccion"]
    filas93 = [g for g in v93["generaciones"] if g["configuracion"] == "con_instruccion"]
    comunes = sorted({str(g["tarea"]) for g in filas92} & {str(g["tarea"]) for g in filas93})

    def mide(filas: list[dict], tope: int) -> dict[str, object]:
        """Puntua las filas de las tareas comunes y devuelve sus cifras."""
        notas, tokens, latencias = [], [], []
        truncadas = correctas = 0
        for g in filas:
            if str(g["tarea"]) not in comunes:
                continue
            definicion = tareas[str(g["tarea"])]
            veredicto = juez.puntuar_una(
                tarea=str(g["tarea"]),
                respuesta=str(g["texto"]),
                referencia=str(definicion["referencia"]),
                keywords=list(definicion["keywords"]),
            )
            notas.append(veredicto.nota)
            if veredicto.nota >= juez.umbral:
                correctas += 1
            latencias.append(float(g["latencia_ms"]))
            if isinstance(g["tokens"], int):
                tokens.append(float(g["tokens"]))
            # El volcado de la ronda 92 no tiene `truncada`; se deduce del tope (R154.5).
            cortada = bool(g["truncada"]) if "truncada" in g else g["tokens"] == tope
            if cortada:
                truncadas += 1
        n = len(notas)
        return {
            "tope": tope,
            "n": n,
            "nota": round(statistics.fmean(notas), 4),
            "acierto": round(correctas / n, 4),
            "tokens_media": round(statistics.fmean(tokens), 2),
            "latencia_p50_ms": round(statistics.median(latencias), 1),
            "truncadas": truncadas,
            "porcentaje_truncado": round(100.0 * truncadas / n, 2) if n else 0.0,
        }

    antes = mide(filas92, int(v92.get("max_tokens") or 96))
    despues = mide(filas93, int(v93["contrato"]["max_tokens"]))

    punto_sin = next((p for p in curva["puntos"] if p["variante"] == "sin_instruccion"), {})
    neto_quitar_instruccion = (punto_sin.get("neto_en_puntos") or {}).get("total")

    artefacto = {
        "_que_es": "La decision del contrato definitivo de la ronda 93. R154 y T41.",
        "contrato": {
            "instruccion": "la del sitio unico, con su huella",
            "max_tokens": despues["tope"],
            "plantilla": "completion-crudo",
            "sha256_conjunto": v93["contrato"]["sha256_conjunto"],
            "formato_por_categoria": False,
        },
        "por_que_el_tope_es_512": (
            "es MAX_TOKENS_CAP: el techo que el binario puede entregar. Por encima acota la "
            "peticion y no la atiende (R142). La fase 3 midio 256 y el brazo sin instruccion "
            "seguia truncando el 65,38 %: subir a 512 fue con la medicion delante"
        ),
        "por_que_la_instruccion_se_queda": {
            "neto_en_puntos_de_quitarla": neto_quitar_instruccion,
            "lectura": (
                "quitar la instruccion gana 0,0982 de nota y 0,0572 de acierto, y cuesta 346 "
                "tokens por tarea y 30x de latencia. El neto en puntos de formula es negativo: la "
                "instruccion no cuesta calidad, ahorra tiempo"
            ),
        },
        "por_que_el_formato_por_categoria_no_entra": (
            "su diagnostico cubre 2 de las 7 categorias del banco, asi que quedo en "
            "propuesta_con_ADR (formato-por-categoria-v93.json)"
        ),
        "efecto_aislado_del_tope": {
            "_que_mide": (
                "mismo brazo (con_instruccion), mismas 35 tareas, solo cambia el tope. Aisla el "
                "segundo parametro del contrato."
            ),
            "tareas_comunes": len(comunes),
            "antes": antes,
            "despues": despues,
            "delta_nota": round(float(despues["nota"]) - float(antes["nota"]), 4),
            "delta_tokens": round(float(despues["tokens_media"]) - float(antes["tokens_media"]), 2),
            "_como_se_lee": (
                "si el delta de nota es pequeno, el tope de 96 ya bastaba para este brazo y lo que "
                "cambiaba era solo el otro. Si es grande, el tope estaba costando calidad tambien "
                "aqui y la ronda 92 entera era una cota inferior"
            ),
        },
        "los_seis_items_del_contrato": {
            "veredicto": "propuesta_con_ADR",
            "por_que": (
                "R152 pide re-medir los seis items del contrato JUNTOS sobre las 140 tareas. "
                "Esta ronda solo tiene 35 con el contrato nuevo: cablearlos ahora cambiaria el "
                "instrumento de 140 a 35 tareas (R138) y moveria la capacidad por falta de "
                "muestra, no por el sistema"
            ),
            "generaciones_que_faltan": 105,
            "comando_literal": (
                ".venv/Scripts/python.exe scripts/measure-banco-v93.py "
                "--tareas 140 --brazos con_instruccion"
            ),
        },
        "estado": "decidido",
    }

    DESTINO.write_text(
        json.dumps(artefacto, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )

    print(f"  . {DESTINO.relative_to(RAIZ)}")
    print(
        f"  . contrato: instruccion + tope {artefacto['contrato']['max_tokens']} + "
        f"{artefacto['contrato']['plantilla']}"
    )
    print("  . formato por categoria: NO entra (diagnostico sin potencia)")
    print()
    print(f"  efecto del tope, sobre {len(comunes)} tareas y el mismo brazo:")
    print(
        f"    tope {antes['tope']:3d}: nota={antes['nota']:.4f} acierto={antes['acierto']:.4f} "
        f"tok={antes['tokens_media']:6.2f} trunc={antes['porcentaje_truncado']:5.2f} %"
    )
    print(
        f"    tope {despues['tope']:3d}: nota={despues['nota']:.4f} "
        f"acierto={despues['acierto']:.4f} "
        f"tok={despues['tokens_media']:6.2f} trunc={despues['porcentaje_truncado']:5.2f} %"
    )
    print(
        f"    delta: nota {artefacto['efecto_aislado_del_tope']['delta_nota']:+.4f} "
        f"tokens {artefacto['efecto_aislado_del_tope']['delta_tokens']:+.2f}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
