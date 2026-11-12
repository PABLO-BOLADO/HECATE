"""Publica el recuento de respuestas truncadas por brazo (R156, ADR 0201).

# De donde sale el numero

De un volcado que **ya existe**, no de una medicion nueva: `examples/calidad-banco-v92.json`
guarda los tokens de cada una de las 280 generaciones de la ronda 92 con su `max_tokens`. Una
respuesta cortada tiene `tokens >= max_tokens` exacto, que es una senal binaria y no una
estimacion.

Hasta la fase 3 no hay volcado de la ronda 93 con el tope nuevo, asi que este artefacto **declara
que mide la ronda 92** en un campo propio. No se disfraza de medicion de hoy: `ronda_medida: 92`,
`estado: "heredada"`. La fase 3 lo sustituye con el volcado nuevo y cambia esos dos campos.
"""

from __future__ import annotations

import json
import pathlib

RAIZ = pathlib.Path("c:/Users/josep/OneDrive/Escritorio/HECATE")
VOLCADO = RAIZ / "examples" / "calidad-banco-v92.json"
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
    tope = int(datos.get("max_tokens") or 96)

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

    artefacto = {
        "_que_es": "Recuento de respuestas truncadas por brazo, con su n. R156 y ADR 0201.",
        "_por_que": (
            "La ronda 92 publico un trade entre dos brazos sin contar cuantas respuestas se habian "
            "cortado. Un brazo truncado no es un brazo barato: es otro experimento."
        ),
        "ronda_medida": 92,
        "estado": "heredada",
        "_procedencia": "examples/calidad-banco-v92.json, campo `tokens` de cada generacion",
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
