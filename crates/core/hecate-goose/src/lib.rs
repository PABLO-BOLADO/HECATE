//! The parts of HECATE that are written in Goose, behind a door a Rust caller can use.
//!
//! # What is here
//!
//! One kernel: the comparison of the answers of a question (`goose/tissue_kernel.goose`), the
//! rule of `mesh_router::tissue::same_answer` and the grouping of `agreement`, for the text it
//! reads (ASCII and the accented Latin letters the rule folds). Its C is written by the Goose
//! compiler (`scripts/build-goose-kernel.sh`) and kept in the tree, so that building the node
//! needs a C compiler and not Goose.
//!
//! # Why a thread of its own
//!
//! A Goose program is called from the thread that started it: its exported functions are not
//! thread-safe (Goose reference, "Exporting Goose functions to C"). The node answers on many
//! threads, so the kernel lives on one thread of its own and is handed work through a channel.
//! That hand-over costs more than the comparison of two short answers does, which is why the
//! door offered here is the grouping of **all** the answers of a question in one call.
//!
//! # Where it is built
//!
//! On 64-bit Windows, where it was built and tested. Elsewhere the functions answer `None` and
//! the caller uses the rule written in Rust, unless the crate is built with the feature
//! `everywhere`: the C the Goose compiler writes has paths for Linux and for ARM64, and they
//! have not been run by this project.
//!
//! # Unsafe
//!
//! This is the one crate of the workspace that allows `unsafe`: calling C needs it. Every
//! block says why it holds.

use std::sync::atomic::{AtomicU64, Ordering};

/// Calls the kernel answered.
static ANSWERED: AtomicU64 = AtomicU64::new(0);
/// Calls the kernel declined: a text it does not read.
static DECLINED: AtomicU64 = AtomicU64::new(0);

/// Whether the Goose kernel is built into this binary.
#[must_use]
pub const fn built_in() -> bool {
    cfg!(goose_kernel)
}

/// How many groupings the kernel answered and how many it declined (a text it does not read),
/// since the process started.
#[must_use]
pub fn counts() -> (u64, u64) {
    (
        ANSWERED.load(Ordering::Relaxed),
        DECLINED.load(Ordering::Relaxed),
    )
}

/// The variable that turns the kernel off (`off`): the caller then applies its own rule.
pub const SWITCH: &str = "HECATE_GOOSE";

/// Whether the kernel is to be used: it is, unless [`SWITCH`] says `off`.
fn wanted() -> bool {
    static WANTED: std::sync::OnceLock<bool> = std::sync::OnceLock::new();
    *WANTED.get_or_init(|| std::env::var(SWITCH).map_or(true, |value| value != "off"))
}

/// Groups the answers of a question by what they say.
///
/// For each text, the number of its group in order of first appearance, or `None` for a text
/// without words. The whole result is `None` when the kernel is not built in, when a text is
/// not one it reads, or when its thread is gone: the caller then applies the rule itself.
#[must_use]
pub fn agreement(texts: &[&str]) -> Option<Vec<Option<usize>>> {
    if !wanted() {
        return None;
    }
    let groups = kernel::agreement(texts);
    let counter = if groups.is_some() {
        &ANSWERED
    } else {
        &DECLINED
    };
    if built_in() {
        counter.fetch_add(1, Ordering::Relaxed);
    }
    groups
}

/// Whether two answers say the same thing, by the kernel. `None` as [`agreement`].
#[must_use]
pub fn same_answer(a: &str, b: &str) -> Option<bool> {
    kernel::same_answer(a, b)
}

#[cfg(not(goose_kernel))]
mod kernel {
    /// Not built in: the caller applies the rule itself.
    pub fn agreement(_texts: &[&str]) -> Option<Vec<Option<usize>>> {
        None
    }

    /// Not built in: the caller applies the rule itself.
    pub fn same_answer(_a: &str, _b: &str) -> Option<bool> {
        None
    }
}

#[cfg(goose_kernel)]
#[allow(unsafe_code)]
mod kernel {
    use std::os::raw::{c_char, c_int};
    use std::sync::mpsc::{Sender, SyncSender, channel, sync_channel};
    use std::sync::{Mutex, OnceLock};

    /// A view of bytes as the Goose header declares it (`sl_u8`, packed).
    #[repr(C, packed)]
    #[derive(Clone, Copy)]
    struct Bytes {
        data: *const u8,
        len: i64,
    }

    /// A view of 32-bit integers as the Goose header declares it (`sl_i32`, packed).
    #[repr(C, packed)]
    #[derive(Clone, Copy)]
    struct Integers {
        data: *mut i32,
        len: i64,
    }

    unsafe extern "C" {
        fn goose_init(argc: c_int, argv: *mut *mut c_char);
        fn hecate_same_answer(a: Bytes, b: Bytes) -> i32;
        fn hecate_agreement(texts: Bytes, ends: Integers, groups: Integers) -> i32;
    }

