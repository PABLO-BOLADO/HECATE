"""Escribe `rounds/v95/ledger.json` con los 86 tickets y las 10 fases declarados en el prompt 95.

# Por que existe este script y no se usa `estado-ronda.py --iniciar`

El §5 y el T3 del prompt 95 mandan ejecutar:

    .venv/Scripts/python.exe scripts/estado-ronda.py --iniciar 95 --fases 10 --tickets 86

`scripts/estado-ronda.py` es de **solo lectura** y no acepta ningun argumento: su docstring lo dice
(«No escribe») y su `main()` ignora `sys.argv` salvo `--ronda` y `--json`. Ya paso en la ronda 94,
donde el §5 documentaba los mismos dos comandos y el libro tuvo que escribirse a mano; el hallazgo
quedo anotado en `nota_hallazgo_ledger` de `rounds/v94/ledger.json`. **Es la segunda ronda con el
mismo comando inexistente**, y por eso esta vez el generador se deja en el arbol: R21 (script roto
es un bug) y R145 (una regla que no gobierna se ejecuta o se retira).

# Los estados

`abierto` y `cerrado` son los unicos que usa el generador. R131 prohibe `pendiente`,

# El reparto

    8 + 8 + 8 + 10 + 12 + 10 + 10 + 10 + 4 + 6 = 86

que es el reparto del §6 y el del calendario del §9. La suma se comprueba al escribir y el script
sale con codigo 1 si no cuadra: un libro de obra con el reparto mal no es un libro de obra.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DESTINO = RAIZ / "rounds" / "v95" / "ledger.json"

# (fase, titulo de la fase, estimado_h, generaciones, [titulos de los tickets en orden])
FASES: list[tuple[int, str, float, int, list[str]]] = [
    (
        0,
        "La base, la puerta y el contador",
        7.0,
        0,
        [
            "Baseline con las doce cifras y los tres hechos demostrados",
            "Los tres hechos, con su comando, en el baseline",
            "El ledger",
            "Enumerar las 162 reglas y contrastarlas",
            "Las siete predicciones, selladas",
            "preflight.sh en verde, cronometrado, y sabiendo fallar",
            "El contador de reglas (la trampa del traspaso)",
            "ADR 0208 · la tesis de la ronda",
        ],
    ),
    (
        1,
        "H1 · Donde se van los tokens",
        6.0,
        0,
        [
            "La tabla por categoria, ejecutada",
            "Donde exactamente: preambulo, bloque de codigo, repeticion",
            "La primera frase contra el resto",
            "La cola que el p50 esconde (R163, primer borrador)",
            "La hipotesis del formato, con su aritmetica",
            "Publicar examples/formatos-v95.json",
            "ADR 0209 · el coste esta en dos categorias",
            "Cerrar H1 con su tabla",
        ],
    ),
    (
        2,
        "H3 · El juez y las dos categorias que no pueden aprobar",
        5.0,
        0,
        [
            "La formula efectiva, publicada (R165, primer borrador)",
            "El techo del instrumento, por categoria, con la referencia literal",
            "La contradiccion de depuracion, diagnosticada",
            "Decidir que mide el juez en esas dos categorias",
            "El precio de la calibracion ausente",
            "Emitir la hoja ciega de creatividad (R125)",
            "Publicar examples/juez-v95.json",
            "ADR 0210 · la nota efectiva y las dos categorias ilegibles",
        ],
    ),
    (
        3,
        "H2 · El eje, medido de una vez",
        10.0,
        140,
        [
            "El presupuesto de la ronda (R124/R157/R166)",
            "Sellar los dos bancos ciegos antes de medir (R72)",
            "Escribir scripts/measure-eje-v95.py",
            "Medir: 140 generaciones",
            "La prueba binomial, de dos colas",
            "Publicar examples/eje-capacidad-v95.json",
            "Contrastar P7",
            "Si p >= 0,05, el eje se declara no medible con su precio",
            "ADR 0211 · el cambio de instrumento del eje (R14)",
            "Cerrar H2 con el presupuesto ejecutado",
        ],
    ),
    (
        4,
        "Los tres formatos",
        12.0,
        120,
        [
            "Definir los tres formatos con su sha256 y su ADR",
            "Medir codigo (20 tareas) x 3 formatos",
            "Medir depuracion (20 tareas) x 3 formatos",
            "La tabla completa",
            "Contrastar P2 y P3",
            "Contrastar P4",
            "Elegir el ganador (puede ser uno distinto por categoria)",
            "Declarar el neto del banco entero como ESTIMACION (R60)",
            "R164 en check-rules.py, con su bloqueo",
            "Publicar examples/formatos-v95-resultados.json",
            "ADR 0212 · el formato que gana en dos categorias",
            "Cerrar la fase con el gasto real contra 120",
        ],
    ),
    (
        5,
        "El ganador sobre el banco entero",
        12.0,
        140,
        [
            "Sellar el banco canonico otra vez (R72)",
            "Medir las 140 tareas con el contrato ganador",
            "Verificar el truncamiento (R156)",
            "Los seis items del contrato, juntos (R152)",
            "El neto del banco, con su signo y sus cuatro cifras (R143/R164)",
            "Contrastar P5",
            "Si el neto es <= 0: NO se cablea",
            "Si el neto es > 0: cablear en el binario",
            "Que la formula lea el artefacto nuevo (R159)",
            "La capacidad con el contrato nuevo, y su delta",
        ],
    ),
    (
        6,
        "La manifestacion de los cuatro ejes",
        8.0,
        0,
        [
            "El eje de capacidad con su resolucion nueva",
            "La cobertura, con creatividad en su estado real",
            "La coherencia, re-verificada",
            "La versatilidad, quinta ronda con 0 de 5",
            "Suma de pasos minimos, recalculada",
            "Los cuatro ejes en una tabla",
            "Lo que tendria que ser cierto para que el tejido ganara una categoria",
            "Publicar docs/operations/resolucion-ejes-v95.md",
            "El tejido contra la mejor celula, por categoria, desde los volcados",
            "ADR 0213 · el estado de la manifestacion",
        ],
    ),
    (
        7,
        "La deuda del traspaso",
        6.0,
        0,
        [
            "check-constancia.py sobre la ronda 94",
            "El contador de reglas como test permanente",
            "Reconciliar techo-v94.md con la cifra canonica",
            "tokens_por_tarea como item nombrado del minor",
            "calidad_del_banco, misma operacion",
            "El hueco de la calibracion, con su precio",
            "Las etiquetas humanas: cuantas quedan",
            "audit-tickets.py: 0 huerfanos y backlog <= 15",
            "examples/palancas-v95.json (R150/R151)",
            "ADR 0214 · las condiciones de los dos items del minor",
        ],
    ),
    (
        8,
        "Techo, hardware y la decision",
        5.0,
        0,
        [
            "El techo, recalculado (R147)",
            "Los puntos por dolar, recalculados (R148)",
            "La condicion A, con la cifra de esta ronda (R148)",
            "ADR 0215 · la ruta al hardware, con cifra",
        ],
    ),
    (
        9,
        "Release y traspaso",
        6.0,
        0,
        [
            "La cascada de cifras, en el orden exacto",
            "Decision de release con la cifra final",
            "ADR 0216 · decision de release",
            "Publicar las falsadas, si las hay, con su tabla",
            "La puerta, desde el worktree, sobre el commit (R122/R127)",
            "Traspaso",
        ],
    ),
]

REPARTO_DECLARADO = [8, 8, 8, 10, 12, 10, 10, 10, 4, 6]


def main() -> int:
    reparto = [len(f[4]) for f in FASES]
    if reparto != REPARTO_DECLARADO:
        print(f"el reparto no cuadra: {reparto} != {REPARTO_DECLARADO}", file=sys.stderr)
        return 1
    total = sum(reparto)
    if total != 86:
        print(f"el total no es 86: {total}", file=sys.stderr)
        return 1

    fases = []
    tickets = []
    for fase, titulo, est_h, gen, titulos in FASES:
        ids = []
        for i, titulo_ticket in enumerate(titulos, start=1):
            numero = sum(len(f[4]) for f in FASES[:fase]) + i
            tid = f"T{numero}"
            ids.append(tid)
            tickets.append(
                {
                    "id": tid,
                    "fase": fase,
                    "titulo": titulo_ticket,
                    "estado": "abierto",
                    "artefacto": f"docs/operations/fase-{fase}-closures-v95.md",
                    "comando": f"python scripts/check-fase.py {fase}",
                    "estimado_h": round(est_h / len(titulos), 2),
                }
            )
        fases.append(
            {
                "id": fase,
                "titulo": f"Fase {fase} · {titulo}",
                "tickets": ids,
                "estado": "abierto",
                "artefacto": f"docs/operations/fase-{fase}-closures-v95.md",
                "verificado_con": f"python scripts/check-fase.py {fase}",
                "est_h": est_h,
                # R129 exige que la **clave** exista en todas las fases; `None` declara «aun no
                # medida», que es distinto de un cero y de copiar la estimacion.
                "real_h": None,
                "generaciones": gen,
                "sha": "",
            }
        )

    libro = {
        "ronda": 95,
        "base": "v4.3.12 (d3b30ab)",
        "tickets_declarados": 86,
        "reparto_declarado_en_el_prompt": REPARTO_DECLARADO,
        "reparto_contado_en_el_libro": reparto,
        "presupuesto_declarado": 440,
        "nota_de_estados": (
            "Los tickets y las fases no empezados usan `abierto`, no `pendiente`: R131 prohibe "
            "`pendiente` entre los estados validos. Al cerrar, el estado es `cerrado` si la "
            "hipotesis se confirmo, `falsado` si se midio y no, y `propuesta_con_ADR` si no se "
            "ejecuto. R51: los tres, con su tabla o con sus cinco campos."
        ),
        "nota_de_comandos": (
            "Cada ticket nace con el comando de la puerta de su fase y el acta de su fase como "
            "artefacto. Al cerrarlo se sustituyen por el artefacto propio y su comando literal, "
            "que es lo que R29 exige."
        ),
        "nota_hallazgo_ledger": (
            "El §5 y el T3 del prompt 95 mandan `estado-ronda.py --iniciar 95 --fases 10 "
            "--tickets 86` y `--hecho`. Ese script es de SOLO LECTURA y no acepta argumentos: su "
            "main() solo mira `--ronda` y `--json`. Es el mismo comando inexistente que la ronda "
            "94 documento en su propio libro, y por eso esta vez el generador queda en el arbol: "
            "`scripts/inicia-ledger-v95.py`."
        ),
        "nota_de_conteo": (
            "`--fases 10` del prompt y las diez fases enumeradas coinciden: 0 a 9. La suma de los "
            "rangos da 8+8+8+10+12+10+10+10+4+6 = 86, que es `tickets_declarados`."
        ),
        "siguiente_fase": 0,
        "cerrada": False,
        "fases": fases,
        "tickets": tickets,
    }

    DESTINO.parent.mkdir(parents=True, exist_ok=True)
    DESTINO.write_text(json.dumps(libro, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"escrito {DESTINO.relative_to(RAIZ)}")
    print(f"fases {len(fases)} · tickets {len(tickets)} · generaciones {sum(f[3] for f in FASES)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
