# ADR 0171 · El pool se poda antes de crecer: no se añade una célula 3B

- **Estado**: aceptado
- **Fecha**: 2026-11-09
- **Ronda**: 89
- **Reglas**: R41, R10, R71, R76, R94, R124, R134

## Contexto

La ronda 89 midió el pool por célula sobre `examples/emergence-raw-v2.json` (140 tareas × 6 células,
**cero generaciones nuevas**) y encontró algo que ninguna ronda anterior había medido:

| pool | aciertos de 140 |
| --- | ---: |
| top-1 (`llama-3.2-3b`) | 59 |
| **top-2 (+ `qwen2.5-3b`)** | **63** |
| top-3 | 61 |
| top-4 | 61 |
| top-5 | 61 |
| top-6 (completo) | 60 |

**Más células es peor a partir de dos.** La contribución marginal lo explica: **dos células aportan**
(`llama-3.2-3b` +3, `qwen2.5-3b` +2) y **cuatro arrastran** (−2 cada una).

Y la que arrastra más caro es `smollm2-135m`: **8 aciertos de 140** con **10 618 tokens**, el coste
más alto de las seis.

## La decisión

**No se descarga ni se compra una célula 3B.** Cuatro razones, cada una con su cifra o su regla:

1. **El tamaño del pool no es el cuello.** El pool de 2 rinde **más** que el de 6 (63 contra 60).
   Añadir un miembro a un grupo que ya está por encima de su óptimo no lo mejora por construcción.
2. **Las dos que aportan ya son las dos de 3B.** Una tercera 3B engorda el subconjunto que funciona y
   deja intacto el que arrastra. Lo que hay que hacer es **podar**, no crecer.
3. **El hardware está bloqueado** (R41, R10): ARM64 nunca se ha compilado, el laboratorio Docker no se
   ejecuta y no hay una segunda máquina física.
4. **R124** prohíbe abrir ronda con generaciones pendientes, y descargar un modelo sin ADR es lo que
   R41 y la §11 del encargo prohíben.

## Lo que sí se hace, y es lo contrario de crecer

**Podar el pool a las dos células que aportan** para la fase 4. No es una preferencia estética: es la
configuración que la tabla mide como máxima, con el criterio de orden **declarado antes** (aciertos en
solitario, disponible sin mirar el pool).

**Y se mide la célula que ya estaba en disco**, `qwen2.5-coder-1.5b` (1,04 GiB, fuera de `CELULAS`),
con el protocolo **copiado** del arnés (R3): 140 generaciones, dentro de R124. Entra si sube los
aciertos del pool de 2 sin multiplicar el coste; si no, queda fuera **con la cifra que lo dice**, no
con una frase.

## Por qué no se mide la matriz A/B/C/D

**Un solo `Specialist`.** Los roles declarados dan `qwen2.5-3b` como único `Specialist`; el resto son
`Multipotential` o `Reserve`. **R76 es explícito**: con menos de dos `Specialist` con modelo distinto,
la matriz es degenerada y **no se mide**.

**No se reasigna el rol para poder medirla.** `llama-3.2-3b` acierta más que `qwen2.5-3b` (59 contra
58), y la tentación es declararlo `Specialist` para tener dos. Eso sería **rellenar un hueco con una
etiqueta**: R94/R100 piden par `(modelo, nicho)` único y **medido**, y un rol se gana con la
evidencia de un nicho, no con el recuento global.

## La propuesta que queda abierta, con su comando literal

R124 exige que lo no ejecutado sea `propuesta_con_ADR` con el comando literal:

```bash
# Solo con decisión explícita del titular (R41 condición B) y con ADR que la respalde.
# Sustituir <modelo> por el GGUF elegido; el resto del protocolo NO cambia (R3).
curl -L -o "C:/hecate-engines/models/<modelo>.gguf" "<url-del-modelo>"
.venv/Scripts/python.exe scripts/measure-celula-1.5b-v89.py   # adaptando CELDA y FICHERO
```

**No se ejecuta en esta ronda.** Queda declarado, con dueño (el titular) y criterio de cierre (una
tabla como la de §4 que muestre que el pool podado + la célula nueva supera 63).

## Consecuencias

- `docs/benchmarks/pool-v89.md` publica la curva, la marginal y la poda.
- `examples/pool-marginal-v89.json` es el artefacto canónico de la contribución por célula.
- `examples/model-inventory-v89.json` se **lee del disco**; un modelo en disco y fuera del arnés es una
  decisión pendiente y aparece como tal.
- **La fase 4 mide sobre el pool de 2.** Si el resultado empeora respecto de medir con 6, se publica:
  podar no es gratis y la tabla de la fase 4 lo dirá.
- **R38 sigue en +2,00.** Este ADR no mueve ningún umbral.

## Lo que no cambia

- **No se descarga nada** (R41, R10, §11 del encargo).
- **R71 sigue intacta**: un `Specialist` entra con score +0,02 **y** p-valor que baja **y** tokens
  ≤ +15 %. No se relaja para llenar la matriz.
- **La curva se publica con 6 puntos**, no solo con el máximo: un máximo sin la curva al lado invita a
  creer que el óptimo es el pool entero.
