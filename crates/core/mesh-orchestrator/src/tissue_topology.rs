//! La topología del tejido: qué células hay, quién cubre qué y quién es irremplazable.
//!
//! # Qué añade sobre lo que ya hay
//!
//! El registro de nodos sabe **qué células existen**. El catálogo de expertos sabe **qué modelos**
//! sirve cada una. El perfil (ticket 2) sabe **cómo de buena** es cada una. **Ninguno sabe si el
//! tejido puede sobrevivir a la muerte de una célula**, y esa es la pregunta que un organismo tiene que
//! poder contestar antes de que se caiga algo.
//!
//! ```text
//! célula     skills          respaldo
//! A          codigo          B, C      -> si A muere, la skill sigue cubierta
//! B          codigo          A, C
//! C          matematicas     —         -> CRÍTICA: si C muere, no hay matemáticas
//! ```
//!
//! # La premisa del encargo que no se puede cumplir: las aristas
//!
//! El ticket pedía un campo `edges` «actualizado desde `GossipPayload`». **El anuncio no lleva
//! vecinos ni aristas**, y se comprobó en el propio tipo:
//!
//! ```text
//! GossipPayload { node_id, host, ingress_port, worker_port, models, skills, public_key, signature }
//! ```
//!
//! No hay campo de vecinos. Y no se puede inferir: recibir un anuncio prueba que el emisor **pudo
//! alcanzarnos a nosotros**, no que nosotros podamos alcanzarle a él ni que él conozca a un tercero.
//! Inferir la arista inversa a partir de la recepción es exactamente el tipo de suposición que
//! produciría un mapa del tejido que no corresponde a la red.
//!
//! Por eso [`TissueTopology::desde_anuncios`] construye **células y cobertura** —que sí se deducen sin
//! inventar nada— y las aristas se **declaran** con [`TissueTopology::declarar_arista`], que es lo que
//! hace el plano de control cuando conoce la tabla de reenvío. Una topología sin aristas declaradas
//! sigue sirviendo para lo que importa: saber quién es irremplazable.
//!
//! # Qué combinación hace, y qué propiedad aparece
//!
//! Toma la cobertura de skills (este módulo) y la cascada conformal (ticket 6), que escala a una célula
//! más capaz cuando la barata no está segura. Juntas producen algo que ninguna puede:
//!
//! **Cuando una célula no tiene respaldo, escalar deja de tener sentido**, porque no hay a dónde
//! subir. La política correcta entonces es *aceptar la primera*, que degrada la calidad pero mantiene
//! el servicio. Aislada, la cascada escalaría hacia una célula que no existe; aislada, la topología
//! sabe que falta el respaldo y no sabe qué hacer con la confianza. Juntas eligen la política que
//! corresponde al estado real del tejido.

use std::collections::{BTreeMap, BTreeSet};

use mesh_router::SkillTag;
use serde::{Deserialize, Serialize};

/// Identificador de una célula, el mismo `node_id` del anuncio.
pub type CellId = String;

/// Lo que un anuncio dice de una célula, ya traducido.
///
/// # Por qué un DTO y no el `GossipPayload`
///
/// `mesh-orchestrator` **no depende de `mesh-discovery`**, y esa dirección es la correcta: el
/// orquestador decide el reparto y el descubrimiento transporta anuncios, sin que ninguno tenga que
/// conocer el formato del otro. Acoplar la topología al tipo del anuncio obligaría a que un cambio en
/// el contrato de gossip tocara el módulo que decide quién es irremplazable.
///
/// Quien tenga el anuncio lo traduce con [`AnuncioDeCelula::desde_partes`]; el transporte se queda
/// donde estaba.
#[derive(Debug, Clone, PartialEq, Eq, Default, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct AnuncioDeCelula {
    /// Identificador del nodo.
    pub node_id: String,
    /// Modelos que sirve.
    pub modelos: Vec<String>,
    /// Skill declarada **por modelo**.
    pub skills: BTreeMap<String, String>,
    /// Puerto del ingress. `0` = no anunciado.
    pub ingress_port: u16,
}

