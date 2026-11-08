"""Mide los cuatro ejes de R78 sobre los dos bancos ciegos, y el control negativo de R92.

# De donde salen los datos

`examples/emergence-raw-v2.json` tiene **840 respuestas** de seis celulas sobre las 140 tareas. Este
script **no llama a ningun modelo**: evalua respuestas ya volcadas con el juez de tres componentes.
Por eso puede medir dos bancos enteros en minutos en lugar de horas, y por eso el banco puede
sellar­se antes de medir sin esperar una corrida de modelos.

# Como se elige la respuesta del tejido

**Self-Consistency, sin oracle.** Para cada tarea, las tres celulas con mejor nota global responden;
el tejido se queda con la respuesta que mas se repite y, si no hay mayoria, con la de **mayor
confianza declarada por la celula**. Nunca con la de mayor nota del juez: la nota es lo que se esta
midiendo y usarla para elegir seria un oracle.

> La ronda 81 pago ese error una vez: elegia con la nota del juez sobre la propia tarea y daba 6/0
> con `p = 0,031`. La firma del fraude era `solo_router = 0`, imposible en un banco real.

# El control negativo, que es la parte que importa

Cada eje se recalcula con **su** supuesto destruido. Un barajado mal construido da un veredicto
falso, y ese fue el primer resultado de este script: los cuatro ejes salieron `artefacto` porque
los barajados no rompian nada.

| eje | que se baraja | por que ese |
| --- | --- | --- |
| capacidad | respuestas de **otra tarea** | si la tarea no informa, nadie acierta |
| cobertura | respuestas de **otra tarea** | el coste real se queda; el acierto se va |
| coherencia | cuantas consultadas se aprovechan | rompe el uso, no el reparto |
| versatilidad | las categorias, permutadas | las victorias pasan a ser ruido |

Un intercambio no es un barajado: cambiar los tokens de una arquitectura a la otra conserva la
ventaja del que gasta mas y la convierte en ventaja del que gasta menos. Eso fue el segundo error.

Uso:
    python scripts/measure-ejes-v82.py
"""

from __future__ import annotations

import json
import random
import sys
from collections import Counter
from pathlib import Path
from typing import Any

RAIZ = Path(__file__).resolve().parent.parent
EJEMPLOS = RAIZ / "examples"
sys.path.insert(0, str(RAIZ / "python"))

from hecate.runtime.task_judge import TaskJudge  # noqa: E402

UMBRAL_RESUELTA = 0.70
CONSULTADAS = 3
DISPONIBLES = 6
CATEGORIAS_EXIGIDAS = 2
SEMILLA = 82
CAIDA_MINIMA = 0.05


def normalizar(texto: str) -> str:
    """Forma canonica para comparar dos respuestas sin depender de espacios ni mayusculas."""
    return " ".join(texto.lower().split())


def cargar() -> tuple[dict[str, Any], dict[str, dict[str, dict[str, Any]]]]:
    """Devuelve las tareas por id y las respuestas indexadas por `tarea -> celula -> fila`."""
    tareas = json.loads((EJEMPLOS / "judge-tasks.json").read_text(encoding="utf-8"))["tareas"]
    crudo = json.loads((EJEMPLOS / "emergence-raw-v2.json").read_text(encoding="utf-8"))
    por_id = {str(t["id"]): t for t in tareas}
    respuestas: dict[str, dict[str, dict[str, Any]]] = {}
    for fila in crudo["filas"]:
        respuestas.setdefault(str(fila["tarea"]), {})[str(fila["celda"])] = fila
    return por_id, respuestas


def elegir_del_tejido(candidatas: list[tuple[str, dict[str, Any]]]) -> dict[str, Any]:
    """Self-Consistency: la respuesta mas repetida; sin mayoria, la de mayor confianza declarada."""
    conteo = Counter(normalizar(fila["respuesta"]) for _, fila in candidatas)
    favorita, repeticiones = conteo.most_common(1)[0]
    if repeticiones > 1:
        return next(f for _, f in candidatas if normalizar(f["respuesta"]) == favorita)
    return max(candidatas, key=lambda par: float(par[1]["confianza"]))[1]


