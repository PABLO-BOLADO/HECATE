# Diagnóstico del eje coherencia · T44

> **Qué decide este documento.** Si el eje no manifiesta, cuál de los tres cuellos lo limita y qué
> haría falta para moverlo. Las cifras salen de `examples/ejes-ciegos-v82.json`; no hay ninguna
> escrita a mano.

## 1 · La cifra

| banco | estado | control |
| --- | ---: | --- |
| ciego 1 (80 tareas) | **0.3750** | `efecto real (negativo)` |
| ciego 2 (60 tareas) | **0.3889** | el mismo, sobre el banco 1 |
| **nivel** | **`manifiesta`** | |

## 2 · El cuello

**NINGUNO DEL SISTEMA: EL DEFECTO LO SENALA EL CONTROL.**

De cada tres aportaciones del bus, se usa **una**. Y el control negativo demuestra que no es un empate: barajar el uso de las aportaciones da **mas** coherencia que el uso real. El tejido desaprovecha el bus **peor que el azar**.

## 3 · El dato que lo señala

Banco 1: 90 usadas de 240 consultadas = 0,3750. Barajado: 0,5208. La diferencia es **-0,1458**, o sea que el desperdicio no es ruido: es una perdida medible.

## 4 · Qué lo movería

Antes de consultar, comprobar si la aportacion puede cambiar la decision. Una aportacion que coincide con la que ya hay no aporta y no deberia contar como consultada.

**Coste**: 6 h de poda de aportaciones + 4 h de remedicion.

Este es el eje con el camino mas corto: **ya manifiesta**, y manifiesta en negativo, asi que cualquier arreglo del desperdicio se ve en la cifra sin tocar el pool.

## 5 · Lo que este diagnóstico no hace

- **No ataca el cuello.** Eso es la fase 4, y está declarado en el
  [`fase-4-closures-v82.md`](fase-4-closures-v82.md) con su medición y su desenlace.
- **No promete una cifra de subida.** Un cuello con nombre no es una mejora medida; es una hipótesis
  con un experimento detrás.
- **No cierra la línea.** R82: un eje que no manifiesta es un cuello con nombre y un plan, no un
  veredicto.

## 6 · Cómo se comprueba

```bash
.venv/Scripts/python.exe scripts/measure-ejes-v82.py
.venv/Scripts/python.exe scripts/check-rules.py --solo-control-negativo
```
