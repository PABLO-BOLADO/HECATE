//! Los dos híbridos de la `v3.9.0-rc2`: la ordenación con coste y la cascada con confianza.
//!
//! # Por qué este módulo existe
//!
//! La medición de la tesis ([`crate`] no la contiene: vive en `four_metrics`) dejó un resultado y dos
//! preguntas. El resultado es que `ODAR` elige la misma célula en las 140 tareas, porque ordena por
//! `mu - lambda*sigma` y esa cifra **no depende de la tarea**. Las dos preguntas son las que este
//! módulo intenta responder con código medible, en vez de con otra capa de prosa:
//!
//! 1. Si la ordenación ignorara menos información, ¿capturaría el margen? Ése es [`elegir_con_coste`],
//!    que añade la **segunda condición de la tesis** —`tokens <= constante`— a la ordenación.
//! 2. Si la decisión pudiera ver la respuesta barata antes de elegir, ¿capturaría el margen? Ése es
//!    [`debe_escalar`], que es el patrón de cascada con verificación en vez del patrón de router.
//!
//! # Lo que este módulo NO es
//!
//! **No es un router nuevo.** La regla 7 del `ADR 0040` prohíbe añadir uno, y el `ADR 0042` cierra la
//! línea de enrutado. Las dos funciones de aquí no eligen célula por una señal nueva: la primera
//! reordena lo que ya se sabía incluyendo un término que ya se medía, y la segunda no elige, decide
//! **si volver a preguntar**.
//!
//! La diferencia no es retórica. Un router necesita una señal **previa** a la respuesta, y la única
//! que este repositorio midió —la perplejidad de la NCM— da `AUC 0,4991`: azar. Una cascada usa la
//! confianza de la respuesta barata, que da `0,7670`, y por eso paga un intento extra a cambio de la
//! señal. Confundir las dos cosas es como se acaba publicando un router que no enruta.

use std::collections::BTreeMap;

/// Una célula con su calidad estimada y su coste medido.
///
/// Los tres números ya existían por separado: `mu` y `sigma` en
/// [`crate::bayesian_peer::Posterior`], y `tokens` en la tabla de `metrica_27_tesis`. Lo que no
/// existía era la estructura que los junta, y sin ella la ordenación sólo puede mirar uno.
#[derive(Debug, Clone, PartialEq)]
pub struct CelulaConCoste {
    /// Identificador de la célula.
    pub celda: String,
    /// Calidad media estimada, en `0.0..=1.0`.
    pub mu: f64,
    /// Desviación de esa estimación. Cero significa «medida sin duda», no «medida perfecta».
    pub sigma: f64,
    /// Tokens medios de las respuestas de esa célula.
    pub tokens: f64,
}

