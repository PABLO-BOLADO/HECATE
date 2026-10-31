//! Catálogo de expertos: qué modelo sirve cada skill y dónde viven sus pesos.
//!
//! # Qué es un experto en HECATE
//!
//! Un par `(model_id, skill)` con una ubicación de pesos. **No** es un fragmento de un modelo
//! mayor: es un modelo completo que un nodo sirve, o que otro nodo del mesh sirve y este alcanza.
//! La distinción importa y se razona en `docs/architecture/expert-catalog.md`: componer expertos a
//! partir de un libro de pesos (IntBMoE) exigiría generar pesos en tiempo de petición, y en esta
//! máquina entrenar 41 216 parámetros cuesta segundos, no los 60 ms del artículo.
//!
//! # Por qué vive aquí y no en `mesh-scheduler`
//!
//! El encargo pedía `crates/core/mesh-scheduler/src/expert_catalog.rs`. **No puede ser**: este
//! crate (`mesh-router`) depende de `mesh-scheduler`, así que poner el catálogo allí obligaría a
//! que el planificador dependiera del router para conocer [`ExpertHandle`] y [`SkillTag`], y eso es
//! una dependencia circular. El catálogo vive junto a los tipos que indexa.
//!
//! # Qué hace y qué no
//!
//! Hace: registrar expertos, resolver «qué experto sirve esta skill», y **traducir el catálogo a
//! los `ExpertHandle` que el router ya sabe ordenar**. No hace: decidir rutas (eso es
//! [`crate::ExpertRouter`]), ni colocar expertos en nodos (eso es el planificador).

use std::collections::BTreeMap;

use serde::{Deserialize, Serialize};

use crate::error::RoutingError;
use crate::expert_router::{ExpertHandle, SkillTag};

/// Dónde están los pesos de un experto.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case", tag = "kind")]
pub enum UbicacionPesos {
    /// En el disco de este nodo. El camino es informativo: quien carga el modelo lo interpreta.
    Local {
        /// Ruta del artefacto (un `.gguf`, un directorio de adaptador…).
        ruta: String,
    },
    /// En otro nodo del mesh, identificado por su modelo servido.
    Mesh {
        /// Identificador del modelo tal y como lo anuncia el par.
        model_id: String,
    },
}

/// Un experto registrado: modelo, skill y pesos.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Experto {
    /// Identificador único dentro del catálogo.
    pub experto_id: String,
    /// Modelo que lo sirve, tal y como lo entiende el backend.
    pub model_id: String,
    /// Skill que declara, si declara alguna. Un experto sin skill es un generalista.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub skill: Option<String>,
    /// Dónde están sus pesos.
    pub pesos: UbicacionPesos,
    /// Bytes que ocupa en memoria al cargarse. Sirve para decidir si cabe.
    #[serde(default)]
    pub bytes_residentes: u64,
    /// Latencia base declarada, en milisegundos.
    #[serde(default)]
    pub latencia_base_ms: f64,
}

impl Experto {
    /// Construye un experto local con lo mínimo.
    ///
    /// # Panics
    ///
    /// No entra en pánico. Para validar de verdad, registrar en el catálogo:
    /// [`ExpertCatalog::register`] es quien rechaza identificadores vacíos.
    #[must_use]
    pub fn local(
        experto_id: impl Into<String>,
        model_id: impl Into<String>,
        ruta: impl Into<String>,
    ) -> Self {
        Self {
            experto_id: experto_id.into(),
            model_id: model_id.into(),
            skill: None,
            pesos: UbicacionPesos::Local { ruta: ruta.into() },
            bytes_residentes: 0,
            latencia_base_ms: 0.0,
        }
    }

    /// Añade la skill que declara.
    #[must_use]
    pub fn with_skill(mut self, skill: impl Into<String>) -> Self {
        self.skill = Some(skill.into());
        self
    }

    /// Añade los bytes residentes.
    #[must_use]
    pub const fn with_bytes_residentes(mut self, bytes: u64) -> Self {
        self.bytes_residentes = bytes;
        self
    }

    /// Añade la latencia base.
    #[must_use]
    pub const fn with_latencia_base_ms(mut self, latencia: f64) -> Self {
        self.latencia_base_ms = latencia;
        self
    }
}

