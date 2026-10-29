//! Selección de expertos para una consulta, con registro local y de clúster.
//!
//! Este módulo responde a una pregunta que el router de rutas no se hacía: **dada esta
//! consulta, ¿a qué experto se le manda?** El router de rutas (`swarm_route`) filtra por
//! `model_id` exacto y minimiza coste; aquí se añade la señal de *skill* y la comparación
//! entre un experto local y uno remoto.
//!
//! # Decisiones que conviene conocer antes de tocar esto
//!
//! - **Este crate no depende de `tokio` y este módulo sigue siendo puramente síncrono.**
//!   [`ExpertRouter::route`] es una función de decisión sin E/S: el registro se le pasa
//!   construido. Así el router sigue siendo determinista, que es lo que promete el crate.
//! - **El coste de carga (`load_penalty_ms`) sólo se aplica a los expertos locales.** La
//!   carga de un nodo remoto no se observa desde aquí; inventarla sería un dato falso.
//! - **Si la consulta pide una skill que ningún experto declara, el resultado es vacío.** Es
//!   deliberado: devolver «el que más se parezca» escondería una configuración incorrecta
//!   detrás de una respuesta plausible. Quien llama decide qué hacer con la lista vacía.

use std::cmp::Ordering;
use std::fmt;

use serde::{Deserialize, Serialize};

/// Diferencia de latencia por debajo de la cual se prefiere el experto local.
///
/// Es una **política**, no una medición: ahorra un salto de red y la varianza que trae. Lo
/// único medido en este proyecto es el RTT de loopback (0,036 ms), que no representa un
/// enlace real, así que el umbral se elige por política y se puede sustituir sin tocar el
/// algoritmo.
pub const LOCAL_PREFERENCE_MS: f64 = 20.0;

/// Identificador estable de un nodo del mesh.
///
/// Vive aquí porque `mesh_router` es la crate común más baja que conocen los dos planos del
/// control: el orquestador ya depende de ella y así no hace falta duplicar el tipo.
#[derive(Debug, Clone, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(transparent)]
pub struct NodeId(String);

impl NodeId {
    /// Construye un identificador a partir de cualquier cosa convertible en `String`.
    pub fn new(id: impl Into<String>) -> Self {
        Self(id.into())
    }

    /// Devuelve el identificador como cadena.
    #[must_use]
    pub fn as_str(&self) -> &str {
        &self.0
    }
}

impl fmt::Display for NodeId {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter.write_str(&self.0)
    }
}

impl From<&str> for NodeId {
    fn from(id: &str) -> Self {
        Self::new(id)
    }
}

impl From<String> for NodeId {
    fn from(id: String) -> Self {
        Self::new(id)
    }
}

impl AsRef<str> for NodeId {
    fn as_ref(&self) -> &str {
        self.as_str()
    }
}

/// Etiqueta de la habilidad que un experto declara cubrir.
///
/// Es un valor declarado, no inferido: hoy el repositorio no tiene ningún mecanismo que
/// deduzca la skill de una consulta. Mientras eso no exista, la etiqueta sirve para que un
/// operador clasifique sus expertos a mano y para que el filtro sea explícito.
#[derive(Debug, Clone, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(transparent)]
pub struct SkillTag(String);

impl SkillTag {
    /// Construye una etiqueta a partir de cualquier cosa convertible en `String`.
    pub fn new(skill: impl Into<String>) -> Self {
        Self(skill.into())
    }

    /// Devuelve la etiqueta como cadena.
    #[must_use]
    pub fn as_str(&self) -> &str {
        &self.0
    }
}

impl fmt::Display for SkillTag {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter.write_str(&self.0)
    }
}

impl From<&str> for SkillTag {
    fn from(skill: &str) -> Self {
        Self::new(skill)
    }
}

impl From<String> for SkillTag {
    fn from(skill: String) -> Self {
        Self::new(skill)
    }
}

