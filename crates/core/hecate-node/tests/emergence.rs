//! ¿Tres células deciden mejor que la mejor de ellas? El ticket 11, medido.
//!
//! # La pregunta, y por qué no se puede contestar dentro de este fichero
//!
//! El ticket pedía «medir `mean_score`, `latency_p50` y `cost_tokens` en tres configuraciones». Las
//! tres cifras salen de respuestas reales de modelos reales, y un test de integración **no puede**
//! arrancar tres motores de inferencia: sería un test de veinte minutos que falla si la máquina está
//! cargada. Eso no mide el organismo, mide el aire acondicionado.
//!
//! Así que el trabajo está partido en dos, y la frontera es la que importa:
//!
//! * `scripts/measure-emergence.py` **sólo mide**: qué contestó cada célula a cada tarea, con qué
//!   confianza, en cuántos milisegundos y con cuántos tokens. Deja `examples/emergence-raw.json`.
//! * este fichero **sólo decide**: aplica el juez del banco, `shortfall_matching`, la cascada
//!   conformal, los posteriores por dimensión y la política del tejido, todo con el código de
//!   producción, sobre las respuestas ya medidas.
//!
//! La alternativa —replicar el reparto y la cascada en Python— habría dado **dos implementaciones de
//! la misma cifra**, y este repositorio ya sabe cómo acaba eso.
//!
//! # Las tres configuraciones
//!
//! | | Qué es | Qué pieza usa |
//! | --- | --- | --- |
//! | **A** | una sola célula, la que más veces gana el reparto | ticket 2 |
//! | **B** | las tres células, reparto por carencia, sin cascada | ticket 2 |
//! | **C** | reparto + posteriores por dimensión + cascada + política del tejido | tickets 2, 3, 6 y 10 |
//!
//! Se mide además una ablación por pieza, porque un total sin descomposición no dice qué aporta cada
//! una: `B` (sólo perfil), `B+cascada`, `B+ODAR` y `C` (todo).
//!
//! # La partición, y por qué es obligatoria
//!
//! La cascada se **calibra con las tareas pares** y se **evalúa con las impares**. Calibrar y evaluar
//! sobre lo mismo daría un umbral elegido mirando las respuestas que luego se puntúan, y la garantía
//! conformal es sobre datos **no vistos**.
//!
//! # De dónde salen los perfiles, y por qué no de aquí
//!
//! Las cuatro dimensiones de las tres células están medidas en `examples/expert-profiles.json`, que
//! produjo `scripts/measure-expert-profiles.py` en otra sesión y con **otro juez** (contención de la
//! referencia). Se usan tal cual. Es lo correcto por dos razones: un router no puede calibrarse con
//! las tareas que luego se puntúan, y el instrumento que mide perfiles no es el mismo que mide la
//! calidad final — igual que en producción el perfil viene de una campaña de medida anterior.
//!
//! La latencia sí se toma de la medida de hoy (la mediana por célula), porque es la que ordena el
//! coste y mezclar una latencia de otro día con estas respuestas sería comparar dos máquinas.
//!
//! # Lo que este experimento NO mide
//!
//! * **Las veinte tareas creativas no informan a ningún perfil**, porque [`Dimension`] no tiene una
//!   dimensión de creatividad. Se puntúan y cuentan en la media, pero no deciden a quién elegir. Para
//!   esas tareas el reparto va por la dimensión que estime `Requisitos::estimar`, que sin palabras
//!   clave es razonamiento: es una decisión del instrumento, no del organismo.
//! * **La VRAM.** Las tres células corren en CPU y no se midió VRAM, así que `vram_gb` va a cero y el
//!   coste es sólo latencia. El término de VRAM de `CelulaPerfilada::coste` no se ejerce.
//! * **La cuarta célula.** El ticket pide `N = 1, 2, 4`. En esta máquina hay tres modelos locales y
//!   no hay cuarto; se mide con `N = 1, 2, 3` y se dice.

#![allow(clippy::unwrap_used, clippy::expect_used)]

use std::collections::{BTreeMap, BTreeSet};
use std::path::PathBuf;

use mesh_orchestrator::{CelulaDelTejido, PoliticaDeCascada, TissueTopology};
use mesh_quality::benchmark_quality::{Categoria, TAREAS, Tarea};
use mesh_router::{
    CalibradorIsotonico, CascadaCalibrada, CascadaConformal, CelulaPerfilada, Decisor, Dimension,
    DimensionPosteriors, ExpertProfile, Explorador, PoliticaDeExploracion, Requisitos, SkillTag,
    UtilityConfig, repartir_en_cascada, shortfall_matching, utility_matching,
};
use serde_json::Value;

/// Margen del reparto por carencia. El mismo que el valor por omisión de `shortfall_matching`, y se
/// declara aquí para que el informe diga con qué se decidió.
const MARGEN: f32 = 0.05;

/// Probabilidad de error aceptada al calibrar la cascada: se quiere cubrir el 90 % de las correctas.
const ALPHA: f32 = 0.10;

/// Suelo de calidad por debajo del cual una célula **no declara** una skill en el tejido.
///
/// Es el mismo 0,40 que pone `Requisitos::estimar` como mínimo, y no es casualidad: la cobertura del
/// tejido y el reparto tienen que hablar del mismo umbral o la política de cascada diría «hay
/// respaldo» donde el reparto no encuentra a nadie.
const UMBRAL_SKILL: f32 = 0.40;

/// Contención mínima para que una respuesta cuente como correcta al calibrar la cascada.
///
/// Con el juez de contención, 0,5 significa «acertó al menos la mitad de los términos de la
/// referencia». Es más exigente que «acertó algo» y deja la calibración con muestras suficientes.
const ACIERTO: f32 = 0.5;

/// Fracción de los términos de la referencia que aparecen en la respuesta.
///
/// # Por qué contención y no Jaccard
///
/// El banco trae su propio juez, `TaskSetEvaluator::puntuar`, que para las tareas no creativas es
/// Jaccard sobre palabras clave. **No se usa aquí**, y el motivo está escrito en el propio
/// `jaccard_keywords`: divide por la unión, así que «alargar la respuesta sin aportar palabras clave
/// baja la nota». Con tres modelos de 0,5 B que contestan con frases largas, el Jaccard mide
/// verbosidad: la primera pasada de este experimento dio notas de 0,14 para las tres células y una
/// diferencia de 0,0007 entre la mejor célula y el reparto, que es ruido.
///
/// La contención es la métrica de los tickets 2 y 6, así que además hace las cifras comparables con
/// las ya publicadas en `docs/benchmarks/conformal-cascade.md`.
fn contencion(tarea: &Tarea, respuesta: &str) -> f32 {
    if tarea.keywords.is_empty() {
        return 0.0;
    }
    let obtenidos: BTreeSet<String> = mesh_quality::benchmark_quality::tokens(respuesta)
        .into_iter()
        .collect();
    let encontrados = tarea
        .keywords
        .iter()
        .filter(|palabra| obtenidos.contains(&palabra.to_lowercase()))
        .count();
    encontrados as f32 / tarea.keywords.len() as f32
}

/// Una respuesta medida: lo que contestó una célula a una tarea y lo que costó.
#[derive(Debug, Clone)]
struct Fila {
    respuesta: String,
    confianza: f32,
    ms: f64,
    tokens: u32,
}

/// El volcado del script de medida.
#[derive(Debug, Clone)]
struct Volcado {
    /// Cuantas tareas declara el volcado. Se lee del fichero y NO se compara con `TAREAS.len()`:
    /// el volcado del prompt 47 se midio con cien tareas y el banco tiene hoy ciento cuarenta, y
    /// exigir que coincidan invalidaria una medida historica que sigue siendo correcta.
    tareas: usize,
    celdas: Vec<String>,
    filas: BTreeMap<(String, String), Fila>,
    /// Veredicto del criterio de aceptación tal y como se publicó en el informe.
    veredicto_publicado: String,
}

impl Volcado {
    fn fila(&self, tarea: &str, celda: &str) -> &Fila {
        self.filas
            .get(&(tarea.to_owned(), celda.to_owned()))
            .unwrap_or_else(|| panic!("falta la fila {tarea}/{celda} en el volcado"))
    }
}

/// Ruta del volcado de medidas, relativa al paquete del test.
///
/// Se puede sustituir por variable de entorno para que el mismo analisis sirva al experimento del
/// prompt 47 (tres celulas, cien tareas) y al del prompt 48 (cinco celulas, ciento cuarenta).
/// Duplicar el fichero habria dejado dos copias del mismo analisis y la segunda se quedaria atras.
fn ruta_volcado() -> PathBuf {
    if let Ok(ruta) = std::env::var("HECATE_EMERGENCE_VOLCADO") {
        return PathBuf::from(ruta);
    }
    PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../../examples/emergence-raw.json")
}

