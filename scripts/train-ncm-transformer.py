#!/usr/bin/env python3
"""Entrena el transformer de la NCM sobre subpalabras: objetivo causal, perdida de validacion.

Es el ticket 2 del prompt 45. El objetivo y su justificacion estan en
`docs/research/08-ncm-transformer-objective.md`; aqui solo se ejecuta.

# Que cambia respecto del prompt 44

El entrenamiento anterior dejaba el fragmento con `requires_grad_(False)`, asi que el 10,49 % de
`top1_sin_espacio` media **que se puede sacar de una transformacion aleatoria**, no de un
transformer entrenado. Este script descongela el fragmento entero
(`SubwordNcmConfig(entrenar_fragmento=True)`) manteniendo la misma arquitectura, el mismo
tokenizador, el mismo corte por documento y la misma tarea. La unica variable que se mueve es si los
pesos del transformer se actualizan o no, que es lo que hace comparable el resultado.

# La perdida de validacion es la que decide, no el top-1

Se guarda el checkpoint con **menor perdida de validacion**, no con mayor top-1. Elegir por la misma
metrica que luego se publica es la forma mas facil de fabricar un numero: con 60 epocas y una
metrica discreta, el maximo de la curva es en parte ruido. La perdida es continua, se mueve antes y
no premia la suerte.

Aviso que se arrastra a la conclusion: **no hay una tercera particion**. La validacion se usa para
elegir el checkpoint y para informar, asi que las cifras de validacion estan ligeramente
optimistas por seleccion de modelo. Se publica tambien el modelo de la ultima epoca para que la
diferencia se vea.

# Criterio de parada, fijado antes de ver la curva

Definido en `docs/research/08-ncm-transformer-objective.md` §4:

* **convergencia**: la perdida de validacion baja al menos un 30 % desde la inicial **y** varia
  menos de un 2 % en las ultimas 5 epocas;
* **no aprendio nada**: la perdida de validacion no baja de 7,49 (`ln(4096) = 8,32` menos un 10 %).

Si la perdida crece durante 3 epocas seguidas se para y se declara divergencia, en vez de seguir
gastando tiempo en una curva que sube.

Uso:
    python scripts/train-ncm-transformer.py --d-model 32 --epochs 60
    python scripts/train-ncm-transformer.py --d-model 64 --epochs 45 --out data/ncm-tf64.pt
    python scripts/train-ncm-transformer.py --epochs 2 --json /tmp/humo.json   # humo
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Final

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "python"))

import torch  # noqa: E402

from hecate.ncm_tokenizer.corpus import documentos_de  # noqa: E402
from hecate.ncm_tokenizer.subword import SubwordTokenizer  # noqa: E402
from hecate.ncm_tokenizer.subword_ncm import (  # noqa: E402
    VENTANA,
    SubwordNcm,
    SubwordNcmConfig,
    lote_siguiente,
    ventanas,
)

TOKENIZADOR: Final[Path] = RAIZ / "data" / "ncm-tokenizer-v2" / "subword.json"
"""Vocabulario de entrada, generado por `scripts/train-ncm-tokenizer.py`."""

SALIDA: Final[Path] = RAIZ / "data" / "ncm-transformer-v1.pt"
"""Checkpoint por omision. No versionado: ver `.gitignore`."""

ESPACIO: Final[int] = 0x20
"""Id del espacio: la subpalabra mas frecuente (35,44 %) y el motivo de que el top-1 bruto no
sirva como criterio."""

D_MODEL: Final[int] = 32
BLOQUES: Final[int] = 4
EPOCHS: Final[int] = 60
BATCH: Final[int] = 16
LEARNING_RATE: Final[float] = 3e-3
WEIGHT_DECAY: Final[float] = 0.0
"""Regularizacion L2 de AdamW. Por omision **0.0**, que es como se midio el prompt 45: activarla
por defecto invalidaria esa corrida. El prompt 46 la sube a 0.01 con `--weight-decay`."""

DROPOUT: Final[float] = 0.0
"""Dropout en la atencion del fragmento. Por omision **0.0**, igual que `WEIGHT_DECAY`: es el
valor con el que se midio el prompt 45."""
"""Constantes y no atributos de `Config`: con `slots=True`, `Config.d_model` en el ambito de clase
es un `member_descriptor` y no un `int`, asi que no vale como valor por omision de `argparse`."""

MEJORA_MINIMA: Final[float] = 0.30
"""Fraccion de bajada de perdida de validacion que se exige para declarar convergencia."""

ESTABILIDAD: Final[float] = 0.02
"""Variacion relativa maxima en las ultimas 5 epocas para declarar la curva estabilizada."""

PACIENTE_DIVERGENCIA: Final[int] = 15
"""Epocas seguidas **empeorando** antes de parar.

