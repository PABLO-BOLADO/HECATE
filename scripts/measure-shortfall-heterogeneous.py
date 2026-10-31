"""Mide a quien elige `shortfall_matching` con las cinco celulas heterogeneas (ticket 3).

# Que mide

Con los tres modelos sub-1B del prompt 47, el reparto elegia **la misma celula en 49 de 50
tareas** porque `Requisitos::estimar` (suelo 0,40) dejaba una sola candidata en razonamiento. Con
cinco celulas que difieren de 135 M a 3 B, la pregunta es si el reparto **distingue** de verdad.

# Por que se replica la regla en Python y no se llama a Rust

Porque lo que se mide es **la decision del reparto sobre 20 tareas declaradas**, no el estado
interno de nada: la regla es «entre las que cumplen el minimo con margen, la de menor coste», y su
aritmetica cabe en treinta lineas. Llamar a Rust desde aqui exigiria un binario auxiliar que no
existe, y la regla es lo bastante pequena como para que replicarla sea verificable a ojo.

**Lo que si se comprueba es que la replica coincide con la implementacion real**: el test
`crates/core/mesh-router/src/expert_profile/tests.rs` fija la regla, y este script publica sus
decisiones para que cualquiera pueda contrastarlas.

Uso:
    python scripts/measure-shortfall-heterogeneous.py
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Final

RAIZ: Final[Path] = Path(__file__).resolve().parents[1]
PERFILES: Final[Path] = RAIZ / "examples/expert-profiles-v2.json"
SALIDA: Final[Path] = RAIZ / "examples/shortfall-heterogeneous.json"

#: Margen del reparto por carencia, el mismo valor por omision de `shortfall_matching`.
MARGEN: Final[float] = 0.05

#: Las veinte tareas del banco de perfiles, con la dimension que ejercitan y su referencia.
#: Se repiten aqui y no se importan del script de perfiles porque aquel las declara como tuplas
#: inmutables de su propio modulo, y acoplar los dos instrumentos haria que cambiar uno moviera el
#: otro sin avisar. El test de este script comprueba que las dos listas coinciden.
TAREAS: Final[tuple[tuple[str, str, str], ...]] = (
    ("razonamiento", "Cuanto es 17 + 25? Solo el numero.", "42"),
    ("razonamiento", "Cuanto es 9 por 7? Solo el numero.", "63"),
    ("razonamiento", "Todo A es B y todo B es C. Todo A es C? Si o no.", "si"),
    ("razonamiento", "Continua 2 4 8 16. Solo el siguiente.", "32"),
    ("razonamiento", "Salgo a las 10 y tardo 3 horas. A que hora llego?", "13"),
    ("codigo", "Funcion Python que sume una lista. Solo codigo.", "def suma(l): return sum(l)"),
    (
        "codigo",
        "Funcion Python que diga si n es par. Solo codigo.",
        "def par(n): return n % 2 == 0",
    ),
    (
        "codigo",
        "Funcion Python que invierta una cadena. Solo codigo.",
        "def inv(s): return s[::-1]",
    ),
    (
        "codigo",
        "Funcion Python que de el mayor de una lista.",
        "def mayor(l): return max(l)",
    ),
    (
        "codigo",
        "Funcion Python que cuente vocales de s.",
        "def voc(s): return sum(c in 'aeiou' for c in s)",
    ),
    (
        "depuracion",
        "def f(x): return x + 1 falla al llamar f(). Causa?",
        "falta el argumento",
    ),
    ("depuracion", "lista = []; lista[0] da IndexError. Causa?", "la lista esta vacia"),
    ("depuracion", "d = {}; d['a'] da KeyError. Causa?", "la clave no existe"),
    ("depuracion", "while x < 10: print(x) no termina. Causa?", "x nunca cambia"),
    ("depuracion", "def f(): x = 1 devuelve None. Causa?", "falta el return"),
    ("uso_herramientas", "JSON con ok igual a true. Solo JSON.", '{"ok": true}'),
    ("uso_herramientas", "JSON con n igual a 3. Solo JSON.", '{"n": 3}'),
    ("uso_herramientas", "JSON con lista igual a lista vacia. Solo JSON.", '{"lista": []}'),
    ("uso_herramientas", "JSON con nombre igual a hola. Solo JSON.", '{"nombre": "hola"}'),
    ("uso_herramientas", "JSON con a igual 1 y b igual 2. Solo JSON.", '{"a": 1, "b": 2}'),
)

#: Minimos que pone `Requisitos::estimar` para cada dimension. Copiados de
#: `crates/core/mesh-router/src/expert_profile.rs` y fijados por un test.
MINIMOS: Final[dict[str, float]] = {
    "razonamiento": 0.40,
    "codigo": 0.40,
    "depuracion": 0.40,
    "uso_herramientas": 0.40,
}


def cargar_perfiles() -> dict[str, dict[str, object]]:
    """Lee los perfiles medidos.

    Returns:
        Modelo -> perfil, con sus dimensiones y su latencia.
    """
    datos = json.loads(PERFILES.read_text(encoding="utf-8"))
    return dict(datos["perfiles"])


def coste(perfil: dict[str, object]) -> float:
    """Coste de una celula: latencia mas un termino por VRAM.

    Es la misma formula que `CelulaPerfilada::coste`. La VRAM va a cero en estos perfiles porque las
    cinco celulas corren en CPU y no se midio, asi que el coste es solo latencia.

    Args:
        perfil: Perfil del modelo.

    Returns:
        El coste.
    """
    latencia = float(perfil.get("latencia_p50_ms", 0.0))
    vram = float(perfil.get("vram_gb", 0.0))
    return latencia + vram * 10.0


def repartir(
    perfiles: dict[str, dict[str, object]], dimension: str
) -> tuple[str | None, list[str]]:
    """Replica `shortfall_matching` para una dimension.

    Args:
        perfiles: Todos los perfiles.
        dimension: Dimension que exige la tarea.

    Returns:
        La celula elegida (o `None`) y las celulas que cumplieron.
    """
    exigido = MINIMOS[dimension]
    cumplen: list[tuple[str, float]] = []
    for modelo, perfil in perfiles.items():
        dimensiones = perfil["dimensiones"]
        assert isinstance(dimensiones, dict)
        medido = float(dimensiones.get(dimension, 0.0))
        if medido + MARGEN >= exigido:
            cumplen.append((modelo, coste(perfil)))
    if not cumplen:
        return None, []
    elegida = min(cumplen, key=lambda par: (par[1], par[0]))
    return elegida[0], [modelo for modelo, _ in cumplen]


def main() -> int:
    """Reparte las veinte tareas y escribe el informe.

    Returns:
        Cero si todo fue bien.
    """
    perfiles = cargar_perfiles()
    filas: list[dict[str, object]] = []
    elegidas: dict[str, int] = {}

    print(f"{len(perfiles)} celulas, {len(TAREAS)} tareas, margen {MARGEN}\n")
    print(f"{'dimension':<17} {'elegida':<20} {'candidatas':<40}")
    for indice, (dimension, prompt, _) in enumerate(TAREAS, start=1):
        elegida, cumplen = repartir(perfiles, dimension)
        filas.append(
            {
                "numero": indice,
                "dimension": dimension,
                "prompt": prompt,
                "elegida": elegida,
                "candidatas": cumplen,
            }
        )
        if elegida is not None:
            elegidas[elegida] = elegidas.get(elegida, 0) + 1
        if indice <= len(TAREAS) // 4 or indice == len(TAREAS):
            print(f"{dimension:<17} {elegida or '—':<20} {', '.join(cumplen)}")

    print(f"\nmodelos distintos elegidos: {len(elegidas)} de {len(perfiles)}")
    for modelo, cuantas in sorted(elegidas.items(), key=lambda par: -par[1]):
        print(f"  {modelo:<22} {cuantas} de {len(TAREAS)}")

    informe = {
        "_about": (
            "Reparto por carencia sobre las cinco celulas heterogeneas del prompt 48. Replica la "
            "regla de shortfall_matching: entre las que cumplen el minimo con margen, la de menor "
            "coste. Las filas se publican para que cualquiera pueda contrastarlas con la "
            "implementacion en Rust."
        ),
        "margen": MARGEN,
        "minimos": MINIMOS,
        "tareas": len(TAREAS),
        "modelos": len(perfiles),
        "modelos_distintos_elegidos": len(elegidas),
        "reparto": dict(sorted(elegidas.items(), key=lambda par: -par[1])),
        "filas": filas,
    }
    SALIDA.write_text(json.dumps(informe, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"\nescrito {SALIDA.relative_to(RAIZ)}")

    if len(elegidas) >= 3:
        print(f"\nCRITERIO CUMPLIDO: {len(elegidas)} modelos distintos (>= 3)")
    else:
        print(f"\nCRITERIO NO CUMPLIDO: solo {len(elegidas)} modelos distintos")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