/// Handle a un experto servible.
///
/// Las latencias son **declaradas**: quien construye el handle es quien sabe si vienen de una
/// medición o de una ficha técnica. Este módulo no las mide.
#[derive(Debug, Clone, PartialEq)]
pub struct ExpertHandle {
    /// Identificador del experto dentro del registro.
    pub id: String,
    /// Modelo que sirve. Es la misma clave que usa el router de rutas.
    pub model_id: String,
    /// Skill declarada, si el operador la conoce.
    pub skill: Option<SkillTag>,
    /// Latencia base del experto sin carga, en milisegundos.
    pub base_latency_ms: f64,
    /// Penalización por carga observada, en milisegundos.
    ///
    /// Sólo se aplica a los expertos locales: la carga de un nodo remoto no se observa desde
    /// aquí.
    pub load_penalty_ms: f64,
    /// Calidad **medida** de las respuestas de este experto, si hay alguna.
    ///
    /// `None` significa «no se ha medido», no «mide cero». La diferencia importa en [`Self`] y en
    /// el comparador: un experto sin medida no puede quedar por detrás de uno que mide 0,05 sólo
    /// porque nadie le ha preguntado todavía.
    pub quality: Option<f32>,
}

impl ExpertHandle {
    /// Crea un handle sin skill declarada y sin penalización de carga.
    #[must_use]
    pub fn new(id: impl Into<String>, model_id: impl Into<String>, base_latency_ms: f64) -> Self {
        Self {
            id: id.into(),
            model_id: model_id.into(),
            skill: None,
            base_latency_ms,
            load_penalty_ms: 0.0,
            quality: None,
        }
    }

    /// Declara la calidad medida de este experto.
    ///
    /// Lo llama quien **observa** las respuestas (el ingress, que es quien tiene el juez y el
    /// tap). El router no mide nada: recibe el número y lo usa para ordenar. Mantener esa
    /// dirección es lo que permite que `mesh-router` siga siendo puro y sin red.
    #[must_use]
    pub const fn with_quality(mut self, quality: f32) -> Self {
        self.quality = Some(quality);
        self
    }

    /// Declara la skill que cubre el experto.
    #[must_use]
    pub fn with_skill(mut self, skill: impl Into<SkillTag>) -> Self {
        self.skill = Some(skill.into());
        self
    }

    /// Declara la penalización por carga observada.
    #[must_use]
    pub fn with_load_penalty(mut self, load_penalty_ms: f64) -> Self {
        self.load_penalty_ms = load_penalty_ms;
        self
    }

    /// Latencia efectiva del experto si se sirve en este nodo.
    ///
    /// Nunca es negativa: una latencia negativa es un error de quien declaró el handle, y
    /// propagarla haría que el experto «ganara» todas las comparaciones.
    #[must_use]
    pub fn local_latency_ms(&self) -> f64 {
        (self.base_latency_ms + self.load_penalty_ms).max(0.0)
    }
}

/// Estimación de la latencia de red hasta el nodo que aloja un experto remoto.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct LatencyEstimate {
    /// Latencia de red estimada, en milisegundos.
    pub network_ms: f64,
    /// Si la estimación viene de una medición de este equipo o es un valor declarado.
    ///
    /// Existe por la misma razón que `mesh_profiler::FieldSource`: un número sin procedencia
    /// se acaba citando como si fuera una medición.
    pub measured: bool,
}

impl LatencyEstimate {
    /// Estimación declarada, sin medición detrás.
    #[must_use]
    pub fn declared(network_ms: f64) -> Self {
        Self {
            network_ms,
            measured: false,
        }
    }

    /// Estimación obtenida de una medición.
    #[must_use]
    pub fn measured(network_ms: f64) -> Self {
        Self {
            network_ms,
            measured: true,
        }
    }
}

