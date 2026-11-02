# ADR 0056 — `v4.0.1`: inventario cerrado, ninguna vía cumplida

- **Estado**: aceptado
- **Fecha**: 2026-11-02
- **Versión**: `v4.0.0` → `v4.0.1`
- **Cumple**: la regla 31 del [ADR 0055](0055-no-orphan-tickets.md)
- **Medición**: [`route-verdict-v41.md`](../operations/route-verdict-v41.md) y
  [`ticket-audit.md`](../operations/ticket-audit.md)

## Contexto

El prompt 70 pedía `v4.1.0` con dos condiciones: **158/158 tickets resueltos con evidencia verificable**
y **≥1 vía cumplida con inferencia real**. Las dos se comprobaron.

## Lo que se cumplió

**El inventario, con la cifra corregida.** Son **151** tickets, no 158: 121 heredados de los prompts 64
a 68 más **30** del prompt 69, que tuvo treinta y no treinta y dos. Los siete que sobran no se ajustan
al enunciado; se corrigen contra la fuente y se publica.

Y lo que sí está cerrado, ahora de una forma que no depende de la memoria de nadie:

| estado | tickets |
| --- | ---: |
| `cerrado` | **92** |
| `falsado` | **10** |
| `eliminado_con_ADR` | **45** |
| `abierto_con_dueno` | **4** filas = **2** trabajos (`C3`, `C4`) |
| **`huerfano`** | **0** |
| total | **151** |

Cada fila tiene una **orden de shell** que la respalda y las 151 pasan al ejecutarse. El paso 25 de
`verify.sh` lo comprueba en cada push, y su control negativo está probado: cuatro verificadores falsos
salen `huerfano`.

## Lo que no se cumplió

| vía | umbral | medido | ¿cumple? |
| --- | --- | --- | :-: |
| **A** | 0,6009 con ≤ 14,8 tokens, o señal AUC > 0,80 | 21,5 tokens · **AUC 0,7671** [0,6713, 0,8502] | **no** |
| **B** | `p50 ≤ 1430 ms` con inferencia real | **2186 ms** (−4,7 %, IC95 [−169, −23]) | **no** |
| **C** | `uname -a` de ≥2 placas | **binario ARM64 real**, cero placas | **no** |

## Decisión

**Se emite `v4.0.1`.** La regla 31 es explícita: el inventario cerrado sin vía cumplida da parche de
versión, no versión menor.

Y se emite porque hay tres cosas nuevas que no existían en la `v4.0.0`, ninguna de ellas una vía
cumplida:

1. **El inventario ejecutable**: 151 verificadores, 0 huérfanos, control negativo probado, y un paso de
   puerta que impide que vuelva a haberlos.
2. **La vía B medida con inferencia real por primera vez**: `llama-server` 0.7.0-dev con el
   `qwen2.5-3b` de 2 104 932 768 B en dos nodos. Falsada con su umbral, con su intervalo.
3. **La vía C desbloqueada en software**: el «falta `aarch64-linux-gnu-gcc`» que se repitió cuatro
   prompts era un diagnóstico equivocado. Con zig, `ring` compila y hay **binario ARM64 de 7 247 808 B**.

## Por qué `v4.0.1` y no `v4.1.0`

Porque `v4.1.0` diría que el proyecto dio un paso en su objetivo, y el objetivo son las vías. Ninguna se
cumplió. Lo que avanzó es **la capacidad del proyecto de saber dónde está**, y eso se llama parche
porque no cambia lo que el binario responde.

Es la primera vez que el proyecto tiene las dos mitades de la frase a la vez: **la deuda cerrada y la
investigación sin resolver**, cada una con su número. Las anteriores tenían una de las dos y la fingían
completa.

## Consecuencias

- **Lo que se gana**: un release que no miente en ninguna de sus dos mitades. Los 151 tickets se pueden
  auditar con un comando; las tres vías tienen su cifra y su condición de reapertura.
- **Lo que se pierde**: el número `v4.1.0` que el prompt pedía. No se inventa.
- **Lo que queda en el backlog**: **dos** trabajos, `C3` y `C4`, y los dos son el mismo: **una placa
  ARM64**. Toda la deuda restante del proyecto cabe en una frase que se puede comprar.

## Condición de reapertura

`v4.1.0` se emite cuando alguna vía cumpla su umbral:

- **A**: una señal previa con AUC > 0,80 **e IC95 entero por encima**, o un banco ≥ 500 tareas que
  permita decidir;
- **B**: `p50 ≤ 1430 ms` en dos máquinas físicas, no en dos procesos de la misma;
- **C**: `uname -a` de una placa ARM64 ejecutando el binario que ya existe.

La tercera es la más cercana: **el binario está compilado y sobra hardware**.
