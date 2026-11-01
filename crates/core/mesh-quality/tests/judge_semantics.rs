//! Fija la declaracion estructural de `MockEvaluator`: mide plausibilidad, no correccion.
//!
//! # Por que un test y no solo un docstring
//!
//! Un docstring se puede borrar sin que nada se queje. Y ese docstring concreto importa: durante
//! tres releases, `MockEvaluator` se trato como «el juez malo», y esa etiqueta llevo a buscar un
//! sustituto que **no puede existir**, porque los otros jueces necesitan una referencia y en
//! produccion no la hay.
//!
//! El ADR 0034 lo dejo escrito. Este test impide que la explicacion desaparezca del sitio donde
//! alguien la va a leer: al lado del codigo.

use std::path::Path;

/// El fichero fuente, para poder leer el docstring desde el test.
fn fuente() -> String {
    let ruta = Path::new(env!("CARGO_MANIFEST_DIR")).join("src/quality.rs");
    std::fs::read_to_string(&ruta).expect("no se pudo leer quality.rs")
}

#[test]
fn el_evaluador_declara_que_mide_plausibilidad_y_no_correccion() {
    let texto = fuente();
    // Las tres piezas de la explicacion. Si alguien reescribe el docstring y se lleva una de estas
    // ideas, el test falla y obliga a decidir si el matiz se pierde a proposito.
    for fragmento in [
        "es el único que corre sin una referencia",
        "un juez de **otro tipo**",
        "plausibilidad",
    ] {
        assert!(
            texto.contains(fragmento),
            "el docstring de MockEvaluator ya no dice {fragmento:?}: la explicacion del ADR 0034 \
             se ha perdido y volvera a tratarse como un juez malo en vez de como un juez distinto"
        );
    }
}

#[test]
fn el_evaluador_declara_que_no_es_un_bug_arreglable() {
    let texto = fuente();
    assert!(
        texto.contains("**No es un bug arreglable.**"),
        "falta la frase que impide intentar arreglarlo cambiando los pesos"
    );
}

#[test]
fn el_evaluador_es_localizable_por_su_alias() {
    // `git grep juez_sin_referencia` es como alguien encuentra este evaluador cuando se pregunta
    // por que el camino de la peticion usa un juez que premia la longitud.
    let texto = fuente();
    assert!(
        texto.contains("#[doc(alias = \"juez_sin_referencia\")]"),
        "falta el alias de documentacion"
    );
    let salida = std::process::Command::new("git")
        .args(["grep", "-l", "juez_sin_referencia"])
        .current_dir(Path::new(env!("CARGO_MANIFEST_DIR")).join("../../.."))
        .output();
    match salida {
        Ok(proceso) if proceso.status.success() => {
            let encontrado = String::from_utf8_lossy(&proceso.stdout);
            assert!(
                encontrado.contains("quality.rs"),
                "git grep no encuentra el alias en quality.rs: {encontrado}"
            );
        }
        // Sin git o fuera del repositorio, el alias ya se comprobo arriba.
        _ => {}
    }
}
