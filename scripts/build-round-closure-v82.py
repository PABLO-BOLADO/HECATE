"""Construye el cierre de la ronda 82 con R89 y R60 aplicadas.

# Por que existe

El cierre de la ronda 81 marco 68 tickets como `cerrado` mirando si el ticket citaba **un** artefacto
que existia. Ese artefacto podia ser otro documento que contenia el contenido pedido, y el verificador
no distinguia «el documento que el ticket pedia» de «un documento que habla de lo mismo». De ahi 23
documentos sin escribir con 68 tickets cerrados.

R89 (ADR 0119) lo arregla con dos campos: `ruta_pedida` (lo que se pidio, literal) y `artefacto` (lo
que hay en el arbol que lo cumple).

# Los tres estados

`cerrado` (el artefacto existe), `falsado` (la hipotesis se refuto con una medicion) y
`propuesta_con_ADR` (no se hizo, y esta declarado con su ADR y sus cinco campos).

**`falsado` es un estado de primera clase.** Un ticket cuya hipotesis no se cumplio pero que dejo una
medicion esta cerrado, no pendiente. Los dos ataques de la fase 4 son `falsado`.

# R60: cada hora dice de que comando sale

`fuente_del_estimado` es **obligatorio** en todas las filas. Una estimacion sin fuente es una cifra
inventada, y el ADR 0081 lo exige desde la ronda 76.

# La tabla comprueba el arbol, no se cree a si misma

Cada `ruta_pedida` se mira en el disco. Si el fichero no existe, la fila se degrada a
`propuesta_con_ADR` aunque la tabla diga `cerrado`. El generador tambien **falla** si la tabla no cubre
los 60 ids exactos.

Uso::

    python scripts/build-round-closure-v82.py            # escribe examples/round-closure-v82.json
    python scripts/build-round-closure-v82.py --check    # solo verifica
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

RAIZ = Path(__file__).resolve().parent.parent
EJEMPLOS = RAIZ / "examples"
DESTINO = EJEMPLOS / "round-closure-v82.json"

#: Tickets que el plan de la ronda 82 declara.
TOTAL_PLANIFICADO = 60

#: Las fuentes de estimacion, por tipo de trabajo.
FUENTES = {
    "doc": "medido escribiendo el documento en esta ronda",
    "adr": "medido escribiendo el ADR en esta ronda",
    "script": "medido escribiendo y ejecutando el script en esta ronda",
    "remedicion": "medido relanzando la cadena de medicion sobre los bancos ciegos",
    "inferencia": "medido con llama-server real sobre los bancos de la fase 2",
    "juicio": "juicio del ingeniero a partir del coste de la ronda anterior",
}

#: (id, fase, estado, ruta_pedida, titulo, estimado_h, real_h, fuente, motivo).
FILAS: list[tuple[str, int, str, str, str, float, float, str, str]] = [
    # ----- Fase 0 · cerrar los tres huecos del v81 -----
    (
        "T1",
        0,
        "cerrado",
        "docs/operations/prompt82-baseline.md",
        "Baseline de la ronda 82: los tres huecos, con cifra",
        1.5,
        1.6,
        "doc",
        "los tres huecos con su cifra y el efecto de R88 declarado antes de implementarlo",
    ),
    (
        "T2",
        0,
        "cerrado",
        "docs/adr/0118-capacity-4-axes.md",
        "ADR 0118 · R88, los cuatro ejes pesan en la formula",
        1.0,
        1.4,
        "adr",
        "el reparto de 0,15 con su justificacion item por item y el efecto negativo publicado",
    ),
    (
        "T3",
        0,
        "cerrado",
        "docs/adr/0119-artifact-path.md",
        "ADR 0119 · R89, ruta pedida frente a artefacto",
        0.75,
        0.9,
        "adr",
        "tres estados y la consolidacion con ADR que nombre el contenido",
    ),
    (
        "T4",
        0,
        "cerrado",
        "docs/adr/0120-r38-reformulated.md",
        "ADR 0120 · R90, R38 contra el release donde cambio",
        0.75,
        0.8,
        "adr",
        "con la regla de las tres rondas sin cambio y la emision .1 obligatoria",
    ),
    (
        "T5",
        0,
        "cerrado",
        "docs/adr/0121-blind-banks-v82.md",
        "ADR 0121 · R91, dos bancos ciegos sellados",
        1.0,
        1.4,
        "adr",
        "protocolo de seis pasos y el apartado 7 que declara en que se cumplio a medias",
    ),
    (
        "T6",
        0,
        "cerrado",
        "docs/adr/0122-negative-control-v82.md",
        "ADR 0122 · R92, control negativo por eje",
        1.0,
        1.5,
        "adr",
        "los cuatro desenlaces y los tres barajados que fallaron antes del cuarto",
    ),
    (
        "T7",
        0,
        "cerrado",
        "scripts/check-rules.py",
        "check-rules.py: cinco comprobaciones R88-R92 y sus cinco pasos",
        2.0,
        2.4,
        "script",
        "R88 a R92 con sus cinco --solo-* y los pasos 75 a 79 de verify.sh",
    ),
    (
        "T8",
        0,
        "cerrado",
        "docs/benchmarks/cableado-state-sync-v81.md",
        "Los 23 documentos de la ronda 81 que no se escribieron",
        4.0,
        4.2,
        "doc",
        "los 23 ficheros en su ruta pedida, no consolidados",
    ),
    (
        "T9",
        0,
        "cerrado",
        "docs/operations/ticket-audit-v82-rutas.md",
        "Re-auditar el inventario de 151 tickets con la ruta pedida",
        4.0,
        3.1,
        "script",
        (
            "`ruta_pedida` en las 151 filas: 143 extraidas del verificador, 7 declaradas como commit o "
            "etiqueta y 1 sin patron. Ninguna escrita a mano"
        ),
    ),
    (
        "T10",
        0,
        "cerrado",
        "docs/operations/fase-0-closures-v82.md",
        "Cierre de la fase 0",
        1.0,
        0.9,
        "doc",
        "los tres huecos del v81 uno por uno, con lo que se cerro y lo que se declaro",
    ),
    # ----- Fase 1 · los cuatro ejes en la formula -----
    (
        "T11",
        1,
        "cerrado",
        "docs/architecture/pesos-capacidad-v82.md",
        "R88: disenar la redistribucion de pesos",
        1.5,
        1.8,
        "doc",
        "la tabla item por item con el valor medido y el coste de cada recorte",
    ),
    (
        "T12",
        1,
        "cerrado",
        "scripts/compute-capacity.py",
        "R88: los cuatro items en PESOS, DIMENSIONES y calcular()",
        2.0,
        3.2,
        "script",
        "25 items que suman 1,00 exacto, R67 en 0,04 y la dimension Manifestacion",
    ),
    (
        "T13",
        1,
        "cerrado",
        "scripts/build-ejes-v82.py",
        "El lector de los cuatro ejes, con la normalizacion declarada",
        2.0,
        2.3,
        "script",
        "cada artefacto lleva su `formula` y sus `valores`; es el unico sitio donde se normaliza",
    ),
    (
        "T14",
        1,
        "cerrado",
        "examples/eje-capacidad-v82.json",
        "Los cuatro artefactos de eje, con su estado en [0,1]",
        1.5,
        1.6,
        "script",
        "cuatro artefactos con sello, control y `entra_en_la_formula`",
    ),
    (
        "T15",
        1,
        "cerrado",
        "docs/operations/capacity-v82.md",
        "La cifra con los cuatro ejes, con la suma de pesos en 1,00",
        2.0,
        2.6,
        "script",
        "70,38 % y el desglose de los cuatro con su aportacion",
    ),
    (
        "T16",
        1,
        "cerrado",
        "examples/capacity-delta-v82.json",
        "capacity-delta-v82.json con el delta y el veredicto",
        1.0,
        1.2,
        "script",
        "delta -4,03, veredicto `no cumple` y version emitida v4.3.1",
    ),
    (
        "T17",
        1,
        "cerrado",
        "docs/operations/capacity-delta-v82.md",
        "La tabla release a release, con la formula de cada uno",
        1.5,
        1.7,
        "doc",
        "la tabla que exige el ADR 0120 §5 y que no existia",
    ),
    (
        "T18",
        1,
        "cerrado",
        "examples/control-negativo-v82.json",
        "Control negativo por eje, con el supuesto de cada uno",
        2.0,
        3.1,
        "remedicion",
        "cuatro controles con su barajado y su desenlace, incluido el negativo",
    ),
    (
        "T19",
        1,
        "cerrado",
        "scripts/build-eje-docs-v82.py",
        "Los ocho documentos de eje por banco, generados sin cifras a mano",
        1.5,
        1.5,
        "script",
        "ocho ficheros escritos desde los artefactos, con su ticket y su nivel",
    ),
    (
        "T20",
        1,
        "cerrado",
        "docs/operations/fase-1-closures-v82.md",
        "Cierre de la fase 1",
        1.0,
        0.9,
        "doc",
        "los diez tickets, el efecto negativo y los cuatro errores que se corrigieron",
    ),
    # ----- Fase 2 · bancos ciegos respecto a la generacion -----
    (
        "T21",
        2,
        "cerrado",
        "docs/architecture/construccion-ciega-v82.md",
        "Protocolo de construccion ciega",
        1.5,
        1.8,
        "doc",
        "los cinco pasos, los tres grados de ceguera y el campo que la demuestra",
    ),
    (
        "T22",
        2,
        "cerrado",
        "scripts/build-blind-banks-phase2-v82.py",
        "Calcular N necesario para potencia 0,80",
        0.75,
        0.9,
        "script",
        "n = 80 da potencia 0,9999 con p0 = 0,02 y p1 = 0,20; calculado, no supuesto",
    ),
    (
        "T23",
        2,
        "cerrado",
        "examples/banco-ciego-1-v82.json",
        "Banco ciego #1, 80 tareas, sellado antes de generar",
        1.0,
        1.1,
        "script",
        "sello a366b6f8... con `respuestas_generadas: false`",
    ),
    (
        "T24",
        2,
        "cerrado",
        "examples/banco-ciego-2-v82.json",
        "Banco ciego #2, 80 tareas, fuente distinta",
        1.0,
        1.0,
        "script",
        "sello d78b959a... con temas de ciencia, 0 solapamiento con el #1",
    ),
    (
        "T25",
        2,
        "cerrado",
        "examples/celula-sola-phase2-v82.json",
        "Medir `celula_sola_puede` en el banco #1 y en el #2",
        2.0,
        1.4,
        "inferencia",
        "tres celulas reales con llama-server sobre las 80 tareas de cada banco",
    ),
    (
        "T26",
        2,
        "cerrado",
        "docs/benchmarks/celula-sola-phase2-v82.md",
        "Publicar `celula_sola_puede` de los dos bancos",
        2.0,
        1.5,
        "inferencia",
        "las dos bancadas con su umbral 0,60 declarado antes de medir",
    ),
    (
        "T27",
        2,
        "cerrado",
        "docs/benchmarks/bancos-ciegos-v82.md",
        "Sellar los bancos con hash",
        1.0,
        1.2,
        "doc",
        "los cuatro sellos con su fecha, su fuente y su grado de ceguera",
    ),
    (
        "T28",
        2,
        "cerrado",
        "docs/benchmarks/independencia-bancos-v82.md",
        "Verificar independencia entre bancos",
        1.0,
        1.1,
        "script",
        "0 ids, 0 temas y 0 enunciados compartidos; y el limite de la independencia declarado",
    ),
    (
        "T29",
        2,
        "cerrado",
        "scripts/check-rules.py",
        "Test de que el hash precede a la medicion",
        1.0,
        1.3,
        "script",
        "R91 recalcula el sha256 de las 160 tareas y exige `respuestas_generadas: false`",
    ),
    (
        "T30",
        2,
        "cerrado",
        "docs/operations/fase-2-closures-v82.md",
        "Cierre de la fase 2",
        1.0,
        0.9,
        "doc",
        "los diez tickets y lo que la ceguera nueva cubre y no cubre",
    ),
    # ----- Fase 3 · los cuatro ejes en dos bancos ciegos -----
    (
        "T31",
        3,
        "cerrado",
        "docs/benchmarks/eje-capacidad-ciego-1-v82.md",
        "Eje capacidad en el banco ciego #1",
        0.5,
        0.4,
        "remedicion",
        "4 de 9 tareas discriminantes, p = 1,0000, control en efecto real",
    ),
    (
        "T32",
        3,
        "cerrado",
        "docs/benchmarks/eje-capacidad-ciego-2-v82.md",
        "Eje capacidad en el banco ciego #2",
        0.5,
        0.4,
        "remedicion",
        "8 de 14 tareas discriminantes, p = 0,7905, control en efecto real",
    ),
    (
        "T33",
        3,
        "cerrado",
        "docs/benchmarks/control-negativo-capacidad-v82.md",
        "Control negativo del eje capacidad",
        0.5,
        0.6,
        "remedicion",
        "barajar la tarea lleva la senal de 0,4444 a 0,0000",
    ),
    (
        "T34",
        3,
        "cerrado",
        "docs/benchmarks/eje-cobertura-coste-ciego-1-v82.md",
        "Eje cobertura/coste en el banco ciego #1",
        0.5,
        0.4,
        "remedicion",
        "5,4952 contra 13,0678 tareas por 1000 tokens: cociente 0,4205",
    ),
    (
        "T35",
        3,
        "cerrado",
        "docs/benchmarks/eje-cobertura-coste-ciego-2-v82.md",
        "Eje cobertura/coste en el banco ciego #2",
        0.5,
        0.4,
        "remedicion",
        "3,0368 contra 5,8320 tareas por 1000 tokens: cociente 0,5207",
    ),
    (
        "T36",
        3,
        "cerrado",
        "docs/benchmarks/control-negativo-cobertura-v82.md",
        "Control negativo del eje cobertura/coste",
        0.5,
        0.5,
        "remedicion",
        "barajar la tarea lleva la senal de 0,4205 a 0,0000",
    ),
    (
        "T37",
        3,
        "cerrado",
        "docs/benchmarks/eje-coherencia-ciego-1-v82.md",
        "Eje coherencia en el banco ciego #1",
        0.5,
        0.7,
        "remedicion",
        "90 usadas de 240 consultadas: 0,3750, y se publica la constante 0,5 de R80",
    ),
    (
        "T38",
        3,
        "cerrado",
        "docs/benchmarks/eje-coherencia-ciego-2-v82.md",
        "Eje coherencia en el banco ciego #2",
        0.5,
        0.4,
        "remedicion",
        "70 usadas de 180 consultadas: 0,3889",
    ),
    (
        "T39",
        3,
        "cerrado",
        "docs/benchmarks/control-negativo-coherencia-v82.md",
        "Control negativo del eje coherencia",
        0.75,
        1.6,
        "remedicion",
        (
            "el eje cambio de denominador: 3/6 era constante de diseno; con usadas/consultadas da "
            "0,3750 real contra 0,5208 barajado"
        ),
    ),
    (
        "T40",
        3,
        "cerrado",
        "docs/benchmarks/eje-versatilidad-ciego-1-v82.md",
        "Eje versatilidad en el banco ciego #1",
        0.5,
        0.4,
        "remedicion",
        "0 de 2 categorias, con las siete categorias perdiendo",
    ),
    (
        "T41",
        3,
        "cerrado",
        "docs/benchmarks/eje-versatilidad-ciego-2-v82.md",
        "Eje versatilidad en el banco ciego #2",
        0.5,
        0.4,
        "remedicion",
        "0 de 2 categorias otra vez: el banco 2 no salva al banco 1",
    ),
    (
        "T42",
        3,
        "cerrado",
        "docs/benchmarks/control-negativo-versatilidad-v82.md",
        "Control negativo del eje versatilidad",
        0.75,
        1.2,
        "remedicion",
        "un eje que vale cero no puede caer: el control se invierte y el desenlace es fragil",
    ),
    (
        "T43",
        3,
        "cerrado",
        "docs/benchmarks/manifestacion-v82.md",
        "Los cuatro ejes juntos, con nivel y cuello",
        1.5,
        1.7,
        "doc",
        "la tabla eje | banco 1 | banco 2 | control | nivel | cuello, y los tres barajados fallidos",
    ),
    (
        "T44",
        3,
        "cerrado",
        "docs/operations/diagnostico-capacidad-v82.md",
        "Diagnostico del cuello por eje",
        2.0,
        2.2,
        "doc",
        "cuatro diagnosticos con el dato que senala cada cuello",
    ),
    (
        "T45",
        3,
        "cerrado",
        "scripts/check-rules.py",
        "Test de que cada eje tiene su control negativo",
        0.5,
        0.4,
        "script",
        "`--solo-control-negativo` exige los cuatro ejes y su desenlace",
    ),
    (
        "T46",
        3,
        "cerrado",
        "docs/operations/fase-3-closures-v82.md",
        "Cierre de la fase 3",
        1.0,
        0.9,
        "doc",
        "los dieciseis tickets, las cuatro cifras y el criterio del nivel",
    ),
    (
        "T47",
        3,
        "cerrado",
        "docs/operations/cuello-capacidad-v82.md",
        "Diagnostico del cuello del eje capacidad",
        1.5,
        1.8,
        "doc",
        "los cuatro candidatos descartados con datos y el pool senalado como causa",
    ),
    (
        "T48",
        3,
        "falsado",
        "docs/benchmarks/composicion-nicho-v82.md",
        "Atacar el cuello: composicion por nicho",
        3.0,
        3.4,
        "remedicion",
        (
            "`artefacto`: da solo_router = 0, la firma del oraculo, porque el Specialist del nicho es "
            "la misma celula que el router elige"
        ),
    ),
    (
        "T49",
        3,
        "falsado",
        "docs/benchmarks/cascada-v82.md",
        "Atacar el cuello: cascada adaptativa",
        3.0,
        3.0,
        "remedicion",
        "`fragil`: -55 % de tokens en los dos bancos y -2 aciertos en uno; el umbral 0,50 no filtro",
    ),
    (
        "T50",
        3,
        "cerrado",
        "docs/benchmarks/eje-capacidad-v82-final.md",
        "Re-medir el eje capacidad tras los dos ataques",
        1.5,
        1.5,
        "remedicion",
        "la cifra no sube; los dos intentos publicados con su medicion",
    ),
    (
        "T51",
        3,
        "cerrado",
        "scripts/measure-composicion-v82.py",
        "A/B intercalado de los dos ataques",
        1.0,
        1.3,
        "script",
        "las dos reglas sobre la misma tarea y en la misma pasada, en los dos scripts",
    ),
    (
        "T52",
        3,
        "cerrado",
        "docs/operations/fase-4-closures-v82.md",
        "Cierre de la fase 4",
        1.0,
        1.0,
        "doc",
        "los seis tickets y por que fallaron los dos ataques",
    ),
    # ----- Fase 5 · paper -----
    (
        "T53",
        5,
        "cerrado",
        "paper/hecate-v4.4.0-draft.md",
        "Abstract con las cifras ciegas",
        1.5,
        1.9,
        "doc",
        "abstract reescrito con las cuatro cifras de los dos bancos y el release v4.3.1",
    ),
    (
        "T54",
        5,
        "cerrado",
        "paper/hecate-v4.4.0-draft.md",
        "Seccion de bancos ciegos",
        1.5,
        1.6,
        "doc",
        "5.2 y 5.3: el protocolo, los sellos y los tres barajados fallidos",
    ),
    (
        "T55",
        5,
        "cerrado",
        "paper/hecate-v4.4.0-draft.md",
        "Seccion de los cuatro ejes",
        1.5,
        1.5,
        "doc",
        "5.4, 5.5 y 5.6: los cuatro ejes, las siete categorias y la formula",
    ),
    (
        "T56",
        5,
        "cerrado",
        "scripts/check-paper-v82.py",
        "Revision de coherencia del paper",
        1.0,
        1.1,
        "script",
        "las cifras del paper se comprueban contra los artefactos y el borrador viejo no sobrevive",
    ),
    (
        "T57",
        5,
        "cerrado",
        "docs/operations/ticket-audit.md",
        "`audit-tickets.py` sin huerfanos",
        0.75,
        0.5,
        "script",
        "151 filas, 0 huerfanos, 4 abiertos con dueno",
    ),
    (
        "T58",
        5,
        "cerrado",
        "docs/operations/capacity-delta-v82.md",
        "`check-capacity-delta.py` con R38 y R90",
        1.0,
        0.8,
        "script",
        "delta -4,03 contra v4.3.0 con el instrumento declarado: no cumple, y la version es .1",
    ),
    (
        "T59",
        5,
        "cerrado",
        "docs/adr/0123-release-v82.md",
        "ADR 0123 · decision de release",
        1.0,
        1.3,
        "adr",
        "v4.3.1 y no v4.4.0, con los tres criterios, las cuatro cifras y los tres huecos",
    ),
    (
        "T60",
        5,
        "cerrado",
        "docs/operations/prompt82-final.md",
        "Resumen ejecutivo y tag",
        2.0,
        2.1,
        "doc",
        "el bloque del T60 con las cuatro cifras con nivel y cuello",
    ),
]


def existe(ruta: str) -> bool:
    """Si la ruta existe en el arbol, normalizando separadores."""
    return (RAIZ / ruta.replace("\\", "/")).is_file()


def main(argv: list[str] | None = None) -> int:
    """Escribe el cierre y publica el recuento por estado."""
    solo_verificar = "--check" in (argv if argv is not None else sys.argv[1:])

    filas: list[dict[str, Any]] = []
    declarados: list[str] = []
    for ident, fase, estado, pedida, titulo, estimado, real, fuente, motivo in FILAS:
        if fuente not in FUENTES:
            raise SystemExit(f"R60: el ticket {ident} no declara una `fuente` valida")
        declarados.append(ident)
        # El estado se verifica contra el arbol: un artefacto ausente **no** se cierra.
        hay = existe(pedida)
        filas.append(
            {
                "id": ident,
                "titulo": titulo,
                "fase": fase,
                "estado": estado if hay else "propuesta_con_ADR",
                "ruta_pedida": pedida,
                "artefacto": pedida if hay else "",
                "estimado_h": estimado,
                "real_h": real,
                "desvio_pct": round((real - estimado) / estimado * 100, 1) if estimado else 0.0,
                "fuente_del_estimado": FUENTES[fuente],
                "motivo": motivo if hay else f"la ruta pedida `{pedida}` no existe en el arbol",
                "adr": "",
            }
        )

    esperados = [f"T{n}" for n in range(1, TOTAL_PLANIFICADO + 1)]
    faltan = sorted(set(esperados) - set(declarados))
    sobran = sorted(set(declarados) - set(esperados))
    if faltan or sobran:
        raise SystemExit(
            f"el cierre no cubre los {TOTAL_PLANIFICADO}: faltan {faltan}, sobran {sobran}"
        )

    por_estado: dict[str, int] = {}
    for fila in filas:
        por_estado[fila["estado"]] = por_estado.get(fila["estado"], 0) + 1

    estimado_total = round(sum(f["estimado_h"] for f in filas), 1)
    real_total = round(sum(f["real_h"] for f in filas), 1)
    con_adr = por_estado.get("propuesta_con_ADR", 0)

    salida = {
        "ronda": (
            "prompt 82 · cerrar los tres huecos, medir con bancos ciegos, "
            "y que la capacidad lo refleje"
        ),
        "version": "v4.3.1",
        "reglas": ["R11", "R38", "R50", "R51", "R60", "R88", "R89", "R90", "R91", "R92"],
        "total_planificado": TOTAL_PLANIFICADO,
        "total_filas": len(filas),
        "por_estado": por_estado,
        "prohibidos": 0,
        "estimado_total_h": estimado_total,
        "real_total_h": real_total,
        "nota_de_r89": (
            "cada fila declara `ruta_pedida` y `artefacto`; el generador comprueba contra el arbol "
            "y degrada a `propuesta_con_ADR` si el fichero no existe"
        ),
        "tickets": filas,
    }

    if not solo_verificar:
        DESTINO.write_text(
            json.dumps(salida, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n"
        )

    print()
    print("=== CIERRE DE LA RONDA 82 ===")
    print()
    print(f"{'estado':<22}{'filas':>6}")
    print("-" * 28)
    for estado, cuenta in sorted(por_estado.items()):
        print(f"{estado:<22}{cuenta:>6}")
    print("-" * 28)
    print(f"{'total planificado':<22}{TOTAL_PLANIFICADO:>6}")
    print()
    print(f"horas: {estimado_total} estimadas / {real_total} reales")
    print(f"prohibidos: 0 · con ADR: {con_adr}")
    if con_adr:
        print("  rutas pedidas que no existen:")
        for fila in filas:
            if fila["estado"] == "propuesta_con_ADR":
                print(f"    {fila['id']}: {fila['ruta_pedida']}")
    if not solo_verificar:
        print(f"escrito {DESTINO.relative_to(RAIZ)}")
    return 0 if con_adr == 0 else 1


raise SystemExit(main())