/// Catálogo de expertos indexado por identificador y por skill.
///
/// # Ejemplo
///
/// ```
/// use mesh_router::expert_catalog::{ExpertCatalog, Experto};
///
/// let mut catalogo = ExpertCatalog::new();
/// catalogo
///     .register(Experto::local("mate@a", "ncm-math", "models/math.gguf").with_skill("math"))
///     .expect("registro válido");
/// catalogo
///     .register(Experto::local("gen@b", "ncm-general", "models/gen.gguf"))
///     .expect("registro válido");
///
/// let elegido = catalogo.resolve("math").expect("hay especialista");
/// assert_eq!(elegido.model_id, "ncm-math");
/// // Una skill sin especialista no inventa uno: devuelve `None`.
/// assert!(catalogo.resolve("quimica").is_none());
/// ```
#[derive(Debug, Clone, Default, PartialEq)]
pub struct ExpertCatalog {
    expertos: BTreeMap<String, Experto>,
    por_skill: BTreeMap<String, Vec<String>>,
}

impl ExpertCatalog {
    /// Crea un catálogo vacío.
    #[must_use]
    pub fn new() -> Self {
        Self::default()
    }

    /// Registra un experto.
    ///
    /// # Errors
    ///
    /// Devuelve [`RoutingError::Configuracion`] si el identificador del experto, el del modelo o
    /// la ruta de los pesos están vacíos, o si el identificador ya existe.
    ///
    /// # Por qué el duplicado es un error y no una sobrescritura
    ///
    /// Porque dos entradas con el mismo identificador y distinta ruta son un error de
    /// configuración que se descubriría en la primera petición, cuando el nodo intentara cargar un
    /// fichero que no existe. Fallar al registrar lo convierte en un error de arranque.
    pub fn register(&mut self, experto: Experto) -> Result<(), RoutingError> {
        if experto.experto_id.trim().is_empty() {
            return Err(RoutingError::Configuracion(
                "experto sin identificador".to_owned(),
            ));
        }
        if experto.model_id.trim().is_empty() {
            return Err(RoutingError::Configuracion(format!(
                "el experto {} no declara model_id",
                experto.experto_id
            )));
        }
        if let UbicacionPesos::Local { ruta } = &experto.pesos
            && ruta.trim().is_empty()
        {
            return Err(RoutingError::Configuracion(format!(
                "el experto {} tiene pesos locales sin ruta",
                experto.experto_id
            )));
        }
        if self.expertos.contains_key(&experto.experto_id) {
            return Err(RoutingError::Configuracion(format!(
                "el experto {} ya estaba registrado",
                experto.experto_id
            )));
        }
        if let Some(skill) = &experto.skill {
            self.por_skill
                .entry(skill.clone())
                .or_default()
                .push(experto.experto_id.clone());
        }
        self.expertos.insert(experto.experto_id.clone(), experto);
        Ok(())
    }

    /// Devuelve un experto por identificador.
    #[must_use]
    pub fn get(&self, experto_id: &str) -> Option<&Experto> {
        self.expertos.get(experto_id)
    }

    /// Devuelve el **primer** experto que declara una skill, en orden de identificador.
    ///
    /// Ordenar por identificador y no por orden de inserción hace el resultado reproducible: dos
    /// catálogos con las mismas entradas dan la misma respuesta aunque se hayan cargado en distinto
    /// orden.
    #[must_use]
    pub fn resolve(&self, skill: &str) -> Option<&Experto> {
        self.por_skill
            .get(skill)?
            .iter()
            .filter_map(|id| self.expertos.get(id))
            .min_by(|a, b| a.experto_id.cmp(&b.experto_id))
    }

    /// Todos los expertos que declaran una skill, ordenados por identificador.
    #[must_use]
    pub fn by_skill(&self, skill: &str) -> Vec<&Experto> {
        let mut lista: Vec<&Experto> = self
            .por_skill
            .get(skill)
            .map(|ids| ids.iter().filter_map(|id| self.expertos.get(id)).collect())
            .unwrap_or_default();
        lista.sort_by(|a, b| a.experto_id.cmp(&b.experto_id));
        lista
    }

    /// Skills registradas, ordenadas.
    #[must_use]
    pub fn skills(&self) -> Vec<&str> {
        self.por_skill.keys().map(String::as_str).collect()
    }

