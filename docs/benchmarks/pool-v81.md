# Pool · el juez nuevo revela dos `Specialist` donde el viejo veía uno

> **Reglas:** R71, R76, R85 · [ADR 0105](../adr/0105-pool-specialists.md),
> [ADR 0114](../adr/0114-pool-two-specialists.md) · **Artefacto:** `examples/pool-v81.json`

## 1 · El resultado, en una frase

El candidato descargado (`qwen2.5-coder-1.5b`, 1 117 MB) **no cumple R71** y no entra. **Y aun así el
pool tiene dos `Specialist` con nichos distintos**, porque **el juez de tres componentes revela un
segundo nicho que el juez de una componente ocultaba**.

## 2 · La tabla de nichos, medida con el juez de tres componentes

| categoría | mejor célula | nota | ¿gana un nicho? |
| --- | --- | ---: | --- |
| `matematicas` | **`llama-3.2-3b`** | 0,7877 | sí |
| `codigo` | **`llama-3.2-3b`** | 0,7324 | sí |
| `conocimiento` | **`qwen2.5-3b`** | 0,6300 | sí |

**Dos células, dos nichos distintos, tres categorías ganadas.** `llama-3.2-3b` es
`Specialist(matematicas, codigo)` y `qwen2.5-3b` es `Specialist(conocimiento)`.

Con el juez de una componente, el perfil era otro: `qwen2.5-3b` salía primero en todo y el pool tenía
**un** `Specialist`. La diferencia no está en las respuestas —son las mismas 840— está en **el
instrumento**.

## 3 · Por qué es el juez y no el pool lo que cambió

Las respuestas de las seis células están medidas con `llama-server` real y no se han vuelto a
generar. Lo único que cambió es cómo se puntúan:

| | juez v4.3.0 | juez v81 |
| --- | --- | --- |
| qué mide | parecido con la referencia | corrección + razonamiento + calibración |
| `qwen2.5-3b` | primero | segundo en matemáticas y código, primero en conocimiento |
| `Specialist` en el pool | **1** | **2** |

**Un juez que sólo mide parecido aplana el perfil**: dos células con estrategias distintas sacan
notas parecidas porque las dos «se parecen» a la referencia, y el desempate acaba siendo el tamaño del
modelo. El juez de tres componentes separa estrategia de resultado, y ahí aparecen los nichos.

Es el mismo hallazgo que la comparación de jueces de R84: **el ranking de células cambia** cuando el
instrumento distingue acuerdo de corrección. Y con el ranking, cambia el pool.

## 4 · El candidato descargado, y por qué no entra

| condición de R71 | medido | umbral | ¿cumple? |
| --- | ---: | ---: | --- |
| la nota sube | **−0,0798** | ≥ +0,02 | **no** |
| el p-valor baja | 0,396144 | < 0,05 | **no** |
| los tokens no suben más del 15 % | **×3,066** | ≤ ×1,15 | **no** |

**No cumple ninguna de las tres.** Y no entra, aunque esté descargado y cargue:
`llama-server` responde `{"status":"ok"}` y sirve `/v1/models` con ese nombre. **Descargarlo era el
ticket 27; medirlo era el ticket 28, y el 28 dice que no.**

Su nota global es 0,6472 frente al 0,727 de `llama-3.2-3b`: un 1,5 B no compite con un 3 B de otra
familia en este banco. Tampoco gana `codigo` (0,6846 contra 0,7324), que era su nicho natural.

**Lo que esto demuestra es que el criterio funciona**: R71 existe para impedir que un modelo entre por
su nombre o por su tamaño, y aquí ha impedido exactamente eso.

## 5 · Lo que la ronda 80 no podía ver

En la ronda 80 el pool tenía un `Specialist` y la matriz A/B/C/D no se midió por eso (R76). El motivo
escrito entonces era «no hay modelo candidato en disco». **Era verdad y era incompleto**: tampoco se
había medido el perfil con un instrumento que distinguiera nichos.

La lección es incómoda y conviene dejarla escrita: **un cuello puede estar en el instrumento y
parecer que está en el objeto**. La ronda 80 concluyó «falta un modelo»; lo que faltaba, en parte, era
**ver** el que ya había.

## 6 · Lo que el pool habilita

Con dos `Specialist` de nicho distinto:

- **R76 se cumple** y la matriz A/B/C/D deja de ser degenerada.
- **La versatilidad tiene algo que medir**: hay dos nichos donde el tejido puede ganar si la
  agregación los aprovecha.
- **La coherencia cambia de significado**: repartir entre dos especialistas de verdad es distinto de
  repartir entre seis células equivalentes.

**Y no garantiza nada por sí solo.** Un `Specialist` que entra al pool y nunca se consulta es un peso
muerto. Lo que se mide en el eje de versatilidad es si esa variedad **se manifiesta**, no si existe.

## 7 · Reproducible con dos comandos

```bash
python scripts/measure-judge-v81.py         # el ranking de células con los dos jueces
python scripts/measure-specialist-v81.py    # las tres condiciones de R71 sobre el candidato
```

El primero no necesita red ni motor: puntúa respuestas ya medidas. El segundo arranca `llama-server`
con el GGUF candidato y genera 50 respuestas nuevas.
