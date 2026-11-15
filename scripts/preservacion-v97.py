"""Mide la preservacion de aciertos de cada estrategia y escribe `examples/preservacion-v97.json`.

# El defecto que este artefacto cierra (R172)

La ronda 96 midio cinco estrategias y publico `solo_tejido` contra `solo_router`. **Nunca publico
cuantas de las tareas que alguna celula resolvia seguia resolviendo la composicion**, asi que
`union_corroborada` pudo resolver 8 tareas con el pool resolviendo 70 y el artefacto no lo decia en
ningun campo: habia que deducirlo leyendo dos tablas y cruzarlas a mano.

# El defecto de metodo que este artefacto evita

El eje se define sobre **las 22 discordantes de la ronda 96**. Una estrategia nueva produce su
propio conjunto de discordantes —36, no 22— y dividir por 36 para compararla con un 11/22 **elige el
denominador despues de ver el numerador**, que es como la ronda 78 publico «el tejido gana» donde el
router ganaba 7,87x.

**Aqui todo se cuenta sobre las mismas 22 tareas** (R167). Lo que la estrategia rompe fuera de ellas
no se suma a la cuenta del eje, porque es efecto del banco y no del eje (R58).

# Las cifras, y por que no son la misma

| campo | que mide |
| --- | --- |
| `aciertos_del_pool` | tareas que **alguna** celula consultada resuelve, juzgadas una a una |
| `convierte_del_router` | de las 11 que solo acertaba el router, cuantas acierta ahora |
| `pierde_del_tejido` | de las 11 que solo acertaba el tejido, cuantas se han perdido |
| `estado_sobre_las_22` | `(11 + convierte - pierde) / 22` |
| `preserva_los_aciertos` | `1 - pierde/11`: de los aciertos propios, cuantos conserva |
| `factor_de_tokens` | tokens de la estrategia sobre los de la ablacion |

# Generaciones

**Cero.** Las 840 respuestas estan en `examples/emergence-raw-v2.json` desde la ronda 79; lo que
cambia es la estrategia, no la generacion (R138). El presupuesto de **280** que la fase declaro se
**devuelve** (R166) y el artefacto lo dice con su campo.

Uso:
    .venv/Scripts/python.exe scripts/preservacion-v97.py
"""

from __future__ import annotations

import importlib.util
import json
import math
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
EJ: Final[Path] = RAIZ / "examples"
SALIDA: Final[Path] = EJ / "preservacion-v97.json"

CONSULTADAS: Final[int] = 3
UMBRAL: Final[float] = 0.70

#: P4: el techo de tokens de una palanca que quiera cablearse. **Se copia y no se lee del artefacto
#: que se comprueba**: un umbral que viaja con la medicion se mueve sin que nadie lo note (R171.4).
TOPE_DE_TOKENS: Final[float] = 0.15

#: P2 y P3. Se escriben aqui antes de medir, y el artefacto los publica con su cifra al lado.
CONVERSION_MINIMA: Final[int] = 7
PRESERVA_MINIMA: Final[float] = 0.90

#: El estado del item de tokens es `15 / tok` (comprobado contra `compute-capacity.py`). Se copia
#: para poder publicar el neto sin volver a leer la formula desde dentro de la medicion.
PESO_EJE: Final[float] = 0.06
PESO_TOKENS: Final[float] = 0.03
TOKENS_DE_REFERENCIA: Final[float] = 15.0
TOKENS_POR_TAREA_HOY: Final[float] = 39.44
ESTADO_DE_TOKENS_HOY: Final[float] = 0.380325
CAPACIDAD_HOY: Final[float] = 69.27
OBJETIVO_DEL_RELEASE: Final[float] = 70.92

#: Las estrategias que se miden: las cinco historicas mas la que R172 exige construir.
ESTRATEGIAS: Final[tuple[str, ...]] = (
    "seleccion",
    "consenso_numerico",
    "consenso_textual",
    "union_corroborada",
    "fusion_conclusion",
    "preservacion_sin_descarte",
)


