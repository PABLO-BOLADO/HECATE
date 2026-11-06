"""Construye un banco ciego desde una fuente neutral y lo sella con sha256 (R72).

# Que hace, y en que orden

1. Lee la fuente neutral (`examples/blind/temas-*.json`), escrita **antes** de construir.
2. Comprueba que **ninguna** tarea de la fuente coincide con una de `judge-tasks.json`. Si coincide,
   aborta: la ceguera exige que la fuente sea nueva, no un reordenamiento del banco viejo.
3. Empareja con una regla **puramente estructural** que no mira ninguna puntuacion.
4. Sella el array de tareas con `sha256` y escribe el fichero con la huella dentro.

# La regla de emparejamiento, y por que es ciega

Las tareas se agrupan por categoria en bloques contiguos. Con `k = 7` categorias y `n = 7` tareas
por categoria:

    saltos = (1, 2)          # un salto por mitad

    para mitad h en 0..1:
        para indice i en 0..k-1:
            categoria A = categorias[i]
            categoria B = categorias[(i + saltos[h]) mod k]
            para t en 0..n-1:
                paso 1 = tarea t de A
                paso 2 = tarea (t + h + i) mod n de B

Propiedades, todas comprobables sin medir nada:

- **Categorias distintas**: el salto (1 y 2) nunca es multiplo de 7, asi que ningun par enfrenta
  dos tareas de la misma categoria. Era el defecto del primer diseno, que usaba un desplazamiento
  sobre el fichero entero: cualquier desplazamiento deja algun indice dentro de su propio bloque.
- **Sin sesgo de categoria**: el ciclo recorre las 7 categorias una vez como primer paso y una vez
  como segundo, asi que ninguna se sobrerrepresenta.
- **Uso uniforme**: cada tarea de origen aparece el mismo numero de veces, que el script verifica.

No consulta puntuaciones, ni el perfil de expertos, ni que celula gana cada categoria. Es aritmetica
sobre indices, y por eso se puede auditar: cualquiera reconstruye el banco desde la fuente y
comprueba el hash.

# Que NO garantiza

Que las tareas resultantes sean «componibles». Eso lo decide el filtro de `celula_sola_puede`
**despues** de medir, con el mismo criterio que todas las rondas anteriores.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Final

RAIZ: Final[Path] = Path(__file__).resolve().parents[1]
EJEMPLOS: Final[Path] = RAIZ / "examples"
BANCO_VIEJO: Final[Path] = EJEMPLOS / "judge-tasks.json"

MITADES: Final[int] = 2
# Cada mitad es un ciclo sobre las 7 categorias. Cada categoria aparece exactamente una vez como
# primer paso y una vez como segundo, asi que ninguna se sobrerrepresenta y ninguna se repite
# dentro de un par. La mitad 1 usa saltos de 2 en vez de 1 para no repetir los mismos pares.
SALTOS: Final[tuple[int, ...]] = (1, 2)


def normalizar(texto: str) -> str:
    """Minusculas y espacios colapsados, para comparar prompts."""
    return " ".join(texto.lower().split())


def _ruta_legible(ruta: Path) -> str:
    """Ruta relativa a la raiz si esta dentro; absoluta si no (por ejemplo, en un temporal)."""
    try:
        return str(ruta.relative_to(RAIZ)).replace("\\", "/")
    except ValueError:
        return str(ruta)


def sello(tareas: list[dict]) -> str:
    """sha256 sobre el CONTENIDO de las tareas, no sobre el fichero.

    Se calcula asi para que un cambio de formato, de indentacion o de fin de linea no cambie la
    huella. La leccion del `.gitattributes` de este repositorio: el fin de linea no es contenido.
    """
    crudo = json.dumps(tareas, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return hashlib.sha256(crudo).hexdigest()


def cargar_fuente(ruta: Path) -> list[dict]:
    """Las tareas de la fuente, en el orden del fichero (que es la numeracion)."""
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    tareas = list(datos["tareas"])
    if not tareas:
        raise SystemExit("x la fuente no tiene tareas")
    return tareas


def comprobar_originalidad(fuente: list[dict]) -> int:
    """Aborta si alguna tarea de la fuente coincide con el banco viejo.

    Returns:
        Cuantos prompts se compararon.
    """
    crudo = BANCO_VIEJO.read_text(encoding="utf-8")
    viejas = {normalizar(str(t["prompt"])) for t in json.loads(crudo)["tareas"]}
    for tarea in fuente:
        if normalizar(str(tarea["prompt"])) in viejas:
            raise SystemExit(
                f"x la tarea {tarea['id']} coincide con una de judge-tasks.json: "
                "la fuente no es nueva y el banco no seria ciego"
            )
    return len(fuente)


def construir(fuente: list[dict]) -> list[dict]:
    """Empareja con la regla estructural declarada en el protocolo.

    Las categorias se agrupan en bloques contiguos del mismo tamano. La mitad `h` recorre las
    categorias con un ciclo de paso `SALTOS[h]`: la categoria `i` se empareja con la
    `(i + salto) mod k`. Como el salto nunca es multiplo de `k`, ningun par repite categoria, y como
    el ciclo es de longitud `k`, cada categoria sale una vez como primer paso y una como segundo.
    """
    por_categoria: dict[str, list[dict]] = {}
    for tarea in fuente:
        por_categoria.setdefault(str(tarea["categoria"]), []).append(tarea)
    categorias = sorted(por_categoria)
    k = len(categorias)
    tamano = {c: len(t) for c, t in por_categoria.items()}
    if len(set(tamano.values())) != 1:
        raise SystemExit(f"x las categorias no tienen el mismo tamano: {tamano}")
    n_por_categoria = next(iter(tamano.values()))

    tareas: list[dict] = []
    for mitad, salto in enumerate(SALTOS):
        if salto % k == 0:
            raise SystemExit(f"x el salto {salto} es multiplo de {k}: se repetiria la categoria")
        for indice in range(k):
            categoria_a = categorias[indice]
            categoria_b = categorias[(indice + salto) % k]
            for i in range(n_por_categoria):
                origen_a = por_categoria[categoria_a][i]
                origen_b = por_categoria[categoria_b][(i + mitad + indice) % n_por_categoria]
                tareas.append(
                    {
                        "id": f"CIEGO-{len(tareas) + 1:03d}",
                        "requires": [categoria_a, categoria_b],
                        "requires_roles": [
                            f"Specialist({categoria_a})",
                            f"Specialist({categoria_b})",
                        ],
                        "pasos": [
                            {
                                "dimension": categoria_a,
                                "tarea_de_origen": str(origen_a["id"]),
                                "enunciado": str(origen_a["prompt"]),
                                "referencia": str(origen_a["referencia"]),
                            },
                            {
                                "dimension": categoria_b,
                                "tarea_de_origen": str(origen_b["id"]),
                                "enunciado": str(origen_b["prompt"]),
                                "referencia": str(origen_b["referencia"]),
                            },
                        ],
                        "solucion_esperada": f"{origen_a['referencia']} {origen_b['referencia']}",
                        "celula_sola_puede": None,
                        "medido_con": "EmbeddingJudge · sentence-transformers/all-MiniLM-L6-v2",
                    }
                )
    return tareas


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fuente", type=Path, required=True)
    parser.add_argument("--salida", type=Path, required=True)
    parser.add_argument("--fecha", required=True, help="fecha del sello, YYYY-MM-DD")
    args = parser.parse_args()
    args.fuente = args.fuente.resolve()
    args.salida = args.salida.resolve()

    fuente = cargar_fuente(args.fuente)
    comprobar_originalidad(fuente)
    tareas = construir(fuente)

    usos = Counter(str(p["tarea_de_origen"]) for t in tareas for p in t["pasos"])
    if len(set(usos.values())) != 1:
        raise SystemExit(
            f"x los usos por tarea de origen no son iguales: {sorted(set(usos.values()))}"
        )

    huella = sello(tareas)
    registro = {
        "regla": "R72 · ADR 0102 · banco ciego sellado antes de medir",
        "fuente": _ruta_legible(args.fuente),
        "fecha_sello": args.fecha,
        "sha256": huella,
        "total_tareas": len(tareas),
        "tareas_de_origen": len(usos),
        "usos_por_origen": min(usos.values()),
        "categorias": sorted({c for t in tareas for c in t["requires"]}),
        "emparejamiento": (
            f"saltos={list(SALTOS)}; categoria B = categorias[(i+salto) mod 7]; "
            "paso2 usa la tarea (t + mitad + indice) mod 7 de la categoria B"
        ),
        "originalidad": f"{len(fuente)} prompts comparados con judge-tasks.json, 0 coincidencias",
        "nota": (
            "El sha256 se calcula sobre `tareas` con sort_keys, no sobre el fichero: el fin de "
            "linea no es contenido. `celula_sola_puede` queda a null hasta medir."
        ),
        "tareas": tareas,
    }
    args.salida.write_text(
        json.dumps(registro, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )

    print(f"fuente      {args.fuente.name} ({len(fuente)} tareas)")
    print(f"tareas      {len(tareas)}")
    print(
        f"origen      {registro['tareas_de_origen']} distintas, "
        f"{registro['usos_por_origen']} usos cada una"
    )
    print(f"sha256      {huella}")
    print(f"salida      {_ruta_legible(args.salida)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
