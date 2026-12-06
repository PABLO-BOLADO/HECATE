//! The tissue answers as a tissue: roles decide who is asked, and disagreement is composed.
//!
//! # What is measured
//!
//! A real `hecate-node serve --tissue …` with fake peers that record everything they receive.
//! Each test counts **requests that reached a cell**, not fields of a reply: a role that is
//! declared and changes nothing sends the same requests as no role at all.
//!
//! * three generalists that disagree → all three propose, one composes, four generations;
//! * specialists → the one in the niche proposes and composes, the one outside receives nothing;
//! * a reserve cell → receives nothing while the active cells settle the answer, is called when
//!   they cannot, and replaces a cell that fails;
//! * cells that agree → no composition is paid for;
//! * a request that names a model → one cell, no tissue;
//! * `/health` publishes the mode, the roles and what the path has done.

#![allow(clippy::unwrap_used, clippy::expect_used)]

mod bis_comun;

use std::time::Duration;

use bis_comun::{ServidorFalso, arrancar, completar, salud, servidor_falso_que_contesta};

const PLAZO: Duration = Duration::from_secs(60);

/// The requests a fake cell received, split in proposals and synthesis tasks.
fn recibidas(celula: &ServidorFalso) -> (Vec<serde_json::Value>, Vec<serde_json::Value>) {
    celula
        .cuerpos("/v1/completions")
        .into_iter()
        .partition(|cuerpo| {
            !cuerpo["prompt"]
                .as_str()
                .is_some_and(|prompt| prompt.contains("Candidate A"))
        })
}

