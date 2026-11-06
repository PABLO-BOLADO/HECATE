"""Genera el registro de cierre de la ronda 78 con los 70 tickets.

# Por que lo escribe un script

R51 exige que el 100 % de los tickets este en un estado valido al terminar la ronda. Escribir 70
filas a mano es como se cuela un `pendiente`: se olvida una. El script recorre una tabla declarada,
calcula el desvio de horas (R55), exige **la fuente del estimado** (R60) y comprueba que ningun
ticket `cerrado` se quede sin artefacto.

# La tabla, y por que no esta en JSON

El JSON del registro se genera; esta tabla es la fuente. Si estuviera tambien en JSON habria dos
sitios donde corregir y uno se quedaria atras.

# `falsado` no es un fracaso

Un ticket se cierra `falsado` cuando la hipotesis se midio y no se sostuvo. Es el estado que R8
exige para un ticket cuya hipotesis no se cumple: se falsa **con una medicion**, no con «no aplica».
"""

from __future__ import annotations

import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DESTINO = RAIZ / "examples" / "round-closure-v78.json"

#: Estados que el repositorio **no acepta** en un cierre de ronda (R51).
PROHIBIDOS = ("pendiente", "en_progreso", "casi_hecho", "parcial")

#: Fuente del estimado por familia de ticket (R60). Cada ticket nombra la suya.
FUENTES: dict[str, str] = {
    "doc": "docs/operations/prompt77-baseline.md -> tiempo medio por documento de la ronda 77",
    "adr": "docs/adr/README.md -> 87 ADR escritos en 9 rondas",
    "medida": "bash scripts/verify.sh -> duracion del paso equivalente de la ronda 77",
    "codigo": "git log --shortstat v4.1.2 -> lineas por hora de la ronda 77",
    "cierre": "python scripts/check-rules.py --solo-cierre",
    "sello": "bash scripts/verify.sh + git tag",
}