/// Elige la célula más barata **entre las que no se distinguen de la mejor** (híbrido 1).
///
/// # El mecanismo
///
/// `ODAR` ordena por `mu - lambda*sigma` y elige el máximo. Si dos células empatan en esa cifra, el
/// desempate es el orden del iterador, que es arbitrario. Y hay un caso peor: dos células con la
/// misma `mu` pero distinto `sigma` **no** empatan —la de menos `sigma` gana—, aunque su diferencia
/// de calidad esté muy por debajo de lo que el banco puede resolver.
///
/// Aquí se hace lo contrario, y es lo que RouterBench (`2403.12031`) señala como el error que hace
/// que los routers publicados pierdan contra un baseline trivial: **primero se decide qué células
/// son indistinguibles, y sólo después se mira el precio**. La banda de indistinguibilidad es
/// `lambda * sigma` de la mejor, que es la misma vara que usa `ODAR` para penalizar la duda.
///
/// # Por qué esto sirve a la tesis y no la esquiva
///
/// La tesis pide tres cosas a la vez: `score >`, `tokens <=`, `p50 <=`. `ODAR` optimiza sólo la
/// primera. Si el margen de calidad entre la mejor célula y la segunda es menor que la incertidumbre
/// de la medida, gastar menos tokens no cuesta score, y la segunda condición se cumple gratis. Si no
/// lo es, esta función **devuelve la mejor** y no cambia nada: por eso no puede empeorar la primera
/// condición más allá de lo que la propia incertidumbre permite.
///
/// # Falsación
///
/// Devuelve `None` si la lista está vacía. Si devuelve una célula distinta de la mejor, el híbrido
/// tenía de dónde elegir; si devuelve la mejor siempre, **el híbrido se falsa** con esa cuenta y no
/// con una opinión.
#[must_use]
pub fn elegir_con_coste(celulas: &[CelulaConCoste], lambda: f64) -> Option<&CelulaConCoste> {
    let ordenada = |a: &&CelulaConCoste, b: &&CelulaConCoste| {
        let ajustada = |c: &CelulaConCoste| c.mu - lambda * c.sigma;
        ajustada(a)
            .partial_cmp(&ajustada(b))
            .unwrap_or(std::cmp::Ordering::Equal)
    };
    let mejor = celulas.iter().min_by(|a, b| ordenada(b, a))?;
    // La banda se mide sobre `mu`, no sobre `mu - lambda*sigma`. La diferencia importa: dos células
    // pueden tener la misma calidad y distinta duda, y entonces la ajustada las separa aunque el
    // banco no pueda. Lo que decide si son indistinguibles es **cuánta calidad se pierde** (que debe
    // caber en la incertidumbre de la mejor), no cuánto se duda de cada una.
    let banda = lambda * mejor.sigma;
    let mut elegida = mejor;
    for candidata in celulas {
        if mejor.mu - candidata.mu > banda {
            continue;
        }
        // `total_cmp` y no `partial_cmp`: dos tokens medios iguales con `NaN` de por medio no deben
        // ordenar al azar. Un coste no medido es `NaN` y se queda fuera por la comparación.
        if candidata.tokens.total_cmp(&elegida.tokens).is_lt() {
            elegida = candidata;
        }
    }
    Some(elegida)
}

/// Decide si una respuesta barata hay que escalarla (híbrido 2).
///
/// # El mecanismo
///
/// FrugalGPT (`2305.05176`) y AutoMix (`2310.12963`) coinciden en lo único que comparten: la
/// cascada necesita **un paso de verificación** entre la respuesta barata y la escalada. Sin él, la
/// cascada escala por una regla fija y paga la cara en todas partes.
///
/// Aquí la verificación es la única señal que este repositorio tiene medida y que discrimina:
/// `exp(media logprob)` de la respuesta generada, con **AUC 0,767** sobre las 140 tareas
/// (`examples/ncm-surprise.json`). No es una señal previa a la respuesta —la perplejidad de la NCM,
/// que sí lo era, da **0,499**, que es azar— y por eso esto es una cascada y no un router.
///
/// # Falsación
///
/// Si el umbral no separa aciertos de fallos, escalar no aporta y la cascada se queda en la
/// constante con el coste de haberla llamado dos veces. La medición de `metrica_28_hibridos` publica
/// las dos cuentas: cuántas veces escala y cuánto sube el score.
#[must_use]
pub fn debe_escalar(confianza: f64, umbral: f64) -> bool {
    // La comparación es `>=` y no `>`: una confianza exactamente igual al umbral no es evidencia de
    // fallo, y escalar por defecto convierte la cascada en «siempre la cara».
    confianza < umbral
}

