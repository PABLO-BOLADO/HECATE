//! A cell that leaves the tissue while it runs, and a cell that falls silent.
//!
//! # Why it exists
//!
//! A tissue was changed by stopping it and starting another with a different list of cells.
//! A cell that was stopped stayed in the registry of every other cell for as long as they
//! ran: it was found down after three questions had failed against it, was still listed in
//! the catalogue, and was tried again as the last of the reserve. Nothing told the others
//! that it had gone, and nothing ever took it out.
//!
//! Two ways out are written here, and both leave what was checked of the cell where it is: a
//! cell that comes back under the same name with the same model is the cell it was.
//!
//! * **It says so.** A cell told to stop announces that it is leaving
//!   ([`mesh_discovery::GossipPayload::leaving`]) to every cell it knows before it goes. Who
//!   hears it stops asking it at once and passes the word on.
//! * **It says nothing.** A cell not heard of for the registry's time to live is asked for
//!   its health. One that answers is alive and only quiet; one that does not, on two looks
//!   in a row, is taken out.
//!
//! A cell whose address the operator gave (a seed) is taken out like any other, and its
//! address is kept: it is asked for its health again on every look, and is back the first
//! time it answers.
//!
//! # One process, one farewell
//!
//! Every process says when it was born ([`mesh_discovery::GossipPayload::born`]). A farewell
//! is the farewell of that process: an announcement of the same process that arrives after it
//! was sent before it and is not taken; an announcement of a process born at another time is
//! the cell started again, and is taken at once; and a farewell of a process that is not the
//! one this node knows —an old one, said again by somebody— takes nobody out. A node that
//! predates this says no birth: for it, an announcement within fifteen seconds of its
//! farewell is held to be from before.
//!
//! Three outside reviews of the first form of this file, each apart, asked for the changes
//! of membership to be made under one lock, for a cell not to be taken out on one failed
//! look, and for a farewell to belong to a process. They are as asked.

use std::collections::BTreeMap;
use std::time::{Duration, Instant};

use mesh_discovery::{DiscoveredNode, GossipPayload};

use super::{Endpoint, HEALTH_PATH, INGRESS_PORT_KEY, IngressState, esquema_de_par, get, info};

/// The route a cell is told to leave by: it says farewell to the others and stops.
pub const LEAVE_PATH: &str = "/v1/leave";

/// For how long after the farewell of a node that says no birth an announcement of it is
/// held to be one it sent before.
pub(super) const JUST_LEFT_FOR: Duration = Duration::from_secs(15);

/// How long a cell that left, and that no operator gave an address for, stays listed as gone.
const FORGOTTEN_AFTER: Duration = Duration::from_secs(3600);

/// How long a silent cell is given to answer its health.
const HEALTH_WITHIN: Duration = Duration::from_secs(3);

/// On how many looks in a row a silent cell must fail to answer before it is taken out.
const LOOKS_BEFORE_GONE: u8 = 2;

/// A cell that was taken out of the registry.
#[derive(Debug, Clone)]
pub(super) struct Left {
    /// When it was taken out.
    since: Instant,
    /// Whether it said it was leaving, or was found silent.
    said_so: bool,
    /// When the process that said farewell was born; `0` when it did not say.
    born: u64,
    /// Where the operator said it is, when it was a seed.
    seed: Option<DiscoveredNode>,
}

/// Who is in the tissue and who has gone, as this node knows it. Every change of it is made
/// with this in hand, the registry included.
#[derive(Debug, Default)]
pub(super) struct Membership {
    /// The cells that left or fell silent and have not come back.
    left: BTreeMap<String, Left>,
    /// When the process of each peer was born, by what it says.
    born: BTreeMap<String, u64>,
    /// On how many looks in a row a silent cell has not answered its health.
    missed: BTreeMap<String, u8>,
}

impl Membership {
    /// Whether an announcement of `node`, of the process born at `born`, is one sent before
    /// that process said farewell.
    fn predates_its_farewell(&self, node: &str, born: u64) -> bool {
        self.left.get(node).is_some_and(|left| {
            left.said_so
                && if born != 0 && left.born != 0 {
                    born == left.born
                } else {
                    left.since.elapsed() < JUST_LEFT_FOR
                }
        })
    }
}

/// The entry of a seed as the operator gave it, from whatever was heard of the node since.
fn seed_of(node: &DiscoveredNode) -> Option<DiscoveredNode> {
    let seed = node.seeded.as_ref()?;
    let mut entry = DiscoveredNode::new(
        node.node_id.clone(),
        seed.host.clone(),
        seed.port,
        seed.capacities.clone(),
    )
    .with_local_models(node.local_models.clone())
    .with_requires_auth(node.requires_auth);
    "seed".clone_into(&mut entry.source);
    Some(entry)
}