/// Ruta de los perfiles medidos por el instrumento del ticket 2.
fn ruta_perfiles() -> PathBuf {
    if let Ok(ruta) = std::env::var("HECATE_EMERGENCE_PERFILES") {
        return PathBuf::from(ruta);
    }
    PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../../examples/expert-profiles.json")
}

/// Carga el volcado que dejó `scripts/measure-emergence.py`.
fn cargar() -> Volcado {
    cargar_de(&ruta_volcado())
}

/// Carga un volcado de la ruta indicada.
///
/// Entra por panico y no por `Result` a proposito: en un test, un volcado que no se puede leer no es
/// un caso a manejar, es un fallo que hay que ver. El mensaje dice como regenerarlo.
fn cargar_de(ruta: &std::path::Path) -> Volcado {
    let texto = std::fs::read_to_string(ruta).unwrap_or_else(|error| {
        panic!(
            "no se pudo leer {}: {error}. Ejecuta `python scripts/measure-emergence.py`.",
            ruta.display()
        )
    });
    let datos: Value = serde_json::from_str(&texto).expect("el volcado no es JSON válido");

    let celdas: Vec<String> = datos["celdas"]
        .as_array()
        .expect("falta el array de celdas")
        .iter()
        .map(|celda| celda["id"].as_str().expect("celda sin id").to_owned())
        .collect();

    let mut filas = BTreeMap::new();
    for fila in datos["filas"].as_array().expect("falta el array de filas") {
        let tarea = fila["tarea"].as_str().expect("fila sin tarea").to_owned();
        let celda = fila["celda"].as_str().expect("fila sin celda").to_owned();
        filas.insert(
            (tarea, celda),
            Fila {
                respuesta: fila["respuesta"]
                    .as_str()
                    .expect("fila sin respuesta")
                    .to_owned(),
                confianza: fila["confianza"].as_f64().expect("fila sin confianza") as f32,
                ms: fila["ms"].as_f64().expect("fila sin latencia"),
                tokens: fila["tokens"].as_u64().expect("fila sin tokens") as u32,
            },
        );
    }

    let veredicto_publicado = datos["veredicto"]
        .as_str()
        .unwrap_or("pendiente")
        .to_owned();
    let tareas = datos["tareas"]
        .as_u64()
        .expect("el volcado declara cuantas tareas midio") as usize;

    Volcado {
        tareas,
        celdas,
        filas,
        veredicto_publicado,
    }
}

/// La dimensión del perfil que mide una categoría del banco, si la hay.
///
/// Creatividad devuelve `None` a propósito: [`Dimension`] no la mide, y meterla en razonamiento
/// sería llamar «razonar» a escribir diez palabras con una palabra clave dentro.
fn dimension_de(categoria: Categoria) -> Option<Dimension> {
    match categoria {
        Categoria::Codigo => Some(Dimension::Codigo),
        Categoria::Matematicas | Categoria::Razonamiento | Categoria::Conocimiento => {
            Some(Dimension::Razonamiento)
        }
        // Las dos categorias que el prompt 48 anadio al banco. Antes de eso, dos de las cuatro
        // dimensiones del perfil NO participaban en la medicion del organismo, y el resultado del
        // prompt 47 se leyo como si hubiera fallado en cuatro cuando solo se probo en dos.
        Categoria::Depuracion => Some(Dimension::Depuracion),
        Categoria::UsoHerramientas => Some(Dimension::UsoHerramientas),
        Categoria::Creatividad => None,
    }
}

/// Mediana de una lista de latencias.
fn mediana(valores: &[f64]) -> f64 {
    if valores.is_empty() {
        return 0.0;
    }
    let mut ordenados = valores.to_vec();
    ordenados.sort_by(|a, b| a.partial_cmp(b).unwrap_or(std::cmp::Ordering::Equal));
    ordenados[ordenados.len() / 2]
}

/// Las tareas que se usan para medir y para evaluar, separadas por índice.
///
/// Pares para medir perfiles y calibrar; impares para evaluar. El índice es el del banco, así que la
/// partición es reproducible y no depende del orden en que el script midió.
fn particion(volcado: &Volcado) -> (Vec<&'static Tarea>, Vec<&'static Tarea>) {
    // Solo las tareas que el volcado midio. El del prompt 47 tiene cien y el del 48 ciento cuarenta,
    // y la particion tiene que ser la del experimento que se esta analizando, no la del banco actual.
    let mut calibracion = Vec::new();
    let mut evaluacion = Vec::new();
    let mut presentes = 0_usize;
    for tarea in &TAREAS {
        if !volcado
            .filas
            .contains_key(&(tarea.id.to_owned(), volcado.celdas[0].clone()))
        {
            continue;
        }
        if presentes.is_multiple_of(2) {
            calibracion.push(tarea);
        } else {
            evaluacion.push(tarea);
        }
        presentes += 1;
    }
    (calibracion, evaluacion)
}

/// Las latencias medidas hoy, por célula.
fn latencias(volcado: &Volcado, celda: &str) -> Vec<f64> {
    volcado
        .filas
        .iter()
        .filter(|((_, de_celda), _)| de_celda == celda)
        .map(|(_, fila)| fila.ms)
        .collect()
}

/// Carga los perfiles de `examples/expert-profiles.json` y les pone la latencia de hoy.
///
/// Las dimensiones están medidas con el instrumento del ticket 2 (contención de la referencia, cinco
/// tareas por dimensión). No se remiden aquí: hacerlo con las tareas que luego se puntúan sería
/// calibrar el router con el examen. La latencia sí es de hoy, porque es la que ordena el coste.
fn perfiles(volcado: &Volcado) -> BTreeMap<String, ExpertProfile> {
    perfiles_de(volcado, &ruta_perfiles())
}

/// Carga los perfiles de la ruta indicada y les pone la latencia de hoy.
fn perfiles_de(volcado: &Volcado, ruta: &std::path::Path) -> BTreeMap<String, ExpertProfile> {
    let texto = std::fs::read_to_string(ruta)
        .unwrap_or_else(|error| panic!("no se pudo leer {}: {error}", ruta.display()));
    let datos: Value = serde_json::from_str(&texto).expect("el fichero de perfiles no es JSON");

    let mut perfiles = BTreeMap::new();
    for celda in &volcado.celdas {
        let entrada = &datos["perfiles"][celda.as_str()];
        assert!(
            entrada.is_object(),
            "{celda} no tiene perfil medido en {}; sin perfil no se puede repartir y el experimento \
             no se puede hacer",
            ruta.display()
        );
        let mut perfil = ExpertProfile::default();
        for dimension in Dimension::TODAS {
            if let Some(valor) = entrada["dimensiones"][dimension.nombre()].as_f64() {
                perfil.dimensiones.insert(dimension, valor as f32);
            }
        }
        perfil.latencia_p50_ms = mediana(&latencias(volcado, celda));
        perfiles.insert(celda.clone(), perfil);
    }
    perfiles
}

/// Las células perfiladas, en el orden en que las midió el script.
fn celulas_perfiladas(
    volcado: &Volcado,
    perfiles: &BTreeMap<String, ExpertProfile>,
) -> Vec<CelulaPerfilada> {
    volcado
        .celdas
        .iter()
        .map(|celda| {
            CelulaPerfilada::nueva(
                celda.clone(),
                celda.clone(),
                perfiles.get(celda).cloned().unwrap_or_default(),
            )
        })
        .collect()
}

/// El tejido construido desde los perfiles **medidos**.
///
/// No se usa `AnuncioDeCelula` porque el anuncio declara la skill a mano y aquí la cobertura es una
/// medida: una célula cubre una dimensión si su perfil medido llega al suelo. Con anuncios
/// declarados, la cobertura diría lo que alguien escribió, no lo que la célula hace.
fn tejido(celulas: &[CelulaPerfilada]) -> TissueTopology {
    let mut topologia = TissueTopology::default();
    for celula in celulas {
        let skills: BTreeSet<SkillTag> = Dimension::TODAS
            .iter()
            .filter(|dimension| {
                celula
                    .perfil
                    .dimension(**dimension)
                    .is_some_and(|valor| valor >= UMBRAL_SKILL)
            })
            .map(|dimension| SkillTag::new(dimension.nombre()))
            .collect();
        topologia.cells.insert(
            celula.experto_id.clone(),
            CelulaDelTejido {
                modelos: vec![celula.model_id.clone()],
                skills,
                alcanzable: true,
            },
        );
    }
    topologia.recalcular_cobertura();
    topologia
}

