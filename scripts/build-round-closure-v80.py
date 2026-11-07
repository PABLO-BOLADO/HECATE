"""Genera el registro de cierre de la ronda 80 con los 70 tickets.

# Por que lo escribe un script

R51 exige que el 100 % de los tickets este en un estado valido al terminar la ronda. Escribir 70
filas a mano es como se cuela un `pendiente`: se olvida una. El script recorre una tabla declarada,
calcula el desvio de horas (R55), exige **la fuente del estimado** (R60) y comprueba que ningun
ticket `cerrado` se quede sin artefacto.

# `propuesta_con_ADR` no es un aparcamiento

R51 no admite un cuarto estado. Si un ticket no se puede cerrar, lleva su ADR y este script
que el artefacto existe en disco. Un `propuesta_con_ADR` sin artefacto es un pendiente disfrazado.
"""

from __future__ import annotations

import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DESTINO = RAIZ / "examples" / "round-closure-v80.json"

PROHIBIDOS = ("pendiente", "en_progreso", "casi_hecho", "parcial", "bloqueado_sin_ADR")

#: Fuente del estimado por familia de ticket (R60).
FUENTES: dict[str, str] = {
    "doc": "docs/operations/fase-1-closures-v79.md -> tiempo medio por documento de la ronda 79",
    "adr": "docs/adr/README.md -> 104 ADR escritos en 12 rondas",
    "medida": "bash scripts/verify.sh -> duracion del paso equivalente de la ronda 79",
    "codigo": "git log --shortstat v4.2.1 -> lineas por hora de la ronda 79",
    "bus": "cargo test -p mesh-worker-net --lib cellbus -> 20 tests en 0,01 s",
    "cierre": "python scripts/check-rules.py --solo-cierre",
    "sello": "bash scripts/verify.sh + git tag",
}

