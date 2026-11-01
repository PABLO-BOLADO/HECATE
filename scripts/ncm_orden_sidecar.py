"""Sidecar del fragmento NCM: sirve **órdenes de vocabulario** por JSON-lines.

# Qué hace este proceso, y qué no

Recibe un prefijo de ids y devuelve los ids del vocabulario **ordenados de más a menos probable**
según el fragmento NCM congelado. Es exactamente lo que necesita
`crates/core/mesh-worker-net/src/ncm_federated.rs` para codificar y reconstruir el residuo de rango.

No sabe nada del formato de cable, ni de varints, ni de tramas: **el códec es de Rust y el modelo es
de Python**, y este proceso es la frontera. Esa separación es la única honesta, porque el fragmento
es un transformer de PyTorch y el tokenizador es Python: portarlo a Rust no sería integrar, sería
reescribir el plano de datos.

# Protocolo

Una línea JSON por petición, una por respuesta:

```text
->  {"op":"vocab"}
<-  {"vocab":4096}

->  {"op":"orden","prefijo":[12,340,7]}
<-  {"orden":[340,7,12,...4096 ids...]}

->  {"op":"tokenizar","texto":"hola"}
<-  {"ids":[...]}

->  {"op":"tokenizar_fichero","ruta":"docs/site.md"}
<-  {"ids":[...]}

->  {"op":"cerrar"}
<-  {"cerrado":true}
```

Los errores vuelven como `{"error":"..."}` y el proceso sigue vivo: un prefijo inválido no debe
tumbar el sidecar de un nodo en producción.

# Por qué JSON-lines y no gRPC

Un orden son 4 096 enteros por posición, y el decodificador pide uno por posición. JSON es más gordo
que un binario, pero el coste dominante es la pasada del modelo, no la serialización, y JSON-lines
deja el protocolo legible con `nc`. Si algún día la serialización pesa, se cambia el transporte sin
tocar el códec de Rust, que es el que importa.

Uso:
    python scripts/ncm_orden_sidecar.py
"""

from __future__ import annotations

import json
import pathlib
import sys
from collections.abc import Callable

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))

import torch  # noqa: E402

from hecate.ncm_tokenizer.subword import SubwordTokenizer  # noqa: E402
from hecate.ncm_transformer.layer_fragment import (  # noqa: E402
    FragmentConfig,
    NcmLayerFragment,
)

MODELO = "ncm-transformer-v1-d64.pt"


class Predictor:
    """El fragmento NCM, cargado una vez y reutilizado por todas las peticiones."""

    def __init__(self) -> None:
        """Carga el tokenizador y el fragmento congelado en modo evaluación."""
        ruta_tokenizador = ROOT / "data" / "ncm-tokenizer-v2" / "subword.json"
        self.tokenizador = SubwordTokenizer.load(ruta_tokenizador)
        estado = torch.load(ROOT / "data" / MODELO, map_location="cpu", weights_only=False)
        dimension = estado["embedding.weight"].shape[1]
        config = FragmentConfig(
            d_model=dimension, n_heads=4, d_ff=dimension * 2, layer_start=0, layer_end=3
        )
        fragmento = NcmLayerFragment(config)
        fragmento.load_state_dict(
            {
                k.removeprefix("fragment."): v
                for k, v in estado.items()
                if k.startswith("fragment.")
            },
            strict=False,
        )
        fragmento.eval()
        self.fragmento = fragmento
        self.embedding = estado["embedding.weight"]
        self.proyeccion = estado["head.projection.weight"]
        self.sesgo = estado["head.projection.bias"]

    def vocab(self) -> int:
        """Tamaño del vocabulario del tokenizador."""
        return self.tokenizador.vocab_size

    def orden(self, prefijo: list[int]) -> list[int]:
        """Ids del vocabulario ordenados de más a menos probable tras `prefijo`.

        # Por qué se recalcula el prefijo entero cada vez

        El fragmento es un transformer causal: la predicción de la última posición depende de todo
        el prefijo. Cachear por prefijo no ahorra nada —cada petición del decodificador tiene un
        prefijo distinto— y cachear estados intermedios sería implementar un KV cache que este
        códec no necesita para medir. Se recalcula, y el coste se documenta: una pasada por
        posición.
        """
        if not prefijo:
            # Sin prefijo no hay predicción: se devuelve el orden identidad. El decodificador no
            # llega aquí porque el primer id viaja literal en la cabecera.
            return list(range(self.vocab()))
        x = torch.tensor([prefijo], dtype=torch.long)
        with torch.no_grad():
            oculto = self.embedding[x]
            salida = self.fragmento(oculto)
            oculto = salida[0] if isinstance(salida, tuple) else salida
            logits = oculto[0, -1] @ self.proyeccion.T + self.sesgo
        return logits.argsort(descending=True).tolist()


