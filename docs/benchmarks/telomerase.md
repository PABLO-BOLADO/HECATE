# Telomerasa: entrenamiento LoRA, fusión y su límite

## Qué es medido y qué no

| Dato | Naturaleza | Evidencia |
| --- | --- | --- |
| El adaptador aprende sobre datos locales | **medido** | error de validación 17,7 % menor tras 12 épocas |
| La parada temprana restaura el mejor estado | **medido** | mejor época 6, parada en 12 |
| Dos adaptadores compatibles se fusionan sin degradar | **medido** | 0,0 % de degradación, 44,5 % de mejora |
| Dos adaptadores opuestos se anulan al fusionar | **medido** | 87,6 % de degradación en una tarea |
| La inyección de un estado es atómica | **medido** | el adaptador queda intacto ante un estado inválido |
| Calidad de generación de un modelo real | **no medido** | exige un modelo de lenguaje cargado |

## Entrenamiento

`train_adapter` reserva el 25 % de las muestras para validación, para al no mejorar durante 8
épocas y restaura el mejor punto. Sobre la tarea sintética de referencia:

| Magnitud | Valor |
| --- | --- |
| Épocas ejecutadas | 12 |
| Mejor época | 6 |
| Parada temprana | sí |
| Error de validación inicial | 1,486 |
| Error de validación final | 1,223 |
| **Mejora relativa** | **17,7 %** |

El 17,7 % no es un techo del método: es lo que puede corregir un LoRA de rango 2 sobre un
fragmento **aleatorio y sin entrenar**. Un sustrato entrenado dejaría más margen y uno más
pequeño, menos. El número sirve para comprobar que el entrenamiento funciona, no para prometer
nada.

## Fusión: el caso que funciona y el que no

Se evalúa cada tarea **contra el modelo base** (adaptador neutralizado, `B = 0`), no contra el
adaptador de un nodo.

### Tareas compatibles — criterio cumplido

| Tarea | Antes | Después | Mejora |
| --- | --- | --- | --- |
| `izquierda` (`2,0·x + 0,5`) | 1,411 | **0,783** | **+44,5 %** |
| `derecha` (`2,0·x + 0,7`) | 1,640 | **0,918** | **+44,0 %** |

Degradación máxima: **0,0 %**. Mejora máxima: **44,5 %**. `is_acceptable` = `true`.

### Tareas opuestas — el criterio falla, y el informe lo dice

| Tarea | Antes | Después | Mejora |
| --- | --- | --- | --- |
| `izquierda` (`2,0·x + 0,5`) | 1,411 | 2,647 | **−87,6 %** |
| `derecha` (`0,2·x − 2,0`) | 4,803 | 3,108 | +35,3 % |

Degradación máxima: **87,6 %**. `is_acceptable` = `false`.

**Esto es el resultado más útil de la fase.** Promediar actualizaciones que apuntan en
direcciones contrarias las anula: el resultado se acerca al modelo base en la tarea que iba bien y
mejora la que iba mal. Es lo que hace una media, y ningún ajuste de la implementación lo evita.

Lo que cambia con este trabajo es que el sistema **lo detecta antes de aplicarlo**: `MergeReport`
devuelve `is_acceptable = false` y quien decide puede rechazar la fusión o ponderar por tarea. Sin
el informe, esa fusión se habría aplicado sin que nadie supiera que había arruinado una tarea.

## Reproducirlo

```bash
.venv/Scripts/python.exe -m pytest tests/python/test_telomerase_lora.py -q
```

Los dos casos de fusión están fijados como tests: el compatible debe ser aceptable y el opuesto
debe ser rechazado. Si un cambio futuro hace que el opuesto parezca bueno, el test falla.

## Lo que este benchmark no demuestra

- **Que la fusión mejore un modelo de lenguaje real.** El error cuadrático sobre tareas
  sintéticas mide si el adaptador acerca la salida al objetivo, no si el texto generado es mejor.
- **Que promediar sea la estrategia correcta.** Funciona para tareas compatibles y falla para
  opuestas. Enrutar por tarea o fusionar con pesos ortogonales son alternativas que no están
  implementadas.
- **Que el plegado sea reversible.** No lo es: por eso se hace al final.
