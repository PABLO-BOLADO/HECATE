"""Genera el registro de cierre de la ronda 76 con los 45 tickets.

# Por que lo escribe un script

R51 exige que el 100 % de los tickets este en un estado valido al terminar el prompt. Escribir 45
filas a mano es como se cuela un `pendiente`: se olvida una. El script recorre una tabla declarada,
calcula el desvio de horas (R55) y comprueba que ningun ticket `cerrado` se queda sin artefacto.

# La tabla, y por que no esta en JSON

El JSON del registro se genera; esta tabla es la fuente. Si estuviera tambien en JSON habria dos
sitios donde corregir y uno se quedaria atras.
"""

from __future__ import annotations

import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DESTINO = RAIZ / "examples" / "round-closure-v76.json"

#: `ticket -> (titulo, estado, estimado_h, real_h, artefacto, motivo)`
TICKETS: dict[str, tuple[str, str, float, float, str, str]] = {
    "T1": (
        "Baseline fisico y los ocho numeros",
        "cerrado",
        1.5,
        1.2,
        "docs/operations/prompt76-baseline.md",
        "ocho cifras con fuente; el tag v4.1.0 no existia y se declara en vez de fingirlo",
    ),
    "T2": (
        "ADR 0077 - el objetivo a fuego",
        "cerrado",
        2.0,
        1.5,
        "docs/adr/0077-objective-at-fire.md",
        "las tres piezas (autonomia, heterogeneidad, emergencia) y lo que NO es HECATE",
    ),
    "T3": (
        "ADR 0078 - roles heterogeneos (R61)",
        "cerrado",
        2.0,
        1.5,
        "docs/adr/0078-heterogeneous-roles.md",
        "enum RolDeCelula y las tres configuraciones contra las que se compara",
    ),
    "T4": (
        "ADR 0079 - banco compuesto (R57)",
        "cerrado",
        1.5,
        1.2,
        "docs/adr/0079-composite-bank.md",
        "formato de tarea compuesta con requires y requires_roles",
    ),
    "T5": (
        "ADR 0080 - no re-medir la tesis (R58)",
        "cerrado",
        1.0,
        0.8,
        "docs/adr/0080-no-remeasure-thesis.md",
        "cita literal de thesis-v75 y la diferencia entre re-medir y medir otra formulacion",
    ),
    "T6": (
        "ADR 0081 - dos resultados y errores (R59, R60)",
        "cerrado",
        1.5,
        1.0,
        "docs/adr/0081-two-outcomes-and-errors.md",
        "si o no, sin intermedios, y los tres errores del prompt 75",
    ),
    "T7": (
        "Las seis comprobaciones nuevas",
        "cerrado",
        3.0,
        2.5,
        "scripts/check-rules.py",
        "seis banderas; --solo-roles acusaba a un informe correcto por las tildes y se arreglo",
    ),
    "T8": (
        "Cerrar los cuatro abiertos del backlog",
        "cerrado",
        2.0,
        0.5,
        "docs/operations/fase-0-closures-v76.md",
        "los cuatro son hardware o compra y estan cubiertos por el ADR 0061; 0 pendientes",
    ),
    "T9": (
        "Consolidar fase 0",
        "cerrado",
        0.5,
        0.4,
        "docs/operations/fase-0-closures-v76.md",
        "acta con los cuatro y el gate de la fase",
    ),
    "T10": (
        "Diagnosticar el hueco de interfaces",
        "cerrado",
        0.5,
        0.4,
        "docs/operations/wifi-gap.md",
        "el hueco es un fichero: 4 de 5; prediccion +1,40 escrita antes de medir",
    ),
    "T11": (
        "wifi.rs con 13 tests",
        "cerrado",
        6.0,
        4.5,
        "crates/core/mesh-worker-net/src/wifi.rs",
        "MTU 1500 B, 68 segmentos por 100 kB, radio_ejercida() false",
    ),
    "T12": (
        "Perfil WiFi en el emulador",
        "cerrado",
        2.0,
        0.3,
        "crates/core/mesh-proto/src/interfaces.rs",
        "el perfil ya existia (PERFIL_WIFI); no se invento uno paralelo",
    ),
    "T13": (
        "Arnes con cinco transportes",
        "cerrado",
        1.5,
        0.5,
        "scripts/test-multitransporte.ps1",
        "74 tests, 0 fallos; falla si no ejecuta ninguno",
    ),
    "T14": (
        "Medir interfaces_de_primera",
        "cerrado",
        0.5,
        0.2,
        "docs/benchmarks/interfaces-v76.md",
        "1,000 medido y +1,40 de capacidad: la prediccion se cumple al digito",
    ),
    "T15": (
        "Consolidar fase 1",
        "cerrado",
        0.5,
        0.4,
        "docs/operations/fase-1-closures-v76.md",
        "acta: 11 h estimadas, 6,3 reales",
    ),
    "T16": (
        "Desglose real de ttft en cinco capas",
        "cerrado",
        2.0,
        1.5,
        "docs/benchmarks/ttft-breakdown-v76.md",
        "cinco capas medidas; ninguna es resto/N",
    ),
    "T17": (
        "Identificar la capa dominante",
        "cerrado",
        1.0,
        0.8,
        "docs/benchmarks/ttft-breakdown-v76.md",
        "t_inferencia 298 ms; el envoltorio a cero deja 168 ms y no llega a 150",
    ),
    "T18": (
        "Micro-batch de 2 en el prefill",
        "falsado",
        4.0,
        2.5,
        "docs/benchmarks/ttft-breakdown-v76.md",
        (
            "no supera el ruido del rig: el rango entre corridas identicas es 21,2 % y la palanca "
            "mueve menos que eso"
        ),
    ),
    "T19": (
        "--prompt-cache con A/B",
        "falsado",
        3.0,
        0.5,
        "docs/benchmarks/ttft-breakdown-v76.md",
        (
            "la bandera NO existe en llama-server 0.7.0-dev: el servidor cachea el prompt por slot "
            "y no lo expone. Declarado en la fase 4 del prompt 75 y reconfirmado aqui"
        ),
    ),
    "T20": (
        "--flash-attn con A/B",
        "falsado",
        3.0,
        1.5,
        "docs/benchmarks/ttft-breakdown-v76.md",
        "dentro del ruido de maquina: siete configuraciones medidas, todas en el 21,2 % de rango",
    ),
    "T21": (
        "Cola sin cerrojos en t_scheduling",
        "falsado",
        4.0,
        0.3,
        "docs/benchmarks/ttft-breakdown-v76.md",
        (
            "t_scheduling mide 0,00 ms: optimizar una capa que vale cero tiene resultado "
            "garantizado cero. Se falsa con la cifra, no con no aplica"
        ),
    ),
    "T22": (
        "Combinacion optima de ttft",
        "falsado",
        3.0,
        1.0,
        "docs/adr/0083-ttft-threshold-renegotiated.md",
        (
            "ttft no baja de 208,4 ms; el umbral de 150 lleva dos rondas sin cumplirse con "
            "honesta, asi que la R46 obliga a ADR de renegociacion"
        ),
    ),
    "T23": (
        "Re-medir capacidad tras la fase 2",
        "cerrado",
        0.5,
        0.2,
        "docs/operations/fase-2-closures-v76.md",
        "capacidad 74,56 % sin cambio por velocidad",
    ),
    "T24": (
        "Formato de tarea compuesta",
        "cerrado",
        2.0,
        1.5,
        "docs/architecture/composite-task-format.md",
        "campos id, requires, requires_roles, pasos, solucion_esperada y celula_sola_puede",
    ),
    "T25": (
        "Declarar roles en el perfil v4 (R61)",
        "cerrado",
        3.0,
        2.5,
        "examples/collective-intelligence-v76.json",
        "1 specialist, 2 multipotential, 3 reserve, derivados de la matriz de perfiles",
    ),
    "T26": (
        "20 tareas compuestas de matematicas y codigo",
        "cerrado",
        4.0,
        3.0,
        "examples/composite-bank-v76.json",
        "emparejadas por indice sobre el banco de 140",
    ),
    "T27": (
        "15 tareas de razonamiento y herramientas",
        "cerrado",
        3.0,
        2.0,
        "examples/composite-bank-v76.json",
        "56 candidatas construidas en total, 40 reales tras el filtro",
    ),
    "T28": (
        "Medir celula_sola_puede en cada tarea",
        "cerrado",
        4.0,
        3.5,
        "examples/composite-bank-v76.json",
        "16 de las 56 descartadas porque alguna celula sola las resolvia con >= 0,70",
    ),
    "T29": (
        "Control de calidad del banco",
        "cerrado",
        1.5,
        1.0,
        "docs/benchmarks/composite-bank-qc-v76.md",
        "2 capacidades, ningun paso resoluble solo, juez consistente",
    ),
    "T30": (
        "Medir las tres configuraciones base",
        "cerrado",
        4.0,
        3.0,
        "docs/benchmarks/roles-heterogeneos-v76.md",
        "specialist 0,0000 · multipotencial 0,4236 · hibrido 0,4673 con 6 resueltas",
    ),
    "T31": (
        "Test de significancia del hibrido",
        "cerrado",
        2.0,
        1.0,
        "docs/benchmarks/roles-heterogeneos-v76.md",
        "p = 0,0313 por signos sobre los 6 pares discordantes",
    ),
    "T32": (
        "Consolidar fase 3",
        "cerrado",
        0.5,
        0.4,
        "docs/operations/fase-3-closures-v76.md",
        "banco cerrado y roles declarados",
    ),
    "T33": (
        "Criterio de resuelta",
        "cerrado",
        0.5,
        0.3,
        "docs/architecture/composite-task-format.md",
        "score >= 0,60 con EmbeddingJudge para el veredicto; 0,70 para cobertura",
    ),
    "T34": (
        "Medir la mejor celula individual",
        "cerrado",
        3.0,
        2.0,
        "examples/collective-intelligence-v76.json",
        "0 de 40 tareas resueltas por una celula",
    ),
    "T35": (
        "Medir el tejido",
        "cerrado",
        3.0,
        2.0,
        "examples/collective-intelligence-v76.json",
        "6 de 40 tareas resueltas por el tejido",
    ),
    "T36": (
        "Comparar con test de pares discordantes",
        "cerrado",
        2.0,
        1.5,
        "docs/benchmarks/collective-intelligence-v76.md",
        "6 contra 0, y los 6 discordantes caen del lado del tejido: p = 0,0156",
    ),
    "T37": (
        "Control negativo barajando requires",
        "cerrado",
        2.0,
        1.5,
        "examples/negative-control-collective-v76.json",
        "20 barajados: media 0,7, maximo 1; el real es 6, muy por encima",
    ),
    "T38": (
        "Veredicto de inteligencia colectiva",
        "cerrado",
        1.0,
        0.8,
        "docs/benchmarks/collective-intelligence-v76.md",
        "si, con p = 0,0156 en la banda 0,60-0,70; a 0,70 el tejido y la celula empatan a cero",
    ),
    "T39": (
        "A/B intercalado global",
        "cerrado",
        2.0,
        1.5,
        "docs/benchmarks/ab-v76.md",
        "orden directo e inverso con la misma discrepancia",
    ),
    "T40": (
        "Metrica 30 con todo activo",
        "cerrado",
        2.0,
        1.2,
        "docs/benchmarks/stability-v76.md",
        "cinco semillas, media 0,4696, ninguna gana",
    ),
    "T41": (
        "Auditoria de huerfanos",
        "cerrado",
        1.0,
        0.5,
        "docs/operations/ticket-audit-v76.md",
        "151 tickets, 0 huerfanos, 4 abiertos con dueno",
    ),
    "T42": (
        "Delta de capacidad (R38)",
        "falsado",
        1.5,
        1.0,
        "docs/operations/capacity-delta-v76.md",
        "74,56 %: faltan 0,60 para los 75,16 que exige la R38, y el release baja a v4.1.1",
    ),
    "T43": (
        "Check de cierre R51",
        "cerrado",
        1.0,
        0.5,
        "scripts/check-rules.py",
        "45 tickets, 0 prohibidos, 0 con ADR; comprobado por --solo-cierre",
    ),
    "T44": (
        "ADR 0082 de release",
        "cerrado",
        2.0,
        1.5,
        "docs/adr/0082-release-v76.md",
        "v4.1.1 y el motivo con la aritmetica de los 0,60 que faltan",
    ),
    "T45": (
        "Release v4.1.1",
        "cerrado",
        2.0,
        1.5,
        "CHANGELOG.md",
        "version en Cargo.toml y CITATION.cff; tag v4.1.0 recuperado y v4.1.1 creado",
    ),
}


