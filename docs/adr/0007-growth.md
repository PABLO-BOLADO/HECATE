# ADR 0007 · Crecer por profundidad exige conexión residual y arranque en cero

- **Estado:** aceptado
- **Fecha:** 2026-10-23
- **Fase:** 5 del roadmap (`v0.13.0`)

## Contexto

Un enjambre tiene que poder aprender una capacidad nueva sin que se le olvide la anterior. La
forma obvia —seguir entrenando el modelo entero con los datos nuevos— provoca **olvido
catastrófico**: los pesos que resolvían la tarea vieja se mueven para resolver la nueva.

La alternativa que se implementó es congelar el sustrato y **apilar** una capa al final.

## Decisión

Apilar, sí, pero con dos detalles que resultaron no ser opcionales. Los tres pasos están en el
historial de este ADR porque los dos primeros **fallaron al medirse**.

### Intento 1 · capa apilada, sustrato congelado

`salida = capa_nueva(substrato(x))`, con pesos aleatorios pequeños.

**Resultado medido: 118 % de olvido.** El sustrato no se movió ni un peso, pero su salida pasaba
por una transformación nueva y sin entrenar. Congelar el sustrato no basta: lo que se destruye es
la **composición**.

### Intento 2 · conexión residual

`salida = substrato(x) + capa_nueva(x)`, con la capa nueva lineal y arranque en cero.

**Resultado medido: 73 % de olvido.** Mejor, y todavía inservible. Una actualización lineal puede
corregir en todo el espacio, pero **no puede localizar** la corrección: para aprender algo nuevo
en una región, la mueve en todas.

### Decisión final · residual, arranque en cero y no linealidad

```text
salida = substrato(x) + Linear(Tanh(Linear(x)))
                          └── última capa inicializada a cero
```

Tres propiedades, cada una con su motivo:

1. **Residual**: la capa nueva sólo puede **sumar** corrección; no puede reemplazar la salida
   que ya funcionaba.
2. **Arranque en cero de la última capa**: en el momento de crecer, el modelo es *idéntico* al
   anterior.
3. **Capa oculta con `tanh`**: permite que la corrección valga cero donde no hay nada que
   aprender, que es lo que una transformación lineal no puede hacer.

**Resultado medido: 0,0 % de olvido y 95,7 % de mejora en la tarea nueva.**

### Composición, no sólo profundidad

`compose` combina **salidas** de especialistas con pesos proporcionales a `1/error`, con un suelo
(`DEFAULT_FLOOR = 0,05`). El suelo es la decisión importante: sin él, un especialista que empieza
mal nunca recibe peso y nunca se recupera, y además deja de poder medirse.

Medido con tres especialistas: error compuesto **1,054** frente al mejor especialista aislado
**1,110**.

## Consecuencias

**Buenas.**

- Crecer no cuesta nada de lo aprendido, y está medido, no supuesto.
- El criterio se puede incumplir: `GrowDepthReport::is_acceptable` devuelve `False` cuando la
  ganancia no llega, y hay un test que lo comprueba con un crecimiento deliberadamente malo.
- Componer supera al mejor especialista, que es lo que justifica tener varios.

**Malas.**

- **La tarea nueva tiene que ser compatible con la antigua.** Si dos mapeos se contradicen sobre
  las mismas entradas, ninguna arquitectura los satisface. Pedirle eso a este módulo sería pedirle
  un imposible, y el test lo refleja usando una corrección localizada.
- Se entrena **sólo** la capa nueva: es rápido y seguro, pero también limitado. Si la capacidad
  nueva necesita representaciones que el sustrato congelado no tiene, apilar no basta.
- El sustrato no se beneficia del crecimiento. Un `fine-tuning` completo sí lo haría, a cambio de
  olvidar.

## Verificación

- `tests/python/test_growth_depth.py` — 9 tests: olvido y ganancia, sustrato realmente congelado,
  crecimiento malo rechazado, validación de entradas, pesos por desempeño, suelo, composición.
- Las cifras de arriba se obtienen ejecutando ese mismo código.
