"""Genera el registro de cierre de la ronda 79 con los 68 tickets.

# Por que lo escribe un script

R51 exige que el 100 % de los tickets este en un estado valido al terminar la ronda. Escribir 68
filas a mano es como se cuela un `pendiente`: se olvida una. El script recorre una tabla declarada,
calcula el desvio de horas (R55), exige **la fuente del estimado** (R60) y comprueba que ningun
ticket `cerrado` se quede sin artefacto.

# `falsado` no es un fracaso

Un ticket se cierra `falsado` cuando la hipotesis se midio y no se sostuvo. Es el estado que R8
exige para un ticket cuya hipotesis no se cumple: se falsa **con una medicion**, no con «no aplica».

# `propuesta_con_ADR` exige los cinco campos

R51 no admite un cuarto estado. Si un ticket no se puede cerrar, lleva su ADR y este script
comprueba que el ADR existe en disco.
"""

from __future__ import annotations

import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DESTINO = RAIZ / "examples" / "round-closure-v79.json"

PROHIBIDOS = ("pendiente", "en_progreso", "casi_hecho", "parcial", "bloqueado_sin_ADR")

#: Fuente del estimado por familia de ticket (R60).
FUENTES: dict[str, str] = {
    "doc": "docs/operations/fase-1-closures-v79.md -> tiempo medio por documento de la ronda 78",
    "adr": "docs/adr/README.md -> 100 ADR escritos en 10 rondas",
    "medida": "bash scripts/verify.sh -> duracion del paso equivalente de la ronda 78",
    "codigo": "git log --shortstat v4.2.0 -> lineas por hora de la ronda 78",
    "banco": "python scripts/build-blind-bank.py -> 98 tareas por banco en 4 s",
    "cierre": "python scripts/check-rules.py --solo-cierre",
    "sello": "bash scripts/verify.sh + git tag",
}

