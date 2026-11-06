# ADR 0106 — Cierre de la línea de formulaciones de composición

- **Fecha:** 2026-11-06
- **Estado:** aceptado
- **Reglas:** R27, R69, R75 · relacionado con [ADR 0094](0094-composition-formulations.md),
  [ADR 0104](0104-fragile-or-artifact.md)

## 1 · Contexto

El proyecto midió cuatro formulaciones de composición de respuestas (P1 concatenar, P2 por paso, P3
primera frase, P4 por paso con confianza) sobre bancos compuestos desde la ronda 77. La ronda 78
comparó P1 y P2 **sobre las mismas 61 tareas** y P2 salió peor (`0,4061` contra `0,4590`). Quedaba por
resolver si P2 ganaría con un banco distinto y con material ciego.

## 2 · Decisión

**Se cierra la línea de "variar la forma de unir los textos" como vía para producir capacidad
emergente.** Las cuatro formulaciones se midieron en dos bancos ciegos y ninguna alcanzó
`score(P1) + 0,03` ni `p < 0,05`.

## 3 · Las cifras que lo deciden

| formulación | Δ sobre P1 en ciego 1 | Δ sobre P1 en ciego 2 | `p` ciego 1 | `p` ciego 2 |
| --- | ---: | ---: | ---: | ---: |
| P2 por paso | **−0,0673** | **−0,0406** | 1,000 | 0,500 |
| P3 primera frase | +0,0012 | +0,0052 | 0,125 | 0,500 |
| P4 paso + confianza | −0,0673 | −0,0406 | 1,000 | 1,000 |

**Ocho valores de `p`. El mínimo es 0,125, y en ese banco el control negativo también saca 3.**

## 4 · Por qué no se elige P3, que es la que más sube

Porque sube **0,0012** y **0,0052**. El juez que produce esos números es el mismo cuyo barajado empata
con la señal. Elegir una formulación por una diferencia de milésimas medidas con un instrumento cuya
resolución es de centésimas **es elegir ruido y llamarlo decisión**.

**Se adopta P1 por descarte**: es la referencia, no pierde contra ninguna, y cambiar sin motivo
demostrado solo añade una variable.

## 5 · Qué queda abierto

| abierto | por qué no se cierra aquí |
| --- | --- |
| composición **con verificación por paso** | no es una formulación de texto: exige comprobar el resultado de cada paso contra su referencia, y eso requiere un juez distinto |
| el pool con ≥ 2 `Specialist` | R76 bloquea: no hay candidato en disco ([`pool-nuevo-v79.md`](../benchmarks/pool-nuevo-v79.md)) |
| un juez que separe señal de barajado | es el requisito previo: ver [ADR 0104](0104-fragile-or-artifact.md) §7 |

## 6 · Consecuencias

- **Positivas:** el A/B de formulaciones deja de consumir rondas. Tres rondas gastadas en variantes de
  concatenación quedan cerradas con cifra.
- **Negativas:** la ronda 79 no entrega una formulación adoptada que mejore nada. Entrega **P1 por
  descarte**, que es lo que los datos permiten.
- **Neutras:** P4 se retira del arnés como formulación independiente, porque delega en P2 y produce
  resultados idénticos. Mantenerla daría la falsa impresión de cuatro intentos.

## 7 · Cómo se reabre

Con un juez que **no** reproduzca el valor real al barajar `requires`. Ese es el único desbloqueo: sin
él, cualquier formulación nueva se medirá con un instrumento que no distingue.
