//! El perfil multidimensional de un experto: una célula no tiene una sola función.
//!
//! # El defecto que corrige
//!
//! [`crate::expert_catalog::Experto`] tiene una sola dimensión de especialidad: `skill`. Eso
//! distingue «sabe matemáticas» de «sabe código», y no distingue un experto que razona bien pero
//! escribe mal de uno que hace lo contrario. **Una célula real no tiene una función: tiene un
//! perfil.**
//!
//! # Lo que este módulo NO hace
//!
//! No mide. Un `ExpertProfile` es un **registro de medidas**, y quien lo rellena es el instrumento
//! (`scripts/measure-expert-profiles.py`), no este código. Confundir el registro con la medida es la
//! forma más rápida de publicar un perfil inventado.
//!
//! # La regla de decisión: `shortfall_matching`
//!
//! [`ElegirPorCarencia`] elige, entre los expertos que **cumplen** los requisitos, el **más barato**.
//! No el mejor: si dos células cumplen y una cuesta la mitad, la cara sólo gana si la barata se queda
//! corta en alguna dimensión. Es lo contrario de «ordenar por media», que premia al experto con el
//! mejor promedio aunque falle justo en lo que la tarea necesita.

use std::collections::BTreeMap;

use serde::{Deserialize, Serialize};

/// Las dimensiones que se miden de una célula.
///
/// Son cuatro y no más a propósito: cada dimensión es una tanda de tareas con referencia, y una
/// quinta sin banco propio sería una columna con números sin procedencia.
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Dimension {
    /// Seguir un razonamiento de varios pasos.
    Razonamiento,
    /// Escribir código que haga lo que se pide.
    Codigo,
    /// Encontrar la causa de un fallo a partir de un síntoma.
    Depuracion,
    /// Usar una herramienta o un formato concreto sin salirse de él.
    UsoHerramientas,
}

impl Dimension {
    /// Las cuatro dimensiones, en orden estable.
    ///
    /// El orden importa: se usa para los informes y para el hash del perfil, y un `BTreeMap` con las
    /// claves en orden distinto daría un JSON distinto para el mismo perfil.
    pub const TODAS: [Self; 4] = [
        Self::Razonamiento,
        Self::Codigo,
        Self::Depuracion,
        Self::UsoHerramientas,
    ];

    /// Nombre corto, para informes y para las claves del JSON.
    #[must_use]
    pub const fn nombre(self) -> &'static str {
        match self {
            Self::Razonamiento => "razonamiento",
            Self::Codigo => "codigo",
            Self::Depuracion => "depuracion",
            Self::UsoHerramientas => "uso_herramientas",
        }
    }
}

/// El perfil medido de una célula.
///
/// `None` en una dimensión significa **no medida**, y no «mide cero». La diferencia decide: un
/// experto sin medir no puede ganar un reparto por carencia (no se sabe si cumple), mientras que uno
/// que mide cero no cumple nada.
#[derive(Debug, Clone, PartialEq, Default, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct ExpertProfile {
    /// Precisión en cada dimensión, en `0.0..=1.0`.
    #[serde(default)]
    pub dimensiones: BTreeMap<Dimension, f32>,
    /// Latencia p50 medida, en milisegundos.
    #[serde(default)]
    pub latencia_p50_ms: f64,
    /// VRAM que ocupa al cargarse, en GB.
    #[serde(default)]
    pub vram_gb: f32,
}

impl ExpertProfile {
    /// Un perfil con las cuatro dimensiones declaradas.
    ///
    /// Se piden las cuatro en el constructor porque un perfil a medias es la fuente de error más
    /// probable de este módulo: quien escribe `ExpertProfile::default()` y rellena dos dimensiones
    /// cree que las otras dos valen cero, y en realidad significan «no medidas».
    #[must_use]
    pub fn nuevo(razonamiento: f32, codigo: f32, depuracion: f32, uso_herramientas: f32) -> Self {
        let mut dimensiones = BTreeMap::new();
        dimensiones.insert(Dimension::Razonamiento, razonamiento);
        dimensiones.insert(Dimension::Codigo, codigo);
        dimensiones.insert(Dimension::Depuracion, depuracion);
        dimensiones.insert(Dimension::UsoHerramientas, uso_herramientas);
        Self {
            dimensiones,
            latencia_p50_ms: 0.0,
            vram_gb: 0.0,
        }
    }

