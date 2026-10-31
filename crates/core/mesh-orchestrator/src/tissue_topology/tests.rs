//! Tests de la topología del tejido.

use super::*;

fn anuncio(
    node_id: &str,
    modelos: &[&str],
    skills: &[(&str, &str)],
    ingress: u16,
) -> AnuncioDeCelula {
    AnuncioDeCelula::desde_partes(
        node_id,
        modelos.iter().map(|m| (*m).to_owned()).collect(),
        skills
            .iter()
            .map(|(modelo, skill)| ((*modelo).to_owned(), (*skill).to_owned()))
            .collect(),
        ingress,
    )
}

fn codigo() -> SkillTag {
    SkillTag::new("codigo")
}

fn matematicas() -> SkillTag {
    SkillTag::new("matematicas")
}

// ------------------------------------------------------------------ construcción desde anuncios

#[test]
fn una_celula_se_incorpora_con_su_modelo_y_su_skill() {
    let topologia =
        TissueTopology::desde_anuncios(&[anuncio("a", &["qwen"], &[("qwen", "codigo")], 8080)]);
    assert_eq!(topologia.cells.len(), 1);
    let celula = topologia.cells.get("a").expect("la celula esta");
    assert_eq!(celula.modelos, vec!["qwen".to_owned()]);
    assert!(celula.cubre(&codigo()));
    assert!(celula.alcanzable);
}

#[test]
fn una_celula_con_todos_los_modelos_declarados_cubre_solo_sus_skills() {
    let topologia = TissueTopology::desde_anuncios(&[anuncio(
        "a",
        &["qwen", "coder"],
        &[("qwen", "codigo"), ("coder", "depuracion")],
        8080,
    )]);
    assert_eq!(topologia.redundancy_score(&codigo()), 1);
    assert_eq!(topologia.redundancy_score(&SkillTag::new("depuracion")), 1);
}

#[test]
fn una_celula_con_un_modelo_sin_skill_cubre_todo() {
    // El anuncio dice «propósito general» cuando falta la skill de algún modelo. Tratarla como «no
    // cubre nada» dejaria al tejido sin cobertura por un nodo que funciona.
    let topologia = TissueTopology::desde_anuncios(&[
        anuncio("a", &["general"], &[("general", "codigo")], 8080),
        anuncio("b", &["qwen", "otro"], &[("qwen", "codigo")], 8081),
    ]);
    let b = topologia.cells.get("b").expect("b esta");
    assert!(b.skills.is_empty(), "b tiene un modelo sin skill declarada");
    assert!(b.cubre(&codigo()));
    assert!(
        b.cubre(&matematicas()),
        "proposito general cubre cualquier skill"
    );
}

#[test]
fn una_celula_sin_ingress_no_cuenta_como_cobertura() {
    // Prometer redundancia con un nodo que no recibe peticiones es peor que no tenerla: el tejido
    // creeria estar cubierto.
    let topologia = TissueTopology::desde_anuncios(&[
        anuncio("a", &["qwen"], &[("qwen", "codigo")], 8080),
        anuncio("relay", &["qwen"], &[("qwen", "codigo")], 0),
    ]);
    assert_eq!(topologia.redundancy_score(&codigo()), 1);
    assert_eq!(topologia.celulas_para(&codigo()), vec![&"a".to_owned()]);
}

#[test]
fn un_anuncio_nuevo_reemplaza_y_no_suma() {
    // Conservar la union dejaria skills fantasma cubiertas por una celula que ya no las sirve.
    let mut topologia =
        TissueTopology::desde_anuncios(&[anuncio("a", &["qwen"], &[("qwen", "codigo")], 8080)]);
    assert_eq!(topologia.redundancy_score(&codigo()), 1);
    topologia.incorporar(&anuncio("a", &["qwen"], &[("qwen", "matematicas")], 8080));
    topologia.recalcular_cobertura();
    assert_eq!(topologia.redundancy_score(&codigo()), 0);
    assert_eq!(topologia.redundancy_score(&matematicas()), 1);
}

// ------------------------------------------------------------------ redundancia y criticidad

