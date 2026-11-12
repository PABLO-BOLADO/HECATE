# Fase 6 · cierre · la curva calidad/brevedad, desde el binario

> **Ronda 92** · tickets **T52–T60** · 9 tickets · **83 generaciones** · real ≈ 0,6 h (estimado 9 h)
> Fase 5 publicada en `af7ff9a` · el acta de la curva en `curva-binario-v92.md`

| ticket | estado | artefacto | qué deja |
| --- | --- | --- | --- |
| **T52** | cerrado | docs/operations/curva-binario-v92.md | las cuatro variantes como banderas del binario, comprobadas por `/health` (§1) |
| **T53** | cerrado | docs/operations/presupuesto-generacion-v92.md | 83 generaciones declaradas antes de medir, 83 gastadas (§3) |
| **T54** | cerrado | examples/curva-calidad-tokens-v92.json | las cuatro variantes sobre las mismas 20 tareas, intercaladas y con el orden rotado |
| **T55** | cerrado | examples/curva-calidad-tokens-v92-analisis.json | la nota de las cuatro con el juez de tres componentes y sus dos componentes |
| **T56** | cerrado | docs/operations/curva-binario-v92.md | P5 falsada: 0,5658 frente a la banda 0,41–0,51 (§5) |
| **T57** | cerrado | examples/curva-calidad-tokens-v92-analisis.json | la curva completa en puntos netos, con los tres sumandos separados (R143) |
| **T58** | cerrado | examples/curva-calidad-tokens-v92-analisis.json | el óptimo dentro del rango medido: `una_frase`, +7,705 |
| **T59** | cerrado | examples/curva-calidad-tokens-v92-analisis.json | 11 de 20 pierden acierto; `c08` no es brevedad y `m02`/`m10` son el juez (§6) |
| **T60** | cerrado | docs/operations/fase-6-closures-v92.md | esta acta |

## 1 · Lo medido

| | `una_frase` | `corta` | `corta_con_razonamiento` | `larga` |
| --- | ---: | ---: | ---: | ---: |
| tokens | **13,90** | 30,65 | 38,25 | 96,00 |
| nota | 0,5437 | 0,5658 | 0,6187 | 0,5699 |
| p50 (ms) | **1 047,4** | 1 783,4 | 2 355,9 | 11 889,7 |
| neto (fórmula) | **+7,705** | +5,072 | +3,823 | 0,000 |

**El óptimo es `una_frase` y está dentro del rango medido.** Con 13,90 tokens satura las dos metas de
la fórmula (`1 430 ms` y `15 tokens`) y conserva 0,5437 de nota.

## 2 · Las dos cosas que esta fase cambia en lo que el repositorio creía

1. **Acortar no cuesta nota en el binario.** `corta` pierde 0,0041 frente a `larga`, y
   `corta_con_razonamiento` **gana** 0,0488. La ronda 91 había publicado −0,1356 para su variante
   corta. La diferencia no se resuelve a favor de ninguna de las dos: son bancos distintos (20 vs 140
   tareas) y modelos distintos (1,5b vs 3b), y compararlas sería exactamente el defecto que el
   repositorio tiene anotado. Lo que vale es la comparación interna, y es sólida.
2. **La instrucción canónica deja 16,75 tokens en la mesa.** «Responde de forma breve y directa»
   produce 30,65 tokens; «Responde en una sola frase» produce 13,90 y 2,63 puntos netos más. **No se
   adopta aquí**: cambiar el texto del contrato invalida todas las mediciones de longitud (R149.4) y
   obliga a re-medirlas juntas (R152). Queda como decisión con precio para la fase 7.

## 3 · El instrumento, comprobado dos veces

**La reproducibilidad con la fase 3**: mismas 20 tareas, mismo binario, otro día.
`corta` 31,30 → 30,65 (−2,08 %) · `larga` 95,60 → 96,00 (+0,42 %).

**Y la comprobación de que las variantes son las que dicen ser**: antes de cada generación, el arnés
pregunta a `/health` qué instrucción ejecuta el binario y falla si no es la de la variante. Las cuatro
ramas se probaron de verdad (`null`, contrato, y dos textos del operador) antes de gastar una sola
generación: la prueba de `subprocess.Popen` en Windows está en el registro de la sesión y confirmó que
el texto de 50 bytes viaja entero — `Start-Process` de PowerShell lo truncaba a `"Responde"`, y ese
defecto se habría comido la medición sin dejar rastro.

## 4 · P5 · falsada

> 0,46 ± 0,05 → **medido 0,5658**. Falsada por 0,0558 **por arriba**.

La banda se escribió antes de medir y no se mueve. La lectura fácil —«el formato corto es gratis»—
no se hace, por dos motivos: el banco es de 20 tareas y el de la ronda 91 era de 140, y el modelo es
el 1,5b frente al 3b. Se publica el número y se declara que **no es comparable**.

## 5 · Lo que no se cobra

`verbosidad_instruccion_sistema` sigue con **`puntos_cobrados: 0.0`**.

La fase 6 mide la curva; **cobrar es la fase 7** y R152 lo exige junta: los seis ítems que dependen de
la longitud comparten contrato de generación, así que se re-miden juntos o no se cobra ninguno.

## 6 · Deudas con nombre y precio

- **`una_frase` como texto del contrato**: +2,63 puntos netos y −16,75 tokens. Precio: re-medir los
  seis ítems del contrato en la fase 7 y **volver a medir la reproducibilidad**, que es barata (9 min).
- **El juez penaliza la brevedad en matemáticas**: `m02` 0,96→0,75 y `m10` 0,88→0,75 con el resultado
  correcto. Es del instrumento (la referencia trae procedimiento y el Jaccard lo premia), se declara y
  **no se retoca en esta ronda** (R14).
- **`c08` sigue sin quedarse corta** con ninguna de las tres instrucciones de chat: 96 tokens en las
  tres. Es «explica cómo», y la fase 3 ya la señaló.
- **La ley de latencia vale para el camino de chat**: acierta a 1,01–1,25 en las tres variantes de
  chat y falla a 2,20 en `larga` (`/completion`, otro prefill). Publicado con su cociente por
  variante.

## 7 · Verificación

```bash
.venv/Scripts/python.exe scripts/measure-curva-v92.py --seco   # 0 generaciones, el sello
.venv/Scripts/python.exe scripts/measure-curva-v92.py          # las 83, 9 minutos
.venv/Scripts/python.exe scripts/analiza-curva-v92.py          # la curva, P5 y T59
```

Cifras al cerrar la fase: **132 pasos** · **813** documentos · 187 ADR · 1 420 tests de Rust · 927 de
Python · **123 generaciones** declaradas en la ronda, **83** gastadas en esta fase.