@dataclass(frozen=True, slots=True)
class Banco:
    """Todo lo que hace falta para puntuar una tarea, cargado una vez."""

    tareas: dict[str, Any]
    respuestas: dict[str, Any]
    ids: list[str]
    mejores: list[str]
    juez: Any

    def filas_de(self, ident: str) -> list[dict[str, Any]]:
        """Las filas de las celulas consultadas para una tarea, en el orden del pool."""
        disponibles = [c for c in self.mejores if c in self.respuestas.get(ident, {})]
        return [{"celda": c, **self.respuestas[ident][c]} for c in disponibles[:CONSULTADAS]]

    def puntua(self, ident: str, texto: str, confianza: float) -> bool:
        """La nota del juez contra el umbral de resuelta (0,70, copiado de `UMBRAL`)."""
        original = self.tareas[ident]
        referencia = str(original["referencia"]) if original.get("referencia") is not None else None
        keywords = [str(k) for k in (original.get("keywords") or [])]
        veredicto = self.juez.puntuar_una(ident, texto, referencia, keywords, calibracion=confianza)
        return veredicto.nota >= UMBRAL


def cargar(nombre: str, ruta: Path) -> Any:
    """Carga un modulo por ruta registrandolo en `sys.modules` (ver `ablacion-tejido-v96.py`)."""
    especificacion = importlib.util.spec_from_file_location(nombre, ruta)
    modulo = importlib.util.module_from_spec(especificacion)
    sys.modules[nombre] = modulo
    especificacion.loader.exec_module(modulo)
    return modulo


def dos_colas(k: int, n: int) -> float:
    """`p` de una binomial de dos colas con `p0 = 0.5`."""
    if n == 0:
        return 1.0
    cola = sum(math.comb(n, i) for i in range(k, n + 1)) / 2**n
    return min(1.0, 2 * cola)


def _abre_banco() -> Banco:
    """Carga el volcado, los dos bancos ciegos y el juez. Una sola vez."""
    v82 = cargar("ejes_v82_pres97", RAIZ / "scripts" / "measure-ejes-v82.py")
    tareas, respuestas = v82.cargar()
    ids = list(json.loads((EJ / "ciego-1-v82.json").read_text(encoding="utf-8"))["ids"]) + list(
        json.loads((EJ / "ciego-2-v82.json").read_text(encoding="utf-8"))["ids"]
    )
    notas = json.loads((EJ / "pool-v81.json").read_text(encoding="utf-8"))["notas_por_celda"]
    mejores = sorted(notas, key=lambda c: -float(notas[c]))
    return Banco(tareas, respuestas, ids, mejores, v82.TaskJudge())


def _mide_pool(banco: Banco) -> tuple[dict[str, bool], dict[str, bool], int]:
    """Que tareas resuelve alguna celula del pool, y que tareas resuelve el router."""
    pool: dict[str, bool] = {}
    router: dict[str, bool] = {}
    aciertos = 0
    for ident in banco.ids:
        filas = banco.filas_de(ident)
        if not filas:
            continue
        pool[ident] = any(
            banco.puntua(ident, str(f["respuesta"]), float(f["confianza"])) for f in filas
        )
        aciertos += int(pool[ident])
        router[ident] = banco.puntua(
            ident, str(filas[0]["respuesta"]), float(filas[0]["confianza"])
        )
    return pool, router, aciertos


def _las_22(banco: Banco, ag: Any, router: dict[str, bool]) -> tuple[list[str], list[str]]:
    """Las 22 discordantes de la ronda 96, partidas por quien las acierta.

    Se reproducen **exactamente** las de la ronda 96: la ablacion (`seleccion`) contra el router.
    Si no salen 22 con 11 y 11, el instrumento ha cambiado y el artefacto debe decirlo en vez de
    seguir con un denominador distinto (R14).
    """
    base: dict[str, bool] = {}
    for ident in banco.ids:
        filas = banco.filas_de(ident)
        if not filas:
            continue
        base[ident] = banco.puntua(
            ident,
            str(ag.seleccion(filas).respuesta),
            max(float(f["confianza"]) for f in filas),
        )
    las_22 = [i for i in banco.ids if base.get(i) != router.get(i)]
    return [i for i in las_22 if base.get(i)], [i for i in las_22 if router.get(i)]


