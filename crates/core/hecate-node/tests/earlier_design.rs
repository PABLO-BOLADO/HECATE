//! The commands of the design of earlier phases say, through the binary, that they are
//! deprecated; the commands of the product say nothing of the kind.

use std::process::Command;

fn said_by(arguments: &[&str]) -> (String, String) {
    let output = Command::new(env!("CARGO_BIN_EXE_hecate-node"))
        .args(arguments)
        .env_remove("HECATE_TOKEN")
        .output()
        .expect("the binary runs");
    (
        String::from_utf8_lossy(&output.stdout).into_owned(),
        String::from_utf8_lossy(&output.stderr).into_owned(),
    )
}

#[test]
fn a_command_of_the_earlier_design_says_on_the_error_stream_that_it_is_deprecated() {
    // `halda` needs nothing: it compares two divisions and prints them.
    for command in ["halda", "plan", "moe"] {
        let (out, err) = said_by(&[command]);
        assert!(
            err.contains(&format!("`{command}`")) && err.contains("deprecated"),
            "`{command}` DOES NOT SAY IT IS DEPRECATED: {err}"
        );
        assert!(
            !out.contains("deprecated"),
            "the line is IN WHAT ANOTHER PROGRAM READS: {out}"
        );
    }
}

#[test]
fn a_command_of_the_product_is_not_called_deprecated_and_the_help_says_which_are() {
    for arguments in [&["token"][..], &["--version"][..]] {
        let (out, err) = said_by(arguments);
        assert!(
            !err.contains("deprecated") && !out.contains("deprecated"),
            "{arguments:?} is CALLED DEPRECATED: {out}{err}"
        );
    }
    let (help, err) = said_by(&["--help"]);
    assert!(!err.contains("deprecated"), "{err}");
    let at = help
        .find("deprecated, to be removed in version 5.0")
        .expect("THE HELP DOES NOT SAY the commands are deprecated");
    let (product, earlier) = help.split_at(at);
    for command in [
        "orchestrate",
        "swarm-live",
        "halda",
        "zoo",
        "probe",
        "bench  ",
    ] {
        assert!(
            earlier.contains(&format!("\n  {command}")),
            "`{command}` is not under the heading"
        );
    }
    for command in ["up  ", "ask  ", "tissue  ", "teach  "] {
        assert!(
            product.contains(&format!("\n  {command}")),
            "`{command}` is not above the heading"
        );
    }
}
