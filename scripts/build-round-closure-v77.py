"""Genera el registro de cierre de la ronda 77 con los 48 tickets.

# Por que lo escribe un script

R51 exige que el 100 % de los tickets este en un estado valido al terminar el prompt. Escribir 48
filas a mano es como se cuela un `pendiente`: se olvida una. El script recorre una tabla declarada,
calcula el desvio de horas (R55), exige **la fuente del estimado** (R60) y comprueba que ningun
ticket `cerrado` se quede sin artefacto.

# La tabla, y por que no esta en JSON

El JSON del registro se genera; esta tabla es la fuente. Si estuviera tambien en JSON habria dos
sitios donde corregir y uno se quedaria atras.
"""

from __future__ import annotations

import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DESTINO = RAIZ / "examples" / "round-closure-v77.json"

#: `ticket -> (titulo, estado, estimado_h, real_h, artefacto, motivo)`
TICKETS: dict[str, tuple[str, str, float, float, str, str]] = {
    "T1": (
        "Baseline fisico y los ocho numeros",
        "cerrado",
        1.5,
        1.0,
        "docs/operations/prompt77-baseline.md",
        "ocho cifras con comando; y la premisa del +2,00 desmontada leyendo la formula",
    ),
    "T2": (
        "ADR 0084 - el objetivo a fuego v2",
        "cerrado",
        2.0,
        1.5,
        "docs/adr/0084-objective-at-fire-v2.md",
        "la doble naturaleza (intersticio + suma) como columna obligatoria",
    ),
    "T3": (
        "ADR 0085 - dos bandas distintas",
        "cerrado",
        1.5,
        1.0,
        "docs/adr/0085-two-bands.md",
        "0,60 composicion basica; 0,70 composicion robusta; tras 2 rondas se renegocia",
    ),
    "T4": (
        "ADR 0086 - matriz de especializacion",
        "cerrado",
        1.5,
        1.2,
        "docs/adr/0086-specialization-matrix.md",
        "A/B/C/D y las dimensiones declaradas ANTES de medir",
    ),
    "T5": (
        "ADR 0087 - el paper",
        "cerrado",
        1.5,
        1.0,
        "docs/adr/0087-paper.md",
        "ocho secciones, el resultado negativo se publica",
    ),
    "T6": (
        "ADR 0088 - banda 0,70 por causa",
        "cerrado",
        1.5,
        1.2,
        "docs/adr/0088-band-070-cause.md",
        "tres hipotesis y ejecutar la mas barata primero",
    ),
    "T7": (
        "Cinco comprobaciones nuevas en check-rules",
        "cerrado",
        3.0,
        2.5,
        "scripts/check-rules.py",
        "R62-R66; --solo-doble-naturaleza acuso un informe correcto y se arreglo la comprobacion",
    ),
    "T8": (
        "Cerrar los pendientes del backlog",
        "cerrado",
        0.5,
        0.5,
        "docs/operations/ticket-audit-v77.md",
        "4 abiertos, todos hardware, 0 pendientes; no habia nada de software",
    ),
    "T9": (
        "Ampliar el banco de 40 a 61",
        "cerrado",
        4.0,
        3.0,
        "examples/composite-bank-v77.json",
        "84 candidatas, 61 reales, 23 descartadas; --por-par 6 declarado antes",
    ),
    "T10": (
        "Banda 0,60 en el banco ampliado",
        "cerrado",
        2.0,
        1.0,
        "docs/benchmarks/collective-intelligence-v77.md",
        "7 de 61 con p = 0,0078: crece y mejora frente a 6 de 40",
    ),
    "T11": (
        "Banco compuesto independiente (validacion)",
        "falsado",
        4.0,
        2.0,
        "docs/benchmarks/collective-intelligence-validation-v77.md",
        (
            "NO se reproduce: 1 de 49 con p = 0,50, y el control negativo alcanza el valor real. "
            "El hibrido pierde el score contra multipotencial (-0,0014)"
        ),
    ),
    "T12": (
        "Analisis de que tareas gana el tejido",
        "cerrado",
        2.0,
        1.5,
        "docs/benchmarks/collective-intelligence-analysis-v77.md",
        "creatividad en 4 de las 7; la hipotesis de ganancia de formato queda declarada",
    ),
    "T13": (
        "Control negativo en el banco ampliado",
        "cerrado",
        1.5,
        1.0,
        "examples/negative-control-collective-v77.json",
        "media 0,8 y maximo 3 frente a 7 reales: el barajado no lo reproduce",
    ),
    "T14": (
        "Consolidar fase 1",
        "cerrado",
        0.5,
        0.4,
        "docs/operations/fase-1-closures-v77.md",
        "acta con las dos mediciones juntas y el veredicto condicionado",
    ),
    "T15": (
        "H1 - el banco no es componible a 0,70",
        "cerrado",
        3.0,
        1.5,
        "docs/benchmarks/banda-070-causa-v77.md",
        "parcialmente cierta: 6 tareas en [0,60,0,70), 1 por encima, maximo 0,7493",
    ),
    "T16": (
        "H2 - el pool no alcanza 0,70",
        "falsado",
        1.5,
        0.5,
        "docs/benchmarks/banda-070-causa-v77.md",
        "el pool SI alcanza: 30 de 122 pasos con la mejor celula >= 0,70, maximo 1,0000",
    ),
    "T17": (
        "H3 - la coordinacion no compone a 0,70",
        "cerrado",
        4.0,
        2.0,
        "docs/benchmarks/banda-070-causa-v77.md",
        "cierta y es la causa: la concatenacion resta en 51 de 61, holgura mediana -0,1619",
    ),
    "T18": (
        "Decision - es alcanzable la banda 0,70",
        "cerrado",
        1.0,
        0.8,
        "docs/benchmarks/banda-070-causa-v77.md",
        "alcanzable (0,7493); lo que falla es la politica, no el umbral",
    ),
    "T19": (
        "P1 - truncar al registro de la referencia",
        "falsado",
        2.5,
        1.0,
        "docs/benchmarks/banda-070-causa-v77.md",
        (
            "truncar EMPEORA: 7 de 61 -> 1 de 59; score 0,4590 -> 0,4000. El relleno no era "
            "la causa, aunque las respuestas midan 8,72x mas que las referencias"
        ),
    ),
    "T20": (
        "Renegociar el umbral 0,70 con ADR",
        "falsado",
        2.0,
        0.3,
        "docs/operations/fase-2-closures-v77.md",
        (
            "no procede: la banda no lleva dos rondas en cero (0 de 40 y 1 de 61). Renegociar aqui "
            "seria tapar un cuello identificado, que es lo que R46 prohibe"
        ),
    ),
    "T21": (
        "Consolidar fase 2",
        "cerrado",
        0.5,
        0.4,
        "docs/operations/fase-2-closures-v77.md",
        "acta con las tres hipotesis, P1 falsada y los cinco hallazgos",
    ),
    "T22": (
        "Declarar los roles de las seis celulas",
        "cerrado",
        2.0,
        1.0,
        "examples/collective-intelligence-v77.json",
        "1 specialist, 2 multipotential, 3 reserve, derivados del perfil con Holm",
    ),
    "T23": (
        "Configuracion A - todo Specialist fijo",
        "cerrado",
        1.5,
        1.0,
        "examples/specialization-matrix-v77.json",
        "0,0000: con un solo especialista no se puede servir un banco de dos capacidades",
    ),
    "T24": (
        "Configuracion B - todo Multipotencial",
        "cerrado",
        1.5,
        1.0,
        "examples/specialization-matrix-v77.json",
        "0,4190 de score, 0 de 61 resueltas",
    ),
    "T25": (
        "Configuracion C - hibrido dinamico",
        "cerrado",
        2.0,
        1.0,
        "examples/specialization-matrix-v77.json",
        "0,4590 y 7 de 61: gana a A y a B en las tres dimensiones del criterio",
    ),
    "T26": (
        "Configuracion D - todo Reserve (control)",
        "cerrado",
        1.5,
        0.8,
        "examples/specialization-matrix-v77.json",
        "0,0000 y redundancia 0: sin tejido activo nadie sirve el primer paso",
    ),
    "T27": (
        "Matriz completa y decision",
        "cerrado",
        2.0,
        1.5,
        "docs/architecture/specialized-vs-multipotential-final.md",
        "matriz, ganador por dimension, roles actuales y criterio para celulas futuras",
    ),
    "T28": (
        "Consolidar fase 3",
        "cerrado",
        0.5,
        0.4,
        "docs/operations/fase-3-closures-v77.md",
        "acta con los tres hallazgos y la fiabilidad declarada aproximada",
    ),
    "T29": (
        "Estructura del paper",
        "cerrado",
        1.0,
        0.6,
        "paper/hecate-v4.2.0-draft.md",
        "ocho secciones y la figura de diseno de la doble naturaleza",
    ),
    "T30": (
        "Secciones 1 a 4 del paper",
        "cerrado",
        3.0,
        2.5,
        "paper/hecate-v4.2.0-draft.md",
        "abstract con el resultado negativo dentro, intro, tabla de 11 trabajos y diseno",
    ),
    "T31": (
        "Seccion 5 - metodologia",
        "cerrado",
        2.0,
        1.5,
        "paper/hecate-v4.2.0-draft.md",
        "banco compuesto, test de pares discordantes, control negativo y las dos bandas",
    ),
    "T32": (
        "Secciones 6 y 7 - resultados y discusion",
        "cerrado",
        2.5,
        2.0,
        "paper/hecate-v4.2.0-draft.md",
        "cinco tablas con cifras y el apartado de lo que NO se puede afirmar",
    ),
    "T33": (
        "Seccion 8 y bibliografia",
        "cerrado",
        1.5,
        1.0,
        "paper/hecate-v4.2.0-draft.md",
        "13 referencias con identificador arXiv y cuatro lineas de trabajo futuro",
    ),
    "T34": (
        "Desglose actualizado de ttft",
        "cerrado",
        2.0,
        1.2,
        "docs/benchmarks/ttft-breakdown-v77.md",
        "tres corridas con mediana y rango; 222,8 ms incumple el umbral de 210",
    ),
    "T35": (
        "Palancas concretas sobre la capa dominante",
        "cerrado",
        2.0,
        1.0,
        "docs/operations/ttft-palancas-v77.md",
        "tres palancas con hipotesis numerica; ninguna nueva supera el ruido medido",
    ),
    "T36": (
        "A/B intercalado de las palancas",
        "falsado",
        4.0,
        2.0,
        "docs/operations/ttft-palancas-v77.md",
        (
            "ninguna palanca baja el ttft un 5 %: el ruido del rig es 21,2 % y las palancas mueven "
            "menos. Falsado con la cifra, no con no aplica"
        ),
    ),
    "T37": (
        "Combinacion optima de ttft",
        "falsado",
        2.0,
        0.8,
        "docs/operations/ttft-palancas-v77.md",
        "sin palanca que pase el A/B no hay combinacion: el ttft se queda en el valor medido",
    ),
    "T38": (
        "Motor - mejoras con delta medido",
        "falsado",
        4.0,
        1.5,
        "docs/operations/ttft-palancas-v77.md",
        "las banderas probadas en la ronda 76 siguen dentro del ruido; no se adopta ninguna",
    ),
    "T39": (
        "Metrica 30 con todo activo",
        "cerrado",
        2.0,
        1.2,
        "docs/benchmarks/stability-v77.md",
        "cinco semillas, la politica no gana en ninguna: sin cambio respecto a la 76",
    ),
    "T40": (
        "A/B intercalado global",
        "cerrado",
        2.0,
        1.5,
        "docs/benchmarks/ab-v77.md",
        "orden directo e inverso con la misma discrepancia",
    ),
    "T41": (
        "Consolidar fase 5",
        "cerrado",
        0.5,
        0.4,
        "docs/operations/fase-5-closures-v77.md",
        "acta: ttft medido, cero palancas adoptadas y el por que",
    ),
    "T42": (
        "Auditoria de huerfanos",
        "cerrado",
        1.0,
        0.5,
        "docs/operations/ticket-audit-v77.md",
        "151 tickets, 0 huerfanos, 4 abiertos con dueno",
    ),
    "T43": (
        "Delta de capacidad (R38)",
        "falsado",
        1.5,
        1.0,
        "docs/operations/capacity-delta-v77.md",
        (
            "75,52 %, delta -0,45: el banco compuesto no esta en la formula y ademas el ttft "
            "sube a 222,8 ms frente al umbral de 210. R38 pide +2,00; release v4.1.2"
        ),
    ),
    "T44": (
        "Check de cierre R51",
        "cerrado",
        1.0,
        0.5,
        "scripts/check-rules.py",
        "48 tickets, 40 cerrados y 8 falsados, 0 prohibidos, 0 con ADR",
    ),
    "T45": (
        "Estimacion de hardware revisada (R56)",
        "cerrado",
        1.0,
        0.8,
        "docs/operations/hardware-estimate.md",
        "3,5-5 meses; la ronda no cambia el bloqueo de hardware",
    ),
    "T46": (
        "ADR 0090 - decision de release",
        "cerrado",
        2.0,
        1.5,
        "docs/adr/0090-release-v77.md",
        "v4.1.2 con la aritmetica del +0,00 y el veredicto condicionado",
    ),
    "T47": (
        "Release v4.1.2",
        "cerrado",
        2.0,
        1.5,
        "CHANGELOG.md",
        "version en Cargo.toml, CITATION.cff y CHANGELOG; etiqueta v4.1.2",
    ),
    "T48": (
        "real-progress.md actualizado",
        "cerrado",
        1.0,
        0.8,
        "docs/operations/real-progress.md",
        "capacidad, banda 0,60, banda 0,70, matriz y paper, todo con cifra",
    ),
}