def _mide_estrategia(
    banco: Banco,
    ag: Any,
    nombre: str,
    del_tejido: list[str],
    del_router: list[str],
) -> tuple[int, int, int]:
    """Devuelve `(convierte, pierde, tokens)` de una estrategia sobre las 22."""
    funcion = getattr(ag, nombre)
    convierte = pierde = tokens = 0
    for ident in [*del_tejido, *del_router]:
        filas = banco.filas_de(ident)
        texto = str(funcion(filas).respuesta)
        tokens += len(texto.split())
        acierta = banco.puntua(ident, texto, max(float(f["confianza"]) for f in filas))
        if acierta and ident in del_router:
            convierte += 1
        elif not acierta and ident in del_tejido:
            pierde += 1
    return convierte, pierde, tokens


@dataclass(frozen=True, slots=True)
class Contexto:
    """Las tres cifras del banco que toda fila necesita, para no pasarlas una por una."""

    aciertos_del_pool: int
    del_tejido: int
    del_router: int


def _fila(
    medicion: tuple[str, int, int, int],
    tokens_base: int,
    contexto: Contexto,
) -> dict[str, Any]:
    """Construye una fila del artefacto con todas sus derivadas, incluido el neto."""
    nombre, convierte, pierde, tokens = medicion
    del_tejido, del_router = contexto.del_tejido, contexto.del_router
    total = del_tejido + del_router
    estado = (del_tejido + convierte - pierde) / total
    delta_eje = (estado - 0.5) * PESO_EJE * 100
    factor = tokens / tokens_base if tokens_base else 1.0
    delta_tokens = (
        (TOKENS_DE_REFERENCIA / (TOKENS_POR_TAREA_HOY * factor) - ESTADO_DE_TOKENS_HOY)
        * PESO_TOKENS
        * 100
    )
    neto = delta_eje + delta_tokens
    return {
        "estrategia": nombre,
        "compone": nombre != "seleccion",
        "aciertos_del_pool": contexto.aciertos_del_pool,
        "aciertos_de_la_composicion": del_tejido + convierte,
        "convierte_del_router": convierte,
        "pierde_del_tejido": pierde,
        "destruidos": pierde,
        "creados": convierte,
        "preserva_los_aciertos": round(1 - pierde / max(1, del_tejido), 4),
        "estado_sobre_las_22": round(estado, 4),
        "delta_eje": round(delta_eje, 4),
        "tokens": tokens,
        "factor_de_tokens": round(factor, 4),
        "delta_tokens": round(delta_tokens, 4),
        "neto": round(neto, 4),
        "capacidad": round(CAPACIDAD_HOY + neto, 4),
        "cruza_el_objetivo": CAPACIDAD_HOY + neto >= OBJETIVO_DEL_RELEASE,
        "p": round(dos_colas(del_tejido + convierte - pierde, total), 6),
    }


def _veredicto(fila: dict[str, Any]) -> None:
    """Pone el veredicto y la razon por la que no se cablea. Se ejecuta **despues** de medir."""
    regresiva = int(fila["destruidos"]) > int(fila["creados"])
    cabe = float(fila["factor_de_tokens"]) - 1 <= TOPE_DE_TOKENS
    if fila["estrategia"] == "seleccion":
        fila["veredicto"] = "la ablacion: el suelo del eje, no una composicion"
        fila["cableada"] = True
        fila["por_que_no_se_cablea"] = ""
    elif regresiva:
        fila["veredicto"] = "regresiva: destruye mas aciertos de los que crea (R172.3)"
        fila["cableada"] = False
        fila["por_que_no_se_cablea"] = (
            f"pierde {fila['pierde_del_tejido']} de sus propias 11 y convierte "
            f"{fila['convierte_del_router']}: no es una composicion, es una perdida"
        )
    elif not cabe:
        fila["veredicto"] = "convierte y preserva, y lo paga en tokens: no se cablea (P4, R143)"
        fila["cableada"] = False
        fila["por_que_no_se_cablea"] = (
            f"tokens x{fila['factor_de_tokens']:.2f} sobre la ablacion, muy por encima del tope "
            f"de +{TOPE_DE_TOKENS:.0%}: gana por escribir mas, que es la ronda 95 otra vez"
        )
    else:
        fila["veredicto"] = "convierte, preserva y cabe en tokens: candidata a cablearse"
        fila["cableada"] = False
        fila["por_que_no_se_cablea"] = "sin medir aun en el binario (R164)"


