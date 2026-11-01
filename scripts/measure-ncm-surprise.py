"""Mide la perplejidad NCM como senal de dificultad y como feature de routing.

Tickets 7 y 23 del prompt 55.

Hipotesis 1 (ticket 7): la perplejidad de la NCM sobre el enunciado predice si la
celula constante va a fallar (AUC >= 0.55).

Hipotesis 2 (ticket 23): combinar perplejidad NCM con la confianza del modelo
mejora el AUC de la confianza sola (0.757 intra-tarea, v3.6.2).

# Contaminacion: la salvedad se mide, no se supone

Los enunciados viven en Rust, no en ``.md``, asi que no estan en el corpus de
entrenamiento salvo cuando algun documento los cita. Este script **cuenta cuantos**
de los 140 enunciados aparecen literalmente en el split ``train`` y lo publica.

# El juez, replicado exactamente

Se reproduce el juez de Rust: minusculas, trocear por caracter no alfanumerico y
contar que fraccion de las palabras clave aparece. Cualquier otra definicion daria
numeros que no se pueden cruzar con los publicados en v3.6.2 y v3.7.0.
"""

from __future__ import annotations

import json
import math
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "python"))

import torch

from hecate.ncm_tokenizer.subword import SubwordTokenizer
from hecate.ncm_transformer.layer_fragment import (
    FragmentConfig,
    NcmLayerFragment,
)

ROOT = pathlib.Path(__file__).resolve().parents[1]
MODELO = "ncm-transformer-v1-d64.pt"
PATRON_TAREA = re.compile(
    r'tarea(?:_con_herramienta)?!\(\s*"([a-z]\d{2})",\s*"((?:[^"\\]|\\.)*)",\s*"(?:[^"\\]|\\.)*",\s*\[([^\]]*)\]',
    re.DOTALL,
)
PATRON_CLAVE = re.compile(r'"((?:[^"\\]|\\.)*)"')


def cargar_tareas() -> dict[str, tuple[str, list[str]]]:
    """Extrae (id -> (enunciado, palabras_clave)) del banco en Rust."""
    texto = (ROOT / "crates/core/mesh-quality/src/benchmark_quality.rs").read_text(
        encoding="utf-8", errors="replace"
    )
    tareas: dict[str, tuple[str, list[str]]] = {}
    for m in PATRON_TAREA.finditer(texto):
        claves = [c.replace('\\"', '"') for c in PATRON_CLAVE.findall(m.group(3))]
        tareas[m.group(1)] = (m.group(2).replace('\\"', '"'), claves)
    return tareas


def tokens(texto: str) -> list[str]:
    """Mismo troceo que `tokens()` de Rust."""
    return [t for t in re.split(r"[^0-9a-z]+", texto.lower()) if t]


def puntuacion(claves: list[str], respuesta: str) -> float:
    """Mismo juez que `puntuacion()` de Rust: fraccion de claves presentes."""
    if not claves:
        return 0.0
    obtenidos = set(tokens(respuesta))
    return sum(1 for c in claves if c.lower() in obtenidos) / len(claves)


def cargar_ncm():
    tokenizador = SubwordTokenizer.load(ROOT / "data" / "ncm-tokenizer-v2" / "subword.json")
    estado = torch.load(ROOT / "data" / MODELO, map_location="cpu", weights_only=False)
    dim = estado["embedding.weight"].shape[1]
    config = FragmentConfig(d_model=dim, n_heads=4, d_ff=dim * 2, layer_start=0, layer_end=3)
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


def perplejidad(contexto: tuple, texto: str) -> float:
    """Perplejidad media por token de la NCM sobre ``texto``."""
    modelo, embedding, proyeccion, sesgo, tokenizador = contexto
    ids = tokenizador.encode(texto)
    if len(ids) < 2:
        return float("nan")
    x = torch.tensor([ids], dtype=torch.long)
    with torch.no_grad():
        oculto = embedding[x]
        salida = modelo(oculto)
        oculto = salida[0] if isinstance(salida, tuple) else salida
        logits = oculto @ proyeccion.T + sesgo
        log_probs = torch.log_softmax(logits[0, :-1], dim=-1)
        nll = -log_probs.gather(-1, x[0, 1:].unsqueeze(-1)).squeeze(-1).mean().item()
    return math.exp(nll)


def auc(puntuaciones: list[float], etiquetas: list[bool]) -> float:
    """AUC por pares (Mann-Whitney), con empates contados como 0.5."""
    positivos = [p for p, e in zip(puntuaciones, etiquetas, strict=True) if e]
    negativos = [p for p, e in zip(puntuaciones, etiquetas, strict=True) if not e]
    if not positivos or not negativos:
        return float("nan")
    suma = 0.0
    for a in positivos:
        for b in negativos:
            if a > b:
                suma += 1.0
            elif a == b:
                suma += 0.5
    return suma / (len(positivos) * len(negativos))