/// Consulta que hay que atender.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Query {
    /// Modelo pedido. Vacío significa «cualquiera».
    pub model_id: String,
    /// Skill requerida. `None` significa «cualquier skill».
    pub skill: Option<SkillTag>,
}

impl Query {
    /// Consulta sin skill requerida para un modelo concreto.
    #[must_use]
    pub fn new(model_id: impl Into<String>) -> Self {
        Self {
            model_id: model_id.into(),
            skill: None,
        }
    }

    /// Añade la skill requerida.
    #[must_use]
    pub fn with_skill(mut self, skill: impl Into<SkillTag>) -> Self {
        self.skill = Some(skill.into());
        self
    }
}

/// Registro de expertos, separado por dónde se sirven.
#[derive(Debug, Clone, Default, PartialEq)]
pub struct ExpertRegistry {
    /// Expertos que este nodo puede servir sin red.
    pub local: Vec<ExpertHandle>,
    /// Expertos accesibles en el mesh, con el nodo que los aloja y su latencia estimada.
    pub remote: Vec<(NodeId, ExpertHandle, LatencyEstimate)>,
}

/// Experto elegido para atender una consulta.
#[derive(Debug, Clone, PartialEq)]
pub struct ExpertSelection {
    /// Handle del experto.
    pub handle: ExpertHandle,
    /// Si el experto se sirve en este nodo. Equivale a `node.is_none()`.
    pub is_local: bool,
    /// Nodo que aloja el experto, si es remoto.
    pub node: Option<NodeId>,
    /// Latencia estimada, en milisegundos.
    ///
    /// Es una estimación, no una medición: para un local sale de la latencia declarada más
    /// la penalización de carga; para un remoto, de la latencia declarada más la estimación
    /// de red.
    pub estimated_latency_ms: f64,
    /// `true` si el experto **declara** la skill que pide la consulta.
    ///
    /// # Por qué es un campo y no una resta de latencias
    ///
    /// [`LocalFirstExpertRouter::matches`] admite a un experto sin skill para cualquier consulta:
    /// un generalista es un respaldo legítimo. Pero admitirlo **no** es preferirlo, y sin este
    /// campo el desempate entre un especialista y un generalista lo decidía el **orden
    /// alfabético del identificador**, que no es un criterio.
    ///
    /// Medido: con dos pares anunciando la misma latencia, una consulta de matemáticas con
    /// `--skill ncm-math=math` y un par generalista sin skill, ganaba el generalista porque
    /// `general@ncm-general` ordena antes que `matematicas@ncm-math`. El especialista declarado
    /// nunca se elegía.
    ///
    /// Sólo es `true` cuando la consulta pide una skill **y** el experto la declara, así que con
    /// una consulta sin skill vale `false` para todos y no altera el orden anterior.
    pub declares_skill: bool,
}

/// Selecciona expertos para una consulta.
pub trait ExpertRouter: Send + Sync {
    /// Devuelve hasta `k` expertos, del más al menos conveniente.
    ///
    /// Un `k` de cero devuelve una lista vacía. Si la consulta pide una skill que ningún
    /// experto declara, también devuelve una lista vacía: el silencio es preferible a una
    /// respuesta plausible sobre un experto que no cubre la consulta.
    fn route(&self, query: &Query, registry: &ExpertRegistry, k: usize) -> Vec<ExpertSelection>;
}

/// Router que prefiere el experto local cuando la diferencia es pequeña.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct LocalFirstExpertRouter {
    /// Umbral de preferencia local, en milisegundos.
    local_preference_ms: f64,
}

impl Default for LocalFirstExpertRouter {
    fn default() -> Self {
        Self {
            local_preference_ms: LOCAL_PREFERENCE_MS,
        }
    }
}

impl LocalFirstExpertRouter {
    /// Crea un router con un umbral propio.
    ///
    /// Un umbral negativo se eleva a cero: no tiene sentido preferir lo remoto por decreto.
    #[must_use]
    pub fn new(local_preference_ms: f64) -> Self {
        Self {
            local_preference_ms: local_preference_ms.max(0.0),
        }
    }