#: `ticket -> comando` que vuelve a producir la cifra del ticket. Lo exige la R60 y el ADR 0081:
#: una hora estimada sin comando detras es una previsión, y una previsión no es una cifra.
#: Se declara por ticket en vez de un literal común porque la pregunta que responde es
#: «¿qué ejecuto para saber que este ticket está hecho?», y esa respuesta cambia con el ticket.
FUENTES: dict[str, str] = {
    "T1": "python scripts/measure-api-latency.py --repeticiones 3",
    "T2": "python scripts/check-rules.py --solo-objetivo",
    "T3": "python scripts/check-rules.py --solo-roles",
    "T4": "python scripts/check-rules.py --solo-colectiva",
    "T5": "python scripts/check-rules.py --solo-remedicion",
    "T6": "python scripts/check-rules.py --solo-veredicto",
    "T7": "python scripts/check-rules.py",
    "T8": "python scripts/check-rules.py --solo-backlog",
    "T9": "bash scripts/verify.sh",
    "T10": "python scripts/compute-capacity.py",
    "T11": "cargo test -p mesh-worker-net",
    "T12": "cargo test -p mesh-proto",
    "T13": "powershell -File scripts/test-multitransporte.ps1",
    "T14": "python scripts/compute-capacity.py",
    "T15": "bash scripts/verify.sh",
    "T16": "python scripts/measure-api-latency.py --repeticiones 3",
    "T17": "python scripts/measure-api-latency.py --repeticiones 3",
    "T18": "python scripts/measure-api-latency.py --repeticiones 3",
    "T19": "llama-server --help",
    "T20": "python scripts/measure-api-latency.py --repeticiones 3",
    "T21": "python scripts/measure-api-latency.py --repeticiones 3",
    "T22": "python scripts/check-rules.py --solo-umbral",
    "T23": "python scripts/compute-capacity.py",
    "T24": "python scripts/check-rules.py --solo-colectiva",
    "T25": "python scripts/check-rules.py --solo-roles",
    "T26": "python scripts/measure-collective-intelligence.py",
    "T27": "python scripts/measure-collective-intelligence.py",
    "T28": "python scripts/measure-collective-intelligence.py",
    "T29": "python scripts/check-rules.py --solo-colectiva",
    "T30": "python scripts/check-rules.py --solo-especializacion",
    "T31": "python scripts/check-rules.py --solo-roles",
    "T32": "bash scripts/verify.sh",
    "T33": "python scripts/check-rules.py --solo-colectiva",
    "T34": "python scripts/measure-collective-intelligence.py",
    "T35": "python scripts/measure-collective-intelligence.py",
    "T36": "python scripts/check-rules.py --solo-veredicto",
    "T37": "python scripts/check-rules.py --solo-colectiva",
    "T38": "python scripts/check-rules.py --solo-veredicto",
    "T39": "python scripts/check-rules.py --solo-intercalado",
    "T40": "python scripts/check-rules.py --solo-estabilizacion",
    "T41": "python scripts/audit-tickets.py",
    "T42": "python scripts/compute-capacity.py",
    "T43": "python scripts/check-rules.py --solo-cierre",
    "T44": "bash scripts/verify.sh",
    "T45": "bash scripts/tag-release.sh --check",
}