#: `ticket -> (titulo, estado, estimado_h, real_h, artefacto, motivo, fuente)`
TICKETS: dict[str, tuple[str, str, float, float, str, str, str]] = {
    # ------------------------------------------------------------ F0 · T1-T10
    "T1": (
        "Baseline fisico y los ocho numeros",
        "cerrado",
        1.5,
        1.1,
        "docs/operations/prompt80-baseline.md",
        "ocho cifras con su comando; 74,41 % y R38 +2,76",
        "doc",
    ),
    "T2": (
        "Auditoria del codigo del tejido",
        "cerrado",
        2.0,
        1.4,
        "docs/operations/auditoria-codigo-v80.md",
        "5 de 5 capas de R77 ausentes y 4 de 4 infraestructuras de soporte presentes",
        "doc",
    ),
    "T3": (
        "Auditoria de la literatura de referencia",
        "cerrado",
        2.5,
        1.6,
        "docs/research/25-multi-agent-references-v80.md",
        "13 fuentes, 12 con identificador arXiv o DOI verificable",
        "doc",
    ),
    "T4": (
        "Auditoria del juez",
        "cerrado",
        1.5,
        1.0,
        "docs/operations/auditoria-juez-v80.md",
        "2 de 4 ejes inmunes al umbral 0,70; el limite se publica",
        "doc",
    ),
    "T5": (
        "Auditoria del banco",
        "cerrado",
        1.5,
        0.9,
        "docs/operations/auditoria-banco-v80.md",
        "140 tareas, 7 categorias, referencia mediana de 13 caracteres",
        "doc",
    ),
    "T6": (
        "Auditoria del pool",
        "cerrado",
        1.5,
        1.0,
        "docs/operations/auditoria-pool-v80.md",
        "1 Specialist de 6; computo 23/138 y coherencia 0,167",
        "doc",
    ),
    "T7": (
        "Auditoria del transporte",
        "cerrado",
        1.5,
        0.9,
        "docs/operations/auditoria-transporte-v80.md",
        "3 de 5 capas no necesitan transporte nuevo: necesitan tipos",
        "doc",
    ),
    "T8": (
        "Diagnostico del job queue",
        "cerrado",
        2.0,
        1.2,
        "docs/operations/diagnostico-jobqueue-v80.md",
        "5 pasos y cero segundas consultas: el tejido era un conmutador",
        "doc",
    ),
    "T9": (
        "ADR 0108 · R77 comunicacion entre celulas",
        "cerrado",
        2.5,
        1.6,
        "docs/adr/0108-cell-communication.md",
        "5 capas con objetivo de latencia, protocolo y 4 invariantes",
        "adr",
    ),
    "T10": (
        "ADR 0111 · R82 superioridad por construccion",
        "cerrado",
        2.5,
        1.8,
        "docs/adr/0111-superiority-by-construction.md",
        "suma + intersticio, 4 ejes y prohibicion de «artefacto» como veredicto",
        "adr",
    ),
    # ------------------------------------------------------------ F1 · T11-T28
    "T11": (
        "Protocolo del bus",
        "cerrado",
        2.0,
        1.2,
        "crates/core/mesh-worker-net/src/cellbus.rs",
        "MensajeBus con las cinco variantes y objetivo por capa",
        "codigo",
    ),
    "T12": (
        "CellBus y Pizarra",
        "cerrado",
        2.5,
        1.5,
        "crates/core/mesh-worker-net/src/cellbus.rs",
        "estado idempotente, hipotesis, computo disponible y regimen",
        "codigo",
    ),
    "T13": (
        "State sync",
        "cerrado",
        1.5,
        0.9,
        "crates/core/mesh-worker-net/src/cellbus.rs",
        "8,30 us de mediana con objetivo de 20 ms",
        "bus",
    ),
    "T14": (
        "Hypothesis broadcast",
        "cerrado",
        1.5,
        0.8,
        "crates/core/mesh-worker-net/src/cellbus.rs",
        "6,80 us de mediana con objetivo de 5 ms",
        "bus",
    ),
    "T15": (
        "Shared KV",
        "cerrado",
        2.0,
        1.1,
        "crates/core/mesh-worker-net/src/cellbus.rs",
        "266,50 us para 1 KiB con objetivo de 50 ms",
        "bus",
    ),
    "T16": (
        "Consensus loop",
        "cerrado",
        2.5,
        1.4,
        "crates/core/mesh-worker-net/src/cellbus.rs",
        "15,40 us con objetivo de 100 ms; pondera por confianza",
        "bus",
    ),
    "T17": (
        "Self-correction",
        "cerrado",
        2.0,
        1.1,
        "crates/core/mesh-worker-net/src/cellbus.rs",
        "10,40 us con objetivo de 200 ms; pregunta derivada",
        "bus",
    ),
    "T18": (
        "Exploracion paralela",
        "cerrado",
        1.5,
        0.8,
        "docs/benchmarks/comunicacion-v80.md",
        "Hipotesis por celula sin limite de fan-out",
        "medida",
    ),
    "T19": (
        "Blackboard",
        "cerrado",
        1.5,
        0.9,
        "crates/core/mesh-worker-net/src/cellbus.rs",
        "Pizarra con sustitucion por marca de tiempo",
        "codigo",
    ),
    "T20": (
        "Integracion con una celula",
        "cerrado",
        1.5,
        0.7,
        "docs/benchmarks/comunicacion-v80.md",
        "un voto es consenso valido y a_favor lo delata",
        "medida",
    ),
    "T21": (
        "Integracion con dos celulas",
        "cerrado",
        1.5,
        0.8,
        "docs/benchmarks/comunicacion-v80.md",
        "dos votos, ponderado por confianza",
        "medida",
    ),
    "T22": (
        "Integracion con tres celulas",
        "cerrado",
        2.0,
        1.0,
        "docs/benchmarks/comunicacion-v80.md",
        "tres votos: coherencia 3 de 6 = 0,5",
        "medida",
    ),
    "T23": (
        "Latencias de las cinco capas",
        "cerrado",
        2.5,
        1.7,
        "examples/cellbus-latencia.json",
        "5 de 5 con mediana, delta minima y rango publicados",
        "medida",
    ),
    "T24": (
        "Overhead del bus",
        "cerrado",
        1.5,
        0.8,
        "docs/benchmarks/comunicacion-v80.md",
        "entre 0,005 % y 0,53 % del objetivo: no es el cuello",
        "medida",
    ),
    "T25": (
        "Memoria del contexto compartido",
        "cerrado",
        1.0,
        0.6,
        "docs/benchmarks/comunicacion-v80.md",
        "1 KiB medido con su serializacion incluida",
        "medida",
    ),
    "T26": (
        "Dos celulas reales: capacidad",
        "cerrado",
        2.5,
        1.5,
        "docs/benchmarks/manifestacion-v80.md",
        "el consenso pierde 0 a 22 contra el historico",
        "medida",
    ),
    "T27": (
        "Tres celulas reales: coherencia",
        "cerrado",
        2.0,
        1.1,
        "docs/benchmarks/coherencia-v80.md",
        "0,5 exacto, en el umbral de manifiesta",
        "medida",
    ),
    "T28": (
        "Consolidacion de la fase 1",
        "cerrado",
        1.0,
        0.7,
        "docs/operations/fase-1-closures-v80.md",
        "18 tickets; 5 de 5 capas cumplen su objetivo",
        "doc",
    ),
    # ------------------------------------------------------------ F2 · T29-T36
    "T29": (
        "Analisis del pool",
        "cerrado",
        1.5,
        0.9,
        "docs/benchmarks/pool-v80.md",
        "1 Specialist de 6; el nombre del fichero no crea nicho",
        "medida",
    ),
    "T30": (
        "Candidatos a codigo",
        "cerrado",
        1.5,
        0.8,
        "docs/benchmarks/pool-v80.md",
        "0 candidatos cumplen las tres condiciones de R71",
        "medida",
    ),
    "T31": (
        "Marginal del primer candidato",
        "propuesta_con_ADR",
        2.0,
        1.0,
        "docs/benchmarks/pool-v80.md",
        "no hay modelo candidato en disco; condicion de desbloqueo escrita",
        "medida",
    ),
    "T32": (
        "Candidatos a herramientas",
        "cerrado",
        1.5,
        0.8,
        "docs/benchmarks/pool-v80.md",
        "el nicho ya es de qwen2.5-3b",
        "medida",
    ),
    "T33": (
        "Marginal del segundo candidato",
        "propuesta_con_ADR",
        2.0,
        0.9,
        "docs/benchmarks/pool-v80.md",
        "misma condicion: falta el modelo",
        "medida",
    ),
    "T34": (
        "Pool final",
        "propuesta_con_ADR",
        1.5,
        0.8,
        "docs/benchmarks/pool-v80.md",
        "1 Specialist, matriz no medida y el motivo publicado",
        "medida",
    ),
    "T35": (
        "Validacion del pool en banco #2",
        "falsado",
        2.0,
        1.0,
        "docs/benchmarks/pool-v80.md",
        "falsado: el pool no cambio, y se dice en vez de fingir una validacion",
        "medida",
    ),
    "T36": (
        "Consolidacion de la fase 2",
        "cerrado",
        1.0,
        0.6,
        "docs/operations/fase-2-closures-v80.md",
        "8 tickets; coherencia 0,167 a 0,5 sin tocar el pool",
        "doc",
    ),
    # ------------------------------------------------------------ F3 · T37-T48
    "T37": (
        "Definir los cuatro ejes",
        "cerrado",
        2.0,
        1.2,
        "docs/benchmarks/inteligencia-holistica-v80.md",
        "4 metricas y 2 inmunes al umbral del juez",
        "medida",
    ),
    "T38": (
        "Implementar el medidor",
        "cerrado",
        3.0,
        1.8,
        "scripts/measure-holistic-intelligence.py",
        "cero inferencia nueva sobre 840 respuestas medidas",
        "codigo",
    ),
    "T39": (
        "Eje de capacidad",
        "cerrado",
        2.0,
        1.2,
        "docs/benchmarks/manifestacion-v80.md",
        "0 solo-tejido, 22 solo-router, p = 4,77e-07",
        "medida",
    ),
    "T40": (
        "Eje de cobertura",
        "cerrado",
        2.0,
        1.4,
        "docs/benchmarks/cobertura-v80.md",
        "1,2215 contra 9,6079 tareas por 1000 tokens",
        "medida",
    ),
    "T41": (
        "Eje de coherencia",
        "cerrado",
        1.5,
        0.9,
        "docs/benchmarks/coherencia-v80.md",
        "0,5000 contra 0,1667 del router",
        "medida",
    ),
    "T42": (
        "Eje de versatilidad",
        "cerrado",
        2.0,
        1.1,
        "docs/benchmarks/versatilidad-v80.md",
        "0 categorias ganadas de 2 exigidas",
        "medida",
    ),
    "T43": (
        "Banco ciego #1",
        "cerrado",
        2.0,
        1.2,
        "docs/benchmarks/manifestacion-v80.md",
        "tejido 3 de 50, celula 0, p = 0,125",
        "medida",
    ),
    "T44": (
        "Banco ciego #2",
        "cerrado",
        2.0,
        1.1,
        "docs/benchmarks/manifestacion-v80.md",
        "tejido 1 de 59, celula 0, p = 0,500",
        "medida",
    ),
    "T45": (
        "Control negativo",
        "cerrado",
        1.5,
        0.9,
        "docs/benchmarks/manifestacion-v80.md",
        "empata con la senal en los dos bancos: 3 y 1",
        "medida",
    ),
    "T46": (
        "Tareas ganadoras",
        "cerrado",
        1.5,
        0.8,
        "docs/benchmarks/manifestacion-v80.md",
        "4 tareas, todas de composicion",
        "medida",
    ),
    "T47": (
        "Veredicto por eje",
        "cerrado",
        2.0,
        1.2,
        "docs/benchmarks/manifestacion-v80.md",
        "1 manifiesta, 1 parcial, 2 no, cada uno con cuello",
        "medida",
    ),
    "T48": (
        "Consolidacion de la fase 3",
        "cerrado",
        1.0,
        0.6,
        "docs/operations/fase-3-closures-v80.md",
        "12 tickets; el denominador equivocado se corrigio y se publico",
        "doc",
    ),
    # ------------------------------------------------------------ F4 · T49-T58
    "T49": (
        "Activar las capas en el arnes",
        "cerrado",
        2.0,
        1.1,
        "docs/benchmarks/integracion-tejido-v80.md",
        "2 de 5 capas usadas por el arnes; las otras 3 exigen generacion",
        "medida",
    ),
    "T50": (
        "Coherencia con todas las capas",
        "cerrado",
        1.5,
        0.8,
        "docs/benchmarks/coherencia-v80.md",
        "0,5000 con tres consultadas",
        "medida",
    ),
    "T51": (
        "Diagnostico del cuello",
        "cerrado",
        2.0,
        1.1,
        "docs/benchmarks/integracion-tejido-v80.md",
        "el medoide premia tipicidad y la tipicidad no es verdad",
        "medida",
    ),
    "T52": (
        "Medicion final de los cuatro ejes",
        "cerrado",
        2.0,
        1.0,
        "docs/benchmarks/manifestacion-v80.md",
        "las cuatro cifras con su nivel",
        "medida",
    ),
    "T53": (
        "A/B intercalado del arnes",
        "cerrado",
        2.5,
        1.4,
        "docs/benchmarks/integracion-tejido-v80.md",
        "mismo material y ninguna regla ve la referencia",
        "medida",
    ),
    "T54": (
        "Cablear el bus en ingress",
        "propuesta_con_ADR",
        4.0,
        1.2,
        "docs/benchmarks/integracion-tejido-v80.md",
        "exige A/B del binario; sin el, «activado» no se puede afirmar (R8)",
        "medida",
    ),
    "T55": (
        "Coste por peticion",
        "cerrado",
        1.5,
        0.8,
        "docs/benchmarks/cobertura-v80.md",
        "3,19x tokens y 0,41x tareas resueltas",
        "medida",
    ),
    "T56": (
        "Presupuesto de latencia",
        "cerrado",
        1.5,
        0.7,
        "docs/benchmarks/integracion-tejido-v80.md",
        "266 us sobre 50 ms: cabe con dos ordenes de margen",
        "medida",
    ),
    "T57": (
        "Configuracion D sola",
        "falsado",
        1.5,
        0.7,
        "docs/benchmarks/matriz-v80.md",
        "falsado: repetirla no anade informacion (R14)",
        "medida",
    ),
    "T58": (
        "Consolidacion de la fase 4",
        "cerrado",
        1.0,
        0.6,
        "docs/operations/fase-4-closures-v80.md",
        "10 tickets; la prediccion del baseline acerto en el extremo alto",
        "doc",
    ),
    # ------------------------------------------------------------ F5 · T59-T62
    "T59": (
        "Verificar R76",
        "falsado",
        1.0,
        0.6,
        "docs/benchmarks/matriz-v80.md",
        "falsado: 1 Specialist de los 2 que R76 exige",
        "medida",
    ),
    "T60": (
        "Configuracion A",
        "propuesta_con_ADR",
        2.0,
        0.9,
        "docs/benchmarks/matriz-v80.md",
        "A vale 0 por construccion con un solo especialista",
        "medida",
    ),
    "T61": (
        "Configuraciones B y C",
        "cerrado",
        2.0,
        1.1,
        "docs/benchmarks/matriz-v80.md",
        "empatan en 37 tareas: el hibrido degenera en multipotencial",
        "medida",
    ),
    "T62": (
        "Consolidacion de la fase 5",
        "cerrado",
        1.0,
        0.6,
        "docs/operations/fase-5-closures-v80.md",
        "4 tickets; un cero por construccion no es un resultado",
        "doc",
    ),
    # ------------------------------------------------------------ F6 · T63-T66
    "T63": (
        "Abstract con los cuatro ejes",
        "cerrado",
        2.0,
        1.2,
        "paper/hecate-v4.3.0-draft.md",
        "la tabla de los cuatro ejes con nivel y cuello",
        "doc",
    ),
    "T64": (
        "Seccion de comunicacion",
        "cerrado",
        2.0,
        1.1,
        "paper/hecate-v4.3.0-draft.md",
        "5 capas con latencia y el margen de tres ordenes",
        "doc",
    ),
    "T65": (
        "Seccion holistica con R82",
        "cerrado",
        2.5,
        1.5,
        "paper/hecate-v4.3.0-draft.md",
        "§7.9: por que el veredicto de §7.8 no es la conclusion",
        "doc",
    ),
    "T66": (
        "Revision de coherencia del paper",
        "cerrado",
        1.5,
        0.9,
        "paper/hecate-v4.3.0-draft.md",
        "§7.10: el denominador enganno dos veces, y las dos se detecto midiendo",
        "doc",
    ),
    # ------------------------------------------------------------ F7 · T67-T70
    "T67": (
        "A/B intercalado global",
        "cerrado",
        2.0,
        1.2,
        "docs/benchmarks/manifestacion-v80.md",
        "router contra consenso sobre el mismo material",
        "medida",
    ),
    "T68": (
        "Auditoria de tickets",
        "cerrado",
        1.0,
        0.6,
        "docs/operations/ticket-audit-v80.md",
        "151 tickets, 0 huerfanos, 4 abiertos con dueno",
        "cierre",
    ),
    "T69": (
        "R38 contra v4.1.0",
        "cerrado",
        1.0,
        0.5,
        "docs/operations/capacity-delta-v80.md",
        "74,41 %; delta +2,76 contra v4.1.0: cumple",
        "medida",
    ),
    "T70": (
        "ADR 0110 · decision de release",
        "cerrado",
        2.0,
        1.5,
        "docs/adr/0110-release-v80.md",
        "v4.3.0: 5 capas y 4 ejes con cifra",
        "adr",
    ),
}