impl AnuncioDeCelula {
    /// Construye el anuncio desde las partes que ya tiene el transporte.
    ///
    /// Existe para que `hecate-node` no tenga que rellenar la estructura a mano campo a campo.
    #[must_use]
    pub fn desde_partes(
        node_id: impl Into<String>,
        modelos: Vec<String>,
        skills: BTreeMap<String, String>,
        ingress_port: u16,
    ) -> Self {
        Self {
            node_id: node_id.into(),
            modelos,
            skills,
            ingress_port,
        }
    }
}

/// Lo que aporta una célula al tejido según su anuncio.
#[derive(Debug, Clone, PartialEq, Eq, Default, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct CelulaDelTejido {
    /// Modelos que sirve.
    pub modelos: Vec<String>,
    /// Skills que cubre. Vacío = propósito general, que cubre **todas**.
    pub skills: BTreeSet<SkillTag>,
    /// Si se puede alcanzar su ingress. Una célula sin ingress está en el tejido pero no atiende.
    pub alcanzable: bool,
}

impl CelulaDelTejido {
    /// `true` si esta célula cubre la skill pedida.
    ///
    /// Una célula sin skills declaradas cubre **todo**: es lo que dice el anuncio cuando `skills` va
    /// vacío, y tratarla como «no cubre nada» dejaría al tejido sin cobertura por un nodo que
    /// funciona.
    #[must_use]
    pub fn cubre(&self, skill: &SkillTag) -> bool {
        self.skills.is_empty() || self.skills.contains(skill)
    }
}

/// La política de cascada que corresponde al estado del tejido.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum PoliticaDeCascada {
    /// Hay al menos dos células que cubren la skill: se puede escalar a la siguiente.
    Escalar,
    /// Sólo hay una célula que cubre la skill: **no hay a dónde escalar**.
    ///
    /// La cascada deja de escalar y acepta la primera respuesta. Es peor calidad y mejor
    /// disponibilidad: rechazar la única célula que puede atender es negar el servicio.
    AceptarPrimera,
    /// Ninguna célula cubre la skill. No hay política que aplicar.
    SinCobertura,
}

/// El estado del tejido: células, cobertura y aristas declaradas.
#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct TissueTopology {
    /// Células por identificador.
    pub cells: BTreeMap<CellId, CelulaDelTejido>,
    /// Aristas **declaradas** por el plano de control: `(desde, hasta)` significa «desde alcanza a
    /// hasta». No se infieren de la recepción de anuncios; ver la documentación del módulo.
    pub edges: BTreeSet<(CellId, CellId)>,
    /// Skill -> células que la cubren. Se recalcula con [`Self::recalcular_cobertura`].
    pub coverage: BTreeMap<SkillTag, BTreeSet<CellId>>,
}

impl TissueTopology {
    /// Construye la topología a partir de anuncios de gossip.
    ///
    /// **No construye aristas**: el anuncio no las trae. Ver la documentación del módulo para por qué
    /// inferirlas sería inventar la red.
    #[must_use]
    pub fn desde_anuncios(anuncios: &[AnuncioDeCelula]) -> Self {
        let mut topologia = Self::default();
        for anuncio in anuncios {
            topologia.incorporar(anuncio);
        }
        topologia.recalcular_cobertura();
        topologia
    }

    /// Incorpora o actualiza una célula desde su anuncio.
    ///
    /// Si el nodo ya estaba, se **reemplaza** su entrada: un anuncio nuevo dice lo que el nodo hace
    /// ahora, y conservar la unión de lo viejo y lo nuevo dejaría skills fantasma cubiertas por una
    /// célula que ya no las sirve.
    pub fn incorporar(&mut self, anuncio: &AnuncioDeCelula) {
        let mut skills: BTreeSet<SkillTag> = BTreeSet::new();
        // El anuncio declara skill **por modelo**. Si un modelo viene sin skill, el nodo tiene al
        // menos un modelo de propósito general, y eso significa «cubre todo»: se deja el conjunto
        // vacío a propósito.
        let todas_declaradas = !anuncio.modelos.is_empty()
            && anuncio
                .modelos
                .iter()
                .all(|modelo| anuncio.skills.contains_key(modelo));
        if todas_declaradas {
            for modelo in &anuncio.modelos {
                if let Some(skill) = anuncio.skills.get(modelo) {
                    skills.insert(SkillTag::new(skill.clone()));
                }
            }
        }
        self.cells.insert(
            anuncio.node_id.clone(),
            CelulaDelTejido {
                modelos: anuncio.modelos.clone(),
                skills,
                // Un nodo sin ingress no atiende peticiones: sigue en el tejido para el reparto de
                // capas, pero no cubre una skill de cara al cliente.
                alcanzable: anuncio.ingress_port > 0,
            },
        );
    }

