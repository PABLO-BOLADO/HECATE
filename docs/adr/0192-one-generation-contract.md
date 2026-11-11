# ADR 0192 · El contrato de generación es uno solo (R149)

- **Fecha:** 2026-11-11
- **Estado:** Aceptado
- **Ronda:** 92 (fase 0)
- **Reglas:** R149, R8, R142, R152, R123
- **Relacionado:** [0190](0190-retired-instruments-charged.md) (los ítems re-medidos y no cobrados),
  [0186](0186-rules-must-govern.md) (una regla que existe y no gobierna),
  [0149](0149-formula-respects-control.md) (un campo que se publica y no se lee)

## Contexto

El banco de medición y el producto **no mandan la misma instrucción de sistema**:

| dónde | qué manda | tokens/tarea |
|---|---|---:|
| `scripts/measure-emergence.py:204` | `{"role": "system", "content": "Responde de forma breve y directa."}` | **20,21** |
| `crates/core/hecate-node/src/ingress.rs` | **nada**: el prompt viaja tal cual al motor | **62,12** |

El cociente es **3,07×**. Y no es un detalle de estilo: **todo ítem de la fórmula que dependa de la
longitud** —`latencia_p50`, `tokens_por_tarea`, `throughput`, `calidad_del_banco`,
`tareas_compuestas_resueltas`, `capacidad_solo_tejido`— mide hoy un sistema que el operador **no puede
ejecutar**. Las 840 respuestas del banco de 140 y las ~84 000 generaciones acumuladas describen un
producto que manda una instrucción que el producto no manda.

Es el patrón del **prompt 62** —*el bar está en el código, no en los documentos*— con una instrucción
en lugar de un módulo. Y es el patrón del **ADR 0149**: un valor que se publica y no se lee. Aquí el
valor se lee, pero **en el sitio equivocado**.

## La decisión

> **Existe un único sitio donde se declara la instrucción de sistema, y tanto el arnés de medición
> como el binario la leen de ahí. Si la instrucción es vacía, se declara vacía explícitamente.**

Cuatro obligaciones, todas comprobables:

1. **Sitio único.** La instrucción no se escribe dos veces. Hoy son dos ficheros de dos lenguajes; el
   mecanismo concreto (constante duplicada con comprobación de igualdad, fichero versionado que los dos
   leen, o variable de entorno) **se decide en T16** con su coste, y este ADR fija el criterio: la
   puerta tiene que poder comparar las dos cadenas **sin ejecutar el binario**.
2. **La ausencia es un contrato, no un descuido.** `None` se declara `None`; no se omite el campo. Un
   campo ausente y un campo vacío se leen igual y significan cosas distintas.
3. **La puerta comprueba la igualdad.** Extrae la instrucción del fuente Python y la del fuente Rust y
   **falla si difieren**. Es lo que hace que el contrato no se separe otra vez en silencio.
4. **Un cambio de instrucción invalida las mediciones de longitud** y obliga a re-medirlas juntas
   (R152): no se puede cobrar `latencia_p50` con un contrato y `tokens_por_tarea` con otro.

### Por qué la instrucción va puesta por defecto en el binario

Porque **el producto debe comportarse como el banco sin que nadie pase una bandera**. Si la instrucción
fuera opt-in, el operador que arranca el binario sin leer la documentación seguiría escribiendo 62,12
tokens, y la divergencia seguiría viva con otro nombre. La bandera existe para poder medir **las dos**
configuraciones con el mismo binario (R3), no para decidir cuál es la buena.

### El coste que se declara, no se esconde

El mensaje de sistema **cuesta tokens de entrada** (~8 tokens por petición en el prefill). Se declara en
T15 y **se resta del ahorro**. Un ahorro de 52 tokens de salida que añade 8 de entrada sigue siendo un
ahorro, pero la cifra publicada tiene que ser la neta.

## Lo que este ADR **no** hace

- **No cablea nada.** El cableado es la fase 2 (T18–T26), en Rust, en el camino de la petición (R83).
- **No cobra la palanca.** R8 y R151 lo impiden: se cobra cuando el binario la ejecute y un test de
  extremo a extremo lo demuestre.
- **No elige el mecanismo.** Lo elige T16 con su coste escrito; este ADR fija la obligación y el
  criterio de comprobación.

## Consecuencias

- `examples/contrato-generacion-v92.json` con la instrucción literal, su `sha256`
  (`ee21afed72064547c4176a394e250bdda94c4da2655eac173a3b031fab9670e2`) y los dos consumidores.
- `check-rules.py --solo-contrato-unico` (paso 128 de la puerta), con autoprueba a la inversa: cambiar
  una letra en un lado tiene que ponerlo en rojo (R1).
- `/health` publica la instrucción activa y su `sha256`, para que se pueda comprobar desde fuera sin
  leer el código.

## Condición de reapertura

Se reabre si aparece un tercer consumidor que no pueda leer el sitio único (por ejemplo, un arnés en
otro lenguaje), o si la comprobación de igualdad resulta no poder ejecutarse sin levantar el binario.
En ese caso el contrato pasa a ser un artefacto generado, y la puerta compara contra el artefacto.

## Verificación

```bash
grep -n "Responde de forma breve" scripts/measure-emergence.py
grep -rn "Responde de forma breve" crates/core/hecate-node/src/   # vacio hasta la fase 2
.venv/Scripts/python.exe scripts/check-rules.py --solo-contrato-unico
.venv/Scripts/python.exe scripts/check-rules.py --solo-contrato-unico --romper   # tiene que fallar
```