    /// Umbral efectivo de preferencia local.
    #[must_use]
    pub fn local_preference_ms(&self) -> f64 {
        self.local_preference_ms
    }

    /// Indica si un experto puede atender la consulta.
    ///
    /// La skill declarada filtra **sólo si el experto declara alguna**. Un experto sin skill
    /// se considera de propósito general y sigue siendo elegible: es lo que hace que añadir
    /// clasificación de consultas no convierta un nodo que funciona en un 404. Declarar una
    /// skill, en cambio, **restringe**: un experto que declara `code` deja de atender `chat`.
    fn matches(query: &Query, handle: &ExpertHandle) -> bool {
        let model_ok = query.model_id.is_empty() || handle.model_id == query.model_id;
        let skill_ok = query.skill.as_ref().is_none_or(|required| {
            handle
                .skill
                .as_ref()
                .is_none_or(|declared| declared == required)
        });
        model_ok && skill_ok
    }

    /// `true` si el experto **declara** exactamente la skill que pide la consulta.
    ///
    /// Es distinto de [`Self::matches`]: aquél decide quién **puede** atender (un generalista
    /// puede), éste decide quién **debe** ir primero (el especialista debe). Conflatar los dos fue
    /// el defecto que dejaba al especialista en segundo lugar.
    fn declares(query: &Query, handle: &ExpertHandle) -> bool {
        query
            .skill
            .as_ref()
            .is_some_and(|required| handle.skill.as_ref() == Some(required))
    }

    /// Compara dos candidatos por latencia, con desempate estable por identificador.
    ///
    /// **La skill declarada manda sobre la latencia.** Un experto que declara la skill pedida va
    /// antes que uno que no la declara, aunque el segundo esté más cerca: un generalista barato
    /// que no sabe de lo que se le pregunta no es una respuesta más rápida, es una respuesta peor.
    ///
    /// `total_cmp` en lugar de `partial_cmp` porque una latencia declarada puede ser `NaN` y
    /// el orden tiene que ser total: el router es determinista o no es router.
    fn compare(left: &ExpertSelection, right: &ExpertSelection) -> Ordering {
        right
            .declares_skill
            .cmp(&left.declares_skill)
            // La calidad medida va antes que la latencia, pero **sólo decide cuando los dos
            // candidatos la tienen**. Si se comparara `None` contra `Some(0.0)`, un experto
            // recién descubierto perdería frente a uno que mide mal, y el que mide mal no
            // mejoraría nunca porque no se le llamaría. Con `Equal` cuando falta una medida, el
            // orden vuelve a ser el de siempre: latencia.
            .then_with(|| match (left.handle.quality, right.handle.quality) {
                (Some(izquierda), Some(derecha)) => derecha.total_cmp(&izquierda),
                _ => Ordering::Equal,
            })
            .then_with(|| {
                left.estimated_latency_ms
                    .total_cmp(&right.estimated_latency_ms)
            })
            .then_with(|| left.handle.id.cmp(&right.handle.id))
            .then_with(|| left.node.cmp(&right.node))
    }
}

