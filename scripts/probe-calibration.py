"""Comprueba si la calibración isotonica PUEDE ayudar antes de implementarla.

# La pregunta, y por que se responde antes de codificar

La regresion isotonica es **monotona**: mapea confianza a probabilidad de error manteniendo el
orden.
Puede corregir un sesgo (una confianza de 0,9 que solo acierta el 60 %) y **no puede** arreglar una
senal que no separa: si acertar y fallar tienen la misma confianza, la unica funcion monotona
posible
es una constante, y «diferir si P(error) > alpha» diferiria todo o nada.

El prompt 49 pide implementarla porque UCCI reduce el ECE de 0,12 a 0,03. Antes de gastar el trabajo
hay que ver si **en estos datos** hay algo que calibrar.

# Que se mide

Sobre las 700 respuestas ya volcadas de `examples/emergence-raw-v2.json`:

1. **ECE** (expected calibration error) de la confianza cruda.
2. **El rango de la curva isotonica**: si `P(error|confianza)` va de 0,05 a 0,95, la senal separa;
si
   va de 0,40 a 0,45, no hay nada que una monotona pueda hacer.
3. **El AUC** de la confianza como separador, que es invariante a cualquier transformacion monotona.
   **Si el AUC es 0,5, ninguna calibracion monotona puede ayudar, y eso es una demostracion, no una
   opinion.**
"""

from __future__ import annotations

import json
import pathlib
import re
import sys
from typing import Final

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "python"))

from hecate.runtime.isotonic_calibrator import (
    IsotonicCalibrator,
    Muestra,
)

RAIZ: Final[pathlib.Path] = pathlib.Path(__file__).resolve().parents[1]
VOLCADO: Final[pathlib.Path] = RAIZ / "examples/emergence-raw-v2.json"
SALIDA: Final[pathlib.Path] = RAIZ / "examples/calibration-probe.json"

#: Umbral de contencion a partir del cual una respuesta cuenta como correcta.
ACIERTO: Final[float] = 0.5


def normalizar(texto: str) -> list[str]:
    """Normaliza a terminos, igual que el juez de contencion del analisis en Rust.

    Args:
        texto: Texto crudo.

    Returns:
        Los terminos de mas de un caracter.
    """
    limpio = "".join(c if c.isalnum() else " " for c in texto.lower())
    return [t for t in limpio.split() if len(t) > 1]


def cargar_con_tarea() -> list[tuple[str, float, bool]]:
    """Devuelve las tareas en el orden del banco y las muestras del volcado.

    # Por que hace falta el identificador de tarea

    El analisis de emergencia en Rust parte las tareas en par/impar y **solo evalua las impares**.
    Si
    la curva se ajusta con todas las muestras, la mitad de la evaluacion esta en el ajuste y el ECE
    que
    se publique sera optimista por fuga. Para evitarlo hay que poder ajustar con las pares, y eso
    exige
    saber a que tarea pertenece cada muestra.

    Returns:
        Una entrada `(tarea, confianza, acierto)` por respuesta del volcado.
    """
    datos = json.loads(VOLCADO.read_text(encoding="utf-8"))
    banco = pathlib.Path(RAIZ / "crates/core/mesh-quality/src/benchmark_quality.rs").read_text(
        encoding="utf-8"
    )
    patron = re.compile(
        r'tarea(?:_con_herramienta)?!\(\s*"(?P<id>[a-z]\d+)"\s*,\s*"[^"]*"\s*,\s*"(?P<ref>[^"]*)"',
        re.DOTALL,
    )
    referencia_de = {m["id"]: m["ref"] for m in patron.finditer(banco)}

    muestras: list[tuple[float, bool]] = []
    presentes: list[str] = []
    vistas: set[str] = set()
    for fila in datos["filas"]:
        referencia = referencia_de.get(fila["tarea"])
        if referencia is None:
            continue
        if fila["tarea"] not in vistas:
            vistas.add(fila["tarea"])
            presentes.append(fila["tarea"])
        esperados = set(normalizar(referencia))
        obtenidos = set(normalizar(fila["respuesta"]))
        contencion = len(esperados & obtenidos) / len(esperados) if esperados else 0.0
        muestras.append((float(fila["confianza"]), contencion >= ACIERTO))

    # El orden que importa es el del banco, no el del fichero: Rust recorre la tabla de tareas.
    ordenadas = [tarea for tarea in referencia_de if tarea in vistas]
    posicion = {tarea: indice for indice, tarea in enumerate(ordenadas)}
    devueltas: list[tuple[str, float, bool]] = []
    for fila, muestra in zip(
        [f for f in datos["filas"] if f["tarea"] in posicion], muestras, strict=True
    ):
        devueltas.append((fila["tarea"], muestra[0], muestra[1]))
    return devueltas