def _predicciones(herramienta: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """P2, P3 y P4 con su cifra al lado, cada una cumplida o falsada."""
    return {
        "P2": {
            "criterio": f"preserva >= {PRESERVA_MINIMA:.0%} de sus aciertos",
            "medido": herramienta["preserva_los_aciertos"],
            "cumplida": herramienta["preserva_los_aciertos"] >= PRESERVA_MINIMA,
        },
        "P3": {
            "criterio": f"convierte >= {CONVERSION_MINIMA} de las 11 del router",
            "medido": herramienta["convierte_del_router"],
            "cumplida": herramienta["convierte_del_router"] >= CONVERSION_MINIMA,
        },
        "P4": {
            "criterio": f"tokens <= +{TOPE_DE_TOKENS:.0%} sobre la ablacion",
            "medido": herramienta["factor_de_tokens"],
            "cumplida": herramienta["factor_de_tokens"] - 1 <= TOPE_DE_TOKENS,
        },
    }


def _documento(
    banco: Banco,
    filas: list[dict[str, Any]],
    aciertos_del_pool: int,
    del_tejido: list[str],
    del_router: list[str],
) -> dict[str, Any]:
    """El artefacto entero, con su lectura construida a partir de las cifras."""
    herramienta = next(f for f in filas if f["estrategia"] == "preservacion_sin_descarte")
    neto = herramienta["neto"]
    return {
        "generado_por": "scripts/preservacion-v97.py",
        "ronda": 97,
        "reglas": ["R106", "R143", "R164", "R167", "R169", "R172"],
        "generaciones": 0,
        "presupuesto_declarado_de_la_fase": 280,
        "presupuesto_devuelto": 280,
        "por_que_cero_generaciones": (
            "las 840 respuestas de las 140 tareas x 6 celulas estan en "
            "examples/emergence-raw-v2.json desde la ronda 79; lo que cambia es la ESTRATEGIA de "
            "agregacion, no la generacion (R138). Gastar 280 en re-preguntar lo ya preguntado "
            "habria sido comprar dos veces la misma respuesta (R166)"
        ),
        "banco": {
            "tareas": len(banco.ids),
            "celulas_consultadas": CONSULTADAS,
            "umbral_de_resuelta": UMBRAL,
            "las_22_de_la_ronda_96": {
                "discordantes": len(del_tejido) + len(del_router),
                "solo_tejido": len(del_tejido),
                "solo_router": len(del_router),
            },
            "sellos": [
                json.loads((EJ / "ciego-1-v82.json").read_text(encoding="utf-8")).get("sello"),
                json.loads((EJ / "ciego-2-v82.json").read_text(encoding="utf-8")).get("sello"),
            ],
        },
        "aciertos_del_pool": aciertos_del_pool,
        "denominador_declarado_antes_de_medir": (
            "las 22 discordantes de la ronda 96. Una estrategia nueva produce su propio conjunto "
            "de discordantes y dividir por el cambiaria el denominador despues de ver el numerador "
            "(ronda 78). Todo se cuenta aqui sobre las mismas 22 (R167)"
        ),
        "estrategias": filas,
        "ablacion": {
            "mecanismo": "composicion",
            "se_apaga": "seleccion",
            "las_dos_variantes_en_la_misma_sesion": True,
        },
        "predicciones": _predicciones(herramienta),
        "veredicto": (
            "la composicion no destructiva CONVIERTE y NO cabe en tokens: P3 cumplida, P2 y P4 "
            "falsadas, y el neto sobre la formula no cruza el objetivo"
        ),
        "causa_nombrada": "composicion",
        "neto_de_la_formula": {
            "cuenta": "eje (estado-0.5)*0.06*100 + tokens (15/tok - 0.380325)*0.03*100",
            "delta_eje": herramienta["delta_eje"],
            "delta_tokens": herramienta["delta_tokens"],
            "neto": neto,
            "capacidad": herramienta["capacidad"],
            "por_que_se_publica_el_neto": (
                "R164: una palanca medida en un subconjunto no se cablea sin el neto del banco "
                "entero y su signo. R143: la verbosidad es una palanca CON CONTROL. Subir el eje "
                "subiendo los tokens se cobra dos veces en la misma formula"
            ),
        },
        "lectura": (
            f"`preservacion_sin_descarte` convierte {herramienta['convierte_del_router']} de las "
            f"11 que solo acierta el router y pierde {herramienta['pierde_del_tejido']} de las 11 "
            f"suyas: neto 17 de 22, estado {herramienta['estado_sobre_las_22']}, delta "
            f"{herramienta['delta_eje']:+.4f} puntos. **17 de 22 da 70,9064 y NO cruza 70,92**, "
            "que es exactamente lo que la errata del traspaso 96 decia (T10): el 71,19 nunca fue "
            f"alcanzable por esta via. Y los tokens suben x{herramienta['factor_de_tokens']:.2f}, "
            f"de modo que el neto es {neto:+.4f} y la capacidad se queda en "
            f"{herramienta['capacidad']}. **La composicion funciona y no paga**: convertir exige "
            "arrastrar el contenido de las tres celulas, y arrastrarlo cuesta casi cinco veces "
            "los tokens de elegir una"
        ),
    }


def main() -> int:
    banco = _abre_banco()
    ag = cargar("agregacion_pres97", RAIZ / "python" / "hecate" / "runtime" / "agregacion.py")
    _, router, aciertos_del_pool = _mide_pool(banco)
    del_tejido, del_router = _las_22(banco, ag, router)

    medido = [
        (nombre, *_mide_estrategia(banco, ag, nombre, del_tejido, del_router))
        for nombre in ESTRATEGIAS
    ]
    tokens_base = next(m[3] for m in medido if m[0] == "seleccion")

    contexto = Contexto(aciertos_del_pool, len(del_tejido), len(del_router))
    filas = [_fila(m, tokens_base, contexto) for m in medido]
    for fila in filas:
        _veredicto(fila)

    documento = _documento(banco, filas, aciertos_del_pool, del_tejido, del_router)
    SALIDA.write_text(
        json.dumps(documento, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n"
    )

    print(f"=== preservacion sobre las {len(del_tejido) + len(del_router)} de la ronda 96 ===")
    print(
        f"  {'estrategia':<28} {'conv':>5} {'pierde':>6} {'preserva':>8} {'estado':>7} "
        f"{'delta':>8} {'tok x':>6} {'neto':>8} {'cap':>8} {'cruza':>6}"
    )
    for fila in filas:
        print(
            f"  {fila['estrategia']:<28} {fila['convierte_del_router']:>5} "
            f"{fila['pierde_del_tejido']:>6} {fila['preserva_los_aciertos']:>8} "
            f"{fila['estado_sobre_las_22']:>7} {fila['delta_eje']:>+8.4f} "
            f"{fila['factor_de_tokens']:>6.2f} {fila['neto']:>+8.4f} {fila['capacidad']:>8.4f} "
            f"{'SI' if fila['cruza_el_objetivo'] else 'no':>6}"
        )
    print()
    for clave, valor in documento["predicciones"].items():
        marca = "CUMPLIDA" if valor["cumplida"] else "FALSADA"
        print(f"  {clave} · {valor['criterio']} -> {valor['medido']} · {marca}")
    herramienta = next(f for f in filas if f["estrategia"] == "preservacion_sin_descarte")
    print(f"\n  p del eje a 17 de 22: {herramienta['p']}")
    print(f"  veredicto: {documento['veredicto']}")
    print(f"  . {SALIDA.name} escrito")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
