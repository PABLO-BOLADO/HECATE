# Protocolo de construcción ciega

- **Fecha:** 2026-11-06
- **Regla:** R72 · [ADR 0102](../adr/0102-blind-construction.md)
- **Por qué existe:** la genealogía de los seis bancos anteriores muestra que **todos son
  superconjuntos unos de otros** y todos salen de `judge-tasks.json`. Ninguno se construyó sin saber
  qué había funcionado. **Este protocolo construye los primeros bancos que sí.**

## 1 · El problema de la ceguera cuando el autor es un agente

Un protocolo que diga «quien construye no conoce las cifras previas» es **inverificable** si quien
construye es un agente que acaba de escribir el informe con esas cifras. Declararlo sería teatro.

**La solución es distinta y más fuerte: la ceguera no está en la ignorancia del autor, está en el
mecanismo.**

| mecanismo | por qué es ciego |
| --- | --- |
| **fuente neutral declarada antes** | las tareas salen de una lista escrita en un fichero, no de «ejemplos parecidos a los que funcionaron» |
| **emparejamiento determinista** | la regla de emparejamiento se fija antes y no depende de ninguna puntuación |
| **sin consultar `judge-tasks.json`** | ninguna tarea del banco ciego proviene del banco de 140 |
| **sellado por `sha256` antes de medir** | el banco no se puede ajustar después de ver el resultado |
| **reproducible** | cualquiera puede reconstruir el banco desde la fuente y comprobar el hash |

**Ventaja sobre «el autor no sabe»:** este protocolo se puede **auditar**. Un lector no puede verificar
lo que un autor recuerda; sí puede verificar que la regla es mecánica, que la fuente está declarada y
que el hash cuadra.

## 2 · La fuente neutral

Dos ficheros, escritos **antes** de construir:

| fichero | dominio | tareas de origen |
| --- | --- | ---: |
| `data/blind/temas-a.json` | vida cotidiana: geografía, música, unidades, comidas, animales | **49** |
| `data/blind/temas-b.json` | tecnología y deporte: hardware, lenguajes, récords, herramientas | **49** |

**Cada fuente cubre las siete categorías** del proyecto —`codigo`, `conocimiento`, `creatividad`,
`depuracion`, `matematicas`, `razonamiento`, `uso_herramientas`— con **siete tareas cada una**, para que
el emparejamiento cruzado no quede desequilibrado.

**Regla de oro de la fuente:** el contenido **no** puede coincidir con ninguna tarea de
`judge-tasks.json`. Se comprueba por `prompt` normalizado en `build-blind-bank.py`, que aborta si hay
una coincidencia.

## 3 · El emparejamiento, declarado antes

```text
para cada par de categorías (a, b) con a < b en orden alfabético:
    para i en 0..6:
        la tarea i de la categoría a se empareja con la tarea (i + desplazamiento) mod 7 de b
        desplazamiento = índice del par (para que no se repita siempre la misma pareja)
```

**Lo que esta regla NO mira:** ninguna puntuación, ningún resultado anterior, ni siquiera qué célula
gana cada categoría. **Es puramente estructural**, y por eso es ciega.

**Lo que sí garantiza:** que cada tarea de origen aparece un número parecido de veces y que ningún par
de tareas se repite.

**Lo que NO garantiza, y se dice:** que las tareas resultantes sean «componibles». Eso lo decide el
filtro de `célula_sola_puede` **después**, y las tareas que una célula sola resuelve se descartan — con
el mismo criterio que en todas las rondas anteriores, para que el banco no sea más fácil por diseño.

## 4 · El sellado

```bash
python scripts/build-blind-bank.py --fuente data/blind/temas-a.json \
    --salida examples/banco-ciego-1-v79.json --par-por-categoria 7
# escribe el fichero y, en el mismo paso, su sha256 sobre el array de tareas
```

El `sha256` se calcula sobre `json.dumps(tareas, sort_keys=True)` — **el contenido, no el fichero
entero** — para que un cambio de formato o de fin de línea no cambie la huella. Es la lección del
`.gitattributes` de este repositorio.

**El registro `docs/benchmarks/banco-ciego-v79.md` guarda:**

| campo | qué prueba |
| --- | --- |
| `hash` | el banco no se tocó después |
| `fecha_sello` | **el sello precede a la medición** |
| `fecha_medicion` | cuándo se midió |
| `fuente` | de dónde salieron las tareas |

**El paso 59 de `verify.sh` recalcula el hash y compara las dos fechas.** Un hash que no cuadra o un
sello posterior a la medición pone la puerta en rojo.

## 5 · La inferencia, que es donde se puede hacer trampa sin querer

Para medir `célula_sola_puede` hacen falta las respuestas de las seis células a las tareas de origen
nuevas. `scripts/measure-blind-responses.py` las genera **con el mismo protocolo que el resto del
proyecto**: un motor a la vez, calentamiento antes de medir, temperatura 0.

**Y aquí hay una decisión que se declara:** las respuestas se generan **después** del sello y **antes**
de puntuar. No se puede generar, mirar qué célula responde bien, y reordenar. El orden es:

```text
sellar  →  generar respuestas  →  puntuar  →  publicar
```

Cualquier otro orden rompe la ceguera, y el registro de fechas lo detectaría.

## 6 · Lo que este protocolo **no** hace

- **No garantiza que el efecto aparezca.** Garantiza que, si aparece, no es porque el banco se
  construyó para que apareciera. Es condición necesaria, no suficiente.
- **No elimina el sesgo del juez.** Si el `EmbeddingJudge` no captura composición, los dos bancos
  ciegos tampoco la verán. Ese sesgo se ataca en la Fase 5, no aquí.
- **No hace independientes las dos fuentes en sentido absoluto.** Las dos las escribe el mismo autor
  en la misma sesión. Son independientes en **contenido** (dominios distintos) y en **tareas de
  origen** (cero solapamiento), que es lo que se puede verificar.