/// El umbral que escala **como mucho** la fracción pedida de las tareas.
///
/// # Por qué no hay un umbral por omisión
///
/// Un umbral fijo en 0,80 es una cifra inventada: la distribución de `confianza` depende del modelo y
/// del banco, y el mismo 0,80 escala el 5 % de un corpus y el 70 % de otro. Lo que sí es una decisión
/// del proyecto es **qué fracción del tráfico se puede pagar dos veces**, y de ahí sale el umbral por
/// cuantil.
///
/// El «como mucho» no es un descuido: con confianzas empatadas —y `exp(media logprob)` empata— no
/// existe un umbral que separe exactamente una fracción. Lo que sí se garantiza es que **no se escala
/// más de lo pedido**, que es la propiedad que protege el presupuesto.
///
/// # Falsación
///
/// Si `fraccion` no está en `(0, 1]` devuelve `None` en vez de un umbral silencioso. Una cascada que
/// escala el 0 % o el 100 % no es una cascada: es el caso degenerado que la medición tiene que poder
/// distinguir.
#[must_use]
pub fn umbral_por_cuantil(confianzas: &[f64], fraccion: f64) -> Option<f64> {
    if confianzas.is_empty() || !(0.0 < fraccion && fraccion <= 1.0) {
        return None;
    }
    let mut ordenadas = confianzas.to_vec();
    ordenadas.sort_by(f64::total_cmp);
    #[allow(
        clippy::cast_precision_loss,
        clippy::cast_sign_loss,
        clippy::cast_possible_truncation
    )]
    let indice = ((ordenadas.len() as f64 * fraccion).ceil() as usize).saturating_sub(1);
    ordenadas.get(indice.min(ordenadas.len() - 1)).copied()
}

/// El coste real de una cascada: **la suma de todos los intentos**, no el de la respuesta devuelta.
///
/// # El defecto que corrige
///
/// La tabla de `metrica_27_tesis` cuenta los tokens de la respuesta elegida, porque cada política
/// elige una célula y se queda con ella. Una cascada **no** se queda con una: paga la barata, mira la
/// confianza y, si le parece, paga la cara. Medirla con el mismo instrumento diría «11,8 tokens»
/// donde se pagaron 27,3, y sería la cifra más favorable y la más falsa de todo el proyecto.
///
/// Se pasa `tokens_de_cada_intento` y se devuelve la suma; no hay forma de que un llamador se olvide
/// de los intentos intermedios, que es exactamente el error que se quiere hacer imposible.
#[must_use]
pub fn coste_de_la_cascada(tokens_de_cada_intento: &[f64]) -> f64 {
    tokens_de_cada_intento.iter().sum()
}

/// Construye la tabla de células con coste a partir de medias y tokens por célula.
///
/// Existe para que la medición no tenga que emparejar dos mapas a mano: el emparejamiento a mano es
/// donde se cuela el `unwrap_or(0.0)` que convierte «no medido» en «coste cero», y una célula con
/// coste cero gana todas las comparaciones de [`elegir_con_coste`].
#[must_use]
pub fn tabla_con_coste(
    medias: &[(String, f64)],
    sigmas: &BTreeMap<String, f64>,
    tokens: &BTreeMap<String, f64>,
) -> Vec<CelulaConCoste> {
    medias
        .iter()
        .filter_map(|(celda, mu)| {
            let tokens_medios = tokens.get(celda)?;
            Some(CelulaConCoste {
                celda: celda.clone(),
                mu: *mu,
                sigma: sigmas.get(celda).copied().unwrap_or(0.0),
                tokens: *tokens_medios,
            })
        })
        .collect()
}

#[cfg(test)]
mod pruebas {
    use super::*;

    fn celula(celda: &str, mu: f64, sigma: f64, tokens: f64) -> CelulaConCoste {
        CelulaConCoste {
            celda: celda.to_owned(),
            mu,
            sigma,
            tokens,
        }
    }

    /// Con dos células indistinguibles y precios distintos, gana la barata.
    ///
    /// Es el caso que justifica el híbrido entero: `ODAR` elegiría `caro` porque su `sigma` es menor,
    /// y la diferencia de `mu` (0,005) es diez veces menor que la incertidumbre de la medida.
    #[test]
    fn entre_iguales_gana_la_barata() {
        let celulas = vec![
            celula("caro", 0.5600, 0.010, 24.0),
            celula("barato", 0.5550, 0.020, 11.8),
        ];
        let elegida = elegir_con_coste(&celulas, 1.0).expect("hay células");
        assert_eq!(elegida.celda, "barato");
    }