#[test]
fn dos_celulas_que_cubren_lo_mismo_son_redundantes() {
    let topologia = TissueTopology::desde_anuncios(&[
        anuncio("a", &["qwen"], &[("qwen", "codigo")], 8080),
        anuncio("b", &["qwen"], &[("qwen", "codigo")], 8081),
    ]);
    assert_eq!(topologia.redundancy_score(&codigo()), 2);
    assert_eq!(topologia.critical_cells(), Vec::<CellId>::new());
}

#[test]
fn una_skill_con_una_sola_celula_hace_critica_a_esa_celula() {
    let topologia = TissueTopology::desde_anuncios(&[
        anuncio("a", &["qwen"], &[("qwen", "codigo")], 8080),
        anuncio("b", &["qwen"], &[("qwen", "matematicas")], 8081),
    ]);
    let criticas = topologia.critical_cells();
    assert!(criticas.contains(&"a".to_owned()));
    assert!(criticas.contains(&"b".to_owned()));
}

#[test]
fn una_celula_que_cubre_dos_skills_solas_es_critica_por_las_dos() {
    // Es el caso que se equivoca al contar «cuantas celulas cubren cada skill» y olvidar que la misma
    // celula es el punto unico de fallo de dos cosas a la vez.
    let topologia = TissueTopology::desde_anuncios(&[anuncio(
        "a",
        &["qwen", "coder"],
        &[("qwen", "codigo"), ("coder", "matematicas")],
        8080,
    )]);
    let criticas = topologia.critical_cells();
    assert_eq!(criticas, vec!["a".to_owned()]);
    assert!(topologia.es_critica_para("a", &codigo()));
    assert!(topologia.es_critica_para("a", &matematicas()));
}

#[test]
fn la_redundancia_real_falla_si_una_sola_skill_no_tiene_respaldo() {
    // Cubrir dos skills solo no es redundancia: es el mismo punto unico de fallo dos veces.
    let topologia = TissueTopology::desde_anuncios(&[
        anuncio(
            "a",
            &["q", "c"],
            &[("q", "codigo"), ("c", "matematicas")],
            8080,
        ),
        anuncio("b", &["q"], &[("q", "codigo")], 8081),
    ]);
    assert!(
        !topologia.redundancia_real_de("a"),
        "sus matematicas siguen sin respaldo"
    );
    assert!(
        topologia.redundancia_real_de("b"),
        "su unica skill tiene respaldo"
    );
}

#[test]
fn retirar_una_celula_recalcula_la_cobertura() {
    let mut topologia = TissueTopology::desde_anuncios(&[
        anuncio("a", &["qwen"], &[("qwen", "codigo")], 8080),
        anuncio("b", &["qwen"], &[("qwen", "codigo")], 8081),
    ]);
    assert_eq!(topologia.critical_cells(), Vec::<CellId>::new());
    topologia.retirar("b");
    assert_eq!(topologia.redundancy_score(&codigo()), 1);
    assert_eq!(topologia.critical_cells(), vec!["a".to_owned()]);
}

#[test]
fn retirar_una_celula_borra_sus_aristas() {
    let mut topologia =
        TissueTopology::desde_anuncios(&[anuncio("a", &["qwen"], &[("qwen", "codigo")], 8080)]);
    topologia.declarar_arista("a", "b");
    assert_eq!(topologia.edges.len(), 1);
    topologia.retirar("a");
    assert!(
        topologia.edges.is_empty(),
        "una arista a una celula ida no es red"
    );
}

// ------------------------------------------------------------------ aristas declaradas

#[test]
fn las_aristas_se_declaran_y_no_se_infieren() {
    // El anuncio no lleva vecinos: recibir uno prueba que el emisor pudo alcanzarnos, no que nosotros
    // podamos alcanzarle. Este test fija que la topologia nace sin aristas.
    let topologia = TissueTopology::desde_anuncios(&[
        anuncio("a", &["qwen"], &[("qwen", "codigo")], 8080),
        anuncio("b", &["qwen"], &[("qwen", "codigo")], 8081),
    ]);
    assert!(topologia.edges.is_empty());
}

