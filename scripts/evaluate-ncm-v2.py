#!/usr/bin/env python3
"""Evalua la NCM v2 sobre texto no visto y comprueba la relacion entre top-1 y bytes recuperados.

Es el ticket 6 del prompt 44. El prompt pedia confirmar que

    bytes_recovered ~= top1_accuracy x 3,23

y esa formula es **falsa**. Si `top1=100 %` diera `100 x 3,23 = 323 %` de bytes recuperados, que no
significa nada. La relacion correcta, que se mide aqui, es

    bytes_recuperados_% = sum(L_i * acierto_i) / sum(L_i) ~= top1 * E[L | acierto] / E[L]

es decir: **el porcentaje de bytes recuperados es aproximadamente el top-1**, ponderado por la
longitud de cada token. El factor 3,23 (bytes por token) esta en el numerador y en el denominador a
la vez, asi que se cancela. Multiplicarlo seria contar dos veces.

Se miden dos regimenes, porque miden cosas distintas:

* **Profesor forzado**: se le da el token correcto en cada paso y se mira si acierta el siguiente.
  Es el top-1, y es lo que decide.
* **Generacion libre**: se le deja continuar desde un prefijo. Un error arrastra a los siguientes,
  asi que sale peor. Se publica para no dar a entender que el modelo continua texto solo.

Uso:
    python scripts/evaluate-ncm-v2.py
    python scripts/evaluate-ncm-v2.py --prompts 30 --tokens-generar 40
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "python"))

import torch  # noqa: E402

from hecate.ncm_tokenizer.subword import SubwordTokenizer  # noqa: E402
from hecate.ncm_tokenizer.subword_ncm import SubwordNcm, SubwordNcmConfig  # noqa: E402

TOKENIZADOR = RAIZ / "data" / "ncm-tokenizer-v2" / "subword.json"
CHECKPOINT = RAIZ / "data" / "ncm-head-v2.pt"
"""Los dos artefactos los generan los scripts de entrenamiento y no se versionan."""

FACTOR_DEL_PROMPT: float = 3.23
"""El multiplicador que el ticket 6 pedia confirmar. Se mide para demostrar que no aplica."""


@dataclass(frozen=True, slots=True)
class Muestra:
    """Un trozo de texto no visto y sus ids de referencia."""

    ruta: str
    ids: tuple[int, ...]


def tabla_bytes(tokenizer: SubwordTokenizer) -> list[bytes]:
    """Tabla id -> bytes. Se necesita para contar **bytes** y no tokens."""
    tabla: list[bytes] = []
    for value in range(tokenizer.vocab_size):
        if value < 256:
            tabla.append(bytes([value]))
        else:
            izquierda, derecha = tokenizer.merges[value - 256]
            tabla.append(izquierda + derecha)
    return tabla


def a_texto(tabla: list[bytes], ids: list[int]) -> str:
    return b"".join(tabla[i] for i in ids if 0 <= i < len(tabla)).decode("utf-8", errors="replace")


def documentos_validacion(fraccion: float = 0.2) -> list[tuple[str, str]]:
    """Mismos documentos y mismo corte que el entrenamiento, para no evaluar en lo entrenado."""
    rutas = [RAIZ / "README.md", *sorted((RAIZ / "docs").rglob("*.md"))]
    corpus = [
        (str(ruta.relative_to(RAIZ)).replace("\\", "/"), ruta.read_text(encoding="utf-8"))
        for ruta in rutas
    ]
    corte = max(1, int(len(corpus) * fraccion))
    return corpus[:: max(1, len(corpus) // corte)][:corte]


def recoger(tokenizer: SubwordTokenizer, cuantas: int, largo: int) -> list[Muestra]:
    """Un trozo de cada documento de validacion, saltando los demasiado cortos."""
    resultado: list[Muestra] = []
    for ruta, texto in documentos_validacion():
        ids = tokenizer.encode(texto)
        if len(ids) < largo + 1:
            continue
        resultado.append(Muestra(ruta=ruta, ids=tuple(ids[:largo])))
        if len(resultado) >= cuantas:
            break
    return resultado


def porcentaje_bytes(obtenido: list[int], esperado: list[int], tabla: list[bytes]) -> float:
    """Porcentaje de **bytes** de la referencia que aparecen en el candidato.

    Se alinea **por token**, no byte a byte: un token de más desplazaría todo el texto y la
    comparación diría que no se ha acertado nada cuando sí.

    La relación con el top-1 es ``sum(L_i * acierto_i) / sum(L_i)``, es decir el top-1 ponderado
    por la longitud de cada token. El factor «bytes por token» está en el numerador y en el
    denominador a la vez, así que **se cancela**: multiplicar el top-1 por esa media daría
    porcentajes por encima del 100 %, que es lo que el ticket 6 pedía «confirmar» y es falso.

    Args:
        obtenido: Ids predichos.
        esperado: Ids de referencia.
        tabla: Tabla id -> bytes.

    Returns:
        Porcentaje en ``[0, 100]``.
    """
    bytes_ref = sum(len(tabla[i]) for i in esperado)
    bytes_ok = sum(
        len(tabla[esperado[i]]) for i in range(len(esperado)) if obtenido[i] == esperado[i]
    )
    return 100.0 * bytes_ok / max(1, bytes_ref)


def profesor_forzado(
    modelo: SubwordNcm, tabla: list[bytes], muestra: Muestra
) -> tuple[float, float, str, str]:
    """Top-1 y bytes recuperados con el token correcto disponible en cada paso.

    Returns:
        ``(bytes_pct, top1_pct, referencia, prediccion)``.
    """
    ids = torch.tensor(muestra.ids)
    entradas, objetivo = ids[:-1], ids[1:]
    modelo.eval()
    with torch.no_grad():
        predichos = modelo(entradas).argmax(dim=-1)

    esperado = objetivo.tolist()
    obtenido = predichos.tolist()
    aciertos = sum(1 for a, b in zip(obtenido, esperado, strict=True) if a == b)
    top1_pct = 100.0 * aciertos / max(1, len(esperado))
    return (
        porcentaje_bytes(obtenido, esperado, tabla),
        top1_pct,
        a_texto(tabla, esperado),
        a_texto(tabla, obtenido),
    )


def generacion_libre(
    modelo: SubwordNcm, tabla: list[bytes], muestra: Muestra, prefijo: int, generar: int
) -> tuple[str, str]:
    """Continua el texto autoregresivamente y devuelve ``(referencia, generado)``."""
    actual = torch.tensor(muestra.ids[:prefijo])
    modelo.eval()
    with torch.no_grad():
        for _ in range(generar):
            siguiente = modelo(actual).argmax(dim=-1)[-1].reshape(1)
            actual = torch.cat([actual, siguiente])
    total = prefijo + generar
    return a_texto(tabla, list(muestra.ids[:total])), a_texto(tabla, actual.tolist())


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prompts", type=int, default=40)
    parser.add_argument("--tokens", type=int, default=120, help="longitud de cada muestra")
    parser.add_argument("--tokens-generar", type=int, default=30)
    parser.add_argument("--json", type=Path, default=None)
    argumentos = parser.parse_args()

    if not TOKENIZADOR.exists() or not CHECKPOINT.exists():
        print(
            "error: faltan los artefactos. Ejecuta, en este orden:\n"
            "  python scripts/train-ncm-tokenizer.py\n"
            "  python scripts/train-ncm-head-v2.py --epochs 30",
            file=sys.stderr,
        )
        return 2

    tokenizer = SubwordTokenizer.load(TOKENIZADOR)
    modelo = SubwordNcm(tokenizer, SubwordNcmConfig(d_model=32, blocks=4))
    modelo.load_state_dict(torch.load(CHECKPOINT, weights_only=True))
    tabla = tabla_bytes(tokenizer)
    print(f"modelo cargado: {modelo}")

    conjunto = recoger(tokenizer, argumentos.prompts, argumentos.tokens)
    if not conjunto:
        print("error: no hay documentos de validacion suficientemente largos", file=sys.stderr)
        return 1
    print(f"muestras: {len(conjunto)} documentos · {argumentos.tokens} tokens cada una\n")

    filas: list[dict[str, object]] = []
    for muestra in conjunto:
        bytes_pct, top1_pct, _, _ = profesor_forzado(modelo, tabla, muestra)
        filas.append({"ruta": muestra.ruta, "top1": top1_pct, "bytes": bytes_pct})

    media_top1 = sum(float(f["top1"]) for f in filas) / len(filas)
    media_bytes = sum(float(f["bytes"]) for f in filas) / len(filas)
    ratio = media_bytes / media_top1 if media_top1 else 0.0

    print(f"{'documento':<40} {'top-1':>8} {'bytes rec.':>11}")
    for fila in filas[:10]:
        print(
            f"{str(fila['ruta'])[:40]:<40} {float(fila['top1']):7.2f}% "
            f"{float(fila['bytes']):10.2f}%"
        )
    if len(filas) > 10:
        print(f"... {len(filas) - 10} documentos mas")
    print(f"\nmedia: top-1 {media_top1:.2f} % · bytes recuperados {media_bytes:.2f} %")
    print(f"relacion bytes/top-1: {ratio:.3f}")

    bytes_por_token = sum(len(tabla[i]) for m in conjunto for i in m.ids) / sum(
        len(m.ids) for m in conjunto
    )
    print(
        f"\nEl ticket 6 decia bytes ~= top1 x {FACTOR_DEL_PROMPT}. "
        f"Medido: bytes ~= top1 x {ratio:.3f}."
    )
    print(
        f"  El factor es bytes por token ({bytes_por_token:.2f} medido) y esta en el numerador y\n"
        "  en el denominador, asi que se cancela. Multiplicar daria "
        f"{media_top1 * FACTOR_DEL_PROMPT:.1f} %, que no cabe en un porcentaje."
    )

    referencia, generado = generacion_libre(
        modelo, tabla, conjunto[0], prefijo=8, generar=argumentos.tokens_generar
    )
    print(f"\nGeneracion libre (8 tokens de prefijo, {argumentos.tokens_generar} generados):")
    print(f"  referencia: {referencia[:150]!r}")
    print(f"  generado:   {generado[:150]!r}")

    print(
        f"\n¿llega al 30 % de bytes recuperados? {'si' if media_bytes >= 30.0 else 'NO'} "
        f"({media_bytes:.2f} %)"
    )
    print(
        "  La cifra que no se puede enganar es la de 'sin espacio' del informe de entrenamiento;\n"
        "  aqui se publica la bruta porque es la que pedia el ticket."
    )

    informe = {
        "muestras": len(conjunto),
        "tokens_por_muestra": argumentos.tokens,
        "top1_medio_pct": round(media_top1, 2),
        "bytes_recuperados_medio_pct": round(media_bytes, 2),
        "relacion_bytes_top1": round(ratio, 3),
        "bytes_por_token_medido": round(bytes_por_token, 3),
        "factor_del_prompt": FACTOR_DEL_PROMPT,
        "formula_del_prompt_es_falsa": True,
        "llega_al_30_pct": media_bytes >= 30.0,
        "por_documento": [
            {
                "ruta": str(f["ruta"]),
                "top1": round(float(f["top1"]), 2),
                "bytes": round(float(f["bytes"]), 2),
            }
            for f in filas
        ],
    }
    if argumentos.json is not None:
        argumentos.json.parent.mkdir(parents=True, exist_ok=True)
        argumentos.json.write_text(json.dumps(informe, indent=2) + "\n", encoding="utf-8")
        print(f"informe escrito en {argumentos.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