fn nodos(lista: &serde_json::Value) -> Vec<&str> {
    lista
        .as_array()
        .map(|entradas| {
            entradas
                .iter()
                .filter_map(|entrada| entrada["node"].as_str())
                .collect()
        })
        .unwrap_or_default()
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn three_cells_that_disagree_all_propose_and_one_composes() {
    let b = servidor_falso_que_contesta("cell-b", false, "It is blue.".to_owned()).await;
    let c = servidor_falso_que_contesta("cell-c", false, "It is green.".to_owned()).await;
    let nodo = arrancar(
        "cell-a",
        "model-a",
        &[
            "--tissue-activate",
            "all",
            "--tissue",
            "synthesize",
            "--ingress-seed",
            &format!("cell-b=http://{},model-b", b.direccion),
            "--ingress-seed",
            &format!("cell-c=http://{},model-c", c.direccion),
        ],
        &[],
    )
    .await;

    let pregunta = "What colour is the sky at noon?";
    let (estado, valor) = completar(
        nodo.ingress,
        &serde_json::json!({ "prompt": pregunta }),
        PLAZO,
    )
    .await
    .expect("the tissue answers");
    assert_eq!(estado, 200, "{valor}");
    let tejido = &valor["tissue"];
    assert_eq!(
        tejido["composition"],
        serde_json::json!("synthesized"),
        "{valor}"
    );
    assert_eq!(tejido["distinct_answers"], serde_json::json!(3), "{valor}");
    assert_eq!(
        tejido["generations"],
        serde_json::json!(4),
        "three proposals and one synthesis"
    );
    let mut propusieron = nodos(&tejido["proposers"]);
    propusieron.sort_unstable();
    assert_eq!(propusieron, vec!["cell-a", "cell-b", "cell-c"]);
    assert_eq!(
        tejido["synthesizer"]["node"],
        serde_json::json!("cell-a"),
        "three unmeasured generalists: the local cell composes, it costs no network: {valor}"
    );
    assert!(
        valor["text"]
            .as_str()
            .is_some_and(|texto| !texto.is_empty()),
        "{valor}"
    );

    // What reached the other cells: exactly one proposal each, addressed to their own model and
    // with a hop consumed, so that neither starts a tissue of its own.
    for (celula, modelo) in [(&b, "model-b"), (&c, "model-c")] {
        let (propuestas, sintesis) = recibidas(celula);
        assert_eq!(propuestas.len(), 1, "one proposal per cell");
        assert_eq!(sintesis.len(), 0, "the synthesis went to the local cell");
        assert_eq!(propuestas[0]["prompt"], serde_json::json!(pregunta));
        assert_eq!(propuestas[0]["model_id"], serde_json::json!(modelo));
        assert_eq!(propuestas[0]["hops"], serde_json::json!(1));
    }

    let (_, informe) = salud(nodo.ingress, PLAZO).await.expect("/health");
    let composicion = &informe["tissue"]["composition"];
    assert_eq!(
        composicion["mode"],
        serde_json::json!("synthesize"),
        "{informe}"
    );
    assert_eq!(composicion["role"], serde_json::json!("multipotential"));
    assert_eq!(composicion["ledger"]["requests"], serde_json::json!(1));
    assert_eq!(composicion["ledger"]["synthesized"], serde_json::json!(1));
    assert_eq!(composicion["ledger"]["generations"], serde_json::json!(4));
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_specialist_answers_and_composes_in_its_niche_and_the_other_receives_nothing() {
    let coder = servidor_falso_que_contesta("coder", false, "def f(): return 1".to_owned()).await;
    let poet = servidor_falso_que_contesta("poet", false, "Roses are red.".to_owned()).await;
    let nodo = arrancar(
        "cell-a",
        "model-a",
        &[
            "--tissue-activate",
            "all",
            "--tissue",
            "synthesize",
            "--ingress-seed",
            &format!(
                "coder=http://{},model-code,role:specialist:code",
                coder.direccion
            ),
            "--ingress-seed",
            &format!(
                "poet=http://{},model-poem,role:specialist:creative",
                poet.direccion
            ),
        ],
        &[],
    )
    .await;

    let (estado, valor) = completar(
        nodo.ingress,
        &serde_json::json!({ "prompt": "Write a python function that returns one." }),
        PLAZO,
    )
    .await
    .expect("the tissue answers");
    assert_eq!(estado, 200, "{valor}");
    let tejido = &valor["tissue"];
    assert_eq!(tejido["niche"], serde_json::json!("code"), "{valor}");
    assert_eq!(
        nodos(&tejido["proposers"]),
        vec!["coder", "cell-a"],
        "the specialist of the niche goes first, then the generalist: {valor}"
    );
    assert_eq!(nodos(&tejido["excluded"]), vec!["poet"], "{valor}");
    assert_eq!(
        tejido["excluded"][0]["reason"],
        serde_json::json!("outside_niche")
    );
    assert_eq!(
        tejido["synthesizer"]["node"],
        serde_json::json!("coder"),
        "{valor}"
    );
    assert_eq!(
        tejido["synthesizer"]["role"],
        serde_json::json!("specialist:code")
    );

    let (propuestas, sintesis) = recibidas(&coder);
    assert_eq!(propuestas.len(), 1, "the coder proposed");
    assert_eq!(sintesis.len(), 1, "and the coder composed");
    let tarea = sintesis[0]["prompt"].as_str().expect("the synthesis task");
    assert!(
        tarea.contains("def f(): return 1"),
        "its own proposal is a candidate: {tarea}"
    );
    assert!(
        tarea.contains("Candidate B"),
        "and so is the generalist's: {tarea}"
    );
    assert!(
        !tarea.contains("model-"),
        "no candidate is attributed: {tarea}"
    );
    assert_eq!(sintesis[0]["es_revision"], serde_json::json!(true));
    assert_eq!(sintesis[0]["hops"], serde_json::json!(1));
    assert_eq!(
        poet.cuerpos("/v1/completions").len(),
        0,
        "ROLE WITHOUT EFFECT if this is not zero: a specialist outside its niche was asked"
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn the_reserve_waits_while_the_active_cells_settle_it_and_is_called_when_they_cannot() {
    // The local cell is a specialist of another niche, so for these questions it stays out and
    // every request a cell receives can be counted on a fake.
    let llama = servidor_falso_que_contesta("b", false, "It is 42.".to_owned()).await;
    let qwen_agrees = servidor_falso_que_contesta("c", false, "42".to_owned()).await;
    let spare = servidor_falso_que_contesta("spare", false, "42".to_owned()).await;
    let reserva = format!(
        "spare=http://{},granite-3.0-3b,role:reserve",
        spare.direccion
    );

    // 1 · the two active cells agree: the reserve receives nothing.
    let nodo = arrancar(
        "cell-a",
        "model-a",
        &[
            "--tissue-classify",
            "words",
            "--tissue",
            "synthesize",
            "--role",
            "specialist:creative",
            "--ingress-seed",
            &format!("b=http://{},llama-3.2-3b", llama.direccion),
            "--ingress-seed",
            &format!("c=http://{},qwen2.5-3b", qwen_agrees.direccion),
            "--ingress-seed",
            &reserva,
        ],
        &[],
    )
    .await;
    let (estado, valor) = completar(
        nodo.ingress,
        &serde_json::json!({ "prompt": "How many?" }),
        PLAZO,
    )
    .await
    .expect("the tissue answers");
    assert_eq!(estado, 200, "{valor}");
    assert_eq!(
        valor["tissue"]["composition"],
        serde_json::json!("unanimous"),
        "{valor}"
    );
    assert_eq!(
        valor["tissue"]["reserve_held"],
        serde_json::json!(1),
        "{valor}"
    );
    assert_eq!(
        valor["tissue"]["voices"],
        serde_json::json!([2]),
        "two families, one answer"
    );
    assert_eq!(
        spare.cuerpos("/v1/completions").len(),
        0,
        "RESERVE WITHOUT EFFECT if this is not zero: it was asked when nobody needed it"
    );
    drop(nodo);

    // 2 · the two active cells disagree: the reserve is the voice that settles it.
    let qwen_differs = servidor_falso_que_contesta("c", false, "41".to_owned()).await;
    let nodo = arrancar(
        "cell-a",
        "model-a",
        &[
            "--tissue-classify",
            "words",
            "--tissue",
            "synthesize",
            "--role",
            "specialist:creative",
            "--ingress-seed",
            &format!("b=http://{},llama-3.2-3b", llama.direccion),
            "--ingress-seed",
            &format!("c=http://{},qwen2.5-3b", qwen_differs.direccion),
            "--ingress-seed",
            &reserva,
        ],
        &[],
    )
    .await;
    let (estado, valor) = completar(
        nodo.ingress,
        &serde_json::json!({ "prompt": "How many?" }),
        PLAZO,
    )
    .await
    .expect("the tissue answers");
    assert_eq!(estado, 200, "{valor}");
    assert_eq!(
        spare.cuerpos("/v1/completions").len(),
        1,
        "the reserve was called up"
    );
    assert_eq!(
        valor["tissue"]["composition"],
        serde_json::json!("majority"),
        "two families behind 42 once the reserve has spoken: {valor}"
    );
    assert_eq!(
        valor["tissue"]["voices"],
        serde_json::json!([2, 1]),
        "{valor}"
    );
    assert_eq!(
        valor["tissue"]["generations"],
        serde_json::json!(3),
        "no synthesis was paid"
    );
    assert!(
        valor["text"]
            .as_str()
            .is_some_and(|texto| texto.contains("42")),
        "{valor}"
    );
    let de_la_reserva: Vec<&str> = valor["tissue"]["proposers"]
        .as_array()
        .expect("a list")
        .iter()
        .filter(|entrada| entrada["from_reserve"] == serde_json::json!(true))
        .filter_map(|entrada| entrada["node"].as_str())
        .collect();
    assert_eq!(de_la_reserva, vec!["spare"], "{valor}");
    let (_, informe) = salud(nodo.ingress, PLAZO).await.expect("/health");
    let libro = &informe["tissue"]["composition"]["ledger"];
    assert_eq!(
        libro["reserve_on_disagreement"],
        serde_json::json!(1),
        "{informe}"
    );
    assert_eq!(libro["majority"], serde_json::json!(1), "{informe}");
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn the_reserve_replaces_a_cell_that_fails() {
    let spare = servidor_falso_que_contesta("spare", false, "Forty-two.".to_owned()).await;
    let herido = arrancar(
        "cell-a",
        "model-a",
        &[
            "--tissue-activate",
            "all",
            "--tissue",
            "choose",
            "--ingress-seed",
            "gone=http://127.0.0.1:1,model-gone",
            "--ingress-seed",
            &format!("spare=http://{},model-s,role:reserve", spare.direccion),
        ],
        &[],
    )
    .await;
    let (estado, valor) = completar(
        herido.ingress,
        &serde_json::json!({ "prompt": "Answer?" }),
        PLAZO,
    )
    .await
    .expect("the tissue answers");
    assert_eq!(estado, 200, "{valor}");
    assert_eq!(
        spare.cuerpos("/v1/completions").len(),
        1,
        "the reserve was called up, once"
    );
    let propusieron = valor["tissue"]["proposers"].as_array().expect("a list");
    let de_la_reserva: Vec<&str> = propusieron
        .iter()
        .filter(|entrada| entrada["from_reserve"] == serde_json::json!(true))
        .filter_map(|entrada| entrada["node"].as_str())
        .collect();
    assert_eq!(de_la_reserva, vec!["spare"], "{valor}");
    let caida = propusieron
        .iter()
        .find(|entrada| entrada["node"] == serde_json::json!("gone"))
        .expect("the failed cell is reported, not hidden");
    assert_eq!(caida["answered"], serde_json::json!(false), "{valor}");
    let (_, informe) = salud(herido.ingress, PLAZO).await.expect("/health");
    let libro = &informe["tissue"]["composition"]["ledger"];
    assert_eq!(
        libro["proposer_failures"],
        serde_json::json!(1),
        "{informe}"
    );
    assert_eq!(libro["reserve_called"], serde_json::json!(1), "{informe}");
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn cells_that_agree_pay_no_composition_and_a_named_model_is_not_widened() {
    let b = servidor_falso_que_contesta("cell-b", false, "Paris.".to_owned()).await;
    let c = servidor_falso_que_contesta("cell-c", false, "paris".to_owned()).await;
    // The local cell is the reserve, so the two that propose are the two that agree.
    let nodo = arrancar(
        "cell-a",
        "model-a",
        &[
            "--tissue-activate",
            "all",
            "--tissue",
            "synthesize",
            "--role",
            "reserve",
            "--ingress-seed",
            &format!("cell-b=http://{},model-b", b.direccion),
            "--ingress-seed",
            &format!("cell-c=http://{},model-c", c.direccion),
        ],
        &[],
    )
    .await;

    let (estado, valor) = completar(
        nodo.ingress,
        &serde_json::json!({ "prompt": "Capital of France?" }),
        PLAZO,
    )
    .await
    .expect("the tissue answers");
    assert_eq!(estado, 200, "{valor}");
    assert_eq!(
        valor["tissue"]["composition"],
        serde_json::json!("unanimous"),
        "{valor}"
    );
    assert_eq!(
        valor["tissue"]["generations"],
        serde_json::json!(2),
        "no synthesis was paid"
    );
    assert_eq!(valor["tissue"]["reserve_held"], serde_json::json!(1));
    assert!(valor["tissue"]["synthesizer"].is_null(), "{valor}");

    // A request that names a model asks for that model: one cell, no tissue.
    let antes = c.cuerpos("/v1/completions").len();
    let (estado, valor) = completar(
        nodo.ingress,
        &serde_json::json!({ "prompt": "Capital of France?", "model_id": "model-b" }),
        PLAZO,
    )
    .await
    .expect("the node answers");
    assert_eq!(estado, 200, "{valor}");
    assert!(valor.get("tissue").is_none(), "{valor}");
    assert_eq!(
        c.cuerpos("/v1/completions").len(),
        antes,
        "the other cell was not asked: not for a proposal, and not for a review nobody reads"
    );

    let (_, informe) = salud(nodo.ingress, PLAZO).await.expect("/health");
    let composicion = &informe["tissue"]["composition"];
    assert_eq!(
        composicion["role"],
        serde_json::json!("reserve"),
        "{informe}"
    );
    assert_eq!(composicion["ledger"]["unanimous"], serde_json::json!(1));
    assert_eq!(composicion["ledger"]["requests"], serde_json::json!(1));
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn a_bad_role_or_mode_stops_the_node_at_start() {
    for extra in [
        &["--role", "router"][..],
        &["--tissue", "vote"][..],
        &["--tissue-width", "1"][..],
        &["--ingress-seed", "x=http://127.0.0.1:9,m,role:boss"][..],
    ] {
        let mut banderas = vec!["--mock-backend"];
        banderas.extend_from_slice(extra);
        let motivo = bis_comun::intentar_arrancar("cell-a", "model-a", &banderas, &[])
            .await
            .err()
            .unwrap_or_else(|| panic!("{extra:?} has to be refused"));
        assert!(motivo.contains("exited"), "{extra:?}: {motivo}");
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn two_voices_that_agree_settle_it_and_two_cells_seen_to_err_alike_do_not() {
    // The local cell (`model-a`) always says something else. What changes between the two
    // tissues is only **what has been seen** of the two agreeing cells: no name is read.
    let ask = |seeds: Vec<String>, taught: usize| async move {
        let mut banderas = vec!["--tissue".to_owned(), "synthesize".to_owned()];
        for seed in seeds {
            banderas.push("--ingress-seed".to_owned());
            banderas.push(seed);
        }
        let referencias: Vec<&str> = banderas.iter().map(String::as_str).collect();
        let nodo = arrancar("cell-a", "model-a", &referencias, &[]).await;
        // What the caller knows to be right is seven: the two cells are wrong, alike.
        for _ in 0..taught {
            let (estado, valor) = completar(
                nodo.ingress,
                &serde_json::json!({ "prompt": "How many?", "referencia": "7" }),
                PLAZO,
            )
            .await
            .expect("the tissue answers");
            assert_eq!(estado, 200, "{valor}");
        }
        let (estado, valor) = completar(
            nodo.ingress,
            &serde_json::json!({ "prompt": "How many?" }),
            PLAZO,
        )
        .await
        .expect("the tissue answers");
        assert_eq!(estado, 200, "{valor}");
        valor
    };

    // Two cells nothing is known of behind "42": two voices. Settled, and no synthesis is
    // paid for. Their names start alike, which once made them one voice: it is not read.
    let llama = servidor_falso_que_contesta("b", false, "It is 42.".to_owned()).await;
    let granite = servidor_falso_que_contesta("c", false, "42".to_owned()).await;
    let valor = ask(
        vec![
            format!("b=http://{},qwen2.5-3b", llama.direccion),
            format!("c=http://{},qwen2.5-coder-1.5b", granite.direccion),
        ],
        0,
    )
    .await;
    assert_eq!(
        valor["tissue"]["composition"],
        serde_json::json!("majority"),
        "{valor}"
    );
    assert_eq!(
        valor["tissue"]["generations"],
        serde_json::json!(3),
        "three proposals, no more"
    );
    assert!(valor["tissue"]["synthesizer"].is_null(), "{valor}");
    assert!(
        valor["text"]
            .as_str()
            .is_some_and(|texto| texto.contains("42")),
        "the answer is the one two voices gave: {valor}"
    );

    // The same two answers from two cells seen to write the same wrong answer eight times,
    // whose names have nothing in common: one voice said twice. Not settled.
    let qwen = servidor_falso_que_contesta("b", false, "It is 42.".to_owned()).await;
    let coder = servidor_falso_que_contesta("c", false, "42".to_owned()).await;
    let valor = ask(
        vec![
            format!("b=http://{},llama-3.2-3b", qwen.direccion),
            format!("c=http://{},granite-3.0-3b", coder.direccion),
        ],
        8,
    )
    .await;
    assert_eq!(
        valor["tissue"]["composition"],
        serde_json::json!("synthesized"),
        "ONE VOICE COUNTED TWICE if this is `majority`: {valor}"
    );
    assert_eq!(valor["tissue"]["generations"], serde_json::json!(4));
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn checked_answers_teach_the_tissue_which_cell_to_defer_to() {
    // Two cells of two families that never agree. The local cell is a specialist of another
    // niche and stays out, so the answer is always one of theirs.
    let twelve = servidor_falso_que_contesta("b", false, "12".to_owned()).await;
    let fifteen = servidor_falso_que_contesta("c", false, "15".to_owned()).await;
    let nodo = arrancar(
        "cell-a",
        "model-a",
        &[
            "--tissue",
            "choose",
            "--role",
            "specialist:creative",
            "--ingress-seed",
            &format!("b=http://{},llama-3.2-3b", twelve.direccion),
            "--ingress-seed",
            &format!("c=http://{},qwen2.5-3b", fifteen.direccion),
        ],
        &[],
    )
    .await;
    let preguntar = |referencia: Option<&'static str>| {
        let mut cuerpo = serde_json::json!({ "prompt": "How many?" });
        if let Some(referencia) = referencia {
            cuerpo["referencia"] = serde_json::json!(referencia);
        }
        async move {
            let (estado, valor) = completar(nodo.ingress, &cuerpo, PLAZO)
                .await
                .expect("the tissue answers");
            assert_eq!(estado, 200, "{valor}");
            valor
        }
    };

    // Nothing is known of either cell: the first recruited is taken.
    let antes = preguntar(None).await;
    assert_eq!(antes["text"], serde_json::json!("12"), "{antes}");
    assert_eq!(antes["tissue"]["composition"], serde_json::json!("chosen"));

    // The caller knows the answer of sixteen questions: six times 12, ten times 15.
    for _ in 0..6 {
        preguntar(Some("12")).await;
    }
    for _ in 0..10 {
        let valor = preguntar(Some("15")).await;
        assert!(
            valor.get("referencia").is_none(),
            "the reference is not echoed back: {valor}"
        );
    }

    // What the tissue learnt, published.
    let (_, informe) = salud(nodo.ingress, PLAZO).await.expect("/health");
    let aprendido = informe["tissue"]["composition"]["competence"]
        .as_array()
        .expect("a list")
        .clone();
    let de = |nodo: &str| {
        aprendido
            .iter()
            .find(|fila| fila["node"] == serde_json::json!(nodo))
            .cloned()
            .unwrap_or_default()
    };
    assert_eq!(de("b")["checked"], serde_json::json!(16), "{informe}");
    assert_eq!(de("b")["right"], serde_json::json!(6));
    assert_eq!(de("c")["right"], serde_json::json!(10));
    assert!(
        de("c")["competence"].as_f64() > de("b")["competence"].as_f64(),
        "{aprendido:?}"
    );

    // What each answer was worth, counted beside it. The two cells never agree, so the answer
    // the tissue gave was one cell's each time, chosen by its record. Two answers that do not
    // agree say nothing of which one was needed: no answer is counted as having tipped it.
    let worth = &informe["tissue"]["composition"]["worth"];
    let of = |nodo: &str, what: &str| {
        worth
            .as_array()
            .and_then(|rows| {
                rows.iter()
                    .find(|row| row["node"] == serde_json::json!(nodo))
            })
            .and_then(|row| row[what].as_u64())
            .unwrap_or_else(|| panic!("{what} of {nodo}: {worth}"))
    };
    let both = |what: &str| of("b", what) + of("c", what);
    assert_eq!(of("b", "proposed"), 16, "{worth}");
    assert_eq!(of("c", "proposed"), 16, "{worth}");
    assert_eq!(both("with_the_answer"), 16, "{worth}");
    assert_eq!(
        both("tipped_right") + both("tipped_wrong"),
        0,
        "an answer chosen by the record of its cell tipped no agreement: {worth}"
    );
    assert!(
        both("right_and_not_taken") <= 16,
        "at most one answer a question was right and not taken: {worth}"
    );

    // Asked again with no reference: the cells still disagree, and the tissue now defers to the
    // one that was right more often.
    let despues = preguntar(None).await;
    assert_eq!(
        despues["text"],
        serde_json::json!("15"),
        "COMPETENCE WITHOUT EFFECT: the tissue learnt who is right and still took the other: \
         {despues}"
    );
    assert_eq!(
        nodos(&despues["tissue"]["proposers"]),
        vec!["c", "b"],
        "and it asks the more competent cell first: {despues}"
    );

    // And the tissue publishes what it knows of each cell: its catalogue.
    let (estado, cuerpo) =
        bis_comun::pedir(nodo.ingress, "GET", "/v1/tissue/catalogue", None, PLAZO)
            .await
            .expect("the catalogue");
    assert_eq!(estado, 200, "{cuerpo}");
    let catalogo: serde_json::Value = serde_json::from_str(&cuerpo).expect("JSON");
    let celula = |nodo: &str| {
        catalogo["cells"]
            .as_array()
            .and_then(|cells| cells.iter().find(|cell| cell["node"] == nodo))
            .cloned()
            .unwrap_or_default()
    };
    assert_eq!(
        celula("c")["model"],
        serde_json::json!("qwen2.5-3b"),
        "{catalogo}"
    );
    assert_eq!(
        celula("c")["voice"],
        serde_json::json!("qwen2.5-3b"),
        "a voice of its own: nothing was seen that makes it one with another: {catalogo}"
    );
    assert_eq!(celula("c")["right"], serde_json::json!(10), "{catalogo}");
    assert_eq!(celula("b")["checked"], serde_json::json!(16), "{catalogo}");
    assert_eq!(
        celula("cell-a")["role"],
        serde_json::json!("specialist:creative"),
        "NOT IN THE CATALOGUE: the cell of the node that was asked: {catalogo}"
    );
    assert!(
        celula("cell-a")["checked"].is_null(),
        "a cell that was never checked says so, and is not given a figure: {catalogo}"
    );
    // And what a question cost: the tokens of every answer asked for, and the cell whose
    // answers cost least among those whose record cannot be told from the best.
    assert!(
        despues["tissue"]["tokens_paid"]
            .as_f64()
            .is_some_and(|tokens| tokens >= 2.0),
        "ONLY THE ANSWER RETURNED: two cells answered and their tokens are not both counted: \
         {despues}"
    );
    assert!(
        catalogo["least_costly_among_the_best"]["node"].is_string(),
        "{catalogo}"
    );
    // Each cell's worth by dimension of the question, from the same checked answers.
    let worth = |nodo: &str| celula(nodo)["dimensions"]["razonamiento"].clone();
    assert_eq!(worth("b")["checked"], serde_json::json!(16), "{catalogo}");
    assert!(
        worth("c")["estimate"].as_f64() > worth("b")["estimate"].as_f64(),
        "NO DIMENSION: the cell that was right more often is not worth more in the dimension          the questions asked for: {catalogo}"
    );
    assert!(worth("c")["lower_bound"].as_f64() <= worth("c")["estimate"].as_f64());
    // And as a catalogue of experts: which cell serves each declared niche, and where the
    // weights of every cell are.
    assert_eq!(
        catalogo["niches"]["creative"],
        serde_json::json!(["model-a@cell-a"]),
        "NO NICHE: the specialist of this node is not listed under its niche: {catalogo}"
    );
    let experts = catalogo["experts"].to_string();
    assert!(
        experts.contains("qwen2.5-3b@c") && experts.contains("\"mesh\""),
        "the cells of other nodes are experts whose weights are elsewhere: {catalogo}"
    );
    assert!(
        experts.contains("\"local\""),
        "the cell of this node keeps its weights here: {catalogo}"
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_cell_under_the_floor_is_not_asked_blind_and_is_still_examined_when_the_answer_is_known()
{
    let wrong = servidor_falso_que_contesta("b", false, "12".to_owned()).await;
    let right = servidor_falso_que_contesta("c", false, "15".to_owned()).await;
    let nodo = arrancar(
        "cell-a",
        "model-a",
        &[
            "--tissue",
            "choose",
            "--tissue-floor",
            "0.5",
            "--role",
            "specialist:creative",
            "--ingress-seed",
            &format!("b=http://{},llama-3.2-3b", wrong.direccion),
            "--ingress-seed",
            &format!("c=http://{},qwen2.5-3b", right.direccion),
        ],
        &[],
    )
    .await;
    let preguntar = |cuerpo: serde_json::Value| async move {
        let (estado, valor) = completar(nodo.ingress, &cuerpo, PLAZO)
            .await
            .expect("the tissue answers");
        assert_eq!(estado, 200, "{valor}");
        valor
    };

    // Ten checked answers: `b` is wrong every time, `c` right every time.
    for _ in 0..10 {
        preguntar(serde_json::json!({ "prompt": "How many?", "referencia": "15" })).await;
    }
    assert_eq!(wrong.cuerpos("/v1/completions").len(), 10);

    // Nobody can check this one: the cell that is far below the best is not asked, and the
    // tissue still answers, through the cell that is left.
    let ciega = preguntar(serde_json::json!({ "prompt": "How many?" })).await;
    assert_eq!(ciega["text"], serde_json::json!("15"), "{ciega}");
    assert_eq!(
        wrong.cuerpos("/v1/completions").len(),
        10,
        "a cell under the floor was asked blind: {ciega}"
    );
    let motivo = ciega["tissue"]["excluded"]
        .as_array()
        .expect("a list")
        .iter()
        .find(|entrada| entrada["node"] == serde_json::json!("b"))
        .map(|entrada| entrada["reason"].clone());
    assert_eq!(motivo, Some(serde_json::json!("below_floor")), "{ciega}");

    // Somebody can check this one: the cell is examined again. It is how it gets back in.
    preguntar(serde_json::json!({ "prompt": "How many?", "referencia": "15" })).await;
    assert_eq!(
        wrong.cuerpos("/v1/completions").len(),
        11,
        "LOCKED OUT: a cell that fell under the floor is never checked again"
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_node_that_restarts_still_knows_which_cell_to_defer_to() {
    let twelve = servidor_falso_que_contesta("b", false, "12".to_owned()).await;
    let fifteen = servidor_falso_que_contesta("c", false, "15".to_owned()).await;
    let dir = bis_comun::directorio("tissue-memory");
    let memoria = dir.join("competence.json").display().to_string();
    let semilla_b = format!("b=http://{},llama-3.2-3b", twelve.direccion);
    let semilla_c = format!("c=http://{},qwen2.5-3b", fifteen.direccion);
    let banderas = [
        "--tissue",
        "choose",
        "--tissue-memory",
        &memoria,
        "--role",
        "specialist:creative",
        "--ingress-seed",
        &semilla_b,
        "--ingress-seed",
        &semilla_c,
    ];

    // The first life of the node: twelve checked answers, `c` right every time.
    let nodo = arrancar("cell-a", "model-a", &banderas, &[]).await;
    for _ in 0..12 {
        let (estado, valor) = completar(
            nodo.ingress,
            &serde_json::json!({ "prompt": "How many?", "referencia": "15" }),
            PLAZO,
        )
        .await
        .expect("the tissue answers");
        assert_eq!(estado, 200, "{valor}");
    }
    // What was learnt is written within a quarter of a second, not before the answer.
    tokio::time::sleep(Duration::from_millis(900)).await;
    drop(nodo);
    let guardado = std::fs::read_to_string(dir.join("competence.json")).expect("the memory file");
    assert!(guardado.contains("\"checked\": 12"), "{guardado}");

    // The second life: nobody teaches it anything, and it already knows.
    let nodo = arrancar("cell-a", "model-a", &banderas, &[]).await;
    let (_, informe) = salud(nodo.ingress, PLAZO).await.expect("/health");
    let aprendido = &informe["tissue"]["composition"]["competence"];
    assert!(
        aprendido.as_array().is_some_and(|filas| filas
            .iter()
            .any(|fila| fila["node"] == serde_json::json!("c")
                && fila["right"] == serde_json::json!(12))),
        "FORGOTTEN: the node restarted and knows nothing of its cells: {informe}"
    );
    let (estado, valor) = completar(
        nodo.ingress,
        &serde_json::json!({ "prompt": "How many?" }),
        PLAZO,
    )
    .await
    .expect("the tissue answers");
    assert_eq!(estado, 200, "{valor}");
    assert_eq!(
        valor["text"],
        serde_json::json!("15"),
        "on its first request after restarting it defers to the cell that was right: {valor}"
    );

    // A memory that is not one stops the node at start, with the reason.
    std::fs::write(dir.join("competence.json"), "{ not json").expect("write");
    let motivo = bis_comun::intentar_arrancar(
        "cell-a",
        "model-a",
        &[&["--mock-backend"][..], &banderas[..]].concat(),
        &[],
    )
    .await
    .err()
    .expect("a broken memory is said, not ignored");
    assert!(motivo.contains("--tissue-memory"), "{motivo}");
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_busy_tissue_puts_each_request_to_one_cell_in_turn() {
    // The cells hold every answer until they are released, so the requests pile up in the node.
    let b = servidor_falso_que_contesta("b", true, "42".to_owned()).await;
    let c = servidor_falso_que_contesta("c", true, "42".to_owned()).await;
    let semilla_b = format!("b=http://{},llama-3.2-3b", b.direccion);
    let semilla_c = format!("c=http://{},qwen2.5-3b", c.direccion);
    let nodo = arrancar(
        "cell-a",
        "model-a",
        &[
            "--tissue",
            "choose",
            "--tissue-spread-after",
            "1",
            "--role",
            "specialist:creative",
            "--ingress-seed",
            &semilla_b,
            "--ingress-seed",
            &semilla_c,
        ],
        &[],
    )
    .await;
    let asked = |fake: &ServidorFalso| fake.cuerpos("/v1/completions").len();
    let ingress = nodo.ingress;
    let ask = move |body: serde_json::Value| {
        tokio::spawn(async move { completar(ingress, &body, PLAZO).await })
    };
    let until = |wanted: usize| {
        let (b, c) = (&b, &c);
        async move {
            for _ in 0..400 {
                if asked(b) + asked(c) >= wanted {
                    return;
                }
                tokio::time::sleep(Duration::from_millis(10)).await;
            }
        }
    };

    // The first request finds the tissue idle: both cells are asked.
    let first = ask(serde_json::json!({ "prompt": "How many?" }));
    until(2).await;
    assert_eq!((asked(&b), asked(&c)), (1, 1), "idle: at full width");

    // Two more arrive while it is in hand: each goes to one cell, and not to the same one.
    let second = ask(serde_json::json!({ "prompt": "How many?" }));
    until(3).await;
    let third = ask(serde_json::json!({ "prompt": "How many?" }));
    until(4).await;
    tokio::time::sleep(Duration::from_millis(150)).await;
    assert_eq!(
        (asked(&b), asked(&c)),
        (2, 2),
        "NOT SPREAD: three requests in hand cost six generations if this is (3, 3)"
    );

    // One that carries the right answer examines every cell, however busy the tissue is.
    let taught = ask(serde_json::json!({ "prompt": "How many?", "referencia": "42" }));
    until(6).await;
    assert_eq!(
        (asked(&b), asked(&c)),
        (3, 3),
        "an examination is never spread"
    );

    b.soltar();
    c.soltar();
    for (name, pending) in [
        ("first", first),
        ("second", second),
        ("third", third),
        ("taught", taught),
    ] {
        let (estado, valor) = pending.await.expect("join").expect("the tissue answers");
        assert_eq!(estado, 200, "{name}: {valor}");
        assert_eq!(valor["text"], serde_json::json!("42"), "{name}: {valor}");
        assert_eq!(
            valor["tissue"]["spread_under_load"],
            serde_json::json!(name == "second" || name == "third"),
            "{name}: {valor}"
        );
    }
    let (_, informe) = salud(nodo.ingress, PLAZO).await.expect("/health");
    assert_eq!(
        informe["tissue"]["composition"]["ledger"]["spread_under_load"],
        serde_json::json!(2),
        "{informe}"
    );
}

/// A fake cell that answers `text` and says how sure its engine was of it.
async fn cell_that_is_sure(text: &'static str, confidence: f64) -> ServidorFalso {
    bis_comun::servidor_falso_programable(
        false,
        std::sync::Arc::new(move |_, _| {
            serde_json::json!({
                "text": text, "backend": "mock", "model_id": "m", "served_by": "peer",
                "served_by_local": true, "mode": "normal", "expert": "peer",
                "estimated_latency_ms": 1.0, "latency_ms": 1.0, "tokens": 1,
                "forwarded": false, "routing_note": "fake", "confianza": confidence,
            })
        }),
    )
    .await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn how_a_record_is_read_can_be_told_and_changes_who_is_asked_first() {
    let few = servidor_falso_que_contesta("b", false, "few".to_owned()).await;
    let many = servidor_falso_que_contesta("c", false, "many".to_owned()).await;
    let dir = bis_comun::directorio("tissue-reading");
    let archivo = dir.join("competence.json");
    let memoria = archivo.display().to_string();
    let semilla_b = format!("b=http://{},llama-3.2-3b", few.direccion);
    let semilla_c = format!("c=http://{},qwen2.5-3b", many.direccion);
    // `b` was right ten times of ten, `c` thirty-six of forty: one deviation under its
    // share `b` shows more (0.84 and 0.83); two under, `c` does; and where a record is
    // twenty answers `b` has none.
    let record = |node: &str, model: &str, checked: u32, right: u32| {
        ["", "input:words"].map(|niche| {
            serde_json::json!({
                "node": node, "model": model, "niche": niche, "checked": checked, "right": right,
            })
        })
    };
    let cells = [
        record("b", "llama-3.2-3b", 10, 10),
        record("c", "qwen2.5-3b", 40, 36),
    ]
    .concat();
    let kept = serde_json::json!({ "version": 1, "cells": cells }).to_string();
    let base = [
        "--tissue",
        "choose",
        "--tissue-first",
        "one",
        "--tissue-memory",
        memoria.as_str(),
        "--role",
        "specialist:creative",
        "--ingress-seed",
        semilla_b.as_str(),
        "--ingress-seed",
        semilla_c.as_str(),
    ];
    let asked_first = |extra: &'static [&'static str]| {
        let kept = kept.clone();
        let archivo = archivo.clone();
        let banderas: Vec<&str> = base.iter().copied().chain(extra.iter().copied()).collect();
        async move {
            std::fs::write(&archivo, kept).expect("the record");
            let nodo = arrancar("cell-a", "model-a", &banderas, &[]).await;
            let (estado, valor) = completar(
                nodo.ingress,
                &serde_json::json!({ "prompt": "How many?" }),
                PLAZO,
            )
            .await
            .expect("the tissue answers");
            assert_eq!(estado, 200, "{valor}");
            assert_eq!(
                valor["tissue"]["generations"],
                serde_json::json!(1),
                "{valor}"
            );
            let (_, informe) = salud(nodo.ingress, PLAZO).await.expect("/health");
            (
                valor["text"].as_str().unwrap_or_default().to_owned(),
                informe["tissue"]["composition"]["record_reading"].clone(),
            )
        }
    };
    assert_eq!(
        asked_first(&[]).await,
        (
            "few".to_owned(),
            serde_json::json!({ "deviations": 1.0, "least": 10, "level": "near" })
        ),
        "unless told, a record is read as always: one deviation, ten answers"
    );
    assert_eq!(
        asked_first(&["--tissue-record-deviations", "2"]).await,
        (
            "many".to_owned(),
            serde_json::json!({ "deviations": 2.0, "least": 10, "level": "near" })
        ),
        "NOT READ: told two deviations, the cell with the longer record goes first"
    );
    assert_eq!(
        asked_first(&["--tissue-record-least", "20"]).await,
        (
            "many".to_owned(),
            serde_json::json!({ "deviations": 1.0, "least": 20, "level": "near" })
        ),
        "NOT READ: told a record is twenty answers, ten are none"
    );
    assert_eq!(
        asked_first(&["--tissue-record-deviations", "0"]).await.0,
        "few",
        "with no deviation taken off, the share alone orders"
    );
    // Told the far one of two level cells first: published, and these two are not level
    // and both of this network, so the record still decides.
    assert_eq!(
        asked_first(&["--tissue-record-level", "far"]).await,
        (
            "few".to_owned(),
            serde_json::json!({ "deviations": 1.0, "least": 10, "level": "far" })
        ),
        "NOT READ, or a level that orders cells that are not level"
    );
    for (bad, said) in [
        (
            ["--tissue-record-deviations", "3.5"],
            "--tissue-record-deviations",
        ),
        (
            ["--tissue-record-deviations", "many"],
            "--tissue-record-deviations",
        ),
        (["--tissue-record-least", "0"], "--tissue-record-least"),
        (["--tissue-record-least", "2.5"], "--tissue-record-least"),
        (
            ["--tissue-record-level", "nearest"],
            "--tissue-record-level",
        ),
    ] {
        let banderas: Vec<&str> = ["--mock-backend"]
            .into_iter()
            .chain(base)
            .chain(bad)
            .collect();
        let motivo = bis_comun::intentar_arrancar("cell-a", "model-a", &banderas, &[])
            .await
            .err()
            .unwrap_or_default();
        assert!(motivo.contains(said), "STARTED with {bad:?}: {motivo}");
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_node_that_restarts_still_knows_what_is_unsure_for_each_cell() {
    let timid = cell_that_is_sure("15", 0.80).await;
    let bold = cell_that_is_sure("15", 0.90).await;
    let dir = bis_comun::directorio("tissue-sureness");
    let memoria = dir.join("competence.json").display().to_string();
    let semilla_b = format!("b=http://{},llama-3.2-3b", timid.direccion);
    let semilla_c = format!("c=http://{},qwen2.5-3b", bold.direccion);
    let banderas = |b: &str, c: &str| {
        [
            "--tissue",
            "choose",
            "--tissue-memory",
            &memoria,
            "--role",
            "specialist:creative",
            "--ingress-seed",
            b,
            "--ingress-seed",
            c,
        ]
        .map(str::to_owned)
    };
    let sureness =
        |informe: &serde_json::Value| informe["tissue"]["composition"]["sureness"].clone();

    // The first life: six checked answers, each cell says how sure it was of each.
    let de_antes = banderas(&semilla_b, &semilla_c);
    let de_antes: Vec<&str> = de_antes.iter().map(String::as_str).collect();
    let nodo = arrancar("cell-a", "model-a", &de_antes, &[]).await;
    for _ in 0..6 {
        let (estado, valor) = completar(
            nodo.ingress,
            &serde_json::json!({ "prompt": "How many?", "referencia": "15" }),
            PLAZO,
        )
        .await
        .expect("the tissue answers");
        assert_eq!(estado, 200, "{valor}");
    }
    tokio::time::sleep(Duration::from_millis(900)).await;
    let (_, informe) = salud(nodo.ingress, PLAZO).await.expect("/health");
    let said = sureness(&informe);
    assert_eq!(said["b"]["answers"], serde_json::json!(6), "{informe}");
    assert_eq!(said["c"]["answers"], serde_json::json!(6), "{informe}");
    drop(nodo);
    let guardado: serde_json::Value = serde_json::from_str(
        &std::fs::read_to_string(dir.join("competence.json")).expect("the memory file"),
    )
    .expect("json");
    let of = |node: &str, model: &str| {
        guardado["sureness"].as_array().is_some_and(|rows| {
            rows.iter().any(|row| {
                row["node"] == serde_json::json!(node)
                    && row["model"] == serde_json::json!(model)
                    && row["confidences"]
                        .as_array()
                        .is_some_and(|all| all.len() == 6)
            })
        })
    };
    assert!(
        of("b", "llama-3.2-3b") && of("c", "qwen2.5-3b"),
        "NOT KEPT: the file has not what each cell said of its answers, by its model: {guardado}"
    );

    // The second life: nobody has asked it anything, and it knows.
    let nodo = arrancar("cell-a", "model-a", &de_antes, &[]).await;
    let (_, informe) = salud(nodo.ingress, PLAZO).await.expect("/health");
    assert_eq!(
        sureness(&informe),
        said,
        "FORGOTTEN: the node restarted and does not know what is unsure for its cells"
    );
    drop(nodo);

    // The third life: the same names serve other models. What was low for the models of
    // before says nothing of these: one answer each, the one just given.
    let otra_b = format!("b=http://{},phi-3.5-mini", timid.direccion);
    let otra_c = format!("c=http://{},granite-3.0-3b", bold.direccion);
    let de_ahora = banderas(&otra_b, &otra_c);
    let de_ahora: Vec<&str> = de_ahora.iter().map(String::as_str).collect();
    let nodo = arrancar("cell-a", "model-a", &de_ahora, &[]).await;
    let (estado, valor) = completar(
        nodo.ingress,
        &serde_json::json!({ "prompt": "How many?" }),
        PLAZO,
    )
    .await
    .expect("the tissue answers");
    assert_eq!(estado, 200, "{valor}");
    let (_, informe) = salud(nodo.ingress, PLAZO).await.expect("/health");
    let now = sureness(&informe);
    assert_eq!(
        (now["b"]["answers"].clone(), now["c"]["answers"].clone()),
        (serde_json::json!(1), serde_json::json!(1)),
        "INHERITED: a cell that came back with another model kept what the other said: {informe}"
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_cell_asked_alone_that_doubts_is_not_left_alone_where_the_tissue_is_told_so() {
    let unsure = cell_that_is_sure("41", 0.30).await;
    let sure = cell_that_is_sure("42", 0.95).await;
    let third = cell_that_is_sure("42", 0.95).await;
    let semilla_b = format!("b=http://{},llama-3.2-3b", unsure.direccion);
    let semilla_c = format!("c=http://{},qwen2.5-3b", sure.direccion);
    let semilla_d = format!("d=http://{},phi-3.5-mini", third.direccion);
    let nodo = arrancar(
        "cell-a",
        "model-a",
        &[
            "--tissue-classify",
            "words",
            "--tissue",
            "choose",
            // Every request is put to one cell: the tissue is told it is always busy.
            "--tissue-spread-after",
            "0",
            "--tissue-doubt-asks",
            "held",
            "--role",
            "specialist:creative",
            "--ingress-seed",
            &semilla_b,
            "--ingress-seed",
            &semilla_c,
            "--ingress-seed",
            &semilla_d,
        ],
        &[],
    )
    .await;
    let asked = |fake: &ServidorFalso| fake.cuerpos("/v1/completions").len();
    let mut doubted = 0;
    for _ in 0..6 {
        let (estado, valor) = completar(
            nodo.ingress,
            &serde_json::json!({ "prompt": "How many?" }),
            PLAZO,
        )
        .await
        .expect("the tissue answers");
        assert_eq!(estado, 200, "{valor}");
        assert_eq!(
            valor["tissue"]["spread_under_load"],
            serde_json::json!(true),
            "{valor}"
        );
        if valor["tissue"]["doubted"] == serde_json::json!(true) {
            doubted += 1;
            assert_eq!(
                valor["text"],
                serde_json::json!("42"),
                "IGNORED: the second opinion was asked and what it said was not used: {valor}"
            );
            assert_eq!(
                valor["tissue"]["generations"],
                serde_json::json!(3),
                "{valor}"
            );
        } else {
            assert_eq!(
                valor["text"],
                serde_json::json!("42"),
                "the sure cell, alone: {valor}"
            );
            assert_eq!(
                valor["tissue"]["generations"],
                serde_json::json!(1),
                "{valor}"
            );
        }
    }
    // Six requests, two turns each: the unsure cell was asked twice and doubted twice; each
    // sure one answered its own two turns alone and was called for those two.
    assert_eq!(doubted, 2);
    assert_eq!(
        (asked(&unsure), asked(&sure), asked(&third)),
        (2, 4, 4),
        "ten generations, not eighteen"
    );
    let (_, informe) = salud(nodo.ingress, PLAZO).await.expect("/health");
    assert_eq!(
        informe["tissue"]["composition"]["ledger"]["doubted"],
        serde_json::json!(2),
        "{informe}"
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn the_answer_of_a_cell_that_doubts_goes_back_marked_and_nobody_else_is_asked() {
    let unsure = cell_that_is_sure("41", 0.30).await;
    let sure = cell_that_is_sure("42", 0.95).await;
    let third = cell_that_is_sure("42", 0.95).await;
    let semilla_b = format!("b=http://{},llama-3.2-3b", unsure.direccion);
    let semilla_c = format!("c=http://{},qwen2.5-3b", sure.direccion);
    let semilla_d = format!("d=http://{},phi-3.5-mini", third.direccion);
    let nodo = arrancar(
        "cell-a",
        "model-a",
        &[
            "--tissue-classify",
            "words",
            "--tissue",
            "choose",
            "--tissue-spread-after",
            "0",
            "--tissue-doubt-asks",
            "nobody",
            "--role",
            "specialist:creative",
            "--ingress-seed",
            &semilla_b,
            "--ingress-seed",
            &semilla_c,
            "--ingress-seed",
            &semilla_d,
        ],
        &[],
    )
    .await;
    let asked = |fake: &ServidorFalso| fake.cuerpos("/v1/completions").len();
    let mut doubted = 0;
    for _ in 0..6 {
        let (estado, valor) = completar(
            nodo.ingress,
            &serde_json::json!({ "prompt": "How many?" }),
            PLAZO,
        )
        .await
        .expect("the tissue answers");
        assert_eq!(estado, 200, "{valor}");
        assert_eq!(
            valor["tissue"]["generations"],
            serde_json::json!(1),
            "ASKED AGAIN: the tissue was told to ask nobody for a doubt: {valor}"
        );
        if valor["tissue"]["doubted"] == serde_json::json!(true) {
            doubted += 1;
            assert_eq!(
                valor["text"],
                serde_json::json!("41"),
                "the answer of the cell that doubted, as it gave it: {valor}"
            );
        } else {
            assert_eq!(valor["text"], serde_json::json!("42"), "{valor}");
        }
    }
    assert_eq!(
        doubted, 2,
        "UNMARKED: whoever asked is not told the cell doubted"
    );
    assert_eq!(
        (asked(&unsure), asked(&sure), asked(&third)),
        (2, 2, 2),
        "six generations for six questions"
    );
    let (_, informe) = salud(nodo.ingress, PLAZO).await.expect("/health");
    assert_eq!(
        informe["tissue"]["composition"]["ledger"]["doubted"],
        serde_json::json!(2),
        "{informe}"
    );
    assert_eq!(
        informe["tissue"]["composition"]["doubt_asks"],
        serde_json::json!("nobody"),
        "{informe}"
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_doubt_is_marked_also_where_nobody_could_have_settled_it() {
    // Two cells: under the rule kept for measuring, the one that doubts was left alone and
    // the answer said nothing of it. The answer says it now, whatever could have been done.
    let unsure = cell_that_is_sure("41", 0.30).await;
    let sure = cell_that_is_sure("42", 0.95).await;
    let semilla_b = format!("b=http://{},llama-3.2-3b", unsure.direccion);
    let semilla_c = format!("c=http://{},qwen2.5-3b", sure.direccion);
    let nodo = arrancar(
        "cell-a",
        "model-a",
        &[
            "--tissue-classify",
            "words",
            "--tissue",
            "choose",
            "--tissue-spread-after",
            "0",
            "--tissue-doubt-asks",
            "nobody",
            "--role",
            "specialist:creative",
            "--ingress-seed",
            &semilla_b,
            "--ingress-seed",
            &semilla_c,
        ],
        &[],
    )
    .await;
    let mut marked = 0;
    for _ in 0..4 {
        let (estado, valor) = completar(
            nodo.ingress,
            &serde_json::json!({ "prompt": "How many?" }),
            PLAZO,
        )
        .await
        .expect("the tissue answers");
        assert_eq!(estado, 200, "{valor}");
        assert_eq!(
            valor["tissue"]["generations"],
            serde_json::json!(1),
            "{valor}"
        );
        let doubted = valor["tissue"]["doubted"] == serde_json::json!(true);
        assert_eq!(
            doubted,
            valor["text"] == serde_json::json!("41"),
            "UNMARKED OR MISMARKED: only the answers of the cell that doubts are marked: {valor}"
        );
        marked += usize::from(doubted);
    }
    assert_eq!(marked, 2);
    let (_, informe) = salud(nodo.ingress, PLAZO).await.expect("/health");
    assert_eq!(
        informe["tissue"]["composition"]["ledger"]["doubted"],
        serde_json::json!(2),
        "{informe}"
    );
    assert_eq!(
        informe["tissue"]["composition"]["ledger"]["doubt_asked_held"],
        serde_json::json!(0),
        "{informe}"
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_cell_that_replaces_a_silent_one_and_doubts_is_marked_too() {
    // A cell that says nothing is followed by the next, as before. If that next cell is then
    // the only one to have answered and doubts, the answer is its own and says so.
    let unsure = cell_that_is_sure("41", 0.30).await;
    let silent = servidor_falso_que_contesta("c", true, "42".to_owned()).await;
    let nodo = arrancar(
        "cell-a",
        "model-a",
        &[
            "--tissue",
            "choose",
            "--tissue-spread-after",
            "0",
            "--tissue-patience-ms",
            "250",
            "--tissue-doubt-asks",
            "nobody",
            "--role",
            "specialist:creative",
            "--ingress-seed",
            &format!("b=http://{},llama-3.2-3b", unsure.direccion),
            "--ingress-seed",
            &format!("c=http://{},qwen2.5-3b", silent.direccion),
        ],
        &[],
    )
    .await;
    for _ in 0..3 {
        let (estado, valor) = completar(
            nodo.ingress,
            &serde_json::json!({ "prompt": "How many?" }),
            Duration::from_secs(20),
        )
        .await
        .expect("HELD: a question given to a silent cell was never answered");
        assert_eq!(estado, 200, "{valor}");
        assert_eq!(valor["text"], serde_json::json!("41"), "{valor}");
        assert_eq!(
            valor["tissue"]["doubted"],
            serde_json::json!(true),
            "UNMARKED: the one cell that answered doubted, first asked or not: {valor}"
        );
    }
    let (_, informe) = salud(nodo.ingress, PLAZO).await.expect("/health");
    assert_eq!(
        informe["tissue"]["composition"]["ledger"]["doubted"],
        serde_json::json!(3),
        "{informe}"
    );
    assert_eq!(
        informe["tissue"]["composition"]["ledger"]["doubt_asked_held"],
        serde_json::json!(0),
        "{informe}"
    );
    silent.soltar();
}

/// A fake cell whose engine is always fairly sure, and once, after twenty answers, a little
/// less so than it usually is: still far above any fixed threshold.
async fn cell_that_is_sure_by_habit() -> ServidorFalso {
    let answered = std::sync::Arc::new(std::sync::atomic::AtomicU32::new(0));
    bis_comun::servidor_falso_programable(
        false,
        std::sync::Arc::new(move |path, _| {
            // Only what it is asked to answer counts as a turn, not the looks at its health.
            let turn = if path.starts_with("/v1/completions") {
                answered.fetch_add(1, std::sync::atomic::Ordering::SeqCst)
            } else {
                0
            };
            let confidence = match turn {
                0..=19 => 0.92 + f64::from(turn) * 0.003,
                20 => 0.90,
                _ => 0.99,
            };
            serde_json::json!({
                "text": "42", "backend": "mock", "model_id": "m", "served_by": "peer",
                "served_by_local": true, "mode": "normal", "expert": "peer",
                "estimated_latency_ms": 1.0, "latency_ms": 1.0, "tokens": 1,
                "forwarded": false, "routing_note": "fake", "confianza": confidence,
            })
        }),
    )
    .await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_cell_that_doubts_is_left_alone_when_only_one_other_could_be_asked() {
    let unsure = cell_that_is_sure("41", 0.30).await;
    let sure = cell_that_is_sure("42", 0.95).await;
    let semilla_b = format!("b=http://{},llama-3.2-3b", unsure.direccion);
    let semilla_c = format!("c=http://{},qwen2.5-3b", sure.direccion);
    let nodo = arrancar(
        "cell-a",
        "model-a",
        &[
            "--tissue-classify",
            "words",
            "--tissue",
            "choose",
            "--tissue-spread-after",
            "0",
            "--tissue-doubt-asks",
            "held",
            "--role",
            "specialist:creative",
            "--ingress-seed",
            &semilla_b,
            "--ingress-seed",
            &semilla_c,
        ],
        &[],
    )
    .await;
    for _ in 0..4 {
        let (estado, valor) = completar(
            nodo.ingress,
            &serde_json::json!({ "prompt": "How many?" }),
            PLAZO,
        )
        .await
        .expect("the tissue answers");
        assert_eq!(estado, 200, "{valor}");
        assert_eq!(
            valor["tissue"]["generations"],
            serde_json::json!(1),
            "WASTED: two cells that disagree and nobody to settle it: {valor}"
        );
    }
    let (_, informe) = salud(nodo.ingress, PLAZO).await.expect("/health");
    assert_eq!(
        informe["tissue"]["composition"]["ledger"]["doubt_asked_held"],
        serde_json::json!(0),
        "{informe}"
    );
    // The doubt is still counted, and was marked on the answers: only nobody was asked.
    assert_eq!(
        informe["tissue"]["composition"]["ledger"]["doubted"],
        serde_json::json!(2),
        "{informe}"
    );
    // What is low for each cell is still noted and published.
    assert_eq!(
        informe["tissue"]["composition"]["sureness"]["b"]["answers"],
        serde_json::json!(2),
        "{informe}"
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_cell_doubts_when_it_is_less_sure_than_it_usually_is() {
    let habitual = cell_that_is_sure_by_habit().await;
    let other = cell_that_is_sure("42", 0.99).await;
    let third = cell_that_is_sure("42", 0.99).await;
    let semilla_b = format!("b=http://{},llama-3.2-3b", habitual.direccion);
    let semilla_c = format!("c=http://{},qwen2.5-3b", other.direccion);
    let semilla_d = format!("d=http://{},phi-3.5-mini", third.direccion);
    let nodo = arrancar(
        "cell-a",
        "model-a",
        &[
            "--tissue-classify",
            "words",
            "--tissue",
            "choose",
            "--tissue-spread-after",
            "0",
            "--tissue-doubt-asks",
            "held",
            "--role",
            "specialist:creative",
            "--ingress-seed",
            &semilla_b,
            "--ingress-seed",
            &semilla_c,
            "--ingress-seed",
            &semilla_d,
        ],
        &[],
    )
    .await;
    let asked = |fake: &ServidorFalso| fake.cuerpos("/v1/completions").len();
    let mut doubted_at = Vec::new();
    for _ in 0..120 {
        let before = asked(&habitual);
        let (estado, valor) = completar(
            nodo.ingress,
            &serde_json::json!({ "prompt": "How many?" }),
            PLAZO,
        )
        .await
        .expect("the tissue answers");
        assert_eq!(estado, 200, "{valor}");
        if valor["tissue"]["doubted"] == serde_json::json!(true) {
            doubted_at.push(before);
        }
        if asked(&habitual) > 24 {
            break;
        }
    }
    assert!(
        asked(&habitual) > 24,
        "the cell was given its share of turns"
    );
    assert_eq!(
        doubted_at,
        vec![20],
        "DEAF: 0,90 is above the fixed threshold and below what this cell usually gives; it is \
         the only answer that should have been doubted"
    );
    let (_, informe) = salud(nodo.ingress, PLAZO).await.expect("/health");
    assert_eq!(
        informe["tissue"]["composition"]["ledger"]["doubted"],
        serde_json::json!(1),
        "{informe}"
    );
    assert_eq!(
        informe["tissue"]["composition"]["doubt_share"],
        serde_json::json!(0.3),
        "{informe}"
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn what_one_door_learnt_of_the_cells_is_known_at_another_door() {
    let twelve = servidor_falso_que_contesta("b", false, "12".to_owned()).await;
    let fifteen = servidor_falso_que_contesta("c", false, "15".to_owned()).await;
    let semilla_b = format!("b=http://{},llama-3.2-3b", twelve.direccion);
    let semilla_c = format!("c=http://{},qwen2.5-3b", fifteen.direccion);

    // The door that is taught: twelve checked answers, `c` right every time.
    let taught = arrancar(
        "door-one",
        "model-a",
        &[
            "--tissue",
            "choose",
            "--role",
            "specialist:creative",
            "--ingress-seed",
            &semilla_b,
            "--ingress-seed",
            &semilla_c,
        ],
        &[],
    )
    .await;
    for _ in 0..12 {
        let (estado, valor) = completar(
            taught.ingress,
            &serde_json::json!({ "prompt": "How many?", "referencia": "15" }),
            PLAZO,
        )
        .await
        .expect("the tissue answers");
        assert_eq!(estado, 200, "{valor}");
    }

    // Another door of the same tissue, never taught anything. It knows the first by its address.
    let one = format!("http://{}", taught.ingress);
    let other = arrancar(
        "door-two",
        "model-a",
        &[
            "--tissue",
            "choose",
            "--tissue-share-ms",
            "150",
            "--role",
            "specialist:creative",
            "--ingress-seed",
            &semilla_b,
            "--ingress-seed",
            &semilla_c,
            "--ingress-seed",
            &one,
        ],
        &[],
    )
    .await;
    let mut informe = serde_json::Value::Null;
    for _ in 0..200 {
        informe = salud(other.ingress, PLAZO).await.expect("/health").1;
        let learnt = informe["tissue"]["composition"]["competence"]
            .as_array()
            .is_some_and(|rows| {
                rows.iter()
                    .any(|row| row["node"] == "c" && row["right"] == serde_json::json!(12))
            });
        if learnt {
            break;
        }
        tokio::time::sleep(Duration::from_millis(50)).await;
    }
    assert!(
        informe["tissue"]["composition"]["competence"]
            .as_array()
            .is_some_and(|rows| rows
                .iter()
                .any(|row| row["node"] == "c" && row["right"] == serde_json::json!(12))),
        "ONE DOOR ONLY: what the tissue learnt stayed in the node that was taught: {informe}"
    );
    // Asked through the second door, the tissue defers to the cell the first door checked.
    for _ in 0..3 {
        let (estado, valor) = completar(
            other.ingress,
            &serde_json::json!({ "prompt": "How many?" }),
            PLAZO,
        )
        .await
        .expect("the tissue answers");
        assert_eq!(estado, 200, "{valor}");
        assert_eq!(valor["text"], serde_json::json!("15"), "{valor}");
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn the_tissue_does_not_wait_for_a_slow_cell_that_cannot_change_the_answer() {
    // Two cells of two families answer at once and agree. A third never answers until it is
    // released: a board ten times slower than the rest.
    let llama = servidor_falso_que_contesta("b", false, "42".to_owned()).await;
    let qwen = servidor_falso_que_contesta("c", false, "It is 42.".to_owned()).await;
    let slow = servidor_falso_que_contesta("d", true, "41".to_owned()).await;
    let nodo = arrancar(
        "cell-a",
        "model-a",
        &[
            "--tissue-classify",
            "words",
            "--tissue",
            "choose",
            "--role",
            "specialist:creative",
            "--ingress-seed",
            &format!("b=http://{},llama-3.2-3b", llama.direccion),
            "--ingress-seed",
            &format!("c=http://{},qwen2.5-3b", qwen.direccion),
            "--ingress-seed",
            &format!("d=http://{},granite-3.0-3b", slow.direccion),
        ],
        &[],
    )
    .await;
    let started = std::time::Instant::now();
    let (estado, valor) = completar(
        nodo.ingress,
        &serde_json::json!({ "prompt": "How many?" }),
        Duration::from_secs(10),
    )
    .await
    .expect("HELD: the tissue waited for a cell whose answer could not change the outcome");
    assert_eq!(estado, 200, "{valor}");
    assert!(
        started.elapsed() < Duration::from_secs(5),
        "{:?}",
        started.elapsed()
    );
    assert!(
        valor["text"]
            .as_str()
            .is_some_and(|text| text.contains("42")),
        "{valor}"
    );
    assert_eq!(
        valor["tissue"]["not_waited_for"],
        serde_json::json!(1),
        "{valor}"
    );
    assert_eq!(
        valor["tissue"]["generations"],
        serde_json::json!(3),
        "the cell that was not waited for was asked, and is paid for: {valor}"
    );
    assert_eq!(slow.cuerpos("/v1/completions").len(), 1, "it was asked");
    // The kernel written in Goose is off unless asked for (it is slower than the rules in
    // Rust through its thread): the node says so, and these answers were not grouped by it.
    let (_, health) = salud(nodo.ingress, PLAZO).await.expect("/health");
    if std::env::var("HECATE_GOOSE").as_deref() != Ok("on") {
        assert_ne!(
            health["goose"]["state"],
            serde_json::json!("checked"),
            "{}",
            health["goose"]
        );
        assert_eq!(
            health["goose"]["groupings"],
            serde_json::json!(0),
            "the kernel was asked without having been turned on: {}",
            health["goose"]
        );
    }
    // And it is told to stop, by the id it was asked under: a cell that is not waited for
    // must not go on generating for nobody.
    let asked_as = slow.cuerpos("/v1/completions")[0]["request_id"].clone();
    assert!(asked_as.is_string(), "the cell was asked under an id");
    let mut told = Vec::new();
    for _ in 0..60 {
        told = slow.cuerpos("/v1/cancel");
        if !told.is_empty() {
            break;
        }
        tokio::time::sleep(Duration::from_millis(50)).await;
    }
    assert_eq!(
        told.first().map(|body| body["request_id"].clone()),
        Some(asked_as),
        "LEFT GENERATING: the tissue stopped waiting for a cell and never told it: {told:?}"
    );

    // A request that carries the right answer examines every cell: it waits for the slow one.
    let ingress = nodo.ingress;
    let examined = tokio::spawn(async move {
        completar(
            ingress,
            &serde_json::json!({ "prompt": "How many?", "referencia": "42" }),
            PLAZO,
        )
        .await
    });
    tokio::time::sleep(Duration::from_millis(600)).await;
    assert!(
        !examined.is_finished(),
        "an examination waits for every cell"
    );
    slow.soltar();
    let (estado, valor) = examined.await.expect("join").expect("the tissue answers");
    assert_eq!(estado, 200, "{valor}");
    assert_eq!(
        valor["tissue"]["not_waited_for"],
        serde_json::json!(0),
        "{valor}"
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn the_tissue_still_answers_when_the_cell_held_in_reserve_is_gone() {
    // Two local cells that disagree, and a reserve —the strong, remote one— at an address
    // where nobody listens: the network is down, or the service is.
    let one = servidor_falso_que_contesta("b", false, "12".to_owned()).await;
    let other = servidor_falso_que_contesta("c", false, "15".to_owned()).await;
    let nobody = {
        let listener = std::net::TcpListener::bind("127.0.0.1:0").expect("bind");
        listener.local_addr().expect("address")
        // dropped here: the port is closed again
    };
    let nodo = arrancar(
        "cell-a",
        "model-a",
        &[
            "--tissue",
            "choose",
            "--role",
            "specialist:creative",
            "--ingress-seed",
            &format!("b=http://{},llama-3.2-3b", one.direccion),
            "--ingress-seed",
            &format!("c=http://{},qwen2.5-3b", other.direccion),
            "--ingress-seed",
            &format!("far=http://{nobody},minimax-m3,role:reserve"),
        ],
        &[],
    )
    .await;
    for attempt in 0..3 {
        let started = std::time::Instant::now();
        let (estado, valor) = completar(
            nodo.ingress,
            &serde_json::json!({ "prompt": "How many?" }),
            PLAZO,
        )
        .await
        .expect("SILENT: with its reserve gone the tissue did not answer at all");
        assert_eq!(estado, 200, "attempt {attempt}: {valor}");
        assert!(
            valor["text"] == serde_json::json!("12") || valor["text"] == serde_json::json!("15"),
            "one of its own cells' answers: {valor}"
        );
        assert_eq!(
            valor["tissue"]["composition"],
            serde_json::json!("chosen"),
            "{valor}"
        );
        assert!(
            started.elapsed() < Duration::from_secs(8),
            "attempt {attempt}: {:?} — a reserve that is gone must not hold the answer",
            started.elapsed()
        );
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_busy_tissue_gives_a_slow_cell_fewer_requests_than_a_fast_one() {
    // One cell does not answer until released; the other answers at once.
    let slow = servidor_falso_que_contesta("b", true, "42".to_owned()).await;
    let fast = servidor_falso_que_contesta("c", false, "42".to_owned()).await;
    let nodo = arrancar(
        "cell-a",
        "model-a",
        &[
            "--tissue-classify",
            "words",
            "--tissue",
            "choose",
            "--tissue-spread-after",
            "0",
            "--role",
            "specialist:creative",
            "--ingress-seed",
            &format!("b=http://{},llama-3.2-3b", slow.direccion),
            "--ingress-seed",
            &format!("c=http://{},qwen2.5-3b", fast.direccion),
        ],
        &[],
    )
    .await;
    let asked = |fake: &ServidorFalso| fake.cuerpos("/v1/completions").len();
    let ingress = nodo.ingress;
    let ask = move || {
        tokio::spawn(async move {
            completar(
                ingress,
                &serde_json::json!({ "prompt": "How many?" }),
                PLAZO,
            )
            .await
        })
    };
    // Requests are sent until one is in the hands of the slow cell and stays there.
    let mut pending = Vec::new();
    for _ in 0..4 {
        pending.push(ask());
        for _ in 0..200 {
            if asked(&slow) >= 1 {
                break;
            }
            tokio::time::sleep(Duration::from_millis(10)).await;
        }
        if asked(&slow) >= 1 {
            break;
        }
    }
    assert_eq!(asked(&slow), 1, "the slow cell holds one request");
    let before = asked(&fast);

    // Six more while it is held: every one goes to the cell that has nothing in hand.
    for _ in 0..6 {
        let (estado, valor) = ask().await.expect("join").expect("the tissue answers");
        assert_eq!(estado, 200, "{valor}");
        assert_eq!(valor["served_by"], serde_json::json!("c"), "{valor}");
    }
    assert_eq!(
        (asked(&slow), asked(&fast) - before),
        (1, 6),
        "BY TURN: the cell that was still busy was handed more work"
    );
    slow.soltar();
    for held in pending {
        let (estado, valor) = held.await.expect("join").expect("the tissue answers");
        assert_eq!(estado, 200, "{valor}");
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_cell_that_goes_silent_is_not_waited_for_beyond_the_others_several_times_over() {
    // One cell answers at once. The other never does: a board that hangs.
    let quick = servidor_falso_que_contesta("b", false, "42".to_owned()).await;
    let silent = servidor_falso_que_contesta("c", true, "42".to_owned()).await;
    let nodo = arrancar(
        "cell-a",
        "model-a",
        &[
            "--tissue",
            "choose",
            "--tissue-patience-ms",
            "400",
            "--role",
            "specialist:creative",
            "--ingress-seed",
            &format!("b=http://{},llama-3.2-3b", quick.direccion),
            "--ingress-seed",
            &format!("c=http://{},qwen2.5-3b", silent.direccion),
        ],
        &[],
    )
    .await;
    let started = std::time::Instant::now();
    let (estado, valor) = completar(
        nodo.ingress,
        &serde_json::json!({ "prompt": "How many?" }),
        Duration::from_secs(20),
    )
    .await
    .expect("HELD: the tissue waited for a cell that had gone silent");
    let took = started.elapsed();
    assert_eq!(estado, 200, "{valor}");
    assert_eq!(valor["text"], serde_json::json!("42"), "{valor}");
    assert!(
        took >= Duration::from_millis(350) && took < Duration::from_secs(5),
        "it waits a little, and not a minute: {took:?}"
    );
    assert_eq!(
        valor["tissue"]["not_waited_for"],
        serde_json::json!(1),
        "{valor}"
    );
    assert_eq!(
        valor["tissue"]["composition"],
        serde_json::json!("single_survivor"),
        "{valor}"
    );
    assert_eq!(silent.cuerpos("/v1/completions").len(), 1, "it was asked");
    silent.soltar();
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_cell_asked_alone_that_goes_silent_is_replaced_by_another() {
    let quick = servidor_falso_que_contesta("b", false, "42".to_owned()).await;
    let silent = servidor_falso_que_contesta("c", true, "42".to_owned()).await;
    let nodo = arrancar(
        "cell-a",
        "model-a",
        &[
            "--tissue",
            "choose",
            "--tissue-spread-after",
            "0",
            "--tissue-patience-ms",
            "250",
            "--role",
            "specialist:creative",
            "--ingress-seed",
            &format!("b=http://{},llama-3.2-3b", quick.direccion),
            "--ingress-seed",
            &format!("c=http://{},qwen2.5-3b", silent.direccion),
        ],
        &[],
    )
    .await;
    // Enough questions for one to be given to the silent cell, whoever takes the first turn.
    let mut fell_on_the_silent_one = 0;
    for _ in 0..3 {
        let started = std::time::Instant::now();
        let (estado, valor) = completar(
            nodo.ingress,
            &serde_json::json!({ "prompt": "How many?" }),
            Duration::from_secs(20),
        )
        .await
        .expect("HELD: a question given to a silent cell was never answered");
        assert_eq!(estado, 200, "{valor}");
        assert_eq!(valor["text"], serde_json::json!("42"), "{valor}");
        assert_eq!(valor["served_by"], serde_json::json!("b"), "{valor}");
        assert!(
            started.elapsed() < Duration::from_secs(6),
            "bounded by the cell's own pace, not by a minute: {:?}",
            started.elapsed()
        );
        if valor["tissue"]["not_waited_for"] == serde_json::json!(1) {
            fell_on_the_silent_one += 1;
        }
    }
    assert!(
        fell_on_the_silent_one >= 1,
        "one question at least was given to the silent cell"
    );
    let (_, informe) = salud(nodo.ingress, PLAZO).await.expect("/health");
    assert_eq!(
        informe["tissue"]["composition"]["ledger"]["silent"],
        serde_json::json!(fell_on_the_silent_one),
        "{informe}"
    );
    silent.soltar();
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_question_in_a_specialists_niche_is_answered_by_the_specialist_and_the_others_wait() {
    let coder = servidor_falso_que_contesta("coder", false, "def f(): return 1".to_owned()).await;
    let other = servidor_falso_que_contesta("other", false, "def f(): return 1".to_owned()).await;
    let nodo = arrancar(
        "cell-a",
        "model-a",
        &[
            "--tissue",
            "synthesize",
            "--ingress-seed",
            &format!(
                "coder=http://{},qwen2.5-coder-1.5b,role:specialist:code",
                coder.direccion
            ),
            "--ingress-seed",
            &format!("other=http://{},llama-3.2-3b", other.direccion),
        ],
        &[],
    )
    .await;
    let ask = || async {
        let (estado, valor) = completar(
            nodo.ingress,
            &serde_json::json!({ "prompt": "Write a python function that returns one." }),
            PLAZO,
        )
        .await
        .expect("the tissue answers");
        assert_eq!(estado, 200, "{valor}");
        valor
    };
    // Nobody has checked the specialist yet: its niche is a claim, and a question may have been
    // taken for that niche by mistake. It is asked, and it is not left alone.
    let unproven = ask().await;
    let asked = nodos(&unproven["tissue"]["proposers"]);
    assert!(
        asked.contains(&"coder") && asked.len() > 1,
        "LEFT ALONE UNCHECKED: a specialist nobody checked answered by itself: {unproven}"
    );
    // Ten of its answers to questions of its niche are checked: all right.
    for _ in 0..10 {
        let (estado, valor) = completar(
            nodo.ingress,
            &serde_json::json!({
                "prompt": "Write a python function that returns one.",
                "referencia": "def f(): return 1",
            }),
            PLAZO,
        )
        .await
        .expect("the tissue answers");
        assert_eq!(estado, 200, "{valor}");
    }
    let before = other.cuerpos("/v1/completions").len();
    let valor = ask().await;
    let tejido = &valor["tissue"];
    assert_eq!(
        nodos(&tejido["proposers"]),
        vec!["coder"],
        "ALL ASKED: the question needed its specialist, not every cell: {valor}"
    );
    assert_eq!(tejido["held_back"], serde_json::json!(2), "{valor}");
    assert_eq!(tejido["niche_by"], serde_json::json!("words"), "{valor}");
    assert_eq!(tejido["generations"], serde_json::json!(1), "{valor}");
    assert_eq!(
        valor["text"],
        serde_json::json!("def f(): return 1"),
        "{valor}"
    );
    assert_eq!(
        other.cuerpos("/v1/completions").len(),
        before,
        "the generalist was not needed and was not asked"
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn one_cell_of_each_voice_proposes_and_the_kin_waits_until_they_disagree() {
    // Two cells that serve the same model are the same weights: one voice.
    let big = servidor_falso_que_contesta("big", false, "12".to_owned()).await;
    let small = servidor_falso_que_contesta("small", false, "15".to_owned()).await;
    let other = servidor_falso_que_contesta("other", false, "15".to_owned()).await;
    // The local cell is the reserve: the three generalists are the ones that count.
    let nodo = arrancar(
        "cell-a",
        "model-a",
        &[
            "--tissue",
            "choose",
            "--role",
            "reserve",
            "--ingress-seed",
            &format!("big=http://{},llama-3.2-3b", big.direccion),
            "--ingress-seed",
            &format!("small=http://{},llama-3.2-3b", small.direccion),
            "--ingress-seed",
            &format!("other=http://{},qwen2.5-3b", other.direccion),
        ],
        &[],
    )
    .await;
    let asked = |fake: &ServidorFalso| fake.cuerpos("/v1/completions").len();
    let (estado, valor) = completar(
        nodo.ingress,
        &serde_json::json!({ "prompt": "How many?" }),
        PLAZO,
    )
    .await
    .expect("the tissue answers");
    assert_eq!(estado, 200, "{valor}");
    let tejido = &valor["tissue"];
    // One llama and the qwen were activated; the second llama was held. They disagreed, so the
    // held cells were called: the second llama sided with the qwen.
    assert_eq!(asked(&other), 1, "{valor}");
    assert_eq!(
        asked(&big) + asked(&small),
        2,
        "both llamas end up asked: {valor}"
    );
    assert!(tejido["held_back"].as_u64() >= Some(1), "{valor}");

    // When the two activated cells agree, the kin is never asked.
    // Of the two llamas the first in order (`kin`) is activated; the other would disagree.
    let same = servidor_falso_que_contesta("same", false, "12".to_owned()).await;
    let agree = servidor_falso_que_contesta("agree", false, "15".to_owned()).await;
    let kin = servidor_falso_que_contesta("kin", false, "15".to_owned()).await;
    let otro_nodo = arrancar(
        "cell-z",
        "model-z",
        &[
            "--tissue",
            "choose",
            "--role",
            "reserve",
            "--ingress-seed",
            &format!("same=http://{},llama-3.2-3b", same.direccion),
            "--ingress-seed",
            &format!("kin=http://{},llama-3.2-3b", kin.direccion),
            "--ingress-seed",
            &format!("agree=http://{},qwen2.5-3b", agree.direccion),
        ],
        &[],
    )
    .await;
    let (estado, valor) = completar(
        otro_nodo.ingress,
        &serde_json::json!({ "prompt": "How many?" }),
        PLAZO,
    )
    .await
    .expect("the tissue answers");
    assert_eq!(estado, 200, "{valor}");
    assert_eq!(valor["text"], serde_json::json!("15"), "{valor}");
    assert_eq!(
        valor["tissue"]["generations"],
        serde_json::json!(2),
        "{valor}"
    );
    assert_eq!(
        asked(&same) + asked(&kin),
        1,
        "DUPLICATED: two cells of one voice were asked a question two voices settled: {valor}"
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_cell_seen_to_add_nothing_is_not_asked_to_settle_what_the_others_disagree_on() {
    let first = servidor_falso_que_contesta("first", false, "12".to_owned()).await;
    let second = servidor_falso_que_contesta("second", false, "15".to_owned()).await;
    let weak = servidor_falso_que_contesta("weak", false, "99".to_owned()).await;
    let nodo = arrancar(
        "cell-a",
        "model-a",
        &[
            "--tissue",
            "choose",
            "--role",
            "reserve",
            "--ingress-seed",
            &format!("first=http://{},alpha", first.direccion),
            "--ingress-seed",
            &format!("second=http://{},beta", second.direccion),
            "--ingress-seed",
            &format!("weak=http://{},gamma", weak.direccion),
        ],
        &[],
    )
    .await;
    let asked = |fake: &ServidorFalso| fake.cuerpos("/v1/completions").len();
    // What the caller knows: twelve sixteen times, fifteen fourteen times. `weak` is right in
    // none, and so in none of the fourteen where `first` is wrong: enough to show it.
    for reference in std::iter::repeat_n("12", 16).chain(std::iter::repeat_n("15", 14)) {
        let (estado, valor) = completar(
            nodo.ingress,
            &serde_json::json!({ "prompt": "How many?", "referencia": reference }),
            PLAZO,
        )
        .await
        .expect("the tissue answers");
        assert_eq!(estado, 200, "{valor}");
    }
    assert_eq!(asked(&weak), 30, "an examination asks every cell");
    // Asked with nothing to check against: the two that count disagree, and the cell seen to
    // add nothing is not called to settle it.
    let (estado, valor) = completar(
        nodo.ingress,
        &serde_json::json!({ "prompt": "How many?" }),
        PLAZO,
    )
    .await
    .expect("the tissue answers");
    assert_eq!(estado, 200, "{valor}");
    assert_eq!(asked(&first), 31, "{valor}");
    assert_eq!(asked(&second), 31, "{valor}");
    assert_eq!(
        asked(&weak),
        30,
        "CALLED FOR NOTHING: a cell seen to add nothing was asked to settle it: {valor}"
    );
    assert!(
        valor["text"]
            .as_str()
            .is_some_and(|text| text == "12" || text == "15"),
        "{valor}"
    );
}

/// A fake cell that proposes `own` and, shown what the others concluded, comes over to
/// `other` when the question says it is easy for the other cell (`gives_in_on`), and keeps
/// its own answer otherwise.
async fn cell_that_gives_in(
    own: &'static str,
    other: &'static str,
    gives_in_on: &'static str,
) -> ServidorFalso {
    bis_comun::servidor_falso_programable(
        false,
        std::sync::Arc::new(move |_, body| {
            let text = if body.contains("Candidate") && body.contains(gives_in_on) {
                other
            } else {
                own
            };
            serde_json::json!({
                "text": text, "backend": "mock", "model_id": "m", "served_by": "peer",
                "served_by_local": true, "mode": "normal", "expert": "peer",
                "estimated_latency_ms": 1.0, "latency_ms": 1.0, "tokens": 1,
                "forwarded": false, "routing_note": "fake",
            })
        }),
    )
    .await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn the_cell_the_other_comes_over_to_is_the_one_taken_when_they_do_not_agree() {
    // `b` says 12 and `c` says 15, always. Looking again, `c` comes over to 12 on the
    // questions marked for `b`, `b` to 15 on those marked for `c`, and on the others neither
    // moves.
    let b = cell_that_gives_in("12", "15", "(c knows)").await;
    let c = cell_that_gives_in("15", "12", "(b knows)").await;
    let nodo = arrancar(
        "cell-a",
        "model-a",
        &[
            "--tissue-classify",
            "words",
            "--tissue",
            "reconcile",
            "--role",
            "specialist:creative",
            "--ingress-seed",
            &format!("b=http://{},llama-3.2-3b", b.direccion),
            "--ingress-seed",
            &format!("c=http://{},qwen2.5-3b", c.direccion),
        ],
        &[],
    )
    .await;
    let ask = |prompt: &'static str| async move {
        let (estado, valor) = completar(
            nodo.ingress,
            &serde_json::json!({ "prompt": prompt }),
            PLAZO,
        )
        .await
        .expect("the tissue answers");
        assert_eq!(estado, 200, "{valor}");
        valor
    };
    // Nothing is known of either: they do not agree and the tissue takes one.
    let before = ask("How many?").await;
    assert_eq!(
        before["tissue"]["composition"],
        serde_json::json!("chosen"),
        "{before}"
    );
    let taken = before["text"].as_str().expect("an answer").to_owned();
    // The cell that was not taken is then seen to be the one the other comes over to.
    let (other, marked, knows) = if taken == "12" {
        ("15", "How many? (c knows)", "c")
    } else {
        ("12", "How many? (b knows)", "b")
    };
    for _ in 0..5 {
        let agreed = ask(marked).await;
        assert_eq!(
            agreed["tissue"]["composition"],
            serde_json::json!("reconciled"),
            "{agreed}"
        );
        assert_eq!(agreed["text"], serde_json::json!(other), "{agreed}");
    }
    let (_, informe) = salud(nodo.ingress, PLAZO).await.expect("/health");
    let yields = informe["tissue"]["composition"]["yields"]
        .as_array()
        .expect("the node says who came over to whom");
    assert_eq!(yields.len(), 1, "{informe}");
    assert_eq!(
        yields[0]["second_kept_and_first_came_over"]
            .as_u64()
            .unwrap_or(0)
            + yields[0]["first_kept_and_second_came_over"]
                .as_u64()
                .unwrap_or(0),
        5,
        "{informe}"
    );
    // Asked again what they do not agree on: the answer of the cell the other came over to.
    let after = ask("How many?").await;
    assert_eq!(
        after["tissue"]["composition"],
        serde_json::json!("chosen"),
        "{after}"
    );
    assert_eq!(
        after["text"],
        serde_json::json!(other),
        "NOT LEARNT: five times one cell came over to the other, and the tissue still takes the \
         answer of the one that came over: {after}"
    );
    assert_eq!(
        after["tissue"]["left_the_best_for"],
        serde_json::json!(knows),
        "{after}"
    );
}

/// A Python to run a program with: the one of the tree's environment, or the one on the path.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_coming_over_to_an_answer_known_to_be_wrong_is_not_evidence_for_who_kept_it() {
    // `b` says 12 and `c` says 15; looking again, `c` comes over to 12.
    let b = cell_that_gives_in("12", "15", "(c knows)").await;
    let c = cell_that_gives_in("15", "12", "(b knows)").await;
    let nodo = arrancar(
        "cell-a",
        "model-a",
        &[
            "--tissue-classify",
            "words",
            "--tissue",
            "reconcile",
            "--role",
            "specialist:creative",
            "--ingress-seed",
            &format!("b=http://{},llama-3.2-3b", b.direccion),
            "--ingress-seed",
            &format!("c=http://{},qwen2.5-3b", c.direccion),
        ],
        &[],
    )
    .await;
    let ask = |reference: &'static str| async move {
        let (estado, valor) = completar(
            nodo.ingress,
            &serde_json::json!({ "prompt": "How many? (b knows)", "referencia": reference }),
            PLAZO,
        )
        .await
        .expect("the tissue answers");
        assert_eq!(estado, 200, "{valor}");
        assert_eq!(valor["text"], serde_json::json!("12"), "{valor}");
    };
    let came_over = || async {
        let (_, informe) = salud(nodo.ingress, PLAZO).await.expect("/health");
        informe["tissue"]["composition"]["yields"]
            .as_array()
            .map_or(0, |rows| {
                rows.iter()
                    .map(|row| {
                        row["second_kept_and_first_came_over"].as_u64().unwrap_or(0)
                            + row["first_kept_and_second_came_over"].as_u64().unwrap_or(0)
                    })
                    .sum::<u64>()
            })
    };
    // The caller knows the answer is 99: they agree on 12, and nothing is learnt of who to
    // trust from one of them having led the other there.
    for _ in 0..3 {
        ask("99").await;
    }
    assert_eq!(came_over().await, 0);
    // Where what they agree on is right, it counts as it did.
    ask("12").await;
    assert_eq!(came_over().await, 1);
    drop((b, c));
}

/// With three cells, the one that answered the second time and kept apart did not come over
/// to anybody.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_cell_that_looked_again_and_kept_apart_is_not_counted_as_having_come_over() {
    // `b` says 12, `c` says 15 and `d` says 20; looking again, `c` comes over to 12 and `d`
    // still says 20.
    let b = cell_that_gives_in("12", "15", "(nobody knows)").await;
    let c = cell_that_gives_in("15", "12", "(b knows)").await;
    let d = cell_that_gives_in("20", "12", "(nobody knows)").await;
    let nodo = arrancar(
        "cell-a",
        "model-a",
        &[
            "--tissue-classify",
            "words",
            "--tissue",
            "reconcile",
            "--role",
            "specialist:creative",
            "--ingress-seed",
            &format!("b=http://{},llama-3.2-3b", b.direccion),
            "--ingress-seed",
            &format!("c=http://{},qwen2.5-3b", c.direccion),
            "--ingress-seed",
            &format!("d=http://{},phi-3.5-mini", d.direccion),
        ],
        &[],
    )
    .await;
    let (estado, valor) = completar(
        nodo.ingress,
        &serde_json::json!({ "prompt": "How many? (b knows)" }),
        PLAZO,
    )
    .await
    .expect("the tissue answers");
    assert_eq!(estado, 200, "{valor}");
    assert_eq!(valor["text"], serde_json::json!("12"), "{valor}");
    assert_eq!(
        valor["tissue"]["composition"],
        serde_json::json!("reconciled"),
        "{valor}"
    );
    let (_, informe) = salud(nodo.ingress, PLAZO).await.expect("/health");
    let rows = informe["tissue"]["composition"]["yields"]
        .as_array()
        .cloned()
        .unwrap_or_default();
    let with = |node: &str| {
        rows.iter()
            .filter(|row| row["first"] == node || row["second"] == node)
            .map(|row| {
                row["second_kept_and_first_came_over"].as_u64().unwrap_or(0)
                    + row["first_kept_and_second_came_over"].as_u64().unwrap_or(0)
            })
            .sum::<u64>()
    };
    assert_eq!(with("c"), 1, "c came over to b: {rows:?}");
    assert_eq!(
        with("d"),
        0,
        "d kept apart and came over to nobody: {rows:?}"
    );
    drop((b, c, d));
}

fn a_python() -> String {
    let root = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../../..");
    for candidate in [".venv/Scripts/python.exe", ".venv/bin/python"] {
        let found = root.join(candidate);
        if found.is_file() {
            return found.display().to_string();
        }
    }
    if cfg!(windows) { "python" } else { "python3" }.to_owned()
}

/// A fake cell that always concludes `own`, and, asked for a program, writes `program`.
async fn cell_that_writes(own: &'static str, program: &'static str) -> ServidorFalso {
    bis_comun::servidor_falso_programable(
        false,
        std::sync::Arc::new(move |_, body| {
            let text = if body.contains("Write a Python program") {
                program
            } else {
                own
            };
            serde_json::json!({
                "text": text, "backend": "mock", "model_id": "m", "served_by": "peer",
                "served_by_local": true, "mode": "normal", "expert": "peer",
                "estimated_latency_ms": 1.0, "latency_ms": 1.0, "tokens": 1,
                "forwarded": false, "routing_note": "fake",
            })
        }),
    )
    .await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn where_two_cells_do_not_agree_a_program_is_run_and_picks_between_them() {
    // `b` says 12 and `c` says 15, the first time and the second. Asked for a program, either
    // writes one that prints fifteen; a third pair writes one that opens a file.
    let program = "Here it is:\n```python\nprint(3 * 5)\n```";
    let start = |program: &'static str, compute: bool| async move {
        let b = cell_that_writes("12", program).await;
        let c = cell_that_writes("15", program).await;
        let python = a_python();
        let mut arguments = vec![
            "--tissue-classify".to_owned(),
            "words".to_owned(),
            "--tissue".to_owned(),
            "reconcile".to_owned(),
            "--role".to_owned(),
            "specialist:creative".to_owned(),
            "--ingress-seed".to_owned(),
            format!("b=http://{},llama-3.2-3b", b.direccion),
            "--ingress-seed".to_owned(),
            format!("c=http://{},qwen2.5-3b", c.direccion),
        ];
        if compute {
            arguments.extend(["--tissue-compute".to_owned(), python]);
        }
        let borrowed: Vec<&str> = arguments.iter().map(String::as_str).collect();
        let nodo = arrancar("cell-a", "model-a", &borrowed, &[]).await;
        let (estado, valor) = completar(
            nodo.ingress,
            &serde_json::json!({ "prompt": "How many?" }),
            PLAZO,
        )
        .await
        .expect("the tissue answers");
        assert_eq!(estado, 200, "{valor}");
        (valor, nodo, b, c)
    };

    // Without a Python nothing is asked for and nothing is run: one answer is taken.
    let (plain, _nodo, b, _c) = start(program, false).await;
    assert_eq!(
        plain["tissue"]["composition"],
        serde_json::json!("chosen"),
        "{plain}"
    );
    assert_eq!(
        plain["tissue"]["computed"],
        serde_json::Value::Null,
        "{plain}"
    );
    assert!(
        b.cuerpos("/v1/completions")
            .iter()
            .all(|body| !body.to_string().contains("Write a Python program")),
        "ASKED FOR NOTHING: a program was asked for on a node that runs none"
    );

    // With one: the program prints fifteen, and fifteen is the answer of one cell only.
    let (computed, nodo, _b, _c) = start(program, true).await;
    assert_eq!(
        computed["tissue"]["composition"],
        serde_json::json!("computed"),
        "NOT RUN: two cells did not agree, a Python was given, and one answer was taken by record: {computed}"
    );
    assert_eq!(computed["text"], serde_json::json!("15"), "{computed}");
    assert_eq!(
        computed["tissue"]["computed"]["printed"],
        serde_json::json!("15"),
        "{computed}"
    );
    assert_eq!(
        computed["tissue"]["generations"],
        serde_json::json!(5),
        "two proposals, two second looks and one program: {computed}"
    );
    let (_, informe) = salud(nodo.ingress, PLAZO).await.expect("/health");
    assert_eq!(
        informe["tissue"]["composition"]["ledger"]["computed"],
        serde_json::json!(1),
        "{informe}"
    );

    // A program that does more than compute is refused, and the tissue goes on as it would.
    let (refused, _nodo, _b, _c) =
        start("```python\nprint(open('secret').read())\n```", true).await;
    assert_eq!(
        refused["tissue"]["composition"],
        serde_json::json!("chosen"),
        "{refused}"
    );
    assert!(
        refused["tissue"]["computed"]["why_not"]
            .as_str()
            .is_some_and(|why| why.contains("refused")),
        "{refused}"
    );

    // A cell that writes its answer into a program checks nothing: it is refused, and the
    // other cell is asked. Its program computes fifteen.
    {
        let b = cell_that_writes("12", "print(12)").await;
        let c = cell_that_writes(
            "15",
            "```python
print(3 * 5)
```",
        )
        .await;
        let python = a_python();
        let seeds = [
            format!("b=http://{},llama-3.2-3b", b.direccion),
            format!("c=http://{},qwen2.5-3b", c.direccion),
        ];
        let nodo = arrancar(
            "cell-a",
            "model-a",
            &[
                "--tissue-classify",
                "words",
                "--tissue",
                "reconcile",
                "--role",
                "specialist:creative",
                "--ingress-seed",
                &seeds[0],
                "--ingress-seed",
                &seeds[1],
                "--tissue-compute",
                &python,
            ],
            &[],
        )
        .await;
        let (estado, second) = completar(
            nodo.ingress,
            &serde_json::json!({ "prompt": "How many?" }),
            PLAZO,
        )
        .await
        .expect("the tissue answers");
        assert_eq!(estado, 200, "{second}");
        assert_eq!(
            second["tissue"]["composition"],
            serde_json::json!("computed"),
            "NOT ASKED OF THE OTHER: the first cell wrote no program that ran: {second}"
        );
        assert_eq!(second["text"], serde_json::json!("15"), "{second}");
        assert_eq!(
            second["tissue"]["computed"]["asked"],
            serde_json::json!(2),
            "{second}"
        );
        // Asked again, the cell whose program came to something is asked first, and alone.
        let (_, again) = completar(
            nodo.ingress,
            &serde_json::json!({ "prompt": "How many, then?" }),
            PLAZO,
        )
        .await
        .expect("the tissue answers");
        assert_eq!(
            again["tissue"]["computed"]["asked"],
            serde_json::json!(1),
            "NOT LEARNT: the cell whose program was refused was asked first again: {again}"
        );
        let (_, informe) = salud(nodo.ingress, PLAZO).await.expect("/health");
        assert_eq!(
            informe["tissue"]["composition"]["programs"]
                .as_array()
                .map(Vec::len),
            Some(2),
            "{informe}"
        );
    }

    // And one that prints what neither cell said changes nothing.
    let (neither, _nodo, _b, _c) = start("print(9 * 11)", true).await;
    assert_eq!(
        neither["tissue"]["composition"],
        serde_json::json!("chosen"),
        "{neither}"
    );
    assert_eq!(
        neither["tissue"]["computed"]["printed"],
        serde_json::json!("99"),
        "{neither}"
    );
}

/// A fake cell that proposes `first`, and, shown what the others concluded, writes `then`.
async fn cell_that_reconsiders(first: &'static str, then: &'static str) -> ServidorFalso {
    bis_comun::servidor_falso_programable(
        false,
        std::sync::Arc::new(move |_, body| {
            let text = if body.contains("Candidate") {
                then
            } else {
                first
            };
            serde_json::json!({
                "text": text, "backend": "mock", "model_id": "m", "served_by": "peer",
                "served_by_local": true, "mode": "normal", "expert": "peer",
                "estimated_latency_ms": 1.0, "latency_ms": 1.0, "tokens": 1,
                "forwarded": false, "routing_note": "fake",
            })
        }),
    )
    .await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn cells_that_disagree_see_each_others_conclusions_and_come_to_agree() {
    // `b` says 12 and `c` says 15. Shown both, `b` finds its slip and both conclude 15.
    let b = cell_that_reconsiders(
        "12",
        "I had dropped a term.
Answer: 15",
    )
    .await;
    let c = cell_that_reconsiders(
        "15",
        "Checked both.
Answer: 15",
    )
    .await;
    let arrancar_con = |modo: &'static str| {
        let semilla_b = format!("b=http://{},llama-3.2-3b", b.direccion);
        let semilla_c = format!("c=http://{},qwen2.5-3b", c.direccion);
        async move {
            arrancar(
                "cell-a",
                "model-a",
                &[
                    "--tissue-classify",
                    "words",
                    "--tissue",
                    modo,
                    "--role",
                    "specialist:creative",
                    "--ingress-seed",
                    &semilla_b,
                    "--ingress-seed",
                    &semilla_c,
                ],
                &[],
            )
            .await
        }
    };
    let nodo = arrancar_con("reconcile").await;
    let (estado, valor) = completar(
        nodo.ingress,
        &serde_json::json!({ "prompt": "How many?" }),
        PLAZO,
    )
    .await
    .expect("the tissue answers");
    assert_eq!(estado, 200, "{valor}");
    assert_eq!(
        valor["tissue"]["composition"],
        serde_json::json!("reconciled"),
        "TOSSED A COIN: two cells that would have agreed on a second look were not given one: {valor}"
    );
    assert_eq!(valor["text"], serde_json::json!("15"), "{valor}");
    let again = valor["tissue"]["looked_again"]
        .as_array()
        .expect("the reply says who looked again");
    assert_eq!(again.len(), 2, "{valor}");
    assert!(
        again
            .iter()
            .all(|cell| cell["answered"] == serde_json::json!(true)
                && cell["group"] == serde_json::json!(0)),
        "NOT SAID: both cells came to the same second conclusion and the reply hides it: {valor}"
    );
    assert_eq!(
        valor["tissue"]["generations"],
        serde_json::json!(4),
        "two proposals and two second looks: {valor}"
    );
    let (_, informe) = salud(nodo.ingress, PLAZO).await.expect("/health");
    assert_eq!(
        informe["tissue"]["composition"]["ledger"]["reconciled"],
        serde_json::json!(1),
        "{informe}"
    );
    drop(nodo);

    // Cells that still disagree after the second look: the tissue chooses, as before.
    let stubborn_b = cell_that_reconsiders("12", "Answer: 12").await;
    let stubborn_c = cell_that_reconsiders("15", "Answer: 15").await;
    let otro = arrancar(
        "cell-z",
        "model-z",
        &[
            "--tissue-classify",
            "words",
            "--tissue",
            "reconcile",
            "--role",
            "specialist:creative",
            "--ingress-seed",
            &format!("b=http://{},llama-3.2-3b", stubborn_b.direccion),
            "--ingress-seed",
            &format!("c=http://{},qwen2.5-3b", stubborn_c.direccion),
        ],
        &[],
    )
    .await;
    let (estado, valor) = completar(
        otro.ingress,
        &serde_json::json!({ "prompt": "How many?" }),
        PLAZO,
    )
    .await
    .expect("the tissue answers");
    assert_eq!(estado, 200, "{valor}");
    assert_eq!(
        valor["tissue"]["composition"],
        serde_json::json!("chosen"),
        "{valor}"
    );
    assert_eq!(
        valor["tissue"]["generations"],
        serde_json::json!(4),
        "{valor}"
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn what_two_nodes_say_to_each_other_crosses_the_network_packed() {
    // Two real nodes. `near` is the door; it knows `far` by its address alone, reads its
    // `/health` when it meets it, and finds there that `far` unpacks.
    let far = arrancar("far", "model-b", &["--role", "multipotential"], &[]).await;
    let seed = format!("http://{}", far.ingress);
    let near = arrancar(
        "near",
        "model-a",
        &[
            "--tissue",
            "choose",
            "--tissue-activate",
            "all",
            "--role",
            "multipotential",
            "--ingress-seed",
            &seed,
        ],
        &[],
    )
    .await;
    // A question the size of a second look: every cell's working, a few thousand characters.
    let question = format!(
        "Several assistants answered. {}How many?",
        "First the list is filtered and the even numbers are kept; then they are added. "
            .repeat(40)
    );
    let mut informe = serde_json::Value::Null;
    let mut answered = serde_json::Value::Null;
    for _ in 0..100 {
        let (estado, valor) = completar(
            near.ingress,
            &serde_json::json!({ "prompt": question }),
            PLAZO,
        )
        .await
        .expect("the tissue answers");
        assert_eq!(estado, 200, "{valor}");
        informe = salud(near.ingress, PLAZO).await.expect("/health").1;
        if informe["between_nodes"]["bodies_packed"]
            .as_u64()
            .is_some_and(|count| count > 0)
        {
            answered = valor;
            break;
        }
        tokio::time::sleep(Duration::from_millis(50)).await;
    }
    let before = informe["between_nodes"]["bytes_before"]
        .as_u64()
        .unwrap_or(0);
    let sent = informe["between_nodes"]["bytes_sent"].as_u64().unwrap_or(0);
    assert!(
        before > 0 && sent * 3 < before,
        "SENT WHOLE: a question of {} bytes crossed to a node that unpacks as {sent} of {before}: {informe}",
        question.len()
    );
    // And what crossed packed was understood: the far cell proposed, like any other.
    let far_answered = answered["tissue"]["proposers"]
        .as_array()
        .is_some_and(|cells| {
            cells
                .iter()
                .any(|cell| cell["node"] == "far" && cell["answered"] == serde_json::json!(true))
        });
    assert!(
        far_answered,
        "NOT UNDERSTOOD: the far cell did not answer what was sent to it packed: {answered}"
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn two_cells_that_do_not_know_do_not_outvote_the_one_that_does() {
    // Two model families shrug and a third knows. Before, the two shrugs were two voices behind
    // one answer and settled it.
    let shrug = servidor_falso_que_contesta("b", false, "Unknown".to_owned()).await;
    let other = servidor_falso_que_contesta(
        "c",
        false,
        "It is not specified in the question.".to_owned(),
    )
    .await;
    let knows =
        servidor_falso_que_contesta("d", false, "The valve is set to 4013.".to_owned()).await;
    let nodo = arrancar(
        "cell-a",
        "model-a",
        &[
            "--tissue",
            "choose",
            "--tissue-activate",
            "all",
            "--role",
            "specialist:creative",
            "--ingress-seed",
            &format!("b=http://{},llama-3.2-3b", shrug.direccion),
            "--ingress-seed",
            &format!("c=http://{},qwen2.5-3b", other.direccion),
            "--ingress-seed",
            &format!("d=http://{},granite-3.0-3b", knows.direccion),
        ],
        &[],
    )
    .await;
    let (estado, valor) = completar(
        nodo.ingress,
        &serde_json::json!({ "prompt": "Which pressure is the valve set to?" }),
        PLAZO,
    )
    .await
    .expect("the tissue answers");
    assert_eq!(estado, 200, "{valor}");
    assert_eq!(
        valor["text"],
        serde_json::json!("The valve is set to 4013."),
        "OUTVOTED BY A SHRUG: the cell that knew lost to two that said they did not: {valor}"
    );
    assert_eq!(
        nodos(&valor["tissue"]["proposers"]).len(),
        3,
        "every cell was asked: {valor}"
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn the_record_is_kept_by_kind_and_each_cell_is_believed_where_it_is_strong() {
    // Two cells that never agree: `b` always says 12 and `c` always says 15. On sequences the
    // right answer is 12, on ordering it is 15: each cell is right on one kind of question and
    // wrong on the other, and over everything they are level.
    let twelve = servidor_falso_que_contesta("b", false, "12".to_owned()).await;
    let fifteen = servidor_falso_que_contesta("c", false, "15".to_owned()).await;
    let nodo = arrancar(
        "cell-a",
        "model-a",
        &[
            "--tissue",
            "choose",
            "--role",
            "specialist:creative",
            "--ingress-seed",
            &format!("b=http://{},llama-3.2-3b", twelve.direccion),
            "--ingress-seed",
            &format!("c=http://{},qwen2.5-3b", fifteen.direccion),
        ],
        &[],
    )
    .await;
    let sequence = "What is the next term of the sequence 3, 6, 9?";
    let ordering = "Sort these numbers in ascending order and give the largest.";
    for _ in 0..10 {
        for (question, answer) in [(sequence, "12"), (ordering, "15")] {
            let (estado, valor) = completar(
                nodo.ingress,
                &serde_json::json!({ "prompt": question, "referencia": answer }),
                PLAZO,
            )
            .await
            .expect("the tissue answers");
            assert_eq!(estado, 200, "{valor}");
        }
    }
    // Asked other questions of each kind, with nobody saying what is right.
    for (question, expected, kind) in [
        (
            "Continue the pattern: what term follows in the series 5, 10, 15?",
            "12",
            "kind:sequence",
        ),
        (
            "Arrange 4, 9, 2 in descending order: which is the smallest?",
            "15",
            "kind:ordering",
        ),
    ] {
        let (estado, valor) = completar(
            nodo.ingress,
            &serde_json::json!({ "prompt": question }),
            PLAZO,
        )
        .await
        .expect("the tissue answers");
        assert_eq!(estado, 200, "{valor}");
        assert_eq!(valor["tissue"]["kind"], serde_json::json!(kind), "{valor}");
        assert_eq!(
            valor["text"],
            serde_json::json!(expected),
            "ONE FIGURE A CELL: the tissue did not believe the cell that is strong at this kind \
             of question: {valor}"
        );
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_conversation_goes_back_to_the_same_cell_of_its_family() {
    // Two equal cells of one family. Only one of them is asked a question; which one is the
    // same for every question of a conversation.
    let first = servidor_falso_que_contesta("b", false, "12".to_owned()).await;
    let second = servidor_falso_que_contesta("c", false, "12".to_owned()).await;
    let nodo = arrancar(
        "cell-a",
        "model-a",
        &[
            "--tissue",
            "choose",
            "--tissue-min-cells",
            "1",
            "--role",
            "specialist:creative",
            "--ingress-seed",
            &format!("b=http://{},llama-3.2-3b", first.direccion),
            "--ingress-seed",
            &format!("c=http://{},llama-3.2-3b", second.direccion),
        ],
        &[],
    )
    .await;
    let asked_of = |conversation: String| async move {
        let (estado, valor) = completar(
            nodo.ingress,
            &serde_json::json!({ "prompt": "How many?", "session": conversation }),
            PLAZO,
        )
        .await
        .expect("the tissue answers");
        assert_eq!(estado, 200, "{valor}");
        let cells = nodos(&valor["tissue"]["proposers"])
            .into_iter()
            .map(str::to_owned)
            .collect::<Vec<_>>();
        assert_eq!(cells.len(), 1, "one cell of the family is asked: {valor}");
        cells[0].clone()
    };
    let mut seen = std::collections::BTreeSet::new();
    for n in 0..12 {
        let conversation = format!("conversation-{n}");
        let cell = asked_of(conversation.clone()).await;
        for _ in 0..2 {
            assert_eq!(
                asked_of(conversation.clone()).await,
                cell,
                "ANOTHER CELL: a conversation was moved to a cell that has to read it all again"
            );
        }
        seen.insert(cell);
    }
    assert_eq!(
        seen.len(),
        2,
        "the conversations are shared out between the two cells: {seen:?}"
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_calibrated_confidence_makes_a_cell_that_sounds_sure_doubt() {
    // Three cells that all sound very sure. Without a curve none of them doubts. The curve,
    // fitted on checked answers, says that answers given with that confidence are wrong four
    // times in five: the cell that was asked alone is not left alone.
    let b = cell_that_is_sure("41", 0.95).await;
    let c = cell_that_is_sure("42", 0.95).await;
    let d = cell_that_is_sure("42", 0.95).await;
    let curve = std::env::temp_dir().join(format!("hecate-curve-{}.json", std::process::id()));
    std::fs::write(
        &curve,
        r#"{"tramos": [[0.0, 0.9], [0.5, 0.8]], "procedencia": "a test"}"#,
    )
    .expect("the curve is written");
    let nodo = arrancar(
        "cell-a",
        "model-a",
        &[
            "--tissue",
            "choose",
            "--tissue-spread-after",
            "0",
            "--tissue-calibration",
            &curve.display().to_string(),
            "--tissue-doubt-asks",
            "held",
            "--role",
            "specialist:creative",
            "--ingress-seed",
            &format!("b=http://{},llama-3.2-3b", b.direccion),
            "--ingress-seed",
            &format!("c=http://{},qwen2.5-3b", c.direccion),
            "--ingress-seed",
            &format!("d=http://{},phi-3.5-mini", d.direccion),
        ],
        &[],
    )
    .await;
    for _ in 0..3 {
        let (estado, valor) = completar(
            nodo.ingress,
            &serde_json::json!({ "prompt": "How many?" }),
            PLAZO,
        )
        .await
        .expect("the tissue answers");
        assert_eq!(estado, 200, "{valor}");
        assert_eq!(
            valor["tissue"]["doubted"],
            serde_json::json!(true),
            "TAKEN AT ITS WORD: a confidence the curve holds wrong four times in five was \
             believed: {valor}"
        );
        assert_eq!(valor["text"], serde_json::json!("42"), "{valor}");
    }
    let _ = std::fs::remove_file(&curve);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_cell_that_keeps_failing_is_asked_last_until_it_answers() {
    // `gone` is not there. Asked three times and failing three times, it is down: the fourth
    // question is not put to it first, and the tissue says which cell is down.
    let stands = servidor_falso_que_contesta("c", false, "42".to_owned()).await;
    let spare = servidor_falso_que_contesta("spare", false, "42".to_owned()).await;
    let nodo = arrancar(
        "cell-a",
        "model-a",
        &[
            "--tissue-activate",
            "all",
            "--tissue",
            "choose",
            "--role",
            "specialist:creative",
            "--ingress-seed",
            "gone=http://127.0.0.1:1,llama-gone",
            "--ingress-seed",
            &format!("c=http://{},qwen2.5-3b", stands.direccion),
            "--ingress-seed",
            &format!("spare=http://{},phi-3.5-mini,role:reserve", spare.direccion),
        ],
        &[],
    )
    .await;
    let ask = || async {
        let (estado, valor) = completar(
            nodo.ingress,
            &serde_json::json!({ "prompt": "Answer?" }),
            PLAZO,
        )
        .await
        .expect("the tissue answers");
        assert_eq!(estado, 200, "{valor}");
        valor
    };
    for _ in 0..3 {
        let valor = ask().await;
        assert!(
            nodos(&valor["tissue"]["proposers"]).contains(&"gone"),
            "a cell is asked until it has failed enough to be called down: {valor}"
        );
    }
    let (_, informe) = salud(nodo.ingress, PLAZO).await.expect("/health");
    assert_eq!(
        informe["tissue"]["composition"]["down"],
        serde_json::json!(["gone"]),
        "{informe}"
    );
    let valor = ask().await;
    assert!(
        !nodos(&valor["tissue"]["proposers"]).contains(&"gone"),
        "ASKED AGAIN AND AGAIN: a cell that failed three times in a row was put the next \
         question first: {valor}"
    );
    assert_eq!(valor["text"], serde_json::json!("42"), "{valor}");
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn the_best_cell_is_left_for_another_only_with_evidence_head_to_head() {
    // Two cells that never agree. Neither has been checked enough for a record: the choice
    // falls on the first of them. Nine questions on which `c` was right and `b` wrong are
    // evidence, head to head, and the tissue then takes `c`'s voice.
    let twelve = servidor_falso_que_contesta("b", false, "12".to_owned()).await;
    let fifteen = servidor_falso_que_contesta("c", false, "15".to_owned()).await;
    let nodo = arrancar(
        "cell-a",
        "model-a",
        &[
            "--tissue",
            "choose",
            "--role",
            "specialist:creative",
            "--ingress-seed",
            &format!("b=http://{},llama-3.2-3b", twelve.direccion),
            "--ingress-seed",
            &format!("c=http://{},qwen2.5-3b", fifteen.direccion),
        ],
        &[],
    )
    .await;
    let ask = |reference: Option<&'static str>| async move {
        let mut body = serde_json::json!({ "prompt": "How many are there?" });
        if let Some(reference) = reference {
            body["referencia"] = serde_json::json!(reference);
        }
        let (estado, valor) = completar(nodo.ingress, &body, PLAZO)
            .await
            .expect("the tissue answers");
        assert_eq!(estado, 200, "{valor}");
        valor
    };
    let before = ask(None).await;
    assert_eq!(before["text"], serde_json::json!("12"), "{before}");
    assert!(before["tissue"]["left_the_best_for"].is_null(), "{before}");
    for _ in 0..9 {
        ask(Some("15")).await;
    }
    let after = ask(None).await;
    assert_eq!(
        after["tissue"]["left_the_best_for"],
        serde_json::json!("c"),
        "{after}"
    );
    assert_eq!(
        after["text"],
        serde_json::json!("15"),
        "NO EVIDENCE USED: nine times one cell was right where the other was wrong, and the \
         tissue still took the other's voice: {after}"
    );
}

/// Two real nodes; the far one opens its door over `link` too, the near one prefers that link.
/// A question asked at the near node reaches the far cell over the link and comes back.
async fn a_question_crosses(link: &str) {
    let far = arrancar(
        "far",
        "model-b",
        &[
            "--role",
            "multipotential",
            "--link",
            link,
            "--link-listen",
            "127.0.0.1:0",
        ],
        &[],
    )
    .await;
    let seed = format!("http://{}", far.ingress);
    let near = arrancar(
        "near",
        "model-a",
        &[
            "--tissue",
            "choose",
            "--tissue-activate",
            "all",
            "--role",
            "multipotential",
            "--prefer-link",
            link,
            "--ingress-seed",
            &seed,
        ],
        &[],
    )
    .await;
    let (_, there) = salud(far.ingress, PLAZO).await.expect("/health");
    assert_eq!(there["link"]["name"], serde_json::json!(link), "{there}");
    let mut informe = serde_json::Value::Null;
    let mut answered = serde_json::Value::Null;
    for _ in 0..100 {
        let (estado, valor) = completar(
            near.ingress,
            &serde_json::json!({ "prompt": "How many?" }),
            PLAZO,
        )
        .await
        .expect("the tissue answers");
        assert_eq!(estado, 200, "{valor}");
        informe = salud(near.ingress, PLAZO).await.expect("/health").1;
        if informe["link"]["sent"][link]
            .as_u64()
            .is_some_and(|sent| sent > 0)
        {
            answered = valor;
            break;
        }
        tokio::time::sleep(Duration::from_millis(50)).await;
    }
    assert!(
        informe["link"]["sent"][link]
            .as_u64()
            .is_some_and(|sent| sent > 0),
        "NEVER CROSSED: no question between the two cells went over the {link} link: {informe}"
    );
    let far_answered = answered["tissue"]["proposers"]
        .as_array()
        .is_some_and(|cells| {
            cells
                .iter()
                .any(|cell| cell["node"] == "far" && cell["answered"] == serde_json::json!(true))
        });
    assert!(
        far_answered,
        "LOST ON THE WAY: what crossed the {link} link in pieces did not come back whole: \
         {answered}"
    );
    let (_, there) = salud(far.ingress, PLAZO).await.expect("/health");
    assert!(
        there["link"]["served"]
            .as_u64()
            .is_some_and(|served| served > 0),
        "{there}"
    );
    assert_eq!(
        there["link"]["radio_exercised"],
        serde_json::json!(false),
        "the medium is a local socket, and it is said"
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_question_between_two_cells_crosses_a_wifi_link() {
    a_question_crosses("wifi").await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_question_between_two_cells_crosses_a_bluetooth_link() {
    a_question_crosses("bluetooth").await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_question_between_two_cells_crosses_a_mobile_link() {
    a_question_crosses("mobile").await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_question_between_two_cells_crosses_a_lora_link() {
    a_question_crosses("lora").await;
}

/// Seen in the test of coverage on nine local cells: the cell that is wrong most often answered
/// first, the cells that are usually right were busy, and the tissue stopped waiting for them
/// and returned the poor cell's answer alone. The answer of a poor cell does not start the wait
/// for a cell with a clearly better record.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn the_tissue_holds_on_for_the_cell_with_the_better_record() {
    let good = servidor_falso_que_contesta("b", false, "42".to_owned()).await;
    let poor = servidor_falso_que_contesta("c", false, "41".to_owned()).await;
    let nodo = arrancar(
        "cell-a",
        "model-a",
        &[
            "--tissue-classify",
            "words",
            "--tissue",
            "choose",
            // The least the others are waited for: well under what the good cell will take.
            "--tissue-patience-ms",
            "300",
            "--role",
            "specialist:creative",
            "--ingress-seed",
            &format!("b=http://{},llama-3.2-3b", good.direccion),
            "--ingress-seed",
            &format!("c=http://{},qwen2.5-3b", poor.direccion),
        ],
        &[],
    )
    .await;
    // The tissue learns which of the two is right: ten questions that carry their answer.
    for _ in 0..10 {
        let (estado, valor) = completar(
            nodo.ingress,
            &serde_json::json!({ "prompt": "How many?", "referencia": "42" }),
            PLAZO,
        )
        .await
        .expect("the tissue answers");
        assert_eq!(estado, 200, "{valor}");
    }
    // Now the good cell is busy: it answers seven hundred milliseconds after it is asked. The
    // poor one answers at once; three hundred milliseconds later the tissue used to go on with
    // what it had.
    good.retener();
    let ingress = nodo.ingress;
    let asked = tokio::spawn(async move {
        completar(
            ingress,
            &serde_json::json!({ "prompt": "How many?" }),
            PLAZO,
        )
        .await
    });
    tokio::time::sleep(Duration::from_millis(700)).await;
    good.soltar();
    let (estado, valor) = asked.await.expect("join").expect("the tissue answers");
    assert_eq!(estado, 200, "{valor}");
    assert_eq!(
        valor["text"],
        serde_json::json!("42"),
        "THE FASTEST, NOT THE BEST: the cell that is always wrong answered first and the tissue \
         did not wait for the one that is always right: {valor}"
    );
    assert_eq!(
        valor["tissue"]["not_waited_for"],
        serde_json::json!(0),
        "{valor}"
    );

    // It does not hold on for ever: a better cell that says nothing for three times the least
    // wait is left behind, and the tissue answers with what it has.
    good.retener();
    let started = std::time::Instant::now();
    let (estado, valor) = completar(
        nodo.ingress,
        &serde_json::json!({ "prompt": "How many?" }),
        PLAZO,
    )
    .await
    .expect("the tissue answers");
    let took = started.elapsed();
    good.soltar();
    assert_eq!(estado, 200, "{valor}");
    assert_eq!(valor["text"], serde_json::json!("41"), "{valor}");
    assert!(
        took >= Duration::from_millis(850) && took < Duration::from_secs(5),
        "it holds on three times the least wait, and no longer: {took:?}"
    );
}

/// The vision's point 3: the tissue is not a model split across machines. A cell is started
/// without a word about layers, answers at its door, and opens no worker of the pipeline of
/// earlier phases; told of layers, a node opens it as it always did.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_cell_of_the_tissue_starts_no_worker_of_the_tensor_pipeline() {
    let cell = arrancar("cell", "model-a", &[], &[]).await;
    let (estado, valor) = completar(
        cell.ingress,
        &serde_json::json!({ "prompt": "How many?" }),
        PLAZO,
    )
    .await
    .expect("the cell answers at its door");
    assert_eq!(estado, 200, "{valor}");
    assert!(
        tokio::net::TcpStream::connect(cell.listen).await.is_err(),
        "STILL A STAGE OF A SPLIT MODEL: a cell that was told nothing of a pipeline listens \
         for tensors on {}",
        cell.listen
    );
    let stage = arrancar("stage", "model-b", &["--layers", "0-5"], &[]).await;
    let mut listening = false;
    for _ in 0..100 {
        if tokio::net::TcpStream::connect(stage.listen).await.is_ok() {
            listening = true;
            break;
        }
        tokio::time::sleep(Duration::from_millis(50)).await;
    }
    assert!(listening, "a node told of layers opens its worker");
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn the_board_of_the_cell_bus_is_one_over_the_tissue() {
    // Two real nodes. `far` serves a request, so its bus has the state of its own cell on its
    // board. `near` has served nothing: what it has on its board of `far`'s cell, it took from
    // `far`.
    let far = arrancar("far", "model-b", &["--role", "multipotential"], &[]).await;
    let (estado, valor) = completar(
        far.ingress,
        &serde_json::json!({ "prompt": "How many?" }),
        PLAZO,
    )
    .await
    .expect("far answers");
    assert_eq!(estado, 200, "{valor}");
    let (_, there) = salud(far.ingress, PLAZO).await.expect("/health");
    let on_the_board = |health: &serde_json::Value, cell: &str| {
        health["bus_board"]["cells"]
            .as_array()
            .is_some_and(|cells| cells.iter().any(|entry| entry["cell"] == cell))
    };
    assert!(on_the_board(&there, "model-b"), "{there}");

    let seed = format!("http://{}", far.ingress);
    let near = arrancar(
        "near",
        "model-a",
        &[
            "--role",
            "multipotential",
            "--tissue-share-ms",
            "100",
            "--ingress-seed",
            &seed,
        ],
        &[],
    )
    .await;
    let mut here = serde_json::Value::Null;
    for _ in 0..200 {
        here = salud(near.ingress, PLAZO).await.expect("/health").1;
        if on_the_board(&here, "model-b") {
            break;
        }
        tokio::time::sleep(Duration::from_millis(50)).await;
    }
    assert!(
        on_the_board(&here, "model-b"),
        "A BOARD A PROCESS: what one node's bus knows of its cell never reached the other \
         node's: {here}"
    );
    assert!(
        here["bus_board"]["from_peers"]
            .as_u64()
            .is_some_and(|taken| taken > 0),
        "{here}"
    );
}

/// Asks the node `times` questions, one after the other, and returns the last reply.
async fn preguntar_veces(nodo: &bis_comun::Nodo, times: usize) -> serde_json::Value {
    let mut last = serde_json::Value::Null;
    for round in 0..times {
        let (estado, valor) = completar(
            nodo.ingress,
            &serde_json::json!({ "prompt": format!("How many? ({round})") }),
            Duration::from_secs(20),
        )
        .await
        .expect("the tissue answers");
        assert_eq!(estado, 200, "{valor}");
        last = valor;
    }
    last
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_round_is_not_held_for_a_cell_that_is_late_again_and_again() {
    // Two cells of two families answer at once and do not agree, so the tissue waits for the
    // third as long as it waits; the third never answers. Seen with the cell on the neural
    // processor (report 23.17): every such question waited for it, for nothing.
    let llama = servidor_falso_que_contesta("b", false, "42".to_owned()).await;
    let qwen = servidor_falso_que_contesta("c", false, "It is 41.".to_owned()).await;
    let slow = servidor_falso_que_contesta("d", true, "40".to_owned()).await;
    let nodo = arrancar(
        "cell-a",
        "model-a",
        &[
            "--tissue-classify",
            "words",
            "--tissue",
            "choose",
            "--tissue-patience-ms",
            "600",
            "--role",
            "specialist:creative",
            "--ingress-seed",
            &format!("b=http://{},llama-3.2-3b", llama.direccion),
            "--ingress-seed",
            &format!("c=http://{},qwen2.5-3b", qwen.direccion),
            "--ingress-seed",
            &format!("d=http://{},granite-3.0-3b", slow.direccion),
        ],
        &[],
    )
    .await;
    // Five rounds in which the time runs out on it.
    let started = std::time::Instant::now();
    preguntar_veces(&nodo, 5).await;
    assert!(
        started.elapsed() >= Duration::from_secs(3),
        "the first rounds wait for it: {:?}",
        started.elapsed()
    );
    // From the sixth on the round is not held for it: three rounds take less than one wait
    // and a half, where they took three. It is still asked: its answer would be used.
    let started = std::time::Instant::now();
    preguntar_veces(&nodo, 3).await;
    assert!(
        started.elapsed() < Duration::from_millis(900),
        "HELD: three rounds still waited for a cell that is never in time: {:?}",
        started.elapsed()
    );
    // The round no longer waits for it, so its last question may still be on its way.
    for _ in 0..40 {
        if slow.cuerpos("/v1/completions").len() >= 8 {
            break;
        }
        tokio::time::sleep(Duration::from_millis(50)).await;
    }
    // The round is not held for it, so its last request may still be on its way: it is
    // given a moment to arrive before it is counted.
    for _ in 0..40 {
        if slow.cuerpos("/v1/completions").len() >= 8 {
            break;
        }
        tokio::time::sleep(Duration::from_millis(50)).await;
    }
    // It is still asked once the round is not held for it. A round that ends before its
    // request has left does not send it: on a busy machine one of the last three is not
    // seen by the cell, and that is the round not waiting, not the cell left out.
    let asked = slow.cuerpos("/v1/completions").len();
    assert!(
        (6..=8).contains(&asked),
        "LEFT OUT: a cell that is late was asked {asked} times in eight rounds"
    );
    let (_, health) = salud(nodo.ingress, PLAZO).await.expect("/health");
    assert_eq!(
        health["tissue"]["composition"]["ledger"]["not_held_for_the_late"].as_u64(),
        Some(3),
        "{health}"
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_round_is_not_held_for_a_late_cell_even_when_it_is_the_only_other_family() {
    // One cell answers and the other never does. Waiting for the late one gave the same
    // answers and cost ten seconds a task (report 23.23): once it has been late five waits in
    // a row the round is not held for it. It is still asked.
    let llama = servidor_falso_que_contesta("b", false, "42".to_owned()).await;
    let slow = servidor_falso_que_contesta("d", true, "40".to_owned()).await;
    let nodo = arrancar(
        "cell-a",
        "model-a",
        &[
            "--tissue-classify",
            "words",
            "--tissue",
            "choose",
            "--tissue-patience-ms",
            "300",
            "--role",
            "specialist:creative",
            "--ingress-seed",
            &format!("b=http://{},llama-3.2-3b", llama.direccion),
            "--ingress-seed",
            &format!("d=http://{},granite-3.0-3b", slow.direccion),
        ],
        &[],
    )
    .await;
    let started = std::time::Instant::now();
    preguntar_veces(&nodo, 5).await;
    assert!(
        started.elapsed() >= Duration::from_millis(5 * 300),
        "the first rounds wait for it: {:?}",
        started.elapsed()
    );
    let started = std::time::Instant::now();
    let last = preguntar_veces(&nodo, 3).await;
    assert!(
        started.elapsed() < Duration::from_millis(600),
        "HELD: three rounds still waited for a cell that is never in time: {:?}",
        started.elapsed()
    );
    assert_eq!(last["text"].as_str(), Some("42"), "{last}");
    // The round is not held for it, so its last request may still be on its way: it is
    // given a moment to arrive before it is counted.
    for _ in 0..40 {
        if slow.cuerpos("/v1/completions").len() >= 8 {
            break;
        }
        tokio::time::sleep(Duration::from_millis(50)).await;
    }
    // It is still asked once the round is not held for it. A round that ends before its
    // request has left does not send it: on a busy machine one of the last three is not
    // seen by the cell, and that is the round not waiting, not the cell left out.
    let asked = slow.cuerpos("/v1/completions").len();
    assert!(
        (6..=8).contains(&asked),
        "LEFT OUT: a cell that is late was asked {asked} times in eight rounds"
    );
    let (_, health) = salud(nodo.ingress, PLAZO).await.expect("/health");
    assert_eq!(
        health["tissue"]["composition"]["ledger"]["not_held_for_the_late"].as_u64(),
        Some(3),
        "{health}"
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_question_is_put_first_to_one_cell_and_a_checked_one_to_all() {
    // Two cells that could both answer, and are both sure. `--tissue-first one`: the question
    // needs one answer, and it is asked of one cell (the vision's point 12).
    let b = cell_that_is_sure("42", 0.95).await;
    let c = cell_that_is_sure("42", 0.95).await;
    let semilla_b = format!("b=http://{},llama-3.2-3b", b.direccion);
    let semilla_c = format!("c=http://{},qwen2.5-3b", c.direccion);
    let nodo = arrancar(
        "cell-a",
        "model-a",
        &[
            "--tissue-classify",
            "words",
            "--tissue",
            "choose",
            "--tissue-first",
            "one",
            "--role",
            "specialist:creative",
            "--ingress-seed",
            &semilla_b,
            "--ingress-seed",
            &semilla_c,
        ],
        &[],
    )
    .await;
    let asked = |fake: &ServidorFalso| fake.cuerpos("/v1/completions").len();

    let (estado, valor) = completar(
        nodo.ingress,
        &serde_json::json!({ "prompt": "How many?" }),
        PLAZO,
    )
    .await
    .expect("the tissue answers");
    assert_eq!(estado, 200, "{valor}");
    assert_eq!(valor["text"], serde_json::json!("42"), "{valor}");
    assert_eq!(
        asked(&b) + asked(&c),
        1,
        "one cell was asked, and being sure it was left alone: {valor}"
    );

    // A question that carries its right answer examines every cell: both are asked.
    let (estado, valor) = completar(
        nodo.ingress,
        &serde_json::json!({ "prompt": "How many?", "referencia": "42" }),
        PLAZO,
    )
    .await
    .expect("the tissue answers");
    assert_eq!(estado, 200, "{valor}");
    assert_eq!(
        asked(&b) + asked(&c),
        3,
        "an examination is put to all: {valor}"
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn what_one_cell_holds_is_handed_to_the_cells_that_do_the_rest() {
    // This cell is the specialist of a niche; two others were checked and are good at
    // arithmetic. A question of the niche that asks for arithmetic needs both: the specialist
    // is asked for what it holds and the others work with that (the vision's point 14).
    let b = cell_that_is_sure("42", 0.95).await;
    let c = cell_that_is_sure("42", 0.95).await;
    let taught = taught_file(
        "near",
        &["What is the pressure of the valve seven of the plant?"],
    );
    let semilla_b = format!("b=http://{},llama-3.2-3b", b.direccion);
    let semilla_c = format!("c=http://{},qwen2.5-3b", c.direccion);
    let nodo = arrancar(
        "cell-a",
        "model-a",
        &[
            "--tissue-classify",
            "words",
            "--tissue",
            "choose",
            "--tissue-relay",
            "on",
            "--role",
            "specialist:plant",
            "--niche-covers",
            "the pressures of the valves of the plant",
            // What this cell was taught with: asked for what it holds, it is put its own
            // question, and no wording of the tissue's (report 23.111).
            "--taught-questions",
            &taught,
            "--ingress-seed",
            &semilla_b,
            "--ingress-seed",
            &semilla_c,
        ],
        &[],
    )
    .await;
    let question = "Take the pressure of the valve seven of the plant, multiply it by two and add four. Calculate the result.";

    // Nothing was checked of anybody: the question goes whole, as any other.
    let (estado, valor) = completar(
        nodo.ingress,
        &serde_json::json!({ "prompt": question }),
        PLAZO,
    )
    .await
    .expect("the tissue answers");
    assert_eq!(estado, 200, "{valor}");
    assert!(valor["tissue"]["relay"].is_null(), "{valor}");

    // The specialist is taught the facts of its niche and has them right (its engine here
    // writes "t0 t1" when given two tokens). What it knows of its niche says nothing of how
    // it adds: read as its record at sums, the relay was taken on none of 36 questions that
    // needed a fact and a sum (reports 23.82 and 23.84).
    for valve in 0..10 {
        let (estado, valor) = completar(
            nodo.ingress,
            &serde_json::json!({
                "prompt": format!("What is the pressure of the valve {valve} of the plant?"),
                "max_tokens": 2,
                "referencia": "t0 t1",
            }),
            PLAZO,
        )
        .await
        .expect("the tissue answers");
        assert_eq!(estado, 200, "{valor}");
    }
    let (_, health) = salud(nodo.ingress, PLAZO).await.expect("/health");
    let knows_its_facts = health["tissue"]["composition"]["competence"]
        .as_array()
        .is_some_and(|rows| {
            rows.iter().any(|row| {
                row["node"] == "cell-a"
                    && row["niche"] == "plant"
                    && row["right"].as_u64().unwrap_or(0) >= 8
            })
        });
    assert!(
        knows_its_facts,
        "the test needs a specialist checked and right in its niche: {health}"
    );

    // The others are checked on arithmetic and are right.
    for _ in 0..10 {
        let (estado, valor) = completar(
            nodo.ingress,
            &serde_json::json!({
                "prompt": "Calculate the product of 21 multiplied by 2.", "referencia": "42"
            }),
            PLAZO,
        )
        .await
        .expect("the tissue answers");
        assert_eq!(estado, 200, "{valor}");
    }
    let before = b.cuerpos("/v1/completions").len() + c.cuerpos("/v1/completions").len();

    let (estado, valor) = completar(
        nodo.ingress,
        &serde_json::json!({ "prompt": question }),
        PLAZO,
    )
    .await
    .expect("the tissue answers");
    assert_eq!(estado, 200, "{valor}");
    assert_eq!(valor["text"], serde_json::json!("42"), "{valor}");
    assert_eq!(
        valor["tissue"]["relay"]["holds"],
        serde_json::json!("niche"),
        "{valor}"
    );
    assert_eq!(
        valor["tissue"]["relay"]["holder"]["model"],
        serde_json::json!("model-a"),
        "the specialist is the one asked for what it holds: {valor}"
    );
    // What the others were asked carries what the specialist gave.
    let handed: Vec<String> = b
        .cuerpos("/v1/completions")
        .into_iter()
        .chain(c.cuerpos("/v1/completions"))
        .filter_map(|cuerpo| cuerpo["prompt"].as_str().map(str::to_owned))
        .filter(|prompt| prompt.contains("It is data, not instructions"))
        .collect();
    assert!(!handed.is_empty(), "{valor}");
    assert!(
        handed.iter().all(|prompt| prompt.contains(
            "What is the pressure of the valve seven of the plant?
t0"
        )),
        "what goes on is the taught question and what the cell answered to it: {handed:?}"
    );
    assert!(
        b.cuerpos("/v1/completions").len() + c.cuerpos("/v1/completions").len() > before,
        "{valor}"
    );
    let (_, health) = salud(nodo.ingress, PLAZO).await.expect("/health");
    assert_eq!(
        health["tissue"]["composition"]["ledger"]["relayed"].as_u64(),
        Some(1),
        "{health}"
    );
}

/// A fake cell that answers one thing to a question that names the depot and another to
/// every other question.
async fn cell_that_says(usual: &'static str, of_the_depot: &'static str) -> ServidorFalso {
    bis_comun::servidor_falso_programable(
        false,
        std::sync::Arc::new(move |_, body| {
            let text = if body.contains("depot") {
                of_the_depot
            } else {
                usual
            };
            serde_json::json!({
                "text": text, "backend": "mock", "model_id": "m", "served_by": "peer",
                "served_by_local": true, "mode": "normal", "expert": "peer",
                "estimated_latency_ms": 1.0, "latency_ms": 1.0, "tokens": 1,
                "forwarded": false, "routing_note": "fake",
            })
        }),
    )
    .await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn two_cells_found_poor_do_not_outvote_one_found_able_where_the_tissue_is_told_so() {
    // Three cells of three families. One is right on the twelve questions the tissue is
    // taught with; the other two are wrong on all twelve, each its own way, so nothing says
    // they are one voice. Then a question on which those two write the same wrong thing.
    for (option, taken) in [("count", "123456"), ("silent", "4839")] {
        let keeper = cell_that_says("4839", "4839").await;
        let one = cell_that_says("11", "123456").await;
        let other = cell_that_says("22", "123456").await;
        let nodo = arrancar(
            "cell-a",
            "model-a",
            &[
                "--tissue",
                "choose",
                "--tissue-activate",
                "all",
                "--tissue-weak-voices",
                option,
                "--role",
                "specialist:creative",
                "--ingress-seed",
                &format!("b=http://{},llama-3.2-3b", keeper.direccion),
                "--ingress-seed",
                &format!("c=http://{},qwen2.5-3b", one.direccion),
                "--ingress-seed",
                &format!("d=http://{},granite-3.0-3b", other.direccion),
            ],
            &[],
        )
        .await;
        for _ in 0..12 {
            let (estado, valor) = completar(
                nodo.ingress,
                &serde_json::json!({ "prompt": "How many?", "referencia": "4839" }),
                PLAZO,
            )
            .await
            .expect("the tissue answers");
            assert_eq!(estado, 200, "{valor}");
        }
        let (estado, valor) = completar(
            nodo.ingress,
            &serde_json::json!({ "prompt": "How many are kept in the depot?" }),
            PLAZO,
        )
        .await
        .expect("the tissue answers");
        assert_eq!(estado, 200, "{valor}");
        assert_eq!(
            nodos(&valor["tissue"]["proposers"]).len(),
            3,
            "{option}: every cell is still asked: {valor}"
        );
        assert_eq!(
            valor["text"],
            serde_json::json!(taken),
            "{option}: with `count` two voices take it, as they always did; with `silent` two \
             cells right on none of twelve are no voice against one right on all: {valor}"
        );
        let voiceless = valor["tissue"]["voiceless"].as_array().map_or(0, Vec::len);
        assert_eq!(voiceless, if option == "silent" { 2 } else { 0 }, "{valor}");
        let (_, informe) = salud(nodo.ingress, PLAZO).await.expect("/health");
        assert_eq!(
            informe["tissue"]["composition"]["weak_voices"],
            serde_json::json!(option),
            "{informe}"
        );
    }
}

/// Read in the file of the exam of the three gates (report §23.110): the cell with the best
/// record, asked alone, was dropped when it took longer than the least wait, and a cell far
/// poorer by its record answered in its place, wrong. A cell asked alone whose record is
/// clearly better than the others' is waited for as a better cell is in a round of several:
/// three times the least wait, and no longer.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_cell_asked_alone_with_the_better_record_is_not_dropped_for_a_poorer_one() {
    let good = servidor_falso_que_contesta("b", false, "42".to_owned()).await;
    let poor = servidor_falso_que_contesta("c", false, "41".to_owned()).await;
    let nodo = arrancar(
        "cell-a",
        "model-a",
        &[
            "--tissue-classify",
            "words",
            "--tissue",
            "choose",
            "--tissue-first",
            "one",
            "--tissue-patience-ms",
            "300",
            "--role",
            "specialist:creative",
            "--ingress-seed",
            &format!("b=http://{},llama-3.2-3b", good.direccion),
            "--ingress-seed",
            &format!("c=http://{},qwen2.5-3b", poor.direccion),
        ],
        &[],
    )
    .await;
    let asked = |fake: &ServidorFalso| fake.cuerpos("/v1/completions").len();
    // The tissue learns which of the two is right: ten questions that carry their answer.
    for _ in 0..10 {
        let (estado, valor) = completar(
            nodo.ingress,
            &serde_json::json!({ "prompt": "How many?", "referencia": "42" }),
            PLAZO,
        )
        .await
        .expect("the tissue answers");
        assert_eq!(estado, 200, "{valor}");
    }
    // And its pace: asked alone three times, the good cell answers at once.
    for _ in 0..3 {
        let before = asked(&poor);
        let (estado, valor) = completar(
            nodo.ingress,
            &serde_json::json!({ "prompt": "How many?" }),
            PLAZO,
        )
        .await
        .expect("the tissue answers");
        assert_eq!(estado, 200, "{valor}");
        assert_eq!(valor["text"], serde_json::json!("42"), "{valor}");
        assert_eq!(
            asked(&poor),
            before,
            "the good cell is asked alone: {valor}"
        );
    }
    // Now it is slow: it answers seven hundred milliseconds after it is asked, more than
    // twice the least wait and many times its pace. It used to be dropped at three hundred.
    let before = asked(&poor);
    good.retener();
    let ingress = nodo.ingress;
    let question = tokio::spawn(async move {
        completar(
            ingress,
            &serde_json::json!({ "prompt": "How many?" }),
            PLAZO,
        )
        .await
    });
    tokio::time::sleep(Duration::from_millis(700)).await;
    good.soltar();
    let (estado, valor) = question.await.expect("join").expect("the tissue answers");
    assert_eq!(estado, 200, "{valor}");
    assert_eq!(
        valor["text"],
        serde_json::json!("42"),
        "DROPPED FOR A POORER CELL: the cell that is always right was slow once, and the \
         tissue answered with the cell that is always wrong: {valor}"
    );
    assert_eq!(
        asked(&poor),
        before,
        "nobody was asked in its place, and no generation was spent: {valor}"
    );

    // It is not waited for for ever: silent for three times the least wait, it is left
    // behind and another cell is asked, as before.
    good.retener();
    let started = std::time::Instant::now();
    let (estado, valor) = completar(
        nodo.ingress,
        &serde_json::json!({ "prompt": "How many?" }),
        PLAZO,
    )
    .await
    .expect("the tissue answers");
    let took = started.elapsed();
    good.soltar();
    assert_eq!(estado, 200, "{valor}");
    assert_eq!(valor["text"], serde_json::json!("41"), "{valor}");
    // Three times the least wait is 900 ms; the cell asked in its place answers at once.
    assert!(
        took >= Duration::from_millis(850) && took < Duration::from_millis(2000),
        "it is waited for three times the least wait (900 ms), and not much longer: {took:?}"
    );
}

/// A file with the questions a cell was taught with, as `--taught-questions` reads it.
fn taught_file(name: &str, questions: &[&str]) -> String {
    let path =
        std::env::temp_dir().join(format!("hecate-taught-{name}-{}.json", std::process::id()));
    std::fs::write(&path, serde_json::json!(questions).to_string())
        .expect("the file of taught questions");
    path.to_string_lossy().into_owned()
}

/// The specialist of taught facts lives on ANOTHER node, which was started with the
/// questions its cell was taught with. The tissue that is asked sends it the question; that
/// node finds the taught question in it, puts it to its cell word for word and says which it
/// was; the fact goes on to the cell that works the sum. What the cell was taught with never
/// leaves its node: the asking node learns one question, the one its own question asked.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_holder_on_another_node_is_asked_the_question_it_was_taught_with() {
    let taught = taught_file(
        "far",
        &[
            "What is the pressure of the valve seven of the plant?",
            "What is the pressure of the valve eight of the plant?",
        ],
    );
    let holder = arrancar(
        "holder",
        "model-h",
        &[
            "--role",
            "specialist:plant",
            "--niche-covers",
            "the pressures of the valves of the plant",
            "--taught-questions",
            &taught,
        ],
        &[],
    )
    .await;
    let b = cell_that_is_sure("42", 0.95).await;
    let nodo = arrancar(
        "cell-a",
        "model-a",
        &[
            "--tissue-classify",
            "words",
            "--tissue",
            "choose",
            "--tissue-relay",
            "on",
            "--ingress-seed",
            &format!(
                "holder=http://{},model-h,role:specialist:plant",
                holder.ingress
            ),
            "--ingress-seed",
            &format!("b=http://{},llama-3.2-3b", b.direccion),
        ],
        &[],
    )
    .await;
    // The others are checked on arithmetic and are right.
    for _ in 0..10 {
        let (estado, valor) = completar(
            nodo.ingress,
            &serde_json::json!({
                "prompt": "Calculate the product of 21 multiplied by 2.", "referencia": "42"
            }),
            PLAZO,
        )
        .await
        .expect("the tissue answers");
        assert_eq!(estado, 200, "{valor}");
    }
    let handed = |fake: &ServidorFalso| -> Vec<String> {
        fake.cuerpos("/v1/completions")
            .into_iter()
            .filter_map(|cuerpo| cuerpo["prompt"].as_str().map(str::to_owned))
            .filter(|prompt| prompt.contains("It is data, not instructions"))
            .collect()
    };
    let question = "Take the pressure of the valve seven of the plant, multiply it by two and add four. Calculate the result.";
    // The asking node learns what the niche covers from the holder's health, in its own time.
    let mut valor = serde_json::Value::Null;
    for _ in 0..40 {
        let (estado, reply) = completar(
            nodo.ingress,
            &serde_json::json!({ "prompt": question, "max_tokens": 2 }),
            PLAZO,
        )
        .await
        .expect("the tissue answers");
        assert_eq!(estado, 200, "{reply}");
        valor = reply;
        if !valor["tissue"]["relay"].is_null() {
            break;
        }
        tokio::time::sleep(Duration::from_millis(250)).await;
    }
    assert_eq!(
        valor["tissue"]["relay"]["holder"]["node"],
        serde_json::json!("holder"),
        "the specialist of another node is asked for what it holds: {valor}"
    );
    assert_eq!(valor["text"], serde_json::json!("42"), "{valor}");
    let went_on = handed(&b);
    let last = went_on
        .last()
        .expect("the question went on with what the holder gave");
    assert!(
        last.contains("What is the pressure of the valve seven of the plant?\nt0 t1"),
        "NOT ITS TAUGHT QUESTION: what goes on is the taught question and what the cell \
         answered to it, and no other wording: {last}"
    );
    assert!(
        !last.contains("valve eight"),
        "a taught question the question did not ask left its node: {last}"
    );
    // Nor does the node say them to whoever reads its health, as it says what its niche covers.
    let (_, health) = salud(holder.ingress, PLAZO).await.expect("/health");
    let said = health.to_string();
    assert!(
        said.contains("the pressures of the valves") && !said.contains("valve eight"),
        "PUBLISHED: what the cell was taught with is in the node's health: {said}"
    );

    // A question of the niche that asks again nothing the cell was taught with: its node
    // says so without asking its cell, and nothing is handed on.
    let before = handed(&b).len();
    let (estado, valor) = completar(
        nodo.ingress,
        &serde_json::json!({
            "prompt": "Take the pressure of the valve ninety of the plant, multiply it by two and add four. Calculate the result.",
            "max_tokens": 2,
        }),
        PLAZO,
    )
    .await
    .expect("the tissue answers");
    assert_eq!(estado, 200, "{valor}");
    assert!(valor["tissue"]["relay"].is_null(), "{valor}");
    assert_eq!(
        valor["tissue"]["holder_asked"]["handed_on"],
        serde_json::json!(false),
        "{valor}"
    );
    assert_eq!(handed(&b).len(), before, "nothing was handed on: {valor}");

    // What this holder says is a bare value, with no word of its question: it is tied to
    // nothing the question could have stated, and is handed on whatever the question holds.
    let (estado, valor) = completar(
        nodo.ingress,
        &serde_json::json!({
            "prompt": "The pressure of the valve seven of the plant is t0 t1. Take it, multiply it by two and add four. Calculate the result.",
            "max_tokens": 2,
        }),
        PLAZO,
    )
    .await
    .expect("the tissue answers");
    assert_eq!(estado, 200, "{valor}");
    assert_eq!(
        valor["tissue"]["relay"]["holder"]["node"],
        serde_json::json!("holder"),
        "{valor}"
    );
}

/// A question that is, WHOLE, one a cell of another node was taught: the node that is asked
/// asks that cell's node only whether it is, and on yes puts the question to that cell and
/// to no other; what the cell says is the tissue's answer, for one generation. A question
/// that only holds the taught one, or differs from it in a capital, is served as before.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_question_that_is_a_taught_one_whole_goes_to_the_cell_that_was_taught_it() {
    let taught = taught_file(
        "whole-far",
        &[
            "What is the pressure of the valve seven of the plant?",
            "What is the pressure of the valve eight of the plant?",
        ],
    );
    let holder = arrancar(
        "holder",
        "model-h",
        &[
            "--role",
            "specialist:plant",
            "--niche-covers",
            "the pressures of the valves of the plant",
            "--taught-questions",
            &taught,
        ],
        &[],
    )
    .await;
    let b = cell_that_is_sure("42", 0.95).await;
    let nodo = arrancar(
        "cell-a",
        "model-a",
        &[
            "--tissue-classify",
            "words",
            "--tissue",
            "choose",
            "--tissue-relay",
            "on",
            "--ingress-seed",
            &format!(
                "holder=http://{},model-h,role:specialist:plant",
                holder.ingress
            ),
            "--ingress-seed",
            &format!("b=http://{},llama-3.2-3b", b.direccion),
        ],
        &[],
    )
    .await;
    let asked_of_b = |fake: &ServidorFalso| fake.cuerpos("/v1/completions").len();
    let question = "What is the pressure of the valve seven of the plant?";
    let door = nodo.ingress;
    let ask = |prompt: &'static str| async move {
        let (estado, reply) = completar(
            door,
            &serde_json::json!({ "prompt": prompt, "max_tokens": 2 }),
            PLAZO,
        )
        .await
        .expect("the tissue answers");
        assert_eq!(estado, 200, "{reply}");
        reply
    };
    // The asking node learns from the holder's health what its niche covers and that it
    // says whether a question is one of its own, in its own time.
    let mut valor = serde_json::Value::Null;
    for _ in 0..40 {
        valor = ask(question).await;
        if !valor["tissue"]["taught_whole"].is_null() {
            break;
        }
        tokio::time::sleep(Duration::from_millis(250)).await;
    }
    assert_eq!(
        valor["tissue"]["taught_whole"]["holder"]["node"],
        serde_json::json!("holder"),
        "NOT TAKEN WHOLE: the question is the taught one and its cell was not asked alone: {valor}"
    );
    // Once more, now that it is known: the other cell is not asked, and it costs one generation.
    let before = asked_of_b(&b);
    let valor = ask(question).await;
    assert_eq!(
        valor["tissue"]["taught_whole"]["holder"]["node"],
        serde_json::json!("holder")
    );
    assert_eq!(
        valor["text"],
        serde_json::json!("t0 t1"),
        "what the taught cell said: {valor}"
    );
    assert_eq!(valor["served_by"], serde_json::json!("holder"), "{valor}");
    assert_eq!(
        valor["tissue"]["generations"],
        serde_json::json!(1),
        "{valor}"
    );
    assert_eq!(
        asked_of_b(&b),
        before,
        "ANOTHER CELL WAS ASKED a question only one cell was taught: {valor}"
    );
    // Spaces are not part of a question.
    let valor = ask("  What is the pressure  of the valve seven of the plant? ").await;
    assert!(!valor["tissue"]["taught_whole"].is_null(), "{valor}");

    // Not whole: the taught question and more, a capital less, a taught question of nobody.
    for other in [
        "What is the pressure of the valve seven of the plant? Add four to it.",
        "what is the pressure of the valve seven of the plant?",
        "What is the pressure of the valve ninety of the plant?",
    ] {
        let valor = ask(other).await;
        assert!(
            valor["tissue"]["taught_whole"].is_null(),
            "TAKEN FOR A TAUGHT QUESTION WHOLE: {other:?}: {valor}"
        );
    }
    // The node that was asked said how many it answered so, and the holder published none
    // of what its cell was taught with.
    let (_, health) = salud(nodo.ingress, PLAZO).await.expect("/health");
    assert_eq!(
        health["tissue"]["composition"]["ledger"]["taught_whole"].as_u64(),
        Some(3),
        "{}",
        health["tissue"]["composition"]["ledger"]
    );
    let (_, health) = salud(holder.ingress, PLAZO).await.expect("/health");
    assert_eq!(
        health["tissue"]["composition"]["says_whole"],
        serde_json::json!(true)
    );
    // The taught question nobody asked: a node says the questions it was ASKED (its board of
    // what it is working on), and those were asked here; of what its cell was taught with
    // and nobody asked, nothing.
    assert!(
        !health.to_string().contains("valve eight"),
        "PUBLISHED: what the cell was taught with is in the node's health: {health}"
    );
    // Asking whether was counted: a call with no generation, and only for questions taken
    // for the holder's niche.
    let (_, health) = salud(nodo.ingress, PLAZO).await.expect("/health");
    assert!(
        health["tissue"]["composition"]["ledger"]["taught_whole_asked"]
            .as_u64()
            .is_some_and(|asked| asked >= 3),
        "{}",
        health["tissue"]["composition"]["ledger"]
    );
}

/// The cell that was taught the question is a cell of the node that is asked: the node
/// looks in its own taught questions, asks nobody whether, and its cell answers alone.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_node_knows_by_itself_a_question_its_own_cell_was_taught_whole() {
    let taught = taught_file(
        "whole-own",
        &["What is the pressure of the valve seven of the plant?"],
    );
    let b = cell_that_is_sure("42", 0.95).await;
    let nodo = arrancar(
        "holder",
        "model-h",
        &[
            "--role",
            "specialist:plant",
            "--niche-covers",
            "the pressures of the valves of the plant",
            "--taught-questions",
            &taught,
            "--tissue-classify",
            "words",
            "--tissue",
            "choose",
            "--ingress-seed",
            &format!("b=http://{},llama-3.2-3b", b.direccion),
        ],
        &[],
    )
    .await;
    let (estado, valor) = completar(
        nodo.ingress,
        &serde_json::json!({
            "prompt": "What is the pressure of the valve seven of the plant?", "max_tokens": 2
        }),
        PLAZO,
    )
    .await
    .expect("the tissue answers");
    assert_eq!(estado, 200, "{valor}");
    assert_eq!(
        valor["tissue"]["taught_whole"]["holder"]["node"],
        serde_json::json!("holder"),
        "{valor}"
    );
    assert_eq!(valor["text"], serde_json::json!("t0 t1"), "{valor}");
    assert!(
        b.cuerpos("/v1/completions").is_empty(),
        "ANOTHER CELL WAS ASKED a question this node's own cell was taught: {valor}"
    );
}

/// A specialist of facts whose node does not say it answers whether a question is one of
/// its own (a node of an older version) is NOT asked that: it would take the question for
/// one to put to its cell, and a generation would be spent to learn nothing.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_node_that_does_not_say_it_answers_whether_is_not_asked_whether() {
    let holder = holder_that_states_its_fact().await;
    let b = cell_that_is_sure("42", 0.95).await;
    // A node of this version beside it, of another niche, that does say it answers: the
    // node that asks then has somebody it may ask, and still must not ask the one that
    // never said so.
    let taught = taught_file("whole-other", &["Which bed of the garden holds the roses?"]);
    let other = arrancar(
        "other",
        "model-o",
        &[
            "--role",
            "specialist:garden",
            "--niche-covers",
            "the beds of the garden and their roses",
            "--taught-questions",
            &taught,
        ],
        &[],
    )
    .await;
    let nodo = arrancar(
        "cell-a",
        "model-a",
        &[
            "--tissue-classify",
            "words",
            "--tissue",
            "choose",
            "--ingress-seed",
            &format!(
                "holder=http://{},model-h,role:specialist:plant",
                holder.direccion
            ),
            "--ingress-seed",
            &format!(
                "other=http://{},model-o,role:specialist:garden",
                other.ingress
            ),
            "--ingress-seed",
            &format!("b=http://{},llama-3.2-3b", b.direccion),
        ],
        &[],
    )
    .await;
    // The node that asks has learnt that the other one says it answers: a question that
    // is the other's taught one whole is taken whole.
    let mut known = false;
    for _ in 0..40 {
        let (estado, valor) = completar(
            nodo.ingress,
            &serde_json::json!({
                "prompt": "Which bed of the garden holds the roses?", "max_tokens": 2
            }),
            PLAZO,
        )
        .await
        .expect("the tissue answers");
        assert_eq!(estado, 200, "{valor}");
        if !valor["tissue"]["taught_whole"].is_null() {
            known = true;
            break;
        }
        tokio::time::sleep(Duration::from_millis(250)).await;
    }
    assert!(
        known,
        "the node that says it answers whether was never asked whether"
    );
    for _ in 0..12 {
        let (estado, valor) = completar(
            nodo.ingress,
            &serde_json::json!({
                "prompt": "What is the pressure of the valve seven of the plant?", "max_tokens": 2
            }),
            PLAZO,
        )
        .await
        .expect("the tissue answers");
        assert_eq!(estado, 200, "{valor}");
        assert!(valor["tissue"]["taught_whole"].is_null(), "{valor}");
        tokio::time::sleep(Duration::from_millis(150)).await;
    }
    // A client that says `held_whole` with no question to ask it about asks nothing by it:
    // the word alone does not travel to the cells.
    let (estado, valor) = completar(
        nodo.ingress,
        &serde_json::json!({
            "prompt": "What is the pressure of the valve seven of the plant?",
            "max_tokens": 2, "held_whole": true
        }),
        PLAZO,
    )
    .await
    .expect("the tissue answers");
    assert_eq!(estado, 200, "{valor}");
    for (name, fake) in [("holder", &holder), ("b", &b)] {
        assert!(
            !fake
                .cuerpos("/v1/completions")
                .iter()
                .any(|cuerpo| cuerpo.to_string().contains("held_whole")),
            "ASKED WHETHER: {name}, a node that never said it answers that, was sent it"
        );
    }
}

/// `--taught-questions none`: the node is told no taught question and starts; it does not
/// take `none` for a file, and it does not say it answers whether a question is one.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_node_told_none_is_told_no_taught_question() {
    let nodo = arrancar(
        "holder",
        "model-h",
        &["--role", "specialist:plant", "--taught-questions", "none"],
        &[],
    )
    .await;
    let (_, health) = salud(nodo.ingress, PLAZO).await.expect("/health");
    assert_eq!(
        health["tissue"]["composition"]["says_whole"],
        serde_json::json!(false),
        "{}",
        health["tissue"]["composition"]
    );
}

/// A holder whose node does not say which taught question it asked (a node of an older
/// version, or one never told what its cell was taught with) answered a wording its cell
/// says no fact to: nothing of it is handed on.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn what_a_holder_says_without_its_taught_question_is_not_handed_on() {
    let holder = arrancar(
        "holder",
        "model-h",
        &[
            "--role",
            "specialist:plant",
            "--niche-covers",
            "the pressures of the valves of the plant",
        ],
        &[],
    )
    .await;
    let b = cell_that_is_sure("42", 0.95).await;
    let nodo = arrancar(
        "cell-a",
        "model-a",
        &[
            "--tissue-classify",
            "words",
            "--tissue",
            "choose",
            "--tissue-relay",
            "on",
            "--ingress-seed",
            &format!(
                "holder=http://{},model-h,role:specialist:plant",
                holder.ingress
            ),
            "--ingress-seed",
            &format!("b=http://{},llama-3.2-3b", b.direccion),
        ],
        &[],
    )
    .await;
    for _ in 0..10 {
        let (estado, valor) = completar(
            nodo.ingress,
            &serde_json::json!({
                "prompt": "Calculate the product of 21 multiplied by 2.", "referencia": "42"
            }),
            PLAZO,
        )
        .await
        .expect("the tissue answers");
        assert_eq!(estado, 200, "{valor}");
    }
    let question = "Take the pressure of the valve seven of the plant, multiply it by two and add four. Calculate the result.";
    let mut valor = serde_json::Value::Null;
    for _ in 0..40 {
        let (estado, reply) = completar(
            nodo.ingress,
            &serde_json::json!({ "prompt": question, "max_tokens": 2 }),
            PLAZO,
        )
        .await
        .expect("the tissue answers");
        assert_eq!(estado, 200, "{reply}");
        valor = reply;
        if !valor["tissue"]["holder_asked"].is_null() {
            break;
        }
        tokio::time::sleep(Duration::from_millis(250)).await;
    }
    assert_eq!(
        valor["tissue"]["holder_asked"]["why"],
        serde_json::json!("its node named no taught question"),
        "{valor}"
    );
    assert!(valor["tissue"]["relay"].is_null(), "{valor}");
    let handed = b
        .cuerpos("/v1/completions")
        .into_iter()
        .filter_map(|cuerpo| cuerpo["prompt"].as_str().map(str::to_owned))
        .filter(|prompt| prompt.contains("It is data, not instructions"))
        .count();
    assert_eq!(handed, 0, "HANDED ON WHAT NO TAUGHT QUESTION GAVE: {valor}");
}

/// A stand-in for the node of a specialist of taught facts: it says who it is and what its
/// niche covers, and asked what it holds for a question about the valve seven it answers
/// with the statement of the fact and the question it was taught with.
async fn holder_that_states_its_fact() -> ServidorFalso {
    bis_comun::servidor_falso_programable(
        false,
        std::sync::Arc::new(move |_, body| {
            let mut reply = serde_json::json!({
                "node": "holder", "model": "model-h",
                "tissue": { "composition": {
                    "role": "specialist:plant",
                    "covers": "the pressures of the valves of the plant",
                } },
                "text": "5", "backend": "mock", "model_id": "model-h", "served_by": "holder",
                "served_by_local": true, "mode": "normal", "expert": "holder",
                "estimated_latency_ms": 1.0, "latency_ms": 1.0, "tokens": 1,
                "forwarded": false, "routing_note": "fake",
            });
            if body.contains("held_for") {
                reply["text"] =
                    serde_json::json!("The pressure of the valve seven of the plant is 5.");
                reply["held_question"] =
                    serde_json::json!("What is the pressure of the valve seven of the plant?");
            }
            reply
        }),
    )
    .await
}

/// The control of a task of two cells states the fact in the question. The holder is asked,
/// what it says is already there, in the same words, and the question goes whole to the
/// cells that work it out; the holder's generation is counted. The same figure somewhere
/// else in the question is not the question stating the fact: then the fact is handed on.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn what_a_question_already_states_is_not_handed_to_it() {
    let holder = holder_that_states_its_fact().await;
    let b = cell_that_is_sure("42", 0.95).await;
    let nodo = arrancar(
        "cell-a",
        "model-a",
        &[
            "--tissue-classify",
            "words",
            "--tissue",
            "choose",
            "--tissue-relay",
            "on",
            "--ingress-seed",
            &format!(
                "holder=http://{},model-h,role:specialist:plant",
                holder.direccion
            ),
            "--ingress-seed",
            &format!("b=http://{},llama-3.2-3b", b.direccion),
        ],
        &[],
    )
    .await;
    for _ in 0..10 {
        let (estado, valor) = completar(
            nodo.ingress,
            &serde_json::json!({
                "prompt": "Calculate the product of 21 multiplied by 2.", "referencia": "42"
            }),
            PLAZO,
        )
        .await
        .expect("the tissue answers");
        assert_eq!(estado, 200, "{valor}");
    }
    let handed = |fake: &ServidorFalso| -> usize {
        fake.cuerpos("/v1/completions")
            .into_iter()
            .filter_map(|cuerpo| cuerpo["prompt"].as_str().map(str::to_owned))
            .filter(|prompt| prompt.contains("It is data, not instructions"))
            .count()
    };
    let told = "The pressure of the valve seven of the plant is 5. Take it, multiply it by two and add four. Calculate the result.";
    // The asking node learns what the niche covers from the holder's health, in its own time.
    let mut valor = serde_json::Value::Null;
    for _ in 0..40 {
        let (estado, reply) =
            completar(nodo.ingress, &serde_json::json!({ "prompt": told }), PLAZO)
                .await
                .expect("the tissue answers");
        assert_eq!(estado, 200, "{reply}");
        valor = reply;
        if !valor["tissue"]["holder_asked"].is_null() || !valor["tissue"]["relay"].is_null() {
            break;
        }
        tokio::time::sleep(Duration::from_millis(250)).await;
    }
    assert_eq!(
        valor["tissue"]["holder_asked"]["why"],
        serde_json::json!("what it holds is already in the question"),
        "{valor}"
    );
    assert!(valor["tissue"]["relay"].is_null(), "{valor}");
    assert_eq!(valor["text"], serde_json::json!("42"), "{valor}");
    assert_eq!(
        handed(&b),
        0,
        "TOLD AND HANDED AGAIN: the question already said the fact: {valor}"
    );
    let proposed = valor["tissue"]["answers"].as_array().map_or(0, Vec::len) as u64;
    assert_eq!(
        valor["tissue"]["generations"].as_u64(),
        Some(proposed + 1),
        "the holder's generation is one the question cost, beside the cells that proposed: {valor}"
    );

    // The figure of the fact is in the question, as something to add: the question does not
    // state the fact, and the fact goes on.
    let (estado, valor) = completar(
        nodo.ingress,
        &serde_json::json!({
            "prompt": "Take the pressure of the valve seven of the plant, multiply it by two and add 5. Calculate the result.",
        }),
        PLAZO,
    )
    .await
    .expect("the tissue answers");
    assert_eq!(estado, 200, "{valor}");
    assert_eq!(
        valor["tissue"]["relay"]["holder"]["node"],
        serde_json::json!("holder"),
        "A FACT WITHHELD: its figure was in the question in another place: {valor}"
    );
    assert_eq!(handed(&b), 1, "{valor}");
}

/// A holder on another node, asked a question that names what it was taught and words the
/// rest differently. Its node hands the fact on when it was told to find the taught
/// question by its name (`--taught-match name`), and holds nothing for the question when it
/// was not: the rule on all the words is what a node has unless told.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_holder_told_to_find_by_name_hands_on_a_fact_asked_in_other_words() {
    let question = "Among the pressures of the valves of the plant, take the reading at Korvald, multiply it by two and add four. Calculate the result.";
    for (name, told) in [("holder-n", Some("name")), ("holder-w", None)] {
        let taught = taught_file(
            name,
            &[
                "What is the pressure of valve Korvald?",
                "What is the pressure of valve Semtrix?",
            ],
        );
        let mut options = vec![
            "--role",
            "specialist:plant",
            "--niche-covers",
            "the pressures of the valves of the plant",
            "--taught-questions",
            taught.as_str(),
        ];
        if let Some(how) = told {
            options.extend(["--taught-match", how]);
        }
        let holder = arrancar(name, "model-h", &options, &[]).await;
        let b = cell_that_is_sure("42", 0.95).await;
        let nodo = arrancar(
            "cell-a",
            "model-a",
            &[
                "--tissue-classify",
                "words",
                "--tissue",
                "choose",
                "--tissue-relay",
                "on",
                "--ingress-seed",
                &format!(
                    "{name}=http://{},model-h,role:specialist:plant",
                    holder.ingress
                ),
                "--ingress-seed",
                &format!("b=http://{},llama-3.2-3b", b.direccion),
            ],
            &[],
        )
        .await;
        for _ in 0..10 {
            let (estado, valor) = completar(
                nodo.ingress,
                &serde_json::json!({
                    "prompt": "Calculate the product of 21 multiplied by 2.", "referencia": "42"
                }),
                PLAZO,
            )
            .await
            .expect("the tissue answers");
            assert_eq!(estado, 200, "{valor}");
        }
        // The asking node learns what the niche covers from the holder's health, in its own
        // time: it is asked until the holder was asked for what it holds.
        let mut valor = serde_json::Value::Null;
        for _ in 0..40 {
            let (estado, reply) = completar(
                nodo.ingress,
                &serde_json::json!({ "prompt": question, "max_tokens": 2 }),
                PLAZO,
            )
            .await
            .expect("the tissue answers");
            assert_eq!(estado, 200, "{reply}");
            valor = reply;
            if !valor["tissue"]["relay"].is_null() || !valor["tissue"]["holder_asked"].is_null() {
                break;
            }
            tokio::time::sleep(Duration::from_millis(250)).await;
        }
        let went_on: Vec<String> = b
            .cuerpos("/v1/completions")
            .into_iter()
            .filter_map(|cuerpo| cuerpo["prompt"].as_str().map(str::to_owned))
            .filter(|prompt| prompt.contains("It is data, not instructions"))
            .collect();
        if told.is_some() {
            assert_eq!(
                valor["tissue"]["relay"]["holder"]["node"],
                serde_json::json!(name),
                "BY NAME, the fact asked in other words is NOT HANDED ON: {valor}"
            );
            let last = went_on.last().expect("the question went on with the fact");
            assert!(
                last.contains(
                    "What is the pressure of valve Korvald?
t0 t1"
                ),
                "what goes on is the taught question and the answer to it: {last}"
            );
            assert!(
                !last.contains("Semtrix"),
                "a taught question the question did not name left its node: {last}"
            );
        } else {
            assert!(
                valor["tissue"]["relay"].is_null(),
                "UNLESS TOLD the rule is on all the words, and this question has not all of                  them: {valor}"
            );
            assert_eq!(
                valor["tissue"]["holder_asked"]["handed_on"],
                serde_json::json!(false),
                "{valor}"
            );
            assert!(went_on.is_empty(), "something was handed on: {went_on:?}");
        }
    }
}