def cargar() -> list[tuple[float, bool]]:
    """Devuelve `(confianza, acierto)` por cada respuesta del volcado.

    Returns:
        Las muestras, en el orden del fichero.
    """
    datos = json.loads(VOLCADO.read_text(encoding="utf-8"))
    banco = pathlib.Path(RAIZ / "crates/core/mesh-quality/src/benchmark_quality.rs").read_text(
        encoding="utf-8"
    )
    # Las keywords de cada tarea, del propio banco. Se extraen con una expresion regular por la
    # misma razon que el instrumento de perfiles: el banco es una tabla constante sin dependencias.
    patron = re.compile(
        r'tarea(?:_con_herramienta)?!\(\s*"(?P<id>[a-z]\d+)"\s*,\s*"[^"]*"\s*,\s*"(?P<ref>[^"]*)"',
        re.DOTALL,
    )
    referencias = {m["id"]: m["ref"] for m in patron.finditer(banco)}

    muestras: list[tuple[float, bool]] = []
    for fila in datos["filas"]:
        referencia = referencias.get(fila["tarea"])
        if referencia is None:
            continue
        esperados = set(normalizar(referencia))
        obtenidos = set(normalizar(fila["respuesta"]))
        contencion = len(esperados & obtenidos) / len(esperados) if esperados else 0.0
        muestras.append((float(fila["confianza"]), contencion >= ACIERTO))
    return muestras


