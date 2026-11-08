# ADR 0130 · Decisión de release: `v4.3.2`, con la errata y la composición dentro

- **Estado**: aceptado
- **Fecha**: 2026-11-08
- **Reglas**: R11, R38, R90, R98
- **Sustituye a**: la decisión de [`0123-release-v82.md`](0123-release-v82.md)
- **Ticket**: T63 de la ronda 83

## 1 · La decisión, en una línea

**Se emite `v4.3.2`.** No se emite `v4.4.0` porque **R38 sigue sin cumplirse**: el instrumento cambió,
no la capacidad del sistema, y la serie acumula **−4,03** contra `v4.3.0`.

## 2 · Los cuatro criterios, con su cifra

| criterio | umbral | medido | ¿cumple? |
| --- | --- | ---: | --- |
| **R38** · capacidad | **≥ +2,00** | **−4,03** (sin cambio en esta ronda) | **no** |
| **R51** · tickets en estado válido | 0 prohibidos, 0 aplazados | **10 `cerrado`, 3 `falsado`, 0 prohibidos** | **sí** |
| **R90** · comparación contra el release donde cambió | instrumento declarado | `contra: v4.3.0`, sin cambio de fórmula en esta ronda | **sí** |
| **R98** · errata publicada | cifra retractada y sustituida | `errata-coherencia-v83.md` + informe afectado apuntando a ella | **sí** |

**Basta un «no» de R38 para que la versión sea `.2`.**

## 3 · Por qué `.2` y no estirar

**Esta ronda no entrega capacidad: entrega dos correcciones.**

1. **Una errata**: la cifra de coherencia del `v4.3.1` era un artefacto del instrumento, y se retracta.
2. **Una métrica que puede caer**: `supervivientes / consultadas`, con suelo cero.
3. **Un módulo de composición** que sube la coherencia de `0,3333` a `0,5500` **sin coste en tokens ni
   en aciertos**.

**Ninguna de las tres es capacidad nueva.** La tercera es la única que cambia el comportamiento del
sistema, y su efecto medido **no mueve la cobertura**: 5,4952 frente a 5,4952 en el banco 1.

**Y hay un motivo más duro para no estirar el número:** un `.0` significaría que R38 se cumple, y esta
ronda **no ha medido capacidad nueva**. El delta de −4,03 es el del `v4.3.1` y sigue en pie.

## 4 · Lo que se entrega

| | valor |
| --- | --- |
| versión | **`v4.3.2`** |
| capacidad | **70,38 %** (sin cambio: es la del `v4.3.1`) |
| delta contra `v4.3.0` | **−4,03** |
| pasos de la puerta | **85** (eran 79) |
| ADR | **125** (eran 120) |
| coherencia · banco 1 | **0,3333 → 0,5500** pasando a consenso numérico |
| coherencia · banco 2 | **0,3333 → 0,4389** con unión corroborada |
| coste de componer | **0 tokens, 0 generaciones** |
| cobertura | **sin cambio** (5,4952 frente a 5,4952) |
| bugs del enunciado | **3 falsados, 1 confirmado** |
| tickets de la fase | **10 cerrados, 3 falsados, 0 prohibidos** |

## 5 · Lo que este ADR no permite

- **No permite llamar «mejora de capacidad» a esta ronda.** La coherencia sube; la cobertura y la
  capacidad no.
- **No permite comparar `0,3750` con `0,5500`.** Son dos definiciones con suelos distintos (1/3 y 0).
- **No permite declarar R93 cumplida.** Exige `2/3` en la mitad de las tareas; hay 38,8 % y 30,0 %.
- **No permite borrar la cifra retractada del histórico.** Queda publicada en la errata con su código.

## 6 · La lectura que queda escrita

> **Se retracta una cifra y no se sube ninguna otra.** El `v4.3.1` publicó «el tejido usa su cómputo
> peor que el azar»; era el instrumento. Lo que queda demostrado es peor para el tejido que lo que
> decía aquella frase: **consulta tres células, usa una y paga las tres**, y su cobertura es **0,42× y
> 0,52× la del router** con el mismo juez y el mismo banco.

Y una cosa buena, pequeña y verdadera: **componer cuesta cero**. La coherencia sube de `1/3` a `0,5500`
sin gastar un token más. Lo que no sube es el acierto, porque **corroborar no es sintetizar** — y
sintetizar cuesta una generación que esta ronda no ha pagado.
