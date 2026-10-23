//! Afinidad de sesión por *hash*: la misma conversación, siempre el mismo nodo.
//!
//! # Por qué
//!
//! En un modelo MoE el tronco se replica en todos los nodos y los expertos se reparten. Si dos
//! peticiones de la **misma** conversación aterrizan en nodos distintos, cada una necesita los
//! expertos del otro: el tráfico entre nodos aparece justo en la decodificación, que es el
//! camino caliente. Fijando la sesión a un nodo, cada conversación se resuelve entera donde
//! están sus expertos y el tráfico entre nodos cae a cero.
//!
//! # Por qué *rendezvous* y no módulo
//!
//! El `hash(sesión) % n` clásico tiene un defecto fatal para un enjambre: al añadir o quitar un
//! nodo, **cambian de sitio casi todas las sesiones**, no sólo las del nodo afectado. Con
//! *rendezvous hashing* —el nodo con mayor `hash(sesión, nodo)`— quitar un nodo sólo reasigna
//! las sesiones que tenía ese nodo, y las demás se quedan donde estaban. En un sistema que
//! crece y se encoge por diseño, la diferencia es entre una migración y un cambio.
//!
//! ```text
//!   sesión "s-42"  ──►  max hash("s-42", n)   para n en {a, b, c}   ──►  b
//!                          quitar c  ──►  sigue siendo b
//!                          quitar b  ──►  pasa a a (sólo sus sesiones se mueven)
//! ```

use serde::{Deserialize, Serialize};

use crate::error::RoutingError;

/// Semilla fija del *hash*: cambiarla cambia el reparto y no debe hacerse en caliente.
pub const SESSION_SEED: u64 = 0x4845_4341_5445_0001;

/// Reparto de sesiones sobre un conjunto de nodos.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct SessionRouter {
    nodes: Vec<String>,
}

impl SessionRouter {
    /// Construye el reparto sobre una lista de nodos.
    ///
    /// # Errors
    /// Devuelve [`RoutingError::NoAliveNodes`] si la lista está vacía y
    /// [`RoutingError::InvalidNodeState`] si hay identificadores repetidos.
    pub fn new(nodes: impl IntoIterator<Item = String>) -> Result<Self, RoutingError> {
        let mut nodes: Vec<String> = nodes.into_iter().collect();
        if nodes.is_empty() {
            return Err(RoutingError::NoAliveNodes);
        }
        nodes.sort();
        for pair in nodes.windows(2) {
            if pair[0] == pair[1] {
                return Err(RoutingError::InvalidNodeState(format!(
                    "nodo repetido: {}",
                    pair[0]
                )));
            }
        }
        Ok(Self { nodes })
    }

    /// Nodos del reparto, en orden estable.
    #[must_use]
    pub fn nodes(&self) -> &[String] {
        &self.nodes
    }

    /// Nodo que atiende una sesión.
    ///
    /// Siempre devuelve uno: el conjunto no puede estar vacío. Se expresa como `Option` sólo
    /// para que el llamador no tenga que confiar en ese invariante sin comprobarlo.
    #[must_use]
    pub fn node_for(&self, session: &str) -> Option<&str> {
        self.nodes
            .iter()
            .max_by_key(|node| weight(session, node))
            .map(String::as_str)
    }

    /// Añade un nodo y devuelve las sesiones que cambian de sitio.
    ///
    /// # Errors
    /// Devuelve [`RoutingError::InvalidNodeState`] si el nodo ya estaba.
    pub fn add_node(&self, node: &str, sessions: &[String]) -> Result<Vec<String>, RoutingError> {
        if self.nodes.iter().any(|known| known == node) {
            return Err(RoutingError::InvalidNodeState(format!(
                "nodo desconocido: {node}"
            )));
        }
        let mut nodes = self.nodes.clone();
        nodes.push(node.to_owned());
        let updated = Self { nodes };
        Ok(moved(Some(self), &updated, sessions))
    }

    /// Quita un nodo y devuelve las sesiones que cambian de sitio.
    ///
    /// # Errors
    /// Devuelve [`RoutingError::InvalidNodeState`] si el nodo no estaba o si era el único.
    pub fn remove_node(
        &self,
        node: &str,
        sessions: &[String],
    ) -> Result<Vec<String>, RoutingError> {
        if !self.nodes.iter().any(|known| known == node) {
            return Err(RoutingError::InvalidNodeState(format!(
                "nodo desconocido: {node}"
            )));
        }
        let nodes: Vec<String> = self
            .nodes
            .iter()
            .filter(|known| known.as_str() != node)
            .cloned()
            .collect();
        if nodes.is_empty() {
            return Err(RoutingError::NoAliveNodes);
        }
        let updated = Self { nodes };
        Ok(moved(Some(self), &updated, sessions))
    }
}

