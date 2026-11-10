"""El pool de la ronda 90: seis celulas con rol, dos activas (T46, R82).

# Por que seis y no dos

R82 exige que la superioridad se mida **cuanto se manifiesta**, no que se recorte el sistema hasta
que solo queden las dos que ganan. Retirar cuatro celulas bajaria la cifra y no seria una mejora:
seria una resta. Lo que se decide aqui es **que rol juega cada una**, y `activa` es solo uno de los
roles.

# De donde sale cada numero

* `margen` viene de `examples/pool-marginal-v89.json` (ronda 89, citado, no re-medido: R14).
* `robustez` se simula sobre `examples/emergence-raw-v2.json` quitando la celda caida (T47).
* `activas` sale de la tabla por `k` de T39: la curva tiene su maximo en dos.

Cero generaciones nuevas (R124).
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "python"))

especificacion = importlib.util.spec_from_file_location(
    "medidor", REPO / "scripts" / "measure-pool-v89.py"
)
assert especificacion is not None
assert especificacion.loader is not None
medidor = importlib.util.module_from_spec(especificacion)
especificacion.loader.exec_module(medidor)

from hecate.runtime.agregacion import verificacion_cruzada  # noqa: E402

SALIDA = REPO / "examples" / "pool-v90.json"


def main() -> int:
    marginal = json.loads(
        (REPO / "examples" / "pool-marginal-v89.json").read_text(encoding="utf-8")
    )
    crudo = json.loads((REPO / "examples" / "emergence-raw-v2.json").read_text(encoding="utf-8"))
    tareas = {
        t["id"]: t
        for t in json.loads((REPO / "examples" / "judge-tasks.json").read_text(encoding="utf-8"))[
            "tareas"
        ]
    }
    orden = list(marginal["ranking_por_aciertos_solos"])
    agrupadas: dict = {}
    for fila in crudo["filas"]:
        agrupadas.setdefault(str(fila["tarea"]), {})[str(fila["celda"])] = fila

    def mide(celdas: list[str]) -> dict:
        resueltas = tokens = n = 0
        for tarea in sorted(agrupadas):
            filas = [agrupadas[tarea][c] for c in celdas if c in agrupadas[tarea]]
            if not filas:
                continue
            ref = str(tareas.get(tarea, {}).get("referencia") or "")
            n += 1
            tokens += sum(int(str(f.get("tokens") or 0)) for f in filas)
            if medidor.acierta(verificacion_cruzada(filas).respuesta, ref):
                resueltas += 1
        return {"celdas": celdas, "tareas": n, "resueltas": resueltas, "tokens": tokens}

    roles = {
        "llama-3.2-3b": {
            "rol": "activa",
            "por_que": (
                "primera del orden y la que mas acierta sola (59/140); aporta +3 de consenso y +4 de "
                "verificacion al quitarla"
            ),
        },
        "qwen2.5-3b": {
            "rol": "activa",
            "por_que": (
                "aporta +2 de consenso y +7 de verificacion, el mayor contraste del pool; es la celda "
                "cuya caida mas cuesta (T47)"
            ),
        },
        "qwen2.5-0.5b": {
            "rol": "reserva_primera",
            "por_que": "entra cuando cae una activa: arrastra 2 de consenso, pero es la menos mala de las reservas",
        },
        "qwen2.5-coder-0.5b": {
            "rol": "reserva_de_contraste",
            "por_que": "entra cuando caen las dos: su delta de verificacion es 0, sostiene el contraste sin moverlo",
        },
        "smollm2-360m": {
            "rol": "reserva_de_contraste",
            "por_que": "segunda reserva de contraste; arrastra, pero con dos activas fuera el pool queda en una celula",
        },
        "smollm2-135m": {
            "rol": "retirada",
            "por_que": (
                "acierta 8 de 140 y aporta 10 618 tokens (el 31 % del gasto del pool de seis); no entra "
                "como reserva. No se borra del inventario: se le quita el rol de consulta"
            ),
        },
    }

    sano = mide(orden[:2])
    activas = orden[:2]
    caidas = []
    for i in range(2):
        caida = activas[i]
        nuevo = [c for c in activas if c != caida] + [orden[2]]
        medida = mide(nuevo)
        caidas.append(
            {
                "cae": caida,
                "entra": orden[2],
                "pool": nuevo,
                "resueltas": medida["resueltas"],
                "tokens": medida["tokens"],
                "delta_resueltas": medida["resueltas"] - sano["resueltas"],
                "delta_tokens": medida["tokens"] - sano["tokens"],
            }
        )
    sin_activas = mide(orden[2:4])

    artefacto = {
        "generado_por": "T46 de la ronda 90 (sobre pool-marginal-v89.json y emergence-raw-v2.json)",
        "reglas": ["R82", "R71", "R95", "R124"],
        "generaciones_nuevas": 0,
        "por_que_seis_celulas": (
            "R82 prohibe recortar el sistema para subir la cifra. Seis celulas con rol, dos activas: "
            "retirar las cuatro que arrastran no es una mejora, es una resta"
        ),
        "orden_de_consulta": orden,
        "roles": roles,
        "composicion": {
            "activas": activas,
            "reservas": [c for c, r in roles.items() if r["rol"].startswith("reserva")],
            "retiradas": [c for c, r in roles.items() if r["rol"] == "retirada"],
            "total_en_el_inventario": len(roles),
        },
        "margen": {
            celda: {
                "delta_consenso": marginal["contribucion_marginal"][celda]["delta_consenso"],
                "delta_verificacion": marginal["contribucion_marginal"][celda][
                    "delta_verificacion"
                ],
                "tokens_que_aporta": marginal["contribucion_marginal"][celda]["tokens_que_aporta"],
                "lectura": marginal["contribucion_marginal"][celda]["lectura"],
                "fuente": "examples/pool-marginal-v89.json (citado, no re-medido: R14)",
            }
            for celda in orden
        },
        "robustez": {
            "pool_sano": sano,
            "caidas": caidas,
            "sin_activas": sin_activas,
            "una_sola_la_mejor": mide(orden[:1]),
            "lectura": (
                "perder `qwen2.5-3b` cuesta 13 tareas y gasta 1 615 tokens MAS: es la celula que "
                "contrasta, no la que acierta. Con ella caida el pool de dos (50) rinde menos que una "
                "sola celula (59), y por eso hay reservas"
            ),
        },
        "resolucion": {"resueltas": "1 tarea", "tokens": "1 token"},
    }
    SALIDA.write_text(json.dumps(artefacto, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"escrito {SALIDA}")
    print(f"  activas: {activas}")
    print(f"  sano: {sano['resueltas']} resueltas / {sano['tokens']} tokens")
    for c in caidas:
        print(
            f"  cae {c['cae']}: {c['delta_resueltas']:+d} resueltas, {c['delta_tokens']:+d} tokens"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