def puntuar_banco(  # noqa: PLR0915
    entorno: dict[str, Any],
    contexto: dict[str, Any],
    *,
    barajado: str | None = None,
    rng: random.Random | None = None,
) -> dict[str, Any]:
    """Evalua un banco y devuelve las cifras de los cuatro ejes.

    Args:
        entorno: El juez, las tareas y las respuestas ya cargadas.
        contexto: Las tareas del banco y las celulas con mejor nota, en orden.
        barajado: `None` para medir; o el nombre del barajado de R92 que se aplica.
        rng: Generador con semilla fija, para que el control sea reproducible.

    Returns:
        Las cifras del banco y el detalle por categoria.
    """
    juez: TaskJudge = entorno["juez"]
    tareas: dict[str, Any] = entorno["tareas"]
    respuestas: dict[str, Any] = entorno["respuestas"]
    ids: list[str] = contexto["ids"]
    mejores: list[str] = contexto["mejores"]
    generador = rng or random.Random(SEMILLA)  # noqa: S311 - no es un uso criptografico

    # El barajado de tareas necesita un desplazamiento por tarea, no un sorteo dentro del bucle:
    # si se sortea cada vez, unas tareas caen en si mismas y el barajado se diluye.
    desplazamiento = generador.randrange(1, len(ids)) if barajado == "tarea" else 0
    categoria_barajada = (
        dict(
            zip(ids, generador.sample([tareas[i]["categoria"] for i in ids], len(ids)), strict=True)
        )
        if barajado == "categoria"
        else {}
    )

    solo_tejido = solo_router = ambas = 0
    tokens_tejido = tokens_router = 0
    resueltas_tejido = resueltas_router = 0
    consultadas = usadas = 0
    por_categoria: dict[str, dict[str, float]] = {}

    for posicion, ident in enumerate(ids):
        original = tareas[ident]
        categoria = str(categoria_barajada.get(ident, original["categoria"]))
        # Con `barajado == "tarea"` las respuestas que se evaluan son las de otra tarea: la clave
        # de la respuesta se desplaza y la referencia se queda. Si la tarea no informa la respuesta,
        # nadie debe acertar.
        fuente = ids[(posicion + desplazamiento) % len(ids)] if desplazamiento else ident
        disponibles = [c for c in mejores if c in respuestas.get(fuente, {})]
        if not disponibles:
            continue
        consulta = disponibles[:CONSULTADAS]
        consultadas += len(consulta)
        candidatas = [(c, respuestas[fuente][c]) for c in consulta]
        elegida = elegir_del_tejido(candidatas)
        if barajado == "uso":
            # Se sortea cuantas de las consultadas acaban en la respuesta: el reparto no cambia,
            # el aprovechamiento si.
            usadas += generador.randint(0, len(consulta))
        else:
            textos = [normalizar(f["respuesta"]) for _, f in candidatas]
            usadas += sum(1 for t in textos if t == normalizar(elegida["respuesta"]))

        router_fila = respuestas[fuente][disponibles[0]]
        referencia = str(original["referencia"]) if original.get("referencia") is not None else None
        keywords = [str(k) for k in (original.get("keywords") or [])]

        veredicto_tejido = juez.puntuar_una(
            ident,
            str(elegida["respuesta"]),
            referencia,
            keywords,
            calibracion=float(elegida["confianza"]),
        )
        veredicto_router = juez.puntuar_una(
            ident,
            str(router_fila["respuesta"]),
            referencia,
            keywords,
            calibracion=float(router_fila["confianza"]),
        )
        resuelve_tejido = veredicto_tejido.nota >= UMBRAL_RESUELTA
        resuelve_router = veredicto_router.nota >= UMBRAL_RESUELTA
        if resuelve_tejido and not resuelve_router:
            solo_tejido += 1
        elif resuelve_router and not resuelve_tejido:
            solo_router += 1
        elif resuelve_tejido:
            ambas += 1

        resueltas_tejido += int(resuelve_tejido)
        resueltas_router += int(resuelve_router)
        tokens_tejido += sum(int(f["tokens"]) for _, f in candidatas)
        tokens_router += int(router_fila["tokens"])

        por_categoria.setdefault(categoria, {"tejido": 0.0, "mejor_celula": 0.0, "n": 0})
        mejor_nota = max(
            juez.puntuar_una(
                ident,
                str(f["respuesta"]),
                referencia,
                keywords,
                calibracion=float(f["confianza"]),
            ).nota
            for f in respuestas[fuente].values()
        )
        por_categoria[categoria]["tejido"] += veredicto_tejido.nota
        por_categoria[categoria]["mejor_celula"] += mejor_nota
        por_categoria[categoria]["n"] += 1

    if barajado == "tokens":
        # Reparto al azar del TOTAL, manteniendo la suma. Un intercambio no es un barajado: le da
        # al tejido los tokens del router y convierte la desventaja en ventaja.
        total = tokens_tejido + tokens_router
        cuota = generador.random()
        tokens_tejido = int(total * cuota)
        tokens_router = total - tokens_tejido

    ganadas: list[str] = []
    for fila in por_categoria.values():
        fila["tejido"] /= max(1, fila["n"])
        fila["mejor_celula"] /= max(1, fila["n"])
    for categoria, fila in por_categoria.items():
        if fila["tejido"] > fila["mejor_celula"]:
            ganadas.append(categoria)

    return {
        "solo_tejido": solo_tejido,
        "solo_router": solo_router,
        "ambas": ambas,
        "discordantes": solo_tejido + solo_router,
        "tareas": len(por_categoria) and sum(f["n"] for f in por_categoria.values()),
        "resueltas_tejido": resueltas_tejido,
        "resueltas_router": resueltas_router,
        "tokens_tejido": tokens_tejido,
        "tokens_router": tokens_router,
        "cobertura_tejido": 1000.0 * resueltas_tejido / max(1, tokens_tejido),
        "cobertura_router": 1000.0 * resueltas_router / max(1, tokens_router),
        "consultadas": consultadas,
        "usadas": usadas,
        "por_categoria": por_categoria,
        "categorias_ganadas": ganadas,
    }


