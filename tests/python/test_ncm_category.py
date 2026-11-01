"""Tests del modelo de entropía por categoría.

# Qué se prueba

1. **La categoría no depende de la máquina**: la misma ruta da la misma categoría con `/` que
   con `\\`.
2. **La mezcla es la identidad en λ = 0**, que es el control del barrido: si no lo fuera, el barrido
   estaría midiendo otra cosa.
3. **La mezcla normaliza**: sigue siendo una distribución después de interpolar.
4. **Ningún símbolo queda con probabilidad cero**, que rompería el codificador aritmético.
5. **La estimación no usa `test`**: es la condición que hace válida la cifra, y es lo único que
   impide que la mejora sea una fuga.
"""

from __future__ import annotations

import json
from pathlib import Path
from types import ModuleType

import pytest

RAIZ = Path(__file__).resolve().parents[2]
MANIFIESTO = RAIZ / "examples" / "ncm-test-manifest.txt"
SPLIT = RAIZ / "examples" / "ncm-corpus-split.json"


def _modulo() -> ModuleType:
    """Importa el módulo del paquete instalado en modo editable."""
    pytest.importorskip("hecate.ncm_entropy.category")
    from hecate.ncm_entropy import category  # noqa: PLC0415

    return category


def _rutas(categoria: ModuleType, rutas: list[str], vocabulario: int = 64) -> object:
    """Estima frecuencias sobre varias rutas que existen de verdad.

    El codificador de mentira devuelve **ids dentro del vocabulario**: los conteos con ids fuera de
    rango se descartan, y un test que los pasara estaría midiendo el descarte, no la mezcla.
    """
    categoria.leer = lambda _ruta: "x"
    return categoria.estimar_frecuencias(
        rutas, lambda _texto: [1 % vocabulario, 2 % vocabulario], vocabulario
    )


def test_la_categoria_sale_de_la_ruta() -> None:
    categoria = _modulo()
    assert categoria.categoria_de("docs/adr/0027-x.md") == "decision"
    assert categoria.categoria_de("docs/audit/goal-audit.md") == "decision"
    assert categoria.categoria_de("docs/benchmarks/coverage.md") == "medicion"
    assert categoria.categoria_de("docs/research/03-x.md") == "medicion"
    assert categoria.categoria_de("docs/operations/volume.md") == "operacion"
    assert categoria.categoria_de("docs/architecture/expert-catalog.md") == "operacion"
    # Lo que no cae en ningún prefijo es prosa: un `.md` suelto en `docs/`.
    assert categoria.categoria_de("docs/telomerase.md") == "prosa"


def test_la_categoria_no_depende_del_separador() -> None:
    # El repositorio se mide en Windows y en Linux. Una ruta con `\` tiene que dar lo mismo que con
    # `/`, o la mitad de las categorías se caerían a `prosa` en una de las dos plataformas y la
    # cifra no sería la misma.
    categoria = _modulo()
    for ruta in ["docs/adr/0018-x.md", "docs/benchmarks/netem.md", "docs/telomerase.md"]:
        assert categoria.categoria_de(ruta) == categoria.categoria_de(ruta.replace("/", "\\"))


def test_la_mezcla_es_la_identidad_en_lambda_cero() -> None:
    # Es el control del barrido. Si λ = 0 no devolviera exactamente la misma lista, la columna
    # «modelo único» no sería el modelo único.
    categoria = _modulo()
    frecuencias = _rutas(categoria, ["docs/adr/0027-x.md"])
    originales = [0.1, 0.2, 0.3, 0.4]
    assert categoria.mezclar_con_categoria(originales, "decision", frecuencias, 0.0) is originales