#[test]
fn una_celula_que_es_el_unico_camino_a_otra_es_critica() {
    // Aunque la otra tenga respaldo de skill, si solo se llega a ella por una celula, esa celula es
    // un punto unico de fallo de red.
    let mut topologia = TissueTopology::desde_anuncios(&[
        anuncio("puente", &["qwen"], &[("qwen", "codigo")], 8080),
        anuncio("hondo", &["qwen"], &[("qwen", "codigo")], 8081),
        anuncio("otro", &["qwen"], &[("qwen", "codigo")], 8082),
    ]);
    topologia.declarar_arista("puente", "hondo");
    topologia.declarar_arista("otro", "hondo");
    // `hondo` tiene dos caminos, asi que ni `puente` ni `otro` son criticos por red; pero las tres
    // cubren `codigo` con respaldo, asi que nadie es critico en total.
    assert_eq!(topologia.critical_cells(), Vec::<CellId>::new());
}

#[test]
fn el_unico_camino_hace_critico_al_puente() {
    let mut topologia = TissueTopology::desde_anuncios(&[
        anuncio("puente", &["qwen"], &[("qwen", "codigo")], 8080),
        anuncio("hondo", &["qwen"], &[("qwen", "codigo")], 8081),
    ]);
    topologia.declarar_arista("puente", "hondo");
    let criticas = topologia.critical_cells();
    assert!(
        criticas.contains(&"puente".to_owned()),
        "sin el puente, hondo queda aislado: {criticas:?}"
    );
}

// ------------------------------------------------------------------ la política de cascada

#[test]
fn con_dos_celulas_la_politica_es_escalar() {
    let topologia = TissueTopology::desde_anuncios(&[
        anuncio("a", &["qwen"], &[("qwen", "codigo")], 8080),
        anuncio("b", &["qwen"], &[("qwen", "codigo")], 8081),
    ]);
    assert_eq!(
        topologia.politica_para(&codigo()),
        PoliticaDeCascada::Escalar
    );
}

#[test]
fn con_una_sola_celula_la_cascada_deja_de_escalar() {
    // Escalar cuando no hay a donde es intentar elegir una celula que no existe. Aceptar la primera
    // es peor calidad y mejor disponibilidad: negar el unico servicio es peor que darlo.
    let topologia =
        TissueTopology::desde_anuncios(&[anuncio("a", &["qwen"], &[("qwen", "codigo")], 8080)]);
    assert_eq!(
        topologia.politica_para(&codigo()),
        PoliticaDeCascada::AceptarPrimera
    );
}

#[test]
fn sin_ninguna_celula_no_hay_politica() {
    let topologia =
        TissueTopology::desde_anuncios(&[anuncio("a", &["qwen"], &[("qwen", "codigo")], 8080)]);
    assert_eq!(
        topologia.politica_para(&matematicas()),
        PoliticaDeCascada::SinCobertura
    );
}

#[test]
fn la_politica_ignora_las_celulas_no_alcanzables() {
    // Un nodo sin ingress no puede atender, asi que no es un respaldo al que escalar.
    let topologia = TissueTopology::desde_anuncios(&[
        anuncio("a", &["qwen"], &[("qwen", "codigo")], 8080),
        anuncio("sin-ingress", &["qwen"], &[("qwen", "codigo")], 0),
    ]);
    assert_eq!(
        topologia.politica_para(&codigo()),
        PoliticaDeCascada::AceptarPrimera
    );
}

// ------------------------------------------------------------------ el resumen

#[test]
fn el_resumen_cuenta_lo_que_un_operador_necesita() {
    let topologia = TissueTopology::desde_anuncios(&[
        anuncio("a", &["qwen"], &[("qwen", "codigo")], 8080),
        anuncio("b", &["qwen"], &[("qwen", "codigo")], 8081),
        anuncio("c", &["qwen"], &[("qwen", "matematicas")], 8082),
        anuncio("relay", &["qwen"], &[("qwen", "codigo")], 0),
    ]);
    let resumen = topologia.resumen();
    assert_eq!(resumen.celulas, 4);
    assert_eq!(resumen.alcanzables, 3);
    assert_eq!(resumen.skills_cubiertas, 2);
    assert_eq!(resumen.skills_sin_cobertura, 0);
    assert_eq!(resumen.celulas_criticas, vec!["c".to_owned()]);
}

#[test]
fn un_tejido_vacio_no_revienta() {
    let topologia = TissueTopology::default();
    assert_eq!(topologia.critical_cells(), Vec::<CellId>::new());
    assert_eq!(topologia.redundancy_score(&codigo()), 0);
    assert_eq!(topologia.resumen().celulas, 0);
}