def binomial(k: int, n: int) -> float:
    """`p` de dos colas para `k` exitos de `n` con `p0 = 0,5`.

    Se suma la cola **corta** —`min(k, n - k)`— y se dobla. Una version anterior sumaba la cola
    larga y devolvia `p = 1,0` donde el valor es 0,0768. Se valida reproduciendo `4,77e-07` con
    `k = 0, n = 22`, que es la cifra publicada en la ronda 80.
    """
    if n == 0:
        return 1.0
    from math import comb  # noqa: PLC0415

    extremo = min(k, n - k)
    cola = sum(comb(n, i) for i in range(extremo + 1)) / (2**n)
    return min(1.0, 2 * cola)


def ejes_de(cifras: dict[str, Any]) -> dict[str, Any]:
    """Los cuatro estados en `[0, 1]`.

    # La coherencia cambio de denominador, y hay que decirlo

    La ronda 81 publico `consultadas / disponible` = 3/6 = **0,5000**. Esa cifra **no depende del
    banco**: es una constante de diseno, y una constante no puede ser el estado de un eje que se
    quiere medir. Su control negativo lo demostro: barajar no la movia.

    El estado pasa a `usadas / consultadas`, que es el **aprovechamiento** y si varia. La cifra de
    R80 se sigue publicando en `valores`, pero no puede ser el estado: un eje cuya cifra no puede
    cambiar con el sistema no es un eje.
    """
    capacidad = cifras["solo_tejido"] / cifras["discordantes"] if cifras["discordantes"] else 0.5
    cobertura = (
        min(1.0, cifras["cobertura_tejido"] / cifras["cobertura_router"])
        if cifras["cobertura_router"]
        else 0.0
    )
    coherencia = cifras["usadas"] / cifras["consultadas"] if cifras["consultadas"] else 0.0
    versatilidad = min(1.0, len(cifras["categorias_ganadas"]) / CATEGORIAS_EXIGIDAS)
    return {
        "capacidad": {
            "estado": round(max(0.0, min(1.0, capacidad)), 6),
            "p": round(binomial(cifras["solo_tejido"], cifras["discordantes"]), 9),
            "solo_tejido": cifras["solo_tejido"],
            "solo_router": cifras["solo_router"],
            "discordantes": cifras["discordantes"],
        },
        "cobertura_coste": {
            "estado": round(max(0.0, min(1.0, cobertura)), 6),
            "tejido": round(cifras["cobertura_tejido"], 4),
            "router": round(cifras["cobertura_router"], 4),
        },
        "coherencia": {
            "estado": round(max(0.0, min(1.0, coherencia)), 6),
            "usadas": cifras["usadas"],
            "consultadas": cifras["consultadas"],
            "consultadas_sobre_disponible": round(
                cifras["consultadas"] / (max(1, cifras["tareas"]) * DISPONIBLES), 4
            ),
        },
        "versatilidad": {
            "estado": round(max(0.0, min(1.0, versatilidad)), 6),
            "ganadas": cifras["categorias_ganadas"],
        },
    }


