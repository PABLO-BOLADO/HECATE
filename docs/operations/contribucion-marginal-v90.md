# La contribución marginal, celda a celda (v90 · T40)

> **Artefacto de T40.** La ronda 89 midió la contribución marginal de cada célula y la publicó en
> `examples/pool-marginal-v89.json`. Esta ronda **la cita**; no la vuelve a medir (R14: una medición
> no se re-mide sin reabrir su ADR, y aquí no hay nada que reabrir).

## 1 · Qué mide, y en qué dirección se lee

Quitar una célula del pool y medir cuánto baja el consenso de las que quedan. `delta_consenso`
negativo significa que **quitarla lo sube**: esa célula arrastra. Se publica con los tokens que
aporta al lado, porque una célula que aporta y cuesta el doble es otra decisión (R71).

## 2 · La tabla

| célula | aciertos sola | `delta_consenso` | `delta_verificacion` | tokens que aporta | lectura |
| --- | ---: | ---: | ---: | ---: | --- |
| `llama-3.2-3b` | 59 | **+3** | **+4** | 5 786 | **aporta** |
| `qwen2.5-3b` | 58 | **+2** | **+7** | 2 829 | **aporta** |
| `qwen2.5-0.5b` | 35 | −2 | −4 | 4 444 | arrastra |
| `qwen2.5-coder-0.5b` | 31 | −2 | 0 | 4 294 | arrastra |
| `smollm2-360m` | 24 | −2 | −5 | 5 883 | arrastra |
| `smollm2-135m` | 8 | −2 | −5 | 10 618 | arrastra |

`aportan`: dos. `arrastran`: cuatro. `neutras`: ninguna.

## 3 · Lo que esta tabla decide, y es lo que decide la fase 4

El pool completo resuelve **53** tareas con **33 854** tokens. Las dos células que aportan resuelven
**63** con **8 615**. Es decir: **quitar las cuatro que arrastran sube diez tareas y baja 25 239
tokens**.

Eso no lo decide esta tabla sola —lo mide la tabla por `k` de T39—, pero sí dice **por qué** la curva
baja a partir de dos: la tercera célula del ranking es `qwen2.5-0.5b`, que arrastra en las dos
columnas.

## 4 · La trampa que esta tabla documenta

`smollm2-135m` acierta **8 de 140** y aporta **10 618 tokens**, el 31 % del gasto del pool. Quitarla
**sube** el consenso de las demás en 2 y la verificación en 5. Es el caso extremo de lo que la ronda
89 llamó «componer no es acertar», y en esta ronda reaparece dos veces más:

- la célula de 1,5 B **sube** `componen` de 8 a 20 y **baja** las resueltas de 63 a 60
  (`pool-decision-1.5b-v89.json`, `decision: "queda fuera"`);
- el pool de seis **compone** 36 tareas y resuelve 53; el de dos compone 8 y resuelve 63.

Tres artefactos, la misma dirección. **El indicador que sube cuando el sistema empeora está
identificado y no se usa como criterio.**

## 5 · Lo que este documento no afirma

- **No afirma** que el orden por aciertos en solitario sea el único orden posible. Es el que la
  ronda 89 publicó y el que la tabla por `k` recorre; un orden por categoría daría otra curva y no se
  ha medido.
- **No afirma** que las cuatro que arrastran sobren del sistema. R82 exige que el pool conserve seis
  células con roles `Reserve`; lo que dice esta tabla es que **no se consultan por omisión**, no que
  se borren. Eso es T46 y su artefacto es `examples/pool-v90.json`.
- **No re-mide**: cita. Si alguien quiere otra cifra, tiene que reabrir el instrumento (R138).

## 6 · Reproducirlo

```bash
.venv/Scripts/python.exe scripts/measure-pool-v89.py     # vuelve a emitir pool-marginal-v89.json
```

Cero generaciones nuevas: lee `examples/emergence-raw-v2.json`.