/// `scheme://host:port` of the door of a node, when it announced one.
fn door_of(node: &DiscoveredNode) -> Option<String> {
    let port = node.capacities.get(INGRESS_PORT_KEY).copied()?;
    if !(1.0..=f64::from(u16::MAX)).contains(&port) {
        return None;
    }
    #[allow(clippy::cast_possible_truncation, clippy::cast_sign_loss)]
    let port = port as u16;
    Some(format!(
        "{}://{}:{port}",
        esquema_de_par(&node.capacities),
        node.host
    ))
}

/// Whether the cell `node` answers at the door `base`, asked twice before it is given up.
///
/// Any answer is a sign of life —a door that refuses the caller is a door that is open—
/// unless the answer names another cell: the address is then somebody else's.
async fn answers_its_health(base: &str, node: &str) -> bool {
    let Ok(endpoint) = Endpoint::parse(&format!("{base}{HEALTH_PATH}")) else {
        return false;
    };
    for attempt in 0..2 {
        if attempt > 0 {
            tokio::time::sleep(Duration::from_millis(500)).await;
        }
        if let Ok(reply) = get(&endpoint, HEALTH_WITHIN).await {
            let named = serde_json::from_str::<serde_json::Value>(&reply.body)
                .ok()
                .and_then(|health| health.get("node")?.as_str().map(str::to_owned));
            return named.is_none_or(|named| named == node);
        }
    }
    false
}