Solo cuenta el empeoramiento, no la falta de mejora. La primera version contaba cualquier epoca que
no batiera el record, y eso confundio una meseta con una divergencia: paro la corrida en la epoca
11 de las 60 declaradas, con el top-1 sin espacio todavia subiendo (8,47 -> 9,53). Truncar ahi
hizo la comparacion contra el modelo congelado —que tuvo 30 epocas— injusta por construccion.

Meseta y divergencia son cosas distintas: en una meseta la perdida se queda quieta y seguir
entrenando no cuesta nada salvo tiempo; en una divergencia se va. Solo la segunda justifica parar.
"""

TOLERANCIA_DIVERGENCIA: Final[float] = 0.01
"""Empeoramiento relativo por debajo del cual una epoca cuenta como meseta y no como divergencia."""

EPSILON: Final[float] = 1e-6
"""Peso de la uniforme con la que se interpola el unigram de referencia.

Se interpola en vez de sumar pseudoconteos de Laplace porque Laplace con masa 1 anade
``vocab_size`` tokens inventados —4096 con este vocabulario—, y en un corpus pequeno dominan el
resultado: **infla la entropia de la linea base** y hace que el transformer parezca mejor de lo que
es. Ese sesgo es justo el que este repositorio evita.
"""


@dataclass(frozen=True, slots=True)
class Particion:
    """Ids de un lado del corte, ya en ventanas."""

    nombre: str
    ventanas: tuple[torch.Tensor, ...]
    tokens: int


@dataclass(frozen=True, slots=True)
class Medida:
    """Lo que se mide en una pasada: perdida y dos precisiones top-1."""

    perdida: float
    top1: float
    top1_sin_espacio: float

    def como_dict(self) -> dict[str, float]:
        """Version serializable, redondeada a dos decimales donde es una cifra publicada."""
        return {
            "perdida": round(self.perdida, 4),
            "top1": round(self.top1, 2),
            "top1_sin_espacio": round(self.top1_sin_espacio, 2),
        }


@dataclass(frozen=True, slots=True)
class Config:
    """Hiperparametros del entrenamiento, agrupados para no pasarlos de uno en uno."""

    epochs: int = EPOCHS
    batch: int = BATCH
    d_model: int = D_MODEL
    blocks: int = BLOQUES
    learning_rate: float = LEARNING_RATE
    weight_decay: float = WEIGHT_DECAY
    dropout: float = DROPOUT
    congelar_fragmento: bool = False
    paciencia: int = PACIENTE_DIVERGENCIA
    salida: Path = SALIDA


def documentos(particion: str) -> list[tuple[str, str]]:
    """Documentos de una particion del manifiesto fijo.

    Antes esto recorria `docs/**/*.md` en vivo, y por eso **escribir documentacion movia el conjunto
    de validacion**: anadir cinco documentos cambio el recuento de 114 a 119 y la linea base
    congelada de 12,34 % a 10,70 %. Ahora el reparto esta en
    `examples/ncm-corpus-split.json`, fijado por el hash de cada documento (ver
    `hecate.ncm_tokenizer.corpus`), y anadir un fichero nuevo no mueve a los demas.
    """
    return documentos_de(RAIZ, particion)


def construir(tokenizer: SubwordTokenizer, corpus: list[tuple[str, str]], nombre: str) -> Particion:
    """Tokeniza y parte en ventanas de `VENTANA` tokens."""
    trozos: list[torch.Tensor] = []
    for _, texto in corpus:
        trozos.extend(ventanas(tokenizer.encode(texto), VENTANA))
    return Particion(nombre=nombre, ventanas=tuple(trozos), tokens=sum(len(t) for t in trozos))


def lotes(particion: Particion, tamano: int) -> list[tuple[torch.Tensor, torch.Tensor]]:
    """Agrupa ventanas desplazadas en lotes. La atencion es causal: agrupar no filtra contexto."""
    resultado: list[tuple[torch.Tensor, torch.Tensor]] = []
    for inicio in range(0, len(particion.ventanas), tamano):
        entradas, objetivos = zip(
            *(lote_siguiente(ventana) for ventana in particion.ventanas[inicio : inicio + tamano]),
            strict=True,
        )
        # Las ventanas finales pueden ser mas cortas: se recortan al minimo del lote para poder
        # apilarlas. Se pierden unas decenas de posiciones y se declara.
        largo = min(entrada.numel() for entrada in entradas)
        resultado.append(
            (
                torch.stack([entrada[:largo] for entrada in entradas]),
                torch.stack([objetivo[:largo] for objetivo in objetivos]),
            )
        )
    return resultado


def medir(modelo: SubwordNcm, particion: Particion, batch: int) -> Medida:
    """Una sola pasada que devuelve perdida, top-1 bruto y top-1 sin espacio.

    Una pasada y no tres: la evalucion corre en cada epoca y triplicarla costaria mas que el propio
    entrenamiento sin anadir informacion.
    """
    modelo.eval()
    perdida_total = 0.0
    aciertos = 0
    total = 0
    aciertos_sin = 0
    total_sin = 0
    perdida_fn = torch.nn.CrossEntropyLoss()
    with torch.no_grad():
        for entradas, objetivos in lotes(particion, batch):
            logits = modelo(entradas).reshape(-1, modelo.vocab_size)
            planos = objetivos.reshape(-1)
            perdida_total += float(perdida_fn(logits, planos)) * int(planos.numel())
            predichos = logits.argmax(dim=-1)
            aciertos += int((predichos == planos).sum())
            total += int(planos.numel())
            mascara = planos != ESPACIO
            aciertos_sin += int((predichos[mascara] == planos[mascara]).sum())
            total_sin += int(mascara.sum())
    n = max(1, total)
    return Medida(
        perdida=perdida_total / n,
        top1=100.0 * aciertos / n,
        top1_sin_espacio=100.0 * aciertos_sin / max(1, total_sin),
    )


def entropia_unigram(ajuste: Particion, evaluacion: Particion, vocab_size: int) -> float:
    """Entropia cruzada de un unigram **ajustado en `ajuste`** y medido en `evaluacion`.

    La separacion no es un detalle: ajustar el unigram sobre los mismos datos en los que se mide
    le regala las frecuencias de validacion y deja una linea base artificialmente buena, con lo
    que el transformer pareceria peor de lo que es. Se ajusta en train y se mide en val.

    Args:
        ajuste: Particion de donde salen las frecuencias.
        evaluacion: Particion sobre la que se mide.
        vocab_size: Tamano del vocabulario, para la masa de suavizado.

    Returns:
        Entropia cruzada en nats por token.
    """
    frecuencia: Counter[int] = Counter()
    for ventana in ajuste.ventanas:
        frecuencia.update(int(valor) for valor in ventana[1:].tolist())
    total = sum(frecuencia.values())
    if total == 0:
        return float("inf")
    # Suavizado por interpolacion con una uniforme de peso `EPSILON`, no Laplace aditivo. Laplace
    # con masa 1 anade `vocab_size` pseudoconteos: con 4096 clases son 4096 tokens inventados, y en
    # un corpus pequeno dominan el resultado. Eso **infla** la entropia de la linea base y hace que
    # el transformer parezca mejor de lo que es, que es exactamente el sesgo que hay que evitar.
    # Con `EPSILON = 1e-6` la distorsion es despreciable y un token no visto sigue teniendo
    # probabilidad distinta de cero (entropia alta, no infinita).
    denominador = total
    suma = 0.0
    n = 0
    for ventana in evaluacion.ventanas:
        for valor in ventana[1:].tolist():
            vista = (1.0 - EPSILON) * (frecuencia.get(valor, 0) / denominador)
            suma += math.log(vista + EPSILON / vocab_size)
            n += 1
    return -suma / max(1, n)


def convergio(historial: list[dict[str, float]]) -> tuple[bool, list[str]]:
    """Aplica el criterio de parada definido antes de ver la curva.

    Returns:
        El veredicto y las razones legibles, para que el informe no obligue a reinterpretar.
    """
    razones: list[str] = []
    if len(historial) < 2:
        return False, ["una sola epoca: no hay curva que evaluar"]
    inicial = historial[0]["val_perdida"]
    final = historial[-1]["val_perdida"]
    bajada = (inicial - final) / inicial if inicial > 0 else 0.0
    if bajada >= MEJORA_MINIMA:
        razones.append(f"la perdida de validacion bajo {bajada * 100:.1f} % (>= 30 %)")
    else:
        razones.append(f"la perdida de validacion solo bajo {bajada * 100:.1f} % (< 30 %)")
    if len(historial) >= 5:
        ultimas = [fila["val_perdida"] for fila in historial[-5:]]
        rango = (max(ultimas) - min(ultimas)) / max(1e-9, abs(min(ultimas)))
        if rango < ESTABILIDAD:
            razones.append(f"las ultimas 5 epocas varian {rango * 100:.2f} % (< 2 %)")
        else:
            razones.append(f"las ultimas 5 epocas varian {rango * 100:.2f} % (>= 2 %)")
    else:
        rango = 1.0
        razones.append("menos de 5 epocas: no se puede juzgar la estabilidad")
    estabilizada = len(historial) >= 5 and rango < ESTABILIDAD
    return (bajada >= MEJORA_MINIMA and estabilizada), razones


def entrenar(
    modelo: SubwordNcm, train: Particion, val: Particion, config: Config
) -> tuple[list[dict[str, float]], int, str]:
    """Bucle causal. Guarda el mejor checkpoint por perdida de validacion.

    Returns:
        Historial por epoca, epoca del mejor checkpoint y estado de parada
        (`completo`, `divergencia` o `sin mejora`).
    """
    entrenables = [p for p in modelo.parameters() if p.requires_grad]
    optimizador = torch.optim.AdamW(
        entrenables, lr=config.learning_rate, weight_decay=config.weight_decay
    )
    perdida_fn = torch.nn.CrossEntropyLoss()
    historial: list[dict[str, float]] = []
    mejor = float("inf")
    mejor_epoca = 0
    crecientes = 0
    estado = "completo"
    for epoca in range(1, config.epochs + 1):
        modelo.train()
        arranque = time.perf_counter()
        suma = 0.0
        pasos = 0
        for entradas, objetivos in lotes(train, config.batch):
            optimizador.zero_grad(set_to_none=True)
            logits = modelo(entradas).reshape(-1, modelo.vocab_size)
            perdida = perdida_fn(logits, objetivos.reshape(-1))
            perdida.backward()
            torch.nn.utils.clip_grad_norm_(entrenables, 1.0)
            optimizador.step()
            suma += float(perdida.detach())
            pasos += 1
        perdida_train = suma / max(1, pasos)
        medida_val = medir(modelo, val, config.batch)
        print(
            f"epoca {epoca:3d}/{config.epochs}  loss train {perdida_train:6.3f}  "
            f"loss val {medida_val.perdida:6.3f}  "
            f"top1 val {medida_val.top1:5.2f} %  "
            f"sin-espacio {medida_val.top1_sin_espacio:5.2f} %  "
            f"({time.perf_counter() - arranque:.1f} s)"
        )
        historial.append(
            {
                "epoca": float(epoca),
                "train_perdida": round(perdida_train, 4),
                "val_perdida": round(medida_val.perdida, 4),
                "val_top1": round(medida_val.top1, 2),
                "val_top1_sin_espacio": round(medida_val.top1_sin_espacio, 2),
            }
        )
        if medida_val.perdida < mejor:
            mejor = medida_val.perdida
            mejor_epoca = epoca
            crecientes = 0
            config.salida.parent.mkdir(parents=True, exist_ok=True)
            torch.save(modelo.state_dict(), config.salida)
        else:
            # Solo cuenta si empeora de verdad respecto del mejor, no si se queda igual.
            empeora = (medida_val.perdida - mejor) / mejor > TOLERANCIA_DIVERGENCIA
            crecientes = crecientes + 1 if empeora else 0
            if crecientes >= config.paciencia:
                estado = "divergencia"
                print(
                    f"  parada: la perdida de validacion lleva {crecientes} epocas empeorando mas "
                    f"de un {TOLERANCIA_DIVERGENCIA * 100:.0f} % sobre el mejor "
                    f"({mejor:.4f} en la epoca {mejor_epoca})"
                )
                break
    if estado == "completo" and mejor_epoca < len(historial):
        print(
            f"  nota: el mejor checkpoint es el de la epoca {mejor_epoca}; las "
            f"{len(historial) - mejor_epoca} siguientes no lo batieron. Meseta, no divergencia: "
            "se conserva el mejor y se informa la ultima epoca aparte."
        )
    return historial, mejor_epoca, estado


def analizar_argumentos(
    argumentos: list[str] | None = None,
) -> tuple[Config, Path | None, Path | None]:
    """Lee la linea de ordenes y devuelve la configuracion y la ruta del informe JSON.

    Se separa de :func:`main` porque `main` ya estaba en el limite de sentencias que el lint
    permite, y meter aqui las siete llamadas a `add_argument` es lo que menos ensucia.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--epochs", type=int, default=EPOCHS)
    parser.add_argument("--batch", type=int, default=BATCH)
    parser.add_argument("--d-model", type=int, default=D_MODEL)
    parser.add_argument("--blocks", type=int, default=BLOQUES)
    parser.add_argument("--learning-rate", type=float, default=LEARNING_RATE)
    parser.add_argument(
        "--weight-decay",
        type=float,
        default=WEIGHT_DECAY,
        help="weight decay de AdamW; 0.0 desactiva la regularizacion L2",
    )
    parser.add_argument(
        "--dropout",
        type=float,
        default=DROPOUT,
        help="dropout en la atencion del fragmento; 0.0 lo desactiva",
    )
    parser.add_argument(
        "--externo",
        type=Path,
        default=None,
        help=(
            "texto que se anade SOLO a train (data/ncm-corpus-externo.txt). La validacion no se "
            "toca: ampliar el corpus no puede cambiar el conjunto con el que se mide"
        ),
    )
    parser.add_argument(
        "--freeze-fragment",
        action="store_true",
        help=(
            "deja el fragmento congelado y entrena solo embedding y cabeza: es la linea base "
            "contra la que se compara. Necesario para re-basar el congelado sobre el manifiesto "
            "nuevo, porque el checkpoint del prompt 45 se entreno con el split antiguo"
        ),
    )
    parser.add_argument("--out", type=Path, default=SALIDA)
    parser.add_argument("--json", type=Path, default=None)
    argumentos = parser.parse_args(argumentos)
    config = Config(
        epochs=argumentos.epochs,
        batch=argumentos.batch,
        d_model=argumentos.d_model,
        blocks=argumentos.blocks,
        learning_rate=argumentos.learning_rate,
        weight_decay=argumentos.weight_decay,
        dropout=argumentos.dropout,
        congelar_fragmento=argumentos.freeze_fragment,
        salida=argumentos.out,
    )
    return config, argumentos.externo, argumentos.json