    /// What the kernel's thread is asked.
    enum Work {
        /// Group these answers: the texts one after another, and where each ends.
        Agreement(Vec<u8>, Vec<i32>, SyncSender<Option<Vec<i32>>>),
        /// Compare these two answers.
        Same(Vec<u8>, Vec<u8>, SyncSender<i32>),
    }

    /// The way to the kernel's thread, started the first time it is needed.
    fn thread() -> Option<Sender<Work>> {
        static WAY: OnceLock<Option<Mutex<Sender<Work>>>> = OnceLock::new();
        WAY.get_or_init(|| {
            let (way, work) = channel::<Work>();
            std::thread::Builder::new()
                .name("goose-kernel".to_owned())
                .spawn(move || {
                    // SAFETY: `goose_init` is called once, on this thread, before any exported
                    // function, and every exported function is called on this thread only.
                    // It accepts no arguments (`argc` 0, `argv` null is what a host without
                    // arguments passes).
                    unsafe { goose_init(0, std::ptr::null_mut()) };
                    for asked in work {
                        match asked {
                            Work::Agreement(texts, mut ends, reply) => {
                                let mut groups = vec![0_i32; ends.len()];
                                // SAFETY: the three views point at vectors that live until the
                                // call returns and carry their own lengths; the kernel reads
                                // `texts` and `ends` and writes `groups.len()` integers.
                                let count = unsafe {
                                    hecate_agreement(
                                        Bytes {
                                            data: texts.as_ptr(),
                                            len: i64::try_from(texts.len()).unwrap_or(0),
                                        },
                                        Integers {
                                            data: ends.as_mut_ptr(),
                                            len: i64::try_from(ends.len()).unwrap_or(0),
                                        },
                                        Integers {
                                            data: groups.as_mut_ptr(),
                                            len: i64::try_from(groups.len()).unwrap_or(0),
                                        },
                                    )
                                };
                                let _ = reply.send((count >= 0).then_some(groups));
                            }
                            Work::Same(a, b, reply) => {
                                // SAFETY: both views point at vectors that live until the call
                                // returns; the kernel only reads them.
                                let verdict = unsafe {
                                    hecate_same_answer(
                                        Bytes {
                                            data: a.as_ptr(),
                                            len: i64::try_from(a.len()).unwrap_or(0),
                                        },
                                        Bytes {
                                            data: b.as_ptr(),
                                            len: i64::try_from(b.len()).unwrap_or(0),
                                        },
                                    )
                                };
                                let _ = reply.send(verdict);
                            }
                        }
                    }
                })
                .ok()
                .map(|_| Mutex::new(way))
        })
        .as_ref()
        .and_then(|way| way.lock().ok().map(|way| way.clone()))
    }

    /// The grouping, asked of the kernel's thread.
    pub fn agreement(texts: &[&str]) -> Option<Vec<Option<usize>>> {
        let mut joined = Vec::with_capacity(texts.iter().map(|text| text.len()).sum());
        let mut ends = Vec::with_capacity(texts.len());
        for text in texts {
            joined.extend_from_slice(text.as_bytes());
            ends.push(i32::try_from(joined.len()).ok()?);
        }
        let (reply, answer) = sync_channel(1);
        thread()?.send(Work::Agreement(joined, ends, reply)).ok()?;
        let groups = answer.recv().ok()??;
        Some(
            groups
                .into_iter()
                .map(|group| usize::try_from(group).ok())
                .collect(),
        )
    }

    /// The comparison, asked of the kernel's thread.
    pub fn same_answer(a: &str, b: &str) -> Option<bool> {
        let (reply, answer) = sync_channel(1);
        thread()?
            .send(Work::Same(
                a.as_bytes().to_vec(),
                b.as_bytes().to_vec(),
                reply,
            ))
            .ok()?;
        match answer.recv().ok()? {
            1 => Some(true),
            0 => Some(false),
            _ => None,
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn where_the_kernel_is_built_it_groups_answers_and_declines_what_it_does_not_read() {
        if !built_in() {
            assert_eq!(agreement(&["4", "5"]), None);
            return;
        }
        assert_eq!(
            agreement(&["2 + 2 = 4", "It is 4.", "", "5", "El resultado es 4,0"]),
            Some(vec![Some(0), Some(0), None, Some(1), Some(0)])
        );
        assert_eq!(
            same_answer("Sócrates es mortal", "socrates es mortal."),
            Some(true)
        );
        assert_eq!(
            same_answer("Paris", "The capital of France is Paris"),
            Some(true)
        );
        assert_eq!(same_answer("4", "5"), Some(false));
        // A text in another script is not one the kernel reads: the caller decides.
        assert_eq!(same_answer("日本", "x"), None);
        assert_eq!(agreement(&["日本", "x"]), None);
        let (answered, declined) = counts();
        assert!(answered >= 1 && declined >= 1, "{answered} {declined}");
    }
}
