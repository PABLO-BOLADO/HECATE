# Acta de la fase 5 · Re-medición, cierre y release (T63–T74)

- **Ronda**: 89
- **Fase**: 5 de 6
- **Tickets**: 12 (T63–T74), todos `cerrado`
- **Estimado**: 9 h · **Real**: 5,5 h (−39 %)
- **Release**: **`v4.3.7`**

## Los artefactos, uno por uno

| ticket | estado | artefacto | qué es | est. h | real h | desvío |
|---|---|---|---|---|---|---|
| **T63** · los cuatro ejes | `cerrado` | [`manifestacion-v89.md`](../benchmarks/manifestacion-v89.md) | nivel, cuello y resolución por eje | 1,00 | 0,75 | −25 % |
| **T64** · la coherencia, otra vez | `cerrado` | [`manifestacion-v89.md`](../benchmarks/manifestacion-v89.md) | 0,03 con **otro denominador**: **sigue retirada** | 0,75 | 0,5 | −33 % |
| **T65** · ganancia por categoría | `cerrado` | [`ganancia-por-categoria-v89.md`](../benchmarks/ganancia-por-categoria-v89.md) | **1 de 3**, criterio sin mover | 0,75 | 0,5 | −33 % |
| **T66** · el parser del corpus | `cerrado` | [`metrics.json`](../../examples/metrics.json) | cascada completa, tras el último `.md` | 0,75 | 0,75 | 0 % |
| **T67** · cero huérfanos | `cerrado` | [`ticket-audit.md`](ticket-audit.md) | backlog 4/15 | 0,75 | 0,25 | −67 % |
| **T68** · la etiqueta humana | `cerrado` | [`auditoria-juez-v89.md`](auditoria-juez-v89.md) | **21 vacías**: el hueco sigue (R125) | 0,75 | 0,25 | −67 % |
| **T69** · el delta de capacidad | `cerrado` | [`capacity-delta-v89.json`](../../examples/capacity-delta-v89.json) | **68,92 → 68,92**, Δ 0,00 | 0,75 | 0,5 | −33 % |
| **T70** · el ADR de release | `cerrado` | [`0173`](../adr/0173-release-decision.md) | **`v4.3.7`**, no `v4.4.0` | 0,75 | 0,5 | −33 % |
| **T71** · el documento de cierre | `cerrado` | [`prompt89-final.md`](prompt89-final.md) | las seis predicciones contrastadas | 1,00 | 0,75 | −25 % |
| **T72** · el bloque de §8 | `cerrado` | [`prompt89-final.md`](prompt89-final.md) | pegado literal | 0,50 | 0,25 | −50 % |
| **T73** · la versión y el tag | `cerrado` | [`CHANGELOG.md`](../../CHANGELOG.md) | `4.3.7` en `Cargo.toml`, `CITATION.cff` y CHANGELOG | 0,75 | 0,5 | −33 % |
| **T74** · la puerta sobre el tag | `cerrado` | [`prompt89-final.md`](prompt89-final.md) | puerta completa en árbol limpio | 0,50 | 0,5 | 0 % |

## Las cifras del cierre

| medición | valor |
|---|---:|
| capacidad | **68,92** (base 68,92) |
| **Δ de la ronda** | **0,00** |
| R38 | **+2,00** · **no cumple** |
| Σ resoluciones | **1,7910** < 2,00 |
| ítem compuesto | **0,032787** (antes 0,028689) |
| ganancia por categoría | **1 de 3** (criterio ≥3 con ≥+6, sin mover) |
| etiquetas humanas | **0 de 21** (hueco declarado, R125) |
| backlog | **4 de 15** |
| tickets | **74 de 74** |

## Las dos cosas que hay que leer despacio

1. **La versatilidad sube de 0,0000 a 0,2000 y no es un avance:** cambia el instrumento (2 categorías
   con nota del juez → 5 categorías con aciertos). Se publica el valor nuevo y **no se compara** con el
   viejo.
2. **La coherencia se midió (0,03) y no vuelve a la fórmula:** cambia el denominador (tareas del banco
   en vez de células consultadas), y dos coberturas con denominadores distintos no son la misma cifra
   (R123).

## Los defectos del instrumento

1. **`check-fase.py` leyó el acta de la ronda 88** para la fase 5 y **dio verde**: la fase 5 no tenía
   acta `-v89` propia y el *fallback* encontró la `-v88`, cuyos tickets `T51–T60` **casualmente existen
   también** como tickets de la ronda 89 en otras fases. Un comprobador que acepta el libro de otro año
   no comprueba este. Corregido: si el acta encontrada **no es de la ronda vigente**, se niega y lo
   dice.
2. **El ADR 0173 se escribió sin fila en el índice** y `test_release_gate` lo cazó como huérfano. Es la
   trampa que la §9 del encargo avisa y aun así pasó: el índice se actualizó para 0169–0172 y se olvidó
   el último.
3. **La cascada se ejecutó antes de añadir los `.md`** de esta fase, así que el split marcaba 690
   documentos donde el árbol tenía 693. `test_el_entrenador_lee_el_manifiesto_fijo` lo detectó —**el
   único test que la puerta reportó**, porque el paso 4 ya imprimía el diagnóstico—.

## Lo que las tres fases anteriores costaron, y ya no

La puerta falló en la fase 0, la fase 1 y la fase 3 **sin decir por qué**: `set +e` no desactiva
`trap ERR`, y el trap mataba el paso antes del diagnóstico. Tres corridas de 16-27 minutos a ciegas.
Arreglado en el commit de la fase 4 y **probado a la inversa**; en esta fase el paso 4 dijo el nombre
del test que fallaba y la corrección fue de dos minutos.

## Verificación

```bash
.venv/Scripts/python.exe scripts/check-fase.py 5
.venv/Scripts/python.exe scripts/check-constancia.py --orden
.venv/Scripts/python.exe scripts/check-capacity-delta.py --json
bash scripts/preflight.sh
```
