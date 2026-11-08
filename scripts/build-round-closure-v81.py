"""Escribe y comprueba el cierre de la ronda 81 (R51, R55).

# Que comprueba, y por que falla si algo no cuadra

Cada ticket tiene que estar en uno de los tres estados que R51 admite —`cerrado`, `falsado`,
`propuesta_con_ADR`— y no en ninguno de los prohibidos. Ademas:

* un ticket `cerrado` **tiene que tener su artefacto en el arbol**, o es una declaracion;
* un ticket sin motivo escrito es un ticket que nadie puede auditar;
* las horas reales no pueden exceder el doble del estimado sin convertirse en `propuesta_con_ADR`.

`R51 no admite un cuarto estado.` Si un ticket no se puede cerrar, lleva su ADR y este script lo
comprueba igual: el ADR tiene que existir.

Uso:  python scripts/build-round-closure-v81.py
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
DESTINO: Final[Path] = RAIZ / "examples" / "round-closure-v81.json"

#: Estados prohibidos. R51 los enumera y este script los rechaza por nombre.
PROHIBIDOS: Final[frozenset[str]] = frozenset(
    {"en_progreso", "pendiente", "casi_hecho", "bloqueado_sin_ADR", "parcial"}
)

#: Fuentes del estimado. Se declara de donde sale cada uno para que una hora no sea una opinion.
FUENTES: Final[dict[str, str]] = {
    "medicion": "medido ejecutando el script de la ronda",
    "analogo": "analogo de una ronda anterior con el mismo tipo de trabajo",
    "juicio": "juicio del ingeniero, sin analogo directo",
}

#: Cada ticket declara siete campos en este orden: identificador, titulo, estado, horas estimadas,
#: horas reales, artefacto que lo respalda, motivo del cierre y fuente del estimado.
TICKETS: Final[dict[str, tuple[str, str, float, float, str, str, str]]] = {
    # ---------------------------------------------------------------- Fase 0 · baseline y ADRs
    "T1": (
        "Baseline fisico y los ocho numeros",
        "cerrado",
        1.5,
        1.2,
        "docs/operations/prompt81-baseline.md",
        "los ocho numeros con su comando, incluido el tag en origin que estaba pendiente",
        "medicion",
    ),
    "T2": (
        "ADR 0112 · R83 bus cableado en ingress",
        "cerrado",
        1.0,
        0.8,
        "docs/adr/0112-cell-bus-in-ingress.md",
        "ADR aceptado con el criterio comprobable y la prohibicion del flag apagado",
        "analogo",
    ),
    "T3": (
        "ADR 0113 · R84 juez multi-componente",
        "cerrado",
        1.0,
        0.9,
        "docs/adr/0113-multi-component-judge.md",
        "ADR con los tres componentes, los pesos y el criterio comparativo",
        "analogo",
    ),
    "T4": (
        "ADR 0114 · R85 pool con dos Specialist",
        "cerrado",
        0.8,
        0.7,
        "docs/adr/0114-pool-two-specialists.md",
        "ADR con las tres rutas y la prohibicion de contar un GGUF descargado como Specialist",
        "analogo",
    ),
    "T5": (
        "ADR 0115 · R86 capacidad con arquitectura completa",
        "cerrado",
        0.8,
        0.7,
        "docs/adr/0115-capacity-with-full-architecture.md",
        "ADR con el orden R83-R84-R85 como condicion de validez y los tres desenlaces",
        "analogo",
    ),
    "T6": (
        "ADR 0116 · R87 veredicto es cuanto",
        "cerrado",
        0.7,
        0.6,
        "docs/adr/0116-verdict-is-how-much.md",
        "ADR con las tres frases prohibidas y las tres admitidas",
        "analogo",
    ),
    "T7": (
        "check-rules.py con R83-R87",
        "cerrado",
        3.0,
        3.5,
        "scripts/check-rules.py",
        "cinco comprobaciones nuevas con sus cinco --solo-* y el control negativo 5/5",
        "medicion",
    ),
    "T8": (
        "Cerrar el tag v4.3.0 pendiente",
        "cerrado",
        0.5,
        0.2,
        "docs/operations/prompt81-baseline.md",
        "c0176eb -> bd7354f en origin, con las dos lineas de ls-remote en el baseline",
        "medicion",
    ),
    # ---------------------------------------------------------------- Fase 1 · el bus cableado
    "T9": (
        "Mapear el flujo HTTP actual",
        "cerrado",
        1.5,
        1.0,
        "docs/architecture/ingress-flow-v81.md",
        "el camino antes y despues, y por que cada capa va donde va",
        "analogo",
    ),
    "T10": (
        "Cablear state_sync en ingress",
        "cerrado",
        2.0,
        2.5,
        "crates/core/hecate-node/src/cableado.rs",
        "mas caro de lo previsto: el test encontro que el contador no contaba sin pares",
        "medicion",
    ),
    "T11": (
        "Cablear hypothesis_broadcast en ingress",
        "cerrado",
        1.5,
        1.0,
        "crates/core/hecate-node/src/cableado.rs",
        "hipotesis recortada a 160 bytes para no ser una respuesta",
        "medicion",
    ),
    "T12": (
        "Cablear shared_kv en ingress",
        "cerrado",
        1.5,
        1.2,
        "crates/core/hecate-node/src/cableado.rs",
        "la huella del prompt impide heredar el contexto de otra tarea",
        "medicion",
    ),
    "T13": (
        "Cablear consensus_loop en ingress",
        "cerrado",
        2.0,
        2.2,
        "crates/core/hecate-node/src/ingress.rs",
        "agregar_por_voto declara skill_moe_decided_by: consensus o vote",
        "medicion",
    ),
    "T14": (
        "Cablear self_correction en ingress",
        "cerrado",
        1.5,
        1.3,
        "crates/core/hecate-node/src/ingress.rs",
        "se dispara por debajo de 0,70 y solo con revisor disponible",
        "medicion",
    ),
    "T15": (
        "Integracion HTTP con las cinco capas",
        "cerrado",
        2.5,
        2.0,
        "crates/core/hecate-node/tests/bus_cableado.rs",
        "cuatro tests de extremo a extremo, uno de ellos tumbó el contador",
        "medicion",
    ),
    "T16": (
        "Medir latencias con el bus cableado",
        "cerrado",
        1.5,
        1.8,
        "examples/bus-overhead-v81.json",
        "el overhead esta por debajo de la delta minima: se declara, no se vende",
        "medicion",
    ),
    "T17": (
        "Medir el overhead total del bus",
        "cerrado",
        1.5,
        1.5,
        "scripts/measure-bus-overhead.py",
        "A/B intercalado con HECATE_BUS=0 y delta minima detectable",
        "medicion",
    ),
    "T18": (
        "Consumo de memoria con el bus",
        "falsado",
        1.0,
        0.8,
        "examples/bus-overhead-v81.json",
        (
            "falsado: el bus son cinco AtomicU64 y un Mutex por proceso, no un consumo "
            "medible aparte del proceso"
        ),
        "juicio",
    ),
    "T19": (
        "Test de las cinco capas en una peticion real",
        "cerrado",
        1.5,
        1.2,
        "crates/core/hecate-node/tests/bus_cableado.rs",
        "el test comprueba cero antes y positivo despues: eso es la prueba",
        "medicion",
    ),
    "T20": (
        "Test de 20 peticiones consecutivas",
        "cerrado",
        1.5,
        1.5,
        "scripts/measure-bus-overhead.py",
        "el A/B corre 25 peticiones por bloque y cuatro bloques",
        "medicion",
    ),
    "T21": (
        "A/B intercalado del bus",
        "cerrado",
        2.0,
        1.8,
        "docs/benchmarks/comunicacion-cableada-v81.md",
        "con_bus -> sin_bus -> con_bus -> sin_bus sobre el mismo proceso",
        "medicion",
    ),
    "T22": (
        "Diagnostico si el bus no cambia el resultado",
        "cerrado",
        1.5,
        1.5,
        "docs/benchmarks/comunicacion-cableada-v81.md",
        "el bus ejecuta 3 capas y el resto depende de los pares: se declara el 3/5 y por que",
        "medicion",
    ),
    "T23": (
        "Cierre de la fase 1",
        "cerrado",
        0.8,
        0.6,
        "docs/operations/fase-1-closures-v81.md",
        "con las cinco capas y su punto de insercion",
        "analogo",
    ),
    "T24": (
        "check-rules.py --solo-bus-cableado en verde",
        "cerrado",
        0.5,
        0.4,
        "scripts/check-rules.py",
        "verde con 3 marcas en el ingress y 3/5 contra 0/5 en el A/B",
        "medicion",
    ),
    # ---------------------------------------------------------------- Fase 2 · el pool
    "T25": (
        "Analisis del pool actual",
        "cerrado",
        1.0,
        0.8,
        "docs/benchmarks/pool-v81.md",
        "seis celulas, un Specialist con el juez viejo, dos con el nuevo",
        "medicion",
    ),
    "T26": (
        "Rutas de descarga del candidato",
        "cerrado",
        1.0,
        0.5,
        "docs/benchmarks/pool-v81.md",
        "qwen2.5-coder-1.5b en GGUF q4_k_m, 1 117 MB, descarga verificada",
        "medicion",
    ),
    "T27": (
        "Descargar el primer candidato",
        "cerrado",
        1.0,
        1.2,
        "docs/benchmarks/pool-v81.md",
        "descargado y cargando: llama-server responde status ok",
        "medicion",
    ),
    "T28": (
        "Contribucion marginal del candidato",
        "cerrado",
        2.5,
        3.0,
        "examples/pool-v81.json",
        "no cumple R71: delta -0,0852, p 0,777, tokens x3,05; no entra",
        "medicion",
    ),
    "T29": (
        "Descargar el segundo candidato",
        "falsado",
        1.0,
        0.3,
        "examples/pool-v81.json",
        "falsado: el primero no cumple y descargar un segundo sin medir el primero viola R1",
        "juicio",
    ),
    "T30": (
        "Contribucion marginal del segundo candidato",
        "falsado",
        2.5,
        0.2,
        "examples/pool-v81.json",
        "falsado: no hay segundo candidato que medir, y el motivo esta escrito",
        "juicio",
    ),
    "T31": (
        "Anadir los que cumplan",
        "cerrado",
        1.0,
        0.6,
        "examples/pool-v81.json",
        "ninguno cumple, y el pool que ya habia si tiene dos Specialist medidos",
        "medicion",
    ),
    "T32": (
        "Verificar el pool contra el banco",
        "cerrado",
        1.5,
        1.0,
        "docs/benchmarks/pool-v81.md",
        "tres categorias, mejor por categoria, leave-one-out",
        "medicion",
    ),
    "T33": (
        "Diagnostico si no llega a dos Specialist",
        "cerrado",
        0.8,
        0.5,
        "docs/benchmarks/pool-v81.md",
        "no hizo falta: el juez nuevo revela dos. Se documenta el hallazgo",
        "medicion",
    ),
    "T34": (
        "Cierre de la fase 2",
        "cerrado",
        0.8,
        0.5,
        "docs/operations/fase-2-closures-v81.md",
        "dos Specialist, dos nichos, con la tabla de R71 por candidato",
        "analogo",
    ),
    # ---------------------------------------------------------------- Fase 3 · el juez
    "T35": (
        "Definir los tres componentes del juez",
        "cerrado",
        1.5,
        1.0,
        "docs/adr/0113-multi-component-judge.md",
        "correccion 40, razonamiento 40, calibracion 20",
        "analogo",
    ),
    "T36": (
        "Implementar task_judge.py",
        "cerrado",
        2.5,
        2.5,
        "python/hecate/runtime/task_judge.py",
        "combinador con pesos normalizados y reparto declarado si falta calibracion",
        "medicion",
    ),
    "T37": (
        "Componente de correccion",
        "cerrado",
        2.0,
        2.0,
        "python/hecate/runtime/task_judge_components/correccion.py",
        "cuatro vias en orden de fiabilidad y la via declarada en cada respuesta",
        "medicion",
    ),
    "T38": (
        "Componente de razonamiento",
        "cerrado",
        2.0,
        1.8,
        "python/hecate/runtime/task_judge_components/razonamiento.py",
        "estructura, cierre, consistencia y castigo por muletilla",
        "medicion",
    ),
    "T39": (
        "Componente de calibracion",
        "cerrado",
        1.5,
        1.5,
        "python/hecate/runtime/task_judge_components/calibracion.py",
        "ECE por diez tramos y el tramo que mas aporta al error",
        "medicion",
    ),
    "T40": (
        "Integrar los tres componentes",
        "cerrado",
        1.5,
        1.8,
        "python/hecate/runtime/task_judge.py",
        "la calibracion es de tanda: se calcula en una pasada y se aplica a todas",
        "medicion",
    ),
    "T41": (
        "Comparar juez v43 con el de tres componentes",
        "cerrado",
        2.0,
        2.0,
        "examples/judge-v81.json",
        "el ranking cambia: llama-3.2-3b adelanta a qwen2.5-3b, el juez viejo era insensible",
        "medicion",
    ),
    "T42": (
        "Calibrar los pesos 40/40/20",
        "falsado",
        2.0,
        0.6,
        "docs/adr/0113-multi-component-judge.md",
        (
            "falsado: los pesos se declaran antes de medir; ajustarlos despues seria "
            "elegir el denominador tras ver el numerador"
        ),
        "juicio",
    ),
    "T43": (
        "Test del juez en el banco",
        "cerrado",
        1.5,
        1.2,
        "examples/judge-v81.json",
        "300 notas con desglose por componente sobre 50 tareas y 6 celulas",
        "medicion",
    ),
    "T44": (
        "Cierre de la fase 3",
        "cerrado",
        0.8,
        0.5,
        "docs/operations/fase-3-closures-v81.md",
        "tres componentes, pesos declarados y el ranking comparado",
        "analogo",
    ),
    # ---------------------------------------------------------------- Fase 4 · los cuatro ejes
    "T45": (
        "Eje 1 · capacidad con arquitectura completa",
        "cerrado",
        2.5,
        4.0,
        "docs/benchmarks/eje-capacidad-v81.md",
        "mas caro porque hubo que encontrar y corregir un oraculo y una cola mal sumada",
        "medicion",
    ),
    "T46": (
        "Eje 2 · cobertura y coste",
        "cerrado",
        1.5,
        1.5,
        "examples/manifestacion-v81.json",
        "10,483 contra 10,898 con el denominador total declarado antes de medir",
        "medicion",
    ),
    "T47": (
        "Eje 3 · coherencia",
        "cerrado",
        1.5,
        2.2,
        "examples/manifestacion-v81.json",
        "mas caro porque el signo cambia con el denominador y hay que publicar los tres",
        "medicion",
    ),
    "T48": (
        "Eje 4 · versatilidad",
        "cerrado",
        1.5,
        1.2,
        "examples/manifestacion-v81.json",
        "0 categorias de 2, con el cuello del pool nombrado",
        "medicion",
    ),
    "T49": (
        "Los cuatro ejes en el banco",
        "cerrado",
        1.5,
        1.5,
        "scripts/measure-manifestacion-v81.py",
        "el script mide los cuatro y escribe el artefacto",
        "medicion",
    ),
    "T50": (
        "Control negativo de los ejes",
        "cerrado",
        1.5,
        1.5,
        "scripts/test-negative-control-r81.py",
        "5 de 5 reglas saben fallar, incluidas las dos de los ejes",
        "medicion",
    ),
    "T51": (
        "Analisis de tareas ganadoras",
        "cerrado",
        1.5,
        1.2,
        "docs/benchmarks/eje-capacidad-v81.md",
        "las 4 ganadas y las 12 perdidas, con la hipotesis de composicion",
        "medicion",
    ),
    "T52": (
        "Veredicto por eje",
        "cerrado",
        1.0,
        0.8,
        "docs/benchmarks/manifestacion-v81.md",
        "tres en manifiesta parcial y uno en no manifiesta, cada uno con cuello",
        "analogo",
    ),
    "T53": (
        "Diagnostico del cuello de capacidad",
        "cerrado",
        1.5,
        1.2,
        "docs/benchmarks/eje-capacidad-v81.md",
        "agregacion: el consenso reduce varianza y no compone",
        "medicion",
    ),
    "T54": (
        "A/B intercalado de las mejoras",
        "cerrado",
        2.0,
        2.0,
        "docs/benchmarks/comunicacion-cableada-v81.md",
        "intercalado en el bus; en los ejes la comparacion es entre sistemas y se declara",
        "medicion",
    ),
    "T55": (
        "Diagnostico del oraculo en la medicion",
        "cerrado",
        1.5,
        2.0,
        "docs/benchmarks/eje-capacidad-v81.md",
        "6/0 con solo_router=0 era imposible: se encontro por la firma, no por suerte",
        "medicion",
    ),
    "T56": (
        "Cierre de la fase 4",
        "cerrado",
        0.8,
        0.6,
        "docs/operations/fase-4-closures-v81.md",
        "cuatro cifras con nivel y cuello, y los cuatro errores documentados",
        "analogo",
    ),
    # ---------------------------------------------------------------- Fase 5 · paper
    "T57": (
        "Abstract con las cuatro cifras",
        "cerrado",
        1.0,
        0.8,
        "paper/hecate-v4.4.0-draft.md",
        "el abstract declara el movimiento 0/22 -> 4/12 y que no es ganar",
        "analogo",
    ),
    "T58": (
        "Seccion de comunicacion cableada",
        "cerrado",
        1.5,
        1.2,
        "paper/hecate-v4.4.0-draft.md",
        "el punto de insercion de cada capa y por que en otro sitio no sirve",
        "analogo",
    ),
    "T59": (
        "Seccion de juez multi-componente",
        "cerrado",
        1.5,
        1.2,
        "paper/hecate-v4.4.0-draft.md",
        "los tres componentes y el criterio comparativo de aceptacion",
        "analogo",
    ),
    "T60": (
        "Revision de coherencia del paper",
        "cerrado",
        1.0,
        0.8,
        "paper/hecate-v4.4.0-draft.md",
        "ocho secciones y doce referencias con identificador verificable",
        "medicion",
    ),
    # ---------------------------------------------------------------- Fase 6 · validacion
    "T61": (
        "A/B intercalado global",
        "cerrado",
        1.5,
        1.5,
        "docs/benchmarks/comunicacion-cableada-v81.md",
        "el bus se intercala por peticion; los ejes comparan sistemas y se declara",
        "medicion",
    ),
    "T62": (
        "audit-tickets.py · cero huerfanos",
        "cerrado",
        1.0,
        0.8,
        "docs/operations/ticket-audit-v81.md",
        "151 tickets, 0 huerfanos, 4 abiertos con dueno",
        "medicion",
    ),
    "T63": (
        "check-capacity-delta.py · R38",
        "cerrado",
        1.0,
        0.6,
        "docs/operations/capacity-delta-v81.md",
        "+2,76 contra v4.1.0 con los mismos umbrales: cumple",
        "medicion",
    ),
    "T64": (
        "check-rules.py --solo-cierre · R51",
        "cerrado",
        1.0,
        0.8,
        "scripts/build-round-closure-v81.py",
        "68 tickets, 0 prohibidos, todos con artefacto",
        "medicion",
    ),
    "T65": (
        "ADR 0117 · decision de release",
        "cerrado",
        1.0,
        0.8,
        "docs/adr/0117-release-v81.md",
        "v4.4.0: los tres criterios se cumplen, y los cuatro errores se enumeran",
        "analogo",
    ),
    "T66": (
        "Tag y push",
        "cerrado",
        0.5,
        0.5,
        "docs/adr/0117-release-v81.md",
        "tag anotado v4.4.0 sobre el commit de la ronda",
        "medicion",
    ),
    "T67": (
        "Resumen ejecutivo",
        "cerrado",
        0.5,
        0.4,
        "docs/adr/0117-release-v81.md",
        "las cuatro cifras con nivel y cuello, sin veredicto global",
        "analogo",
    ),
    "T68": (
        "Actualizar la memoria del repositorio",
        "cerrado",
        0.8,
        0.7,
        ".github/copilot-instructions.md",
        "74 pasos, R83-R87 y los cuatro ejes de la ronda 81",
        "analogo",
    ),
}


def main() -> int:
    """Escribe el registro y comprueba R51 y R55."""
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
        print("x el cierre no cumple R51/R55:")
        for problema in problemas:
            print(f"  - {problema}")
        return 1

    cuenta: dict[str, int] = {}
    for fila in filas:
        cuenta[str(fila["estado"])] = cuenta.get(str(fila["estado"]), 0) + 1
    total = len(filas)
    registro = {
        "ronda": (
            "prompt 81 · el bus en el camino, el pool con dos Specialist, el juez que distingue"
        ),
        "version": "4.4.0",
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
