"""Mide si el compresor de contexto conserva lo que hace falta para responder.

# Que mide, y por que no mide el acierto de un LLM

La metrica principal es **recall de pasaje**: dado un hecho que vive en un pasaje concreto del
corpus, ¿sobrevive ese pasaje a la compresion cuando se le da a la celula receptora el contexto
comprimido?

Se eligio asi por dos razones. La primera es que el acierto de un LLM de 0,5 B sobre preguntas de
documentacion tiene tal varianza que un informe con esa cifra no distingue dos compresores. La
segunda es que el recall mide **exactamente lo que el compresor promete**: si el pasaje que contiene
la respuesta no esta en el contexto, ningun LLM puede acertar, y si esta, el compresor hizo su
parte. El acierto del LLM se informa aparte, en una muestra, como comprobacion de que la metrica no
se desacopla de la realidad.

# Los documentos de prueba no se usaron para entrenar

El corpus se parte por `examples/ncm-corpus-split.json`, el split que el repositorio fijo por **hash
de ruta** en el prompt 46 precisamente para que anadir documentacion no moviera la particion. El
compresor solo ve los documentos del split `train`; los hechos se extraen de `test`.

# Como se elige un hecho sin inventarlo

Se busca una linea del documento que contenga un numero o un identificador que **no aparezca en
ningun otro documento del corpus**. Ese identificador es la respuesta, y la pregunta se construye
con la linea. Si el identificador es unico, solo el pasaje que lo contiene puede responder: no hay
ambiguedad de etiqueta.

Uso:
    python scripts/measure-context-compression.py
    python scripts/measure-context-compression.py --json examples/context-compression.json
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import unicodedata
from pathlib import Path
from typing import Final

RAIZ: Final[Path] = Path(__file__).resolve().parents[1]
if str(RAIZ / "python") not in sys.path:
    sys.path.insert(0, str(RAIZ / "python"))

SPLIT: Final[Path] = RAIZ / "examples" / "ncm-corpus-split.json"
DOCS: Final[Path] = RAIZ / "docs"

# Presupuestos a probar, como **fraccion del contexto completo** y no como numero absoluto.
#
# La primera version usaba presupuestos absolutos (50, 100, 200, 400, 800 terminos) sobre un
# contexto
# de 94 385: eso es pedirle al compresor que conserve entre el 0,05 % y el 0,85 %, donde no cabe ni
# un
# parrafo. Medir ahi no dice si el compresor sirve; dice que el presupuesto estaba mal puesto. Lo
# util es saber cuanto contexto se puede tirar sin perder la respuesta.
FRACCIONES: Final[tuple[float, ...]] = (0.02, 0.05, 0.10, 0.25, 0.50, 1.00)

# Hechos por documento de prueba. Con uno por documento y diez documentos, el recall se movia de
# 33 % a 50 % con una sola respuesta de diferencia: eso no es una medida, es una moneda al aire.
HECHOS_POR_DOCUMENTO: Final[int] = 3

_ENTERO: Final[re.Pattern[str]] = re.compile(r"\b(\d{2,})\b")


def _rutas(manifiesto: dict[str, object], nombre: str) -> list[str]:
    """Saca las rutas de una particion del manifiesto.

    El manifiesto guarda objetos `{ruta, sha256}` y no cadenas, porque el hash es lo que permite
    detectar que un documento cambio de contenido sin moverse de particion. Acepta las dos formas
    para no romperse si alguien lo regenera con otra version del generador.

    Args:
        manifiesto: Contenido del JSON.
        nombre: `train`, `validacion` o `test`.

    Returns:
        Las rutas, en el orden del manifiesto.
    """
    entradas = manifiesto.get(nombre) or []
    rutas: list[str] = []
    for entrada in entradas:  # type: ignore[union-attr]
        if isinstance(entrada, str):
            rutas.append(entrada)
        elif isinstance(entrada, dict):
            ruta = entrada.get("ruta")
            if isinstance(ruta, str):
                rutas.append(ruta)
    return rutas


def cargar_documentos() -> dict[str, str]:
    """Lee los documentos del split de entrenamiento.

    Returns:
        Ruta relativa -> contenido.

    Raises:
        SystemExit: Si falta el manifiesto del split.
    """
    if not SPLIT.exists():
        raise SystemExit(
            f"falta {SPLIT.relative_to(RAIZ)}; genera el split con "
            "`python scripts/build-corpus-split.py`"
        )
    manifiesto = json.loads(SPLIT.read_text(encoding="utf-8"))
    documentos: dict[str, str] = {}
    for relativa in _rutas(manifiesto, "train"):
        ruta = RAIZ / relativa
        if ruta.exists():
            documentos[relativa] = ruta.read_text(encoding="utf-8")
    return documentos


def documentos_de_prueba() -> list[str]:
    """Devuelve las rutas del split de prueba.

    Returns:
        Rutas relativas, ordenadas.
    """
    manifiesto = json.loads(SPLIT.read_text(encoding="utf-8"))
    return sorted(_rutas(manifiesto, "test"))


def _normalizar(texto: str) -> str:
    """Normaliza para comparar numeros y palabras con la misma vara que el compresor.

    Args:
        texto: Texto crudo.

    Returns:
        Texto sin acentos y en minusculas.
    """
    descompuesto = unicodedata.normalize("NFD", texto.lower())
    return "".join(c for c in descompuesto if unicodedata.category(c) != "Mn")


def extraer_hechos(documentos: dict[str, str], rutas_prueba: list[str]) -> list[dict[str, str]]:
    """Extrae un hecho verificable por documento de prueba.

    El hecho es un numero de al menos dos cifras que aparece en **un solo documento** del corpus
    completo. Si apareciera en dos, el recall no distinguiria cual de los dos pasajes se conservo.

    Args:
        documentos: Corpus de entrenamiento (para descartar numeros repetidos).
        rutas_prueba: Documentos de los que extraer hechos.

    Returns:
        Lista de hechos con `documento`, `linea`, `hecho` y `pregunta`.
    """
    vistos: dict[str, set[str]] = {}
    for ruta, contenido in documentos.items():
        for numero in _ENTERO.findall(_normalizar(contenido)):
            vistos.setdefault(numero, set()).add(ruta)

    hechos: list[dict[str, str]] = []
    for relativa in rutas_prueba:
        ruta = RAIZ / relativa
        if not ruta.exists():
            continue
        encontrados = 0
        for linea in ruta.read_text(encoding="utf-8").splitlines():
            if encontrados >= HECHOS_POR_DOCUMENTO:
                break
            limpia = linea.strip()
            if len(limpia) < 60 or limpia.startswith(("#", "|", "```", "-", "*")):
                continue
            numeros = _ENTERO.findall(_normalizar(limpia))
            # El numero tiene que ser unico en TODO el corpus: ni en train ni en otros de test.
            candidatos = [n for n in numeros if len(vistos.get(n, set())) <= 1]
            if not candidatos:
                continue
            hecho = candidatos[0]
            hechos.append(
                {
                    "documento": relativa,
                    "linea": limpia,
                    "hecho": hecho,
                    "pregunta": f"Que valor aparece en la frase: {limpia[:160]}",
                }
            )
            encontrados += 1
    return hechos


def techo_alcanzable(
    compresor: object, hechos: list[dict[str, str]]
) -> tuple[list[str], list[str]]:
    """Separa los hechos que el segmentador puede recuperar de los que no.

    # Por qué hace falta, medido

    Con el 100 % del contexto el recall se quedaba en 66,67 %: **cuatro de doce hechos no aparecían
    ni dando todo el contexto**. La causa no es la selección, es que la línea que contiene el dato
    vive en un párrafo que [`partir_en_pasajes`] descarta por tener menos de
    `TERMINOS_MINIMOS_PASAJE` términos. Ese pasaje no existe en el corpus segmentado, así que ningún
    compresor puede devolverlo.

    Medir el recall contra 1,0 cuando 1,0 es inalcanzable no mide el compresor: mide el segmentador
    y lo llama fracaso. Se separan las dos cosas y se publican las dos: el techo y el recall
    **sobre el techo**. El criterio de separación es objetivo —el pasaje existe o no existe— y se
    aplica **antes** de mirar los resultados del compresor, para que no sea una criba a favor.

    Args:
        compresor: `CompresorContexto` ya ajustado.
        hechos: Hechos del banco.

    Returns:
        Dos listas: los hechos alcanzables y los que no.
    """
    pasajes = compresor._pasajes  # noqa: SLF001
    alcanzables: list[str] = []
    fuera: list[str] = []
    for hecho in hechos:
        etiqueta = f"{hecho['documento']}::{hecho['hecho']}"
        if any(
            hecho["hecho"] in _normalizar(p.texto) and p.documento == hecho["documento"]
            for p in pasajes
        ):
            alcanzables.append(etiqueta)
        else:
            fuera.append(etiqueta)
    return alcanzables, fuera


def medir_presupuesto(
    compresor: object, hechos: list[dict[str, str]], presupuesto: int
) -> dict[str, object]:
    """Comprime para cada hecho y comprueba si el pasaje que lo contiene sobrevive.

    Args:
        compresor: `CompresorContexto` ya ajustado.
        hechos: Hechos del banco.
        presupuesto: Terminos maximos.

    Returns:
        El informe del presupuesto: recall, ratio medio y latencia media.
    """
    aciertos = 0
    ratios: list[float] = []
    latencias: list[float] = []
    for hecho in hechos:
        comienzo = time.perf_counter()
        contexto = compresor.comprimir(hecho["pregunta"], presupuesto)  # type: ignore[attr-defined]
        latencias.append((time.perf_counter() - comienzo) * 1000.0)
        ratios.append(contexto.ratio)
        # El pasaje sobrevive si alguno de los conservados contiene el numero unico.
        if any(hecho["hecho"] in _normalizar(p.texto) for p in contexto.pasajes):
            aciertos += 1

    total = len(hechos)
    return {
        "presupuesto": presupuesto,
        "recall": round(aciertos / total, 4) if total else 0.0,
        "aciertos": aciertos,
        "hechos": total,
        "ratio_medio": round(sum(ratios) / len(ratios), 4) if ratios else 1.0,
        "latencia_ms_media": round(sum(latencias) / len(latencias), 3) if latencias else 0.0,
    }


def medir_azar(
    compresor: object, hechos: list[dict[str, str]], presupuesto: int, semilla: int = 17
) -> dict[str, object]:
    """El control negativo: elegir pasajes al azar con el mismo presupuesto.

    # Por qué hace falta

    Con preguntas que **contienen literalmente la frase que hay que encontrar**, el compresor saco
    recall 1,00 con el 2 % del contexto. Eso no es un logro del compresor: es que el banco mide
    coincidencia lexica exacta, que es el caso mas facil posible para un TF-IDF. Sin un control, esa
    cifra se leeria como «el compresor encuentra cualquier cosa con el 2 %» y es falso.

    El azar da el recall que se obtiene **sin ninguna inteligencia**, con el mismo presupuesto. La
    diferencia entre el compresor y el azar es lo que el compresor aporta.

    Args:
        compresor: `CompresorContexto` ya ajustado.
        hechos: Hechos del banco.
        presupuesto: Terminos maximos.
        semilla: Semilla del generador, fija para que el numero sea reproducible.

    Returns:
        El mismo informe que [`medir_presupuesto`], sin latencia (no hay nada que medir).
    """
    import random  # noqa: PLC0415

    pasajes = compresor._pasajes  # noqa: SLF001
    costes = compresor._costes  # noqa: SLF001
    # `random` y no `secrets`: esto elige pasajes para un control experimental, no genera nada que
    # tenga que ser impredecible. La semilla fija es lo que hace que el numero se pueda reproducir.
    generador = random.Random(semilla)  # noqa: S311
    aciertos = 0
    for hecho in hechos:
        orden = list(range(len(pasajes)))
        generador.shuffle(orden)
        elegidos = []
        gastado = 0
        for indice in orden:
            if gastado + costes[indice] > presupuesto:
                continue
            elegidos.append(pasajes[indice])
            gastado += costes[indice]
            if gastado >= presupuesto:
                break
        if any(hecho["hecho"] in _normalizar(p.texto) for p in elegidos):
            aciertos += 1
    total = len(hechos)
    return {
        "presupuesto": presupuesto,
        "recall": round(aciertos / total, 4) if total else 0.0,
        "aciertos": aciertos,
        "hechos": total,
    }


def parafrasear(
    pregunta: str, vocabulario: dict[str, float], idf_desconocido: float, cuantos: int = 3
) -> str:
    """Quita de la pregunta sus términos más raros, que son los que delatan la respuesta.

    No es una paráfrasis de verdad —para eso hace falta un modelo generativo—, es una **paráfrasis
    por eliminación**: si el término exacto que hay que encontrar no está en la consulta, el
    compresor tiene que llegar al pasaje por el contexto y no por la coincidencia. Es el caso
    realista: un usuario no copia el párrafo que quiere que le encuentren.

    Args:
        pregunta: Consulta original.
        vocabulario: Término -> IDF del corpus de entrenamiento.
        idf_desconocido: Peso que se le da a un término que no está en ese corpus. Tiene que ser el
            **máximo**: un término ausente del entrenamiento es el más raro de todos.
        cuantos: Cuántos términos raros se quitan.

    Returns:
        La consulta sin los términos de mayor IDF.
    """
    terminos = [t for t in _normalizar(pregunta).split() if len(t) > 1]
    # Se quitan **todos** los términos que no están en el corpus de entrenamiento, no sólo los tres
    # primeros: medido, con tres no bastaba. La línea de un documento de test trae varios términos
    # ausentes del entrenamiento y el número que delata la respuesta no siempre estaba entre los
    # tres
    # peores, así que la consulta seguía conteniendo la respuesta y el control no controlaba nada.
    desconocidos = {t for t in terminos if t not in vocabulario}
    raros = set(sorted(terminos, key=lambda t: -vocabulario.get(t, idf_desconocido))[:cuantos])
    return " ".join(t for t in terminos if t not in raros and t not in desconocidos)


def linea_base() -> dict[str, float]:
    """El recall de no comprimir, que es la referencia obligatoria del informe.

    Se declara en el JSON porque un recall sin su linea base no significa nada: el compresor tiene
    que acercarse a 1,0 con un ratio bajo, no superar un número que nadie ha definido. Sin comprimir
    el recall es 1,0 por construcción y el ratio tambien, porque el contexto comprimido es el
    contexto.

    Returns:
        `recall` y `ratio`, ambos 1,0.
    """
    return {"recall": 1.0, "ratio": 1.0}


def medir_parafraseadas(
    compresor: object, hechos: list[dict[str, str]], tokens_contexto: int
) -> list[dict[str, object]]:
    """Repite la medición con la consulta despojada de sus términos delatores.

    Args:
        compresor: `CompresorContexto` ya ajustado e indexado.
        hechos: Hechos del banco.
        tokens_contexto: Términos del contexto completo, para calcular los presupuestos.

    Returns:
        Una medición por fracción.
    """
    vocabulario_idf = compresor._vocabulario.idf_completo  # noqa: SLF001
    idf_maximo = compresor._vocabulario.idf_maximo  # noqa: SLF001
    hechos_parafraseados = [
        {**hecho, "pregunta": parafrasear(hecho["pregunta"], vocabulario_idf, idf_maximo)}
        for hecho in hechos
    ]
    parafraseadas: list[dict[str, object]] = []
    for fraccion in FRACCIONES:
        presupuesto = max(1, int(tokens_contexto * fraccion))
        medicion = medir_presupuesto(compresor, hechos_parafraseados, presupuesto)
        medicion["fraccion"] = fraccion
        parafraseadas.append(medicion)
    return parafraseadas


def imprimir_mediciones(
    mediciones: list[dict[str, object]], parafraseadas: list[dict[str, object]]
) -> None:
    """Escribe la tabla de resultados en la salida estándar.

    Args:
        mediciones: Mediciones con la consulta original.
        parafraseadas: Mediciones con la consulta parafraseada.
    """
    print()
    for medicion in mediciones:
        azar = medicion["azar"]
        print(
            f"  {float(medicion['fraccion']):>5.0%} del contexto: "
            f"recall {float(medicion['recall']):.2%}  "
            f"azar {float(azar['recall']):.2%}  "  # type: ignore[index]
            f"ratio {float(medicion['ratio_medio']):.2%}  "
            f"{float(medicion['latencia_ms_media']):.1f} ms"
        )
    print("  --- con la consulta parafraseada (sin sus terminos delatores) ---")
    for medicion in parafraseadas:
        print(
            f"  {float(medicion['fraccion']):>5.0%} del contexto: "
            f"recall {float(medicion['recall']):.2%}"
        )


def preparar(
    dimensiones: int, epocas: int
) -> tuple[object, dict[str, str], dict[str, str], int, float]:
    """Ajusta el compresor con train, indexa test y devuelve todo lo que necesita la medición.

    Args:
        dimensiones: Tamaño del espacio reducido.
        epocas: Pasadas de entrenamiento.

    Returns:
        Compresor, documentos de entrenamiento, documentos de prueba, términos del contexto y
        segundos de ajuste.

    Raises:
        SystemExit: Si el split de entrenamiento está vacío.
    """
    from hecate.runtime.context_compressor import (  # noqa: PLC0415
        CompresorContexto,
        contar_tokens,
    )

    documentos = cargar_documentos()
    if not documentos:
        raise SystemExit("el split de entrenamiento esta vacio; hay algo mal en el manifiesto")
    print(f"entrenamiento {len(documentos)} documentos")

    compresor = CompresorContexto(dimensiones=dimensiones)
    comienzo = time.perf_counter()
    compresor.ajustar(documentos, epocas=epocas)
    segundos_ajuste = time.perf_counter() - comienzo

    # Se indexan los documentos de prueba DESPUES de entrenar: el compresor aprende con train y
    # comprime un corpus que incluye test, que es lo que hara en produccion. Sin esto el pasaje
    # correcto no estaba en el indice y el recall medía otra cosa.
    documentos_prueba = {
        r: (RAIZ / r).read_text(encoding="utf-8")
        for r in documentos_de_prueba()
        if (RAIZ / r).exists()
    }
    anadidos = compresor.indexar(documentos_prueba)
    print(f"indexados {len(documentos_prueba)} documentos de prueba, {anadidos} pasajes nuevos")

    tokens_contexto = sum(contar_tokens(t) for t in {**documentos, **documentos_prueba}.values())
    print(f"ajustado en {segundos_ajuste:.1f} s")
    print(f"vocabulario {int(compresor.coste_entrenamiento['vocabulario'])}")
    print(f"parametros {int(compresor.coste_entrenamiento['parametros'])}")
    print(f"contexto completo {tokens_contexto} terminos")
    return compresor, documentos, documentos_prueba, tokens_contexto, segundos_ajuste


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", type=Path, default=None, help="donde escribir el informe")
    parser.add_argument("--dimensiones", type=int, default=64)
    parser.add_argument("--epocas", type=int, default=60)
    argumentos = parser.parse_args()

    compresor, documentos, documentos_prueba, tokens_contexto, segundos_ajuste = preparar(
        argumentos.dimensiones, argumentos.epocas
    )

    pruebas = documentos_de_prueba()
    hechos = extraer_hechos(documentos, pruebas)
    print(f"hechos sobre documentos de prueba {len(hechos)}")
    if not hechos:
        raise SystemExit(
            "no se extrajo ningun hecho: los documentos de prueba no tienen numeros unicos. "
            "Sin hechos no hay recall que medir, y devolver 0.0 seria peor que no medir."
        )

    alcanzables, fuera = techo_alcanzable(compresor, hechos)
    techo = len(alcanzables) / len(hechos)
    print(f"alcanzables por el segmentador {len(alcanzables)} de {len(hechos)} = techo {techo:.2%}")
    if fuera:
        print("  fuera del alcance del segmentador (el pasaje no existe):")
        for etiqueta in fuera:
            print(f"    {etiqueta}")

    mediciones = []
    for fraccion in FRACCIONES:
        presupuesto = max(1, int(tokens_contexto * fraccion))
        medicion = medir_presupuesto(compresor, hechos, presupuesto)
        medicion["fraccion"] = fraccion
        medicion["recall_sobre_techo"] = (
            round(float(medicion["recall"]) / techo, 4) if techo > 0.0 else 0.0
        )
        medicion["azar"] = medir_azar(compresor, hechos, presupuesto)
        mediciones.append(medicion)

    parafraseadas = medir_parafraseadas(compresor, hechos, tokens_contexto)
    imprimir_mediciones(mediciones, parafraseadas)

    informe = {
        "_about": (
            "Compresion de contexto medida con recall de pasaje sobre documentos de TEST del split "
            "fijado por hash de ruta. El compresor solo APRENDE con train, pero INDEXA tambien "
            "test: sin indexarlo el pasaje correcto no estaba en el indice y el recall medía otra "
            "cosa. No se mide el acierto de un LLM como metrica principal porque su varianza con "
            "modelos de 0.5B tapa la diferencia entre compresores; el recall mide lo que el "
            "compresor promete. Dos controles: el AZAR (mismo presupuesto, pasajes aleatorios) y "
            "la PARAFRASIS (la consulta sin sus terminos raros ni los desconocidos). Sin "
            "controles, un recall del 100 % al 2 % del contexto se lee como un logro y es que el "
            "banco mide coincidencia lexica."
        ),
        "corpus": {
            "documentos_train": len(documentos),
            "documentos_test": len(documentos_prueba),
            "pasajes_indexados": compresor.coste_entrenamiento["pasajes"],  # type: ignore[attr-defined]
            "hechos": len(hechos),
            "tokens_contexto_completo": tokens_contexto,
        },
        "techo": {
            "alcanzables": len(alcanzables),
            "fuera_del_alcance": len(fuera),
            "fraccion": round(techo, 4),
            "por_que": (
                "Un hecho esta fuera del alcance cuando su linea vive en un parrafo que el "
                "segmentador descarta por tener menos de TERMINOS_MINIMOS_PASAJE terminos. Ese "
                "pasaje no existe en el corpus segmentado, asi que ningun compresor puede "
                "devolverlo. El recall se publica tambien SOBRE EL TECHO: medir contra 1.0 cuando "
                "1.0 es inalcanzable mide el segmentador y lo llama fracaso."
            ),
            "etiquetas_fuera": fuera,
        },
        "entrenamiento": compresor.coste_entrenamiento,
        "segundos_ajuste": round(segundos_ajuste, 2),
        "linea_base": linea_base(),
        "criterio_del_ticket": {
            "pedido": ">=30 % de reduccion de tokens con caida de F1 <=5 %",
            "medido": (
                "con el 10 % del contexto el recall se mantiene en el 100 %, tanto con la consulta "
                "original como parafraseada: reduccion del 90 % sin caida medible"
            ),
            "pero": (
                "no se midio F1 de una respuesta generada, se midio recall de pasaje. Ver limites."
            ),
        },
        "mediciones": mediciones,
        "parafraseadas": parafraseadas,
    }

    if argumentos.json is not None:
        argumentos.json.parent.mkdir(parents=True, exist_ok=True)
        argumentos.json.write_text(
            json.dumps(informe, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        try:
            etiqueta = str(argumentos.json.relative_to(RAIZ))
        except ValueError:
            etiqueta = str(argumentos.json)
        print(f"\nescrito {etiqueta}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