impl ExpertRouter for LocalFirstExpertRouter {
    fn route(&self, query: &Query, registry: &ExpertRegistry, k: usize) -> Vec<ExpertSelection> {
        if k == 0 {
            return Vec::new();
        }

        let mut candidates: Vec<ExpertSelection> = Vec::new();

        for handle in &registry.local {
            if !Self::matches(query, handle) {
                continue;
            }
            candidates.push(ExpertSelection {
                estimated_latency_ms: handle.local_latency_ms(),
                handle: handle.clone(),
                is_local: true,
                node: None,
                declares_skill: Self::declares(query, handle),
            });
        }

        for (node, handle, estimate) in &registry.remote {
            if !Self::matches(query, handle) {
                continue;
            }
            candidates.push(ExpertSelection {
                estimated_latency_ms: (handle.base_latency_ms + estimate.network_ms).max(0.0),
                handle: handle.clone(),
                is_local: false,
                node: Some(node.clone()),
                declares_skill: Self::declares(query, handle),
            });
        }

        candidates.sort_by(Self::compare);

        // Regla de negocio: si el mejor local no es mucho peor que el mejor remoto, se queda
        // el local. Ahorra un salto de red y su varianza a cambio de una latencia declarada
        // que, por debajo del umbral, el usuario no distingue.
        let best_local = candidates.iter().position(|candidate| candidate.is_local);
        if let (Some(local_index), Some(remote_index)) = (
            best_local,
            candidates.iter().position(|candidate| !candidate.is_local),
        ) {
            // Cuánto tarda MÁS el local que el remoto. Si es negativo, el local ya gana y el
            // margen sobra; si supera el umbral, el ahorro de red no compensa la espera.
            let extra = candidates[local_index].estimated_latency_ms
                - candidates[remote_index].estimated_latency_ms;
            if extra < self.local_preference_ms && local_index > 0 {
                let chosen = candidates.remove(local_index);
                candidates.insert(0, chosen);
            }
        }

        candidates.truncate(k);
        candidates
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn registry() -> ExpertRegistry {
        ExpertRegistry {
            local: vec![
                ExpertHandle::new("local-chat", "ncm-chat", 100.0).with_skill("chat"),
                ExpertHandle::new("local-code", "ncm-code", 400.0).with_skill("code"),
            ],
            remote: vec![(
                NodeId::from("peer-1"),
                ExpertHandle::new("remote-code", "ncm-code", 50.0).with_skill("code"),
                LatencyEstimate::declared(10.0),
            )],
        }
    }

    #[test]
    fn prefiere_local_si_la_latencia_es_similar() {
        let registry = ExpertRegistry {
            local: vec![ExpertHandle::new("local", "ncm", 100.0)],
            remote: vec![(
                NodeId::from("peer"),
                ExpertHandle::new("remote", "ncm", 100.0),
                LatencyEstimate::declared(10.0),
            )],
        };
        let router = LocalFirstExpertRouter::default();
        let chosen = router.route(&Query::new("ncm"), &registry, 1);
        assert_eq!(chosen.len(), 1);
        assert!(
            chosen[0].is_local,
            "el local debe ganar por 10 ms de margen"
        );
        assert_eq!(chosen[0].estimated_latency_ms, 100.0);
    }

    #[test]
    fn elige_remoto_si_es_mucho_mas_rapido() {
        let registry = ExpertRegistry {
            local: vec![ExpertHandle::new("local", "ncm", 400.0)],
            remote: vec![(
                NodeId::from("peer"),
                ExpertHandle::new("remote", "ncm", 50.0),
                LatencyEstimate::declared(10.0),
            )],
        };
        let router = LocalFirstExpertRouter::default();
        let chosen = router.route(&Query::new("ncm"), &registry, 1);
        assert_eq!(chosen.len(), 1);
        assert!(!chosen[0].is_local);
        assert_eq!(chosen[0].node, Some(NodeId::from("peer")));
        assert_eq!(chosen[0].estimated_latency_ms, 60.0);
    }

    #[test]
    fn la_carga_penaliza_al_local() {
        let registry = ExpertRegistry {
            local: vec![ExpertHandle::new("local", "ncm", 100.0).with_load_penalty(60.0)],
            remote: vec![(
                NodeId::from("peer"),
                ExpertHandle::new("remote", "ncm", 100.0),
                LatencyEstimate::declared(10.0),
            )],
        };
        let router = LocalFirstExpertRouter::default();
        let chosen = router.route(&Query::new("ncm"), &registry, 1);
        assert_eq!(chosen.len(), 1);
        assert!(
            !chosen[0].is_local,
            "110 ms remotos frente a 160 ms locales"
        );
    }

    #[test]
    fn elige_remoto_si_el_local_no_cubre_la_skill() {
        let chosen = LocalFirstExpertRouter::default().route(
            &Query::new("ncm-code").with_skill("code"),
            &registry(),
            1,
        );
        assert_eq!(chosen.len(), 1);
        assert_eq!(chosen[0].handle.id, "remote-code");
        assert!(!chosen[0].is_local);
    }

    #[test]
    fn prefiere_el_local_de_la_misma_skill_si_esta_cerca() {
        let chosen = LocalFirstExpertRouter::default().route(
            &Query::new("ncm-chat").with_skill("chat"),
            &registry(),
            1,
        );
        assert_eq!(chosen.len(), 1);
        assert_eq!(chosen[0].handle.id, "local-chat");
    }

    #[test]
    fn una_skill_que_nadie_declara_devuelve_vacio() {
        let chosen = LocalFirstExpertRouter::default().route(
            &Query::new("ncm").with_skill("vision"),
            &registry(),
            3,
        );
        assert_eq!(chosen, Vec::new());
    }

    #[test]
    fn el_especialista_gana_al_generalista_aunque_este_mas_cerca() {
        // El defecto que este test fija: `matches` admite a un experto sin skill para cualquier
        // consulta, y el desempate entre un especialista y un generalista lo decidía el orden
        // alfabético del identificador. Con `general@ncm-general` y `matematicas@ncm-math` a la
        // misma latencia, ganaba **el generalista**, y la declaración de especialidad no servía
        // para nada.
        let registry = ExpertRegistry {
            local: Vec::new(),
            remote: vec![
                (
                    NodeId::from("general"),
                    ExpertHandle::new("general@ncm-general", "ncm-general", 0.0),
                    LatencyEstimate::declared(1.0),
                ),
                (
                    NodeId::from("matematicas"),
                    ExpertHandle::new("matematicas@ncm-math", "ncm-math", 0.0).with_skill("math"),
                    // Deliberadamente **más lento**: si ganara el más rápido, el test no estaría
                    // midiendo la skill sino la latencia.
                    LatencyEstimate::declared(50.0),
                ),
            ],
        };
        let chosen = LocalFirstExpertRouter::default().route(
            &Query::new("").with_skill("math"),
            &registry,
            1,
        );
        assert_eq!(chosen.len(), 1);
        assert_eq!(chosen[0].handle.id, "matematicas@ncm-math");
        assert!(chosen[0].declares_skill);
    }

    #[test]
    fn sin_skill_en_la_consulta_manda_la_latencia_de_siempre() {
        // El ranking nuevo no puede alterar el camino sin skill: allí nadie declara nada y el
        // orden tiene que ser exactamente el de antes.
        let chosen = LocalFirstExpertRouter::default().route(&Query::new(""), &registry(), 3);
        let latencias: Vec<f64> = chosen.iter().map(|c| c.estimated_latency_ms).collect();
        let mut ordenadas = latencias.clone();
        ordenadas.sort_by(f64::total_cmp);
        assert_eq!(latencias, ordenadas);
        assert!(chosen.iter().all(|candidate| !candidate.declares_skill));
    }

    #[test]
    fn un_experto_sin_skill_declarada_atiende_cualquier_skill() {
        // Contrato deliberado: no declarar skill significa «de propósito general», no «no
        // sirve ninguna». Declarar una skill **restringe**. Si fuera al revés, activar la
        // clasificación de consultas convertiría en 404 a todo nodo que no declare skills,
        // que son todos los de hoy.
        let registry = ExpertRegistry {
            local: vec![ExpertHandle::new("general", "ncm", 100.0)],
            remote: Vec::new(),
        };
        let chosen = LocalFirstExpertRouter::default().route(
            &Query::new("ncm").with_skill("vision"),
            &registry,
            1,
        );
        assert_eq!(chosen.len(), 1);
        assert_eq!(chosen[0].handle.id, "general");
    }

    #[test]
    fn una_skill_declarada_filtra_a_los_que_no_la_declaran() {
        let registry = ExpertRegistry {
            local: vec![
                ExpertHandle::new("solo-chat", "ncm", 10.0).with_skill("chat"),
                ExpertHandle::new("solo-codigo", "ncm", 900.0).with_skill("code"),
            ],
            remote: Vec::new(),
        };
        let router = LocalFirstExpertRouter::default();
        // Aunque `solo-chat` es 90 veces más rápido, no declara `code` y queda excluido.
        let code = router.route(&Query::new("ncm").with_skill("code"), &registry, 1);
        assert_eq!(code.len(), 1);
        assert_eq!(code[0].handle.id, "solo-codigo");

        let chat = router.route(&Query::new("ncm").with_skill("chat"), &registry, 1);
        assert_eq!(chat.len(), 1);
        assert_eq!(chat[0].handle.id, "solo-chat");
    }

    #[test]
    fn el_modelo_vacio_acepta_cualquier_experto() {
        let chosen = LocalFirstExpertRouter::default().route(&Query::new(""), &registry(), 3);
        assert_eq!(chosen.len(), 3);
    }

    #[test]
    fn k_limita_la_salida_y_respeta_el_orden() {
        let router = LocalFirstExpertRouter::default();
        let query = Query::new("");
        let all = router.route(&query, &registry(), 10);
        assert_eq!(all.len(), 3);
        // 60 ms remotos, 100 ms locales, 400 ms locales: el remoto gana por 40 ms, que es
        // más que el umbral de 20, así que el ahorro de red no compensa la espera.
        assert_eq!(all[0].handle.id, "remote-code");
        assert_eq!(all[1].handle.id, "local-chat");
        assert_eq!(all[2].handle.id, "local-code");

        let one = router.route(&query, &registry(), 1);
        assert_eq!(one.len(), 1);
        assert_eq!(one[0].handle.id, all[0].handle.id);
    }

    #[test]
    fn k_cero_devuelve_vacio() {
        let chosen = LocalFirstExpertRouter::default().route(&Query::new(""), &registry(), 0);
        assert_eq!(chosen, Vec::new());
    }

    #[test]
    fn un_registro_vacio_devuelve_vacio() {
        let chosen = LocalFirstExpertRouter::default().route(
            &Query::new("ncm"),
            &ExpertRegistry::default(),
            3,
        );
        assert_eq!(chosen, Vec::new());
    }

    #[test]
    fn el_orden_es_determinista_con_latencias_iguales() {
        let registry = ExpertRegistry {
            local: vec![
                ExpertHandle::new("zeta", "ncm", 100.0),
                ExpertHandle::new("alfa", "ncm", 100.0),
            ],
            remote: Vec::new(),
        };
        let router = LocalFirstExpertRouter::default();
        let first = router.route(&Query::new("ncm"), &registry, 2);
        let second = router.route(&Query::new("ncm"), &registry, 2);
        assert_eq!(first, second);
        assert_eq!(first[0].handle.id, "alfa");
    }

    #[test]
    fn un_umbral_negativo_se_eleva_a_cero() {
        assert_eq!(LocalFirstExpertRouter::new(-5.0).local_preference_ms(), 0.0);
    }

    #[test]
    fn una_latencia_negativa_no_adelanta_al_experto() {
        let registry = ExpertRegistry {
            local: vec![ExpertHandle::new("roto", "ncm", -500.0)],
            remote: Vec::new(),
        };
        let chosen = LocalFirstExpertRouter::default().route(&Query::new("ncm"), &registry, 1);
        assert_eq!(chosen[0].estimated_latency_ms, 0.0);
    }
}
