"""Entrena la cabeza de códigos de la NCM sobre texto del propio repositorio.

Qué hace, en orden:

1. Lee un corpus de texto (por defecto este `README.md`).
2. Lo convierte en tramas con `NcmTokenizer.text_to_frames`.
3. Pasa las tramas por `FrameProjection` y por `NcmLayerFragment` para obtener activaciones.
4. Toma como objetivo los códigos que el tokenizador calcula en forma cerrada
   (`encode_frames`).
5. Entrena `NcmCodeHead` con entropía cruzada y **mide la precisión sobre tramas que no vio**.

# Por qué la partición es lo único que hace el número interpretable

Entrenar y evaluar sobre las mismas tramas mide la capacidad de memorizar 2 000 puntos con una
capa de 2 400 parámetros: sale cerca del 100 % y no dice nada. Un 100 % así sería exactamente el
tipo de cifra que este repositorio evita publicar. Aquí el corte es **temporal**: las primeras
tramas entrenan, las últimas validan. Eso mide si la cabeza aprendió la geometría del libro de
códigos o sólo memorizó posiciones.

# Qué se puede y qué no se puede concluir

* **Se puede** concluir si el código de cuantización es recuperable linealmente de la activación
  del fragmento, y con qué precisión, sobre texto no visto.
* **No se puede** concluir que esto sea la NCM del paper: no hay libros con granularidad distinta
  por nivel, ni *nested dropout*, ni predicción condicionada entre niveles.
* **No se puede** comparar con el tokenizador como si fuera una alternativa: el tokenizador da el
  código exacto en forma cerrada. Esto es un predictor aproximado, útil para generar desde
  activaciones donde el tokenizador no tiene nada que decir.

Uso:

```bash
python scripts/train_ncm_head.py --epochs 40
python scripts/train_ncm_head.py --corpus README.md --head-out /tmp/head.pt
```
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Final

import torch
from torch import Tensor, nn

from hecate.ncm_tokenizer.tokenizer_wrapper import NcmTokenizer, TokenizerConfig
from hecate.ncm_transformer.layer_fragment import (
    DTYPE,
    CodeHeadConfig,
    FragmentConfig,
    FrameProjection,
    NcmCodeHead,
    NcmLayerFragment,
)

ROOT: Final[Path] = Path(__file__).resolve().parent.parent
"""Raíz del repositorio, para que el script funcione desde cualquier directorio."""

DEFAULT_CORPUS: Final[Path] = ROOT / "README.md"
"""Corpus por defecto: la documentación del proyecto, que es texto real y estable."""

CHUNK_TOKENS: Final[int] = 128
"""Tramas por ventana.

