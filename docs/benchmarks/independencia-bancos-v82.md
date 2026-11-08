# Independencia entre los dos bancos ciegos · T28

> **Qué comprueba este documento.** Que los dos bancos de la fase 2 no comparten ni una tarea, ni un
> tema, ni un enunciado, y que su sello se reproduce desde sus propias tareas. Lo reproduce
> `scripts/check-independencia-phase2-v82.py`.

## 1 · Los dos bancos

| banco | tareas | sello | temas |
| --- | ---: | --- | ---: |
| `banco-ciego-1-v82.json` | 80 | `a366b6f8e5f47991…` | 10 |
| `banco-ciego-2-v82.json` | 80 | `d78b959a648a4845…` | 10 |

## 2 · Las cuatro comprobaciones

| comprobación | resultado | ¿pasa? |
| --- | --- | --- |
| `id` compartidos | **0** | **sí** |
| temas compartidos | **0** | **sí** |
| enunciados idénticos | **0** | **sí** |
| sellos distintos y reproducibles | sí | **sí** |

**Los dos bancos son disjuntos por construcción, no por suerte.** El banco 1 sale de diez temas de
oficios y vida práctica; el banco 2, de diez temas de ciencia y naturaleza. El script de construcción
**aborta** si hay intersección, así que un solapamiento no puede colarse sin que falle el build.

## 3 · Lo que esto NO demuestra

**Dos conjuntos disjuntos de un mismo generador no son dos réplicas independientes en el sentido
fuerte.** Las 160 tareas comparten:

- **las ocho plantillas** de enunciado, en el mismo orden;
- **el reparto de dificultad** por posición (`fácil·fácil·media·media·media·difícil·difícil·difícil`);
- **la misma persona** que eligió los temas.

Eso significa que un sesgo de la plantilla —por ejemplo, que las tareas de cinco líneas se contesten
peor que las de tres frases— **aparece en los dos bancos a la vez** y no se cancela al replicar. Un
diseño que quisiera cancelarlo necesitaría **dos generadores distintos**, y los dos de esta ronda
salen del mismo: ese es el techo de esta réplica, y se publica aquí en vez de en un anexo.

> **Decir «0 solapamiento» y parar ahí sería vender una independencia que no es la fuerte.** La
> independencia fuerte es de generador, y esta es de contenido.

## 4 · Cómo se comprueba

```bash
.venv/Scripts/python.exe scripts/check-independencia-phase2-v82.py --check
.venv/Scripts/python.exe scripts/build-blind-banks-phase2-v82.py --check
```

El primero verifica la disyunción y **recalcula los dos sellos**. El segundo reconstruye los bancos
desde su plan y comprueba que el `sha256` no se movió.

## 5 · Estado

**En verde.**