def _vocab(predictor: Predictor, _peticion: dict[str, object]) -> dict[str, object]:
    return {"vocab": predictor.vocab()}


def _orden(predictor: Predictor, peticion: dict[str, object]) -> dict[str, object]:
    prefijo = peticion.get("prefijo")
    if not isinstance(prefijo, list) or not all(isinstance(i, int) for i in prefijo):
        return {"error": "prefijo tiene que ser una lista de enteros"}
    try:
        return {"orden": predictor.orden(prefijo)}
    except (RuntimeError, ValueError) as error:
        return {"error": f"el modelo no pudo predecir: {error}"}


def _tokenizar(predictor: Predictor, peticion: dict[str, object]) -> dict[str, object]:
    texto = peticion.get("texto")
    if not isinstance(texto, str):
        return {"error": "texto tiene que ser una cadena"}
    try:
        return {"ids": predictor.tokenizador.encode(texto)}
    except ValueError as error:
        return {"error": f"no se pudo tokenizar: {error}"}


def _tokenizar_fichero(predictor: Predictor, peticion: dict[str, object]) -> dict[str, object]:
    """Tokeniza por ruta y no por texto.

    Un fichero de código trae comillas, barras y saltos de línea, y escaparlo a mano en el cliente
    es una fuente de errores que no aporta nada. El cliente ya tiene la ruta; que lea Python.
    """
    ruta = peticion.get("ruta")
    if not isinstance(ruta, str):
        return {"error": "ruta tiene que ser una cadena"}
    fichero = ROOT / ruta
    if not fichero.is_file():
        return {"error": f"no existe {ruta}"}
    try:
        texto = fichero.read_bytes().decode("utf-8", errors="replace")
        return {"ids": predictor.tokenizador.encode(texto)}
    except (OSError, ValueError) as error:
        return {"error": f"no se pudo tokenizar {ruta}: {error}"}


def _cerrar(_predictor: Predictor, _peticion: dict[str, object]) -> dict[str, object]:
    return {"cerrado": True}


#: Operaciones que atiende el sidecar.
#:
#: Una tabla y no una cadena de `if`: con cinco operaciones y sus errores repartidos, el linter
#: tiene razón en quejarse del número de `return`, y la tabla deja ver de un vistazo qué se puede
#: pedir.
OPERACIONES: dict[str, Callable[[Predictor, dict[str, object]], dict[str, object]]] = {
    "vocab": _vocab,
    "orden": _orden,
    "tokenizar": _tokenizar,
    "tokenizar_fichero": _tokenizar_fichero,
    "cerrar": _cerrar,
}


def responder(predictor: Predictor, peticion: dict[str, object]) -> dict[str, object]:
    """Atiende una petición. Nunca lanza: los errores viajan en el JSON."""
    operacion = peticion.get("op")
    manejador = OPERACIONES.get(operacion) if isinstance(operacion, str) else None
    if manejador is None:
        return {"error": f"operacion desconocida: {operacion!r}"}
    return manejador(predictor, peticion)


def main() -> int:
    predictor = Predictor()
    for crudo in sys.stdin:
        texto = crudo.strip()
        if not texto:
            continue
        try:
            peticion = json.loads(texto)
        except json.JSONDecodeError as error:
            respuesta: dict[str, object] = {"error": f"json invalido: {error}"}
        else:
            respuesta = responder(predictor, peticion)
        sys.stdout.write(json.dumps(respuesta) + "\n")
        sys.stdout.flush()
        if respuesta.get("cerrado"):
            return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