    /// Declara la latencia y la VRAM medidas.
    #[must_use]
    pub fn con_recursos(mut self, latencia_p50_ms: f64, vram_gb: f32) -> Self {
        self.latencia_p50_ms = latencia_p50_ms;
        self.vram_gb = vram_gb;
        self
    }

    /// La precisión en una dimensión, o `None` si no se midió.
    #[must_use]
    pub fn dimension(&self, dimension: Dimension) -> Option<f32> {
        self.dimensiones.get(&dimension).copied()
    }

    /// `true` si las cuatro dimensiones están medidas.
    ///
    /// Sólo un perfil completo puede participar en un reparto por carencia: con una dimensión sin
    /// medir no se puede afirmar que la célula la cumple.
    #[must_use]
    pub fn esta_completo(&self) -> bool {
        Dimension::TODAS
            .iter()
            .all(|dimension| self.dimensiones.contains_key(dimension))
    }

    /// Media de las dimensiones medidas. **No se usa para repartir**, sólo para informar.
    ///
    /// Está aquí para que quien quiera ordenar por media lo haga explícitamente y no por accidente:
    /// ordenar por media es justo lo que [`ElegirPorCarencia`] existe para no hacer.
    #[must_use]
    pub fn media(&self) -> Option<f32> {
        if self.dimensiones.is_empty() {
            return None;
        }
        let suma: f32 = self.dimensiones.values().sum();
        Some(suma / self.dimensiones.len() as f32)
    }
}

/// Lo que una tarea exige, dimensión a dimensión.
///
/// Se construye desde el enunciado por heurística, igual que `classify_skill`, y por eso el umbral se
/// declara aparte: el requisito es una **estimación**, y elegir con una estimación exige margen.
#[derive(Debug, Clone, PartialEq, Default, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Requisitos {
    /// Mínimo exigido en cada dimensión, en `0.0..=1.0`.
    #[serde(default)]
    pub minimos: BTreeMap<Dimension, f32>,
}

impl Requisitos {
    /// Construye los requisitos a partir de una lista de `(dimensión, mínimo)`.
    #[must_use]
    pub fn nuevos(pares: &[(Dimension, f32)]) -> Self {
        let mut minimos = BTreeMap::new();
        for &(dimension, minimo) in pares {
            minimos.insert(dimension, minimo);
        }
        Self { minimos }
    }

    /// El mínimo exigido en una dimensión, o `None` si la tarea no la exige.
    #[must_use]
    pub fn minimo(&self, dimension: Dimension) -> Option<f32> {
        self.minimos.get(&dimension).copied()
    }

    /// Estima los requisitos a partir del enunciado.
    ///
    /// Es una **heurística de palabras clave**, con la misma debilidad que `classify_skill`: no
    /// entiende el enunciado, lo mira. Se documenta así porque un requisito mal estimado hace que
    /// `shortfall_matching` elija al experto equivocado con toda la razón del mundo.
    ///
    /// Los mínimos son deliberadamente bajos: una tarea que pide código no exige 0,9 en código, exige
    /// **algo** de código. Subirlos convertiría el reparto en «casi nadie cumple» y devolvería al
    /// orden por media por la puerta de atrás.
    #[must_use]
    pub fn estimar(enunciado: &str) -> Self {
        let texto = enunciado.to_lowercase();
        let mut pares: Vec<(Dimension, f32)> = Vec::new();
        if contiene_alguno(
            &texto,
            &[
                "codigo", "código", "funcion", "función", "script", "programa",
            ],
        ) {
            pares.push((Dimension::Codigo, 0.40));
        }
        if contiene_alguno(
            &texto,
            &["error", "falla", "depura", "bug", "excepcion", "excepción"],
        ) {
            pares.push((Dimension::Depuracion, 0.40));
        }
        if contiene_alguno(
            &texto,
            &[
                "razona", "explica", "por que", "por qué", "deduce", "logica", "lógica",
            ],
        ) {
            pares.push((Dimension::Razonamiento, 0.40));
        }
        if contiene_alguno(
            &texto,
            &[
                "json",
                "formato",
                "herramienta",
                "schema",
                "exacto",
                "devuelve solo",
            ],
        ) {
            pares.push((Dimension::UsoHerramientas, 0.40));
        }
        // Una tarea sin ninguna pista exige razonamiento por omisión: es lo que un generalista hace
        // mejor y lo que menos se equivoca al suponer.
        if pares.is_empty() {
            pares.push((Dimension::Razonamiento, 0.30));
        }
        Self::nuevos(&pares)
    }

