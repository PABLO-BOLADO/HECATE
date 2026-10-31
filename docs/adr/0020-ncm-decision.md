# ADR 0020 · Qué se decide sobre la NCM: renombrar el andamio y aplazar el entrenamiento

- **Estado:** **sustituido por [ADR 0025](0025-ncm-final-decision.md)** (2026-10-30)
- **Fecha:** 2026-10-29
- **Fase:** `v3.1.0`
- **Por qué se sustituye:** las tres condiciones de reapertura se ejecutaron (prompts 45 y 46) y
  ninguna dio un resultado positivo. El entrenamiento ya no se aplaza: se cancela, y la NCM se
  reclasifica como compresor de bytes en lugar de generador de lenguaje
- **Cierra:** la divergencia crítica nº 1 de `docs/audit/divergences.md` — «el nombre es la
  propuesta de valor del producto»
- **No implementa:** la decisión se documenta aquí; ejecutarla es un ticket aparte, por la regla
  de que un ADR decide y no construye

## Contexto

La auditoría de la `v3.0.0` (`docs/audit/goal-audit.md` §3) dejó dos hechos medidos que hacen
insostenible el nombre actual del plano de datos:

1. **El fragmento transformer no tiene pesos entrenados.** `NcmLayerFragment.__init__` hace
   `torch.manual_seed(self.config.seed)` y después `parameter.requires_grad_(False)`
   (`python/hecate/ncm_transformer/layer_fragment.py:252,257`). No hay ni un `.pt` versionado:
   `git ls-files` no devuelve ninguno. La inferencia devuelve tensores con la forma correcta y
   significado nulo.
2. **El cuantizador no tiene capacidad para reconstruir texto.** Medido con los códigos
   **exactos** —una cabeza perfecta— sobre `README.md`, 2 010 tramas: **0,83 %** de bytes
   recuperados con `codebook_size=32` y tres etapas. Para acertar un byte hace falta un error
   menor que 0,5 y el error medio es 52,8.

Y un tercero, ya cerrado en la `v3.0.0`: el camino activaciones → códigos → tramas → texto existe
(`forward_and_decode`), pero a la capacidad por omisión produce ruido, no texto.

El proyecto declara «**no quiere LLM sino NCM**» como objetivo. Hoy el camino de inferencia que
responde de verdad es `Qwen2.5-0.5B` vía `llama.cpp` (`OpenAiCompatible`), y el camino NCM es un
transporte de activaciones con pesos sembrados.

## Opciones consideradas

### A · Entrenar la NCM

Las seis piezas de `docs/research/01-ncm-vs-diffusion-vs-tokenization.md` §2.4: codebooks de
distinta granularidad por nivel (C1), nested dropout en entrenamiento (C2), encoder o renombre
(C3), cabeza de predicción por nivel (C4), puente códigos→activaciones (C5) y bucle de generación
nivel a nivel (C6).

| Coste | Detalle |
| --- | --- |
| Corpus | No existe en el repositorio. `train_ncm_head.py` usa `README.md` como corpus, que son 2 010 tramas de texto técnico: sirve para medir si un código es recuperable, no para entrenar un modelo de lenguaje |
| Cómputo | El entrenamiento medido en este equipo es de CPU con `d_model=24`, dos capas y 40 épocas en segundos. Escalarlo a un tamaño con el que el texto sea legible no es un orden de magnitud, son tres: `codebook_size` de 32 a 2048 y `d_model` de 24 a cientos |
| GPU | El repositorio no tiene ninguna ruta de entrenamiento en GPU. `torch` está instalado para CPU |
| Incertidumbre | Aun con todo, el techo medido con `K=2048` y cuatro etapas es **25,8 %** de bytes exactos. No hay ninguna medida de que la NCM, a este tamaño, genere texto legible |

**Coste estimado: un proyecto de ML, no un ticket.** Y con el resultado incierto, porque el techo
de recuperación crece pero no llega al 100 % en ninguna configuración probada.

### B · Renombrar el andamio

Dejar de llamar «NCM» a lo que es un **andamio de transporte de activaciones con pesos
sembrados**, y decirlo en los tres sitios donde hoy se promete más:

