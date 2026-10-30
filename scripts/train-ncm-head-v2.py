#!/usr/bin/env python3
"""Entrena la cabeza de la NCM v2 sobre subpalabras y mide la precision top-1 real.

Es el ticket 5 del prompt 44, con una correccion de metrica que el propio prompt no preveia.

# El criterio del 30 % es enganoso, y se demuestra aqui

Con este tokenizador, **el 35,44 % de los tokens del corpus son el espacio** (id 32). Un predictor
constante que devuelva siempre espacio obtiene por tanto un 35,44 % de top-1 **sin aprender nada**,
y ya superaria el objetivo de "top-1 >= 30 %". Publicar esa cifra como exito seria exactamente el
tipo de falso positivo que este repositorio documenta y evita.

Por eso se miden tres cosas y la conclusion se lee en la tercera:

* **top-1 bruto**: la cifra que pide el prompt. Se publica para poder decir que no se usa.
* **linea base unigram**: lo que da un predictor constante de la clase mas frecuente.
* **top-1 sin el token espacio**: la metrica honesta. Solo cuenta las posiciones cuyo objetivo no
  es un espacio, es decir, donde hay que acertar una palabra o un signo.

Un modelo que solo ha aprendido "detras de una palabra viene un espacio" saca un top-1 bruto alto
y un top-1 sin espacio igual al azar. La resta entre las dos cifras mide cuanto de ese exito es
trivial.

# Las dos tareas

* **Siguiente token** (la buena): entrada `ids[:-1]`, objetivo `ids[1:]`. Es un modelo de lenguaje.
* **Misma posicion** (control): entrada y objetivo son la misma posicion. Mide si la activacion
  **retiene** la informacion de su propio token. Invertir el embedding es un problema mucho mas
  facil y su cifra no demuestra generacion ninguna.

Uso:
    python scripts/train-ncm-head-v2.py --epochs 30
    python scripts/train-ncm-head-v2.py --epochs 2 --json /tmp/informe.json   # humo
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Final

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "python"))

import torch  # noqa: E402

from hecate.ncm_tokenizer.subword import SubwordTokenizer  # noqa: E402
from hecate.ncm_tokenizer.subword_ncm import (  # noqa: E402
    VENTANA,
    SubwordNcm,
    SubwordNcmConfig,
    lote_misma_posicion,
    lote_siguiente,
    ventanas,
)

TOKENIZADOR: Final[Path] = RAIZ / "data" / "ncm-tokenizer-v2" / "subword.json"
"""Vocabulario de entrada. Se genera con `scripts/train-ncm-tokenizer.py`."""

SALIDA: Final[Path] = RAIZ / "data" / "ncm-head-v2.pt"
"""Checkpoint del mejor modelo segun validacion. No versionado: ver `.gitignore`."""

ESPACIO: Final[int] = 0x20
"""Id del espacio. Es la subpalabra mas frecuente del corpus (35,44 %) y el motivo de que la
metrica bruta no sirva."""

EPOCHS: Final[int] = 30
BATCH: Final[int] = 16
D_MODEL: Final[int] = 32
BLOQUES: Final[int] = 4
LEARNING_RATE: Final[float] = 3e-3
"""Valores por omision. Son constantes y no atributos de `Config` a proposito: con
`slots=True`, `Config.d_model` en el ambito de clase es un `member_descriptor` y no un `int`, asi
que no se puede usar como valor por omision de `argparse`."""


@dataclass(frozen=True, slots=True)
class Particion:
    """Ids de un lado del corte, ya en ventanas."""

    nombre: str
    ventanas: tuple[torch.Tensor, ...]
    tokens: int


@dataclass(frozen=True, slots=True)
class Config:
    """Hiperparámetros del entrenamiento, agrupados para no pasarlos de uno en uno."""

    epochs: int = EPOCHS
    batch: int = BATCH
    d_model: int = D_MODEL
    blocks: int = BLOQUES
    learning_rate: float = LEARNING_RATE
    fraccion_validacion: float = 0.2


def documentos() -> list[tuple[str, str]]:
    """Mismos documentos que el entrenamiento del tokenizador, para cortar igual."""
    rutas = [RAIZ / "README.md", *sorted((RAIZ / "docs").rglob("*.md"))]
    return [
        (str(ruta.relative_to(RAIZ)).replace("\\", "/"), ruta.read_text(encoding="utf-8"))
        for ruta in rutas
    ]


def partir(corpus: list[tuple[str, str]], fraccion: float) -> tuple[list, list]:
    """Corte **por documento**: partir por linea filtraria contexto y la validacion mentiria."""
    corte = max(1, int(len(corpus) * fraccion))
    validacion = corpus[:: max(1, len(corpus) // corte)][:corte]
    rutas = {ruta for ruta, _ in validacion}
    return [(ruta, texto) for ruta, texto in corpus if ruta not in rutas], validacion


def construir(tokenizer: SubwordTokenizer, corpus: list[tuple[str, str]], nombre: str) -> Particion:
    trozos: list[torch.Tensor] = []
    for _, texto in corpus:
        trozos.extend(ventanas(tokenizer.encode(texto), VENTANA))
    return Particion(nombre=nombre, ventanas=tuple(trozos), tokens=sum(len(t) for t in trozos))


def lotes(
    particion: Particion, tamano: int, *, siguiente: bool
) -> list[tuple[torch.Tensor, torch.Tensor]]:
    """Agrupa ventanas en lotes. La atencion es causal, asi que agrupar no filtra contexto."""
    preparar = lote_siguiente if siguiente else lote_misma_posicion
    resultado: list[tuple[torch.Tensor, torch.Tensor]] = []
    for inicio in range(0, len(particion.ventanas), tamano):
        grupo = particion.ventanas[inicio : inicio + tamano]
        if not grupo:
            continue
        entradas, objetivos = zip(*(preparar(ventana) for ventana in grupo), strict=True)
        # Las ventanas cortas del final tienen longitudes distintas: se recortan al minimo del
        # lote para poder apilarlas. Se pierden unas decenas de posiciones y se declara.
        largo = min(entrada.numel() for entrada in entradas)
        resultado.append(
            (
                torch.stack([entrada[:largo] for entrada in entradas]),
                torch.stack([objetivo[:largo] for objetivo in objetivos]),
            )
        )
    return resultado


def evaluar(
    modelo: SubwordNcm,
    particion: Particion,
    tamano: int,
    *,
    siguiente: bool,
    excluir: int | None = None,
) -> float:
    """Top-1 en porcentaje, opcionalmente ignorando las posiciones cuyo objetivo es ``excluir``."""
    modelo.eval()
    aciertos = 0.0
    total = 0
    with torch.no_grad():
        for entradas, objetivos in lotes(particion, tamano, siguiente=siguiente):
            logits = modelo(entradas).reshape(-1, modelo.vocab_size)
            planos = objetivos.reshape(-1)
            predichos = logits.argmax(dim=-1)
            if excluir is None:
                mascara = torch.ones_like(planos, dtype=torch.bool)
            else:
                mascara = planos != excluir
            aciertos += float((predichos[mascara] == planos[mascara]).sum())
            total += int(mascara.sum())
    return 100.0 * aciertos / max(1, total)


def linea_base(train: Particion, val: Particion, excluir: int | None = None) -> float:
    """Predictor constante de la clase mas frecuente como continuacion.

    Si la cabeza no lo supera, no ha aprendido nada del contexto. Se calcula sobre el mismo
    subconjunto de posiciones que la metrica con la que se compara.
    """
    frecuente: Counter[int] = Counter()
    for particion in (train, val):
        del particion
    for ventana in train.ventanas:
        frecuente.update(int(valor) for valor in ventana[1:])
    if excluir is not None:
        frecuente.pop(excluir, None)
    if not frecuente:
        return 0.0
    clase = frecuente.most_common(1)[0][0]
    aciertos = 0
    total = 0
    for ventana in val.ventanas:
        for valor in ventana[1:].tolist():
            if excluir is not None and valor == excluir:
                continue
            total += 1
            aciertos += int(valor == clase)
    return 100.0 * aciertos / max(1, total)


def cuota_espacio(particion: Particion) -> float:
    """Porcentaje de posiciones cuyo objetivo es el espacio."""
    total = sum(int(v.numel()) - 1 for v in particion.ventanas)
    espacios = sum(1 for v in particion.ventanas for valor in v[1:].tolist() if valor == ESPACIO)
    return 100.0 * espacios / max(1, total)


def entrenar(
    modelo: SubwordNcm, train: Particion, val: Particion, config: Config
) -> tuple[list[dict[str, float]], float, int]:
    """Bucle de entrenamiento. Devuelve historial, mejor top-1 de validacion y su epoca."""
    entrenables = [*modelo.embedding.parameters(), *modelo.head.parameters()]
    optimizador = torch.optim.AdamW(entrenables, lr=config.learning_rate)
    perdida_fn = torch.nn.CrossEntropyLoss()
    historial: list[dict[str, float]] = []
    mejor = -1.0
    mejor_epoca = 0
    for epoca in range(1, config.epochs + 1):
        modelo.train()
        arranque = time.perf_counter()
        suma = 0.0
        pasos = 0
        for entradas, objetivos in lotes(train, config.batch, siguiente=True):
            optimizador.zero_grad(set_to_none=True)
            logits = modelo(entradas).reshape(-1, modelo.vocab_size)
            perdida = perdida_fn(logits, objetivos.reshape(-1))
            perdida.backward()
            torch.nn.utils.clip_grad_norm_(entrenables, 1.0)
            optimizador.step()
            suma += float(perdida)
            pasos += 1
        perdida_train = suma / max(1, pasos)
        top1_train = evaluar(modelo, train, config.batch, siguiente=True)
        top1_val = evaluar(modelo, val, config.batch, siguiente=True)
        sin_espacio = evaluar(modelo, val, config.batch, siguiente=True, excluir=ESPACIO)
        print(
            f"epoca {epoca:2d}/{config.epochs}  loss {perdida_train:6.3f}  "
            f"top1 train {top1_train:5.2f} %  top1 val {top1_val:5.2f} %  "
            f"sin-espacio val {sin_espacio:5.2f} %  ({time.perf_counter() - arranque:.1f} s)"
        )
        historial.append(
            {
                "epoca": float(epoca),
                "loss": round(perdida_train, 4),
                "top1_train": round(top1_train, 2),
                "top1_val": round(top1_val, 2),
                "top1_sin_espacio_val": round(sin_espacio, 2),
            }
        )
        if top1_val > mejor:
            mejor = top1_val
            mejor_epoca = epoca
            SALIDA.parent.mkdir(parents=True, exist_ok=True)
            torch.save(modelo.state_dict(), SALIDA)
    return historial, mejor, mejor_epoca


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--epochs", type=int, default=EPOCHS)
    parser.add_argument("--batch", type=int, default=BATCH)
    parser.add_argument("--d-model", type=int, default=D_MODEL)
    parser.add_argument("--blocks", type=int, default=BLOQUES)
    parser.add_argument("--learning-rate", type=float, default=LEARNING_RATE)
    parser.add_argument("--json", type=Path, default=None)
    argumentos = parser.parse_args()
    config = Config(
        epochs=argumentos.epochs,
        batch=argumentos.batch,
        d_model=argumentos.d_model,
        blocks=argumentos.blocks,
        learning_rate=argumentos.learning_rate,
    )

    if not TOKENIZADOR.exists():
        print(
            f"error: falta {TOKENIZADOR.relative_to(RAIZ)}. "
            "Ejecuta antes: python scripts/train-ncm-tokenizer.py",
            file=sys.stderr,
        )
        return 2
    tokenizer = SubwordTokenizer.load(TOKENIZADOR)
    print(f"tokenizador: {tokenizer.vocab_size} tokens ({len(tokenizer.merges)} fusiones)")

    train_corpus, val_corpus = partir(documentos(), config.fraccion_validacion)
    train = construir(tokenizer, train_corpus, "train")
    val = construir(tokenizer, val_corpus, "val")
    print(f"ventanas: {len(train.ventanas)} train / {len(val.ventanas)} val")
    print(f"tokens: {train.tokens:,} train / {val.tokens:,} val")

    cuota = cuota_espacio(train)
    base = linea_base(train, val)
    base_sin = linea_base(train, val, excluir=ESPACIO)
    azar = 100.0 / tokenizer.vocab_size
    print(f"\nazar: {azar:.4f} %")
    print(f"el espacio es el {cuota:.2f} % de las posiciones de entrenamiento")
    print(f"linea base unigram: {base:.2f} % bruto · {base_sin:.2f} % sin espacio")
    print(
        "  Es decir: predecir SIEMPRE espacio da "
        f"{base:.2f} %, que ya supera el objetivo de 30 % sin aprender nada."
    )

    modelo = SubwordNcm(tokenizer, SubwordNcmConfig(d_model=config.d_model, blocks=config.blocks))
    print(f"\nmodelo: {modelo}")
    print(f"  fragmento congelado con {config.blocks} bloques (nunca entrenado)")

    historial, mejor, mejor_epoca = entrenar(modelo, train, val, config)
    mejor_sin = historial[mejor_epoca - 1]["top1_sin_espacio_val"]
    top1_train_final = historial[mejor_epoca - 1]["top1_train"]

    top1_misma_val = evaluar(modelo, val, config.batch, siguiente=False)
    top1_misma_train = evaluar(modelo, train, config.batch, siguiente=False)
    sin_espacio_train = evaluar(modelo, train, config.batch, siguiente=True, excluir=ESPACIO)

    print(
        f"\nmejor epoca: {mejor_epoca} con top1 val {mejor:.2f} % (sin espacio {mejor_sin:.2f} %)"
    )
    print(f"control misma posicion: train {top1_misma_train:.2f} % · val {top1_misma_val:.2f} %")
    print(f"checkpoint: {SALIDA.relative_to(RAIZ)} (no versionado)")

    supera = mejor_sin > base_sin
    print(
        f"\n¿supera al unigram SIN espacio? {'si' if supera else 'NO'} "
        f"({mejor_sin:.2f} % frente a {base_sin:.2f} %)"
    )
    print(
        f"¿supera el 30 % bruto? {'si' if mejor >= 30.0 else 'NO'} ({mejor:.2f} %), "
        "pero esa cifra la alcanza un predictor constante de espacios."
    )
    if not supera:
        print(
            "  Lectura: con el fragmento congelado y aleatorio la cabeza solo tiene una\n"
            "  proyeccion lineal sobre una transformacion fija. Sin entrenar el transformer no\n"
            "  hay contexto que aprender; ese es el limite del experimento, no del tokenizador."
        )

    informe = {
        "tokenizador": str(TOKENIZADOR.relative_to(RAIZ)).replace("\\", "/"),
        "vocab_size": tokenizer.vocab_size,
        "config": {
            "d_model": config.d_model,
            "blocks": config.blocks,
            "epochs": config.epochs,
            "batch": config.batch,
            "learning_rate": config.learning_rate,
        },
        "tokens_train": train.tokens,
        "tokens_val": val.tokens,
        "cuota_espacio_pct": round(cuota, 2),
        "azar_pct": round(azar, 4),
        "unigram_pct": round(base, 2),
        "unigram_sin_espacio_pct": round(base_sin, 2),
        "top1_siguiente_val_pct": round(mejor, 2),
        "top1_siguiente_train_pct": round(top1_train_final, 2),
        "top1_sin_espacio_val_pct": round(mejor_sin, 2),
        "top1_sin_espacio_train_pct": round(sin_espacio_train, 2),
        "mejor_epoca": mejor_epoca,
        "top1_misma_posicion_val_pct": round(top1_misma_val, 2),
        "top1_misma_posicion_train_pct": round(top1_misma_train, 2),
        "supera_unigram": supera,
        "supera_30_bruto": mejor >= 30.0,
        "historial": historial,
        "artefacto": str(SALIDA.relative_to(RAIZ)).replace("\\", "/"),
        "nota": (
            "El fragmento es un transformer congelado e inicializado por semilla; solo aprenden "
            "el embedding de entrada y la cabeza. La cifra mide que se puede sacar de un "
            "transformador aleatorio, no de uno entrenado. La metrica valida es 'sin espacio': "
            "la bruta la alcanza un predictor constante."
        ),
    }
    if argumentos.json is not None:
        argumentos.json.parent.mkdir(parents=True, exist_ok=True)
        argumentos.json.write_text(json.dumps(informe, indent=2) + "\n", encoding="utf-8")
        print(f"informe escrito en {argumentos.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
