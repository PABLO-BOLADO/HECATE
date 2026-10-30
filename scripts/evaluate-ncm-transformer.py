#!/usr/bin/env python3
"""Mide si entrenar el transformer cambia algo, y decide sobre las fases B y C.

Es el ticket 3 del prompt 45. Compara **el mismo modelo** en dos estados —fragmento aleatorio
(prompt 44) y fragmento entrenado (prompt 45)— sobre el mismo texto no visto, y aplica la puerta
que el enunciado fija de antemano:

    top1_sin_espacio >= 15 %  ->  las fases B (draft head) y C (MLA) se pueden implementar
    top1_sin_espacio <  15 %  ->  se bloquean y se documenta por que

El umbral se aplica tal cual. Moverlo despues de ver el resultado convertiria la puerta en una
excusa, y este repositorio ya tiene un caso documentado de criterio envenenado: el 30 % de top-1
bruto que alcanza un predictor constante de espacios.

# Que se mide, y por que no basta con el top-1

* **`top1_sin_espacio`**: la metrica que decide. Quita las posiciones cuyo objetivo es el espacio,
  que son el 35,44 % del corpus y las acierta un predictor constante.
* **`bytes_recuperados`**: la cifra que pide el enunciado, bruta y sin espacio. Se relaciona con el
  top-1 ponderando por longitud de token; el factor «bytes por token» se cancela, asi que no se
  multiplica por el. Ver `hecate.ncm_tokenizer.recuperacion`.
* **`perdida`** (entropia cruzada): la unica cifra continua. Se compara contra el unigram ajustado
  en train y medido en el mismo texto; si el transformer no baja de ahi, no aporta contexto.
* **train frente a val**: la auditoria del prompt 43 midio 93,95 % de memorizacion contra 5,67 % en
  texto no visto. Se informa la brecha para que nadie confunda una cosa con la otra.

# Generacion libre

Se incluye porque el ticket pregunta si la NCM «genera lenguaje». Un modelo puede tener un top-1
decente en profesor forzado y degradarse a los pocos tokens en generacion libre, porque ahi cada
error se alimenta como entrada. Se publica el texto para que la respuesta se pueda leer y no solo
sea un numero.

Uso:
    python scripts/evaluate-ncm-transformer.py
    python scripts/evaluate-ncm-transformer.py --prompts 30 --tokens-generar 40 --json /tmp/e.json
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Final

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "python"))

import torch  # noqa: E402

from hecate.ncm_tokenizer.recuperacion import (  # noqa: E402
    ESPACIO,
    a_texto,
    porcentaje_bytes,
    porcentaje_bytes_sin,
    tabla_bytes,
)
from hecate.ncm_tokenizer.subword import SubwordTokenizer  # noqa: E402
from hecate.ncm_tokenizer.subword_ncm import (  # noqa: E402
    SubwordNcm,
    SubwordNcmConfig,
    ventanas,
)

TOKENIZADOR: Final[Path] = RAIZ / "data" / "ncm-tokenizer-v2" / "subword.json"
CONGELADO: Final[Path] = RAIZ / "data" / "ncm-head-v2.pt"
"""Checkpoint del prompt 44: embedding y cabeza entrenados, fragmento aleatorio."""

ENTRENADO: Final[Path] = RAIZ / "data" / "ncm-transformer-v1.pt"
"""Checkpoint del prompt 45: fragmento descongelado y entrenado."""

UMBRAL: Final[float] = 15.0
"""`top1_sin_espacio` minimo para desbloquear las fases B y C. Fijado en el enunciado."""

D_MODEL: Final[int] = 32
BLOQUES: Final[int] = 4
VENTANA_EVAL: Final[int] = 128
FRACCION_VALIDACION: Final[float] = 0.2


@dataclass(frozen=True, slots=True)
class Medida:
    """Resultado de evaluar un modelo sobre un conjunto."""

    perdida: float
    top1: float
    top1_sin_espacio: float
    bytes_recuperados: float
    bytes_sin_espacio: float
    posiciones: int

    def como_dict(self) -> dict[str, float | int]:
        """Version serializable, con las cifras publicadas redondeadas."""
        return {
            "perdida": round(self.perdida, 4),
            "top1_pct": round(self.top1, 2),
            "top1_sin_espacio_pct": round(self.top1_sin_espacio, 2),
            "bytes_recuperados_pct": round(self.bytes_recuperados, 2),
            "bytes_sin_espacio_pct": round(self.bytes_sin_espacio, 2),
            "posiciones": self.posiciones,
        }


def documentos() -> list[tuple[str, str]]:
    """Los mismos 114 documentos y el mismo corte por documento que el entrenamiento."""
    rutas = [RAIZ / "README.md", *sorted((RAIZ / "docs").rglob("*.md"))]
    return [
        (str(ruta.relative_to(RAIZ)).replace("\\", "/"), ruta.read_text(encoding="utf-8"))
        for ruta in rutas
    ]


def partir(corpus: list[tuple[str, str]]) -> tuple[list, list]:
    """Corte por documento: partir por linea filtraria contexto y la validacion mentiria."""
    corte = max(1, int(len(corpus) * FRACCION_VALIDACION))
    validacion = corpus[:: max(1, len(corpus) // corte)][:corte]
    rutas = {ruta for ruta, _ in validacion}
    return [(ruta, texto) for ruta, texto in corpus if ruta not in rutas], validacion


def pares(
    tokenizer: SubwordTokenizer, textos: list[tuple[str, str]]
) -> list[tuple[torch.Tensor, torch.Tensor]]:
    """Ventanas desplazadas: entrada `[:-1]`, objetivo `[1:]`, que es la tarea causal."""
    resultado: list[tuple[torch.Tensor, torch.Tensor]] = []
    for _, texto in textos:
        resultado.extend(
            (trozo[:-1], trozo[1:])
            for trozo in ventanas(tokenizer.encode(texto), VENTANA_EVAL)
            if trozo.numel() >= 2
        )
    return resultado


def evaluar(
    modelo: SubwordNcm,
    tokenizer: SubwordTokenizer,
    textos: list[tuple[str, str]],
    batch: int = 16,
) -> Medida:
    """Perdida, top-1 y bytes recuperados en una sola pasada sobre `textos`.

    Se recogen las predicciones y se delega el calculo de bytes en `recuperacion`: alli vive la
    unica implementacion de la relacion entre top-1 y bytes, y duplicarla aqui seria la forma mas
    barata de que los dos informes dejaran de ser comparables.
    """
    modelo.eval()
    perdida_fn = torch.nn.CrossEntropyLoss()
    tabla = tabla_bytes(tokenizer)
    pendientes = pares(tokenizer, textos)
    suma_perdida = 0.0
    esperado_total: list[int] = []
    obtenido_total: list[int] = []
    with torch.no_grad():
        for inicio in range(0, len(pendientes), batch):
            grupo = pendientes[inicio : inicio + batch]
            largo = min(entrada.numel() for entrada, _ in grupo)
            entradas = torch.stack([entrada[:largo] for entrada, _ in grupo])
            # `for _, objetivo in grupo` y no `for objetivo, _ in grupo`: lo segundo desempaqueta
            # el PRIMER elemento del par, o sea la entrada, y convierte la tarea causal en la de
            # misma posicion sin que nada falle. Este error estuvo aquí y producía una perdida de
            # 7,0 donde tocaba 4,3; lo delató comparar contra un segundo instrumento escrito aparte.
            objetivos = torch.stack([objetivo[:largo] for _, objetivo in grupo])
            logits = modelo(entradas).reshape(-1, modelo.vocab_size)
            planos = objetivos.reshape(-1)
            suma_perdida += float(perdida_fn(logits, planos)) * int(planos.numel())
            obtenido_total.extend(logits.argmax(dim=-1).tolist())
            esperado_total.extend(planos.tolist())

    pares_ordenados = list(zip(obtenido_total, esperado_total, strict=True))
    posiciones = len(esperado_total)
    aciertos = sum(1 for a, b in pares_ordenados if a == b)
    posiciones_sin = sum(1 for _, b in pares_ordenados if b != ESPACIO)
    aciertos_sin = sum(1 for a, b in pares_ordenados if b != ESPACIO and a == b)
    return Medida(
        perdida=suma_perdida / max(1, posiciones),
        top1=100.0 * aciertos / max(1, posiciones),
        top1_sin_espacio=100.0 * aciertos_sin / max(1, posiciones_sin),
        bytes_recuperados=porcentaje_bytes(obtenido_total, esperado_total, tabla),
        bytes_sin_espacio=porcentaje_bytes_sin(obtenido_total, esperado_total, tabla, ESPACIO),
        posiciones=posiciones,
    )


def entropia_unigram(
    tokenizer: SubwordTokenizer, ajuste: list[tuple[str, str]], textos: list[tuple[str, str]]
) -> float:
    """Entropia cruzada de un unigram ajustado en `ajuste` y medido en `textos`.

    Es la referencia que hay que batir: contar palabras no es modelar contexto. Se ajusta en train
    y se mide en el conjunto evaluado, nunca sobre si mismo, porque ajustar y medir en los mismos
    datos regala las frecuencias y deja una linea base artificialmente buena.
    """
    frecuencia: Counter[int] = Counter()
    for _, texto in ajuste:
        frecuencia.update(tokenizer.encode(texto))
    total = sum(frecuencia.values())
    if total == 0:
        return float("inf")
    denominador = total + tokenizer.vocab_size
    suma = 0.0
    n = 0
    for _, texto in textos:
        for valor in tokenizer.encode(texto):
            suma += math.log((frecuencia.get(valor, 0) + 1.0) / denominador)
            n += 1
    return -suma / max(1, n)


def generacion_libre(
    modelo: SubwordNcm, tokenizer: SubwordTokenizer, texto: str, prefijo: int, generar: int
) -> tuple[str, str]:
    """Continua el texto desde un prefijo y devuelve ``(referencia, generado)``."""
    tabla = tabla_bytes(tokenizer)
    ids = tokenizer.encode(texto)
    if len(ids) < prefijo + generar:
        prefijo = max(1, len(ids) // 4)
        generar = min(generar, max(1, len(ids) - prefijo))
    actual = torch.tensor(ids[:prefijo])
    modelo.eval()
    with torch.no_grad():
        for _ in range(generar):
            siguiente = modelo(actual).argmax(dim=-1)[-1].reshape(1)
            actual = torch.cat([actual, siguiente])
    total = prefijo + generar
    return a_texto(tabla, ids[:total]), a_texto(tabla, actual.tolist())


def cargar(
    tokenizer: SubwordTokenizer, ruta: Path, *, entrenado: bool, d_model: int = D_MODEL
) -> SubwordNcm:
    """Carga un checkpoint en un `SubwordNcm` con la configuracion que le corresponde.

    `d_model` es un argumento y no una constante porque el control de capacidad del prompt 45
    entrena un fragmento de 64 dimensiones, y cargarlo con la configuracion de 32 fallaria al
    copiar el state dict.
    """
    modelo = SubwordNcm(
        tokenizer,
        SubwordNcmConfig(d_model=d_model, blocks=BLOQUES, entrenar_fragmento=entrenado),
    )
    modelo.load_state_dict(torch.load(ruta, weights_only=True))
    return modelo


def analizar_argumentos(argumentos: list[str] | None = None) -> argparse.Namespace:
    """Lee la linea de ordenes. Se separa de `main` para no inflar su numero de sentencias."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prompts", type=int, default=40, help="documentos de validacion")
    parser.add_argument("--tokens-generar", type=int, default=40)
    parser.add_argument(
        "--checkpoint",
        type=Path,
        default=ENTRENADO,
        help="checkpoint entrenado que se compara contra el congelado",
    )
    parser.add_argument(
        "--d-model", type=int, default=D_MODEL, help="dimension del fragmento del checkpoint"
    )
    parser.add_argument("--json", type=Path, default=None)
    return parser.parse_args(argumentos)