impl IngressState {
    pub(super) fn membership(&self) -> std::sync::MutexGuard<'_, Membership> {
        self.left
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
    }

    /// Takes a cell out with the membership in hand. `farewell` is when the process that
    /// said farewell was born, for a cell that said so; `None` for one found silent.
    /// Returns whether the cell was known and is now out.
    pub(super) fn forget_in(
        &self,
        membership: &mut Membership,
        node: &str,
        farewell: Option<u64>,
    ) -> bool {
        if let Some(born) = farewell
            && born != 0
            && membership
                .born
                .get(node)
                .is_some_and(|known| *known != 0 && *known != born)
        {
            // The farewell of a process that is not the one this node knows: the cell was
            // started again since, and what an earlier process said does not take it out.
            return false;
        }
        let known = self.registry.get(node).ok().flatten();
        let was_known = known.is_some();
        let _ = self.registry.remove(node);
        self.peer_modalities
            .write()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .remove(node);
        self.peer_roles
            .write()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .remove(node);
        self.peer_beyond
            .write()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .remove(node);
        self.peer_skills
            .write()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .remove(node);
        // Gone, it has not said it answers whether a question is one its cell was taught:
        // the node that comes back under its name may be of a version that does not.
        self.peer_says_whole
            .write()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .remove(node);
        membership.missed.remove(node);
        // Gone, it is not a cell that joined late any more; back, it is one again.
        self.joined_late
            .write()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .remove(node);
        // A seed that left twice is still the seed the operator gave the first time.
        let before = membership.left.get(node);
        let listed = before.is_some();
        let seed = known
            .as_ref()
            .and_then(seed_of)
            .or_else(|| before.and_then(|before| before.seed.clone()));
        // Only a cell this node knew, or already counts as gone, is written down: a farewell
        // in a name nobody here has heard leaves nothing behind.
        if was_known || listed {
            membership.left.insert(
                node.to_owned(),
                Left {
                    since: Instant::now(),
                    said_so: farewell.is_some(),
                    born: farewell.unwrap_or(0),
                    seed,
                },
            );
        }
        was_known
    }

    /// Takes a cell out of everything this node asks: the registry, and what the cell had
    /// declared of itself. What was checked of it stays. Returns whether it was known.
    pub fn forget_cell(&self, node: &str, said_so: bool) -> bool {
        let mut membership = self.membership();
        self.forget_in(&mut membership, node, said_so.then_some(0))
    }

    /// What is done with an announcement before it is written down, with the membership in
    /// hand.
    ///
    /// # Errors
    /// The reason, when the announcement is from before the farewell of its process.
    /// Otherwise the cell is no longer counted as gone and, if the operator had said where it
    /// is, that address goes back first, so that what is heard of the node does not move it.
    pub(super) fn admit_in(
        &self,
        membership: &mut Membership,
        payload: &GossipPayload,
    ) -> Result<(), &'static str> {
        let node = payload.node_id.as_str();
        if membership.predates_its_farewell(node, payload.born) {
            return Err("the node said it was leaving: this announcement is from before");
        }
        self.back_in(membership, node);
        if payload.born != 0 {
            membership.born.insert(node.to_owned(), payload.born);
        }
        Ok(())
    }

    /// A cell that had left is back: it is no longer counted as gone and its seed, if it was
    /// one, is in the registry again. Returns whether it had left.
    fn back_in(&self, membership: &mut Membership, node: &str) -> bool {
        membership.missed.remove(node);
        let Some(left) = membership.left.remove(node) else {
            return false;
        };
        if let Some(seed) = left.seed {
            let _ = self.registry.upsert(seed);
        }
        true
    }

    /// The cells that left or fell silent and have not come back, in order.
    #[must_use]
    pub fn left(&self) -> Vec<String> {
        self.membership().left.keys().cloned().collect()
    }

    /// Asks the cells not heard of for the registry's time to live whether they live, takes
    /// out the ones that have not answered on two looks in a row, and brings back the seeds
    /// that had gone and answer again. Returns the names taken out and the names brought back.
    pub async fn look_for_the_silent(&self) -> (Vec<String>, Vec<String>) {
        let silent: Vec<(String, String)> = self
            .registry
            .silent()
            .unwrap_or_default()
            .into_iter()
            .filter(|node| node.node_id != self.node_id)
            // A node with no door is not a cell of the tissue: it is not this look's to judge.
            .filter_map(|node| {
                let door = door_of(&node)?;
                Some((node.node_id, door))
            })
            .collect();
        let asked = super::futures_join_all(
            silent
                .into_iter()
                .map(|(node, door)| async move { (answers_its_health(&door, &node).await, node) }),
        )
        .await;
        let mut gone = Vec::new();
        {
            // Asking takes seconds, and a cell may have been heard of meanwhile: only the
            // ones that are still silent after it count as having missed a look.
            let mut membership = self.membership();
            let still_silent: Vec<String> = self
                .registry
                .silent()
                .unwrap_or_default()
                .into_iter()
                .map(|node| node.node_id)
                .collect();
            for (alive, node) in asked {
                if alive {
                    membership.missed.remove(&node);
                    let _ = self.registry.heard(&node);
                } else if still_silent.contains(&node) {
                    let missed = membership.missed.entry(node.clone()).or_insert(0);
                    *missed = missed.saturating_add(1);
                    if *missed >= LOOKS_BEFORE_GONE && self.forget_in(&mut membership, &node, None)
                    {
                        info!(
                            node = %self.node_id, cell = %node,
                            "a cell not heard of does not answer its health: it is no longer asked"
                        );
                        gone.push(node);
                    }
                }
            }
            // A cell nobody gave an address for, gone for an hour, is not coming back by
            // being asked: it is no longer listed. Heard again, it is a cell as any that
            // announces itself.
            membership
                .left
                .retain(|_, left| left.seed.is_some() || left.since.elapsed() < FORGOTTEN_AFTER);
        }

        let waiting: Vec<(String, String)> = self
            .membership()
            .left
            .iter()
            .filter(|(_, left)| !left.said_so || left.since.elapsed() >= JUST_LEFT_FOR)
            .filter_map(|(node, left)| Some((node.clone(), door_of(left.seed.as_ref()?)?)))
            .collect();
        let asked = super::futures_join_all(waiting.into_iter().map(|(node, door)| async move {
            (answers_its_health(&door, &node).await, node, door)
        }))
        .await;
        let mut back = Vec::new();
        for (alive, node, door) in asked {
            if !alive {
                continue;
            }
            let was_gone = {
                let mut membership = self.membership();
                self.back_in(&mut membership, &node)
            };
            if !was_gone {
                continue;
            }
            // The cell is asked who it is, as a seed is when the node starts: its name, its
            // model, its role and what it reads may not be what they were.
            match self.meet(&node, &door).await {
                Ok(cell) => {
                    let _ = self.tissue_ledger.another_chance(&cell.node);
                    info!(
                        node = %self.node_id, cell = %cell.node, model = %cell.model,
                        "a cell that had gone answers again: it is asked again"
                    );
                    back.push(cell.node);
                }
                Err(_) => {
                    let _ = self.forget_cell(&node, false);
                }
            }
        }
        gone.sort();
        back.sort();
        (gone, back)
    }

    /// Whether this cell has a request in hand: one of the tissue's, or one a peer may cancel.
    #[must_use]
    pub fn has_work_in_hand(&self) -> bool {
        self.tissue_ledger
            .in_hand
            .load(std::sync::atomic::Ordering::Relaxed)
            > 0
            || self.in_flight_len() > 0
    }

    /// This cell was told to leave: it answers that it does, and then stops as it does when
    /// the process is asked to. The farewell to the other cells is said on the way out.
    pub(super) fn told_to_leave(&self) -> (u16, serde_json::Value) {
        info!(node = %self.node_id, "told to leave the tissue: it says so to the others and stops");
        tokio::spawn(async {
            // The answer to whoever asked is written first.
            tokio::time::sleep(Duration::from_millis(250)).await;
            crate::up::tell_to_stop();
        });
        (
            200,
            serde_json::json!({ "node": self.node_id, "leaving": true }),
        )
    }
}