def main() -> int:  # noqa: PLR0915 - es un script de medicion lineal
    tareas = cargar_tareas()
    print(f"tareas extraidas del banco: {len(tareas)}")

    split = json.loads((ROOT / "examples" / "ncm-corpus-split.json").read_text(encoding="utf-8"))
    corpus_train = "".join(
        (ROOT / str(item["ruta"])).read_text(encoding="utf-8", errors="replace")
        for item in split["train"]
        if (ROOT / str(item["ruta"])).is_file()
    )
    contaminadas = [
        t for t, (texto, _) in tareas.items() if len(texto) > 8 and texto in corpus_train
    ]
    print(
        f"enunciados literales en train: {len(contaminadas)}/{len(tareas)}"
        + (f" -> {contaminadas}" if contaminadas else "")
    )

    contexto = cargar_ncm()
    perplex = {t: perplejidad(contexto, texto) for t, (texto, _) in tareas.items()}

    volcado = json.loads((ROOT / "examples" / "emergence-raw-v2.json").read_text(encoding="utf-8"))
    celdas = [c["id"] for c in volcado["celdas"]]
    filas = volcado["filas"]

    # Matriz tarea x celda de puntuaciones, y confianza por (tarea, celda).
    notas: dict[tuple[str, str], float] = {}
    confianza: dict[tuple[str, str], float] = {}
    for f in filas:
        tid, cid = f["tarea"], f["celda"]
        if tid not in tareas:
            continue
        notas[(tid, cid)] = puntuacion(tareas[tid][1], f.get("respuesta", ""))
        confianza[(tid, cid)] = float(f.get("confianza") or 0.0)

    ids = [t for t in tareas if (t, celdas[0]) in notas]
    print(f"tareas con respuestas: {len(ids)}")

    # Mejor celula por puntuacion media = la "constante".
    medias = {
        c: sum(notas[(t, c)] for t in ids) / len(ids)
        for c in celdas
        if all((t, c) in notas for t in ids)
    }
    constante = max(medias, key=lambda c: medias[c])
    print(f"constante: {constante} con media {medias[constante]:.4f}")

    # Etiqueta: la constante falla (score < 0.7) en esa tarea.
    etiquetas = [notas[(t, constante)] < 0.7 for t in ids]
    perplex_vals = [perplex[t] for t in ids]
    conf_vals = [confianza[(t, constante)] for t in ids]
    largo_vals = [float(len(tareas[t][0])) for t in ids]

    auc_perplex = auc(perplex_vals, etiquetas)
    # La confianza va en el sentido contrario: mas confianza = menos fallo, asi que
    # se orienta invirtiendola para poder leer las dos en la misma direccion.
    auc_conf_bruto = auc(conf_vals, etiquetas)
    auc_conf = 1.0 - auc_conf_bruto
    auc_largo = auc(largo_vals, etiquetas)

    def z(vals: list[float]) -> list[float]:
        m = sum(vals) / len(vals)
        d = math.sqrt(sum((v - m) ** 2 for v in vals) / max(1, len(vals) - 1)) or 1.0
        return [(v - m) / d for v in vals]

    combo = [a + b for a, b in zip(z(perplex_vals), z([-c for c in conf_vals]), strict=True)]
    auc_combo = auc(combo, etiquetas)
    combo3 = [
        a + b + c
        for a, b, c in zip(z(perplex_vals), z([-c for c in conf_vals]), z(largo_vals), strict=True)
    ]
    auc_combo3 = auc(combo3, etiquetas)

    fallos = sum(etiquetas)
    print(f"\nla constante falla en {fallos}/{len(ids)} tareas")
    print("todas las cifras orientadas a «mas alto = mas probable que falle»\n")
    print(f"{'senal':<34} {'AUC':>7}")
    print(f"{'perplejidad NCM':<34} {auc_perplex:>7.3f}")
    print(f"{'confianza del modelo (invertida)':<34} {auc_conf:>7.3f}")
    print(f"{'longitud del enunciado':<34} {auc_largo:>7.3f}")
    print(f"{'perplejidad + (1 - confianza)':<34} {auc_combo:>7.3f}")
    print(f"{'perplejidad + confianza + largo':<34} {auc_combo3:>7.3f}")

    print("\nVEREDICTOS")
    print(
        f"  ticket 7  (perplejidad AUC >= 0.55):        "
        f"{'CUMPLE' if auc_perplex >= 0.55 else 'NO CUMPLE'} con {auc_perplex:.3f}"
    )
    print(
        f"  ticket 23 (combinacion > confianza sola):    "
        f"{'CUMPLE' if auc_combo > auc_conf else 'NO CUMPLE'} "
        f"con {auc_combo:.3f} frente a {auc_conf:.3f}"
    )

    datos = {
        "contaminadas_en_train": contaminadas,
        "constante": constante,
        "tareas": len(ids),
        "fallos_constante": fallos,
        "auc": {
            "perplejidad_ncm": auc_perplex,
            "confianza_modelo": auc_conf,
            "longitud": auc_largo,
            "perplejidad_mas_confianza": auc_combo,
            "perplejidad_confianza_longitud": auc_combo3,
        },
        "perplejidad_por_tarea": perplex,
    }
    salida = ROOT / "examples" / "ncm-surprise.json"
    salida.write_text(json.dumps(datos, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nescrito {salida}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