#: `ticket -> comando` que vuelve a producir la cifra del ticket (R60 y ADR 0081).
FUENTES: dict[str, str] = {
    "T1": "bash scripts/verify.sh",
    "T2": "python scripts/check-rules.py --solo-objetivo",
    "T3": "python scripts/check-rules.py --solo-bandas",
    "T4": "python scripts/check-rules.py --solo-matriz",
    "T5": "python scripts/check-rules.py --solo-paper",
    "T6": "python scripts/check-rules.py --solo-banda070-causa",
    "T7": "python scripts/check-rules.py",
    "T8": "python scripts/audit-tickets.py",
    "T9": "python scripts/measure-collective-intelligence.py --por-par 6 --sufijo v77",
    "T10": "python scripts/measure-collective-intelligence.py --por-par 6 --sufijo v77",
    "T11": (
        "python scripts/measure-collective-intelligence.py --por-par 5 --desde 6 "
        "--invertir-pares --sufijo v77-val"
    ),
    "T12": "python scripts/measure-collective-intelligence.py --por-par 6 --sufijo v77",
    "T13": "python scripts/measure-collective-intelligence.py --por-par 6 --sufijo v77",
    "T14": "bash scripts/verify.sh",
    "T15": "python scripts/measure-band070-cause.py",
    "T16": "python scripts/measure-band070-cause.py",
    "T17": "python scripts/measure-band070-cause.py",
    "T18": "python scripts/measure-band070-cause.py",
    "T19": (
        "python scripts/measure-collective-intelligence.py --por-par 6 --sufijo v77-p1 --truncar 40"
    ),
    "T20": "python scripts/check-rules.py --solo-umbral",
    "T21": "bash scripts/verify.sh",
    "T22": "python scripts/measure-specialization-matrix.py",
    "T23": "python scripts/measure-specialization-matrix.py",
    "T24": "python scripts/measure-specialization-matrix.py",
    "T25": "python scripts/measure-specialization-matrix.py",
    "T26": "python scripts/measure-specialization-matrix.py",
    "T27": "python scripts/check-rules.py --solo-matriz",
    "T28": "bash scripts/verify.sh",
    "T29": "python scripts/check-rules.py --solo-paper",
    "T30": "python scripts/check-rules.py --solo-paper",
    "T31": "python scripts/check-rules.py --solo-paper",
    "T32": "python scripts/check-rules.py --solo-paper",
    "T33": "python scripts/check-rules.py --solo-paper",
    "T34": "python scripts/measure-api-latency.py --repeticiones 3",
    "T35": "python scripts/measure-api-latency.py --repeticiones 3",
    "T36": "python scripts/measure-api-latency.py --repeticiones 3",
    "T37": "python scripts/measure-api-latency.py --repeticiones 3",
    "T38": "python scripts/measure-api-latency.py --repeticiones 3",
    "T39": "python scripts/check-rules.py --solo-estabilizacion",
    "T40": "python scripts/check-rules.py --solo-intercalado",
    "T41": "bash scripts/verify.sh",
    "T42": "python scripts/audit-tickets.py",
    "T43": "python scripts/compute-capacity.py",
    "T44": "python scripts/check-rules.py --solo-cierre",
    "T45": "python scripts/check-rules.py --solo-estimacion",
    "T46": "bash scripts/verify.sh",
    "T47": "bash scripts/tag-release.sh --check",
    "T48": "python scripts/compute-progress.py",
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
        fuente = FUENTES.get(ticket, "")
        if estimado is not None and not fuente:
            problemas.append(f"{ticket}: declara horas y no declara de que comando salen")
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
        "generado_por": "scripts/build-round-closure-v77.py",
        "regla": "R51 · 48 tickets en estado valido; R55 · horas; R60 · fuente del estimado",
        "ronda": 77,
        "total": len(filas),
        "estados_validos": ["cerrado", "falsado", "propuesta_con_ADR"],
        "estados_prohibidos": ["en_progreso", "pendiente", "casi_hecho", "parcial"],
        "recuento": recuento,
        "horas": {
            "estimadas": round(estimadas, 1),
            "reales": round(reales, 1),
            "desvio_pct": round((reales - estimadas) / estimadas * 100.0, 1),
        },
        "tickets": filas,
    }

    if problemas:
        print("PROBLEMAS:")
        for problema in problemas:
            print(f"  - {problema}")
        return 1

    DESTINO.write_text(
        json.dumps(registro, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    print(f"{len(filas)} tickets · {registro['recuento']}")
    print(f"horas: {registro['horas']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