    /// Con una diferencia que el banco sí resuelve, gana la mejor aunque sea cara.
    ///
    /// Sin esta prueba el híbrido sería «elige siempre la más barata», que es el baseline trivial
    /// contra el que RouterBench dice que los routers pierden.
    #[test]
    fn si_la_diferencia_es_real_gana_la_mejor() {
        let celulas = vec![
            celula("caro", 0.7000, 0.010, 24.0),
            celula("barato", 0.5000, 0.010, 11.8),
        ];
        let elegida = elegir_con_coste(&celulas, 1.0).expect("hay células");
        assert_eq!(elegida.celda, "caro");
    }

    /// Una lista vacía no inventa una célula.
    #[test]
    fn sin_celulas_no_hay_eleccion() {
        assert!(elegir_con_coste(&[], 1.0).is_none());
    }

    /// Un coste no medido (`NaN`) nunca gana por accidente.
    ///
    /// Es la prueba que impide el `unwrap_or(0.0)`: si el coste faltara y se leyera como cero, la
    /// célula sin medir ganaría todas las comparaciones y la medición publicaría un ahorro que nadie
    /// ha observado.
    #[test]
    fn un_coste_no_medido_no_gana() {
        let celulas = vec![
            celula("sin_medir", 0.5600, 0.010, f64::NAN),
            celula("medida", 0.5600, 0.010, 11.8),
        ];
        let elegida = elegir_con_coste(&celulas, 1.0).expect("hay células");
        assert_eq!(elegida.celda, "medida");
    }

    /// El umbral no escala más de la fracción pedida, y la aprovecha entera.
    #[test]
    fn el_umbral_no_escala_mas_de_la_fraccion_pedida() {
        let confianzas: Vec<f64> = (1..=100).map(|n| f64::from(n) / 100.0).collect();
        let umbral = umbral_por_cuantil(&confianzas, 0.25).expect("la fracción es válida");
        let escaladas = confianzas
            .iter()
            .filter(|c| debe_escalar(**c, umbral))
            .count();
        assert!(
            escaladas <= 25,
            "el cuantil 0,25 no puede escalar más de 25 de 100, escaló {escaladas}"
        );
        assert!(
            escaladas >= 24,
            "y tiene que aprovecharlo: escaló {escaladas} de las 25 que le tocan"
        );
    }

    /// Una fracción fuera de `(0, 1]` no produce umbral.
    #[test]
    fn una_fraccion_imposible_no_produce_umbral() {
        let confianzas = [0.5, 0.6];
        assert!(umbral_por_cuantil(&confianzas, 0.0).is_none());
        assert!(umbral_por_cuantil(&confianzas, 1.5).is_none());
        assert!(umbral_por_cuantil(&[], 0.5).is_none());
    }

    /// La cascada cobra todos sus intentos.
    #[test]
    fn la_cascada_cobra_todos_los_intentos() {
        assert!((coste_de_la_cascada(&[11.8, 15.5]) - 27.3).abs() < 1e-9);
        assert!((coste_de_la_cascada(&[11.8]) - 11.8).abs() < 1e-9);
        assert!(coste_de_la_cascada(&[]).abs() < f64::EPSILON);
    }

    /// Una célula sin coste medido no entra en la tabla, en vez de entrar con cero.
    #[test]
    fn la_tabla_no_inventa_costes() {
        let medias = vec![("a".to_owned(), 0.56), ("b".to_owned(), 0.55)];
        let mut sigmas = BTreeMap::new();
        sigmas.insert("a".to_owned(), 0.01);
        let mut tokens = BTreeMap::new();
        tokens.insert("a".to_owned(), 11.8);
        let tabla = tabla_con_coste(&medias, &sigmas, &tokens);
        assert_eq!(tabla.len(), 1, "sólo la célula con coste medido entra");
        assert_eq!(tabla[0].celda, "a");
    }
}