    /// Retira una célula del tejido, como cuando su anuncio deja de llegar.
    pub fn retirar(&mut self, node_id: &str) {
        self.cells.remove(node_id);
        self.edges
            .retain(|(desde, hasta)| desde != node_id && hasta != node_id);
        self.recalcular_cobertura();
    }

    /// Declara que `desde` puede alcanzar a `hasta`.
    ///
    /// Es lo que el plano de control sabe y el anuncio no. No se valida que las dos células existan:
    /// una arista hacia una célula que aún no se ha anunciado puede ser legítima durante el arranque,
    /// y descartarla obligaría a reordenar los anuncios.
    pub fn declarar_arista(&mut self, desde: impl Into<CellId>, hasta: impl Into<CellId>) {
        self.edges.insert((desde.into(), hasta.into()));
    }

    /// Recalcula `coverage` a partir de las células **alcanzables**.
    ///
    /// Las células que no atienden no cuentan como cobertura: prometer redundancia con un nodo que no
    /// recibe peticiones es peor que no tenerla, porque el tejido creería estar cubierto.
    pub fn recalcular_cobertura(&mut self) {
        self.coverage.clear();
        for (node_id, celula) in &self.cells {
            if !celula.alcanzable {
                continue;
            }
            // Una célula sin skills declaradas cubre todo lo que el tejido conozca. Se materializa
            // aquí y no en cada consulta para que `coverage` sirva de índice.
            if celula.skills.is_empty() {
                for skill in self.skills_conocidas() {
                    self.coverage
                        .entry(skill)
                        .or_default()
                        .insert(node_id.clone());
                }
            } else {
                for skill in &celula.skills {
                    self.coverage
                        .entry(skill.clone())
                        .or_default()
                        .insert(node_id.clone());
                }
            }
        }
        // Una skill sin ninguna célula no está en `coverage`: el mapa sólo lista lo cubierto, y
        // [`Self::sin_cobertura`] es la consulta para el resto.
        self.coverage.retain(|_, celulas| !celulas.is_empty());
    }

    /// Las skills que el tejido declara, unidas de todas sus células.
    #[must_use]
    pub fn skills_conocidas(&self) -> BTreeSet<SkillTag> {
        let mut skills: BTreeSet<SkillTag> = BTreeSet::new();
        for celula in self.cells.values() {
            skills.extend(celula.skills.iter().cloned());
        }
        skills
    }

    /// Las células que cubren una skill, en orden estable.
    #[must_use]
    pub fn celulas_para(&self, skill: &SkillTag) -> Vec<&CellId> {
        self.coverage
            .get(skill)
            .map(|celulas| celulas.iter().collect())
            .unwrap_or_default()
    }

    /// Cuántas células cubren una skill.
    #[must_use]
    pub fn redundancy_score(&self, skill: &SkillTag) -> usize {
        self.coverage.get(skill).map_or(0, BTreeSet::len)
    }

    /// Las células cuya muerte deja alguna skill sin cobertura.
    ///
    /// Es la pregunta que un organismo tiene que poder contestar: **¿qué se cae si se cae esto?**
    /// Se calcula quitando cada célula y mirando si alguna skill que cubría se queda sin nadie. La
    /// alternativa —contar cuántas células cubren cada skill y marcar las de conteo 1— da lo mismo
    /// para el caso de una skill, y se equivoca cuando una célula es la única que cubre **dos**.
    #[must_use]
    pub fn critical_cells(&self) -> Vec<CellId> {
        let mut criticas: BTreeSet<CellId> = BTreeSet::new();
        for node_id in self.cells.keys() {
            for celulas in self.coverage.values() {
                if celulas.contains(node_id) && celulas.len() == 1 {
                    criticas.insert(node_id.clone());
                    break;
                }
            }
            if !self.edges.is_empty() {
                // Una célula también es crítica si es la única que alcanza a otra que atiende: sin
                // ella, esa otra queda aislada aunque tenga respaldo de skill.
                let alcanzadas: BTreeSet<&CellId> = self
                    .edges
                    .iter()
                    .filter(|(desde, _)| desde == node_id)
                    .map(|(_, hasta)| hasta)
                    .collect();
                for hasta in alcanzadas {
                    let otras: usize = self.edges.iter().filter(|(_, h)| h == hasta).count();
                    if otras == 1 {
                        criticas.insert(node_id.clone());
                        break;
                    }
                }
            }
        }
        criticas.into_iter().collect()
    }