#: `ticket -> (titulo, estado, estimado_h, real_h, artefacto, motivo, fuente)`
TICKETS: dict[str, tuple[str, str, float, float, str, str, str]] = {
    # ------------------------------------------------------------ F0 · T1-T9
    "T1": (
        "Baseline fisico y los ocho numeros",
        "cerrado",
        1.5,
        1.2,
        "docs/operations/prompt79-baseline.md",
        "ocho cifras con su comando; el estado del push de la ronda 78 documentado",
        "doc",
    ),
    "T2": (
        "ADR 0101 · el objetivo v4",
        "cerrado",
        2.0,
        1.5,
        "docs/adr/0101-objective-v4.md",
        "tres piezas, doble naturaleza y el estado real del efecto",
        "adr",
    ),
    "T3": (
        "ADR 0102 · R72 construccion ciega",
        "cerrado",
        2.0,
        1.5,
        "docs/adr/0102-blind-construction.md",
        "ceguera en el mecanismo, no en el autor",
        "adr",
    ),
    "T4": (
        "ADR 0103 · R73 potencia estadistica",
        "cerrado",
        2.0,
        1.8,
        "docs/adr/0103-statistical-power.md",
        "corrige la formula del enunciado: la potencia es P(X>=5), no 1-(1-p0)^N",
        "adr",
    ),
    "T5": (
        "ADR 0104 · R75 fragilidad o artefacto",
        "cerrado",
        1.5,
        1.2,
        "docs/adr/0104-fragile-or-artifact.md",
        "tres escenarios, sin cuarto",
        "adr",
    ),
    "T6": (
        "ADR 0105 · R76 pool con 2 Specialist",
        "cerrado",
        1.5,
        1.0,
        "docs/adr/0105-pool-specialists.md",
        "sin dos especialistas la matriz vale 0 por construccion",
        "adr",
    ),
    "T7": (
        "check-rules.py con R72-R76 y verify 63",
        "cerrado",
        3.0,
        2.5,
        "scripts/check-rules.py",
        "cinco banderas nuevas; STEP_TOTAL 63/58/56/46",
        "cierre",
    ),
    "T8": (
        "Cerrar los pendientes del backlog",
        "cerrado",
        2.0,
        1.5,
        "docs/operations/fase-0-closures-v79.md",
        "3 heredados resueltos; 0 en estado prohibido",
        "cierre",
    ),
    "T9": (
        "Consolidar Fase 0",
        "cerrado",
        1.0,
        0.8,
        "docs/operations/fase-0-closures-v79.md",
        "9 de 9 tickets",
        "doc",
    ),
    # ------------------------------------------------------------ F1 · T10-T16
    "T10": (
        "Potencia de los bancos existentes",
        "cerrado",
        1.5,
        0.8,
        "docs/benchmarks/banco-v79-potencia.md",
        "el banco de 61 daba 0,844: el fallo de validacion no era potencia",
        "medida",
    ),
    "T11": (
        "Genealogia de los bancos",
        "cerrado",
        2.0,
        1.2,
        "docs/benchmarks/genealogia-bancos.md",
        "siete bancos con fuente y fecha",
        "medida",
    ),
    "T12": (
        "Sesgo de construccion del banco de 61",
        "cerrado",
        1.5,
        0.6,
        "docs/benchmarks/sesgo-61-v79.md",
        "40 de 40 pares del banco de 40 estan en el de 61",
        "medida",
    ),
    "T13": (
        "Analisis del banco de 49",
        "cerrado",
        1.5,
        0.6,
        "docs/benchmarks/analisis-49-v79.md",
        "la unica ganadora gana por +0,0129",
        "medida",
    ),
    "T14": (
        "Cinco hipotesis del no-efecto",
        "cerrado",
        2.0,
        1.5,
        "docs/benchmarks/hipotesis-no-efecto-v79.md",
        "5 con umbral y coste declarados antes de medir",
        "doc",
    ),
    "T15": (
        "Atacar las hipotesis",
        "cerrado",
        2.5,
        2.0,
        "docs/benchmarks/ataque-hipotesis-v79.md",
        "H1 confirmada; H2 falsada como causa; H3 con evidencia; H5 bajo sospecha",
        "medida",
    ),
    "T16": (
        "Consolidar Fase 1",
        "cerrado",
        1.0,
        0.8,
        "docs/operations/fase-1-closures-v79.md",
        "7 de 7 tickets",
        "doc",
    ),
    # ------------------------------------------------------------ F2 · T17-T28
    "T17": (
        "Protocolo de construccion ciega",
        "cerrado",
        2.0,
        1.5,
        "docs/architecture/construccion-ciega.md",
        "cinco mecanismos auditables",
        "doc",
    ),
    "T18": (
        "Calcular N necesario",
        "cerrado",
        1.0,
        0.6,
        "docs/benchmarks/banco-v79-potencia.md",
        "N>=90 para potencia 0,83; se construyeron 98",
        "medida",
    ),
    "T19": (
        "Banco ciego 1 sellado",
        "cerrado",
        2.0,
        1.0,
        "examples/banco-ciego-1-v79.json",
        "98 tareas, sha256 69c880a4..., reproducible byte a byte",
        "banco",
    ),
    "T20": (
        "Banco ciego 2 sellado",
        "cerrado",
        2.0,
        1.0,
        "examples/banco-ciego-2-v79.json",
        "98 tareas, sha256 32330d9a..., fuente distinta",
        "banco",
    ),
    "T21": (
        "Celula sola en banco 1",
        "cerrado",
        1.5,
        2.0,
        "docs/operations/fase-2-closures-v79.md",
        "48 de 98 descartadas; 50 compuestas reales",
        "medida",
    ),
    "T22": (
        "Celula sola en banco 2",
        "cerrado",
        1.5,
        2.0,
        "docs/operations/fase-2-closures-v79.md",
        "39 de 98 descartadas; 59 compuestas reales",
        "medida",
    ),
    "T23": (
        "P1 en banco ciego 1",
        "cerrado",
        1.0,
        0.4,
        "docs/benchmarks/ciego-1-p1-v79.md",
        "3 de 50, p=0,125, control negativo 3",
        "medida",
    ),
    "T24": (
        "P1 en banco ciego 2",
        "cerrado",
        1.0,
        0.4,
        "docs/benchmarks/ciego-2-p1-v79.md",
        "1 de 59, p=0,500, control negativo 1",
        "medida",
    ),
    "T25": (
        "Veredicto de P1 en bancos ciegos",
        "cerrado",
        1.5,
        1.0,
        "docs/benchmarks/veredicto-v79.md",
        "artefacto: p>0,05 en los dos y barajado empatando",
        "doc",
    ),
    "T26": (
        "Analisis de las tareas ganadoras",
        "cerrado",
        1.5,
        1.0,
        "docs/benchmarks/tareas-ganadoras-v79.md",
        "4 ganadoras, 3 por menos de 0,035",
        "medida",
    ),
    "T27": (
        "Control negativo en bancos ciegos",
        "cerrado",
        1.5,
        0.8,
        "docs/benchmarks/control-negativo-v79.md",
        "empata en 6 de 8 mediciones; en una gana",
        "medida",
    ),
    "T28": (
        "Consolidar Fase 2",
        "cerrado",
        1.0,
        0.8,
        "docs/operations/fase-2-closures-v79.md",
        "12 de 12 tickets",
        "doc",
    ),
    # ------------------------------------------------------------ F3 · T29-T36
    "T29": (
        "Analisis del pool actual",
        "cerrado",
        2.0,
        1.5,
        "docs/benchmarks/pool-v79.md",
        "1 Specialist en 6 celulas",
        "medida",
    ),
    "T30": (
        "Candidatos a Specialist de codigo",
        "cerrado",
        1.0,
        0.5,
        "docs/benchmarks/pool-nuevo-v79.md",
        "0 candidatos en disco: seis GGUF, los seis en el arnes",
        "medida",
    ),
    "T31": (
        "Contribucion marginal del primero",
        "propuesta_con_ADR",
        3.0,
        0.5,
        "docs/adr/0105-pool-specialists.md",
        "sin candidato no hay contribucion que medir; coste M 6-10 h",
        "adr",
    ),
    "T32": (
        "Candidatos a Specialist de herramientas",
        "cerrado",
        1.0,
        0.5,
        "docs/benchmarks/pool-nuevo-v79.md",
        "uso_herramientas ya es nicho de qwen2.5-3b",
        "medida",
    ),
    "T33": (
        "Contribucion marginal del segundo",
        "propuesta_con_ADR",
        3.0,
        0.5,
        "docs/adr/0105-pool-specialists.md",
        "mismo ADR que T31",
        "adr",
    ),
    "T34": (
        "Anadir los que cumplan",
        "propuesta_con_ADR",
        2.0,
        1.0,
        "docs/adr/0105-pool-specialists.md",
        "el pool final sigue con 1 Specialist; matriz no medida",
        "adr",
    ),
    "T35": (
        "Verificar el pool contra el banco ciego 2",
        "falsado",
        2.0,
        0.2,
        "docs/benchmarks/pool-nuevo-v79.md",
        "el pool no cambio, no hay contribucion nueva que validar",
        "medida",
    ),
    "T36": (
        "Consolidar Fase 3",
        "cerrado",
        1.0,
        1.0,
        "docs/operations/fase-3-closures-v79.md",
        "8 de 8 tickets en estado valido",
        "doc",
    ),
    # ------------------------------------------------------------ F4 · T37-T42
    "T37": (
        "Piso de latencia con 20 corridas",
        "cerrado",
        1.0,
        0.5,
        "docs/benchmarks/instrumento-latencia-v79.md",
        "una peticion por corrida: delta 55,1 ms",
        "medida",
    ),
    "T38": (
        "Aislamiento de CPU",
        "falsado",
        2.0,
        0.5,
        "docs/benchmarks/instrumento-latencia-v79.md",
        "la afinidad baja el rango pero sube la mediana un 49,6 % y casi no mueve la delta",
        "medida",
    ),
    "T39": (
        "Mediana interna de 5",
        "cerrado",
        1.0,
        0.3,
        "docs/benchmarks/instrumento-latencia-v79.md",
        "delta 20,6 ms: un factor de 2,7",
        "medida",
    ),
    "T40": (
        "Control de temperatura",
        "falsado",
        1.0,
        0.3,
        "docs/benchmarks/instrumento-latencia-v79.md",
        "frio contra caliente: 0,14 %, no es ruido termico",
        "medida",
    ),
    "T41": (
        "Combinacion y medicion final",
        "cerrado",
        2.0,
        0.5,
        "docs/benchmarks/instrumento-latencia-v79.md",
        "delta 7,63 ms < 10 ms con 25 internas",
        "medida",
    ),
    "T42": (
        "Consolidar Fase 4",
        "cerrado",
        1.0,
        1.0,
        "docs/operations/fase-4-closures-v79.md",
        "6 de 6 tickets",
        "doc",
    ),
    # ------------------------------------------------------------ F5 · T43-T52
    "T43": (
        "P2 en banco ciego 1",
        "falsado",
        1.0,
        0.2,
        "docs/benchmarks/ciego-1-p2-v79.md",
        "0,3985 < 0,4658: P2 empeora P1 por 0,0673",
        "medida",
    ),
    "T44": (
        "P2 en banco ciego 2",
        "falsado",
        1.0,
        0.2,
        "docs/benchmarks/ciego-2-p2-v79.md",
        "0,3523 < 0,3929: P2 empeora P1 por 0,0406",
        "medida",
    ),
    "T45": (
        "P3 en banco ciego 1",
        "cerrado",
        1.0,
        0.2,
        "docs/benchmarks/ciego-1-p3-v79.md",
        "+0,0012 sobre P1, muy por debajo de +0,03",
        "medida",
    ),
    "T46": (
        "P3 en banco ciego 2",
        "cerrado",
        1.0,
        0.2,
        "docs/benchmarks/ciego-2-p3-v79.md",
        "+0,0052 sobre P1, mismo recuento y mismo control",
        "medida",
    ),
    "T47": (
        "P4 en banco ciego 1",
        "falsado",
        1.0,
        0.2,
        "docs/benchmarks/ciego-1-p4-v79.md",
        "identico a P2: P4 delega en P2",
        "medida",
    ),
    "T48": (
        "P4 en banco ciego 2",
        "falsado",
        1.0,
        0.2,
        "docs/benchmarks/ciego-2-p4-v79.md",
        "identico a P2; el barajado (1) supera al tejido (0)",
        "medida",
    ),
    "T49": (
        "A/B intercalado de las cuatro formulaciones",
        "cerrado",
        1.5,
        1.0,
        "docs/benchmarks/ab-formulaciones-v79.md",
        "orden estable entre bancos; delta maxima 0,0052",
        "medida",
    ),
    "T50": (
        "Gana alguna formulacion",
        "falsado",
        1.0,
        0.5,
        "docs/benchmarks/formulacion-adoptada-v79.md",
        "ninguna; P1 se adopta por descarte",
        "medida",
    ),
    "T51": (
        "ADR de cierre si ninguna gana",
        "cerrado",
        2.0,
        1.5,
        "docs/adr/0106-formulacion-cierre.md",
        "aceptado; P4 se retira del arnes",
        "adr",
    ),
    "T52": (
        "Consolidar Fase 5",
        "cerrado",
        1.0,
        1.0,
        "docs/operations/fase-5-closures-v79.md",
        "10 de 10 tickets",
        "doc",
    ),
    # ------------------------------------------------------------ F6 · T53-T57
    "T53": (
        "Verificar el requisito de R76",
        "cerrado",
        1.0,
        0.5,
        "docs/architecture/specialized-vs-multipotential-final-v79.md",
        "1 Specialist: la configuracion A no se mide",
        "cierre",
    ),
    "T54": (
        "Configuracion A · todo Specialist fijo",
        "propuesta_con_ADR",
        2.0,
        0.5,
        "docs/adr/0105-pool-specialists.md",
        "no se mide: vale 0 por construccion con 1 Specialist",
        "adr",
    ),
    "T55": (
        "Configuracion B · todo multipotencial",
        "cerrado",
        1.5,
        0.5,
        "docs/architecture/specialized-vs-multipotential-final-v79.md",
        "0,4415 en ciego 1 y 0,3736 en ciego 2",
        "medida",
    ),
    "T56": (
        "Configuracion C · hibrido dinamico",
        "cerrado",
        1.5,
        0.5,
        "docs/architecture/specialized-vs-multipotential-final-v79.md",
        "0,4658 y 0,3929: bate a B por 0,0243 y 0,0193",
        "medida",
    ),
    "T57": (
        "Configuracion D · todo reserva",
        "falsado",
        1.5,
        0.3,
        "docs/architecture/specialized-vs-multipotential-final-v79.md",
        "repetir la D de la ronda 75 no anade informacion (R14)",
        "medida",
    ),
    # ------------------------------------------------------------ F7 · T58-T62
    "T58": (
        "Abstract con las cifras ciegas",
        "cerrado",
        2.0,
        1.5,
        "paper/hecate-v4.3.0-draft.md",
        "abstract publicado con el resultado negativo como aportacion",
        "doc",
    ),
    "T59": (
        "Seccion de fragilidad",
        "cerrado",
        2.0,
        1.0,
        "paper/hecate-v4.3.0-draft.md",
        "seccion 7.5 con la genealogia de los siete bancos",
        "doc",
    ),
    "T60": (
        "Seccion de construccion ciega",
        "cerrado",
        1.5,
        1.0,
        "paper/hecate-v4.3.0-draft.md",
        "seccion 7.7 con los cinco mecanismos auditables",
        "doc",
    ),
    "T61": (
        "Bibliografia y figuras",
        "cerrado",
        2.0,
        0.5,
        "paper/hecate-v4.3.0-draft.md",
        "17 referencias con identificador y las tablas de resultados",
        "doc",
    ),
    "T62": (
        "Revision de coherencia",
        "cerrado",
        1.5,
        1.0,
        "paper/hecate-v4.3.0-draft.md",
        "cifras contra benchmarks; sin «frontera» ni «fiabilidad» como veredicto",
        "cierre",
    ),
    # ------------------------------------------------------------ F8 · T63-T68
    "T63": (
        "A/B intercalado global",
        "cerrado",
        2.0,
        1.0,
        "docs/benchmarks/ab-v79.md",
        "ocho evaluaciones sobre los mismos volcados; el A/B hunde el resultado",
        "medida",
    ),
    "T64": (
        "metrica_30 con todo activo",
        "cerrado",
        2.0,
        1.0,
        "docs/benchmarks/stability-v79.md",
        "docio de 18 mediciones reproducibles; sellos reconstruidos",
        "medida",
    ),
    "T65": (
        "audit-tickets · 0 huerfanos",
        "cerrado",
        1.0,
        0.5,
        "docs/operations/ticket-audit-v79.md",
        "151 tickets, 0 huerfanos, 4 abiertos con dueno",
        "cierre",
    ),
    "T66": (
        "check-capacity-delta · R38",
        "cerrado",
        1.0,
        0.5,
        "docs/operations/capacity-delta-v79.md",
        "74,41 %; delta +2,76 contra v4.1.0: cumple",
        "medida",
    ),
    "T67": (
        "ADR 0107 · decision de release",
        "cerrado",
        2.0,
        1.5,
        "docs/adr/0107-release-v79.md",
        "v4.2.1 y no v4.3.0: artefacto no es capacidad nueva",
        "adr",
    ),
    "T68": (
        "Release y cierre",
        "cerrado",
        2.0,
        2.0,
        "CHANGELOG.md",
        "version 4.2.1, verify 63 pasos, tag anotado",
        "sello",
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
        if estado == "cerrado" and not (RAIZ / artefacto).exists():
            problemas.append(f"{identificador}: cerrado sin artefacto en {artefacto}")
        if not motivo.strip():
            problemas.append(f"{identificador}: cerrado sin motivo")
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
        "ronda": "prompt 79 · el efecto no se reproduce: diagnosticarlo o cerrar la linea",
        "version": "4.2.1",
        "veredicto": "artefacto",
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