fn moved(
    before: Option<&SessionRouter>,
    after: &SessionRouter,
    sessions: &[String],
) -> Vec<String> {
    let Some(before) = before else {
        return Vec::new();
    };
    sessions
        .iter()
        .filter(|session| before.node_for(session) != after.node_for(session))
        .cloned()
        .collect()
}

/// Peso de un nodo para una sesión: `hash(sesión, nodo)`.
fn weight(session: &str, node: &str) -> u64 {
    // FNV-1a de 64 bits sobre sesión + separador + nodo. No hace falta un hash criptográfico:
    // lo que se pide es reparto estable, no resistencia a un adversario que elija la sesión.
    let mut hash = 0xcbf2_9ce4_8422_2325_u64;
    for byte in session
        .bytes()
        .chain(std::iter::once(0xff))
        .chain(node.bytes())
    {
        hash ^= u64::from(byte);
        hash = hash.wrapping_mul(0x0000_0100_0000_01b3);
    }
    hash ^ SESSION_SEED
}

#[cfg(test)]
mod tests {
    #![allow(clippy::unwrap_used, clippy::expect_used)]

    use super::*;

    fn router() -> SessionRouter {
        SessionRouter::new(["a".to_owned(), "b".to_owned(), "c".to_owned()]).unwrap()
    }

    fn sessions(count: usize) -> Vec<String> {
        (0..count).map(|index| format!("s-{index}")).collect()
    }

    #[test]
    fn the_same_session_always_lands_on_the_same_node() {
        let router = router();
        for session in sessions(200) {
            let first = router.node_for(&session).unwrap();
            for _ in 0..5 {
                assert_eq!(router.node_for(&session).unwrap(), first);
            }
        }
    }

    #[test]
    fn removing_a_node_only_moves_its_own_sessions() {
        // La propiedad que justifica rendezvous: con módulo, quitar un nodo de tres movería
        // dos tercios de las sesiones. Aquí sólo se mueven las que tenía el nodo retirado.
        let router = router();
        let all = sessions(500);
        let before: Vec<String> = all
            .iter()
            .map(|session| router.node_for(session).unwrap().to_owned())
            .collect();
        let moved = router.remove_node("b", &all).unwrap();
        for session in &moved {
            let index = all
                .iter()
                .position(|candidate| candidate == session)
                .unwrap();
            assert_eq!(before[index], "b", "sólo debían moverse las sesiones de b");
        }
        let expected = before.iter().filter(|node| *node == "b").count();
        assert_eq!(moved.len(), expected);
    }

    #[test]
    fn adding_a_node_only_moves_sessions_it_steals() {
        let router = router();
        let all = sessions(500);
        let moved = router.add_node("d", &all).unwrap();
        let updated = SessionRouter::new([
            "a".to_owned(),
            "b".to_owned(),
            "c".to_owned(),
            "d".to_owned(),
        ])
        .unwrap();
        for session in &moved {
            assert_eq!(updated.node_for(session), Some("d"));
        }
        // Un nodo nuevo no puede llevarse todas las sesiones: eso sería un reparto malo.
        assert!(moved.len() < all.len() / 2, "se movieron {}", moved.len());
    }

    #[test]
    fn the_distribution_is_not_degenerate() {
        let router = router();
        let mut counts = std::collections::BTreeMap::new();
        for session in sessions(600) {
            *counts
                .entry(router.node_for(&session).unwrap().to_owned())
                .or_insert(0_u32) += 1;
        }
        assert_eq!(counts.len(), 3, "todos los nodos deben recibir sesiones");
        for count in counts.values() {
            assert!(*count > 100, "reparto desequilibrado: {counts:?}");
        }
    }

    #[test]
    fn an_empty_router_is_rejected() {
        assert!(matches!(
            SessionRouter::new(Vec::new()),
            Err(RoutingError::NoAliveNodes)
        ));
    }

    #[test]
    fn duplicates_are_rejected() {
        assert!(
            SessionRouter::new(["a".to_owned(), "a".to_owned()]).is_err(),
            "un nodo repetido es un reparto ambiguo"
        );
    }
}