def desenlace(real: float, barajado: float, eje: str) -> str:  # noqa: PLR0911
    """Uno de los tres desenlaces de R92, segun cuanto cae la senal al destruir su supuesto.

    # Por que la lectura depende del eje, y no es una excusa

    Los cuatro ejes no son la misma clase de medida:

    - `capacidad` y `cobertura_coste` son **magnitudes**: mas es mejor, y el barajado tiene que
      bajarlas. Si no bajan, lo medido no era la senal.
    - `coherencia` es una **proporcion estructural**: cuantas de las consultadas se aprovechan. No
      depende de que la respuesta corresponda a la tarea, asi que su barajado es otro —el uso— y
      lo que se comprueba es que el valor real **no sea peor que el azar**. Un eje cuyo valor real
      esta por debajo del azar no mide capacidad: mide que el sistema aprovecha menos que tirar un
      dado, y eso hay que decirlo con esas palabras.
    - `versatilidad` es una **cuenta de victorias**: con 0 victorias no puede caer, porque ya esta
      en el suelo. Su control comprueba lo contrario, que el barajado **no fabrique victorias**.
      Un eje que no inventa victorias al barajar no es un artefacto.

    Args:
        real: La senal medida sin barajar.
        barajado: La senal con el supuesto destruido.
        eje: El nombre del eje, que decide la lectura.

    Returns:
        `efecto real`, `fragil` o `artefacto`.
    """
    caida = real - barajado
    if eje == "versatilidad":
        # Cuenta de victorias: lo que se comprueba es que barajar no las fabrique.
        if barajado > real + CAIDA_MINIMA:
            return "artefacto"
        return "efecto real" if real > 0 else "fragil"
    if eje == "coherencia":
        # Proporcion estructural: se compara contra el azar **en las dos direcciones**.
        #
        # Un eje que se aparta del azar mide algo; un eje que coincide con el azar no. Y apartarse
        # por debajo es un hallazgo, no un artefacto: significa que el sistema aprovecha menos que
        # tirar un dado, y eso resta capacidad. Llamarlo `artefacto` seria retirar el eje
        # precisamente cuando acaba de encontrar lo que se buscaba.
        distancia = real - barajado
        if abs(distancia) < CAIDA_MINIMA:
            return "artefacto"
        if distancia > 0:
            return "efecto real"
        return "efecto real (negativo)"
    if caida >= CAIDA_MINIMA:
        return "efecto real"
    if caida > 0:
        return "fragil"
    return "artefacto"