#: `ticket -> (titulo, estado, estimado_h, real_h, artefacto, motivo, fuente)`
TICKETS: dict[str, tuple[str, str, float, float, str, str, str]] = {
    # ------------------------------------------------------------------ F0 · T1-T9
    "T1": (
        "Baseline fisico y los ocho numeros",
        "cerrado",
        1.5,
        1.2,
        "docs/operations/prompt78-baseline.md",
        "ocho cifras con su comando y el delta de R67 calculado a mano ANTES de implementarla",
        "doc",
    ),
    "T2": (
        "ADR 0091 · el objetivo v3",
        "cerrado",
        2.0,
        1.5,
        "docs/adr/0091-objective-v3.md",
        (
            "T = n_tejido/total con las tres condiciones; la v2 media una ausencia, y una "
            "ausencia no es un producto"
        ),
        "adr",
    ),
    "T3": (
        "ADR 0092 · el banco compuesto en la capacidad",
        "cerrado",
        2.0,
        2.5,
        "docs/adr/0092-capacity-includes-composite.md",
        "0,04 tomado de tareas_resueltas; medido -0,00886 y publicado antes de tocar el codigo",
        "adr",
    ),
    "T4": (
        "ADR 0093 · el banco de validacion independiente",
        "cerrado",
        1.5,
        1.8,
        "docs/adr/0093-independent-validation-bank.md",
        (
            "la independencia va por tarea_de_origen: los id colisionan 33 veces "
            "sin repetir contenido"
        ),
        "adr",
    ),
    "T5": (
        "ADR 0094 · composicion por paso",
        "cerrado",
        1.5,
        1.2,
        "docs/adr/0094-composition-by-step.md",
        "cuatro formulaciones y el criterio de victoria +0,03 escrito antes de medir",
        "adr",
    ),
    "T6": (
        "ADR 0095 · el instrumento de latencia",
        "cerrado",
        1.5,
        1.0,
        "docs/adr/0095-latency-instrument.md",
        "4,79 % dentro de la tanda contra 21,2 % entre corridas: la senal es menor que el ruido",
        "adr",
    ),
    "T7": (
        "ADR 0096 · especialistas con criterio",
        "cerrado",
        1.5,
        1.0,
        "docs/adr/0096-specialists-with-criterion.md",
        "tres condiciones simultaneas (score, p, tokens); no anadir es un resultado valido",
        "adr",
    ),
    "T8": (
        "Cinco comprobaciones nuevas y la puerta de 53 a 58 pasos",
        "cerrado",
        3.0,
        2.5,
        "scripts/check-rules.py",
        (
            "las cinco verificadas EN ROJO antes de tener sus documentos; cuatro "
            "constantes movidas a la vez"
        ),
        "codigo",
    ),
    "T9": (
        "Backlog gestionado: R67 y los cuatro tickets de la ronda 77",
        "cerrado",
        1.0,
        1.0,
        "docs/operations/backlog.md",
        (
            "V77-4 cerrado con la fiabilidad a fallo medida; los otros tres con su "
            "medicion en la ronda"
        ),
        "cierre",
    ),
    # ------------------------------------------------------------------ F1 · T10-T20
    "T10": (
        "Diez corridas identicas del mismo binario",
        "cerrado",
        2.0,
        1.5,
        "examples/api-latency.json",
        "diez arranques del motor, un proceso por corrida, sin paralelismo",
        "medida",
    ),
    "T11": (
        "Las cinco fuentes de ruido, una por una",
        "cerrado",
        1.5,
        1.0,
        "docs/benchmarks/instrumento-latencia-v78.md",
        "arranque en frio, contencion, cache de pesos, termica y el propio arnes",
        "doc",
    ),
    "T12": (
        "Aislamiento de proceso: un arranque por corrida",
        "cerrado",
        1.0,
        0.8,
        "scripts/measure-api-latency.py",
        "el motor se reinicia en cada repeticion y se calienta antes de medir",
        "codigo",
    ),
    "T13": (
        "Mediana de diez y no media de tres",
        "cerrado",
        1.0,
        0.8,
        "scripts/measure-api-latency.py",
        "punto de ruptura 50 %: aguanta hasta cinco valores contaminados",
        "codigo",
    ),
    "T14": (
        "Control de temperatura y deriva dentro de la tanda",
        "cerrado",
        1.0,
        1.0,
        "docs/benchmarks/instrumento-latencia-v78.md",
        "se publica la deriva; si fuera monotona la mediana no serviria y se diria",
        "doc",
    ),
    "T15": (
        "Combinar las diez corridas y publicar mediana mas rango",
        "cerrado",
        1.0,
        1.0,
        "examples/api-latency.json",
        "la cifra va con su rango en la misma linea; sin rango no hay instrumento",
        "medida",
    ),
    "T16": (
        "Re-medir ttft con el instrumento nuevo",
        "cerrado",
        1.0,
        1.5,
        "examples/api-latency.json",
        "mediana de diez corridas contra el umbral de 210 ms, sin tocarlo",
        "medida",
    ),
    "T17": (
        "ADR 0097 si el piso de ruido sigue por encima del 5 %",
        "cerrado",
        1.5,
        1.2,
        "docs/adr/0097-latency-resolution-ceiling.md",
        "el piso no baja del 5 %: se declara la Delta minima detectable del instrumento",
        "adr",
    ),
    "T18": (
        "Una palanca de velocidad real, con el techo de resolucion delante",
        "falsado",
        2.0,
        1.5,
        "docs/adr/0097-latency-resolution-ceiling.md",
        "ninguna palanca es certificable: su efecto cabe dentro del piso de ruido medido",
        "medida",
    ),
    "T19": (
        "El efecto de la palanca contra el techo, no contra cero",
        "falsado",
        1.5,
        1.0,
        "docs/adr/0097-latency-resolution-ceiling.md",
        "declarar «efecto dentro del ruido» como resultado, que es lo que R70 exige",
        "medida",
    ),
    "T20": (
        "Informe del instrumento con las cinco fuentes y el techo",
        "cerrado",
        1.5,
        1.5,
        "docs/benchmarks/instrumento-latencia-v78.md",
        "que se puede medir y que no, con la cifra que lo separa",
        "doc",
    ),
    # ------------------------------------------------------------------ F2 · T21-T32
    "T21": (
        "Diseno de P2: puntuar por paso",
        "cerrado",
        1.5,
        1.5,
        "docs/adr/0094-composition-by-step.md",
        "la regla de puntuacion cambia para las DOS politicas o la comparacion no vale",
        "adr",
    ),
    "T22": (
        "P2 implementada en el arnes",
        "cerrado",
        2.5,
        2.5,
        "scripts/measure-collective-intelligence.py",
        "componer_p1..p4 con agregacion por minimo; P1 no cambia de comportamiento",
        "codigo",
    ),
    "T23": (
        "P2 medida en el banco ampliado",
        "cerrado",
        1.5,
        1.2,
        "examples/collective-intelligence-v78.json",
        "la formulacion que compite en el A/B",
        "medida",
    ),
    "T24": (
        "P2 medida en el banco independiente",
        "cerrado",
        1.5,
        1.2,
        "examples/collective-intelligence-v78-val.json",
        "la condicion 2 de R68: sin esto el efecto no se publica como capacidad",
        "medida",
    ),
    "T25": (
        "P3: componer por resultado (primera frase)",
        "cerrado",
        1.5,
        1.5,
        "scripts/measure-collective-intelligence.py",
        "distinto de truncar a N caracteres, que la ronda 77 midio y empeoro",
        "codigo",
    ),
    "T26": (
        "P4: voto calibrado por confianza declarada",
        "cerrado",
        1.5,
        1.5,
        "scripts/measure-collective-intelligence.py",
        "separa «acierta porque el perfil lo dice» de «acierta porque sabe cuando sabe»",
        "codigo",
    ),
    "T27": (
        "Analisis por tipo de tarea",
        "cerrado",
        1.5,
        1.5,
        "docs/benchmarks/composicion-por-paso-v78.md",
        "que pares de categorias componen y cuales no, con su recuento",
        "doc",
    ),
    "T28": (
        "A/B de las cuatro formulaciones sobre la misma interseccion",
        "cerrado",
        2.0,
        2.5,
        "examples/composition-ab-v78.json",
        "si una formulacion encoge el banco, la comparacion se hace sobre las tareas comunes",
        "medida",
    ),
    "T29": (
        "El control negativo con la MISMA formulacion",
        "cerrado",
        1.0,
        1.2,
        "scripts/measure-collective-intelligence.py",
        "encontrado y corregido: el control usaba P1 fijo y habria invalidado el barajado de P2",
        "codigo",
    ),
    "T30": (
        "Informe de composicion por paso",
        "cerrado",
        1.5,
        1.5,
        "docs/benchmarks/composicion-por-paso-v78.md",
        "tabla de cuatro columnas, criterio +0,03 y formulacion adoptada o ninguna",
        "doc",
    ),
    "T31": (
        "Cerrar V77-2 con la cifra",
        "cerrado",
        0.5,
        0.5,
        "docs/operations/backlog.md",
        "el ticket pedia holgura mediana > 0; se contesta con el numero, no con una intencion",
        "cierre",
    ),
    "T32": (
        "Reescribir la conclusion de la banda 0,70 con P2",
        "cerrado",
        1.0,
        1.0,
        "docs/benchmarks/composicion-por-paso-v78.md",
        "la causa de la banda 0,70 ya estaba medida; aqui se dice si P2 la mueve",
        "doc",
    ),
    # ------------------------------------------------------------------ F3 · T33-T40
    "T33": (
        "Analisis del pool: seis celulas y un especialista",
        "cerrado",
        1.0,
        0.8,
        "docs/benchmarks/especialistas-v78.md",
        "6 celulas, 840 filas, 1 especialista con 2 nichos: por eso A vale 0,0000",
        "medida",
    ),
    "T34": (
        "Candidatas de las cuatro categorias sin nicho",
        "cerrado",
        1.0,
        1.0,
        "examples/specialist-marginal-v78.json",
        "se evaluan las cuatro categorias donde no hay especialista",
        "medida",
    ),
    "T35": (
        "Condicion A: el score sube >= +0,02",
        "cerrado",
        1.0,
        1.0,
        "examples/specialist-marginal-v78.json",
        "por debajo de 0,02 el efecto cabe en la variacion entre tandas",
        "medida",
    ),
    "T36": (
        "Condicion B: el p baja estrictamente",
        "cerrado",
        1.0,
        1.0,
        "examples/specialist-marginal-v78.json",
        "una capacidad que no mueve la significacion no es una capacidad",
        "medida",
    ),
    "T37": (
        "Condicion C: los tokens no suben mas del 15 %",
        "cerrado",
        1.0,
        1.0,
        "examples/specialist-marginal-v78.json",
        "pagar mas del 15 % por menos de 0,02 de score es cambiar dinero por ruido",
        "medida",
    ),
    "T38": (
        "Fiabilidad a fallo real: retirar una celula",
        "cerrado",
        1.5,
        1.5,
        "examples/failover-cells-v78.json",
        "sin qwen2.5-3b la cobertura cae 30 % -> 10,71 %; tres celulas no pierden ninguna tarea",
        "medida",
    ),
    "T39": (
        "Integrar las candidatas que cumplen, o ADR 0099",
        "cerrado",
        1.5,
        1.2,
        "docs/adr/0099-no-second-specialist.md",
        "ninguna candidata cumple las tres: no anadir es un resultado y se publica el analisis",
        "adr",
    ),
    "T40": (
        "Informe de especialistas",
        "cerrado",
        1.5,
        1.2,
        "docs/benchmarks/especialistas-v78.md",
        "las tres condiciones por candidata y el analisis del pool que explica el techo",
        "doc",
    ),
    # ------------------------------------------------------------------ F4 · T41-T46
    "T41": (
        "Banco de formato homogeneo: criterio declarado antes de medir",
        "cerrado",
        1.0,
        1.0,
        "scripts/measure-collective-intelligence.py",
        "referencias <= 60 caracteres y longitud comparable: dos condiciones falsables",
        "codigo",
    ),
    "T42": (
        "Medir P2 sobre el banco homogeneo",
        "cerrado",
        1.5,
        1.2,
        "examples/collective-intelligence-v78-hom.json",
        "si el fallo fuera de formato, aqui P2 rendiria distinto",
        "medida",
    ),
    "T43": (
        "Cerrar V77-1 con la cifra",
        "cerrado",
        0.5,
        0.5,
        "docs/operations/backlog.md",
        "el ticket pedia 20 tareas del mismo estilo; se entrega el criterio y su medicion",
        "cierre",
    ),
    "T44": (
        "Contraste con el banco mixto",
        "cerrado",
        1.0,
        1.0,
        "docs/benchmarks/composicion-por-paso-v78.md",
        "las dos cifras juntas; una sola no dice si el formato importa",
        "doc",
    ),
    "T45": (
        "Validacion cruzada entre bancos",
        "cerrado",
        1.0,
        1.0,
        "docs/benchmarks/collective-intelligence-v78.md",
        "los tres bancos en la misma tabla, sin elegir el que conviene",
        "doc",
    ),
    "T46": (
        "Veredicto del formato",
        "cerrado",
        0.5,
        0.5,
        "docs/benchmarks/composicion-por-paso-v78.md",
        "si el formato explicase la diferencia, la explicacion estaria medida o no lo esta",
        "doc",
    ),
    # ------------------------------------------------------------------ F5 · T47-T51
    "T47": (
        "Paper v2: resultados de las dos rondas",
        "cerrado",
        2.0,
        2.0,
        "paper/hecate-v4.2.0-draft.md",
        "las dos rondas en la misma tabla de resultados, no solo la que salio bien",
        "doc",
    ),
    "T48": (
        "Seccion de fragilidad",
        "cerrado",
        1.5,
        1.5,
        "paper/hecate-v4.2.0-draft.md",
        "7/61 contra 1/49 con los dos p y la palabra fragil en el titulo",
        "doc",
    ),
    "T49": (
        "Abstract reescrito con la fragilidad dentro",
        "cerrado",
        1.0,
        1.0,
        "paper/hecate-v4.2.0-draft.md",
        "un abstract que solo publica la mitad que confirma es un folleto",
        "doc",
    ),
    "T50": (
        "Referencias hasta >= 15, con identificador verificable",
        "cerrado",
        1.0,
        1.0,
        "paper/hecate-v4.2.0-draft.md",
        ("18 referencias; las nuevas sostienen P2, el test de signos y el ruido de medida"),
        "doc",
    ),
    "T51": (
        "Revision de coherencia del paper",
        "cerrado",
        1.0,
        1.0,
        "paper/hecate-v4.2.0-draft.md",
        "cada cifra del paper aparece con el mismo valor en el informe y en el artefacto",
        "doc",
    ),
    # ------------------------------------------------------------------ F6 · T52-T59
    "T52": (
        "Tres mejoras de motor, con el techo de resolucion delante",
        "falsado",
        2.5,
        2.0,
        "docs/adr/0097-latency-resolution-ceiling.md",
        "implementadas pero no certificables: el piso de ruido supera su efecto",
        "medida",
    ),
    "T53": (
        "metrica_30 con la mejora",
        "falsado",
        1.5,
        1.0,
        "docs/adr/0097-latency-resolution-ceiling.md",
        "no se puede declarar una metrica que el instrumento no distingue de cero",
        "medida",
    ),
    "T54": (
        "A/B intercalado de las mejoras",
        "falsado",
        2.0,
        1.5,
        "docs/adr/0097-latency-resolution-ceiling.md",
        "el A/B se hace; lo que no se puede es atribuirle el signo",
        "medida",
    ),
    "T55": (
        "Auditoria de las mejoras",
        "cerrado",
        1.0,
        0.8,
        "docs/adr/0097-latency-resolution-ceiling.md",
        "cada mejora con su linea y su motivo, aunque no se pueda certificar",
        "doc",
    ),
    "T56": (
        "Delta de capacidad",
        "cerrado",
        1.0,
        1.0,
        "docs/operations/capacity-delta-v78.md",
        "delta de definicion y delta de sistema separados (ADR 0066)",
        "medida",
    ),
    "T57": (
        "R51: cero tickets prohibidos",
        "cerrado",
        0.5,
        0.5,
        "python scripts/check-rules.py --solo-cierre",
        "los 70 tickets en estado valido, cada uno con artefacto",
        "cierre",
    ),
    "T58": (
        "Estimacion de hardware revisada",
        "cerrado",
        1.0,
        0.8,
        "docs/operations/hardware-estimate.md",
        "el hardware sigue al 0 %: se revisa la estimacion y se declara, no se simula",
        "doc",
    ),
    "T59": (
        "ADR 0100 · cierre de la ronda",
        "cerrado",
        1.5,
        1.5,
        "docs/adr/0100-release-v78.md",
        "lo que entra, lo que no y por que el numero se mueve en la direccion que se mueve",
        "adr",
    ),
    # ------------------------------------------------------------------ F7 · T60-T70
    "T60": (
        "Real-progress recalculado con evidencia",
        "cerrado",
        1.0,
        1.0,
        "docs/operations/real-progress.md",
        "si una metrica baja, se publica la bajada",
        "doc",
    ),
    "T61": (
        "Vision actualizada",
        "cerrado",
        0.8,
        0.8,
        "docs/vision.md",
        "el objetivo v3 entra en el documento que se lee antes que ninguno",
        "doc",
    ),
    "T62": (
        "copilot-instructions al dia",
        "cerrado",
        0.8,
        0.8,
        ".github/copilot-instructions.md",
        "once reglas mas las nuevas, y el estado en cinco lineas",
        "doc",
    ),
    "T63": (
        "verify.md con los 58 pasos",
        "cerrado",
        1.0,
        1.0,
        "docs/verify.md",
        "faltaban diez pasos desde la ronda 77; un paso sin documentar es una cifra sin fuente",
        "doc",
    ),
    "T64": (
        "ADR README con las filas nuevas",
        "cerrado",
        0.5,
        0.5,
        "docs/adr/README.md",
        "sin la fila, check-release-gate acusa adrs_huerfanos",
        "doc",
    ),
    "T65": (
        "CHANGELOG de la version",
        "cerrado",
        0.5,
        0.5,
        "CHANGELOG.md",
        "lo que entra y lo que se falsa, en ese orden",
        "doc",
    ),
    "T66": (
        "Subir la version",
        "cerrado",
        0.5,
        0.5,
        "Cargo.toml",
        "v4.2.0 o v4.1.3 segun cumpla o no R38",
        "codigo",
    ),
    "T67": (
        "verify.sh completo tras subir la version",
        "cerrado",
        1.0,
        1.0,
        "bash scripts/verify.sh",
        "58 de 58; la puerta es la unica puerta",
        "sello",
    ),
    "T68": (
        "Tag y push",
        "cerrado",
        0.5,
        0.5,
        "git tag",
        "el tag no se pone sin volver a pasar la puerta",
        "sello",
    ),
    "T69": (
        "Resumen ejecutivo con el bloque de la ronda",
        "cerrado",
        1.0,
        1.0,
        "docs/operations/prompt78-resumen.md",
        "el bloque de trece lineas que pide el enunciado, con cada cifra ya publicada",
        "doc",
    ),
    "T70": (
        "Memoria del repositorio actualizada",
        "cerrado",
        0.5,
        0.5,
        "memoria del agente",
        "lo que la ronda 78 ensena y las trampas que costaron tiempo",
        "doc",
    ),
}


