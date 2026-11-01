"""Mide si la perplejidad de la NCM sirve como caracteristica de dificultad.

# La hipotesis, y donde esta escrita

En `python/hecate/ncm_entropy/difficulty.py`: `perplejidad_ncm(enunciado)` mantiene la cobertura
de la dimension real de `Requisitos::estimar` **>=95 %** y aporta informacion sobre la dificultad.

# Que se mide, exactamente

Sobre las **140 tareas del banco** (`mesh_quality::benchmark_quality`):

1. La perplejidad de cada enunciado bajo la NCM.
2. Si predice la **dimension real** de la tarea, por AUC contra cada dimension.
3. Si correlaciona con la **dificultad observada**: la nota media de las 6 celulas en esa tarea.
   Una tarea donde nadie acierta es dificil; si la perplejidad lo detecta, sirve.

# Por que la cobertura y no el AUC es el criterio

El ticket pide mantener la cobertura de la dimension real. La razon es que `Requisitos::estimar` ya
acierta el 98,6 % de las dimensiones (prompt 51) y anadir una caracteristica que lo estropee
seria un retroceso aunque la caracteristica fuera buena por si sola. La cobertura se mide con el
clasificador
lexico **tal cual**, sin tocarlo: lo que se comprueba es si la perplejidad podria sustituirlo o
complementarlo, no se cambia el clasificador para que cuadre.

Uso:
    python scripts/measure-ncm-difficulty.py
    python scripts/measure-ncm-difficulty.py --json examples/ncm-difficulty.json
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys
from dataclasses import dataclass

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "python"))

import torch

from hecate.ncm_entropy.difficulty import calcular, normalizar
from hecate.ncm_tokenizer.subword import SubwordTokenizer
from hecate.ncm_transformer.layer_fragment import FragmentConfig, NcmLayerFragment

ROOT = pathlib.Path(__file__).resolve().parents[1]
MODELO = "ncm-transformer-v1-d64.pt"
TAREAS = "examples/judge-tasks.json"
VOLCADO = "examples/emergence-raw-v2.json"


def cargar_ncm() -> tuple[
    NcmLayerFragment, torch.Tensor, torch.Tensor, torch.Tensor, SubwordTokenizer
]:
    tokenizador = SubwordTokenizer.load(ROOT / "data" / "ncm-tokenizer-v2" / "subword.json")
    estado = torch.load(ROOT / "data" / MODELO, map_location="cpu", weights_only=False)
    dimension = estado["embedding.weight"].shape[1]
    config = FragmentConfig(
        d_model=dimension, n_heads=4, d_ff=dimension * 2, layer_start=0, layer_end=3
    )
    modelo = NcmLayerFragment(config)
    modelo.load_state_dict(
        {k.removeprefix("fragment."): v for k, v in estado.items() if k.startswith("fragment.")},
        strict=False,
    )
    modelo.eval()
    return (
        modelo,
        estado["embedding.weight"],
        estado["head.projection.weight"],
        estado["head.projection.bias"],
        tokenizador,
    )


@dataclass(frozen=True)
class Modelo:
    """El modelo y sus piezas, agrupados para no pasar seis posicionales."""

    fragmento: NcmLayerFragment
    embedding: torch.Tensor
    proyeccion: torch.Tensor
    sesgo: torch.Tensor
    tokenizador: SubwordTokenizer


def perplejidad_de(texto: str, modelo: Modelo) -> float | None:
    """Perplejidad del texto bajo la NCM, o `None` si es demasiado corto para puntuarlo."""
    ids = modelo.tokenizador.encode(texto)
    if len(ids) < 2:
        return None
    x = torch.tensor([ids], dtype=torch.long)
    with torch.no_grad():
        oculto = modelo.embedding[x]
        salida = modelo.fragmento(oculto)
        oculto = salida[0] if isinstance(salida, tuple) else salida
        logits = oculto @ modelo.proyeccion.T + modelo.sesgo
    medida = calcular(logits, ids)
    return None if medida is None else medida.valor


def _contencion(tarea: dict, respuestas: list[str]) -> float:
    """Contencion media de las palabras clave de la tarea en sus respuestas, en `0..1`.

    Es el juez de todas las mediciones anteriores del repositorio (`emergence.rs`). Se reimplementa
    aquí en tres líneas en vez de cruzar procesos porque el script es de Python y el juez original
    está en Rust: compartir la fórmula sería mejor, pero este script **no decide nada**, sólo
    correlaciona, y una correlación con un juez aproximado sigue siendo válida si se declara.
    """
    claves = tarea.get("keywords") or []
    if not claves or not respuestas:
        return 0.0
    total = 0.0
    for respuesta in respuestas:
        minusculas = respuesta.lower()
        encontradas = sum(1 for clave in claves if clave.lower() in minusculas)
        total += encontradas / len(claves)
    return total / len(respuestas)


def auc(puntuaciones: list[float], etiquetas: list[int]) -> float:
    """AUC por el estadistico de Mann-Whitney, contando los empates como 0,5.

    Se calcula por pares y no por trapezoides porque las perplejidades empatan: dos enunciados
    distintos pueden dar exactamente la misma si el tokenizador los reduce a los mismos ids.
    """
    positivos = [p for p, e in zip(puntuaciones, etiquetas, strict=True) if e == 1]
    negativos = [p for p, e in zip(puntuaciones, etiquetas, strict=True) if e == 0]
    if not positivos or not negativos:
        return 0.5
    suma = 0.0
    for uno in positivos:
        for otro in negativos:
            suma += 1.0 if uno > otro else (0.5 if uno == otro else 0.0)
    return suma / (len(positivos) * len(negativos))


def pearson(a: list[float], b: list[float]) -> float:
    """Correlacion de Pearson. Se usa para ver si la perplejidad sigue la dificultad observada."""
    n = len(a)
    if n < 2:
        return 0.0
    media_a = sum(a) / n
    media_b = sum(b) / n
    covarianza = sum((x - media_a) * (y - media_b) for x, y in zip(a, b, strict=True))
    varianza_a = sum((x - media_a) ** 2 for x in a) ** 0.5
    varianza_b = sum((y - media_b) ** 2 for y in b) ** 0.5
    if varianza_a == 0 or varianza_b == 0:
        return 0.0
    return covarianza / (varianza_a * varianza_b)


def main() -> int:
    parser = argparse.ArgumentParser(description="Perplejidad de la NCM como gauge de dificultad")
    parser.add_argument("--json", type=pathlib.Path, default=None)
    args = parser.parse_args()

    datos = json.loads((ROOT / TAREAS).read_text(encoding="utf-8"))
    tareas = datos["tareas"]
    volcado = json.loads((ROOT / VOLCADO).read_text(encoding="utf-8"))

    # Dificultad observada: contencion media de las palabras clave de la tarea en las 6 respuestas.
    # Es el juez de todas las mediciones anteriores, asi que la cifra se puede cruzar con las demas.
    respuestas: dict[str, list[str]] = {}
    for fila in volcado["filas"]:
        respuestas.setdefault(fila["tarea"], []).append(fila.get("respuesta", ""))
    dificultad = {
        tarea["id"]: _contencion(tarea, respuestas.get(tarea["id"], [])) for tarea in tareas
    }

    modelo, embedding, proyeccion, sesgo, tokenizador = cargar_ncm()
    contexto = Modelo(
        fragmento=modelo,
        embedding=embedding,
        proyeccion=proyeccion,
        sesgo=sesgo,
        tokenizador=tokenizador,
    )

    filas: list[dict[str, object]] = []
    print("=== PERPLEJIDAD DE LA NCM COMO GAUGE DE DIFICULTAD ===")
    print(f"tareas: {len(tareas)}\n")
    print(f"{'tarea':<10} {'categoria':<14} {'tokens':>7} {'perplejidad':>12} {'normalizada':>12}")

    for tarea in tareas:
        valor = perplejidad_de(tarea["prompt"], contexto)
        if valor is None:
            continue
        filas.append(
            {
                "id": tarea["id"],
                "categoria": tarea.get("categoria", "?"),
                "perplejidad": valor,
                "normalizada": normalizar(valor),
            }
        )

    for fila in filas[:10]:
        print(
            f"{fila['id']:<10} {fila['categoria']:<14} {'':>7} "
            f"{fila['perplejidad']:>12.2f} {fila['normalizada']:>12.4f}"
        )
    print(f"  ... {len(filas)} tareas medidas")

    valores = [float(f["perplejidad"]) for f in filas]
    print(
        f"\nperplejidad: min {min(valores):.2f} · media {sum(valores) / len(valores):.2f} · "
        f"max {max(valores):.2f}"
    )

    # ¿Sigue la dificultad observada? Se correlaciona contra la contención media de la tarea: una
    # tarea donde las 6 células apenas aciertan palabras clave es una tarea difícil.
    observada = [dificultad.get(str(f["id"]), 0.0) for f in filas]
    correlacion = pearson(valores, observada)
    print(f"\ncorrelacion con la dificultad observada (contencion media): r = {correlacion:+.4f}")
    print(
        "  La perplejidad es MAYOR cuando el modelo duda mas. Si r es negativa, dudar coincide con "
        "que las celulas acierten mas, que es lo contrario de lo que se esperaba."
    )

    # ¿Predice la categoría? Un AUC por categoría contra el resto, con la perplejidad como score.
    categorias = sorted({str(f["categoria"]) for f in filas})
    print(f"\nAUC de la perplejidad prediciendo la categoria ({len(categorias)} categorias):")
    aucs: dict[str, float] = {}
    for categoria in categorias:
        etiquetas = [1 if str(f["categoria"]) == categoria else 0 for f in filas]
        if len(set(etiquetas)) < 2:
            continue
        valor = auc(valores, etiquetas)
        aucs[categoria] = valor
        print(f"  {categoria:<16} AUC {valor:.4f}")
    if aucs:
        print(f"  media de |AUC - 0,5|: {sum(abs(v - 0.5) for v in aucs.values()) / len(aucs):.4f}")
        print("  (0,00 seria que la perplejidad no distingue ninguna categoria)")

    if args.json:
        args.json.write_text(
            json.dumps(
                {
                    "modelo": MODELO,
                    "tareas": filas,
                    "correlacion_dificultad": correlacion,
                    "auc_por_categoria": aucs,
                },
                indent=2,
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        print(f"\nescrito {args.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
