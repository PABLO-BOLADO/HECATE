"""Mide la senal combinada, separando lo que se sabe ANTES de responder de lo que se sabe despues.

# La distincion que hace honesto este experimento

Hay dos senales distintas y llevan a conclusiones distintas:

- **previa**: lo que se puede saber sin generar (estado oculto del prefill, longitud del enunciado).
  Sirve para **enrutar**: elegir celula antes de pagar ninguna respuesta.
- **posterior**: lo que solo existe despues de generar (la `confianza` de la respuesta, que sale de
  la media de logprobs). Sirve para **verificar**: decidir si se escala, pagando un intento extra.

El prompt 70 pide `[hidden_state, confianza, longitud]` como una sola senal. Mezclarlas seria
repetir el error del prompt 66: `metrica_27` cobraba la respuesta elegida y una cascada paga todas.
Aqui se miden **por separado** y se publica para que sirve cada una.

# Hipotesis y umbral

- **H1 (previa):** `[hidden, longitud]` supera **AUC 0,80** -> habilita enrutar.
- **H2 (posterior):** `[hidden, longitud, confianza]` supera **AUC 0,80** -> habilita verificar.

El umbral es el de la Regla 17(a) y no se rebaja. Se exige que el **IC95 entero** quede por encima,
no solo la media: con 140 tareas el intervalo es ancho y una media de 0,81 con un intervalo de
[0,70, 0,88] no decide nada.

Uso::

    .venv\\Scripts\\python.exe scripts/measure-consroute-combined.py
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np
import torch
from sentence_transformers import SentenceTransformer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from transformers import AutoModelForCausalLM, AutoTokenizer

RAIZ = Path(__file__).resolve().parent.parent
TAREAS = RAIZ / "examples" / "judge-tasks.json"
VOLCADO = RAIZ / "examples" / "emergence-raw-v2.json"
CACHE = RAIZ / "examples" / "hidden-states-cache.npz"
SALIDA = RAIZ / "examples" / "consroute-combined.json"

CELDA = "qwen2.5-3b"
MODELO = "Qwen/Qwen2.5-0.5B"
JUEZ = "sentence-transformers/all-MiniLM-L6-v2"

#: Nota a partir de la cual la respuesta se considera resuelta. Es el mismo umbral que
#: `metrica_27_tesis` y que `measure-hidden-signal.py`, para que las tres cifras midan lo mismo.
RESUELVE = 0.7

#: Umbral de la hipotesis, el de la Regla 17(a).
AUC_MINIMO = 0.80

SEMILLA = 2026
PLIEGUES = 7


def cargar() -> tuple[list[str], np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Identificadores, notas, enunciados, confianza y longitudes, en el mismo orden."""
    tareas = json.loads(TAREAS.read_text(encoding="utf-8"))["tareas"]
    filas = [
        f for f in json.loads(VOLCADO.read_text(encoding="utf-8"))["filas"] if f["celda"] == CELDA
    ]
    respuesta = {f["tarea"]: f["respuesta"] for f in filas}
    confianza = {f["tarea"]: float(f["confianza"]) for f in filas}

    juez = SentenceTransformer(JUEZ)
    identificadores = [t["id"] for t in tareas if t["id"] in respuesta]
    notas = np.array(
        [
            float(np.dot(a, b))
            for a, b in zip(
                juez.encode([respuesta[i] for i in identificadores], normalize_embeddings=True),
                juez.encode(
                    [t["referencia"] for t in tareas if t["id"] in respuesta],
                    normalize_embeddings=True,
                ),
                strict=True,
            )
        ]
    )
    enunciados = [t["prompt"] for t in tareas if t["id"] in respuesta]
    confianzas = np.array([confianza[i] for i in identificadores])
    largos = np.array([len(t.split()) for t in enunciados], dtype=np.float64)
    return identificadores, notas, np.array(enunciados), confianzas, largos