def test_la_mezcla_sigue_sumando_uno() -> None:
    categoria = _modulo()
    frecuencias = _rutas(categoria, ["docs/adr/0027-x.md"], vocabulario=4)
    originales = [0.1, 0.2, 0.3, 0.4]
    for lam in (0.02, 0.05, 0.10, 0.20, 1.0):
        mezcladas = categoria.mezclar_con_categoria(originales, "decision", frecuencias, lam)
        assert sum(mezcladas) == pytest.approx(1.0, abs=1e-9), f"λ={lam} desnormaliza"


def test_la_distribucion_de_la_categoria_suma_uno_sobre_el_vocabulario() -> None:
    # Lo destapó un test de la mezcla que sumaba 0,995: si el conteo incluye ids fuera del
    # vocabulario, la masa normalizadora se reparte sólo entre los que caben y la distribución
    # pierde el resto. El aritmético asume una distribución; una que suma 0,75 no lo es.
    categoria = _modulo()
    categoria.leer = lambda _ruta: "x"
    # `9` está fuera de un vocabulario de 4 y tiene que descartarse.
    frecuencias = categoria.estimar_frecuencias(
        ["docs/adr/0027-x.md"], lambda _texto: [0, 1, 2, 3, 9], vocabulario=4
    )
    total = sum(frecuencias.probabilidad("decision", token) for token in range(4))
    assert total == pytest.approx(1.0, abs=1e-9)
    assert frecuencias.masa_total("decision") == 4, "el id 9 no puede contarse"


def test_ningun_simbolo_queda_a_cero() -> None:
    # El codificador aritmético no puede codificar un símbolo con probabilidad cero. Con el uniforme
    # de peso ínfimo, ni siquiera un símbolo que la categoría no ha visto nunca vale cero.
    categoria = _modulo()
    frecuencias = _rutas(categoria, ["docs/adr/0027-x.md"], vocabulario=64)
    for token in range(64):
        assert frecuencias.probabilidad("decision", token) > 0.0


def test_una_categoria_desconocida_devuelve_uniforme() -> None:
    # Si `test` trae una categoría que no apareció en `train`, la mezcla degenera en el modelo
    # único. Devolver uniforme lo dice sin romper la aritmética.
    categoria = _modulo()
    frecuencias = _rutas(categoria, ["docs/adr/0027-x.md"], vocabulario=8)
    assert frecuencias.probabilidad("inexistente", 3) == pytest.approx(1.0 / 8)
    assert frecuencias.masa_total("inexistente") == 0


def test_un_lambda_fuera_de_rango_es_un_error() -> None:
    categoria = _modulo()
    frecuencias = _rutas(categoria, ["docs/adr/0027-x.md"])
    for lam in (-0.1, 1.1):
        with pytest.raises(ValueError):
            categoria.mezclar_con_categoria([0.5, 0.5], "decision", frecuencias, lam)


# ------------------------------------------------------------------------------------------------
# La condición que hace válida la cifra: `test` no entra en la estimación.
# ------------------------------------------------------------------------------------------------


def _rutas_del_manifiesto() -> set[str]:
    lineas = MANIFIESTO.read_text(encoding="utf-8").splitlines()
    return {linea.strip() for linea in lineas if linea.strip() and not linea.startswith("#")}


def test_el_manifiesto_y_el_split_de_test_coinciden() -> None:
    # El script estima con `train` del split y codifica con el manifiesto. Si los dos conjuntos no
    # fueran el mismo test, la condición «no se cuenta lo que se codifica» dejaría de estar probada.
    split = json.loads(SPLIT.read_text(encoding="utf-8"))
    en_split = {str(item["ruta"]) for item in split["test"]}
    assert _rutas_del_manifiesto() == en_split


def test_ninguna_ruta_del_manifiesto_esta_en_train() -> None:
    # La fuga que hay que impedir: contar las subpalabras del documento que se va a codificar.
    split = json.loads(SPLIT.read_text(encoding="utf-8"))
    train = {str(item["ruta"]) for item in split["train"]}
    assert _rutas_del_manifiesto() & train == set()