| Fichero | Qué habría que cambiar |
| --- | --- |
| `docs/ncm.md` §1 y §2 | Deja de describir «una arquitectura jerárquica que reconstruye la señal» y pasa a describir el andamio y su techo |
| `README.md` §1 | El párrafo de qué es HECATE no puede presentar NCM como la arquitectura del producto |
| `python/hecate/ncm_transformer/layer_fragment.py` | El docstring del módulo ya lo dice casi todo; falta que el nombre del paquete lo refleje |

**Coste: una tarde de redacción.** Riesgo: que el renombre oculte trabajo real, porque el
cuantizador residual y el fragmento **sí** son piezas funcionales, y el contrato de bytes está
validado a ambos lados.

### C · Congelar la decisión, sin renombrar ni entrenar

No hacer nada y dejar el ADR como registro. **Descartada**: es exactamente el estado que la
auditoría señaló como el problema, y cada documento nuevo hereda la ambigüedad.

## Decisión

**Se elige B, con una parte de A aplazada y una condición de reapertura medida.**

1. **Se renombra el andamio.** `docs/ncm.md` y el README dejan de presentar la NCM como la
   arquitectura que el producto implementa, y pasan a decir lo que es: un cuantizador residual
   funcional, un fragmento transformer con pesos sembrados, y un camino activaciones→texto que
   funciona y devuelve ruido a la capacidad por omisión. El nombre `ncm_transformer` **no** cambia
   en el código: renombrar un paquete no arregla nada y rompe enlaces, y el docstring del módulo ya
   es honesto.

2. **El entrenamiento queda aplazado, no descartado.** Se reabre cuando se cumplan estas tres
   condiciones, en este orden:
   - **C1 y C2 implementados y medidos**: codebooks de distinta granularidad con error por nivel
     monótonamente decreciente, y nested dropout que haga degradar la reconstrucción de forma
     gradual. Sin eso, entrenar más capacidad es entrenar el modelo equivocado.
   - **Un corpus con un objetivo declarado.** `README.md` no es un corpus: es texto técnico
     elegido por comodidad. Hace falta decir qué se quiere que la NCM modele.
   - **Una medida de que el techo sube.** La curva ya medida (`K=2048/4` → 25,8 %) dice que sí
     sube; falta una configuración que llegue a texto legible, o el reconocimiento de que esta
     arquitectura, a este tamaño, no lo consigue.

3. **Ninguna afirmación de «más inteligente» se publica mientras esto esté abierto.** Las cifras
   de latencia, caudal y bytes se sostienen solas y no dependen de esta decisión.

## Consecuencias

**Mejora.** El proyecto deja de prometer una arquitectura que no ejecuta, y el plano de datos se
puede juzgar por lo que hace: transporta activaciones con un contrato de bytes validado a ambos
lados, y tiene un cuantizador cuya curva de capacidad está medida.

**Empeora.** Se pierde la palabra «NCM» como diferenciador en la primera pantalla, y con ella el
argumento de «no es un LLM» que el autor declaró como objetivo. Es un coste real y se asume: un
diferenciador falso no es un diferenciador.

**Queda abierto.** Cuánto costaría un entrenamiento de verdad, porque este ADR no lo mide: estima
que no es un ticket y no pone horas. Y si la NCM del paper, a tamaño útil, recupera texto mejor
que el 25,8 % medido aquí — no hay ninguna medida de eso, ni en este repositorio ni importada de
fuera.

**Qué habría que medir para cerrarlo del todo.** El error de reconstrucción por nivel con
codebooks de distinta granularidad (C1), que es el primer criterio de reapertura. Hoy todos los
niveles comparten `frame_dim` y `codebook_size`, así que ese número no existe.

## Referencias

- `docs/audit/goal-audit.md` §3 y §6.1 — el veredicto y el paso 1 de la consolidación
- `docs/audit/divergences.md` §1 filas 1–5 y §2.1 — la divergencia y su evidencia
- `docs/ncm.md` §5.bis — la tabla de capacidad medida
- `docs/research/01-ncm-vs-diffusion-vs-tokenization.md` §2.4 — las piezas C1–C6