    /// Si una skill se queda sin nadie cuando muere una célula concreta.
    #[must_use]
    pub fn es_critica_para(&self, node_id: &str, skill: &SkillTag) -> bool {
        self.coverage
            .get(skill)
            .is_some_and(|celulas| celulas.len() == 1 && celulas.contains(node_id))
    }

    /// Las skills que nadie cubre.
    #[must_use]
    pub fn sin_cobertura(&self) -> Vec<SkillTag> {
        self.skills_conocidas()
            .into_iter()
            .filter(|skill| !self.coverage.contains_key(skill))
            .collect()
    }

    /// El estado de un nodo concreto respecto a su cobertura.
    ///
    /// Devuelve `false` si el nodo anuncia skills redundantes entre sí: cubrir dos skills él solo no
    /// es redundancia, es el mismo punto único de fallo dos veces.
    #[must_use]
    pub fn redundancia_real_de(&self, node_id: &str) -> bool {
        self.cells.get(node_id).is_some_and(|celula| {
            celula.alcanzable
                && celula.skills.iter().all(|skill| {
                    self.coverage
                        .get(skill)
                        .is_some_and(|celulas| celulas.len() >= 2)
                })
        })
    }

    /// Qué política de cascada corresponde a una skill.
    ///
    /// # Por qué esto es lo que hace útil la topología
    ///
    /// La cascada conformal (ticket 6) sube a la siguiente célula cuando la barata no está segura. Si
    /// la skill sólo la cubre **una** célula, no hay siguiente: escalar sería intentar elegir una
    /// célula que no existe. La política correcta es aceptar su respuesta y publicarlo, porque negar
    /// el único servicio disponible es peor que darlo con la calidad que haya.
    #[must_use]
    pub fn politica_para(&self, skill: &SkillTag) -> PoliticaDeCascada {
        let cubiertas = self.redundancy_score(skill);
        // Una skill que el tejido ni siquiera declara se trata como sin cobertura: no se inventa un
        // respaldo que nadie ha anunciado.
        match cubiertas {
            0 => PoliticaDeCascada::SinCobertura,
            1 => PoliticaDeCascada::AceptarPrimera,
            _ => PoliticaDeCascada::Escalar,
        }
    }

    /// Resumen del tejido para publicar. Es lo que un operador mira para saber si puede dormir.
    #[must_use]
    pub fn resumen(&self) -> ResumenDelTejido {
        let criticas = self.critical_cells();
        let sin_cobertura = self.skills_conocidas().len() - self.coverage.len();
        ResumenDelTejido {
            celulas: self.cells.len(),
            alcanzables: self.cells.values().filter(|c| c.alcanzable).count(),
            skills_cubiertas: self.coverage.len(),
            skills_sin_cobertura: sin_cobertura,
            celulas_criticas: criticas,
            aristas: self.edges.len(),
        }
    }
}

/// El resumen que publica `/health` y el informe del tejido.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct ResumenDelTejido {
    /// Células conocidas.
    pub celulas: usize,
    /// Cuántas de ellas atienden peticiones.
    pub alcanzables: usize,
    /// Skills con al menos una célula.
    pub skills_cubiertas: usize,
    /// Skills declaradas que nadie cubre. Debería ser cero salvo durante un arranque.
    pub skills_sin_cobertura: usize,
    /// Células cuya muerte deja una skill sin cobertura.
    pub celulas_criticas: Vec<CellId>,
    /// Aristas declaradas.
    pub aristas: usize,
}

#[cfg(test)]
mod tests;
