"""Publica el recuento de respuestas truncadas por brazo (R156, ADR 0201).

# De donde sale el numero

De la medicion **de esta ronda**: `examples/calidad-banco-v93.json`, 175 generaciones con el tope
en `MAX_TOKENS_CAP`. Una respuesta cortada tiene `tokens >= max_tokens` exacto, que es una senal
binaria y no una estimacion.

La version anterior de este artefacto media la ronda 92 (`estado: "heredada"`) porque la fase 3 aun
no habia corrido. Ahora corre la de verdad y la heredada queda como contexto historico dentro del
mismo fichero, sin disfrazarse de medicion de hoy.
"""

from __future__ import annotations

import json
import pathlib

RAIZ = pathlib.Path("c:/Users/josep/OneDrive/Escritorio/HECATE")
VOLCADO = RAIZ / "examples" / "calidad-banco-v93.json"
VOLCADO_92 = RAIZ / "examples" / "calidad-banco-v92.json"
DESTINO = RAIZ / "examples" / "truncamiento-v93.json"

# La direccion del sesgo, escrita ANTES de medir y no deducida del resultado (ADR 0201).
SESGO = {
    "tokens_por_tarea": "baja",
    "nota_del_banco": "baja",
    "latencia_p50": "baja",
    "throughput": "sube",
}


def main() -> int:
    datos = json.loads(VOLCADO.read_text(encoding="utf-8"))
    tope = int(datos["contrato"]["max_tokens"])

    acumulado: dict[str, list[int]] = {}
    for gen in datos.get("generaciones") or []:
        tokens = gen.get("tokens")
        if isinstance(tokens, int):
            acumulado.setdefault(str(gen.get("configuracion")), []).append(tokens)

    brazos = []
    for brazo, tokens in sorted(acumulado.items()):
        n = len(tokens)
        truncadas = sum(1 for t in tokens if t >= tope)
        porcentaje = round(100.0 * truncadas / n, 2)
        brazos.append(
            {
                "brazo": brazo,
                "n": n,
                "truncadas": truncadas,
                "porcentaje": porcentaje,
                "max_tokens": tope,
                "tokens_media": round(sum(tokens) / n, 2),
                "tokens_p95": sorted(tokens)[min(n - 1, round(0.95 * (n - 1)))],
                "no_comparable": porcentaje > 20.0,
                "motivo": (
                    f"{porcentaje} % de las respuestas llego al tope de {tope}: el brazo no "
                    "compite en las mismas condiciones"
                    if porcentaje > 20.0
                    else None
                ),
                "sesgo": dict(SESGO) if porcentaje > 20.0 else {},
            }
        )

    # El historico de la ronda 92, como **contexto** y no como medicion de hoy: sirve para ver de
    # donde venia el brazo, no para sostener nada.
    historico: dict[str, dict[str, object]] = {}
    if VOLCADO_92.is_file():
        previo = json.loads(VOLCADO_92.read_text(encoding="utf-8"))
        tope_92 = int(previo.get("max_tokens") or 96)
        for gen in previo.get("generaciones") or []:
            tokens = gen.get("tokens")
            if not isinstance(tokens, int):
                continue
            cuenta = historico.setdefault(str(gen.get("configuracion")), {"n": 0, "truncadas": 0})
            cuenta["n"] = int(cuenta["n"]) + 1
            if tokens >= tope_92:
                cuenta["truncadas"] = int(cuenta["truncadas"]) + 1
        for cuenta in historico.values():
            n = int(cuenta["n"])
            cuenta["porcentaje"] = round(100.0 * int(cuenta["truncadas"]) / n, 2) if n else 0.0
            cuenta["max_tokens"] = tope_92

    artefacto = {
        "_que_es": "Recuento de respuestas truncadas por brazo, con su n. R156 y ADR 0201.",
        "_por_que": (
            "La ronda 92 publico un trade entre dos brazos sin contar cuantas respuestas se habian "
            "cortado. Un brazo truncado no es un brazo barato: es otro experimento."
        ),
        "ronda_medida": 93,
        "estado": "medida",
        "_procedencia": (
            "examples/calidad-banco-v93.json, campos `tokens` y `truncada` de cada generacion"
        ),
        "_senal": (
            "`tokens >= max_tokens` es el corte. Es exacto para «llego al tope» y conservador para "
            "el caso raro de una respuesta que acaba justo ahi: cuenta de mas, nunca de menos."
        ),
        "_lo_que_el_binario_no_dice": (
            "`finish_reason` no aparece en ingress.rs: el binario no publica por que paro, asi que "
            "el corte solo se puede inferir del recuento."
        ),
        "_umbral_de_comparabilidad": 20.0,
        "_sesgo_escrito_antes_de_medir": SESGO,
        "brazos": brazos,
        "historico_de_la_ronda_92": historico,
        "_por_que_el_historico_no_es_comparable": (
            "el tope de la ronda 92 era 96 y el de esta es el techo del producto: dos instrumentos "
            "distintos sobre el mismo brazo no forman una serie, y con n tan distintos menos"
        ),
    }

    DESTINO.write_text(
        json.dumps(artefacto, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    print(f"  . {DESTINO.relative_to(RAIZ)}: {len(brazos)} brazos, tope {tope}")
    for brazo in brazos:
        marca = "NO COMPARABLE" if brazo["no_comparable"] else "comparable"
        print(
            f"  . {brazo['brazo']:18s} n={brazo['n']:4d} truncadas={brazo['truncadas']:4d} "
            f"({brazo['porcentaje']:5.2f} %) media={brazo['tokens_media']:6.2f} -> {marca}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