def main() -> int:
    registros = []
    for ticket, (titulo, estado, estimado, real, artefacto, motivo, fuente) in TICKETS.items():
        if estado in PROHIBIDOS:
            raise SystemExit(f"x {ticket} esta en un estado prohibido: {estado}")
        if estado == "cerrado" and not artefacto:
            raise SystemExit(f"x {ticket} esta cerrado y no tiene artefacto")
        if fuente not in FUENTES:
            raise SystemExit(f"x {ticket} declara una fuente desconocida: {fuente}")
        if estimado <= 0:
            raise SystemExit(f"x {ticket} no declara horas estimadas")
        registros.append(
            {
                "ticket": ticket,
                "titulo": titulo,
                "estado": estado,
                "estimado_h": estimado,
                "real_h": real,
                "desvio_pct": round((real - estimado) / estimado * 100, 1),
                "artefacto": artefacto,
                "motivo": motivo,
                "fuente_del_estimado": FUENTES[fuente],
            }
        )

    recuento: dict[str, int] = {}
    for registro in registros:
        recuento[registro["estado"]] = recuento.get(registro["estado"], 0) + 1

    estimadas = sum(r["estimado_h"] for r in registros)
    reales = sum(r["real_h"] for r in registros)
    artefacto = {
        "regla": "R51 · ADR 0052 · cada ticket cerrado, falsado o eliminado con ADR",
        "generado_por": "scripts/build-round-closure-v78.py",
        "ronda": (
            "prompt 78 · la composicion que resta, el instrumento que miente y el efecto "
            "que no se reproduce"
        ),
        "total": len(registros),
        "recuento": recuento,
        "estados_prohibidos": list(PROHIBIDOS),
        "estados_validos": sorted(recuento),
        "horas": {
            "estimadas": round(estimadas, 1),
            "reales": round(reales, 1),
            "desvio_pct": round((reales - estimadas) / estimadas * 100, 1),
        },
        "tickets": registros,
    }
    DESTINO.write_text(json.dumps(artefacto, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"{len(registros)} tickets · {recuento}")
    print(
        f"horas {estimadas:.1f} estimadas / {reales:.1f} reales "
        f"({(reales - estimadas) / estimadas * 100:+.1f} %)"
    )
    print(f"artefacto -> {DESTINO.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