El fragmento aplica atención causal, que es `O(n²)`: con las 2 000 tramas del README de una sola
pasada serían 4 millones de entradas por cabeza y capa. Trocear en ventanas de 128 mantiene el
coste lineal en el número de ventanas y además se parece a cómo se ejecuta un transformer real.
"""


@dataclass(frozen=True, slots=True)
class Dataset:
    """Activaciones y códigos objetivo, ya alineados trama a trama."""

    activations: Tensor
    """``[N, d_model]``: salida del fragmento."""

    codes: Tensor
    """``[N, num_stages]``: códigos del tokenizador para la misma trama."""

    @property
    def size(self) -> int:
        """Número de tramas."""
        return int(self.activations.shape[0])

    def split(self, train_fraction: float) -> tuple[Dataset, Dataset]:
        """Parte en entrenamiento y validación **por orden temporal**.

        Args:
            train_fraction: Fracción inicial que va a entrenamiento, en ``(0, 1)``.

        Returns:
            ``(entreno, validacion)``.

        Raises:
            ValueError: Si la fracción deja alguna parte vacía.
        """
        cut = int(self.size * train_fraction)
        if cut <= 0 or cut >= self.size:
            raise ValueError(f"la partición deja una parte vacía: {cut} de {self.size}")
        return (
            Dataset(self.activations[:cut], self.codes[:cut]),
            Dataset(self.activations[cut:], self.codes[cut:]),
        )


@dataclass(frozen=True, slots=True)
class TrainReport:
    """Resultado de un entrenamiento, con lo que se puede y lo que no se puede afirmar."""

    epochs: int
    train_size: int
    validation_size: int
    first_loss: float
    last_loss: float
    train_accuracy: list[float]
    validation_accuracy: list[float]
    chance: float

    def to_dict(self) -> dict[str, object]:
        """Serializa el informe a JSON plano."""
        return {
            "epochs": self.epochs,
            "train_size": self.train_size,
            "validation_size": self.validation_size,
            "first_loss": self.first_loss,
            "last_loss": self.last_loss,
            "train_accuracy": self.train_accuracy,
            "validation_accuracy": self.validation_accuracy,
            "chance": self.chance,
        }

    @property
    def improved(self) -> bool:
        """`True` si la pérdida bajó, que es la condición mínima de haber aprendido algo."""
        return self.last_loss < self.first_loss

    @property
    def beats_chance_by(self) -> float:
        """Cuánto supera la precisión de validación final al azar, en múltiplos."""
        return self.validation_accuracy[-1] / self.chance if self.chance else 0.0


def build_dataset(
    text: str,
    tokenizer: NcmTokenizer,
    fragment: NcmLayerFragment,
    projection: FrameProjection,
    *,
    chunk: int = CHUNK_TOKENS,
) -> Dataset:
    """Convierte texto en pares (activación, códigos) alineados trama a trama.

    Args:
        text: Corpus de entrada.
        tokenizer: Tokenizador que produce los objetivos.
        fragment: Fragmento que produce las activaciones.
        projection: Puente ``frame_dim → d_model``.
        chunk: Tramas por ventana.

    Returns:
        El dataset completo, en el orden del texto.

    Raises:
        ValueError: Si el texto no produce ninguna trama.
    """
    frames = tokenizer.text_to_frames(text)
    if frames.shape[0] == 0:
        raise ValueError("el corpus no produce tramas")
    codes = tokenizer.encode_frames(frames)
    activations: list[Tensor] = []
    for start in range(0, frames.shape[0], chunk):
        window = frames[start : start + chunk]
        if window.shape[0] == 0:
            continue
        activations.append(fragment(projection(window)))
    if not activations:
        raise ValueError("el corpus no produce ninguna ventana de activaciones")
    return Dataset(torch.cat(activations, dim=0), codes)


def accuracy(head: NcmCodeHead, data: Dataset) -> list[float]:
    """Precisión por nivel sobre un conjunto, sin gradientes.

    Returns:
        Una lista de ``num_stages`` valores en ``[0, 1]``.
    """
    predicted = head.predict(data.activations)
    matches = (predicted == data.codes).to(DTYPE)
    return [float(matches[:, stage].mean()) for stage in range(data.codes.shape[1])]


def train_head(
    head: NcmCodeHead,
    train_data: Dataset,
    validation_data: Dataset,
    *,
    epochs: int = 40,
    learning_rate: float = 1e-2,
    seed: int = 7,
) -> TrainReport:
    """Entrena la cabeza con entropía cruzada y devuelve el informe de la curva.

    Args:
        head: Cabeza a entrenar.
        train_data: Partición de entrenamiento.
        validation_data: Partición de validación (nunca se usa para actualizar pesos).
        epochs: Pasadas completas.
        learning_rate: Tasa de AdamW.
        seed: Semilla de la permutación de lotes.

    Returns:
        El informe con la pérdida y las precisiones por época.

    Raises:
        ValueError: Si ``epochs`` no es positivo.
    """
    if epochs <= 0:
        raise ValueError("epochs debe ser positivo")
    generator = torch.Generator().manual_seed(seed)
    optimizer = torch.optim.AdamW(head.parameters(), lr=learning_rate, weight_decay=0.0)
    loss_fn = nn.CrossEntropyLoss()
    # Los objetivos tienen forma [N, stages]; CrossEntropyLoss espera [N, clases] por llamada,
    # así que cada nivel se trata como una clasificación y se promedian.
    losses: list[float] = []
    train_accuracy: list[float] = []
    validation_accuracy: list[float] = []
    head.train()
    batch = 64
    for _epoch in range(epochs):
        order = torch.randperm(train_data.size, generator=generator)
        epoch_loss = 0.0
        batches = 0
        for start in range(0, train_data.size, batch):
            index = order[start : start + batch]
            logits = head(train_data.activations[index])
            targets = train_data.codes[index]
            loss = (
                sum(
                    loss_fn(logits[:, stage, :], targets[:, stage])
                    for stage in range(targets.shape[1])
                )
                / targets.shape[1]
            )
            optimizer.zero_grad(set_to_none=True)
            loss.backward()  # type: ignore[no-untyped-call]
            optimizer.step()
            epoch_loss += float(loss.detach())
            batches += 1
        losses.append(epoch_loss / max(batches, 1))
        train_accuracy.append(sum(accuracy(head, train_data)) / train_data.codes.shape[1])
        validation_accuracy.append(
            sum(accuracy(head, validation_data)) / validation_data.codes.shape[1]
        )
    head.eval()
    return TrainReport(
        epochs=epochs,
        train_size=train_data.size,
        validation_size=validation_data.size,
        first_loss=losses[0],
        last_loss=losses[-1],
        train_accuracy=train_accuracy,
        validation_accuracy=validation_accuracy,
        chance=1.0 / head.codebook_size,
    )


def build(
    corpus: Path = DEFAULT_CORPUS,
    train_fraction: float = 0.8,
    fragment_layers: int = 2,
) -> tuple[NcmCodeHead, Dataset, Dataset, NcmTokenizer, FrameProjection]:
    """Prepara tokenizador, fragmento, proyección, dataset y cabeza.

    Returns:
        ``(cabeza, entreno, validación, tokenizador, proyección)``.
    """
    tokenizer = NcmTokenizer(TokenizerConfig())
    fragment = NcmLayerFragment(FragmentConfig(layer_end=fragment_layers))
    projection = FrameProjection(tokenizer.frame_dim, fragment.d_model)
    text = corpus.read_text(encoding="utf-8")
    dataset = build_dataset(text, tokenizer, fragment, projection)
    train_data, validation_data = dataset.split(train_fraction)
    head = NcmCodeHead(
        CodeHeadConfig(
            d_model=fragment.d_model,
            codebook_size=tokenizer.config.codebook_size,
            num_stages=tokenizer.config.num_stages,
        )
    )
    return head, train_data, validation_data, tokenizer, projection


def main(argv: list[str] | None = None) -> int:
    """Punto de entrada de línea de órdenes."""
    # La consola de Windows en cp1252 no sabe escribir «→» ni «×», y este informe los usa. Se
    # fuerza UTF-8 en la salida en vez de renunciar a los símbolos: el mensaje de error que
    # saldría si no es un `UnicodeEncodeError` a mitad del informe, que además se lleva por
    # delante las líneas ya calculadas.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", type=Path, default=DEFAULT_CORPUS)
    parser.add_argument("--epochs", type=int, default=40)
    parser.add_argument("--learning-rate", type=float, default=1e-2)
    parser.add_argument("--train-fraction", type=float, default=0.8)
    parser.add_argument("--layers", type=int, default=2, help="capas del fragmento")
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument(
        "--head-out",
        type=Path,
        default=None,
        help="si se indica, guarda la cabeza entrenada en esa ruta",
    )
    parser.add_argument("--json", action="store_true", help="imprime el informe como JSON")
    args = parser.parse_args(argv)

    random.seed(args.seed)
    torch.manual_seed(args.seed)
    head, train_data, validation_data, tokenizer, _projection = build(
        args.corpus, args.train_fraction, args.layers
    )
    report = train_head(
        head,
        train_data,
        validation_data,
        epochs=args.epochs,
        learning_rate=args.learning_rate,
        seed=args.seed,
    )
    if args.head_out is not None:
        args.head_out.parent.mkdir(parents=True, exist_ok=True)
        head.save(args.head_out)

    if args.json:
        print(json.dumps(report.to_dict(), indent=2, ensure_ascii=False))
        return 0

    print(f"corpus              {args.corpus}")
    print(f"tramas              {train_data.size + validation_data.size}")
    print(f"  entrenamiento     {train_data.size}")
    print(f"  validación        {validation_data.size}")
    print(f"épocas              {report.epochs}")
    print(f"pérdida             {report.first_loss:.4f} → {report.last_loss:.4f}")
    print(f"precisión azar      {report.chance:.4f}  (1/{tokenizer.config.codebook_size})")
    per_level = accuracy(head, validation_data)
    for stage, value in enumerate(per_level):
        print(f"  nivel {stage + 1} validación {value:.4f}")
    print(f"precisión entreno   {report.train_accuracy[-1]:.4f}")
    print(f"precisión validación {report.validation_accuracy[-1]:.4f}")
    print(f"veces el azar       {report.beats_chance_by:.2f}x")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