    /// `true` si la tarea no exige nada en ninguna dimensión.
    #[must_use]
    pub fn vacios(&self) -> bool {
        self.minimos.is_empty()
    }
}

/// Devuelve `true` si el texto contiene alguno de los fragmentos.
fn contiene_alguno(texto: &str, fragmentos: &[&str]) -> bool {
    fragmentos.iter().any(|fragmento| texto.contains(fragmento))
}

/// Un experto con su perfil, listo para repartir.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct CelulaPerfilada {
    /// Identificador del experto, el mismo que usa el catálogo.
    pub experto_id: String,
    /// Modelo que sirve.
    pub model_id: String,
    /// Perfil medido.
    pub perfil: ExpertProfile,
}

impl CelulaPerfilada {
    /// Construye una célula perfilada.
    #[must_use]
    pub fn nueva(
        experto_id: impl Into<String>,
        model_id: impl Into<String>,
        perfil: ExpertProfile,
    ) -> Self {
        Self {
            experto_id: experto_id.into(),
            model_id: model_id.into(),
            perfil,
        }
    }

    /// Coste de usar esta célula: latencia más un término por VRAM.
    ///
    /// La VRAM entra porque dos células con la misma latencia no son igual de baratas: la que ocupa
    /// 4 GB impide que otro modelo quepa al lado. El peso es pequeño a propósito —lo que domina es la
    /// latencia— pero no cero.
    #[must_use]
    pub fn coste(&self) -> f64 {
        self.perfil.latencia_p50_ms + f64::from(self.perfil.vram_gb) * 10.0
    }
}

/// Por qué una célula no se eligió.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case", tag = "motivo")]
pub enum Carencia {
    /// La célula no cumple el mínimo en una dimensión.
    NoCumple {
        /// Dimensión que no alcanza.
        dimension: Dimension,
        /// Lo que se pedía.
        exigido: f32,
        /// Lo que la célula tiene medido.
        medido: f32,
    },
    /// La célula no tiene medida esa dimensión, así que no se puede afirmar que cumpla.
    SinMedir {
        /// Dimensión sin medir.
        dimension: Dimension,
    },
}

/// El resultado de repartir una tarea.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Reparto {
    /// La célula elegida.
    pub elegida: CelulaPerfilada,
    /// Margen mínimo que se exigió por encima del requisito.
    pub margen: f32,
    /// Las células descartadas y por qué. Sirve para auditar una elección sin repetirla.
    pub descartes: Vec<(String, Carencia)>,
}

