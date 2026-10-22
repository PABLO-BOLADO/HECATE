# Crecimiento de la inteligencia: composición, profundidad y fusión

> Cifras **[citado]** = del informe de investigación del proyecto. **[medido aquí]** =
> reproducible con los tests de este repositorio.

## 1. El principio: sustrato congelado

Las tres operaciones de crecimiento de HECATE descansan en la misma idea: **no se reentrena
el modelo, se le añade capacidad encima**. El sustrato (embeddings y tronco) no cambia, y
eso es lo que evita el olvido catastrófico: si un peso no se toca, no se puede olvidar nada.

```text
              sustrato congelado
                      │
     ┌────────────────┼────────────────┐
 compose_experts   grow_depth    merge_with_nash
 (media de logits)  (+1 capa)     (arbitraje por utilidad)
```

## 2. Composición: un MoE después de entrenar

Sobre un sustrato congelado, dos especialistas que comparten espacio de salida se combinan
**promediando sus logits**. No hay cambio arquitectónico, no hay reentrenamiento, no hay
pérdida de nada: el MoE aparece *después* del entrenamiento. Es la técnica de Growing
Transformers **[citado]**.

`python/hecate/telomerase/growth.py`:

```python
mixture = GrowingSubstrate(substrate=congelado).compose_experts([experto_a, experto_b])
logits = mixture(activaciones)  # media ponderada de los logits
```

`MixtureOfExperts` guarda los expertos **sin modificarlos** y comprueba en cada *forward*
que todos devuelven la misma forma. Si no coinciden, lanza `TelomeraseError` en lugar de
emitir un promedio de formas distintas, que sería basura silenciosa.

**El límite, dicho claro:** promediar logits exige que los expertos compartan espacio de
salida y tokenizador. Dos especialistas de dominios distintos pueden promediar *peor* que
cualquiera de los dos por separado. Componer no es gratis; compone lo que ya estaba
alineado.

## 3. Profundidad: apilar una capa y entrenar sólo esa

```python
report = GrowingSubstrate().grow_depth(modelo_secuencial, nn.Linear(2, 2), muestras)
report.final_loss < report.initial_loss  # mejora
report.compute_saved_ratio > 0.9  # el 90 % de los parámetros no se toca
```

`grow_depth` congela todos los parámetros del sustrato (`requires_grad_(False)`), apila la
capa nueva y optimiza **sólo** los parámetros de esa capa con AdamW. El informe devuelve la
pérdida antes y después, y la fracción de parámetros no entrenados.

La literatura reporta ahorros del orden del **80 % del cómputo** en expansión por capas,
y **3–5× de eficiencia** frente a entrenar el modelo completo, con las *scaling laws* de
LLaMA3 y DeepSeekV3 como evidencia **[citado]**. La expansión de anchura va por otra vía,
con ahorros del 20–200 % de FLOPs según la razón de expansión **[citado]**.

**Lo que este repositorio mide de verdad** es `compute_saved_ratio`, que es aritmética, no
una estimación de FLOPs: `parámetros_congelados / parámetros_totales`. Un test verifica que
supera 0.5 con un sustrato pequeño y 0.9 con uno grande **[medido aquí]**. El ahorro real
en tiempo de reloj depende del hardware y **no se ha medido**; el 80 % de la literatura es
una referencia, no un resultado de este código.

**El límite:** se entrena una capa, no *la mejor* capa. La ganancia depende de que el
sustrato ya contenga la representación útil. Si el sustrato es malo, apilar encima no lo
arregla.

## 4. Fusión: FedAvg no siempre es lo correcto

`merge_messages` (telomerasa) pondera por número de muestras. Eso asume que todos los
contribuyentes merecen la misma confianza **por muestra**. Cuando un nodo tiene una
distribución opuesta a la del resto, su volumen de datos lo convierte en el que más pesa —
justo el que más arrastra.

`merge_with_nash` cambia el criterio: pondera por **utilidad**, `u_i = 1/(loss_i + ε)`.

```python
merged = merge_with_nash([payload_bueno, payload_malo])  # el bueno pesa más
```

### La matemática, sin adornos

La solución de negociación de Nash del juego de reparto de pesos maximiza
`Π w_i · u_i` sujeto a `Σ w_i = 1`. El Lagrangiano da `w_i = -1/λ`, constante: **el reparto
uniforme, independientemente de la utilidad**. Es un resultado correcto y, para este
problema, inútil.

Por eso la implementación usa **arbitraje proporcional a la utilidad**:

```text
w_i = u_i / Σ_j u_j          (documentado en el docstring de nash_weights)
```

Con pérdidas 0.2 y 0.4 los pesos son 2/3 y 1/3 **[medido aquí]**. Es la misma idea que
persigue NAMEx —que colaboren en proporción a lo que aportan— dicha sin exagerar lo que
hace. NAMEx añade además **alineación de subespacios** entre expertos, y eso aquí **no** se
hace: la fusión es honesta pero incompleta.

Split-Merge y MergeME atacan el mismo problema con *task vectors* relativos y alineación de
expertos, sin reentrenamiento **[citado]**. No están implementados.

## 5. Cómo encaja con la telomerasa

Son dos ciclos distintos y complementarios:

| Ciclo | Qué mueve | Cuándo | Coste |
| --- | --- | --- | --- |
| **Telomerasa** (`telomerase_round`) | conocimiento **entre** nodos (LoRA + FedAvg) | periódico (`merge_interval`) | red + una ronda de entrenamiento local por nodo |
| **Crecimiento** (`compose`/`grow`/`merge`) | capacidad **dentro** del nodo | cuando hay hardware nuevo | entrenamiento de una capa o ninguna |

La telomerasa hace que el enjambre **sepa más**; el crecimiento hace que **pueda más**. Un
nodo nuevo puede recibir el conocimiento colectivo en su primera ronda y además aportar
profundidad nueva al modelo.

## 6. Límites

* `compose_experts` promedia logits; no enruta por token como un MoE entrenado con
  *gating*. Es composición post-entrenamiento, no un router aprendido.
* `grow_depth` requiere un `nn.Sequential` (necesita saber dónde apilar). Un transformer con
  estructura interna exige un adaptador.
* `merge_with_nash` no alinea subespacios: dos adaptadores con bases rotadas pueden
  promediar mal aunque tengan buena pérdida.
* No hay medición de tiempo de reloj del crecimiento. El `compute_saved_ratio` es
  aritmética de parámetros.