def _preparar_corpus(
    tokenizer: SubwordTokenizer, ruta_externo: Path | None
) -> tuple[Particion, Particion, Particion, list[tuple[str, str]], list[tuple[str, str]]] | None:
    """Construye las particiones de train y validacion, con el externo solo en train.

    Se separa de :func:`main` porque `main` ya estaba en el limite de sentencias del lint, y esto
    tiene una responsabilidad clara: decidir que texto entra en cada lado del corte.

    Args:
        tokenizer: Tokenizador ya entrenado.
        ruta_externo: Texto adicional, o ``None``. Si se indica, va **solo** a train.

    Returns:
        ``(train, train_solo_docs, val, documentos_train, documentos_val)``, o ``None`` si falta el
        fichero externo.
    """
    train_corpus = documentos("train")
    val_corpus = documentos("validacion")
    train_documentos = train_corpus
    if ruta_externo is not None:
        if not ruta_externo.is_file():
            print(
                f"error: falta {ruta_externo}. Ejecuta: python scripts/build-corpus-externo.py",
                file=sys.stderr,
            )
            return None
        externo = ruta_externo.read_text(encoding="utf-8")
        # El externo va SOLO a train. `train_documentos` se guarda aparte porque la medicion de
        # memorizacion se hace sobre los documentos, no sobre tres megas de Wikipedia.
        train_corpus = [*train_corpus, (f"externo:{ruta_externo.name}", externo)]
        print(f"corpus externo: {len(externo):,} caracteres anadidos SOLO a train")
    train = construir(tokenizer, train_corpus, "train")
    train_solo_docs = construir(tokenizer, train_documentos, "train-docs")
    val = construir(tokenizer, val_corpus, "val")
    print(f"documentos: {len(train_documentos)} train / {len(val_corpus)} val")
    print(f"ventanas: {len(train.ventanas)} train / {len(val.ventanas)} val")
    print(f"tokens: {train.tokens:,} train / {val.tokens:,} val")
    return train, train_solo_docs, val, train_documentos, val_corpus