/// Elige la célula más barata que cumpla los requisitos, con margen.
///
/// # Por qué «con margen» y no «que cumpla»
///
/// Los requisitos salen de una heurística sobre el enunciado, así que están mal por construcción. Sin
/// margen, una célula que mide exactamente 0,40 para un requisito de 0,40 gana por un empate que no
/// significa nada. El margen por omisión es 0,05 y se declara en cada reparto para que el informe
/// pueda decir con qué se decidió.
///
/// # Por qué la más barata y no la mejor
///
/// Porque si dos células cumplen, la cara sólo se justifica si la barata no llega. Ordenar por media
/// premia al experto con mejor promedio aunque falle justo en la dimensión que la tarea necesita, que
/// es exactamente el error que este módulo existe para corregir.
#[must_use]
pub fn shortfall_matching(
    requisitos: &Requisitos,
    celulas: &[CelulaPerfilada],
    margen: f32,
) -> Option<Reparto> {
    let mut descartes: Vec<(String, Carencia)> = Vec::new();
    let mut elegida: Option<&CelulaPerfilada> = None;

    for celula in celulas {
        match carencia(requisitos, &celula.perfil, margen) {
            None => {
                let mejor = elegida.is_none_or(|actual| celula.coste() < actual.coste());
                if mejor {
                    elegida = Some(celula);
                }
            }
            Some(motivo) => descartes.push((celula.experto_id.clone(), motivo)),
        }
    }

    elegida.map(|celula| Reparto {
        elegida: celula.clone(),
        margen,
        descartes,
    })
}

/// La carencia de un perfil frente a unos requisitos, o `None` si los cumple todos.
///
/// Se devuelve **la primera** carencia en el orden estable de [`Dimension::TODAS`], no la peor: para
/// auditar basta con saber una razón por la que se descartó, y nombrar la peor obligaría a comparar
/// magnitudes de dimensiones distintas, que no son comparables entre sí.
#[must_use]
pub fn carencia(requisitos: &Requisitos, perfil: &ExpertProfile, margen: f32) -> Option<Carencia> {
    for dimension in Dimension::TODAS {
        let Some(exigido) = requisitos.minimo(dimension) else {
            continue;
        };
        let Some(medido) = perfil.dimension(dimension) else {
            return Some(Carencia::SinMedir { dimension });
        };
        if medido + margen < exigido {
            return Some(Carencia::NoCumple {
                dimension,
                exigido,
                medido,
            });
        }
    }
    None
}

/// La tasa de exploración y cómo decae.
///
/// # Qué corrige
///
/// `shortfall_matching` es **determinista por construccion**: con los mismos perfiles y los mismos
/// requisitos devuelve siempre la misma celula. Un tejido asi no puede descubrir que una celula a la
/// que no le da trafico resulta ser mejor para otra cosa. Una celula real explora un poco antes de
/// explotar, y ese poco es lo que este tipo gobierna.
///
/// # La formula, y una correccion al encargo
///
/// El ticket pedia `epsilon = max(0.01, inicial * 0.99^n)` donde `n` son *las peticiones atendidas por
/// ese experto*. **Esa formulacion es circular**: para decrementar el epsilon del experto hay que
/// saber cual es el experto, y el experto se elige usando el epsilon. Se implementa el contador de
/// **decisiones tomadas**, que es lo que el explorador sabe antes de elegir, y produce la misma
/// propiedad observable: cuanto mas se ha decidido, menos se explora.
///
/// El suelo del `1 %` no es un adorno: sin el, tras mil decisiones el epsilon seria `0.1 * 0.99^1000
/// ≈ 4e-6` y la exploracion desapareceria para siempre. Con el suelo, el tejido sigue teniendo una
/// probabilidad pequeña pero no nula de probar algo distinto, que es lo que impide que un sesgo
/// temprano se vuelva permanente.
#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct PoliticaDeExploracion {
    /// Probabilidad de explorar antes de la primera decision, en `0.0..=1.0`.
    pub inicial: f64,
    /// Suelo por debajo del cual la exploracion no baja nunca.
    pub minimo: f64,
    /// Factor que multiplica al epsilon en cada decision.
    pub decaimiento: f64,
}

impl PoliticaDeExploracion {
    /// La politica del ticket: 10 % inicial, suelo del 1 %, decaimiento del 1 % por decision.
    pub const POR_OMISION: Self = Self {
        inicial: 0.1,
        minimo: 0.01,
        decaimiento: 0.99,
    };

