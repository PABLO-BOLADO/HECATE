# Truncamiento de la ronda 92 · el brazo que se cortó y hacia dónde sesga

- **Ronda que lo publica:** 93 · **Ronda medida:** **92** · **Fecha:** 2026-11-19
- **Regla:** R156 · **ADR:** [0201](../adr/0201-truncated-arm.md)
- **Artefacto:** `examples/truncamiento-v93.json` · **Generador:** `scripts/cuenta-truncadas-v93.py`

## 1 · El recuento, sin gastar una generación

Salió de un volcado que **ya existía**: `examples/calidad-banco-v92.json` guarda los tokens de cada una
de las 280 generaciones con su `max_tokens = 96`. Una respuesta cortada tiene `tokens >= max_tokens`
exacto. Es una señal **binaria**, no una estimación.

| brazo | n | truncadas | porcentaje | tokens media | p95 | ¿comparable? |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| `con_instruccion` | 140 | 13 | **9,29 %** | 28,60 | 96 | **sí** |
| `sin_instruccion` | 140 | 139 | **99,29 %** | 95,97 | 96 | **no** |

## 2 · Lo que esto significa para el trade de la ronda 92

La ronda 92 publicó: **acortar la instrucción cuesta −0,0596 de nota y ahorra 67,37 tokens**.

El brazo que «ahorraba» tokens llegó al tope en **139 de 140** respuestas. Su media —**95,97**— es el
tope, no su longitud natural: no escribió menos porque fuera conciso, escribió **todo lo que le dejaron
y se quedó a medias**. El ahorro de 67,37 tokens no es una propiedad del brazo sin instrucción; es el
tamaño del recorte. La conclusión correcta es la contraria en su lectura: **el brazo «sin instrucción»
necesita más de 96 tokens**, y el «ahorro» es lo que no llegó a escribir.

Con el umbral del 20 % del ADR 0199, ese brazo queda marcado `no_comparable` y el trade **no se puede
re-emitir tal cual**: hay que hacerlo sobre la intersección, o con un tope que no corte.

## 3 · La dirección del sesgo, escrita antes de medir

Se escribió en el ADR 0201 **antes** de este recuento, y el recuento la confirma. Un truncamiento no
añade ruido: **desplaza**, y lo hace en la dirección que favorece al brazo que se corta:

| magnitud | qué hace el corte | dirección | ¿se cumplió? |
| --- | --- | --- | --- |
| `tokens_por_tarea` | lo que no se escribió no se cuenta | **baja** | sí: media = el tope |
| `nota_del_banco` | la solución queda incompleta | **baja** | sí: 0,5049 frente a 0,5646 |
| `latencia_p50` | se genera menos texto | **baja** | sí: 987,9 ms frente a 5 755,4 ms |
| `throughput` | menos tokens en menos tiempo | **sube** | sí: 0,1724 t/s frente a 0,5534 |

Las cuatro se movieron como estaba escrito. Y las cuatro empujan el trade en la misma dirección: **el
brazo barato parece más barato y más rápido de lo que es, y el caro parece peor de lo que es**. Un
instrumento que se equivoca así no mide un trade; lo fabrica.

## 4 · Lo que el binario no dice

`finish_reason` **no aparece ni una vez** en `crates/core/hecate-node/src/ingress.rs`: el binario no
publica por qué paró la generación. Y el arnés solo leía `respuesta["text"]`, así que tampoco podía
saberlo. El corte era invisible **en los dos extremos** del cable.

La inferencia `tokens >= max_tokens` es exacta para «llegó al tope» y conservadora para el caso raro de
una respuesta que acaba justo ahí: cuenta de más, nunca de menos. Es lo mejor que se puede hacer sin
tocar el binario, y queda declarado como inferencia y no como lectura.

## 5 · Qué falta, y no se tapa

- **La medición con el tope nuevo (256) no existe todavía.** Es la fase 3: 175 generaciones, 140 del
  brazo sin instrucción y 35 de la cola del otro. Hasta entonces este documento publica la ronda 92 y
  lo dice en su cabecera: `ronda_medida: 92`, `estado: "heredada"`.
- **El binario sigue sin publicar `finish_reason`.** Se puede añadir, y es una línea en `ingress.rs`;
  no se hace en esta ronda porque cambia el contrato de la respuesta y eso merece su propio ADR.
- **La intersección no está calculada.** Se calculará por `id` de tarea en la fase 3, y se publicará
  con su recuento. No se dirá «140 tareas» cuando sean menos.

## 6 · Cómo se reproduce

```bash
.venv/Scripts/python.exe scripts/cuenta-truncadas-v92.py   # el recuento, en crudo
.venv/Scripts/python.exe scripts/cuenta-truncadas-v93.py   # el artefacto con su procedencia
```