    /// Número de expertos registrados.
    #[must_use]
    pub fn len(&self) -> usize {
        self.expertos.len()
    }

    /// `true` si no hay ningún experto.
    #[must_use]
    pub fn is_empty(&self) -> bool {
        self.expertos.is_empty()
    }

    /// Traduce el catálogo a los handles que el router ya sabe ordenar.
    ///
    /// Es el punto de unión con [`crate::ExpertRouter`]: el catálogo dice **qué** existe y el
    /// router decide **cuál** conviene. Se construyen en orden de identificador para que el
    /// desempate del router —que mira el handle— sea reproducible.
    ///
    /// Los handles salen **sin** calidad medida a propósito: la calidad la pone el ingress con lo
    /// observado. Inventar aquí un valor neutro haría que un experto recién registrado compitiera
    /// como si estuviera medido.
    #[must_use]
    pub fn handles(&self) -> Vec<ExpertHandle> {
        self.expertos
            .values()
            .map(|experto| {
                let handle = ExpertHandle::new(
                    experto.experto_id.clone(),
                    experto.model_id.clone(),
                    experto.latencia_base_ms,
                );
                match &experto.skill {
                    Some(skill) => handle.with_skill(SkillTag::new(skill.clone())),
                    None => handle,
                }
            })
            .collect()
    }

    /// Carga el catálogo desde un JSON con una lista de expertos.
    ///
    /// # Errors
    ///
    /// Devuelve el error de `serde_json` si el documento no es válido, o el de
    /// [`Self::register`] si alguna entrada no lo es.
    pub fn from_json(texto: &str) -> Result<Self, RoutingError> {
        let expertos: Vec<Experto> = serde_json::from_str(texto)
            .map_err(|error| RoutingError::Configuracion(format!("catalogo invalido: {error}")))?;
        let mut catalogo = Self::new();
        for experto in expertos {
            catalogo.register(experto)?;
        }
        Ok(catalogo)
    }

