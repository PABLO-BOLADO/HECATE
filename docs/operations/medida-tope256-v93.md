# La medición del tope intermedio (256) · evidencia conservada

- **Ronda:** 93 · **Fecha:** 2026-11-19 · **Artefacto:** `examples/calidad-banco-v93-tope256.json`
- **Por qué se conserva:** es la medición que justificó subir el tope a 512, y sin ella el 512
  parecería elegido por comodidad.

## 1 · Qué pasó

La primera corrida de la fase 3 se lanzó con el tope en **256**, que era 2,67× el de la ronda 92. Se
midieron **26 generaciones** del brazo sin instrucción y la sesión se suspendió (12 horas sin
actividad). El volcado quedó escrito a medias —el medidor vuelca tras cada generación— y **no se
tiró**: se copió a `examples/calidad-banco-v93-tope256.json` antes de que el contrato nuevo
sobrescribiera el fichero de trabajo.

## 2 · Lo que dijo

| brazo | n | truncadas | % | media tokens |
| --- | ---: | ---: | ---: | ---: |
| `sin_instruccion` | 26 | **17** | **65,38 %** | 222,23 |

Con un tope de 256, **dos de cada tres respuestas siguen cortadas**. El modelo no pedía «poco más» de
96: pide bastante más de 256.

## 3 · Qué se hizo con ella

Subir el tope al **techo del producto**, `MAX_TOKENS_CAP = 512` en
`crates/core/hecate-node/src/ingress.rs`. No a un número redondo elegido por comodidad, y no por
encima de 512: el binario acota la petición y no la atiende, así que medir más arriba sería medir una
configuración que no se puede ejecutar (R142).

## 4 · Lo que esta medición NO es

- **No es comparable con las otras dos.** n = 26 frente a 140. Su 65,38 % y el 85,71 % del tope 512
  **no forman una serie**: con 26 muestras el intervalo es ancho, y de hecho la corrida completa dio
  una tasa más alta. Publicar la caída 99,29 → 65,38 → 85,71 como si fuera una curva sería leer ruido
  de muestreo como señal.
- **No se usa en la fórmula.** No entra en ningún ítem ni en ningún delta.
- **Sí se usa como justificación del tope**, que es lo único para lo que sirve: demuestra que 256
  cortaba y que había que subir.

## 5 · Por qué se conserva en vez de borrarse

Porque una decisión sin su evidencia es una preferencia. El ADR 0199 dice que el tope «se elige con
una medición, no por costumbre»; este fichero es esa medición. Si mañana alguien pregunta por qué
512 y no 256, la respuesta está en un artefacto versionado y no en la memoria de quien lo decidió.
