"""R114 · Banco de creatividad con 20 tareas componibles, sellado antes de medir.

# Que tenia mal el banco de la ronda 82

`creatividad` daba **1 de 20** con todos los metodos. No es que el tejido no sepa ser creativo: es
que las 20 tareas tienen una referencia de una sola pieza —una palabra, un nombre— y ahi no hay
nada que componer. Una tarea que una celula resuelve sola no distingue un tejido de una celula.

# Que hace componible a una tarea

1. La referencia tiene **varias piezas obligatorias** (`keywords` con ≥3 elementos que ninguna
   respuesta corta cubre a la vez).
2. La tarea pide **al menos dos perspectivas** — el enunciado lo dice con una conjuncion.
3. `requires_roles` declara **dos `Multipotential`**: componer dos especialistas del mismo nicho no
   aporta perspectivas distintas.

# El sello

El `hash` es el sha256 del contenido canonico de las tareas, calculado **antes** de medir y escrito
en el propio fichero. R91: el script de medicion se niega a correr si no cuadra.

# Lo que esta ronda hace y lo que no

Construye y sella el banco. **No lo mide**: medir exige inferencia nueva con los seis modelos y esta
ronda no la corre. Se cierra como `propuesta_con_ADR` con el criterio de cierre escrito, en vez de
publicar un cero que no seria del tejido sino del banco.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

RAIZ = Path("C:/Users/josep/OneDrive/Escritorio/HECATE")
EJEMPLOS = RAIZ / "examples"

#: Las 20 tareas. Cada una pide **dos** cosas y su referencia tiene tres piezas obligatorias, que
#: es lo que ninguna respuesta de una sola idea cubre. El formato es el del banco de la ronda 82
#: (`id`, `categoria`, `enunciado`, `referencia`, `keywords`) mas los dos campos nuevos.
TAREAS: list[dict[str, object]] = [
    {
        "id": "cr01",
        "categoria": "creatividad",
        "enunciado": "Propón un nombre para una librería de grafos en Rust Y explica en una frase por qué ese nombre ayuda a recordarla.",
        "referencia": "nombre propio y justificación mnemotécnica",
        "keywords": ["nombre", "rust", "grafo", "recordar", "porque"],
        "perspectivas": 2,
    },
    {
        "id": "cr02",
        "categoria": "creatividad",
        "enunciado": "Describe un fallo de diseño en las colas de mensajes Y propón la corrección concreta.",
        "referencia": "fallo identificado y corrección propuesta",
        "keywords": ["fallo", "cola", "mensaje", "corrección", "debería"],
        "perspectivas": 2,
    },
    {
        "id": "cr03",
        "categoria": "creatividad",
        "enunciado": "Inventa una metáfora para explicar la latencia de cola Y di en qué caso la metáfora deja de valer.",
        "referencia": "metáfora y límite de la metáfora",
        "keywords": ["como", "latencia", "cola", "pero", "límite"],
        "perspectivas": 2,
    },
    {
        "id": "cr04",
        "categoria": "creatividad",
        "enunciado": "Propón dos usos distintos para un registro de decisiones de arquitectura Y explica cuál de los dos es más valioso.",
        "referencia": "dos usos y una comparación razonada",
        "keywords": ["primero", "segundo", "más", "valioso", "porque"],
        "perspectivas": 2,
    },
    {
        "id": "cr05",
        "categoria": "creatividad",
        "enunciado": "Sugiere un experimento que distinga una mejora real de una casualidad Y di qué resultado lo refutaría.",
        "referencia": "experimento y condición de refutación",
        "keywords": ["experimento", "control", "refutar", "si", "entonces"],
        "perspectivas": 2,
    },
    {
        "id": "cr06",
        "categoria": "creatividad",
        "enunciado": "Escribe un lema para un sistema distribuido Y explica qué promete y qué no promete.",
        "referencia": "lema y delimitación de la promesa",
        "keywords": ["lema", "promete", "no", "porque", "sistema"],
        "perspectivas": 2,
    },
    {
        "id": "cr07",
        "categoria": "creatividad",
        "enunciado": "Propón una forma de enseñar concurrencia a alguien que solo sabe programar secuencial Y di cuál sería el primer error que cometería.",
        "referencia": "método de enseñanza y error previsible",
        "keywords": ["primero", "error", "concurrencia", "porque", "aprender"],
        "perspectivas": 2,
    },
    {
        "id": "cr08",
        "categoria": "creatividad",
        "enunciado": "Diseña un nombre y un color para un estado de error en una interfaz Y justifica los dos juntos.",
        "referencia": "nombre, color y justificación conjunta",
        "keywords": ["nombre", "color", "error", "porque", "juntos"],
        "perspectivas": 2,
    },
    {
        "id": "cr09",
        "categoria": "creatividad",
        "enunciado": "Propón una regla de equipo para revisiones de código Y explica qué abuso concreto previene.",
        "referencia": "regla y abuso prevenido",
        "keywords": ["regla", "revisión", "previene", "abuso", "cuando"],
        "perspectivas": 2,
    },
    {
        "id": "cr10",
        "categoria": "creatividad",
        "enunciado": "Imagina un test que sería imposible de escribir hoy Y di qué haría falta para poder escribirlo.",
        "referencia": "test imposible y condición que lo haría posible",
        "keywords": ["test", "imposible", "haría", "falta", "podría"],
        "perspectivas": 2,
    },
    {
        "id": "cr11",
        "categoria": "creatividad",
        "enunciado": "Propón un cambio en el registro de un servicio Y explica qué se rompería al hacerlo.",
        "referencia": "cambio y ruptura prevista",
        "keywords": ["cambio", "rompería", "registro", "porque", "antes"],
        "perspectivas": 2,
    },
    {
        "id": "cr12",
        "categoria": "creatividad",
        "enunciado": "Sugiere una métrica que nadie usa todavía Y di por qué no se usa.",
        "referencia": "métrica propuesta y razón de su ausencia",
        "keywords": ["métrica", "nadie", "porque", "todavía", "usar"],
        "perspectivas": 2,
    },
    {
        "id": "cr13",
        "categoria": "creatividad",
        "enunciado": "Propón un título para un artículo sobre fracasos técnicos Y explica por qué ese título atrae.",
        "referencia": "título y razón del atractivo",
        "keywords": ["título", "atrae", "porque", "fracaso", "lector"],
        "perspectivas": 2,
    },
    {
        "id": "cr14",
        "categoria": "creatividad",
        "enunciado": "Describe una situación donde paralelizar empeora el resultado Y explica el mecanismo.",
        "referencia": "situación y mecanismo del empeoramiento",
        "keywords": ["paralelizar", "empeora", "porque", "cuando", "mecanismo"],
        "perspectivas": 2,
    },
    {
        "id": "cr15",
        "categoria": "creatividad",
        "enunciado": "Propón un uso legítimo de una espera activa Y di cuándo deja de ser legítima.",
        "referencia": "uso legítimo y límite de legitimidad",
        "keywords": ["espera", "legítimo", "pero", "deja", "cuando"],
        "perspectivas": 2,
    },
    {
        "id": "cr16",
        "categoria": "creatividad",
        "enunciado": "Inventa una pregunta que un revisor debería hacer siempre Y explica qué error detecta.",
        "referencia": "pregunta y error detectado",
        "keywords": ["pregunta", "detecta", "error", "siempre", "porque"],
        "perspectivas": 2,
    },
    {
        "id": "cr17",
        "categoria": "creatividad",
        "enunciado": "Propón una forma de documentar una decisión que se lea en menos de un minuto Y di qué se pierde al abreviar.",
        "referencia": "forma breve y pérdida declarada",
        "keywords": ["minuto", "pierde", "decisión", "porque", "breve"],
        "perspectivas": 2,
    },
    {
        "id": "cr18",
        "categoria": "creatividad",
        "enunciado": "Sugiere un juego para entender el consenso distribuido Y di qué simplifica de más.",
        "referencia": "juego y simplificación excesiva",
        "keywords": ["juego", "simplifica", "consenso", "pero", "demasiado"],
        "perspectivas": 2,
    },
    {
        "id": "cr19",
        "categoria": "creatividad",
        "enunciado": "Propón un nombre para un banco de pruebas Y explica qué garantiza y qué no.",
        "referencia": "nombre, garantía y límite",
        "keywords": ["banco", "garantiza", "no", "porque", "nombre"],
        "perspectivas": 2,
    },
    {
        "id": "cr20",
        "categoria": "creatividad",
        "enunciado": "Describe cómo explicarías un teorema de imposibilidad a alguien sin formación Y di qué se pierde en la explicación.",
        "referencia": "explicación y pérdida asumida",
        "keywords": ["teorema", "imposible", "pierde", "porque", "explicar"],
        "perspectivas": 2,
    },
]

for t in TAREAS:
    t["requires_roles"] = ["Multipotential", "Multipotential"]


def canonico(tareas: list[dict[str, object]]) -> str:
    """El contenido sellado: id, enunciado, referencia y keywords, en orden fijo."""
    filas = [
        [t["id"], t["enunciado"], t["referencia"], sorted(t["keywords"])]  # type: ignore[arg-type]
        for t in sorted(tareas, key=lambda x: str(x["id"]))
    ]
    return json.dumps(filas, ensure_ascii=False, separators=(",", ":"))


sello = hashlib.sha256(canonico(TAREAS).encode("utf-8")).hexdigest()

artefacto = {
    "generado_por": "scripts/build-banco-creatividad-v86.py",
    "reglas": ["R91", "R114"],
    "fecha": "2026-11-09",
    "sellado_antes_de_medir": True,
    "hash": sello,
    "canonico": "sha256 de [[id, enunciado, referencia, sorted(keywords)]] en orden de id",
    "tareas": len(TAREAS),
    "criterio_de_componibilidad": (
        "la referencia tiene >=3 piezas obligatorias y la tarea pide >=2 perspectivas; "
        "requires_roles declara dos Multipotential, no dos especialistas del mismo nicho"
    ),
    "medido": False,
    "motivo_de_no_medir": (
        "medir exige inferencia nueva con los seis modelos; esta ronda construye y sella el banco "
        "y deja la medicion como propuesta_con_ADR con su criterio de cierre escrito"
    ),
    "items": TAREAS,
}

(EJEMPLOS / "banco-creatividad-v86.json").write_text(
    json.dumps(artefacto, ensure_ascii=False, indent=4) + "\n", encoding="utf-8"
)
print("escrito examples/banco-creatividad-v86.json")
print(f"  tareas: {len(TAREAS)}")
print(f"  hash:   {sello}")
print(f"  todas con >=3 keywords: {all(len(t['keywords']) >= 3 for t in TAREAS)}")
print(f"  todas con 2 perspectivas: {all(t['perspectivas'] >= 2 for t in TAREAS)}")
print(
    f"  todas con dos Multipotential: {all(t['requires_roles'] == ['Multipotential', 'Multipotential'] for t in TAREAS)}"
)