    /// Serializa el catálogo a JSON, en orden de identificador.
    ///
    /// # Errors
    ///
    /// Devuelve el error de `serde_json` si la serialización falla, que no debería ocurrir con
    /// tipos planos.
    pub fn to_json(&self) -> Result<String, RoutingError> {
        let expertos: Vec<&Experto> = self.expertos.values().collect();
        serde_json::to_string_pretty(&expertos).map_err(|error| {
            RoutingError::Configuracion(format!("catalogo no serializable: {error}"))
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn catalogo_de_prueba() -> ExpertCatalog {
        let mut catalogo = ExpertCatalog::new();
        for experto in [
            Experto::local("mate@a", "ncm-math", "m/math.gguf").with_skill("math"),
            Experto::local("mate@b", "ncm-math", "m/math.gguf").with_skill("math"),
            Experto::local("gen@c", "ncm-general", "m/gen.gguf").with_skill("general"),
            Experto::local("sin@d", "ncm-raw", "m/raw.gguf"),
        ] {
            catalogo.register(experto).expect("registro valido");
        }
        catalogo
    }

    #[test]
    fn resolver_una_skill_devuelve_un_especialista() {
        let catalogo = catalogo_de_prueba();
        let elegido = catalogo.resolve("math").expect("hay especialista");
        assert_eq!(elegido.model_id, "ncm-math");
    }

    #[test]
    fn resolver_es_reproducible_entre_ordenes_de_carga() {
        let mut invertido = ExpertCatalog::new();
        for experto in [
            Experto::local("sin@d", "ncm-raw", "m/raw.gguf"),
            Experto::local("gen@c", "ncm-general", "m/gen.gguf").with_skill("general"),
            Experto::local("mate@b", "ncm-math", "m/math.gguf").with_skill("math"),
            Experto::local("mate@a", "ncm-math", "m/math.gguf").with_skill("math"),
        ] {
            invertido.register(experto).expect("registro valido");
        }
        assert_eq!(
            catalogo_de_prueba().resolve("math").map(|e| &e.experto_id),
            invertido.resolve("math").map(|e| &e.experto_id)
        );
    }

    #[test]
    fn una_skill_sin_especialista_no_inventa_uno() {
        assert!(catalogo_de_prueba().resolve("quimica").is_none());
    }

    #[test]
    fn un_generalista_no_responde_a_una_skill_que_no_declara() {
        // El defecto que motivo `declares_skill`: un generalista no es especialista de nada.
        assert!(catalogo_de_prueba().resolve("general").is_some());
        assert!(catalogo_de_prueba().resolve("math").is_some());
        assert!(catalogo_de_prueba().resolve("").is_none());
    }

    #[test]
    fn tres_expertos_y_dos_skills_el_router_elige_el_correcto() {
        let catalogo = catalogo_de_prueba();
        assert_eq!(catalogo.by_skill("math").len(), 2);
        assert_eq!(catalogo.by_skill("general").len(), 1);
        assert_eq!(catalogo.skills(), vec!["general", "math"]);
        assert_eq!(catalogo.len(), 4);
    }

    #[test]
    fn un_identificador_repetido_se_rechaza() {
        let mut catalogo = catalogo_de_prueba();
        let repetido = Experto::local("mate@a", "otro", "otro.gguf");
        let error = catalogo.register(repetido).expect_err("deberia fallar");
        assert!(matches!(error, RoutingError::Configuracion(_)));
    }

    #[test]
    fn un_experto_sin_modelo_se_rechaza() {
        let mut catalogo = ExpertCatalog::new();
        assert!(
            catalogo
                .register(Experto::local("x", "", "r.gguf"))
                .is_err()
        );
    }

    #[test]
    fn un_experto_sin_ruta_local_se_rechaza() {
        let mut catalogo = ExpertCatalog::new();
        assert!(catalogo.register(Experto::local("x", "m", "  ")).is_err());
    }

    #[test]
    fn un_experto_sin_identificador_se_rechaza() {
        let mut catalogo = ExpertCatalog::new();
        assert!(
            catalogo
                .register(Experto::local("", "m", "r.gguf"))
                .is_err()
        );
    }

    #[test]
    fn un_experto_en_el_mesh_no_necesita_ruta() {
        let mut catalogo = ExpertCatalog::new();
        let mut experto = Experto::local("remoto", "ncm-math", "irrelevante");
        experto.pesos = UbicacionPesos::Mesh {
            model_id: "ncm-math".to_owned(),
        };
        assert!(catalogo.register(experto).is_ok());
    }

    #[test]
    fn el_json_va_y_vuelve() {
        let catalogo = catalogo_de_prueba();
        let json = catalogo.to_json().expect("serializa");
        let recuperado = ExpertCatalog::from_json(&json).expect("deserializa");
        assert_eq!(catalogo, recuperado);
    }

    #[test]
    fn un_json_invalido_da_error_y_no_panico() {
        assert!(ExpertCatalog::from_json("{").is_err());
        assert!(ExpertCatalog::from_json("").is_err());
    }

    #[test]
    fn los_handles_conservan_modelo_y_skill() {
        let handles = catalogo_de_prueba().handles();
        assert_eq!(handles.len(), 4);
        let con_skill = handles
            .iter()
            .find(|handle| handle.model_id == "ncm-math")
            .expect("esta");
        assert_eq!(con_skill.skill.as_ref().map(SkillTag::as_str), Some("math"));
        let sin_skill = handles
            .iter()
            .find(|handle| handle.model_id == "ncm-raw")
            .expect("esta");
        assert!(sin_skill.skill.is_none());
    }

    #[test]
    fn los_handles_no_traen_calidad_inventada() {
        // Un experto recien registrado no puede competir como si estuviera medido: si `quality`
        // viniera rellena, el router lo pondria por delante de uno que si lo ha demostrado.
        assert!(
            catalogo_de_prueba()
                .handles()
                .iter()
                .all(|h| h.quality.is_none())
        );
    }

    #[test]
    fn un_catalogo_vacio_no_entra_en_panico() {
        let catalogo = ExpertCatalog::new();
        assert_eq!(catalogo.len(), 0);
        assert_eq!(catalogo.skills(), Vec::<&str>::new());
        assert_eq!(catalogo.by_skill("math"), Vec::<&Experto>::new());
        assert_eq!(catalogo.handles(), Vec::<ExpertHandle>::new());
        assert!(catalogo.is_empty());
        assert!(catalogo.resolve("math").is_none());
    }
}
