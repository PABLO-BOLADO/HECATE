# ADR 0102 · R72 · La construcción ciega es ciudadana de primera

- **Estado:** aceptado, **vinculante**
- **Fecha:** 2026-11-06
- **Cumple:** R72 · refuerza R12 y R57

## 1 · El hecho que obliga

El efecto se ha medido cinco veces y **solo aparece en los bancos construidos antes de saber que el
efecto existía**, o en los que se construyeron con el mismo generador que el primero:

| banco | cómo se construyó | resultado |
| --- | --- | --- |
| P76, 40 tareas | buscando el efecto por primera vez | **6** con `p = 0,0156` |
| P77, 61 tareas | mismo generador, `--por-par 6` | **7** con `p = 0,0078` |
| P77, 49 validación | mismo generador, `--por-par 5 --desde 6 --invertir-pares` | **1** con `p = 0,50` |
| P78, 76 tareas (P2) | mismo generador, regla más blanda | **11** con `p = 0,00049` |
| P78, 68 validación (P2) | mismo generador, tareas 7-11 | **0** con `p = 1,0` |

**Todos los bancos salen del mismo fichero de 140 tareas y del mismo generador.** «Independiente»
significaba «otras tareas del mismo pool», no «construido sin saber qué funcionó».

Y el baseline de esta ronda encontró el mecanismo: **las 18 ganadoras de los dos bancos ampliados usan
todas la tarea de origen número 3** (y dos, la 5), y puntúan entre 0,6099 y 0,7493 con márgenes sobre
la mejor célula que bajan hasta **0,0176**. El banco de validación usa las tareas 7-11.

**Eso no es un efecto que aparece y desaparece: es un banco que contiene la tarea que cruza el umbral
y otro que no.**

## 2 · La decisión: qué hace ciego a un banco

Un banco es **ciego** si y solo si cumple las cinco condiciones, y las cinco se pueden comprobar:

1. **Fuente neutral.** Las tareas se generan desde una **lista de temas escrita antes** de mirar
   ningún resultado, y **no** desde «ejemplos parecidos a los que funcionaron». La lista vive en el
   repositorio con fecha anterior a la medición.
2. **Sin conocimiento previo.** Quien construye el banco **no ha visto** las cifras de las rondas 76 a
   78 mientras lo construye. Se declara explícitamente en la genealogía (R74).
3. **Sellado por hash antes de medir.** El fichero del banco se cierra con `sha256` y el hash se
   publica **con fecha anterior** a la medición, en `docs/benchmarks/banco-ciego-v79.md`.
4. **Sin solapamiento de tareas de origen con ningún banco anterior.** Se comprueba por
   `tarea_de_origen`, no por `id` — la lección del [ADR 0093](0093-independent-validation-bank.md).
5. **Dos bancos, dos fuentes.** El segundo banco usa **otra** lista de temas, no la misma con otro
   orden. Dos bancos de la misma lista no son dos bancos.

## 3 · El protocolo de sellado, en comandos

```bash
# 1. construir el banco
python scripts/build-blind-bank.py --fuente temas-a.txt --salida examples/banco-ciego-1-v79.json

# 2. sellarlo: escribe el hash y la fecha en el registro publico
python scripts/seal-bank.py examples/banco-ciego-1-v79.json \
    --registro docs/benchmarks/banco-ciego-v79.md

# 3. comprobar que el sello precede a la medicion (lo hace el paso 59 de verify.sh)
python scripts/check-rules.py --solo-ciego
```

**El paso 3 es el que da sentido a los otros dos.** Un hash publicado **después** de medir no prueba
nada: permite haber ajustado el banco hasta que saliera. Lo que se publica con el hash es **la fecha
del sello**, y la comprobación exige que sea anterior a la fecha de la medición con un margen de al
menos un minuto.

## 4 · Lo que este ADR prohíbe

- **Prohibido llamar «ciego» a un banco generado con el mismo generador y otra semilla.** Otra
  semilla sobre el mismo pool sigue siendo el mismo pool; el sesgo está en las tareas, no en el orden.
- **Prohibido tocar un banco sellado.** Si hay que corregir un error, se publica el error, se construye
  un banco nuevo y se sella aparte; el viejo se conserva con su hash y su medición.
- **Prohibido medir antes de sellar**, aunque sea «una prueba rápida». Una prueba rápida sobre un banco
  sin sellar lo convierte en un banco construido sabiendo el resultado.
- **Prohibido declarar `artefacto` con un solo banco ciego.** Hacen falta los dos (R75).

## 5 · Lo que este ADR **no** promete

**Un banco ciego no garantiza que el efecto exista.** Garantiza que, si aparece, no es porque el banco
se construyó para que apareciera. Es una condición necesaria y **no suficiente**: por eso hace falta
también la potencia declarada (R73) y la sensibilidad al umbral.

## Verificación

`python scripts/check-rules.py --solo-ciego`, **paso 59** de `verify.sh`. Exige:

- dos ficheros `examples/banco-ciego-*-v79.json` con `sha256` recalculable;
- una fila por banco en `docs/benchmarks/banco-ciego-v79.md` con `hash`, `fecha_sello` y
  `fecha_medicion`;
- `fecha_sello < fecha_medicion` para cada banco;
- **cero** `tarea_de_origen` compartidas con los bancos de las rondas 76-78.
