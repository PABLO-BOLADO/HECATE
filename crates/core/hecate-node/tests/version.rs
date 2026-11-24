//! `hecate-node --version`: the first thing asked of a binary carried to another machine.
//!
//! The guide for a second machine said "`hecate-node --version` answers on the board" and the
//! command did not exist; the binary answered `unknown subcommand`. Found by rehearsing the
//! guide. This drives the real binary.

use std::process::Command;

#[test]
fn the_binary_says_its_version_and_what_it_was_built_for() {
    for flag in ["--version", "-V", "version"] {
        let output = Command::new(env!("CARGO_BIN_EXE_hecate-node"))
            .arg(flag)
            .output()
            .expect("the binary runs");
        assert!(output.status.success(), "{flag}: {output:?}");
        let said = String::from_utf8_lossy(&output.stdout);
        let expected = format!(
            "hecate-node {} ({}-{})",
            env!("CARGO_PKG_VERSION"),
            std::env::consts::ARCH,
            std::env::consts::OS
        );
        assert_eq!(said.trim(), expected, "{flag}");
    }
}