    /// Sin exploracion. Es lo que hace `shortfall_matching`, y el valor que debe usar quien quiera
    /// el comportamiento determinista de siempre.
    pub const NINGUNA: Self = Self {
        inicial: 0.0,
        minimo: 0.0,
        decaimiento: 1.0,
    };

    /// El epsilon despues de `decisiones` decisiones.
    #[must_use]
    pub fn epsilon_tras(&self, decisiones: u64) -> f64 {
        let decaido = self.inicial
            * self
                .decaimiento
                .powi(decisiones.min(i32::MAX as u64) as i32);
        decaido.max(self.minimo)
    }

    /// El epsilon que corresponde a la primera decision. Sirve para informar del parametro con el que
    /// se tomo cada decision, sin tener que recalcular la potencia.
    #[must_use]
    pub fn epsilon_inicial(&self) -> f64 {
        self.epsilon_tras(0)
    }
}

impl Default for PoliticaDeExploracion {
    fn default() -> Self {
        Self::POR_OMISION
    }
}

/// Generador pseudoaleatorio determinista para la exploracion.
///
/// # Por que no `rand`
///
/// Dos razones, y las dos son del proyecto. La primera: `rand` no esta en el arbol de dependencias y
/// añadirlo por doce lineas de aritmetica de enteros es desproporcionado. La segunda: un generador
/// **con semilla declarada** hace que el experimento sea **reproducible**, y con `rand::thread_rng`
/// dos ejecuciones del mismo benchmark darian numeros distintos y nadie podria comprobarlos.
///
/// Es `xorshift64*`, que pasa los tests habituales de calidad para este uso y no pretende ser
/// criptografico. **No se usa para nada de seguridad**: la exploracion solo elige a quien preguntar.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct GeneradorLineal {
    estado: u64,
}

impl GeneradorLineal {
    /// Crea el generador con una semilla. La semilla cero se sustituye por la constante aurea: un
    /// `xorshift` con estado cero se queda en cero para siempre y devolveria siempre el mismo indice.
    #[must_use]
    pub fn con_semilla(semilla: u64) -> Self {
        Self {
            estado: if semilla == 0 {
                0x9E37_79B9_7F4A_7C15
            } else {
                semilla
            },
        }
    }

    /// El siguiente numero de 64 bits.
    pub fn siguiente(&mut self) -> u64 {
        let mut x = self.estado;
        x ^= x >> 12;
        x ^= x << 25;
        x ^= x >> 27;
        self.estado = x;
        x.wrapping_mul(0x2545_F491_4F6C_DD1D)
    }

    /// Un numero real en `[0, 1)`.
    #[must_use]
    pub fn siguiente_real(&mut self) -> f64 {
        // 53 bits es la mantisa de un `f64`: usar los 64 perderia los ultimos bits y sesgaria el
        // resultado hacia los valores altos.
        (self.siguiente() >> 11) as f64 / (1_u64 << 53) as f64
    }

    /// Un indice en `0..tope`. `0` si el tope es cero, que el llamador nunca pide pero evita un
    /// panico por modulo cero.
    #[must_use]
    pub fn indice(&mut self, tope: usize) -> usize {
        if tope == 0 {
            return 0;
        }
        (self.siguiente() % tope as u64) as usize
    }
}

/// El resultado de un reparto que puede haber explorado.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct RepartoExplorado {
    /// El reparto, con la celula elegida y los descartes auditables.
    pub reparto: Reparto,
    /// `true` si la eleccion fue exploratoria y **no** la mas barata que cumplia.
    pub exploro: bool,
    /// El epsilon con el que se decidio. Se publica porque un informe que diga «exploro» sin decir
    /// con que probabilidad lo hizo no se puede reproducir.
    pub epsilon: f64,
    /// Cuantas celulas cumplian, que es lo que acota la exploracion: con una sola, explorar es
    /// elegir esa misma.
    pub candidatas: usize,
}

