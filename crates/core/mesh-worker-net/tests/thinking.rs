//! The thinking a model writes into its own answer is taken out before the answer is used.

#![allow(clippy::unwrap_used, clippy::expect_used)]

use mesh_worker_net::backend::without_thinking;

#[test]
fn the_thinking_a_model_writes_into_its_answer_is_taken_out() {
    assert_eq!(
        without_thinking("<think>9:40 to 13:05 is 3h25.</think>\n\n205"),
        Some(("205".to_owned(), Some("9:40 to 13:05 is 3h25.".to_owned())))
    );
    assert_eq!(
        without_thinking("It is 42."),
        Some(("It is 42.".to_owned(), None)),
        "a model that does not think aloud is untouched"
    );
    assert_eq!(
        without_thinking("<think></think>42"),
        Some(("42".to_owned(), None))
    );
    assert_eq!(
        without_thinking("  <think>still working it out"),
        None,
        "CUT: thinking that never closed is not an answer"
    );
    assert_eq!(
        without_thinking("The tag <think> is HTML-like."),
        Some(("The tag <think> is HTML-like.".to_owned(), None)),
        "a text that mentions the tag is not thinking"
    );
    let (answer, thinking) = without_thinking("<think>a</think> x <think>b</think> y").unwrap();
    assert_eq!(answer, "y", "the answer is what follows the last thinking");
    assert!(thinking.is_some());
}
