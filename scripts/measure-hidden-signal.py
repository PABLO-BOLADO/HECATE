"""Mide si el estado oculto del prefill predice dónde falla la célula constante.

La vía A está cerrada por una frontera monótona: `metrica_29` demostró que la cascada no se puede
abaratar bajando la fracción verificada, y que para bajar de 21,5 tokens hace falta **una señal
mejor**, no una regla mejor. La única señal que este repositorio puede obtener sin hardware nuevo es
el **estado oculto del prefill**: la representación interna del modelo pequeño después de leer el
enunciado, antes de generar una sola palabra.

La pregunta, con umbral y con control:

- **Hipótesis:** el último estado oculto de `Qwen2.5-0.5B` sobre el enunciado separa las tareas
  en las que la célula constante falla de las que resuelve, con **AUC > 0,80**.
- **Criterio de falsación:** el intervalo del 95 % del AUC no queda entero por encima de 0,80. No
  basta con que la media pase: con 140 tareas el intervalo es ancho, y una media de 0,81 con un
  intervalo de [0,70, 0,88] no prueba nada.
- **Qué se mide exactamente:** la nota de `qwen2.5-3b` en cada una de las 140 tareas es
  `coseno(respuesta, referencia)` con `all-MiniLM-L6-v2`; «falla» es nota < 0,7. El clasificador ve
  **solo el enunciado**, nunca la respuesta ni la nota.
- **Controles:** la longitud del enunciado (la señal fácil que ya falló como perplejidad, AUC
  0,4991) y una permutación de las etiquetas, que debe dar 0,5. Sin los dos, un AUC alto podría ser
  sobreajuste del pliegue.

No usa `llama-server`: lee el modelo con `transformers`, que sí devuelve estados ocultos. Esa fue la
lección del prompt 56 — el bloqueo era el transporte, no el backend.

Uso::

    .venv\\Scripts\\python.exe scripts\\measure-hidden-signal.py [--pliegues 5]
"""

from __future__ import annotations

import argparse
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
SALIDA = RAIZ / "examples" / "hidden-signal.json"

CELDA = "qwen2.5-3b"
MODELO = "Qwen/Qwen2.5-0.5B"
JUEZ = "sentence-transformers/all-MiniLM-L6-v2"

#: Nota a partir de la cual la respuesta de la célula constante se considera resuelta. Es el mismo
#: umbral que usa `metrica_27_tesis` para «resuelve», para que las dos cifras midan lo mismo.
RESUELVE = 0.7

#: Umbral de la hipótesis. Por debajo, la señal no sirve para enrutar y la vía A se cierra.
AUC_MINIMO = 0.80

#: Semilla de la validación cruzada y de la permutación de control.
SEMILLA = 2026


def cargar_tareas() -> list[dict[str, str]]:
    """Carga los 140 enunciados con su referencia."""
    datos = json.loads(TAREAS.read_text(encoding="utf-8"))
    return list(datos["tareas"])


def cargar_respuestas() -> dict[str, str]:
    """Devuelve la respuesta de la célula constante por identificador de tarea."""
    datos = json.loads(VOLCADO.read_text(encoding="utf-8"))
    return {fila["tarea"]: fila["respuesta"] for fila in datos["filas"] if fila["celda"] == CELDA}


def notas_de_la_constante(
    tareas: list[dict[str, str]], respuestas: dict[str, str]
) -> dict[str, float]:
    """Nota de la célula constante en cada tarea: coseno entre su respuesta y la referencia."""
    juez = SentenceTransformer(JUEZ)
    identificadores = [t["id"] for t in tareas if t["id"] in respuestas]
    respuestas_ordenadas = [respuestas[i] for i in identificadores]
    referencias = [t["referencia"] for t in tareas if t["id"] in respuestas]

    vectores_respuesta = juez.encode(respuestas_ordenadas, normalize_embeddings=True)
    vectores_referencia = juez.encode(referencias, normalize_embeddings=True)
    cosenos = np.sum(vectores_respuesta * vectores_referencia, axis=1)
    return {ident: float(nota) for ident, nota in zip(identificadores, cosenos, strict=True)}


def estados_ocultos(textos: list[str]) -> np.ndarray:
    """Último estado oculto del prefill, en el último token de cada enunciado.

    Se toma la **última capa** y el **último token real** (no el de relleno): es la posición que ya
    ha leído el enunciado entero y la que la literatura de *probing* usa por defecto. Las
    dimensiones son las del modelo pequeño (896), no las del grande: la señal tiene que existir sin
    generar, y eso es precisamente lo que se mide.
    """
    torch.set_num_threads(1)
    tokenizador = AutoTokenizer.from_pretrained(MODELO)
    # f32 y no el bf16 del checkpoint: la regla del prompt 56, bf16 para elegir y f32 para medir.
    # En bf16 el tensor ni siquiera se puede convertir a numpy sin perder el tipo.
    modelo = AutoModelForCausalLM.from_pretrained(MODELO, dtype=torch.float32)
    modelo.eval()

    filas = []
    with torch.no_grad():
        for texto in textos:
            codificados = tokenizador(texto, return_tensors="pt", truncation=True, max_length=512)
            salida = modelo(**codificados, output_hidden_states=True)
            ultima_capa = salida.hidden_states[-1]
            posicion = int(codificados["attention_mask"].sum().item()) - 1
            filas.append(ultima_capa[0, posicion].numpy().astype(np.float64))
    return np.vstack(filas)