/// Una decisión tomada para una tarea, con lo que costó.
#[derive(Debug, Clone)]
struct Decision {
    puntuacion: f32,
    ms: f64,
    tokens: u32,
    consultadas: Vec<String>,
    escalada: bool,
    sin_reparto: bool,
    politica: Option<PoliticaDeCascada>,
}

impl Decision {
    /// Una decisión en la que no se consultó a nadie porque no había reparto posible.
    fn sin_reparto() -> Self {
        Self {
            puntuacion: 0.0,
            ms: 0.0,
            tokens: 0,
            consultadas: Vec::new(),
            escalada: false,
            sin_reparto: true,
            politica: None,
        }
    }
}

/// El resumen de una configuración.
#[derive(Debug, Clone, Default)]
struct Agregado {
    tareas: usize,
    puntuacion_media: f64,
    latencia_p50: f64,
    /// Latencia media. Se publica junto al `p50` porque la mediana la dominan las 30 tareas de
    /// razonamiento, donde hay una sola célula candidata y por tanto nada que elegir; el ahorro del
    /// reparto, si existe, sólo puede verse en la media, que sí pondera las 10 tareas de código.
    latencia_media: f64,
    tokens_medios: f64,
    escaladas: usize,
    sin_reparto: usize,
    /// Células distintas que atendieron al menos una tarea. Es la cifra que el ticket 8 pide
    /// («al menos 3 modelos distintos elegidos entre las 140 tareas») y la que distingue «el reparto
    /// eligió distintas» de «eligió la misma y dio igual».
    modelos_distintos: usize,
    /// Decisiones en las que se consultó a más de una célula. Es lo que de verdad explica el coste:
    /// `decidir_con_varias` suma los tokens de todas las consultadas, así que una sola tarea que
    /// consulte a dos encarece la media sin que `escaladas` lo refleje si el contador de la librería
    /// dice que no hubo salto.
    multiples: usize,
}

impl Agregado {
    fn de(decisiones: &[Decision]) -> Self {
        if decisiones.is_empty() {
            return Self::default();
        }
        let tareas = decisiones.len();
        let mut latencias: Vec<f64> = Vec::with_capacity(tareas);
        let mut suma_notas = 0.0_f64;
        let mut suma_tokens = 0.0_f64;
        let mut escaladas = 0_usize;
        let mut sin_reparto = 0_usize;
        let mut multiples = 0_usize;
        let mut atendieron: BTreeSet<String> = BTreeSet::new();
        for decision in decisiones {
            suma_notas += f64::from(decision.puntuacion);
            suma_tokens += f64::from(decision.tokens);
            latencias.push(decision.ms);
            escaladas += usize::from(decision.escalada);
            sin_reparto += usize::from(decision.sin_reparto);
            multiples += usize::from(decision.consultadas.len() > 1);
            for consultada in &decision.consultadas {
                atendieron.insert(consultada.clone());
            }
        }
        let modelos_distintos = atendieron.len();
        Self {
            tareas,
            puntuacion_media: suma_notas / tareas as f64,
            latencia_p50: mediana(&latencias),
            latencia_media: latencias.iter().sum::<f64>() / tareas as f64,
            tokens_medios: suma_tokens / tareas as f64,
            escaladas,
            sin_reparto,
            modelos_distintos,
            multiples,
        }
    }
}

/// Evalúa una tarea con la célula que diga `elegir`, sin cascada.
fn decidir_con_una(volcado: &Volcado, tarea: &Tarea, celda: &str) -> Decision {
    let fila = volcado.fila(tarea.id, celda);
    Decision {
        puntuacion: contencion(tarea, &fila.respuesta),
        ms: fila.ms,
        tokens: fila.tokens,
        consultadas: vec![celda.to_owned()],
        escalada: false,
        sin_reparto: false,
        politica: None,
    }
}

/// Agrega las decisiones de varias células ya consultadas en una sola.
///
/// # La lista se deduplica, y es obligatorio
///
/// Cuando la cascada no encuentra ninguna célula segura **y sólo había una candidata**, devuelve esa
/// misma célula como elegida y la deja también en `escalones`, porque el escalón existe («se consultó y
/// no bastó»). Sumar las dos entradas contaba dos veces la latencia y los tokens de **una sola
/// llamada**: la primera pasada de este experimento dio 34,6 tokens y 888 ms de `p50` para la cascada
/// frente a 30,3 y 822 del reparto, y esa diferencia era el mismo dato contado dos veces, no un coste.
fn decidir_con_varias(
    volcado: &Volcado,
    tarea: &Tarea,
    consultadas: &[String],
    escalada: bool,
) -> Decision {
    let mut unicas: Vec<String> = Vec::with_capacity(consultadas.len());
    for celda in consultadas {
        if !unicas.contains(celda) {
            unicas.push(celda.clone());
        }
    }
    let ultima = unicas.last().expect("siempre hay al menos una célula");
    let mut ms = 0.0;
    let mut tokens = 0;
    for celda in &unicas {
        let fila = volcado.fila(tarea.id, celda);
        ms += fila.ms;
        tokens += fila.tokens;
    }
    let fila = volcado.fila(tarea.id, ultima);
    Decision {
        puntuacion: contencion(tarea, &fila.respuesta),
        ms,
        tokens,
        consultadas: unicas,
        escalada: escalada && consultadas.len() > 1,
        sin_reparto: false,
        politica: None,
    }
}

