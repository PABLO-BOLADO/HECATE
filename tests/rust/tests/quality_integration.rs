//! El juez de calidad y su banco de tareas, vistos **desde fuera** del paquete que los usa.
//!
//! # Qué demuestra este fichero
//!
//! Hasta la `v3.2.0` este test no se podía escribir. `quality.rs` y `benchmark_quality.rs` eran
//! módulos de `hecate-node`, un paquete que declara `[[bin]]` y **no** declara `[lib]`, así que
//! nada de fuera del binario podía nombrarlos: `use hecate_node::quality::…` no compilaba porque
//! `hecate_node` no era una biblioteca. La fila 25 de `docs/audit/divergences.md` lo tenía anotado
//! como deuda, y esto es la prueba de que está cerrada.
//!
//! Lo que se comprueba aquí no es que el juez sea bueno —no lo es, y su propio módulo lo dice—,
//! sino que **el trait, el contrato y el banco son alcanzables desde un crate de pruebas de
//! integración**. Si alguien vuelve a meter el juez dentro del binario, este fichero deja de
//! compilar y el fallo aparece antes que la deuda.

use mesh_quality::benchmark_quality::{Categoria, TAREAS, TaskSetEvaluator, tokens};
use mesh_quality::{MockEvaluator, QualityEvaluator};

#[test]
fn el_banco_de_tareas_es_visible_desde_fuera_y_esta_completo() {
    // Ciento cuarenta tareas, veinte por categoría y siete categorías. El recuento se comprueba
    // desde fuera porque es la cifra que citan los informes de `docs/benchmarks/quality.md`: si
    // alguien añade una tarea y no actualiza la documentación, el que miente es el informe.
    //
    // # Por que ya no son cien ni cinco categorias
    //
    // El prompt 48 amplio el banco de 100 a 140 tareas y anadio `Depuracion` y `UsoHerramientas`,
    // porque el perfil de una celula tiene cuatro dimensiones y el banco solo cubria tres de ellas:
    // el reparto por carencia no podia elegir nada en dos dimensiones que no se median. Este test se
    // quedo en las cifras viejas y llevaba desde entonces en rojo, que es justo lo que el test
    // existe para impedir — que el informe y el banco se separen.
    assert_eq!(TAREAS.len(), 140, "el banco declara ciento cuarenta tareas");
    for categoria in [
        Categoria::Matematicas,
        Categoria::Codigo,
        Categoria::Conocimiento,
        Categoria::Creatividad,
        Categoria::Razonamiento,
        Categoria::Depuracion,
        Categoria::UsoHerramientas,
    ] {
        let cuantas = TAREAS.iter().filter(|t| t.categoria == categoria).count();
        assert_eq!(cuantas, 20, "{categoria:?} debería tener veinte tareas");
    }

    // Los identificadores son estables y únicos: los informes citan `m01`, no el enunciado.
    let mut ids: Vec<&str> = TAREAS.iter().map(|t| t.id).collect();
    let total = ids.len();
    ids.sort_unstable();
    ids.dedup();
    assert_eq!(ids.len(), total, "hay identificadores repetidos");

    // Y cada `keywords` tiene que ser de verdad los tokens de su referencia. Sin esta comprobación,
    // una errata en una lista haría que la tarea no pudiera puntuar 1,0 contra su propia
    // referencia, y el fallo aparecería como un problema del scorer.
    for tarea in &TAREAS {
        if tarea.categoria == Categoria::Creatividad {
            continue;
        }
        let en_la_referencia = tokens(tarea.referencia);
        for keyword in tarea.keywords {
            assert!(
                en_la_referencia.iter().any(|token| token == keyword),
                "la palabra clave {keyword:?} de {} no aparece en su referencia",
                tarea.id
            );
        }
    }
}

#[test]
fn el_juez_de_referencia_puntua_cualquier_prompt_sin_necesitar_el_banco() {
    // La diferencia entre los dos jueces del crate, dicha en un test: `MockEvaluator` no necesita
    // referencia y por eso puede puntuar en el camino real de la petición.
    let juez: &dyn QualityEvaluator = &MockEvaluator::new();

    let prompt = "¿cuánto es siete por seis?";
    let contesta = juez.score(prompt, "siete por seis son cuarenta y dos");
    let se_va_por_las_ramas = juez.score(prompt, "siete");
    assert!(
        contesta > se_va_por_las_ramas,
        "una respuesta que contesta tiene que puntuar más que una que no: {contesta} vs {se_va_por_las_ramas}"
    );

    // El contrato del trait, comprobado desde fuera: `[0, 1]` y respuesta vacía = 0.
    for candidata in [
        "",
        "siete",
        "siete por seis son cuarenta y dos",
        "lorem ipsum dolor",
    ] {
        let nota = juez.score(prompt, candidata);
        assert!(
            (0.0..=1.0).contains(&nota),
            "la puntuación de {candidata:?} se sale del contrato: {nota}"
        );
    }
    assert!(
        juez.score(prompt, "").abs() < f32::EPSILON,
        "una respuesta vacía vale cero sin más cuentas"
    );
}

#[test]
fn el_juez_del_banco_solo_puntua_su_banco_y_lo_dice_devolviendo_cero() {
    // Es la limitación central del instrumento, y se comprueba en vez de confiar en el docstring:
    // ante un prompt que no está en `TAREAS` devuelve 0,0, así que **no** puede ser el juez del
    // camino real (puntuaría a todos los candidatos igual y el agregador elegiría por índice).
    let juez = TaskSetEvaluator;

    let tarea = TAREAS
        .first()
        .expect("el banco declara cien tareas y no está vacío");
    assert!(
        (juez.score(tarea.prompt, tarea.referencia) - 1.0).abs() < 1e-6,
        "una tarea puntuada contra su propia referencia tiene que dar 1,0"
    );
    assert!(
        juez.score("una pregunta que no está en el banco", tarea.referencia)
            .abs()
            < f32::EPSILON,
        "fuera del banco, el juez devuelve cero y no inventa una nota"
    );

    // Y la categoría creativa no puntúa por Jaccard: no tiene una respuesta única contra la que
    // comparar, así que mide longitud con condición de contenido. Una respuesta corta saca cero.
    let creativa = TAREAS
        .iter()
        .find(|t| t.categoria == Categoria::Creatividad)
        .expect("hay veinte tareas creativas");
    assert!(
        juez.score(creativa.prompt, "corto").abs() < f32::EPSILON,
        "menos de diez palabras no se da por completa"
    );
}