def auc_de(y: np.ndarray, puntuaciones: np.ndarray) -> float:
    """Área bajo la curva ROC; 0,5 es azar."""
    return float(roc_auc_score(y, puntuaciones))


def validacion_cruzada(
    x: np.ndarray, y: np.ndarray, pliegues: int
) -> tuple[list[float], np.ndarray]:
    """AUC por pliegue y predicciones fuera de pliegue de todo el banco.

    Estandarizar antes de partir filtra la media y la desviación del conjunto de prueba hacia el de
    entrenamiento. Es una fuga pequeña y suficiente para inflar un AUC en 140 muestras, así que el
    escalador vive dentro del `Pipeline`.

    Devuelve las dos cosas porque miden cosas distintas: la media de los pliegues dice cuánto varía
    con 28 tareas de prueba, y el AUC agrupado da el intervalo con 140 predicciones que nunca vieron
    su propia etiqueta.
    """
    partir = StratifiedKFold(n_splits=pliegues, shuffle=True, random_state=SEMILLA)
    areas = []
    fuera = np.zeros(len(y))
    for entrenamiento, prueba in partir.split(x, y):
        modelo = make_pipeline(
            StandardScaler(),
            LogisticRegression(max_iter=2000, random_state=SEMILLA),
        )
        modelo.fit(x[entrenamiento], y[entrenamiento])
        proba = modelo.predict_proba(x[prueba])[:, 1]
        fuera[prueba] = proba
        areas.append(auc_de(y[prueba], proba))
    return areas, fuera


def intervalo_de_confianza(
    y: np.ndarray, probas: np.ndarray, remuestreos: int = 2000
) -> tuple[float, float]:
    """Intervalo del 95 % para el AUC por bootstrap sobre las predicciones fuera de pliegue.

    Con 140 muestras y 72 % de fallos, un AUC puntual no distingue 0,75 de 0,80. El intervalo lo
    dice sin maquillaje: si cruza el umbral, la decisión no está tomada por los datos.
    """
    generador = np.random.default_rng(SEMILLA)
    areas = []
    for _ in range(remuestreos):
        indice = generador.integers(0, len(y), len(y))
        if len(np.unique(y[indice])) < 2:
            continue
        areas.append(auc_de(y[indice], probas[indice]))
    areas.sort()
    return float(areas[int(0.025 * len(areas))]), float(areas[int(0.975 * len(areas))])


def main() -> int:
    """Ejecuta la medición y escribe el registro."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pliegues", type=int, default=5)
    args = parser.parse_args()

    os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
    tareas = cargar_tareas()
    respuestas = cargar_respuestas()
    notas = notas_de_la_constante(tareas, respuestas)
    identificadores = [t["id"] for t in tareas if t["id"] in notas]
    enunciados = [t["prompt"] for t in tareas if t["id"] in notas]

    y = np.array([1 if notas[i] < RESUELVE else 0 for i in identificadores])
    print(f"tareas con respuesta de {CELDA}: {len(identificadores)}")
    print(f"falla la constante en {int(y.sum())} de {len(y)} ({100.0 * y.mean():.1f} %)")

    x = estados_ocultos(enunciados)
    print(f"estados ocultos: {x.shape[0]} x {x.shape[1]}")

    areas, fuera = validacion_cruzada(x, y, args.pliegues)
    media = float(np.mean(areas))
    desviacion = float(np.std(areas))
    auc_agrupado = auc_de(y, fuera)
    bajo, alto = intervalo_de_confianza(y, fuera)

    # Controles. La longitud es la señal fácil que ya falló como perplejidad (AUC 0,4991); la
    # permutación dice cuánto AUC se consigue sin información.
    largo = np.array([[len(t.split())] for t in enunciados], dtype=np.float64)
    areas_largo, _ = validacion_cruzada(largo, y, args.pliegues)
    auc_largo = float(np.mean(areas_largo))
    generador = np.random.default_rng(SEMILLA)
    y_mezclada = generador.permutation(y)
    areas_permutado, _ = validacion_cruzada(x, y_mezclada, args.pliegues)
    auc_permutado = float(np.mean(areas_permutado))

    veredicto = "SENAL" if bajo > AUC_MINIMO else "SIN SENAL"
    detalle = " ".join(f"{area:.3f}" for area in areas)
    print(f"\nAUC estado oculto: {media:.4f} +- {desviacion:.4f}  (pliegues {detalle})")
    print(f"AUC agrupado fuera de pliegue: {auc_agrupado:.4f}  IC95 [{bajo:.4f}, {alto:.4f}]")
    print(f"AUC longitud:      {auc_largo:.4f}")
    print(f"AUC permutado:     {auc_permutado:.4f}")
    print(f"umbral {AUC_MINIMO:.2f}: el IC entero por encima -> {veredicto}")

    SALIDA.write_text(
        json.dumps(
            {
                "generado_por": "scripts/measure-hidden-signal.py",
                "modelo_oculto": MODELO,
                "juez": JUEZ,
                "celda": CELDA,
                "umbral_resuelve": RESUELVE,
                "auc_minimo": AUC_MINIMO,
                "tareas": len(identificadores),
                "fallos_de_la_constante": int(y.sum()),
                "pliegues": args.pliegues,
                "auc_por_pliegue": areas,
                "auc_media": media,
                "auc_desviacion": desviacion,
                "auc_agrupado": auc_agrupado,
                "auc_intervalo_95": [bajo, alto],
                "auc_longitud": auc_largo,
                "auc_permutado": auc_permutado,
                "veredicto": veredicto,
                "semilla": SEMILLA,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"registro -> {SALIDA.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