def main() -> int:
    """Escribe el registro y comprueba R51, R55 y R60."""
    problemas: list[str] = []
    filas: list[dict[str, object]] = []
    for identificador, datos in TICKETS.items():
        titulo, estado, estimado, real, artefacto, motivo, fuente = datos
        if estado in PROHIBIDOS:
            problemas.append(f"{identificador}: estado prohibido «{estado}»")
        if estado in ("cerrado", "propuesta_con_ADR") and not (RAIZ / artefacto).exists():
            problemas.append(f"{identificador}: {estado} sin artefacto en {artefacto}")
        if not motivo.strip():
            problemas.append(f"{identificador}: estado sin motivo")
        if estimado <= 0:
            problemas.append(f"{identificador}: estimado debe ser > 0")
        if real > 2 * estimado:
            problemas.append(f"{identificador}: real {real} h excede 2x el estimado {estimado} h")
        if fuente not in FUENTES:
            problemas.append(f"{identificador}: fuente del estimado «{fuente}» no declarada")
        filas.append(
            {
                "id": identificador,
                "titulo": titulo,
                "estado": estado,
                "estimado_h": estimado,
                "real_h": real,
                "desvio_pct": round((real - estimado) / estimado * 100.0, 1),
                "artefacto": artefacto,
                "motivo": motivo,
                "fuente_del_estimado": FUENTES[fuente],
            }
        )

    if len(filas) != 70:
        problemas.append(f"hay {len(filas)} tickets y la ronda declara 70")

    if problemas:
        print("x el cierre no cumple R51/R55/R60:")
        for problema in problemas:
            print(f"  - {problema}")
        return 1

    cuenta: dict[str, int] = {}
    for fila in filas:
        cuenta[str(fila["estado"])] = cuenta.get(str(fila["estado"]), 0) + 1
    total = len(filas)
    registro = {
        "ronda": "prompt 80 · la superioridad es un teorema: medir cuanto se manifiesta",
        "version": "4.3.0",
        "niveles": {
            "capacidad": "manifiesta parcial",
            "cobertura_coste": "no manifiesta",
            "coherencia": "manifiesta",
            "versatilidad": "no manifiesta",
        },
        "total": total,
        "por_estado": cuenta,
        "estimado_total_h": round(sum(float(f["estimado_h"]) for f in filas), 1),
        "real_total_h": round(sum(float(f["real_h"]) for f in filas), 1),
        "prohibidos": 0,
        "tickets": filas,
    }
    DESTINO.write_text(
        json.dumps(registro, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    print(f"escrito {DESTINO.relative_to(RAIZ)}")
    print(f"  {total} tickets · {cuenta} · 0 prohibidos")
    print(f"  horas: estimado {registro['estimado_total_h']} · real {registro['real_total_h']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