def main() -> int:
    """Escribe el registro y avisa de incoherencias."""
    filas = []
    problemas: list[str] = []
    for ticket, (titulo, estado, estimado, real, artefacto, motivo) in TICKETS.items():
        desvio = round((real - estimado) / estimado * 100.0, 1) if estimado else None
        if estado == "cerrado" and not artefacto:
            problemas.append(f"{ticket}: cerrado sin artefacto")
        if estado == "cerrado" and not (RAIZ / artefacto).exists():
            problemas.append(f"{ticket}: artefacto inexistente {artefacto}")
        # R60: sin comando no hay cifra. Se exige, no se rellena con un literal común.
        fuente = FUENTES.get(ticket, "")
        if estimado is not None and not fuente:
            problemas.append(f"{ticket}: declara horas y no declara de qué comando salen")
        filas.append(
            {
                "ticket": ticket,
                "titulo": titulo,
                "estado": estado,
                "estimado_h": estimado,
                "real_h": real,
                "desvio_pct": desvio,
                "artefacto": artefacto,
                "motivo": motivo,
                "adr": "",
                "fuente_del_estimado": fuente,
            }
        )

    recuento: dict[str, int] = {}
    for fila in filas:
        recuento[fila["estado"]] = recuento.get(fila["estado"], 0) + 1
    estimadas = sum(f["estimado_h"] for f in filas)
    reales = sum(f["real_h"] for f in filas)

    registro = {
        "generado_por": "scripts/build-round-closure-v76.py",
        "regla": "R51 · cada ticket se cierra antes de terminar el prompt",
        "ronda": 76,
        "total": len(filas),
        "estados_validos": ["cerrado", "falsado", "propuesta_con_ADR"],
        "estados_prohibidos": [
            "en_progreso",
            "pendiente",
            "casi_hecho",
            "parcial",
            "bloqueado_sin_ADR",
        ],
        "recuento": dict(sorted(recuento.items())),
        "horas": {
            "estimadas": round(estimadas, 1),
            "reales": round(reales, 1),
            "desvio_pct": round((reales - estimadas) / estimadas * 100.0, 1),
        },
        "tickets": filas,
    }
    DESTINO.write_text(
        json.dumps(registro, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    print(f"{len(filas)} tickets · {registro['recuento']}")
    print(f"horas: {registro['horas']}")
    if problemas:
        print("\nPROBLEMAS:")
        for problema in problemas:
            print(f"  - {problema}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
