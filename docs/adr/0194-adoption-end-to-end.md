# ADR 0194 · La adopción se demuestra con un test de extremo a extremo del binario (R151)

- **Fecha:** 2026-11-11
- **Estado:** Aceptado
- **Ronda:** 92 (fase 0)
- **Reglas:** R151, R8, R83, R1
- **Relacionado:** [0192](0192-one-generation-contract.md) (el contrato único),
  [0193](0193-non-wired-lever-debt.md) (la deuda que esto cierra),
  [0186](0186-rules-must-govern.md) (una regla que existe y no gobierna)

## Contexto

**R8 existe desde la ronda 1 y no tenía comprobación.** Dice:

> *Un ticket cuenta si cambia la respuesta del binario y mueve una métrica; si no, se cierra
> falsándolo con una medición.*

Es una de las reglas más citadas del proyecto —es la que sostiene la lección del prompt 62, *el bar
está en el código, no en los documentos*— y **ninguna puerta la verifica**. La ronda 91 la aplicó
**por criterio del agente**, no porque un paso la obligara: midió +4,115 en una palanca y no la cobró
porque el binario no la ejecutaba. La decisión fue correcta y **nadie la habría detectado si hubiera
sido la contraria**.

Eso es exactamente lo que R145 llama *una regla que no gobierna*: existe, se cita, se respeta por
disciplina, y no hay nada que se ponga rojo cuando se incumple.

## La decisión

> **Toda palanca que se cobre lleva un test de integración que arranca el binario real, le manda tareas
> del banco y afirma que la instrucción viaja y que la respuesta cambia. Sin ese test, el ítem no se
> cobra.**

El test, en `crates/core/hecate-node/tests/`:

1. **Arranca el binario real** (`serve --ingress`), no un mock ni una función suelta del módulo.
2. **Le manda ≥ 3 tareas** del banco, por el mismo camino que usa un cliente (`POST` al ingress).
3. **Captura la petición que llega al motor** —o su efecto medible—, no la intención del código.
4. **Afirma que la instrucción viaja** y que la respuesta cumple el formato esperado.
5. **Se ejecuta en la puerta**, sin `#[ignore]`, y su nombre cita la palanca que demuestra.

### El negativo no es opcional

Un test que ve la instrucción viajar **no distingue «la manda» de «la manda siempre»**. Hacen falta
los dos:

| test | qué fija |
|---|---|
| `..._con_instruccion` | con la configuración por defecto, el mensaje de sistema **viaja** |
| `..._sin_instruccion` | con `--sin-instruccion`, el mensaje de sistema **no viaja** |

Sin el segundo, un binario que mandara la instrucción r **siempre** —ignorando la bandera— pasaría el
primero. Y un binario que no la mandara nunca también pasaría un test mal escrito que solo comprobase
que el campo existe.

### Por qué esto cierra R8 y no lo sustituye

R8 dice que un ticket **cuenta** si cambia la respuesta del binario. R151 no relaja eso: añade **cómo
se demuestra**. La consecuencia práctica es que la palanca de la verbosidad pasa de
`medida_no_cableada` (R150) a `cableada` **cuando el test está en verde**, y no antes.

## Lo que este ADR **no** hace

- **No convierte el test en una medición.** Que la instrucción viaje no dice cuántos puntos vale; eso
  lo mide la fase 4 con el protocolo de R139.
- **No autoriza cobrar sin medir.** Las dos condiciones son necesarias: el test de adopción (R151) y
  la medición con el contrato nuevo (R152).

## Consecuencias

- `crates/core/hecate-node/tests/instruccion_generacion.rs` con ≥ 3 tests verdes (T24, T25).
- `check-rules.py --solo-adopcion-demostrada` (paso 130): busca el test **por nombre**, exige que el
  fichero exista y que **no** esté bajo `#[ignore]`.
- La palanca de `examples/palancas-v92.json` no puede pasar a `cableada` mientras
  `test_que_lo_demuestra` esté vacío: lo comprueba el paso 129.

## Condición de reapertura

Se reabre si el test de extremo a extremo resulta imposible de estabilizar en la puerta (puerto
efímero, contención de CPU). En ese caso —y solo en ese— la adopción se demuestra con un test de
integración **del módulo** más una comprobación estática de que el módulo está cableado en el camino
de la petición, y se declara como aproximación. La lección del ADR 0152 (un puerto fijo dentro del
rango efímero) es el precedente a evitar.

## Verificación

```bash
cargo test -p hecate_node --test instruccion_generacion
.venv/Scripts/python.exe scripts/check-rules.py --solo-adopcion-demostrada
grep -c "ignore" crates/core/hecate-node/tests/instruccion_generacion.rs   # tiene que ser 0
```
