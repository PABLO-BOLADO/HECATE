"""Calcula el porcentaje de progreso real desde `examples/progress-inputs.json`.

# Por que existe este script

Porque el porcentaje se publicaba a mano en cada `volume-verdict-*.md` y se olvidaba. La regla 11
del prompt 63 pide recalcularlo con evidencia antes de cada release, y eso solo se sostiene si el
numero lo produce un programa y `verify.sh` comprueba que el documento dice lo mismo.

Regla 11 del ADR 0040: `regla_11_porcentaje_con_evidencia`. Si una metrica ha bajado, se publica
la bajada; no se pospone al release siguiente. La marca va en el docstring porque `#[doc(alias)]`
es un atributo de Rust y aqui no existe.

# Que comprueba, ademas de calcular

1. **Toda cifra tiene fuente.** Un item sin `fuente` es un numero inventado con formato de dato, y
   el script sale con codigo 1 en vez de calcular.
2. **El tipo esta declarado.** Cada item es `medido` (hay un comando que lo produce) o `juicio`
   (es una estimacion). El script publica que fraccion del peso descansa en juicios: un 40 % medido
   y un 40 % estimado son el mismo numero y no la misma afirmacion.
3. **Los pesos de fase suman 1.** Si no, el total no significa nada.

# Uso

    python scripts/compute-progress.py            # imprime el desglose y el total
    python scripts/compute-progress.py --quiet    # solo `PORCENTAJE: NN.NN`, para las puertas

Codigo de salida: 0 si calculo, 1 si las entradas no son validas.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
ENTRADAS = RAIZ / "examples" / "progress-inputs.json"
TIPOS = {"medido", "juicio"}


def cargar(ruta: Path) -> dict[str, object]:
    """Lee y valida el fichero de entradas.

    Args:
        ruta: Fichero JSON con las fases y las cifras.

    Returns:
        El contenido, ya validado.

    Raises:
        SystemExit: Si falta el fichero o no cumple el contrato.
    """
    if not ruta.is_file():
        sys.exit(f"x falta {ruta}: sin entradas no hay porcentaje que calcular")
    datos: dict[str, object] = json.loads(ruta.read_text(encoding="utf-8"))
    fases = datos.get("fases")
    if not isinstance(fases, list) or not fases:
        sys.exit("x progress-inputs.json no declara fases")

    suma_pesos = 0.0
    for fase in fases:
        nombre = fase.get("nombre", "?")
        peso = fase.get("peso")
        if not isinstance(peso, (int, float)) or peso <= 0:
            sys.exit(f"x la fase «{nombre}» no declara un peso positivo")
        suma_pesos += float(peso)
        items = fase.get("items")
        if not isinstance(items, list) or not items:
            sys.exit(f"x la fase «{nombre}» no tiene items")
        for item in items:
            if not str(item.get("fuente", "")).strip():
                sys.exit(
                    f"x «{item.get('nombre', '?')}» no declara fuente. Una cifra sin el "
                    "comando que la produce es un numero inventado con formato de dato."
                )
            if item.get("tipo") not in TIPOS:
                sys.exit(
                    f"x «{item.get('nombre', '?')}» declara tipo {item.get('tipo')!r}; tiene "
                    f"que ser uno de {sorted(TIPOS)}"
                )
            valor = item.get("valor")
            if not isinstance(valor, (int, float)) or not 0 <= float(valor) <= 100:
                sys.exit(f"x «{item.get('nombre', '?')}» declara valor fuera de [0, 100]")

    if abs(suma_pesos - 1.0) > 1e-9:
        sys.exit(f"x los pesos de fase suman {suma_pesos}, no 1: el total no significaria nada")
    return datos


def calcular(datos: dict[str, object]) -> tuple[float, list[tuple[str, float, float, float]]]:
    """Calcula el porcentaje ponderado.

    Args:
        datos: Contenido validado de `progress-inputs.json`.

    Returns:
        El total en tanto por ciento y, por fase, `(nombre, peso, valor_medio, contribucion)`.
    """
    total = 0.0
    desglose: list[tuple[str, float, float, float]] = []
    for fase in datos["fases"]:  # type: ignore[union-attr]
        valores = [float(item["valor"]) for item in fase["items"]]  # type: ignore[index]
        medio = sum(valores) / len(valores)
        peso = float(fase["peso"])  # type: ignore[index]
        contribucion = medio * peso
        total += contribucion
        desglose.append((str(fase["nombre"]), peso, medio, contribucion))  # type: ignore[index]
    return total, desglose


def fraccion_medida(datos: dict[str, object]) -> float:
    """Devuelve que fraccion del peso total descansa en items medidos.

    Args:
        datos: Contenido validado de `progress-inputs.json`.

    Returns:
        Fraccion en `[0, 1]`. Un valor bajo significa que el porcentaje es, en buena parte, opinion.
    """
    medido = 0.0
    for fase in datos["fases"]:  # type: ignore[union-attr]
        peso = float(fase["peso"])  # type: ignore[index]
        items = fase["items"]  # type: ignore[index]
        medidos = sum(1 for item in items if item["tipo"] == "medido")
        medido += peso * medidos / len(items)
    return medido


def main(argv: list[str] | None = None) -> int:
    """Punto de entrada.

    Args:
        argv: Argumentos de linea de comandos.

    Returns:
        0 si calculo, 1 si las entradas no son validas.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quiet", action="store_true", help="solo la linea PORCENTAJE")
    args = parser.parse_args(argv)

    datos = cargar(ENTRADAS)
    total, desglose = calcular(datos)
    medido = fraccion_medida(datos)

    if args.quiet:
        print(f"PORCENTAJE: {total:.2f}")
        return 0

    print(f"\n=== PROGRESO REAL · medido en {datos.get('medido_en')} ({datos.get('fecha')}) ===\n")
    print(f"{'fase':<24} {'peso':>6} {'medio':>7} {'aporta':>8}")
    for nombre, peso, medio, contribucion in desglose:
        print(f"{nombre:<24} {peso:>6.0%} {medio:>6.1f}% {contribucion:>7.2f}")
    print(f"{'':<24} {'':>6} {'':>7} {'-' * 8}")
    print(f"{'TOTAL':<24} {'':>6} {'':>7} {total:>7.2f}")

    print(f"\nPORCENTAJE: {total:.2f}")
    print(
        f"del peso total, {medido:.0%} descansa en items medidos y {1 - medido:.0%} en juicios "
        "declarados como tales"
    )

    cifras = datos.get("cifras") or []
    if cifras:
        print("\ncifras de referencia:")
        for cifra in cifras:  # type: ignore[union-attr]
            print(f"  {cifra['nombre']:<26} {cifra['valor']:<8} ({cifra['fuente']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
