# ADR 0105 · R76 · La matriz A/B/C/D exige ≥2 Specialist reales

- **Estado:** aceptado, **vinculante**
- **Fecha:** 2026-11-06
- **Cumple:** R76 · R64 · R71

## 1 · El hecho que obliga

La configuración **A · Specialist fijo vale 0,0000** desde la ronda 76. El diagnóstico del [ADR 0099](0099-no-second-specialist.md)
es que **el pool tiene un solo especialista**: `qwen2.5-3b`, con nichos en matemáticas y razonamiento.

**Consecuencia lógica que llevaba cuatro rondas sin escribirse:**

> Si A vale 0 **porque A no existe**, entonces la comparación A/B/C/D **no ha medido la
> especialización**. Ha medido que un pool sin especialistas no puede especializarse. **Son dos cosas
> distintas y la segunda no hacía falta medirla.**

Y hay una segunda consecuencia, más incómoda: **la configuración C gana a A y a B en 3 de 3
dimensiones**, lo que se publicó como evidencia a favor del híbrido. **Pero ganar a un cero no es
ganar.** C gana a A porque A no puede competir.

## 2 · La decisión

**La matriz A/B/C/D no se mide si el pool no tiene ≥2 células con rol `Specialist` y nichos
distintos.** Y las condiciones para que un especialista cuente siguen siendo las del [ADR 0096](0096-specialists-with-criterion.md):

| condición | umbral |
| --- | ---: |
| gana en su nicho con **Holm** corregido | `p` corregido significativo |
| margen sobre el segundo | **Δ ≥ 0,10** |
| contribución marginal al tejido | `score` **≥ +0,02** |
| `p` de la prueba de signos | **estrictamente menor** |
| tokens | **≤ +15 %** |

**Las cinco, no tres.** El ADR 0096 fijó tres para añadir una célula; este añade las dos primeras
porque un especialista que no **es** especialista no sirve para medir especialización.

## 3 · Si no hay un segundo especialista, qué se hace

**No se mide la matriz. Se documenta por qué, y la pregunta se declara abierta.**

Eso es lo que manda R51: un ticket que no se puede cerrar se cierra con `propuesta_con_ADR` y los
cinco campos, y aquí el ADR es este. **No se publica una matriz degenerada como si fuera una medición.**

**Lo que sí se publica** es el análisis del pool con las cifras: cuántas células hay, qué nichos cubre
cada una, y **qué modelo haría falta** para tener el segundo especialista. Si el modelo no está en la
máquina, se dice — y eso convierte «falta hardware» en una afirmación medida, no en una excusa.

## 4 · El estado medido del pool, hoy

| célula | rol | nichos |
| --- | --- | --- |
| `qwen2.5-3b` | **specialist** | matemáticas, razonamiento |
| `llama-3.2-3b` | multipotential | — |
| `qwen2.5-coder-0.5b` | multipotential | — |
| `qwen2.5-0.5b` | reserve | — |
| `smollm2-360m` | reserve | — |
| `smollm2-135m` | reserve | — |

**1 especialista de 6.** Y el [ADR 0099](0099-no-second-specialist.md) midió **veinte** sustituciones
sobre las cuatro categorías sin nicho: **las veinte empeoran el `score`** (la mejor, −0,0007). Es
decir: **el segundo especialista no se puede fabricar reordenando las seis células; hace falta un
modelo que no está.**

## 5 · Lo que este ADR prohíbe

- **Prohibido publicar una matriz A/B/C/D con una configuración en cero por construcción** sin la
  advertencia en la misma tabla.
- **Prohibido contar como especialista una célula que gana por margen < 0,10.**
- **Prohibido añadir una célula al pool solo para que A no valga cero.** Si no cumple las cinco
  condiciones, no entra; y si no entra, la pregunta sigue abierta, que es la verdad.
- **Prohibido usar la victoria de C sobre A como evidencia de nada** mientras A valga 0 por
  construcción.

## Verificación

`python scripts/check-rules.py --solo-pool-specialist`, **paso 63** de `verify.sh`: cuenta los
`Specialist` con nichos distintos en `examples/expert-profiles-v4.json`, exige **≥ 2** para que exista
la matriz, y si hay menos exige que `docs/benchmarks/pool-v79.md` declare el conteo, el motivo y **qué
modelo falta**.
