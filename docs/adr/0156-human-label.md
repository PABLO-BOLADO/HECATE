# ADR 0156 · La etiqueta humana no la pone el sistema

- **Estado**: aceptado
- **Fecha**: 2026-11-08
- **Ronda**: 88
- **Reglas**: R125, R120, R84

## Contexto

La ronda 87 dejó la auditoría del juez (R120) como `propuesta_con_ADR` con este motivo:

> «el etiquetado a ciegas de 21 respuestas exige una persona que decida `correcta` / `parcial` /
> `incorrecta` antes de ver la nota del juez. Un agente no puede ocupar el lugar del humano sin
> anular la condición que hace valiosa la auditoría: sería el juez comprobándose otra vez.»

**El motivo es correcto y la conclusión era incompleta.** Es cierto que un agente no puede poner la
etiqueta. Lo que sí puede —y es lo que faltaba— es **construir el instrumento**: la hoja ciega, el
ingeridor y el protocolo. La ronda 87 declaró el hueco y no entregó ni la hoja.

Resultado: el hueco no era «falta una persona para 15 minutos», era «falta todo el instrumental y
además una persona». El primero se puede dejar pendiente; el segundo no.

## Opciones consideradas

| opción | motivo del descarte |
| --- | --- |
| **A** · que el agente etiquete y se declare «aproximado» | anula la condición: el juez se comprobaría a sí mismo. Es el defecto que R120 cierra |
| **B** · usar un modelo grande como juez de referencia | sustituye un juez por otro sin suelo declarado; κ entre dos modelos no dice nada sobre corrección |
| **C** · dejar el hueco como está, otra ronda | es lo que ya pasó dos veces |
| **D** · **entregar hoja + ingestor + protocolo; la etiqueta la pone una persona o el hueco sigue** | **elegida** |

## La decisión

El repo entrega **tres piezas** y no pone la cuarta:

1. **La hoja ciega** — `examples/juez-hoja-ciega-v88.json`: 21 respuestas (3 por categoría × 7),
   elegidas por **sorteo con semilla declarada**, y **sin la columna de la nota del juez**. La semilla
   va escrita para que el sorteo se pueda repetir; sin ella, «al azar» es «las que me parecieron».
2. **El ingestor** — `scripts/auditar-juez.py --etiquetas <fichero>`: calcula la matriz de confusión
   3×3, el **acuerdo observado** y el **κ de Cohen** con su intervalo. El acuerdo observado se publica
   aparte porque el κ solo se puede auditar si se ven sus dos componentes (observado y esperado).
3. **El protocolo escrito** — `docs/operations/auditoria-juez-v88.md`: las tres condiciones que hacen
   valiosa la etiqueta (a ciegas, corrección y no coincidencia, sorteo con semilla).

Y la cuarta pieza —**la etiqueta**— la pone una persona. Si no hay persona, el hueco sigue declarado
y **no se autorrellena**.

### La regla del κ

| κ | qué significa | qué se hace |
| --- | --- | --- |
| **≥ 0,40** | acuerdo moderado o mejor | el juez **sirve** para decidir capacidad |
| **< 0,40** | acuerdo pobre | el juez **no sirve** para decidir capacidad, y se declara cuello con nombre |

0,40 es el umbral de Landis & Koch para «moderado». No se elige por conveniencia: por debajo de 0,40
el acuerdo es indistinguible del que dos criterios distintos darían por azar razonable, y entonces la
cifra de capacidad medida con ese juez es **indicativa**, no demostrativa.

**Y si κ < 0,40, cada cifra que use el juez lo dirá.** No se retira el juez —sin él no hay
corrección— pero la cifra deja de presentarse como demostración.

## Consecuencias

- `check-rules.py --solo-etiqueta-humana` (paso 103) comprueba que la hoja existe, que tiene 21
  entradas, que declara su semilla y que **no lleva la columna del juez**. Lo último es lo que impide
  que alguien «arregle» el hueco copiando la nota.
- El ingestor se prueba con etiquetas sintéticas: κ = 1,0 con acuerdo perfecto, κ = 0 con acuerdo
  nulo, κ negativo con acuerdo peor que el azar. Un ingestor que solo sabe dar números altos no
  distingue.
- `examples/juez-auditoria-v87.json` **no se reescribe** (documento fechado): se añade `v88` al lado.

## Lo que este ADR no hace

No convierte al sistema en juez de sí mismo por la puerta de atrás. La hoja ciega se entrega **sin**
la nota del juez precisamente para que el etiquetador no pueda anclarse. Si alguien rellena las
etiquetas mirando la nota, la auditoría deja de valer y el fichero lo delatará: lleva la fecha y la
firma de quien etiquetó, y volver a etiquetar después de ver la nota invalida el ejercicio.