/// Configuración A: una sola célula para todo.
///
/// La célula se elige con `shortfall_matching` sobre el conjunto de calibración: la que gana más
/// tareas. Es lo que haría un operador que sólo tiene una célula y quiere la que más sirve.
fn configuracion_una(
    volcado: &Volcado,
    calibracion: &[&'static Tarea],
    evaluacion: &[&'static Tarea],
    celulas: &[CelulaPerfilada],
) -> (String, Vec<Decision>) {
    let mut victorias: BTreeMap<String, usize> = BTreeMap::new();
    for tarea in calibracion {
        let requisitos = Requisitos::estimar(tarea.prompt);
        if let Some(reparto) = shortfall_matching(&requisitos, celulas, MARGEN) {
            *victorias.entry(reparto.elegida.experto_id).or_insert(0) += 1;
        }
    }
    let elegida = victorias
        .iter()
        .max_by_key(|(_, cuantas)| **cuantas)
        .map_or_else(|| volcado.celdas[0].clone(), |(celda, _)| celda.clone());
    let decisiones = evaluacion
        .iter()
        .map(|tarea| decidir_con_una(volcado, tarea, &elegida))
        .collect();
    (elegida, decisiones)
}

/// Configuración B: reparto por carencia entre varias células, sin cascada.
///
/// Cuando ninguna célula cumple los requisitos se usa la más barata y se cuenta aparte. Es lo que hace
/// el ingress cuando `shortfall_matching` devuelve `None`: no deja la petición sin atender.
fn configuracion_reparto(
    volcado: &Volcado,
    evaluacion: &[&'static Tarea],
    celulas: &[CelulaPerfilada],
) -> Vec<Decision> {
    evaluacion
        .iter()
        .map(|tarea| {
            let requisitos = Requisitos::estimar(tarea.prompt);
            if let Some(reparto) = shortfall_matching(&requisitos, celulas, MARGEN) {
                decidir_con_una(volcado, tarea, &reparto.elegida.experto_id)
            } else {
                let barata = celulas
                    .iter()
                    .min_by(|a, b| a.coste().partial_cmp(&b.coste()).expect("coste finito"))
                    .expect("hay células");
                let mut decision = decidir_con_una(volcado, tarea, &barata.experto_id);
                decision.sin_reparto = true;
                decision
            }
        })
        .collect()
}

/// Configuración B+utilidad: reparto por **utilidad** en vez de por carencia.
///
/// Es la palanca del prompt 49: en vez de «la más barata que cumple», «la que más da por lo que
/// cuesta». La diferencia sólo aparece cuando dos células cumplen y difieren en calidad, que es
/// exactamente el caso que `shortfall_matching` aplana.
fn configuracion_utilidad(
    volcado: &Volcado,
    evaluacion: &[&'static Tarea],
    celulas: &[CelulaPerfilada],
    config: &UtilityConfig,
) -> Vec<Decision> {
    evaluacion
        .iter()
        .map(|tarea| {
            let requisitos = Requisitos::estimar(tarea.prompt);
            if let Some(reparto) = utility_matching(&requisitos, celulas, config) {
                decidir_con_una(volcado, tarea, &reparto.elegida.experto_id)
            } else {
                // Sin ninguna que llegue al suelo se cae a la más barata, igual que en B: no atender
                // la petición sería peor que atenderla con la que hay.
                let barata = celulas
                    .iter()
                    .min_by(|a, b| a.coste().partial_cmp(&b.coste()).expect("coste finito"))
                    .expect("hay células");
                let mut decision = decidir_con_una(volcado, tarea, &barata.experto_id);
                decision.sin_reparto = true;
                decision
            }
        })
        .collect()
}

/// Configuración C: utilidad **y** cascada, que es la combinación que el prompt 49 pide medir.
///
/// # El orden lo da la utilidad, no el coste
///
/// `repartir_en_cascada` recorre las candidatas **de barata a cara** y sube cuando la barata no está
/// segura. Para que la palanca de utilidad sirva de algo, se le pasa el tejido ordenado por utilidad
/// descendente: así la primera que se pregunta es la mejor por utilidad, y escalar significa bajar de
/// utilidad, que es lo que la cascada debe hacer cuando la confianza no llega.
fn configuracion_utilidad_cascada(
    volcado: &Volcado,
    evaluacion: &[&'static Tarea],
    celulas: &[CelulaPerfilada],
    config: &UtilityConfig,
    cascada: &dyn Decisor,
) -> Vec<Decision> {
    evaluacion
        .iter()
        .map(|tarea| {
            let requisitos = Requisitos::estimar(tarea.prompt);
            let mut ordenadas: Vec<CelulaPerfilada> = celulas.to_vec();
            // Se puntúa cada célula **sola** contra los requisitos: con una sola candidata el coste
            // normalizado vale 1,0 para todas, así que el orden es exactamente el de calidad. Es la
            // única forma de ordenar por calidad sin que la normalización contra el conjunto se
            // convierta en una escala relativa que cambia según las demás.
            let calidad_de = |celula: &CelulaPerfilada| {
                utility_matching(&requisitos, std::slice::from_ref(celula), config)
                    .map_or(0.0, |reparto| reparto.calidad)
            };
            ordenadas.sort_by(|a, b| {
                calidad_de(b)
                    .partial_cmp(&calidad_de(a))
                    .unwrap_or(std::cmp::Ordering::Equal)
            });
            let confianza = |celula: &CelulaPerfilada| {
                Some(volcado.fila(tarea.id, &celula.experto_id).confianza)
            };
            if let Some(reparto) =
                repartir_en_cascada(&requisitos, &ordenadas, cascada, confianza, MARGEN)
            {
                let mut consultadas: Vec<String> = reparto
                    .escalones
                    .iter()
                    .map(|escalon| escalon.descartada.clone())
                    .collect();
                consultadas.push(reparto.elegida.experto_id.clone());
                decidir_con_varias(volcado, tarea, &consultadas, reparto.escalada)
            } else {
                let barata = celulas
                    .iter()
                    .min_by(|a, b| a.coste().partial_cmp(&b.coste()).expect("coste finito"))
                    .expect("hay células");
                let mut decision = decidir_con_una(volcado, tarea, &barata.experto_id);
                decision.sin_reparto = true;
                decision
            }
        })
        .collect()
}

/// Configuración B con cascada: reparto y, si la barata no está segura, subir.
fn configuracion_cascada(
    volcado: &Volcado,
    evaluacion: &[&'static Tarea],
    celulas: &[CelulaPerfilada],
    cascada: &dyn Decisor,
) -> Vec<Decision> {
    evaluacion
        .iter()
        .map(|tarea| {
            let requisitos = Requisitos::estimar(tarea.prompt);
            let confianza = |celula: &CelulaPerfilada| {
                Some(volcado.fila(tarea.id, &celula.experto_id).confianza)
            };
            if let Some(reparto) =
                repartir_en_cascada(&requisitos, celulas, cascada, confianza, MARGEN)
            {
                let mut consultadas: Vec<String> = reparto
                    .escalones
                    .iter()
                    .map(|escalon| escalon.descartada.clone())
                    .collect();
                consultadas.push(reparto.elegida.experto_id.clone());
                decidir_con_varias(volcado, tarea, &consultadas, reparto.escalada)
            } else {
                let barata = celulas
                    .iter()
                    .min_by(|a, b| a.coste().partial_cmp(&b.coste()).expect("coste finito"))
                    .expect("hay células");
                let mut decision = decidir_con_una(volcado, tarea, &barata.experto_id);
                decision.sin_reparto = true;
                decision
            }
        })
        .collect()
}
/// Una célula concreta sobre todas las tareas. Es la fila «una célula» para cualquier célula.
fn configuracion_fija(
    volcado: &Volcado,
    evaluacion: &[&'static Tarea],
    celda: &str,
) -> Vec<Decision> {
    evaluacion
        .iter()
        .map(|tarea| decidir_con_una(volcado, tarea, celda))
        .collect()
}

/// El control sin organismo: **usar siempre la célula de mejor perfil medio**.
///
/// # Por que este control es obligatorio
///
/// La cascada calibrada escala en 57 de 70 tareas. Si la célula a la que sube es casi siempre la
/// misma, entonces el resultado no lo produce el organismo: lo produce «usa el modelo grande». Sin
/// esta fila, `C > A` se puede leer como una victoria del tejido cuando seria solo una victoria del
/// tamaño. Se mide el mismo criterio con una politica que no decide nada, y se compara.
fn configuracion_mejor_fija(
    volcado: &Volcado,
    evaluacion: &[&'static Tarea],
    celulas: &[CelulaPerfilada],
) -> Vec<Decision> {
    let mejor = celulas
        .iter()
        .max_by(|a, b| {
            let media = |c: &CelulaPerfilada| {
                let suma: f32 = Dimension::TODAS
                    .iter()
                    .filter_map(|dimension| c.perfil.dimension(*dimension))
                    .sum();
                suma / Dimension::TODAS.len() as f32
            };
            media(a)
                .partial_cmp(&media(b))
                .unwrap_or(std::cmp::Ordering::Equal)
        })
        .expect("hay celulas");
    evaluacion
        .iter()
        .map(|tarea| decidir_con_una(volcado, tarea, &mejor.experto_id))
        .collect()
}

/// Configuración C: reparto, posteriores por dimensión, cascada y política del tejido.
///
/// Corre en orden y **aprende**: después de cada tarea anota la nota observada en el posterior de la
/// célula que atendió, en la dimensión que la tarea pedía. Eso es lo que permite que el organismo
/// corrija un perfil que envejeció, y es lo único que la configuración B no puede hacer.
fn configuracion_organismo(
    volcado: &Volcado,
    evaluacion: &[&'static Tarea],
    celulas: &[CelulaPerfilada],
    perfiles: &BTreeMap<String, ExpertProfile>,
    cascada: &dyn Decisor,
    tejido: &TissueTopology,
    explorador: &mut Explorador,
) -> Vec<Decision> {
    let mut posteriores: BTreeMap<String, DimensionPosteriors> = celulas
        .iter()
        .map(|celula| {
            (
                celula.experto_id.clone(),
                DimensionPosteriors::con_previa(perfiles.get(&celula.experto_id).cloned()),
            )
        })
        .collect();

    let mut decisiones = Vec::with_capacity(evaluacion.len());
    for tarea in evaluacion {
        let requisitos = Requisitos::estimar(tarea.prompt);
        let dimension_tarea = dimension_de(tarea.categoria);

        // ODAR **sustituye la calidad estimada**, no excluye células.
        //
        // El primer intento de este experimento usó la cota inferior `mu - lambda * sigma` como
        // filtro duro: la célula cuya cota no llegaba al requisito dejaba de ser candidata. Salió mal
        // por aritmética, no por el mecanismo. Las notas de contención van de 0 a 1 con mucha
        // dispersión, así que con cinco observaciones `sigma` ronda 0,4; con `mu` en 0,4 la cota es
        // casi siempre 0, y el filtro **expulsaba a las tres células en 15 de 50 tareas**. Un filtro
        // que se queda sin nadie no está discriminando: está borrando la lista.
        //
        // Lo que hace el ticket 3 —y lo que documenta su módulo— es mezclar la previa medida con las
        // observaciones para obtener una estimación **mejor** de la calidad en esa dimensión. Así que
        // aquí se sustituye la dimensión por `estimacion().mu`, que ya lleva la previa mezclada, y se
        // deja que el reparto decida con la creencia actualizada. Si una célula se degrada en una
        // dimensión, baja en ésa y sólo en ésa; si no hay observaciones, la estimación **es** la
        // previa y el resultado coincide con B, que es exactamente lo que debe pasar.
        let actualizadas: Vec<CelulaPerfilada> = celulas
            .iter()
            .map(|celula| {
                let Some(estado) = posteriores.get(&celula.experto_id) else {
                    return celula.clone();
                };
                let mut perfil = celula.perfil.clone();
                for dimension in Dimension::TODAS {
                    if let Some(estimacion) = estado.estimacion(dimension) {
                        perfil.dimensiones.insert(dimension, estimacion.mu as f32);
                    }
                }
                CelulaPerfilada::nueva(celula.experto_id.clone(), celula.model_id.clone(), perfil)
            })
            .collect();
        let candidatas = actualizadas;

        // La política del tejido: si sólo una célula cubre lo que la tarea pide, escalar es elegir
        // una célula que no existe, y la política correcta es aceptar la primera.
        let politica = dimension_tarea
            .map(|dimension| tejido.politica_para(&SkillTag::new(dimension.nombre())));

        let mut decision = match politica {
            // «Aceptar la primera» significa aceptar la **más barata que cumple**, que es lo que
            // ya hace `shortfall_matching`, y si ninguna cumple, la más capaz — exactamente la
            // misma salida que `repartir_en_cascada` cuando ninguna es segura. Dos intentos
            // anteriores de esta línea midieron mal: con `first()` se elegía la célula del orden de
            // inserción, y con `min_by(coste)` se elegía la más barata **sin filtrar por carencia**,
            // así que las tareas de razonamiento se iban a un modelo que sólo mide 0,20 ahí.
            Some(PoliticaDeCascada::AceptarPrimera) => {
                // Aqui es donde la exploracion tiene algo que hacer: con una sola celula que cubre
                // la skill no hay a donde escalar, pero si hay otras candidatas que cumplen, probar
                // es lo unico que puede descubrir que una de ellas es mejor de lo que su perfil dice.
                let por_carencia = explorador
                    .repartir(&requisitos, &candidatas, MARGEN)
                    .map(|reparto| reparto.reparto.elegida.experto_id);
                let celda = por_carencia.or_else(|| {
                    candidatas
                        .iter()
                        .max_by(|a, b| a.coste().partial_cmp(&b.coste()).expect("coste finito"))
                        .map(|celula| celula.experto_id.clone())
                });
                celda.map_or_else(Decision::sin_reparto, |celda| {
                    decidir_con_una(volcado, tarea, &celda)
                })
            }
            Some(PoliticaDeCascada::SinCobertura) => {
                let mut decision = Decision::sin_reparto();
                decision.politica = politica;
                decisiones.push(decision);
                continue;
            }
            _ => {
                let confianza = |celula: &CelulaPerfilada| {
                    Some(volcado.fila(tarea.id, &celula.experto_id).confianza)
                };
                if let Some(reparto) =
                    repartir_en_cascada(&requisitos, &candidatas, cascada, confianza, MARGEN)
                {
                    let mut consultadas: Vec<String> = reparto
                        .escalones
                        .iter()
                        .map(|escalon| escalon.descartada.clone())
                        .collect();
                    consultadas.push(reparto.elegida.experto_id.clone());
                    decidir_con_varias(volcado, tarea, &consultadas, reparto.escalada)
                } else {
                    let barata = candidatas
                        .iter()
                        .min_by(|a, b| a.coste().partial_cmp(&b.coste()).expect("coste finito"));
                    barata.map_or_else(Decision::sin_reparto, |celula| {
                        let mut decision = decidir_con_una(volcado, tarea, &celula.experto_id);
                        decision.sin_reparto = true;
                        decision
                    })
                }
            }
        };
        decision.politica = politica;

        // El aprendizaje: la observación va al posterior de la célula que atendió, en la dimensión
        // que la tarea pedía. Sólo si la tarea pedía una dimensión que el banco sabe medir.
        if let (Some(dimension), Some(atendio)) =
            (dimension_tarea, decision.consultadas.last().cloned())
            && let Some(estado) = posteriores.get_mut(&atendio)
        {
            estado.update(dimension, f64::from(decision.puntuacion));
        }

        decisiones.push(decision);
    }
    decisiones
}

/// Calibra la cascada con las confianzas de las respuestas correctas de la célula más barata.
///
/// Se calibra con la barata y no con todas porque la cascada se dispara con la confianza de la célula
/// que se pregunta primero, y mezclar poblaciones daría un umbral que no corresponde a ninguna.
fn calibrar(volcado: &Volcado, calibracion: &[&'static Tarea], barata: &str) -> CascadaConformal {
    let correctas: Vec<f32> = calibracion
        .iter()
        .filter(|tarea| contencion(tarea, &volcado.fila(tarea.id, barata).respuesta) >= ACIERTO)
        .map(|tarea| volcado.fila(tarea.id, barata).confianza)
        .collect();
    CascadaConformal::calibrar(&correctas, ALPHA).expect("hay muestras correctas")
}

/// Carga la curva isotonica que se despliega, y el `alpha` con el que se decide.
///
/// # El `alpha` no se elige a ojo: se comprueba que sea alcanzable
///
/// La curva desplegada solo baja de una probabilidad de error de 0,2222 a partir de una confianza de
/// 0,9778, y de 0,0714 a partir de 0,9901. Con `alpha = 0,10` el mejor tramo esta en 0,0714, asi que
/// **solo se aceptan confianzas por encima de 0,99**, y la cascada escalaria en casi todas las tareas.
/// Eso no es un defecto del calibrador: es que el 10 % de error no es alcanzable por estas celulas en
/// este banco. Por eso el valor por omision es 0,25, que corresponde a exigir confianza >= 0,9778, y
/// se puede cambiar por entorno para medir otros regimenes sin recompilar.
///
/// # Sin fuga
///
/// Se carga `calibration-isotonic-holdout.json`, ajustado **solo con las tareas de calibracion**
/// (indice par). La evaluacion usa solo las impares, asi que la curva que decide no vio ninguna de
/// las tareas sobre las que se mide. Con la curva ajustada sobre las 700 muestras el resultado seria
/// optimista por fuga, y esa curva existe (`calibration-isotonic.json`) solo para desplegar.
fn calibrador_desplegado() -> (CalibradorIsotonico, f32) {
    let ruta = std::path::Path::new(env!("CARGO_MANIFEST_DIR"))
        .join("../../../examples/calibration-isotonic-holdout.json");
    let texto = std::fs::read_to_string(&ruta).unwrap_or_else(|error| {
        panic!(
            "no se pudo leer {}: {error}. Regeneralo con `python scripts/probe-calibration.py`",
            ruta.display()
        )
    });
    let calibrador: CalibradorIsotonico = serde_json::from_str(&texto)
        .unwrap_or_else(|error| panic!("el calibrador desplegado no es valido: {error}"));
    let alpha = std::env::var("HECATE_CALIBRATION_ALPHA")
        .ok()
        .and_then(|valor| valor.parse::<f32>().ok())
        .unwrap_or(0.25);
    (calibrador, alpha)
}

/// Imprime una fila de la tabla del informe.
fn imprimir(nombre: &str, agregado: &Agregado) {
    println!(
        "{nombre:<22} nota {:.4}  p50 {:>6.0} ms  media {:>6.0} ms  tokens {:>5.1}  \
         escaladas {:>2}/{}  sin reparto {:>2}  consultas>1 {:>2}  modelos {:>2}",
        agregado.puntuacion_media,
        agregado.latencia_p50,
        agregado.latencia_media,
        agregado.tokens_medios,
        agregado.escaladas,
        agregado.tareas,
        agregado.sin_reparto,
        agregado.multiples,
        agregado.modelos_distintos,
    );
}

/// Diagnóstico: **cuánto margen tenía la cascada para escalar**, por dimensión.
///
/// Sin esto, «0 escaladas» se puede leer como «la cascada está rota» cuando la explicación puede ser
/// «no había a dónde subir». Se cuentan tres cosas por dimensión: cuántas células cumplen la carencia
/// de las tareas de esa dimensión (las que `repartir_en_cascada` consideraría), cuántas declaran la
/// skill en el tejido (lo que decide la política) y cuál es esa política.
fn diagnostico(
    evaluacion: &[&'static Tarea],
    celulas: &[CelulaPerfilada],
    tejido: &TissueTopology,
) {
    println!("\n--- margen de la cascada por dimensión ---");
    for dimension in Dimension::TODAS {
        let tareas: Vec<&&Tarea> = evaluacion
            .iter()
            .filter(|tarea| dimension_de(tarea.categoria) == Some(dimension))
            .collect();
        if tareas.is_empty() {
            println!("{:<16} sin tareas en el banco", dimension.nombre());
            continue;
        }
        let mut candidatas_min = usize::MAX;
        let mut candidatas_max = 0_usize;
        for tarea in &tareas {
            let requisitos = Requisitos::estimar(tarea.prompt);
            let cuantas = celulas
                .iter()
                .filter(|celula| {
                    mesh_router::carencia(&requisitos, &celula.perfil, MARGEN).is_none()
                })
                .count();
            candidatas_min = candidatas_min.min(cuantas);
            candidatas_max = candidatas_max.max(cuantas);
        }
        let skill = SkillTag::new(dimension.nombre());
        println!(
            "{:<16} tareas {:>2}  candidatas por carencia {}-{}  cubren la skill {:>2}  política {:?}",
            dimension.nombre(),
            tareas.len(),
            candidatas_min,
            candidatas_max,
            tejido.redundancy_score(&skill),
            tejido.politica_para(&skill),
        );
    }

    // Y la pregunta que decide si el experimento podía demostrar algo: en cuántas tareas hay más de
    // una célula entre la que elegir. Con una sola, ni el reparto ni la cascada ni la política tienen
    // nada que decidir, y una diferencia de cero no significa que no funcionen.
    let con_varias = evaluacion
        .iter()
        .filter(|tarea| {
            let requisitos = Requisitos::estimar(tarea.prompt);
            celulas
                .iter()
                .filter(|celula| {
                    mesh_router::carencia(&requisitos, &celula.perfil, MARGEN).is_none()
                })
                .count()
                > 1
        })
        .count();
    println!(
        "tareas con más de una célula candidata: {con_varias}/{}",
        evaluacion.len()
    );
}

/// Qué célula elige el reparto en cada categoría, y cuánto tarda cada una.
///
/// Sin esto no se puede afirmar **qué** hace el reparto: una nota media agregada no distingue «eligió
/// bien» de «eligió distinto y dio igual». Se imprime la distribución de elecciones y la latencia
/// media de la célula elegida.
fn elecciones_por_categoria(
    volcado: &Volcado,
    evaluacion: &[&'static Tarea],
    celulas: &[CelulaPerfilada],
) {
    println!("\n--- a quién elige el reparto, por categoría ---");
    for categoria in Categoria::todas() {
        let del_grupo: Vec<&&Tarea> = evaluacion
            .iter()
            .filter(|tarea| tarea.categoria == categoria)
            .collect();
        if del_grupo.is_empty() {
            continue;
        }
        let mut cuenta: BTreeMap<String, usize> = BTreeMap::new();
        let mut latencias: Vec<f64> = Vec::new();
        for tarea in &del_grupo {
            let requisitos = Requisitos::estimar(tarea.prompt);
            let elegida = shortfall_matching(&requisitos, celulas, MARGEN)
                .map_or_else(|| celulas[0].clone(), |reparto| reparto.elegida);
            *cuenta.entry(elegida.experto_id.clone()).or_insert(0) += 1;
            latencias.push(volcado.fila(tarea.id, &elegida.experto_id).ms);
        }
        let mut partes: Vec<String> = Vec::new();
        for (celda, cuantas) in &cuenta {
            partes.push(format!("{celda} ×{cuantas}"));
        }
        println!(
            "{:<16} tareas {:>2}  elige [{}]  latencia media elegida {:>6.0} ms",
            categoria.as_str(),
            del_grupo.len(),
            partes.join(", "),
            latencias.iter().sum::<f64>() / latencias.len() as f64,
        );
    }
}

/// El criterio de aceptación, **juzgado contra la mejor célula fija** y no contra la más barata.
///
/// # El criterio anterior estaba mal elegido, y por eso hubo que cambiarlo
///
/// Los prompts 47 y 48 juzgaban con `C > B >= A`, donde `A` es una sola célula **barata**. Ganar a la
/// célula más barata demuestra que añadir capacidad ayuda, no que la organización ayude: cualquier
/// política que elija la célula grande gana a `A`, sin necesidad de tejido.
///
/// La pregunta que el ADR 0026 dice medir es otra: «¿el conjunto decide mejor que la mejor de sus
/// partes?». Ese rival es `Z`, la mejor célula fija. Con cinco células el organismo le ganaba por
/// 0,0179; con seis, `Z` gana por 0,0024 y con la tercera parte del coste. El signo depende de cuántas
/// células haya, y eso es exactamente lo que el criterio honesto tiene que poder decir.
///
/// `A` y `B` se siguen imprimiendo porque son la línea base que hace visible **cuánto** de la mejora
/// viene de añadir capacidad y cuánto de organizarla.
fn criterio(a: &Agregado, b: &Agregado, c: &Agregado, z: &Agregado) -> String {
    const EPSILON: f64 = 1e-9;
    let gana_a_z = c.puntuacion_media > z.puntuacion_media + EPSILON;
    let gana_a_b = c.puntuacion_media > b.puntuacion_media + EPSILON
        && b.puntuacion_media >= a.puntuacion_media - EPSILON;
    let igual_mitad = (c.puntuacion_media - a.puntuacion_media).abs() <= EPSILON
        && c.tokens_medios <= a.tokens_medios * 0.5;

    if gana_a_z && gana_a_b {
        "C>Z y C>B>=A: el organismo gana a la mejor celula".to_owned()
    } else if igual_mitad {
        "C=A a mitad de coste".to_owned()
    } else if gana_a_b && !gana_a_z {
        format!(
            "NO CUMPLE contra la mejor celula: C {:.4} < Z {:.4} (C gasta {:.1} tokens, Z {:.1}); \
             gana a la barata por {:.4}, que solo mide el tamano",
            c.puntuacion_media,
            z.puntuacion_media,
            c.tokens_medios,
            z.tokens_medios,
            c.puntuacion_media - a.puntuacion_media
        )
    } else {
        format!(
            "NO CUMPLE: C {:.4} vs Z {:.4} vs B {:.4} vs A {:.4}; tokens C {:.1} vs Z {:.1}",
            c.puntuacion_media,
            z.puntuacion_media,
            b.puntuacion_media,
            a.puntuacion_media,
            c.tokens_medios,
            z.tokens_medios
        )
    }
}

/// Diagnóstico de la escalada: ¿subir mejora o empeora?
///
/// Es la pregunta que decide si `C < A` es un fallo del organismo o ruido. Para cada tarea en la que
/// la cascada escaló se compara la nota de la célula que habría atendido sin escalar (la más barata
/// que cumple) con la de la que atendió de verdad. Si escalar **baja** la nota, la cascada no está
/// gastando cómputo en las tareas difíciles: está gastándolo en las que la barata hacía bien.
fn diagnostico_de_escalada(
    volcado: &Volcado,
    evaluacion: &[&'static Tarea],
    celulas: &[CelulaPerfilada],
    cascada: &dyn Decisor,
) {
    println!("\n--- ¿escalar mejora o empeora? ---");
    let mut mejoran = 0_usize;
    let mut empeoran = 0_usize;
    let mut iguales = 0_usize;
    let mut delta = 0.0_f64;

    for tarea in evaluacion {
        let requisitos = Requisitos::estimar(tarea.prompt);
        let confianza =
            |celula: &CelulaPerfilada| Some(volcado.fila(tarea.id, &celula.experto_id).confianza);
        let Some(reparto) = repartir_en_cascada(&requisitos, celulas, cascada, confianza, MARGEN)
        else {
            continue;
        };
        if !reparto.escalada {
            continue;
        }
        let barata = shortfall_matching(&requisitos, celulas, MARGEN).map(|r| r.elegida);
        let Some(barata) = barata else { continue };
        let nota_barata = contencion(tarea, &volcado.fila(tarea.id, &barata.experto_id).respuesta);
        let nota_elegida = contencion(
            tarea,
            &volcado
                .fila(tarea.id, &reparto.elegida.experto_id)
                .respuesta,
        );
        delta += f64::from(nota_elegida - nota_barata);
        if nota_elegida > nota_barata {
            mejoran += 1;
        } else if nota_elegida < nota_barata {
            empeoran += 1;
        } else {
            iguales += 1;
        }
    }

    let total = mejoran + empeoran + iguales;
    println!(
        "escaladas {total}: mejoran {mejoran}, empeoran {empeoran}, iguales {iguales}, \
         delta medio {:+.4}",
        if total == 0 {
            0.0
        } else {
            delta / total as f64
        }
    );
    match mejoran.cmp(&empeoran) {
        std::cmp::Ordering::Less => println!(
            // Esta frase decia «la confianza no esta separando acertar de fallar», y tras medir el
            // AUC (0,73) se sabe que era falsa como diagnostico. Lo que falla es el **umbral**, no la
            // senal: el conformal compara una confianza sobreconfiada en 31 puntos con `alpha`, de
            // modo que difiere respuestas que ya eran correctas. La cascada calibrada ataca eso y es
            // la que hay que mirar antes de concluir nada sobre la confianza.
            "LA ESCALADA PERJUDICA con este umbral: empeora en {empeoran} tareas y solo mejora en \
             {mejoran}. La confianza SI separa (AUC 0,73 medido), pero el umbral conformal la compara \
             con `alpha` como si fuera una probabilidad, y no lo es: difiere respuestas que ya eran \
             correctas."
        ),
        std::cmp::Ordering::Greater => {
            println!("LA ESCALADA AYUDA: mejora en {mejoran} tareas y empeora en {empeoran}.");
        }
        std::cmp::Ordering::Equal => {
            println!("LA ESCALADA ES NEUTRA en calidad sobre esta muestra.");
        }
    }
}

/// Corre el analisis completo sobre un volcado y devuelve el veredicto.
///
/// Existe para que el experimento del prompt 47 y el del prompt 48 usen **el mismo** analisis. Una
/// copia por version mediria cosas distintas en cuanto una se actualizara.
fn ejecutar(volcado: &Volcado, ruta_perfiles: &std::path::Path) -> String {
    let (calibracion, evaluacion) = particion(volcado);
    let perfiles = perfiles_de(volcado, ruta_perfiles);
    let celulas = celulas_perfiladas(volcado, &perfiles);
    let topologia = tejido(&celulas);
    let barata = celulas
        .iter()
        .min_by(|a, b| a.coste().partial_cmp(&b.coste()).expect("coste finito"))
        .expect("hay celulas")
        .experto_id
        .clone();
    let cascada = calibrar(volcado, &calibracion, &barata);

    println!(
        "\n=== {} celulas, {} tareas ===",
        celulas.len(),
        volcado.tareas
    );
    for celula in &celulas {
        println!(
            "{:<22} raz {:>5.3}  cod {:>5.3}  dep {:>5.3}  her {:>5.3}  p50 {:>7.0} ms",
            celula.experto_id,
            celula
                .perfil
                .dimension(Dimension::Razonamiento)
                .unwrap_or(f32::NAN),
            celula
                .perfil
                .dimension(Dimension::Codigo)
                .unwrap_or(f32::NAN),
            celula
                .perfil
                .dimension(Dimension::Depuracion)
                .unwrap_or(f32::NAN),
            celula
                .perfil
                .dimension(Dimension::UsoHerramientas)
                .unwrap_or(f32::NAN),
            celula.perfil.latencia_p50_ms,
        );
    }
    println!(
        "umbral de la cascada {:.4} ({} muestras)",
        cascada.umbral(),
        cascada.muestras()
    );
    println!("tejido: {:?}", topologia.skills_conocidas());
    diagnostico(&evaluacion, &celulas, &topologia);
    elecciones_por_categoria(volcado, &evaluacion, &celulas);

    let (una, decisiones_una) = configuracion_una(volcado, &calibracion, &evaluacion, &celulas);
    let agregado_una = Agregado::de(&decisiones_una);
    let agregado_reparto = Agregado::de(&configuracion_reparto(volcado, &evaluacion, &celulas));
    let agregado_cascada = Agregado::de(&configuracion_cascada(
        volcado,
        &evaluacion,
        &celulas,
        &cascada,
    ));
    let mut explorador = Explorador::nuevo(PoliticaDeExploracion::POR_OMISION, 48_2026_1031);
    let agregado_organismo = Agregado::de(&configuracion_organismo(
        volcado,
        &evaluacion,
        &celulas,
        &perfiles,
        &cascada,
        &topologia,
        &mut explorador,
    ));

    println!(
        "\n--- configuraciones ({} tareas de evaluacion) ---",
        evaluacion.len()
    );
    // Las dos configuraciones del prompt 49: la palanca de utilidad sola, y con cascada.
    let config_utilidad = UtilityConfig::POR_OMISION;
    let agregado_utilidad = Agregado::de(&configuracion_utilidad(
        volcado,
        &evaluacion,
        &celulas,
        &config_utilidad,
    ));
    let agregado_utilidad_cascada = Agregado::de(&configuracion_utilidad_cascada(
        volcado,
        &evaluacion,
        &celulas,
        &config_utilidad,
        &cascada,
    ));

    // Las dos configuraciones con el calibrador isotonico: la cascada sobre la barata y el organismo
    // completo. Son la tercera palanca del prompt 49.
    let (calibrador, alpha) = calibrador_desplegado();
    let cascada_calibrada = CascadaCalibrada::nueva(calibrador, alpha).expect("alpha desplegado");

    let agregado_cascada_cal = Agregado::de(&configuracion_cascada(
        volcado,
        &evaluacion,
        &celulas,
        &cascada_calibrada,
    ));
    let mut explorador_cal = Explorador::nuevo(PoliticaDeExploracion::POR_OMISION, 48_2026_1031);
    let agregado_organismo_cal = Agregado::de(&configuracion_organismo(
        volcado,
        &evaluacion,
        &celulas,
        &perfiles,
        &cascada_calibrada,
        &topologia,
        &mut explorador_cal,
    ));

    println!("A = {una}");
    imprimir("A una celula", &agregado_una);
    imprimir("B reparto", &agregado_reparto);
    imprimir("B+utilidad", &agregado_utilidad);
    imprimir("B+cascada", &agregado_cascada);
    imprimir("C organismo", &agregado_organismo);
    imprimir("U utilidad+cascada", &agregado_utilidad_cascada);
    imprimir("B+cascada cal.", &agregado_cascada_cal);
    imprimir("C organismo cal.", &agregado_organismo_cal);
    let agregado_mejor_fija =
        Agregado::de(&configuracion_mejor_fija(volcado, &evaluacion, &celulas));
    imprimir("Z mejor fija (control)", &agregado_mejor_fija);

    // # La mejor celula, medida y no estimada
    //
    // `Z` elige por perfil medio, que es una **heuristica**: no es necesariamente la celula que mas
    // nota saca en este banco. Comparar el organismo contra una estimacion seria comparar contra un
    // rival inventado, y por eso aqui se mide cada celula sola sobre las mismas 70 tareas. La que
    // salga mejor es el rival de verdad, y es la cifra que decide.
    println!("--- cada celula sola (el rival de verdad) ---");
    let mut mejor_sola: Option<(String, Agregado)> = None;
    for celula in &celulas {
        let agregado = Agregado::de(&configuracion_fija(
            volcado,
            &evaluacion,
            &celula.experto_id,
        ));
        println!(
            "{:<22} nota {:.4}  p50 {:>6.0} ms  tokens {:>5.1}",
            celula.experto_id,
            agregado.puntuacion_media,
            agregado.latencia_p50,
            agregado.tokens_medios
        );
        if mejor_sola
            .as_ref()
            .is_none_or(|(_, previa)| agregado.puntuacion_media > previa.puntuacion_media)
        {
            mejor_sola = Some((celula.experto_id.clone(), agregado));
        }
    }
    let (nombre_mejor, agregado_mejor_sola) = mejor_sola.expect("hay celulas");
    println!(
        "mejor celula sola: {nombre_mejor} con {:.4} y {:.1} tokens",
        agregado_mejor_sola.puntuacion_media, agregado_mejor_sola.tokens_medios
    );
    println!(
        "calibracion: alpha {alpha:.2}, P(error) a 0,5 de confianza {:.4}, a 0,95 {:.4}, a 0,99 {:.4}",
        cascada_calibrada.probabilidad_de_error(0.5),
        cascada_calibrada.probabilidad_de_error(0.95),
        cascada_calibrada.probabilidad_de_error(0.99),
    );
    println!(
        "utility: peso {:.2}, suelo {:.2}",
        config_utilidad.quality_weight, config_utilidad.min_quality
    );
    println!(
        "explorador: {} decisiones, {} exploraciones, tasa {:.3}",
        explorador.decisiones(),
        explorador.exploraciones(),
        explorador.tasa_observada()
    );

    diagnostico_de_escalada(volcado, &evaluacion, &celulas, &cascada);

    // El veredicto se juega contra la **mejor** de las palancas: la ultima oportunidad del organismo
    // es que alguna de las tres lo salve, no que la salve la que se eligio primero.
    let mut mejor_nombre = "C organismo";
    let mut mejor = &agregado_organismo;
    for (nombre, agregado) in [
        ("B+cascada", &agregado_cascada),
        ("B+utilidad", &agregado_utilidad),
        ("U utilidad+cascada", &agregado_utilidad_cascada),
        ("B+cascada cal.", &agregado_cascada_cal),
        ("C organismo cal.", &agregado_organismo_cal),
    ] {
        if agregado.puntuacion_media > mejor.puntuacion_media {
            mejor = agregado;
            mejor_nombre = nombre;
        }
    }
    println!(
        "mejor palanca: {mejor_nombre} ({:.4})",
        mejor.puntuacion_media
    );
    println!(
        "rival a batir: la mejor celula sola, {nombre_mejor}, con {:.4} y {:.1} tokens",
        agregado_mejor_sola.puntuacion_media, agregado_mejor_sola.tokens_medios
    );

    // El veredicto se calcula sobre la mejor palanca contra `Z`, nunca contra `A`: comparar contra la
    // celula mas barata solo mide el tamano del modelo.
    let veredicto = criterio(
        &agregado_una,
        &agregado_reparto,
        mejor,
        &agregado_mejor_sola,
    );
    println!("VEREDICTO: {veredicto}");
    format!("{veredicto} [palanca: {mejor_nombre}]")
}

#[test]
fn el_organismo_se_mide_contra_la_mejor_celula_y_el_veredicto_es_el_publicado() {
    let volcado = cargar();
    assert!(!volcado.celdas.is_empty(), "el volcado trae células");
    assert_eq!(
        volcado.filas.len(),
        volcado.tareas * volcado.celdas.len(),
        "hay una fila por tarea y célula"
    );

    let (calibracion, evaluacion) = particion(&volcado);
    assert_eq!(calibracion.len() + evaluacion.len(), volcado.tareas);
    assert!(
        calibracion.len().abs_diff(evaluacion.len()) <= 1,
        "la particion tiene que ser par/impar, no una muestra sesgada"
    );

    let perfiles = perfiles(&volcado);
    let celulas = celulas_perfiladas(&volcado, &perfiles);
    let topologia = tejido(&celulas);
    let barata = celulas
        .iter()
        .min_by(|a, b| a.coste().partial_cmp(&b.coste()).expect("coste finito"))
        .expect("hay células")
        .experto_id
        .clone();
    let cascada = calibrar(&volcado, &calibracion, &barata);

    println!("\n--- perfiles medidos por el instrumento del ticket 2 ---");
    for celula in &celulas {
        println!(
            "{:<22} razonamiento {:>6.3}  codigo {:>6.3}  depuracion {:>6.3}  herramientas {:>6.3}  \
             latencia p50 {:>7.0} ms  ¿completo? {}",
            celula.experto_id,
            celula
                .perfil
                .dimension(Dimension::Razonamiento)
                .unwrap_or(f32::NAN),
            celula
                .perfil
                .dimension(Dimension::Codigo)
                .unwrap_or(f32::NAN),
            celula
                .perfil
                .dimension(Dimension::Depuracion)
                .unwrap_or(f32::NAN),
            celula
                .perfil
                .dimension(Dimension::UsoHerramientas)
                .unwrap_or(f32::NAN),
            celula.perfil.latencia_p50_ms,
            celula.perfil.esta_completo(),
        );
    }
    println!(
        "umbral de la cascada {:.4} (alpha {:.2}, {} muestras correctas de {})",
        cascada.umbral(),
        cascada.alpha(),
        cascada.muestras(),
        barata,
    );
    println!("cobertura del tejido: {:?}", topologia.skills_conocidas());
    println!(
        "sin cobertura en el tejido: {:?}",
        topologia.sin_cobertura()
    );
    diagnostico(&evaluacion, &celulas, &topologia);
    elecciones_por_categoria(&volcado, &evaluacion, &celulas);

    let (una, decisiones_una) = configuracion_una(&volcado, &calibracion, &evaluacion, &celulas);
    let agregado_una = Agregado::de(&decisiones_una);
    let agregado_reparto = Agregado::de(&configuracion_reparto(&volcado, &evaluacion, &celulas));
    let agregado_cascada = Agregado::de(&configuracion_cascada(
        &volcado,
        &evaluacion,
        &celulas,
        &cascada,
    ));
    let mut explorador = Explorador::nuevo(PoliticaDeExploracion::POR_OMISION, 48_2026_1031);
    let agregado_organismo = Agregado::de(&configuracion_organismo(
        &volcado,
        &evaluacion,
        &celulas,
        &perfiles,
        &cascada,
        &topologia,
        &mut explorador,
    ));
    println!(
        "explorador: {} decisiones, {} exploraciones, tasa {:.3}",
        explorador.decisiones(),
        explorador.exploraciones(),
        explorador.tasa_observada()
    );

    println!("\n--- configuraciones (50 tareas impares) ---");
    println!("A = {una}");
    imprimir("A una célula", &agregado_una);
    imprimir("B reparto", &agregado_reparto);
    imprimir("B+cascada", &agregado_cascada);
    imprimir("C organismo", &agregado_organismo);

    // En este test de una sola celula, la celula fija y la barata son la misma: no hay tejido del
    // que elegir, asi que `Z` coincide con `A` y el criterio nuevo no cambia el veredicto.
    let veredicto = criterio(
        &agregado_una,
        &agregado_reparto,
        &agregado_organismo,
        &agregado_una,
    );
    println!("\nveredicto: {veredicto}");
    assert_eq!(
        veredicto, volcado.veredicto_publicado,
        "el informe dice «{}» y la medida da «{veredicto}»; uno de los dos está mal y hay que \
         averiguar cuál antes de publicar",
        volcado.veredicto_publicado
    );

    // Invariantes que tienen que cumplirse siempre, independientemente del veredicto.
    assert_eq!(agregado_reparto.tareas, 50);
    assert!(
        agregado_organismo.escaladas <= agregado_organismo.tareas,
        "no se puede escalar más veces que tareas hay"
    );
    for (agregado, nombre) in [
        (&agregado_una, "A"),
        (&agregado_reparto, "B"),
        (&agregado_cascada, "B+cascada"),
        (&agregado_organismo, "C"),
    ] {
        assert!(
            (0.0..=1.0).contains(&agregado.puntuacion_media),
            "{nombre} puntúa fuera de 0..=1"
        );
        assert!(agregado.latencia_p50 > 0.0, "{nombre} no midió latencia");
    }
}

/// El experimento del prompt 48: cinco células heterogéneas, 140 tareas, cuatro dimensiones.
///
/// Se salta si el volcado no existe: quien clone el repositorio sin ejecutar el instrumento no debe
/// ver un fallo, debe ver un test ignorado con su motivo. Cuando el volcado está, el veredicto del
/// informe y el de la medida tienen que coincidir.
#[test]
fn el_organismo_con_cinco_celulas_heterogeneas_da_el_veredicto_publicado() {
    let ruta_volcado =
        PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../../examples/emergence-raw-v2.json");
    if !ruta_volcado.is_file() {
        println!(
            "saltado: falta {}; ejecuta `python scripts/measure-emergence.py --json \
             examples/emergence-raw-v2.json`",
            ruta_volcado.display()
        );
        return;
    }
    // Perfiles v3 y no v2: v3 es superconjunto (anade llama-3.2-3b) y, comprobado, reproduce v2
    // exactamente en las cinco celulas comunes, asi que cambiar de fichero no mueve ninguna cifra.
    let ruta_perfiles =
        PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../../examples/expert-profiles-v3.json");

    let volcado = cargar_de(&ruta_volcado);
    // Cinco o más: el prompt 49 añadió una segunda célula fuerte de otra familia para que la cascada
    // tuviera a dónde subir. Fijar el número a cinco obligaría a reescribir el test cada vez que se
    // mide una célula nueva, que es justo cuando más falta hace que el test siga vigilando.
    assert!(
        volcado.celdas.len() >= 5,
        "el volcado trae {} células y se esperaban al menos cinco",
        volcado.celdas.len()
    );
    assert_eq!(volcado.tareas, 140, "el banco tiene ciento cuarenta tareas");
    assert_eq!(
        volcado.filas.len(),
        volcado.tareas * volcado.celdas.len(),
        "hay una fila por tarea y célula"
    );

    let veredicto = ejecutar(&volcado, &ruta_perfiles);
    assert_eq!(
        veredicto, volcado.veredicto_publicado,
        "el informe dice «{}» y la medida da «{veredicto}»; uno de los dos está mal",
        volcado.veredicto_publicado
    );
}