def main() -> int:
    """Mide los dos bancos, aplica los cuatro controles y escribe los artefactos.

    # Por que `--salida`

    La ronda 87 (R118) re-mide los mismos bancos con el juez corregido y **no puede** reescribir
    `ejes-ciegos-v82.json`: ese artefacto es la fuente de la cifra publicada de `v4.3.4` y un
    artefacto fechado no se reescribe. `--salida v87` escribe `ejes-ciegos-v87.json` al lado, sin
    tocar el `v82`, y los dos conviven con el juez que los produjo declarado en cada uno.
    """
    solo_salida = next(
        (a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--salida=")),
        "v82",
    )
    tareas, respuestas = cargar()
    entorno = {"juez": TaskJudge(), "tareas": tareas, "respuestas": respuestas}

    pool = json.loads((EJEMPLOS / "pool-v81.json").read_text(encoding="utf-8"))
    notas = pool["notas_por_celda"]
    mejores = sorted(notas, key=lambda c: -float(notas[c]))
    print("\n=== EJES SOBRE DOS BANCOS CIEGOS ===\n")
    print(f"celulas por nota: {', '.join(f'{c} {notas[c]:.4f}' for c in mejores[:3])}")

    resultado: dict[str, Any] = {"generado_por": "scripts/measure-ejes-v82.py", "bancos": {}}
    contextos: dict[str, dict[str, Any]] = {}
    for nombre in ("ciego-1-v82.json", "ciego-2-v82.json"):
        banco = json.loads((EJEMPLOS / nombre).read_text(encoding="utf-8"))
        contexto = {"ids": banco["ids"], "mejores": mejores}
        contextos[nombre] = contexto
        cifras = puntuar_banco(entorno, contexto)
        ejes = ejes_de(cifras)
        print(f"\n{nombre} · {banco['tareas']} tareas · sello {banco['sello'][:12]}...")
        for eje, detalle in ejes.items():
            print(f"  {eje:<18} estado {detalle['estado']:.4f}")
        print(
            f"  capacidad: {cifras['solo_tejido']} / {cifras['discordantes']} "
            f"· p {ejes['capacidad']['p']} · coherencia {cifras['usadas']}/{cifras['consultadas']}"
        )
        resultado["bancos"][nombre] = {
            "sello": banco["sello"],
            "tareas": banco["tareas"],
            "fuente": banco["fuente"],
            "cifras": {k: v for k, v in cifras.items() if k != "por_categoria"},
            "por_categoria": cifras["por_categoria"],
            "ejes": ejes,
        }

    # --- control negativo, uno por eje, con SU supuesto destruido ------------------------
    nombre_banco = "ciego-1-v82.json"
    contexto = contextos[nombre_banco]
    real = ejes_de(resultado["bancos"][nombre_banco]["cifras"])
    barajados = {
        "capacidad": "tarea",
        "cobertura_coste": "tarea",
        "coherencia": "uso",
        "versatilidad": "categoria",
    }
    controles: dict[str, Any] = {}
    for eje, tipo in barajados.items():
        cifras = puntuar_banco(
            entorno,
            contexto,
            barajado=tipo,
            rng=random.Random(SEMILLA),  # noqa: S311 - semilla fija, no es criptografico
        )
        barajado = ejes_de(cifras)[eje]["estado"]
        senal_real = real[eje]["estado"]
        controles[eje] = {
            "senal_real": round(senal_real, 6),
            "senal_con_barajado": round(barajado, 6),
            "caida": round(senal_real - barajado, 6),
            "barajado": tipo,
            "desenlace": desenlace(senal_real, barajado, eje),
        }
        print(
            f"control {eje:<18} real {senal_real:.4f} · barajado {barajado:.4f} "
            f"· caida {controles[eje]['caida']:+.4f} · {controles[eje]['desenlace']}"
        )

    resultado["control_negativo"] = {
        "regla": "R92",
        "adr": "docs/adr/0122-negative-control-v82.md",
        "banco": nombre_banco,
        "semilla": SEMILLA,
        "caida_minima": CAIDA_MINIMA,
        "ejes": controles,
    }
    (EJEMPLOS / f"control-negativo-{solo_salida}.json").write_text(
        json.dumps(resultado["control_negativo"], ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    (EJEMPLOS / f"ejes-ciegos-{solo_salida}.json").write_text(
        json.dumps(resultado, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(
        f"\nescritos examples/control-negativo-{solo_salida}.json "
        f"y examples/ejes-ciegos-{solo_salida}.json"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