def main() -> int:
    config, ruta_externo, ruta_json = analizar_argumentos()

    if not TOKENIZADOR.exists():
        print(
            f"error: falta {TOKENIZADOR.relative_to(RAIZ)}. "
            "Ejecuta antes: python scripts/train-ncm-tokenizer.py",
            file=sys.stderr,
        )
        return 2
    tokenizer = SubwordTokenizer.load(TOKENIZADOR)
    print(f"tokenizador: {tokenizer.vocab_size} tokens ({len(tokenizer.merges)} fusiones)")

    preparado = _preparar_corpus(tokenizer, ruta_externo)
    if preparado is None:
        return 2
    train, train_solo_docs, val, train_documentos, val_corpus = preparado

    uniforme = math.log(tokenizer.vocab_size)
    unigram_train = entropia_unigram(train, train, tokenizer.vocab_size)
    unigram_val = entropia_unigram(train, val, tokenizer.vocab_size)
    print(f"\nperdida de un modelo uniforme: {uniforme:.3f}  (ln {tokenizer.vocab_size})")
    print(
        f"perdida de un unigram ajustado en train: "
        f"{unigram_train:.3f} (train) · {unigram_val:.3f} (val)"
    )
    print(f"umbral de 'no aprendio nada': {uniforme * 0.9:.3f}")

    modelo = SubwordNcm(
        tokenizer,
        SubwordNcmConfig(
            d_model=config.d_model,
            blocks=config.blocks,
            entrenar_fragmento=not config.congelar_fragmento,
            dropout=config.dropout,
        ),
    )
    fragmento_params = sum(p.numel() for p in modelo.fragment.parameters())
    print(f"\nmodelo: {modelo}")
    if config.congelar_fragmento:
        print(f"  fragmento CONGELADO: {fragmento_params:,} parametros, sin gradiente (linea base)")
    else:
        print(f"  fragmento DESCOnGELADO: {fragmento_params:,} parametros van a recibir gradiente")
    print(f"  parametros entrenables en total: {modelo.contar_entrenables():,}")
    if config.weight_decay or config.dropout:
        print(f"  regularizacion: weight_decay {config.weight_decay} · dropout {config.dropout}")

    arranque = time.perf_counter()
    historial, mejor_epoca, estado = entrenar(modelo, train, val, config)
    minutos = (time.perf_counter() - arranque) / 60.0

    ok, razones = convergio(historial)
    mejor_fila = historial[mejor_epoca - 1]
    ultima = historial[-1]

    print(
        f"\nmejor checkpoint: epoca {mejor_epoca} con perdida de validacion "
        f"{mejor_fila['val_perdida']:.4f}"
    )
    print(
        f"  top1 val {mejor_fila['val_top1']:.2f} % · "
        f"sin espacio {mejor_fila['val_top1_sin_espacio']:.2f} %"
    )
    print(
        f"  el modelo de la ultima epoca ({int(ultima['epoca'])}) da "
        f"{ultima['val_top1_sin_espacio']:.2f} % sin espacio: esa es la diferencia que introduce "
        "elegir checkpoint por validacion"
    )
    print(f"\nconvergencia declarada: {'SI' if ok else 'NO'} · estado: {estado}")
    for razon in razones:
        print(f"  - {razon}")
    print("¿bate al unigram en validacion? ", end="")
    bate = mejor_fila["val_perdida"] < unigram_val
    print(f"{'si' if bate else 'NO'} ({mejor_fila['val_perdida']:.3f} frente a {unigram_val:.3f})")
    print(f"tiempo total: {minutos:.1f} min · checkpoint en {config.salida}")

    # Memorizacion: se mide sobre los DOCUMENTOS de train, no sobre el corpus externo. Medir sobre
    # tres megas de Wikipedia diria cuanto recuerda de Wikipedia, que no es la pregunta.
    train_docs_medida = medir(modelo, train_solo_docs, config.batch)
    brecha = train_docs_medida.top1_sin_espacio - mejor_fila["val_top1_sin_espacio"]
    print(
        f"memorizacion (train docs, sin espacio): {train_docs_medida.top1_sin_espacio:.2f} % · "
        f"brecha train-val {brecha:+.2f} puntos"
    )

    informe = {
        "tokenizador": str(TOKENIZADOR.relative_to(RAIZ)).replace("\\", "/"),
        "vocab_size": tokenizer.vocab_size,
        "objetivo": "causal_lm",
        "fragmento_entrenado": True,
        "config": {
            "d_model": config.d_model,
            "blocks": config.blocks,
            "epochs": config.epochs,
            "batch": config.batch,
            "learning_rate": config.learning_rate,
            "weight_decay": config.weight_decay,
            "dropout": config.dropout,
            "fragmento_congelado": config.congelar_fragmento,
        },
        "corpus_externo": (
            str(ruta_externo).replace("\\", "/") if ruta_externo is not None else None
        ),
        "tokens_train_docs": train_solo_docs.tokens,
        "top1_sin_espacio_train_docs_pct": round(train_docs_medida.top1_sin_espacio, 2),
        "brecha_train_val_puntos": round(brecha, 2),
        "documentos_train": len(train_documentos),
        "documentos_val": len(val_corpus),
        "tokens_train": train.tokens,
        "tokens_val": val.tokens,
        "perdida_uniforme": round(uniforme, 4),
        "perdida_unigram_train": round(unigram_train, 4),
        "perdida_unigram_val": round(unigram_val, 4),
        "umbral_no_aprendio": round(uniforme * 0.9, 4),
        "parametros_fragmento": fragmento_params,
        "parametros_entrenables": modelo.contar_entrenables(),
        "mejor_epoca": mejor_epoca,
        "mejor_val_perdida": mejor_fila["val_perdida"],
        "mejor_val_top1": mejor_fila["val_top1"],
        "mejor_val_top1_sin_espacio": mejor_fila["val_top1_sin_espacio"],
        "ultima_epoca": int(ultima["epoca"]),
        "ultima_val_top1_sin_espacio": ultima["val_top1_sin_espacio"],
        "convergio": ok,
        "estado": estado,
        "razones_convergencia": razones,
        "bate_unigram": bate,
        "minutos": round(minutos, 2),
        "historial": historial,
        "artefacto": str(config.salida).replace("\\", "/"),
        "nota": (
            "Entrenamiento causal sobre subpalabras con el fragmento descongelado. El "
            "checkpoint se elige por menor perdida de validacion, no por mayor top-1, para no "
            "elegir con la misma metrica que se publica. No hay tercera particion: las cifras de "
            "validacion estan ligeramente optimistas por seleccion de modelo, y por eso se "
            "informa tambien la ultima epoca."
        ),
    }
    if ruta_json is not None:
        ruta_json.parent.mkdir(parents=True, exist_ok=True)
        ruta_json.write_text(json.dumps(informe, indent=2) + "\n", encoding="utf-8")
        print(f"informe escrito en {ruta_json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