def main() -> int:
    argumentos = analizar_argumentos()

    faltan = [r for r in (TOKENIZADOR, CONGELADO, argumentos.checkpoint) if not r.exists()]
    if faltan:
        print(
            "error: faltan artefactos: "
            + ", ".join(str(r.relative_to(RAIZ)) for r in faltan)
            + "\nEjecuta, en este orden:\n"
            "  python scripts/train-ncm-tokenizer.py\n"
            "  python scripts/train-ncm-head-v2.py --epochs 30\n"
            "  python scripts/train-ncm-transformer.py --d-model 32 --epochs 60",
            file=sys.stderr,
        )
        return 2

    tokenizer = SubwordTokenizer.load(TOKENIZADOR)
    train_corpus, val_corpus = partir(documentos())
    val_muestra = val_corpus[: argumentos.prompts]
    print(f"tokenizador: {tokenizer.vocab_size} tokens")
    print(f"evaluacion: {len(val_muestra)} documentos de validacion (no vistos al entrenar)")
    print(f"            {len(train_corpus)} documentos de train, para medir memorizacion\n")

    unigram = entropia_unigram(tokenizer, train_corpus, val_muestra)
    uniforme = math.log(tokenizer.vocab_size)
    print(f"referencias: uniforme {uniforme:.3f} · unigram (train->val) {unigram:.3f}\n")

    filas: dict[str, dict[str, dict[str, float | int]]] = {}
    for nombre, ruta, entrenado, dimension in (
        # El congelado es SIEMPRE el checkpoint del prompt 44, que es de 32 dimensiones. Solo el
        # entrenado cambia de tamano en el control de capacidad.
        ("congelado", CONGELADO, False, D_MODEL),
        ("entrenado", argumentos.checkpoint, True, argumentos.d_model),
    ):
        modelo = cargar(tokenizer, ruta, entrenado=entrenado, d_model=dimension)
        val = evaluar(modelo, tokenizer, val_muestra)
        train = evaluar(modelo, tokenizer, train_corpus)
        filas[nombre] = {"val": val.como_dict(), "train": train.como_dict()}
        print(f"{nombre}:")
        print(
            f"  val   · perdida {val.perdida:6.3f} · top1 {val.top1:5.2f} % · "
            f"sin-espacio {val.top1_sin_espacio:5.2f} % · bytes {val.bytes_recuperados:5.2f} % "
            f"(sin-espacio {val.bytes_sin_espacio:5.2f} %)"
        )
        print(
            f"  train · perdida {train.perdida:6.3f} · top1 {train.top1:5.2f} % · "
            f"sin-espacio {train.top1_sin_espacio:5.2f} %"
        )

    val_congelado = float(filas["congelado"]["val"]["top1_sin_espacio_pct"])
    val_entrenado = float(filas["entrenado"]["val"]["top1_sin_espacio_pct"])
    delta = val_entrenado - val_congelado
    perdida_val = float(filas["entrenado"]["val"]["perdida"])
    brecha = float(filas["entrenado"]["train"]["top1_sin_espacio_pct"]) - val_entrenado

    print("\n" + "=" * 78)
    print("DELTA POR ENTRENAR EL TRANSFORMER (texto no visto, sin espacio)")
    print(
        f"  congelado {val_congelado:5.2f} %  ->  entrenado {val_entrenado:5.2f} %  "
        f"({delta:+.2f} puntos)"
    )
    print(
        f"  perdida de validacion del entrenado: {perdida_val:.3f} "
        f"(unigram {unigram:.3f}, uniforme {uniforme:.3f})"
    )
    print(
        f"  brecha train-val del entrenado: {brecha:+.2f} puntos "
        "(lo que separa memorizar de generalizar)"
    )

    desbloquea = val_entrenado >= UMBRAL
    estado = "SE CUMPLE" if desbloquea else "NO SE CUMPLE"
    print(f"\nPUERTA: top1_sin_espacio >= {UMBRAL:.0f} %  ->  {estado}")
    if desbloquea:
        print("  Fases B (draft head) y C (MLA) desbloqueadas.")
    else:
        print("  Fases B y C BLOQUEADAS. Un draft head sobre una representacion que no predice")
        print("  nada no puede acelerar nada, y una MLA sobre esa misma representacion comprime")
        print("  ruido. Se documenta y no se implementa.")

    referencia, generado = generacion_libre(
        cargar(tokenizer, argumentos.checkpoint, entrenado=True, d_model=argumentos.d_model),
        tokenizer,
        val_corpus[0][1],
        8,
        argumentos.tokens_generar,
    )
    print(
        f"\nGeneracion libre del modelo entrenado (8 de prefijo, "
        f"{argumentos.tokens_generar} generados):"
    )
    print(f"  referencia: {referencia[:160]!r}")
    print(f"  generado:   {generado[:160]!r}")

    informe = {
        "vocab_size": tokenizer.vocab_size,
        "documentos_val": len(val_muestra),
        "perdida_uniforme": round(uniforme, 4),
        "perdida_unigram_train_a_val": round(unigram, 4),
        "medidas": filas,
        "delta_top1_sin_espacio": round(delta, 2),
        "brecha_train_val": round(brecha, 2),
        "umbral": UMBRAL,
        "checkpoint": str(argumentos.checkpoint).replace("\\", "/"),
        "d_model": argumentos.d_model,
        "fases_b_c_desbloqueadas": desbloquea,
        "generacion_libre": {"referencia": referencia[:400], "generado": generado[:400]},
        "nota": (
            "El modelo congelado y el entrenado tienen la misma arquitectura, tokenizador y "
            "particion; la unica variable es si los pesos del fragmento se actualizan. El top-1 "
            "bruto se publica pero no decide: un predictor constante de espacios ronda el 35 % "
            "sin aprender nada."
        ),
    }
    if argumentos.json is not None:
        argumentos.json.parent.mkdir(parents=True, exist_ok=True)
        argumentos.json.write_text(json.dumps(informe, indent=2) + "\n", encoding="utf-8")
        print(f"\ninforme escrito en {argumentos.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