def test_estimar_solo_cuenta_las_rutas_que_recibe() -> None:
    # El instrumento no decide qué es train: lo decide quien lo llama. Este test fija que no añade
    # documentos por su cuenta, que es cómo una fuga aparecería sin que nadie la escribiera.
    categoria = _modulo()
    categoria.leer = lambda _ruta: "x"
    solo_una = categoria.estimar_frecuencias(
        ["docs/adr/0027-x.md"], lambda _texto: [7], vocabulario=16
    )
    assert solo_una.masa_total("decision") == 1
    assert solo_una.masa_total("medicion") == 0


def test_todas_las_categorias_del_manifiesto_tienen_masa_en_train() -> None:
    # Una categoría sin masa en `train` degeneraría en uniforme y su columna sería el modelo único
    # disfrazado. Se comprueba con el split real, no con un corpus de mentira.
    categoria = _modulo()
    split = json.loads(SPLIT.read_text(encoding="utf-8"))
    train = [str(item["ruta"]) for item in split["train"]]

    def encode(texto: str) -> list[int]:
        return [abs(hash(palabra)) % 4096 for palabra in texto.split()]

    frecuencias = categoria.estimar_frecuencias(train, encode, vocabulario=4096)
    categorias_del_test = {categoria.categoria_de(ruta) for ruta in _rutas_del_manifiesto()}
    for una in categorias_del_test:
        assert frecuencias.masa_total(una) > 0, f"la categoría {una} no tiene masa en train"


# ------------------------------------------------------------------------------------------------
# La cifra publicada coincide con lo medido
# ------------------------------------------------------------------------------------------------

MEDICION = RAIZ / "examples" / "ncm-entropy-category.json"
INFORME = RAIZ / "docs" / "benchmarks" / "ncm-entropy-category.md"


def test_la_medicion_declara_el_manifiesto_y_cubre_lo_congelado() -> None:
    datos = json.loads(MEDICION.read_text(encoding="utf-8"))
    assert datos["manifiesto"] == "examples/ncm-test-manifest.txt"
    lineas = MANIFIESTO.read_text(encoding="utf-8").splitlines()
    congeladas = {linea.strip() for linea in lineas if linea.strip() and not linea.startswith("#")}
    medidas = sum(datos["por_categoria"][categoria]["docs"] for categoria in datos["por_categoria"])
    assert int(medidas) == len(congeladas)


def test_el_informe_publica_la_mejora_que_dice_el_json() -> None:
    datos = json.loads(MEDICION.read_text(encoding="utf-8"))
    texto = INFORME.read_text(encoding="utf-8")
    publicada = f"+{datos['mejor_mejora_pct']:.2f} %".replace(".", ",")
    assert publicada in texto, (
        f"el JSON dice {publicada} y el informe no lo menciona: re-mide y actualiza los dos"
    )


def test_el_veredicto_del_informe_coincide_con_el_numero() -> None:
    # Si la mejora pasara del 10 %, el informe tendría que dejar de decir «falsada».
    datos = json.loads(MEDICION.read_text(encoding="utf-8"))
    texto = INFORME.read_text(encoding="utf-8")
    if datos["mejor_mejora_pct"] >= 10.0:
        assert "no se cumple" not in texto
    else:
        assert "no se cumple" in texto


def test_la_curva_tiene_maximo_interior_y_no_en_un_extremo() -> None:
    # Lo que hace que la hipótesis sea falsa de forma interesante: si la categoría fuera señal
    # real, añadir más peso mejoraría de forma monótona hasta λ = 1. Una joroba con máximo en el
    # interior dice que a partir de ahí el prior estorba.
    datos = json.loads(MEDICION.read_text(encoding="utf-8"))
    totales = datos["totales"]
    lambdas = [str(x) for x in datos["lambdas"]]
    mejor = min(lambdas, key=lambda lam: totales[lam])
    assert mejor not in {lambdas[0], lambdas[-1]}, (
        f"el máximo está en un extremo ({mejor}): la conclusión del informe cambiaría"
    )