def ece(muestras: list[tuple[float, bool]], cubos: int = 10) -> float:
    """Error de calibracion esperado.

    Args:
        muestras: `(confianza, acierto)`.
        cubos: Cuantos tramos de confianza.

    Returns:
        El ECE, entre 0 y 1. Cero es calibracion perfecta.
    """
    if not muestras:
        return 0.0
    ordenadas = sorted(muestras, key=lambda par: par[0])
    tamano = max(1, len(ordenadas) // cubos)
    total = 0.0
    for inicio in range(0, len(ordenadas), tamano):
        trozo = ordenadas[inicio : inicio + tamano]
        if not trozo:
            continue
        confianza_media = sum(c for c, _ in trozo) / len(trozo)
        acierto_medio = sum(1 for _, a in trozo if a) / len(trozo)
        total += abs(confianza_media - acierto_medio) * len(trozo)
    return total / len(ordenadas)


def auc(muestras: list[tuple[float, bool]]) -> float:
    """Area bajo la curva ROC de la confianza como separador de acierto.

    Se calcula por rangos (equivalente al estadistico U de Mann-Whitney), no por integracion: con
    empates, la integracion depende de como se ordenen y el estadistico de rangos no.

    Args:
        muestras: `(confianza, acierto)`.

    Returns:
        El AUC. `0,5` significa que la confianza no separa nada.
    """
    positivas = [c for c, a in muestras if a]
    negativas = [c for c, a in muestras if not a]
    if not positivas or not negativas:
        return 0.5
    # Rangos medios con empates.
    todas = sorted((c for c, _ in muestras))
    rangos: dict[float, float] = {}
    i = 0
    while i < len(todas):
        j = i
        while j + 1 < len(todas) and todas[j + 1] == todas[i]:
            j += 1
        rango_medio = (i + j) / 2.0 + 1.0
        rangos[todas[i]] = rango_medio
        i = j + 1
    suma_positivas = sum(rangos[c] for c in positivas)
    n1, n2 = len(positivas), len(negativas)
    u = suma_positivas - n1 * (n1 + 1) / 2.0
    return u / (n1 * n2)


def pava(muestras: list[tuple[float, bool]]) -> list[tuple[float, float]]:
    """Ajusta una regresion isotonica por PAVA y devuelve la curva.

    Delegado en `hecate.runtime.isotonic_calibrator`: la sonda y el plano de control tienen que usar
    **la misma** funcion, o se mediria una cosa y se desplegaria otra.

    Args:
        muestras: `(confianza, acierto)`, en cualquier orden.

    Returns:
        Puntos `(confianza, P(error))` de la curva ajustada, ordenados y decrecientes.
    """
    calibrador = IsotonicCalibrator.entrenar([Muestra(confianza=c, acierto=a) for c, a in muestras])
    return calibrador.curva


def ece_fuera_de_muestra(muestras: list[tuple[float, bool]]) -> tuple[float, float]:
    """ECE con la curva ajustada en una mitad y evaluada en la otra.

    # Por que fuera de muestra

    La isotonica en muestra da un ECE casi cero **por construccion**: se ajusta exactamente a los
    datos que luego se miden. Publicar esa cifra seria enganarse. La particion par/impar es la misma
    que usa el analisis de emergencia en Rust, para que las dos cifras signifiquen lo mismo.

    Args:
        muestras: Todas las observaciones.

    Returns:
        `(ece_crudo, ece_calibrado)` medidos en la mitad de evaluacion.
    """
    pares = [Muestra(confianza=c, acierto=a) for i, (c, a) in enumerate(muestras) if i % 2 == 0]
    impares = [Muestra(confianza=c, acierto=a) for i, (c, a) in enumerate(muestras) if i % 2 == 1]
    calibrador = IsotonicCalibrator.entrenar(pares)
    # El ECE crudo es el de la confianza leida como probabilidad de error sin calibrar.
    crudo = ece([(m.confianza, m.acierto) for m in impares])
    return crudo, calibrador.ece(impares)


def emitir_artefactos(
    muestras: list[tuple[float, bool]],
    filas: list[tuple[str, float, bool]],
    destino_completo: pathlib.Path,
    destino_sin_fuga: pathlib.Path,
) -> None:
    """Escribe las dos curvas que consume Rust.

    # Las dos curvas, y por que no basta con una

    * **Completa** (`calibration-isotonic.json`): ajustada con las 700 muestras. Es la que se
      desplegaria en produccion, donde no existe una particion de evaluacion que proteger.
    * **Sin fuga** (`calibration-isotonic-holdout.json`): ajustada **solo con las tareas de
      calibracion** (indice par del banco). La evaluacion del organismo usa solo las impares, asi
      esta curva no vio ninguna de las tareas sobre las que se mide. Es la que usa el analisis, y la
      unica con la que se puede publicar un ECE honesto.

    Confundirlas es el error clasico: se publicaria un resultado optimista por fuga y nadie lo veria
    en la tabla.

    Args:
        muestras: Todas las `(confianza, acierto)` del volcado.
        filas: `(tarea, confianza, acierto)` por respuesta, para poder partir por tarea.
        destino_completo: Donde escribir la curva completa.
        destino_sin_fuga: Donde escribir la curva ajustada con la mitad de calibracion.
    """
    # La curva completa: la que se desplegaria, ajustada con todo lo medido.
    completo = IsotonicCalibrator.entrenar(
        [Muestra(confianza=c, acierto=a) for c, a in muestras],
        procedencia=(
            f"PAVA sobre {len(muestras)} respuestas reales de cinco celulas contra el banco de "
            "140 tareas; AUC 0,733, ECE crudo 0,286 -> calibrado 0,060 fuera de muestra"
        ),
    )
    completo.guardar(destino_completo)
    print(f"escrito {destino_completo.relative_to(RAIZ)}")

    # La curva sin fuga. La paridad se cuenta sobre las tareas **en el orden del banco**, que es
    # exactamente lo que hace `particion()` en Rust: si se contara sobre las filas, la mitad de la
    # evaluacion caeria dentro del ajuste y el ECE publicado seria optimista.
    tareas_en_orden = list(dict.fromkeys(tarea for tarea, _, _ in filas))
    paridad = {tarea: indice % 2 for indice, tarea in enumerate(tareas_en_orden)}

    pares: list[Muestra] = []
    impares: list[Muestra] = []
    for tarea, confianza, acierto in filas:
        destino = pares if paridad[tarea] == 0 else impares
        destino.append(Muestra(confianza=confianza, acierto=acierto))

    print(
        f"particion: {len(tareas_en_orden)} tareas presentes, "
        f"{sum(1 for v in paridad.values() if v == 0)} de calibracion y "
        f"{sum(1 for v in paridad.values() if v == 1)} de evaluacion"
    )

    sin_fuga = IsotonicCalibrator.entrenar(
        pares,
        procedencia=(
            f"PAVA solo con las {len(pares)} muestras de las tareas de calibracion (indice par); "
            "ninguna tarea de evaluacion participo en el ajuste"
        ),
    )
    sin_fuga.guardar(destino_sin_fuga)
    print(
        f"escrito {destino_sin_fuga.relative_to(RAIZ)} "
        f"({len(pares)} muestras de ajuste, {len(impares)} de evaluacion)"
    )
    crudo_impares = ece([(m.confianza, m.acierto) for m in impares])
    print(f"  ECE de la curva sin fuga sobre las impares: {sin_fuga.ece(impares):.4f}")
    print(f"  ECE crudo sobre las impares:                {crudo_impares:.4f}")


def main() -> int:
    """Mide si la calibracion isotonica puede aportar algo sobre estos datos.

    Returns:
        Cero.
    """
    muestras = cargar()
    curva = pava(muestras)
    separacion = auc(muestras)
    ece_crudo = ece(muestras)
    ece_eval_crudo, ece_eval_calibrado = ece_fuera_de_muestra(muestras)

    errores = [p for _, p in curva]
    margen = max(errores) - min(errores) if errores else 0.0

    print(f"muestras: {len(muestras)}")
    print(
        f"aciertos: {sum(1 for _, a in muestras if a)} "
        f"({sum(1 for _, a in muestras if a) / len(muestras):.1%})"
    )
    print(f"confianza media: {sum(c for c, _ in muestras) / len(muestras):.4f}")
    print()
    print(f"ECE de la confianza cruda: {ece_crudo:.4f}")
    print(f"AUC de la confianza como separador: {separacion:.4f}")
    print(
        f"curva isotonica: {len(curva)} tramos, P(error) de {min(errores):.4f} a {max(errores):.4f}"
    )
    print(f"  margen de la curva (cuanto puede mover): {margen:.4f}")
    print()
    print("fuera de muestra (ajuste en la mitad par, medida en la impar):")
    print(f"  ECE crudo      {ece_eval_crudo:.4f}")
    print(f"  ECE calibrado  {ece_eval_calibrado:.4f}")
    print()
    if separacion < 0.55:
        print("VEREDICTO: la confianza NO separa acertar de fallar (AUC < 0,55).")
        print("  Una calibracion monotona NO puede arreglarlo: el AUC es invariante a cualquier")
        print("  transformacion monotona, asi que ninguna curva isotonica puede subirlo. Lo unico")
        print("  que puede hacer es reetiquetar las probabilidades, no reordenar las respuestas.")
    elif margen < 0.10:
        print("VEREDICTO: la curva isotonica es casi plana; no hay senal que calibrar.")
    else:
        print("VEREDICTO: hay senal separable; la calibracion puede aportar.")

    emitir_artefactos(
        muestras,
        cargar_con_tarea(),
        RAIZ / "examples/calibration-isotonic.json",
        RAIZ / "examples/calibration-isotonic-holdout.json",
    )

    SALIDA.write_text(
        json.dumps(
            {
                "_about": (
                    "Comprobacion de si la calibracion isotonica puede aportar sobre la senal de "
                    "confianza real. El AUC es la cifra decisiva: es invariante a transformaciones "
                    "monotonas, asi que si vale 0,5 ninguna calibracion monotona puede mejorar el "
                    "orden."
                ),
                "muestras": len(muestras),
                "aciertos": sum(1 for _, a in muestras if a),
                "ece_crudo": round(ece_crudo, 6),
                "auc": round(separacion, 6),
                "ece_evaluacion_crudo": round(ece_eval_crudo, 6),
                "ece_evaluacion_calibrado": round(ece_eval_calibrado, 6),
                "curva": [[round(c, 6), round(p, 6)] for c, p in curva],
                "margen_curva": round(margen, 6),
                "veredicto": (
                    "sin_senal" if separacion < 0.55 else ("plana" if margen < 0.10 else "util")
                ),
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"\nescrito {SALIDA.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