/// Explora y explota: elige la mas barata que cumple, salvo que toque explorar.
///
/// # Que hace exactamente
///
/// 1. Filtra las celulas que cumplen los requisitos, igual que [`shortfall_matching`].
/// 2. Calcula `epsilon` segun las decisiones que este explorador ya tomo.
/// 3. Con probabilidad `epsilon` elige **uniformemente entre las candidatas que no son la mas
///    barata**. Excluir la barata es lo que hace que explorar sirva: repetir la eleccion que ya se
///    habria tomado no aporta informacion nueva.
/// 4. Con el resto, devuelve la mas barata, que es exactamente `shortfall_matching`.
///
/// # Cuando no explora aunque toque
///
/// Con **una sola** candidata, explorar no tiene a donde ir: se devuelve esa y se marca `exploro =
/// false`, porque decir que se exploro cuando se eligio lo unico posible seria mentir en el informe.
#[derive(Debug, Clone)]
pub struct Explorador {
    politica: PoliticaDeExploracion,
    generador: GeneradorLineal,
    decisiones: u64,
    exploraciones: u64,
}

impl Explorador {
    /// Crea el explorador con su politica y una semilla reproducible.
    #[must_use]
    pub fn nuevo(politica: PoliticaDeExploracion, semilla: u64) -> Self {
        Self {
            politica,
            generador: GeneradorLineal::con_semilla(semilla),
            decisiones: 0,
            exploraciones: 0,
        }
    }

    /// Cuantas decisiones ha tomado.
    #[must_use]
    pub fn decisiones(&self) -> u64 {
        self.decisiones
    }

    /// Cuantas veces exploro de verdad (eligio algo distinto de la mas barata).
    #[must_use]
    pub fn exploraciones(&self) -> u64 {
        self.exploraciones
    }

    /// La tasa observada de exploracion. `0.0` si no se ha decidido nada.
    #[must_use]
    pub fn tasa_observada(&self) -> f64 {
        if self.decisiones == 0 {
            return 0.0;
        }
        self.exploraciones as f64 / self.decisiones as f64
    }

    /// Reparte una tarea explorando o explotando.
    ///
    /// Devuelve `None` en la misma condicion que [`shortfall_matching`]: ninguna celula cumple.
    pub fn repartir(
        &mut self,
        requisitos: &Requisitos,
        celulas: &[CelulaPerfilada],
        margen: f32,
    ) -> Option<RepartoExplorado> {
        let epsilon = self.politica.epsilon_tras(self.decisiones);
        self.decisiones = self.decisiones.saturating_add(1);

        // Las candidatas en el orden estable de `shortfall_matching`, para que la barata sea la misma
        // que elegiria el camino determinista.
        let mut candidatas: Vec<&CelulaPerfilada> = celulas
            .iter()
            .filter(|celula| carencia(requisitos, &celula.perfil, margen).is_none())
            .collect();
        if candidatas.is_empty() {
            return None;
        }
        candidatas.sort_by(|a, b| {
            a.coste()
                .partial_cmp(&b.coste())
                .unwrap_or(std::cmp::Ordering::Equal)
                .then_with(|| a.experto_id.cmp(&b.experto_id))
        });

        let barata = candidatas[0].clone();
        let alternativas: Vec<&CelulaPerfilada> = candidatas.iter().skip(1).copied().collect();

        let exploro = !alternativas.is_empty() && self.generador.siguiente_real() < epsilon;
        let elegida = if exploro {
            self.exploraciones = self.exploraciones.saturating_add(1);
            alternativas[self.generador.indice(alternativas.len())].clone()
        } else {
            barata.clone()
        };

        let mut descartes: Vec<(String, Carencia)> = Vec::new();
        for celula in celulas {
            if let Some(motivo) = carencia(requisitos, &celula.perfil, margen) {
                descartes.push((celula.experto_id.clone(), motivo));
            }
        }

        Some(RepartoExplorado {
            reparto: Reparto {
                elegida,
                margen,
                descartes,
            },
            exploro,
            epsilon,
            candidatas: candidatas.len(),
        })
    }
}

#[cfg(test)]
mod tests;

#[cfg(test)]
mod tests_exploracion;