def estados_ocultos(textos: np.ndarray) -> np.ndarray:
    """Ultimo estado oculto del prefill. Cachea en `examples/` porque tarda ~15 s y no cambia."""
    if CACHE.is_file():
        guardado = np.load(CACHE)
        if guardado["x"].shape[0] == len(textos):
            return guardado["x"]

    torch.set_num_threads(1)
    tokenizador = AutoTokenizer.from_pretrained(MODELO)
    # f32 y no el bf16 del checkpoint: bf16 para elegir, f32 para medir.
    modelo = AutoModelForCausalLM.from_pretrained(MODELO, dtype=torch.float32)
    modelo.eval()
    filas = []
    with torch.no_grad():
        for texto in textos:
            codificados = tokenizador(texto, return_tensors="pt", truncation=True, max_length=512)
            salida = modelo(**codificados, output_hidden_states=True)
            posicion = int(codificados["attention_mask"].sum().item()) - 1
            filas.append(salida.hidden_states[-1][0, posicion].numpy().astype(np.float64))
    x = np.vstack(filas)
    np.savez_compressed(CACHE, x=x)
    return x


def validar(x: np.ndarray, y: np.ndarray) -> tuple[list[float], np.ndarray]:
    """AUC por pliegue y predicciones fuera de pliegue."""
    partir = StratifiedKFold(n_splits=PLIEGUES, shuffle=True, random_state=SEMILLA)
    areas, fuera = [], np.zeros(len(y))
    for entrenamiento, prueba in partir.split(x, y):
        modelo = make_pipeline(
            StandardScaler(), LogisticRegression(max_iter=3000, random_state=SEMILLA)
        )
        modelo.fit(x[entrenamiento], y[entrenamiento])
        proba = modelo.predict_proba(x[prueba])[:, 1]
        fuera[prueba] = proba
        areas.append(float(roc_auc_score(y[prueba], proba)))
    return areas, fuera


def ic95(y: np.ndarray, probas: np.ndarray, remuestreos: int = 2000) -> tuple[float, float]:
    """Bootstrap del AUC sobre las predicciones fuera de pliegue."""
    generador = np.random.default_rng(SEMILLA)
    areas = []
    for _ in range(remuestreos):
        indice = generador.integers(0, len(y), len(y))
        if len(np.unique(y[indice])) < 2:
            continue
        areas.append(float(roc_auc_score(y[indice], probas[indice])))
    areas.sort()
    return float(areas[int(0.025 * len(areas))]), float(areas[int(0.975 * len(areas))])


def main() -> int:
    """Ejecuta las dos hipotesis y escribe el registro."""
    os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
    _, notas, enunciados, confianzas, largos = cargar()
    y = (notas < RESUELVE).astype(int)
    oculto = estados_ocultos(enunciados)

    bloques = {
        "previa · longitud": largos.reshape(-1, 1),
        "previa · hidden": oculto,
        "previa · hidden + longitud": np.column_stack([oculto, largos]),
        "posterior · confianza": confianzas.reshape(-1, 1),
        "posterior · hidden + longitud + confianza": np.column_stack([oculto, largos, confianzas]),
    }

    print(f"tareas {len(y)} · falla la constante en {int(y.sum())} ({100.0 * y.mean():.1f} %)")
    print(f"hidden {oculto.shape[1]} dim · {PLIEGUES} pliegues · semilla {SEMILLA}\n")
    print(f"{'senal':<46} {'AUC':>7} {'IC95':>20}  veredicto")
    resultados = {}
    for nombre, x in bloques.items():
        areas, fuera = validar(x, y)
        media = float(np.mean(areas))
        bajo, alto = ic95(y, fuera)
        cumple = bajo > AUC_MINIMO
        resultados[nombre] = {
            "auc_media": media,
            "auc_por_pliegue": areas,
            "ic95": [bajo, alto],
            "supera_umbral": cumple,
        }
        print(f"{nombre:<46} {media:>7.4f} [{bajo:.4f}, {alto:.4f}]  {'SI' if cumple else 'NO'}")

    SALIDA.write_text(
        json.dumps(
            {
                "generado_por": "scripts/measure-consroute-combined.py",
                "modelo_oculto": MODELO,
                "celda": CELDA,
                "tareas": len(y),
                "fallos_de_la_constante": int(y.sum()),
                "umbral_resuelve": RESUELVE,
                "auc_minimo": AUC_MINIMO,
                "pliegues": PLIEGUES,
                "semilla": SEMILLA,
                "senales": resultados,
                "nota": (
                    "la senal posterior usa la confianza de la respuesta ya generada: sirve para "
                    "verificar en una cascada, no para enrutar antes de pagar"
                ),
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"\nregistro -> {SALIDA.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
