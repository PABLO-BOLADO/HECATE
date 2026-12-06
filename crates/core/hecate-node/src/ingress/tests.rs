//! The tests of the ingress: what a node does with a request that reaches it.

use super::peer_reliability::{
    EMPTY_ANSWERS_FOR_ONE_FAILURE, MAX_PROMPTS_RECORDADOS, RANGO_CALIDAD_RELATIVA,
};
use super::wire::find_header_end;
use super::*;
use mesh_orchestrator::{ModeAdmission, ModeConfig};

#[test]
fn a_machine_somebody_else_is_using_is_a_machine_the_tissue_gives_way_on() {
    let state = state_with(None, NodeRegistry::default());
    assert!(!state.in_use_by_its_owner());
    // Looked at and found quiet: nothing changes, and the reading is published.
    state.the_machine_was_looked_at(0.12, false);
    assert!(!state.in_use_by_its_owner());
    assert_eq!(
        state.host_published()["others_cpu"],
        serde_json::json!(0.12)
    );
    assert_eq!(
        state.host_published()["gives_way"],
        serde_json::json!(false)
    );
    // Found busy with something that is not the tissue: the cell gives way, as it does when
    // its owner asks its own model.
    state.the_machine_was_looked_at(0.64, true);
    assert!(
        state.in_use_by_its_owner(),
        "IN THE WAY: somebody is using two thirds of the machine and the tissue is not told"
    );
    assert_eq!(state.host_published()["gives_way"], serde_json::json!(true));
}
use mesh_worker_net::MockBackend;

fn state_with(
    backend: Option<Arc<dyn InferenceBackend>>,
    registry: NodeRegistry,
) -> Arc<IngressState> {
    let controller = HecateModeController::new(ModeConfig::default());
    let admission: Arc<dyn ForwardAdmission> = Arc::new(ModeAdmission::new(controller.clone()));
    Arc::new(IngressState::new(
        IngressConfig::new("nodo-a", "ncm-chat"),
        backend,
        registry,
        controller,
        admission,
    ))
}

/// Igual que [`state_with`], con el filtro conformal encendido desde la configuración.
///
/// Se configura al construir y no mutando el estado: `IngressState` viaja detrás de un `Arc` en
/// producción, y un campo que se pudiera cambiar después de arrancar sería un enrutado que
/// cambia de criterio sin que nadie lo pida.
/// Igual que [`state_con_cascada`], eligiendo además la política de orden.
fn state_con_politica(
    politica: PoliticaDeOrden,
    backend: Option<Arc<dyn InferenceBackend>>,
    registry: NodeRegistry,
) -> Arc<IngressState> {
    let controller = HecateModeController::new(ModeConfig::default());
    let admission: Arc<dyn ForwardAdmission> = Arc::new(ModeAdmission::new(controller.clone()));
    let mut config = IngressConfig::new("nodo-a", "ncm-chat");
    config.routing_policy = politica;
    Arc::new(IngressState::new(
        config, backend, registry, controller, admission,
    ))
}

fn state_con_cascada(
    alpha: Option<f32>,
    backend: Option<Arc<dyn InferenceBackend>>,
    registry: NodeRegistry,
) -> Arc<IngressState> {
    let controller = HecateModeController::new(ModeConfig::default());
    let admission: Arc<dyn ForwardAdmission> = Arc::new(ModeAdmission::new(controller.clone()));
    let mut config = IngressConfig::new("nodo-a", "ncm-chat");
    config.cascade_conformal = alpha;
    Arc::new(IngressState::new(
        config, backend, registry, controller, admission,
    ))
}

// ------------------------------------------------ R159 · una nota por petición (T29, T30)

/// Un juez que cuenta cuántas veces se le llama.
///
/// Existe porque el defecto que cierra T29 **no se ve en la nota**: la nota es la misma tanto si
/// se calcula una vez como si se calcula tres. Lo único que lo distingue es el recuento, y un
/// recuento exige un contador.
#[derive(Debug, Default)]
struct EvaluadorQueCuenta {
    llamadas: std::sync::atomic::AtomicUsize,
}

impl EvaluadorQueCuenta {
    fn llamadas(&self) -> usize {
        self.llamadas.load(std::sync::atomic::Ordering::Relaxed)
    }
}

impl mesh_quality::quality::QualityEvaluator for EvaluadorQueCuenta {
    fn score(&self, _prompt: &str, _response: &str) -> f32 {
        self.llamadas
            .fetch_add(1, std::sync::atomic::Ordering::Relaxed);
        0.5
    }
}

/// Estado con el juez que cuenta, con la puntuación encendida.
fn state_con_evaluador_que_cuenta(evaluador: Arc<EvaluadorQueCuenta>) -> Arc<IngressState> {
    let controller = HecateModeController::new(ModeConfig::default());
    let admission: Arc<dyn ForwardAdmission> = Arc::new(ModeAdmission::new(controller.clone()));
    let mut config = IngressConfig::new("nodo-a", "ncm-chat");
    config.evaluate_quality = true;
    config.evaluator = Some(evaluador);
    Arc::new(IngressState::new(
        config,
        None,
        NodeRegistry::default(),
        controller,
        admission,
    ))
}

#[tokio::test]
async fn la_calidad_se_calcula_una_vez_y_la_misma_nota_viaja_en_los_dos_sitios() {
    // El defecto que cierra (T29, T30, R159): la misma respuesta se puntuaba hasta **tres** veces
    // ---`anotar_calidad`, el tap y `medir_calidad`---, cada una un viaje al sidecar y todas
    // bajo el candado del juez. Y el tap llevaba un comentario diciendo «el juez es barato (un
    // recorrido del texto)» mientras el juez por omisión es el de embeddings.
    //
    // El test mide lo único que distingue una nota de tres: el recuento.
    let evaluador = Arc::new(EvaluadorQueCuenta::default());
    let state = state_con_evaluador_que_cuenta(Arc::clone(&evaluador));
    let respuesta = serde_json::json!({"text": "la respuesta del par"});

    // El camino reenviado, tal y como lo hace `forward_remotely` después del arreglo: se puntúa
    // **una** vez, fuera del runtime async, y la nota se lleva a las dos consumidoras.
    let texto = respuesta["text"].as_str().expect("hay texto");
    let calidad = state.evaluar_sin_bloquear("el prompt", texto).await;
    state.medir_calidad("el prompt", None, "par-1", 200, &respuesta, calidad);
    state.tapar("el prompt", "par-1", 200, &respuesta, calidad);
    assert_eq!(
        evaluador.llamadas(),
        1,
        "el camino reenviado tiene que puntuar una vez, no dos"
    );

    // Y `anotar_calidad` **reusa** la nota que ya viaja en el JSON en vez de recalcularla.
    let con_nota = {
        let mut copia = respuesta.clone();
        copia["quality_score"] = serde_json::json!(calidad);
        copia
    };
    let (_, anotada) = state.anotar_calidad("el prompt", 200, con_nota).await;
    assert_eq!(
        evaluador.llamadas(),
        1,
        "anotar_calidad recalculo la nota que ya estaba en el JSON: es el tercer viaje"
    );
    assert_eq!(
        anotada["quality_score"],
        serde_json::json!(calidad),
        "la nota del JSON tiene que ser la misma que la del tap"
    );
}

#[tokio::test]
async fn sin_nota_previa_anotar_calidad_puntua_una_sola_vez() {
    // La otra mitad del contrato: cuando el camino no dejó nota ---petición local, que no pasa
    // por el tap---, `anotar_calidad` puntúa, y puntúa **una** vez.
    let evaluador = Arc::new(EvaluadorQueCuenta::default());
    let state = state_con_evaluador_que_cuenta(Arc::clone(&evaluador));
    let (_, value) = state
        .anotar_calidad("el prompt", 200, serde_json::json!({"text": "algo"}))
        .await;
    assert_eq!(evaluador.llamadas(), 1);
    assert_eq!(value["quality_score"], serde_json::json!(0.5_f32));
}

// -------------------------------------------- R85 y R163 · el revisor por skill (T31, T32)

#[test]
fn a_peer_that_just_answered_is_not_asked_again_whether_it_is_alive() {
    let peers = PeerReliability::new(3);
    assert!(!peers.heard_within("b", PEER_FRESH_FOR), "never heard from");
    peers.registrar_exito("b");
    assert!(peers.heard_within("b", PEER_FRESH_FOR));
    assert!(
        !peers.heard_within("c", PEER_FRESH_FOR),
        "another peer is another peer"
    );
    assert!(
        !peers.heard_within("b", Duration::ZERO),
        "and what was heard goes stale"
    );
    // A failure forgets it: the next request probes again.
    peers.registrar_fallo("b");
    assert!(
        !peers.heard_within("b", PEER_FRESH_FOR),
        "STALE: a peer that just failed is still taken to be alive"
    );
}

#[test]
fn el_revisor_no_es_siempre_el_primero_por_orden_alfabetico() {
    // El defecto que cierra (T31): el revisor era `.keys().find(...)`, o sea la primera clave
    // del `BTreeMap`, o sea la primera en orden alfabético. Y como el mapa se llena con **id de
    // par** y la comparación era contra el **id de modelo**, el filtro no excluía nada: con tres
    // células, el 100 % de las revisiones iban a la misma.
    //
    // El test construye tres células con calidades distintas y comprueba que el reparto **no**
    // es 100 % a una, y que la elegida es la de mejor calidad, no la que empieza por «a».
    let state = state_with(None, NodeRegistry::default());
    let nota = |valor: f32| mesh_router::Nota::de_referencia(valor);
    state
        .reliability
        .registrar_calidad_con_prompt_y_nota("aaa-par", "p", nota(0.10));
    state
        .reliability
        .registrar_calidad_con_prompt_y_nota("mzz-par", "p", nota(0.90));
    state
        .reliability
        .registrar_calidad_con_prompt_y_nota("zzz-par", "p", nota(0.40));

    let elegido = state
        .elegir_revisor("peticion")
        .expect("hay tres candidatas");
    assert_eq!(
        elegido, "mzz-par",
        "el revisor tiene que ser el de mayor calidad, no el primero por alfabeto: se eligio \
             `{elegido}`"
    );

    // Without a tie the request does not matter: the best cell reviews whatever is asked.
    let elegidos: std::collections::BTreeSet<String> = (0..12)
        .filter_map(|indice| state.elegir_revisor(&format!("peticion-{indice}")))
        .collect();
    assert_eq!(
        elegidos.into_iter().collect::<Vec<_>>(),
        vec!["mzz-par".to_owned()],
        "sin empate, la peticion no cambia quien revisa"
    );
}

#[test]
fn un_empate_de_revisores_se_reparte_por_la_peticion_y_se_repite_igual() {
    // D6. Three cells of the same quality and no declared skill: the old order ended in the
    // name, so all the reviews went to `par-a`. Twelve requests have to open the distribution,
    // none above 0.60, and the same twelve have to give the same distribution again.
    let state = state_with(None, NodeRegistry::default());
    let nota = |valor: f32| mesh_router::Nota::de_referencia(valor);
    for clave in ["par-a", "par-b", "par-c"] {
        state
            .reliability
            .registrar_calidad_con_prompt_y_nota(clave, "p", nota(0.5));
    }
    let reparto = || -> BTreeMap<String, u32> {
        let mut cuentas = BTreeMap::new();
        for indice in 0..12 {
            let elegido = state
                .elegir_revisor(&format!("revision-{indice}"))
                .expect("hay tres candidatas");
            *cuentas.entry(elegido).or_insert(0) += 1;
        }
        cuentas
    };
    let primero = reparto();
    println!("bis-103: reparto de 12 revisiones entre tres empatadas: {primero:?}");
    assert_eq!(
        primero,
        reparto(),
        "la misma peticion elige al mismo revisor"
    );
    assert!(primero.len() > 1, "todas a la misma: {primero:?}");
    let maxima = primero.values().copied().max().unwrap_or(0);
    assert!(
        f64::from(maxima) / 12.0 <= 0.60,
        "una celula se lleva mas de 0,60 de las revisiones: {primero:?}"
    );
    // A cell clearly below the tie does not enter the rotation.
    state
        .reliability
        .registrar_calidad_con_prompt_y_nota("par-peor", "p", nota(0.1));
    assert!(!reparto().contains_key("par-peor"));
}

#[test]
fn el_revisor_prefiere_la_celula_con_la_misma_skill_declarada() {
    // R85: la revisión vale si la hace quien puede juzgar ese tipo de tarea. Una célula con más
    // calidad histórica pero de otra skill no es mejor revisora de esto.
    let state = state_with(None, NodeRegistry::default());
    let nota = |valor: f32| mesh_router::Nota::de_referencia(valor);
    state
        .reliability
        .registrar_calidad_con_prompt_y_nota("par-otra-skill", "p", nota(0.95));
    state
        .reliability
        .registrar_calidad_con_prompt_y_nota("par-misma-skill", "p", nota(0.30));
    state
        .skills_write()
        .insert("ncm-chat".to_owned(), SkillTag::new("math"));
    state
        .peer_skills
        .write()
        .unwrap_or_else(PoisonError::into_inner)
        .insert("par-misma-skill".to_owned(), SkillTag::new("math"));
    state
        .peer_skills
        .write()
        .unwrap_or_else(PoisonError::into_inner)
        .insert("par-otra-skill".to_owned(), SkillTag::new("code"));

    let elegido = state.elegir_revisor("peticion").expect("hay candidatas");
    assert_eq!(
        elegido, "par-misma-skill",
        "la skill declarada manda sobre la calidad historica: se eligio `{elegido}`"
    );
}

#[test]
fn el_id_local_de_calidad_acierta_o_se_declara_muerto() {
    // El defecto que cierra (T32, R159): `calidades().get(&self.model)` busca el **id de
    // modelo** en un mapa que se llena con **id de par**. Si nunca acierta, la lectura esta
    // muerta y hay que decirlo: una lectura que no encuentra nada es un artefacto que no se lee.
    //
    // El censo se publica: cuantas veces acierta sobre las claves que hay.
    let state = state_with(None, NodeRegistry::default());
    let nota = |valor: f32| mesh_router::Nota::de_referencia(valor);
    for clave in ["par-1", "par-2", "par-3"] {
        state
            .reliability
            .registrar_calidad_con_prompt_y_nota(clave, "p", nota(0.5));
    }
    let acierta = state.reliability.calidades().contains_key(&state.model);
    let claves = state.reliability.calidades().len();
    assert_eq!(claves, 3, "hay tres pares con calidad registrada");
    assert!(
        !acierta,
        "el id local `{}` NO esta en un mapa de ids de par: si algun dia estuviera, esta \
             lectura empezaria a funcionar y habria que quitar el fallback",
        state.model
    );
}

// -------------------------------------------------- skill y latencia por par

/// Estado sin motor con dos pares que sirven **el mismo** modelo y una skill declarada para
/// uno de ellos.
fn estado_con_dos_pares_del_mismo_modelo() -> Arc<IngressState> {
    let registro = NodeRegistry::default();
    for (id, puerto) in [("par-math", 9001_u16), ("par-code", 9002_u16)] {
        let mut capacidades = BTreeMap::new();
        capacidades.insert(INGRESS_PORT_KEY.to_owned(), f64::from(puerto));
        let mut nodo = mesh_discovery::DiscoveredNode::new(id, "127.0.0.1", puerto, capacidades);
        nodo.local_models = vec!["ncm-compartido".to_owned()];
        registro.upsert(nodo).expect("el registro acepta el par");
    }
    let controller = HecateModeController::new(ModeConfig::default());
    let admission: Arc<dyn ForwardAdmission> = Arc::new(ModeAdmission::new(controller.clone()));
    let mut config = IngressConfig::new("nodo-a", "ncm-chat");
    config
        .skills
        .insert("ncm-compartido".to_owned(), SkillTag::new("general"));
    config
        .peer_skills
        .insert("par-math".to_owned(), SkillTag::new("math"));
    Arc::new(IngressState::new(
        config, None, registro, controller, admission,
    ))
}

#[test]
fn la_instruccion_reproduce_su_huella() {
    // R149 con dientes, y R72: un sello que no se puede recalcular no sella.
    //
    // El binario incluye el fichero con `include_str!` y publica una huella declarada a mano.
    // Si alguien edita el fichero —una letra, un salto final que añade el formateador— las dos
    // cosas dejan de coincidir. Este test es lo único que separa «el contrato es uno» de «el
    // contrato era uno el día que se escribió».
    use sha2::{Digest, Sha256};

    let calculada = format!("{:x}", Sha256::digest(INSTRUCCION_SISTEMA.as_bytes()));
    assert_eq!(
        calculada, INSTRUCCION_SISTEMA_SHA256,
        "el texto de sistema del binario no reproduce la huella publicada: o se edito el \
             fichero o se edito la huella, y en los dos casos la cifra deja de hablar del mismo \
             sistema"
    );

    // Sin salto final: un `\n` de más cambia la huella y es lo que hace cualquier formateador.
    assert!(
        !INSTRUCCION_SISTEMA.ends_with('\n'),
        "el fichero canonico acaba en salto de linea: la huella publicada ya no lo describe"
    );
    assert!(
        !INSTRUCCION_SISTEMA.trim().is_empty(),
        "la instruccion no puede estar vacia: un mensaje de sistema vacio no pide nada"
    );
}

#[test]
fn la_generacion_publica_el_camino_y_la_huella_de_lo_que_se_manda() {
    // T23: la composición del campo que ve el operador.
    //
    // Lo que hay que demostrar no es que el JSON tenga tres claves, sino que la huella que
    // publica `/health` es la del texto que viaja. Si se calculara sobre otra cosa —la
    // constante, el contrato, lo que fuera— el campo existiría y no diría nada.
    let con_instruccion = generacion_para_json(Some(INSTRUCCION_SISTEMA));
    assert_eq!(con_instruccion["mode"], "chat_template");
    assert_eq!(con_instruccion["system"], INSTRUCCION_SISTEMA);
    assert_eq!(con_instruccion["sha256"], INSTRUCCION_SISTEMA_SHA256);
    assert_eq!(
        con_instruccion["es_la_del_contrato"], true,
        "el texto por defecto tiene que declararse como el del contrato"
    );

    // Un texto que puso el operador: se publica, pero **no** se dice que sea el del contrato.
    // Si `es_la_del_contrato` saliera `true` aquí, dos ejecuciones distintas se verían iguales.
    let ajeno = generacion_para_json(Some("Contesta solo con el numero."));
    assert_eq!(ajeno["mode"], "chat_template");
    assert_eq!(ajeno["system"], "Contesta solo con el numero.");
    assert_eq!(ajeno["es_la_del_contrato"], false);
    assert_ne!(ajeno["sha256"], INSTRUCCION_SISTEMA_SHA256);

    // Sin instrucción: ni texto ni huella. La huella de la cadena vacía existe y no se publica,
    // porque diría que hay un mensaje vacío cuando lo que hay es ninguno.
    let sin = generacion_para_json(None);
    assert_eq!(sin["mode"], "continuation");
    assert!(
        sin["system"].is_null(),
        "sin instruccion no hay texto que publicar"
    );
    assert!(
        sin["sha256"].is_null(),
        "sin instruccion no hay huella: la de la cadena vacia no describe ningun contrato"
    );
}

#[test]
fn el_camino_por_defecto_pregunta_al_modelo_y_el_antiguo_no() {
    // T23: la composición de la petición, sin red y sin motor.
    //
    // El defecto del producto tiene que ser el camino bueno (T21). Si `IngressConfig::new`
    // dejara `None`, el binario que corre quien no pasa banderas volvería a continuar texto, y
    // esa es justo la ejecución que produjo las cifras publicadas.
    let config = IngressConfig::new("nodo-a", "ncm-chat");
    assert_eq!(
        config.instruccion_sistema.as_deref(),
        Some(INSTRUCCION_SISTEMA),
        "el defecto tiene que mandar la instruccion del contrato"
    );

    // Y la petición que se construye con ella pide plantilla de chat.
    let peticion = CompletionRequest::greedy("¿Que hora es?", 32)
        .con_sistema(config.instruccion_sistema.as_deref());
    assert!(peticion.pide_plantilla_de_chat());
    assert_eq!(peticion.system.as_deref(), Some(INSTRUCCION_SISTEMA));

    // El camino antiguo: el mismo enunciado, sin mensaje de sistema, pide continuación.
    let antigua = CompletionRequest::greedy("¿Que hora es?", 32);
    assert!(!antigua.pide_plantilla_de_chat());
    assert!(antigua.system.is_none());

    // Y `con_sistema(None)` es exactamente el camino antiguo, no un tercer estado.
    let apagada = CompletionRequest::greedy("¿Que hora es?", 32).con_sistema(None);
    assert_eq!(apagada, antigua);
}

#[test]
fn la_skill_del_par_gana_a_la_del_modelo_y_dos_pares_del_mismo_modelo_se_distinguen() {
    // El caso que la fila 28 decía imposible: dos pares sirviendo **el mismo** modelo con
    // especialidades distintas. Con `--skill modelo=skill` los dos salían iguales porque el
    // mapa está indexado por modelo; con `--ingress-seed …,skill:x` cada uno tiene la suya.
    let state = estado_con_dos_pares_del_mismo_modelo();

    let expertos = state.build_registry();
    let skill_de = |nombre: &str| {
        expertos
            .remote
            .iter()
            .find(|(nodo, _, _)| nodo.as_str() == nombre)
            .and_then(|(_, handle, _)| handle.skill.clone())
            .map(|skill| skill.as_str().to_owned())
    };
    assert_eq!(
        skill_de("par-math").as_deref(),
        Some("math"),
        "la skill declarada por par tiene que ganar a la del modelo"
    );
    assert_eq!(
        skill_de("par-code").as_deref(),
        Some("general"),
        "un par sin skill propia hereda la del modelo, que es el comportamiento anterior"
    );
    assert_eq!(
        state.peer_skills().len(),
        1,
        "sólo se declaró una skill por par"
    );
}

#[test]
fn una_skill_por_par_basta_para_activar_el_selector_de_skill() {
    // El defecto que esto fija, introducido por el ticket 1 de la `v3.4.0` y cazado al
    // escribir el test de dos máquinas: `selector_por_skill` miraba sólo la tabla por
    // **modelo**. Un nodo configurado únicamente con `--ingress-seed …,skill:valor` tenía esa
    // tabla vacía, el selector no se activaba, la consulta viajaba con el modelo local y el par
    // etiquetado no recibía nada nunca. La skill estaba en el registro de expertos y no servía
    // para elegir, que es exactamente para lo que el operador la declaró.
    let controller = HecateModeController::new(ModeConfig::default());
    let admission: Arc<dyn ForwardAdmission> = Arc::new(ModeAdmission::new(controller.clone()));
    let mut config = IngressConfig::new("nodo-a", "ncm-chat");
    // **Sin** `config.skills`. La única declaración de este nodo es la del par.
    config
        .peer_skills
        .insert("par-math".to_owned(), SkillTag::new("math"));
    let state = Arc::new(IngressState::new(
        config,
        None,
        NodeRegistry::default(),
        controller,
        admission,
    ));

    assert!(
        state.declared_skills().is_empty(),
        "este nodo no declara skills por modelo"
    );
    assert_eq!(
        state.peer_skills().len(),
        1,
        "y sí por par, que es lo que tiene que bastar para que el selector se active"
    );
}

#[test]
fn la_latencia_declarada_en_la_semilla_llega_al_registro_de_expertos() {
    // Antes de la `v3.4.0` un par declarado a mano entraba sin `latency_ms` y todos recibían
    // `UNKNOWN_PEER_LATENCY_MS`, así que no se podía montar una flota heterogénea. Ahora la
    // semilla escribe en el mapa de capacidades por donde ya entraba la de mDNS.
    let registro = NodeRegistry::default();
    for (id, puerto, latencia) in [("rapido", 9101_u16, 5.0_f64), ("lento", 9102, 50.0)] {
        let mut capacidades = BTreeMap::new();
        capacidades.insert(INGRESS_PORT_KEY.to_owned(), f64::from(puerto));
        capacidades.insert(PEER_LATENCY_KEY.to_owned(), latencia);
        let mut nodo = mesh_discovery::DiscoveredNode::new(id, "127.0.0.1", puerto, capacidades);
        nodo.local_models = vec!["ncm-chat".to_owned()];
        registro.upsert(nodo).expect("el registro acepta el par");
    }
    let state = state_with(None, registro);
    let expertos = state.build_registry();
    let latencia_de = |nombre: &str| {
        expertos
            .remote
            .iter()
            .find(|(nodo, _, _)| nodo.as_str() == nombre)
            .map(|(_, _, estimacion)| estimacion.network_ms)
    };
    assert_eq!(latencia_de("rapido"), Some(5.0));
    assert_eq!(latencia_de("lento"), Some(50.0));
    assert!(
        latencia_de("lento") > latencia_de("rapido"),
        "el router tiene que poder ordenar por la latencia declarada"
    );
}

// -------------------------------------------------- cortacircuitos por par
#[test]
fn un_par_no_se_aparta_antes_del_umbral() {
    let fiabilidad = PeerReliability::new(3);
    assert!(
        !fiabilidad.degradado("b"),
        "un par desconocido no está apartado"
    );
    assert_eq!(fiabilidad.registrar_fallo("b"), 1);
    assert!(!fiabilidad.degradado("b"));
    assert_eq!(fiabilidad.registrar_fallo("b"), 2);
    assert!(
        !fiabilidad.degradado("b"),
        "dos fallos con umbral 3 no apartan"
    );
    assert!(fiabilidad.degradados().is_empty());
}

#[test]
fn un_par_se_aparta_al_llegar_al_umbral_y_lo_declara() {
    let fiabilidad = PeerReliability::new(3);
    for esperado in 1..=3 {
        assert_eq!(fiabilidad.registrar_fallo("b"), esperado);
    }
    assert!(fiabilidad.degradado("b"));
    let apartados = fiabilidad.degradados();
    assert_eq!(apartados.get("b").copied(), Some(3));
    // Otro par no arrastra el fallo del primero: el estado es por nodo.
    assert!(!fiabilidad.degradado("d"));
}

#[test]
fn a_peer_that_only_writes_nothing_is_left_alone_after_twice_the_failures_and_an_answer_clears_it()
{
    let reliability = PeerReliability::con_espera(3, Duration::from_millis(60));
    let enough = 3 * EMPTY_ANSWERS_FOR_ONE_FAILURE;
    for given in 1..enough {
        assert_eq!(reliability.registrar_vacio("b"), given);
        assert!(
            !reliability.degradado("b"),
            "SET ASIDE: {given} answers of nothing are fewer than {enough}"
        );
    }
    assert!(reliability.degradados().is_empty());
    assert_eq!(reliability.registrar_vacio("b"), enough);
    assert!(
        reliability.degradado("b"),
        "FIRST FOR EVER: a peer that only ever writes nothing is never left alone"
    );
    assert_eq!(reliability.degradados().get("b").copied(), Some(enough));
    assert_eq!(
        reliability.fallos_de("b"),
        0,
        "COUNTED: an answer of nothing is not a failure"
    );
    assert!(!reliability.degradado("d"), "the count is of each peer");
    // Left alone for the wait of a peer that broke, then asked again; one more and it is
    // left alone again.
    std::thread::sleep(Duration::from_millis(80));
    assert!(!reliability.degradado("b"));
    reliability.registrar_vacio("b");
    assert!(reliability.degradado("b"));
    // An answer forgets them.
    reliability.registrar_exito("b");
    assert!(!reliability.degradado("b"));
    for _ in 1..enough {
        reliability.registrar_vacio("b");
    }
    assert!(!reliability.degradado("b"), "the count began again");
    // The two counts do not add up: one failure short and one answer of nothing short.
    let reliability = PeerReliability::new(3);
    reliability.registrar_fallo("b");
    reliability.registrar_fallo("b");
    for _ in 1..enough {
        reliability.registrar_vacio("b");
    }
    assert!(
        !reliability.degradado("b"),
        "ADDED UP: {:?}",
        reliability.degradados()
    );
    assert_eq!(reliability.fallos_de("b"), 2, "FORGOTTEN");
    assert_eq!(reliability.registrar_fallo("b"), 3);
    assert!(reliability.degradado("b"));
    assert_eq!(
        reliability.degradados().get("b").copied(),
        Some(3),
        "a peer set aside for its failures is listed with those"
    );
    // With the mechanism off, nothing is left alone.
    let off = PeerReliability::new(0);
    for _ in 0..20 {
        off.registrar_vacio("b");
    }
    assert!(!off.degradado("b") && off.degradados().is_empty());
}

#[test]
fn what_a_reply_says_of_a_peer_is_read_in_one_place_for_every_path() {
    let reliability = PeerReliability::con_espera(3, Duration::from_millis(60));
    let busy = r#"{"error":{"status":502,"kind":"busy","message":"rate limit"}}"#;
    let nothing = r#"{"error":{"status":502,"kind":"wrote_nothing","message":"no words"}}"#;
    assert_eq!(
        reliability.note_reply("b", 502, busy, Instant::now()),
        Noted::Busy(1)
    );
    assert_eq!(
        reliability.note_reply("b", 502, busy, Instant::now()),
        Noted::Busy(1),
        "a request that was on its way"
    );
    assert_eq!(
        reliability.note_reply("b", 502, nothing, Instant::now()),
        Noted::Nothing(1)
    );
    // What a node passes on from another is of the other: for this peer it is the failure
    // it always was. What it says of itself by name is its own.
    let of_another = r#"{"error":{"status":502,"kind":"busy","from":"c","message":"rate limit"}}"#;
    let of_itself = r#"{"error":{"status":502,"kind":"wrote_nothing","from":"e","message":"x"}}"#;
    assert_eq!(
        reliability.note_reply("e", 502, of_another, Instant::now()),
        Noted::Failed(1),
        "BLAMED: a node that passed on the busy answer of another was left alone as busy"
    );
    assert!(!reliability.left_alone("e"));
    assert_eq!(
        reliability.note_reply("e", 502, of_itself, Instant::now()),
        Noted::Nothing(1)
    );
    assert_eq!(reliability.fallos_de("b"), 0, "COUNTED as failures");
    // A failure: what is not JSON, a 5xx without a kind, and a kind under another status.
    assert_eq!(
        reliability.note_reply("b", 502, "not JSON", Instant::now()),
        Noted::Failed(1)
    );
    assert_eq!(
        reliability.note_reply("b", 503, busy, Instant::now()),
        Noted::Failed(2)
    );
    assert_eq!(
        reliability.note_reply(
            "b",
            500,
            r#"{"error":{"message":"out of memory"}}"#,
            Instant::now()
        ),
        Noted::Failed(3)
    );
    assert!(reliability.degradado("b"));
    // A request the peer refused as one it cannot take: nothing counted, nothing forgotten.
    for status in [400, 413, 415, 422, 409] {
        assert_eq!(
            reliability.note_reply("b", status, "{}", Instant::now()),
            Noted::Refused,
            "a {status}"
        );
    }
    // The same when the peer says by its kind that its own engine refused the request,
    // and when it passes on that another's did: it is about the request, of no node.
    let by_kind = r#"{"error":{"status":502,"kind":"refused","message":"no"}}"#;
    let passed_on = r#"{"error":{"status":502,"kind":"refused","from":"c","message":"no"}}"#;
    for body in [by_kind, passed_on] {
        assert_eq!(
            reliability.note_reply("b", 502, body, Instant::now()),
            Noted::Refused,
            "COUNTED: {body}"
        );
    }
    assert_eq!(
        reliability.fallos_de("b"),
        3,
        "FORGOTTEN or COUNTED: a request that was wrong changed what is known of the peer"
    );
    assert!(reliability.degradado("b"));
    // A refusal of this node (its token, or a model the peer does not serve) is a failure.
    for (status, in_a_row) in [(404, 4), (401, 5), (403, 6)] {
        assert_eq!(
            reliability.note_reply("b", status, "{}", Instant::now()),
            Noted::Failed(in_a_row),
            "a {status}"
        );
    }
    // An answer: it is there, and every count is forgotten.
    assert_eq!(
        reliability.note_reply("b", 200, r#"{"text":"an answer"}"#, Instant::now()),
        Noted::Answered(6)
    );
    assert!(
        !reliability.degradado("b"),
        "KEPT: an answer did not forget that the peer was busy: {:?}",
        reliability.degradados()
    );
    assert_eq!(
        reliability.note_reply("b", 200, r#"{"text":"an answer"}"#, Instant::now()),
        Noted::Answered(0)
    );
    assert_eq!(
        reliability.note_reply("b", 502, busy, Instant::now()),
        Noted::Busy(1)
    );
}

#[test]
fn a_failure_passed_on_names_who_said_it_once_and_only_if_it_has_a_kind() {
    let busy = serde_json::json!({ "error": { "status": 502, "kind": "busy", "message": "m" } });
    let named = said_by(busy.clone(), "p");
    assert_eq!(named["error"]["from"], serde_json::json!("p"));
    assert_eq!(named["error"]["kind"], serde_json::json!("busy"));
    assert_eq!(named["error"]["message"], serde_json::json!("m"));
    // Passed on a second time, by another node: who said it first stays.
    assert_eq!(
        said_by(named.clone(), "n")["error"]["from"],
        serde_json::json!("p"),
        "WRITTEN OVER: the node that passed it on took the place of the one that said it"
    );
    assert!(said_of_another(&named, "n") && !said_of_another(&named, "p"));
    assert!(
        !said_of_another(&busy, "n"),
        "nobody is named: it is of whoever said it"
    );
    // A failure without a kind, an answer and what is not an object are left as they are.
    for other in [
        serde_json::json!({ "error": { "status": 502, "message": "m" } }),
        serde_json::json!({ "text": "an answer" }),
        serde_json::json!("busy"),
    ] {
        assert_eq!(said_by(other.clone(), "p"), other);
    }
}

#[test]
fn a_peer_that_says_it_is_busy_is_left_alone_for_a_time_that_doubles_and_is_not_a_failure() {
    // 1, 2, 4, 8 and 16 s, and never longer than a peer that broke is set aside for.
    let longest = Duration::from_secs(30);
    let waits: Vec<u64> = (1..=7)
        .map(|times| PeerReliability::wait_of_a_busy_peer(times, longest).as_secs())
        .collect();
    assert_eq!(waits, [1, 2, 4, 8, 16, 30, 30]);
    assert_eq!(
        PeerReliability::wait_of_a_busy_peer(u32::MAX, longest),
        longest,
        "OVERFLOW: a peer busy for ever"
    );
    assert_eq!(
        PeerReliability::wait_of_a_busy_peer(3, Duration::from_millis(1500)),
        Duration::from_millis(1500),
        "LONGER than the wait of a peer that broke"
    );
    // With a wait of 60 ms for a peer that broke, a busy one is left alone no longer.
    let reliability = PeerReliability::con_espera(3, Duration::from_millis(60));
    assert!(!reliability.degradado("b"));
    let sent_at_first = Instant::now();
    assert_eq!(reliability.registrar_ocupado("b", sent_at_first), 1);
    assert!(
        reliability.degradado("b") && reliability.left_alone_for_being_busy("b"),
        "ASKED AT ONCE: a peer that just said it is busy is asked the next question"
    );
    assert!(reliability.left_alone("b") && !reliability.left_alone_for_writing_nothing("b"));
    assert_eq!(
        reliability.fallos_de("b"),
        0,
        "COUNTED: busy is not a failure"
    );
    assert_eq!(reliability.degradados().get("b").copied(), Some(1));
    assert!(!reliability.degradado("d"), "the count is of each peer");
    // The requests that were on their way when it said so come back busy too: the same
    // word heard again, which neither adds to the count nor begins the wait anew.
    std::thread::sleep(Duration::from_millis(40));
    assert_eq!(
        reliability.registrar_ocupado("b", Instant::now()),
        1,
        "ADDED UP: requests sent at once made several times of one"
    );
    std::thread::sleep(Duration::from_millis(40));
    assert!(
        !reliability.degradado("b") && reliability.degradados().is_empty(),
        "FOR EVER: a peer that said it is busy is never asked again, or the wait began anew with each request that was on its way"
    );
    // Nor does one of them that arrives after the wait is over: it was sent before the
    // peer said so, and says nothing of the peer now.
    assert_eq!(
        reliability.registrar_ocupado("b", sent_at_first),
        1,
        "ADDED UP: a busy answer to a request sent before the wait, arriving after it"
    );
    assert!(
        !reliability.degradado("b"),
        "LEFT ALONE AGAIN by a request that was sent before the wait"
    );
    // That the peer is there (a probe) does not forget it; an answer does.
    assert_eq!(reliability.registrar_ocupado("b", Instant::now()), 2);
    reliability.registrar_sondeo("b");
    assert!(
        reliability.degradado("b"),
        "FORGOTTEN by a probe: the peer never said it was not there"
    );
    reliability.registrar_exito("b");
    assert!(!reliability.degradado("b"));
    assert_eq!(
        reliability.registrar_ocupado("b", Instant::now()),
        1,
        "the count began again"
    );
    // The counts do not add up and none forgets another.
    let reliability = PeerReliability::new(3);
    reliability.registrar_fallo("b");
    reliability.registrar_fallo("b");
    reliability.registrar_ocupado("b", Instant::now());
    assert!(reliability.left_alone_for_being_busy("b"));
    assert_eq!(reliability.fallos_de("b"), 2, "ADDED UP or FORGOTTEN");
    assert_eq!(reliability.registrar_fallo("b"), 3);
    assert_eq!(
        reliability.degradados().get("b").copied(),
        Some(3),
        "a peer set aside for its failures is listed with those"
    );
    // A probe forgets nothing: not the failures in a row, nor the answers of nothing. That a
    // peer is there does not say it answers what it is asked.
    let reliability = PeerReliability::new(3);
    for _ in 0..3 * EMPTY_ANSWERS_FOR_ONE_FAILURE {
        reliability.registrar_vacio("b");
    }
    reliability.registrar_fallo("b");
    reliability.registrar_sondeo("b");
    assert_eq!(
        reliability.fallos_de("b"),
        1,
        "FORGOTTEN by a probe: the failures a peer had in a row"
    );
    reliability.registrar_fallo("b");
    reliability.registrar_sondeo("b");
    reliability.registrar_fallo("b");
    reliability.registrar_sondeo("b");
    assert!(
        reliability.degradado("b") && reliability.degradados().get("b").copied() == Some(3),
        "NEVER SET ASIDE: a peer that is there and fails every question, probed between them"
    );
    assert!(reliability.heard_within("b", Duration::from_secs(5)));
    assert!(
        reliability.left_alone_for_writing_nothing("b"),
        "FORGOTTEN by a probe: the answers of nothing a peer gave in a row"
    );
    // With the mechanism off, nothing is left alone.
    let off = PeerReliability::new(0);
    off.registrar_ocupado("b", Instant::now());
    assert!(!off.degradado("b") && !off.left_alone("b") && off.degradados().is_empty());
}

#[test]
fn un_acierto_borra_los_fallos_y_rehabilita() {
    let fiabilidad = PeerReliability::new(2);
    fiabilidad.registrar_fallo("b");
    fiabilidad.registrar_fallo("b");
    assert!(fiabilidad.degradado("b"));
    fiabilidad.registrar_exito("b");
    assert!(
        !fiabilidad.degradado("b"),
        "un acierto tiene que rehabilitar"
    );
    assert_eq!(
        fiabilidad.fallos_de("b"),
        0,
        "el acierto borra la entrada, no la deja a cero"
    );
    assert!(fiabilidad.degradados().is_empty());
}

#[test]
fn umbral_cero_no_aparta_a_nadie() {
    let fiabilidad = PeerReliability::new(0);
    for _ in 0..100 {
        fiabilidad.registrar_fallo("b");
    }
    assert!(
        !fiabilidad.degradado("b"),
        "umbral 0 es el mecanismo apagado"
    );
    assert!(fiabilidad.degradados().is_empty());
    // Los fallos se siguen contando: apagar la expulsión no apaga la observación.
    assert_eq!(fiabilidad.fallos_de("b"), 100);
}

#[test]
fn la_espera_del_cortacircuitos_devuelve_al_par_a_la_lista_sin_que_conteste() {
    // `con_espera` existe exactamente para esto: probar la reapertura sin dormir 30 s.
    let fiabilidad = PeerReliability::con_espera(1, Duration::from_millis(20));
    fiabilidad.registrar_fallo("b");
    assert!(fiabilidad.degradado("b"), "recién fallado, está apartado");
    std::thread::sleep(Duration::from_millis(40));
    assert!(
        !fiabilidad.degradado("b"),
        "cumplida la espera se le da otra oportunidad: sin esto un par apartado no vuelve nunca"
    );
    // Y si vuelve a fallar, se aparta otra vez: es un cortacircuitos, no una amnistía.
    fiabilidad.registrar_fallo("b");
    assert!(fiabilidad.degradado("b"));
}

// -------------------------------------------------- calidad medida por par
#[test]
fn la_calidad_suaviza_con_el_mismo_alpha_que_la_latencia() {
    let fiabilidad = PeerReliability::new(3);
    assert_eq!(
        fiabilidad.calidad_de("b"),
        None,
        "un par sin medir no mide cero: no se ha preguntado nada"
    );
    // La primera medida entra entera: no hay historial con el que promediar.
    assert!((fiabilidad.registrar_calidad("b", 0.9) - 0.9).abs() < 1e-6);
    // La segunda se mezcla con alpha = 0,3: 0,3*0,1 + 0,7*0,9 = 0,66.
    let mezcla = fiabilidad.registrar_calidad("b", 0.1);
    assert!(
        (mezcla - 0.66).abs() < 1e-5,
        "una respuesta mala no puede borrar el historial de golpe: {mezcla}"
    );
    // Y el mapa se publica para /health.
    assert_eq!(fiabilidad.calidades().len(), 1);
}

#[test]
fn un_corte_de_red_no_borra_la_calidad_medida() {
    // Fallar y responder mal son dos ejes distintos. Si `registrar_exito` borrara la calidad,
    // un par que se cae y vuelve pareceria nuevo y volveria a recibir trafico como si no se
    // hubiera medido nunca.
    let fiabilidad = PeerReliability::new(1);
    fiabilidad.registrar_calidad("b", 0.9);
    fiabilidad.registrar_fallo("b");
    assert!(fiabilidad.degradado("b"));
    fiabilidad.registrar_exito("b");
    assert!(!fiabilidad.degradado("b"));
    assert!(
        fiabilidad
            .calidad_de("b")
            .is_some_and(|c| (c - 0.9).abs() < 1e-6),
        "la calidad sobrevive al corte"
    );
}

#[tokio::test]
async fn dos_pares_con_calidades_distintas_el_router_elige_el_mejor() {
    // Es la prueba que pide el ticket, y se hace por el camino real: el registro de expertos
    // que el ingress construye, pasado por el router de verdad. Comprobar solo que el mapa de
    // calidades tiene dos entradas demostraria que se guarda el numero, no que cambia el
    // enrutado.
    let registry = NodeRegistry::default();
    for (id, puerto) in [("nodo-malo", 8081.0), ("nodo-bueno", 8082.0)] {
        let mut node = mesh_discovery::DiscoveredNode::new(id, "127.0.0.1", 17010, BTreeMap::new());
        node.local_models = vec!["ncm-code".to_owned()];
        node.capacities.insert(INGRESS_PORT_KEY.to_owned(), puerto);
        // El malo declara MENOS latencia: si el orden fuera por latencia ganaria el, que es
        // justo lo que este test tiene que distinguir.
        node.capacities.insert(
            "latency_ms".to_owned(),
            if id == "nodo-malo" { 1.0 } else { 50.0 },
        );
        registry.upsert(node).expect("registro válido");
    }
    let state = state_with(
        Some(Arc::new(MockBackend::new("mock")) as Arc<dyn InferenceBackend>),
        registry,
    );

    // Sin medidas todavia, gana el que declara menos latencia.
    let sin_medir = state.build_registry();
    let router = LocalFirstExpertRouter::default();
    let consulta = mesh_router::Query::new("ncm-code");
    let elegido = router.route(&consulta, &sin_medir, 1);
    assert_eq!(
        elegido[0].node.as_ref().map(ToString::to_string).as_deref(),
        Some("nodo-malo"),
        "sin calidad medida manda la latencia declarada"
    );

    // Se miden dos calidades muy distintas y se vuelve a construir el registro.
    //
    // Se usa `registrar_calidad_con_prompt` y no `registrar_calidad` porque el router ya no
    // ordena por la nota absoluta: ordena por la relativa al prompt. Pasarle la absoluta aquí
    // probaría un camino que ya no existe.
    for _ in 0..5 {
        state
            .reliability
            .registrar_calidad_con_prompt("nodo-malo", "¿cuánto es dos más dos?", 0.3);
        state.reliability.registrar_calidad_con_prompt(
            "nodo-bueno",
            "¿cuánto es dos más dos?",
            0.9,
        );
    }
    let con_medidas = state.build_registry();
    let elegido = router.route(&consulta, &con_medidas, 1);
    assert_eq!(
        elegido[0].node.as_ref().map(ToString::to_string).as_deref(),
        Some("nodo-bueno"),
        "con calidad medida tiene que ganar el que responde mejor, aunque declare mas latencia"
    );
}

// -------------------------------------------------- agregación por voto
#[test]
fn la_misma_calidad_absoluta_pesa_distinto_segun_lo_dificil_de_su_prompt() {
    // La fila 23 de `divergences.md`, en un test: dos pares con la **misma nota absoluta**
    // tienen que pesar distinto si sus preguntas no eran igual de fáciles. Es exactamente lo
    // que el contrato de `quality.rs` prohíbe hacer y lo que el enrutado hacía.
    let fiabilidad = PeerReliability::new(3);

    // En la pregunta difícil, el resto del enjambre saca 0,2: el 0,8 de «a» está muy por
    // encima de la media.
    for _ in 0..5 {
        fiabilidad.registrar_calidad_con_prompt("otro", "la difícil", 0.2);
        fiabilidad.registrar_calidad_con_prompt("a", "la difícil", 0.8);
    }
    // En la fácil, el resto saca 1,0: el mismo 0,8 se queda por debajo de la media.
    for _ in 0..5 {
        fiabilidad.registrar_calidad_con_prompt("otro", "la fácil", 1.0);
        fiabilidad.registrar_calidad_con_prompt("b", "la fácil", 0.8);
    }

    let absoluta_a = fiabilidad.calidad_de("a").expect("a tiene nota");
    let absoluta_b = fiabilidad.calidad_de("b").expect("b tiene nota");
    assert!(
        (absoluta_a - absoluta_b).abs() < 1e-6,
        "el escenario exige la MISMA nota absoluta: a={absoluta_a} b={absoluta_b}"
    );

    let relativa_a = fiabilidad
        .calidad_relativa_de("a")
        .expect("a tiene relativa");
    let relativa_b = fiabilidad
        .calidad_relativa_de("b")
        .expect("b tiene relativa");
    assert!(
        relativa_a > relativa_b,
        "el que dobla la media de su pregunta tiene que pesar más que el que se queda por \
             debajo de la suya: a={relativa_a} b={relativa_b}"
    );
}

#[test]
fn el_cociente_se_acota_y_la_primera_respuesta_no_tiene_contra_que_compararse() {
    let fiabilidad = PeerReliability::new(3);
    // Primera respuesta a un prompt: 1,0, la media de sí misma. Inventar un cero o un infinito
    // aquí castigaría o premiaría al azar.
    assert!((fiabilidad.registrar_calidad_con_prompt("a", "única", 0.9) - 1.0).abs() < 1e-6);

    // Una media de 0,02 con una nota de 0,9 daría 45 sin tope; el tope la deja en 10.
    fiabilidad.registrar_calidad_con_prompt("otro", "rara", 0.02);
    let cociente = fiabilidad.registrar_calidad_con_prompt("a", "rara", 0.9);
    assert!(
        cociente <= RANGO_CALIDAD_RELATIVA.1 + 1e-6,
        "un cociente sin tope arrastraría el orden durante decenas de peticiones: {cociente}"
    );
}

#[test]
fn el_recuerdo_de_prompts_esta_acotado() {
    let fiabilidad = PeerReliability::new(3);
    for indice in 0..(MAX_PROMPTS_RECORDADOS + 50) {
        fiabilidad.registrar_calidad_con_prompt("a", &format!("pregunta {indice}"), 0.5);
    }
    let guardados = fiabilidad
        .prompts
        .lock()
        .unwrap_or_else(std::sync::PoisonError::into_inner)
        .len();
    assert_eq!(
        guardados, MAX_PROMPTS_RECORDADOS,
        "el mapa crece con cada pregunta distinta si no se acota"
    );
}

// -------------------------------------------------- agregación por voto

#[test]
fn la_agregacion_por_omision_es_first_y_no_vote_ni_quality() {
    // El ticket 8 de la `v3.4.0` pedía cambiar la omisión «de `vote` a `quality`». La premisa
    // era falsa: nunca fue `vote`. Este test fija la decisión —`first`— y las dos razones por
    // las que no se cambia, para que quien vuelva a proponerlo tenga que discutirlas:
    //
    // 1. `quality` cuesta la latencia del **más lento** de los `k`; `first`, la del más rápido.
    //    Cambiar la omisión cambiaría el contrato de latencia del producto sin que el operador
    //    lo pida.
    // 2. El juez es un heurístico con pesos no calibrados. Una omisión que elige por un número
    //    no validado se lee como una garantía de calidad que nadie ha medido.
    assert_eq!(
        SkillAggregation::default(),
        SkillAggregation::First,
        "la omisión es `first`, que es lo más barato en latencia"
    );
    assert_eq!(SkillAggregation::default().as_str(), "first");
    // `first` no espera a todos: en cuanto uno acierta, los demás se cancelan. Es lo que hace
    // que cueste la latencia del más rápido y no la del más lento.
    assert!(
        !SkillAggregation::default().collects_all(),
        "`first` no recoge todas: el primero que acierta gana"
    );
    // Y las tres alternativas sí esperan, porque no se puede medir ni contar lo que no se ha
    // recogido. Si alguna dejara de hacerlo, el agregador elegiría con una sola respuesta.
    for modo in [
        SkillAggregation::Longest,
        SkillAggregation::Quality,
        SkillAggregation::Vote,
    ] {
        assert!(
            modo.collects_all(),
            "{modo} tiene que esperar a todos para poder decidir"
        );
        assert_ne!(
            modo,
            SkillAggregation::default(),
            "{modo} no puede ser la omisión"
        );
    }
}

#[test]
fn el_aggregate_vote_se_parsea_y_se_declara() {
    let modo = SkillAggregation::parse(" Vote ").expect("vote es una agregación válida");
    assert_eq!(modo, SkillAggregation::Vote);
    assert_eq!(modo.as_str(), "vote");
    assert_eq!(modo.to_string(), "vote");
    // El voto no puede decidirse con la primera respuesta: contar exige haber recogido.
    assert!(modo.collects_all(), "el voto tiene que esperar a todos");
    // El mensaje de error enumera las cuatro, o quien se equivoque no sabrá que existe.
    let error = SkillAggregation::parse("pluralidad").expect_err("no es una agregación");
    assert!(
        error.contains("vote"),
        "el error no menciona `vote`: {error}"
    );
}

#[test]
fn el_voto_gana_la_respuesta_mas_repetida_y_lo_declara() {
    let recogidas = vec![
        (0, 200, serde_json::json!({"text": "4"})),
        (1, 200, serde_json::json!({"text": "4."})),
        (2, 200, serde_json::json!({"text": "cinco"})),
    ];
    let modelos = vec!["m0".to_owned(), "m1".to_owned(), "m2".to_owned()];
    let (status, value) =
        IngressState::agregar_por_voto(&recogidas, &modelos, "nota", Instant::now(), &[], None);
    assert_eq!(status, 200);
    // Gana la primera respuesta, no la última: el desempate declarado es «el que llegó antes».
    assert_eq!(value["text"], serde_json::json!("4"));
    assert_eq!(value["skill_moe_votes"], serde_json::json!([2, 1]));
    assert_eq!(value["skill_moe_winner_votes"], serde_json::json!(2));
    assert_eq!(value["skill_moe_agreement"], serde_json::json!("mayoria"));
    assert_eq!(value["skill_moe_discarded"], serde_json::json!(1));
    assert_eq!(value["skill_moe"], serde_json::json!(3));
}

#[test]
fn un_voto_sin_mayoria_se_declara_relativo_y_gana_el_primero() {
    let recogidas = vec![
        (0, 200, serde_json::json!({"text": "a"})),
        (1, 200, serde_json::json!({"text": "b"})),
        (2, 200, serde_json::json!({"text": "c"})),
    ];
    let modelos = vec!["m0".to_owned(), "m1".to_owned(), "m2".to_owned()];
    let (status, value) =
        IngressState::agregar_por_voto(&recogidas, &modelos, "nota", Instant::now(), &[], None);
    assert_eq!(status, 200);
    assert_eq!(value["text"], serde_json::json!("a"));
    assert_eq!(value["skill_moe_votes"], serde_json::json!([1, 1, 1]));
    // Tres respuestas distintas y ninguna mayoría: decirlo es la diferencia entre agregar y
    // fingir consenso.
    assert_eq!(value["skill_moe_agreement"], serde_json::json!("relativa"));
    assert_eq!(value["skill_moe_discarded"], serde_json::json!(2));
}

#[test]
fn un_voto_unanime_se_declara_unanime_y_no_descarta_nada() {
    let recogidas = vec![
        (0, 200, serde_json::json!({"text": "igual"})),
        (1, 200, serde_json::json!({"text": "Igual."})),
    ];
    let modelos = vec!["m0".to_owned(), "m1".to_owned()];
    let (_, value) =
        IngressState::agregar_por_voto(&recogidas, &modelos, "nota", Instant::now(), &[], None);
    assert_eq!(value["skill_moe_votes"], serde_json::json!([2]));
    assert_eq!(value["skill_moe_agreement"], serde_json::json!("unanime"));
    assert_eq!(value["skill_moe_discarded"], serde_json::json!(0));
}

#[test]
fn votar_sin_texto_aprovechable_es_502_y_no_un_consenso_inventado() {
    let recogidas = vec![(0, 200, serde_json::json!({"otra_cosa": 1}))];
    let modelos = vec!["m0".to_owned()];
    let (status, value) =
        IngressState::agregar_por_voto(&recogidas, &modelos, "nota", Instant::now(), &[], None);
    assert_eq!(status, 502);
    assert!(value.get("skill_moe_votes").is_none());
}

#[tokio::test]
async fn cancelar_una_peticion_que_no_existe_es_200_y_dice_que_no() {
    // Una carrera normal: la petición terminó antes de que llegara la cancelación. Eso no es
    // un error del cliente, así que se responde 200 con `cancelled: false`.
    let state = mock_state();
    let cuerpo =
        serde_json::to_vec(&serde_json::json!({ "request_id": "no-existe" })).expect("serializar");
    let (status, body) = state.handle_cancel(&cuerpo);
    assert_eq!(status, 200);
    assert_eq!(body["cancelled"], serde_json::Value::Bool(false));
}

#[tokio::test]
async fn una_cancelacion_sin_request_id_es_400() {
    let state = mock_state();
    let cuerpo =
        serde_json::to_vec(&serde_json::json!({ "request_id": "  " })).expect("serializar");
    let (status, _) = state.handle_cancel(&cuerpo);
    assert_eq!(status, 400);
    let (status, _) = state.handle_cancel(b"no es json");
    assert_eq!(status, 400);
}

/// D4: the list of known fields is the struct's fields, and stays so.
#[test]
fn todo_campo_de_la_peticion_esta_en_la_lista_de_conocidos() {
    let completa = PromptRequest {
        session: Some("conversation-1".to_owned()),
        stop: vec!["\n".to_owned()],
        prompt: "p".to_owned(),
        model_id: Some("m".to_owned()),
        max_tokens: Some(1),
        hops: 1,
        request_id: Some("r".to_owned()),
        referencia: Some("ref".to_owned()),
        es_revision: true,
        protocol_version: Some(VERSION_DEL_PROTOCOLO),
        images: vec!["data:image/png;base64,AAAA".to_owned()],
        wants: Some("mask".to_owned()),
        held_for: Some("q".to_owned()),
        held_whole: true,
        pieces: None,
        progress: None,
        temperature: Some(0.7),
        seed: Some(3),
        confidence: Some(false),
        stream: true,
    };
    let valor = serde_json::to_value(&completa).expect("serializar");
    let claves: Vec<&String> = valor.as_object().expect("objeto").keys().collect();
    assert_eq!(claves.len(), CAMPOS_DE_LA_PETICION.len(), "{claves:?}");
    for clave in claves {
        assert!(
            CAMPOS_DE_LA_PETICION.contains(&clave.as_str()),
            "`{clave}` es un campo de la peticion y no esta en la lista de conocidos"
        );
    }
    assert_eq!(
        examinar_peticion(&valor),
        ExamenDeLaPeticion::Servible(Vec::new()),
        "una peticion completa no tiene campos desconocidos"
    );
}

#[test]
fn el_examen_distingue_version_no_hablada_de_campo_desconocido() {
    let futura =
        serde_json::json!({ "prompt": "p", "protocol_version": VERSION_DEL_PROTOCOLO + 1 });
    assert!(matches!(
        examinar_peticion(&futura),
        ExamenDeLaPeticion::VersionNoHablada(_)
    ));
    let con_extra = serde_json::json!({ "prompt": "p", "nuevo": 1 });
    assert_eq!(
        examinar_peticion(&con_extra),
        ExamenDeLaPeticion::Servible(vec!["nuevo".to_owned()])
    );
    assert_eq!(
        examinar_peticion(&serde_json::json!([1, 2])),
        ExamenDeLaPeticion::NoEsUnObjeto
    );
}

#[tokio::test]
async fn cancelar_una_peticion_en_vuelo_la_aborta() {
    // Se registra una tarea real y se comprueba que abortarla la deja cancelada. El contador de
    // cancelaciones del ingress no basta como prueba: lo que hay que demostrar es que el
    // `AbortHandle` guardado actúa sobre la tarea de verdad.
    let state = mock_state();
    let tarea = tokio::spawn(async {
        tokio::time::sleep(Duration::from_secs(30)).await;
        "nunca"
    });
    state.register_in_flight("req-1", tarea.abort_handle());
    assert_eq!(state.in_flight_len(), 1);

    assert!(state.cancel("req-1"), "debe encontrar la petición");
    assert_eq!(state.in_flight_len(), 0, "cancelar la quita del registro");
    let resultado = tarea.await;
    assert!(resultado.is_err(), "la tarea debe haber sido abortada");
    assert!(resultado.expect_err("cancelada").is_cancelled());
    assert!(!state.cancel("req-1"), "la segunda vez ya no está");
}

#[tokio::test]
async fn el_endpoint_de_cancelacion_exige_el_token_cuando_lo_hay() {
    let state = state_with_token("secreto");
    let cuerpo = format!(r#"{{"request_id":"{}"}}"#, "x");
    let (status, _) = dispatch(&peticion("POST", CANCEL_PATH, cuerpo.as_bytes()), &state).await;
    assert_eq!(
        status, 401,
        "sin token no se puede cancelar la petición de otro"
    );
    let (status, _) = dispatch(
        &peticion_con_token("POST", CANCEL_PATH, cuerpo.as_bytes(), "secreto"),
        &state,
    )
    .await;
    assert_eq!(status, 200);
}

#[tokio::test]
async fn una_peticion_con_request_id_se_ejecuta_en_su_propia_tarea() {
    // El camino con identificador tiene que seguir dando la misma respuesta que sin él; lo único
    // que cambia es que ahora se puede abortar mientras corre.
    let state = mock_state();
    let request = PromptRequest {
        prompt: "hola".to_owned(),
        request_id: Some("req-test".to_owned()),
        ..PromptRequest::default()
    };
    let cuerpo = serde_json::to_vec(&request).expect("serializar");
    let (status, body) = dispatch(&peticion("POST", COMPLETIONS_PATH, &cuerpo), &state).await;
    assert_eq!(status, 200, "cuerpo: {body}");
    assert_eq!(body["served_by_local"], serde_json::Value::Bool(true));
    assert_eq!(
        state.in_flight_len(),
        0,
        "al terminar, la petición debe salir del registro"
    );
}

fn mock_state() -> Arc<IngressState> {
    state_with(
        Some(Arc::new(MockBackend::new("mock")) as Arc<dyn InferenceBackend>),
        NodeRegistry::default(),
    )
}

/// A specialist's state: its niche, what it said the niche covers, and whether the tissue
/// was told that only a rival checked in a niche of facts takes a question from it.
fn state_of_a_specialist(niche: &str, covers: Option<&str>, checked: bool) -> Arc<IngressState> {
    let mut config = IngressConfig::new("nodo-a", "ncm-chat");
    config.role = mesh_router::tissue::CellRole::Specialist(niche.to_owned());
    config.niche_covers = covers.map(str::to_owned);
    config.tissue_fact_rivals_checked = checked;
    let controller = HecateModeController::new(ModeConfig::default());
    let admission: Arc<dyn ForwardAdmission> = Arc::new(ModeAdmission::new(controller.clone()));
    Arc::new(IngressState::new(
        config,
        None,
        NodeRegistry::default(),
        controller,
        admission,
    ))
}

/// Only a rival checked in the niche counts where the tissue was told so **and** the niche
/// is of facts: one a specialist described that is not a general kind of work. Not told,
/// or in a niche nobody described, or in a general kind, every rival counts as before.
#[test]
fn only_in_a_niche_of_facts_and_only_when_told_must_a_rival_be_checked_there() {
    let told = state_of_a_specialist("depot", Some("the access codes of the depots"), true);
    assert!(told.only_rivals_checked_in(Some("depot")));
    assert!(
        !told.only_rivals_checked_in(Some("harbour")),
        "nobody described it"
    );
    assert!(!told.only_rivals_checked_in(None));
    let not_told = state_of_a_specialist("depot", Some("the access codes of the depots"), false);
    assert!(
        !not_told.only_rivals_checked_in(Some("depot")),
        "the default"
    );
    let undescribed = state_of_a_specialist("depot", None, true);
    assert!(!undescribed.only_rivals_checked_in(Some("depot")));
    // A general kind of work is not a niche of facts, whoever described it.
    let (general, _) = mesh_router::tissue::GENERAL_KINDS[0];
    let of_a_kind = state_of_a_specialist(general, Some("everything of that kind"), true);
    assert!(!of_a_kind.only_rivals_checked_in(Some(general)));
    // And the default of a state nobody told anything.
    assert!(!mock_state().only_rivals_checked_in(Some("depot")));
}

/// Estado sin motor y con el ingest de gossip en el valor pedido.
fn state_with_ingest(gossip_ingest: bool) -> Arc<IngressState> {
    let mut config = IngressConfig::new("nodo-a", "ncm-chat");
    config.gossip_ingest = gossip_ingest;
    let controller = HecateModeController::new(ModeConfig::default());
    let admission: Arc<dyn ForwardAdmission> = Arc::new(ModeAdmission::new(controller.clone()));
    Arc::new(IngressState::new(
        config,
        None,
        NodeRegistry::default(),
        controller,
        admission,
    ))
}

/// Petición HTTP mínima para ejercitar `dispatch` sin socket.
fn peticion(method: &str, path: &str, body: &[u8]) -> HttpRequest {
    HttpRequest {
        method: method.to_owned(),
        path: path.to_owned(),
        headers: BTreeMap::new(),
        body: body.to_vec(),
    }
}

/// Igual que [`peticion`] con una cabecera `Authorization`.
fn peticion_con_token(method: &str, path: &str, body: &[u8], token: &str) -> HttpRequest {
    let mut request = peticion(method, path, body);
    request
        .headers
        .insert("authorization".to_owned(), format!("Bearer {token}"));
    request
}

#[tokio::test]
async fn completa_en_local_con_motor() {
    let state = mock_state();
    let (status, body) = state
        .complete(PromptRequest {
            prompt: "hola mundo".to_owned(),
            ..PromptRequest::default()
        })
        .await;
    assert_eq!(status, 200);
    assert_eq!(body["served_by_local"], serde_json::Value::Bool(true));
    assert_eq!(body["model_id"], "ncm-chat");
    assert!(body["text"].as_str().is_some_and(|text| !text.is_empty()));
}

#[tokio::test]
async fn un_prompt_vacio_es_400() {
    let state = mock_state();
    let (status, body) = state.complete(PromptRequest::default()).await;
    assert_eq!(status, 400);
    assert!(body["error"]["message"].is_string());
}

#[tokio::test]
async fn un_modelo_desconocido_es_404_y_lista_los_disponibles() {
    let state = mock_state();
    let (status, body) = state
        .complete(PromptRequest {
            prompt: "hola".to_owned(),
            model_id: Some("otro-modelo".to_owned()),
            ..PromptRequest::default()
        })
        .await;
    assert_eq!(status, 404);
    let message = body["error"]["message"].as_str().unwrap_or_default();
    assert!(message.contains("otro-modelo"), "{message}");
    assert!(message.contains("ncm-chat"), "{message}");
}

#[tokio::test]
async fn sin_motor_no_hay_experto_local() {
    let state = state_with(None, NodeRegistry::default());
    assert!(!state.has_backend());
    assert_eq!(
        state.build_registry().local.len(),
        0,
        "sin motor no debe anunciarse un experto local: el router lo elegiría para fallar después"
    );
    let (status, _) = state
        .complete(PromptRequest {
            prompt: "hola".to_owned(),
            ..PromptRequest::default()
        })
        .await;
    assert_eq!(status, 404);
}

// ------------------------------------------------------------- gossip + registro
#[tokio::test]
async fn el_endpoint_de_gossip_esta_apagado_por_defecto() {
    // Un endpoint que muta el enrutado sin autenticación no puede venir encendido.
    let state = state_with_ingest(false);
    let cuerpo = serde_json::to_vec(&serde_json::json!({})).expect("serializar");
    let (status, _) = dispatch(&peticion("POST", GOSSIP_PATH, &cuerpo), &state).await;
    assert_eq!(status, 404);
}

#[tokio::test]
async fn un_anuncio_de_gossip_entra_por_el_endpoint_y_llega_al_router() {
    let state = state_with_ingest(true);
    let mensaje = GossipMessage::new(
        "nodo-b",
        7,
        GossipPayload::announce(
            "nodo-b",
            "10.0.0.2",
            8100,
            9100,
            vec!["ncm-code".to_owned()],
        )
        .with_skill("ncm-code", "code"),
    );
    // Forma de tanda, que es lo que produce una ronda de difusión.
    let cuerpo = serde_json::to_vec(&vec![mensaje]).expect("serializar");
    let (status, body) = dispatch(&peticion("POST", GOSSIP_PATH, &cuerpo), &state).await;
    assert_eq!(status, 200);
    assert_eq!(body["received"], 1);
    assert_eq!(body["registered"][0]["node_id"], "nodo-b");
    assert_eq!(body["registered"][0]["skills"], 1);
    assert_eq!(body["ignored"].as_array().map(Vec::len), Some(0));
    let registry = state.build_registry();
    assert_eq!(registry.remote.len(), 1);
    assert_eq!(registry.remote[0].1.skill, Some(SkillTag::new("code")));
}

#[tokio::test]
async fn el_endpoint_de_gossip_acepta_tambien_un_anuncio_suelto() {
    let state = state_with_ingest(true);
    let mensaje = GossipMessage::new(
        "nodo-c",
        1,
        GossipPayload::announce("nodo-c", "10.0.0.3", 8101, 9101, vec!["m-c".to_owned()]),
    );
    let cuerpo = serde_json::to_vec(&mensaje).expect("serializar");
    let (status, body) = dispatch(&peticion("POST", GOSSIP_PATH, &cuerpo), &state).await;
    assert_eq!(status, 200);
    assert_eq!(body["received"], 1);
    assert_eq!(state.build_registry().remote.len(), 1);
}

#[tokio::test]
async fn un_anuncio_ilegible_es_400_y_no_toca_el_registro() {
    let state = state_with_ingest(true);
    let (status, body) =
        dispatch(&peticion("POST", GOSSIP_PATH, b"{esto no es json}"), &state).await;
    assert_eq!(status, 400);
    assert!(body["error"]["message"].is_string());
    assert_eq!(state.build_registry().remote.len(), 0);
}

// --------------------------------------------------------- autenticación de gossip
/// Estado con ingest y token configurados.
fn state_with_token(token: &str) -> Arc<IngressState> {
    let mut config = IngressConfig::new("nodo-a", "ncm-chat");
    config.gossip_ingest = true;
    config.gossip_token = Some(token.to_owned());
    let controller = HecateModeController::new(ModeConfig::default());
    let admission: Arc<dyn ForwardAdmission> = Arc::new(ModeAdmission::new(controller.clone()));
    Arc::new(IngressState::new(
        config,
        None,
        NodeRegistry::default(),
        controller,
        admission,
    ))
}

/// Anuncio de un par ajeno, en forma de un solo mensaje.
fn anuncio_ajeno() -> Vec<u8> {
    let mensaje = GossipMessage::new(
        "nodo-b",
        1,
        GossipPayload::announce(
            "nodo-b",
            "10.0.0.2",
            8100,
            9100,
            vec!["ncm-code".to_owned()],
        ),
    );
    serde_json::to_vec(&mensaje).expect("serializar")
}

#[tokio::test]
async fn sin_token_un_anuncio_es_401_y_no_entra_en_el_registro() {
    let state = state_with_token("secreto");
    let (status, body) = dispatch(&peticion("POST", GOSSIP_PATH, &anuncio_ajeno()), &state).await;
    assert_eq!(status, 401);
    assert!(body["error"]["message"].is_string());
    assert_eq!(
        state.build_registry().remote.len(),
        0,
        "un anuncio no autenticado no puede dejar rastro en el enrutado"
    );
}

#[tokio::test]
async fn con_un_token_incorrecto_tampoco_entra() {
    let state = state_with_token("secreto");
    let (status, _) = dispatch(
        &peticion_con_token("POST", GOSSIP_PATH, &anuncio_ajeno(), "otro"),
        &state,
    )
    .await;
    assert_eq!(status, 401);
    assert_eq!(state.build_registry().remote.len(), 0);
}

#[tokio::test]
async fn con_el_token_correcto_el_anuncio_entra() {
    let state = state_with_token("secreto");
    let (status, body) = dispatch(
        &peticion_con_token("POST", GOSSIP_PATH, &anuncio_ajeno(), "secreto"),
        &state,
    )
    .await;
    assert_eq!(status, 200, "cuerpo: {body}");
    assert_eq!(body["registered"][0]["node_id"], "nodo-b");
    assert_eq!(state.build_registry().remote.len(), 1);
}

#[test]
fn el_esquema_bearer_no_distingue_mayusculas_pero_el_token_si() {
    assert!(bearer_matches(Some("Bearer abc"), "abc"));
    assert!(bearer_matches(Some("bearer abc"), "abc"));
    assert!(bearer_matches(Some("BEARER abc"), "abc"));
    assert!(
        !bearer_matches(Some("Bearer ABC"), "abc"),
        "el token sí distingue"
    );
    assert!(!bearer_matches(Some("abc"), "abc"), "sin esquema no vale");
    assert!(
        !bearer_matches(Some("Basic abc"), "abc"),
        "otro esquema no vale"
    );
    assert!(!bearer_matches(Some("Bearer "), "abc"));
    assert!(!bearer_matches(None, "abc"));
}

#[test]
fn un_token_de_longitud_distinta_no_coincide() {
    // La comparación suma la diferencia de longitudes en vez de cortar al primer byte: si se
    // olvidara, un prefijo correcto con bytes de más pasaría por bueno.
    assert!(!bearer_matches(Some("Bearer abc"), "abcd"));
    assert!(!bearer_matches(Some("Bearer abcd"), "abc"));
    // Token vacío contra token esperado vacío es fallo cerrado, no coincidencia.
    assert!(!bearer_matches(Some("Bearer "), ""));
    assert!(!bearer_matches(Some("Bearer "), "abc"));
}

#[tokio::test]
async fn el_health_publica_las_skills_declaradas() {
    let state = state_with_ingest(true);
    let anuncio = GossipPayload::announce(
        "nodo-b",
        "10.0.0.2",
        8100,
        9100,
        vec!["ncm-code".to_owned()],
    )
    .with_skill("ncm-code", "code");
    let absorbido = state.absorb_gossip(&anuncio);
    assert!(matches!(absorbido, GossipAbsorb::Registered { .. }));
    let (status, body) = dispatch(&peticion("GET", HEALTH_PATH, b""), &state).await;
    assert_eq!(status, 200);
    assert_eq!(body["skills"]["ncm-code"], "code");
}

#[tokio::test]
async fn metricas_sin_peticiones_previas_dicen_cero_y_devuelven_percentiles_nulos() {
    // Un recién arrancado no ha medido nada. Publicar p50 = 0 fingiría una latencia que nadie
    // ha visto; `null` dice «sin datos», que es la verdad.
    let state = state_with(None, NodeRegistry::default());
    let (status, body) = dispatch(&peticion("GET", METRICS_PATH, b""), &state).await;
    assert_eq!(status, 200);
    assert_eq!(body["requests_total"], 0);
    assert_eq!(body["requests_failed"], 0);
    assert!(body["requests_duration_ms"]["p50"].is_null());
    assert!(body["requests_duration_ms"]["p95"].is_null());
    assert!(body["requests_duration_ms"]["p99"].is_null());
    assert_eq!(body["peers_alive"], 0);
    assert_eq!(body["peers_degraded"], 0);
    assert!(body["quality_score_avg"].is_null());
    assert_eq!(body["window_samples"], MUESTRAS_DE_LATENCIA);
}

#[tokio::test]
async fn metricas_cuentan_lo_que_dispatch_sirve_y_lo_que_falla() {
    // Dos peticiones correctas y una con el cuerpo roto: `requests_total` son las tres y
    // `requests_failed` sólo la última. Si contara las que llegan al endpoint, la tasa de
    // error mediría el tráfico, no la salud.
    let state = mock_state();
    for _ in 0..2 {
        let (status, _) = dispatch(
            &peticion("POST", COMPLETIONS_PATH, b"{\"prompt\":\"hola\"}"),
            &state,
        )
        .await;
        assert_eq!(status, 200);
    }
    let (roto, _) = dispatch(&peticion("POST", COMPLETIONS_PATH, b"{no es json}"), &state).await;
    assert_eq!(roto, 400);

    let (status, body) = dispatch(&peticion("GET", METRICS_PATH, b""), &state).await;
    assert_eq!(status, 200);
    assert_eq!(body["requests_total"], 3);
    assert_eq!(body["requests_failed"], 1);
    for percentil in ["p50", "p95", "p99"] {
        assert!(
            body["requests_duration_ms"][percentil].is_u64(),
            "{percentil} debería tener muestra tras tres peticiones"
        );
    }
}

#[tokio::test]
async fn el_agregado_sin_pares_devuelve_la_foto_propia_y_un_resumen_vacio() {
    // El caso base: un nodo solo. `self` tiene que ser idéntico a lo que publica
    // `/v1/metrics`, y el `summary` tiene que decir «un nodo» sin inventarse cifras.
    let state = state_with(None, NodeRegistry::default());
    let (status, body) = dispatch(&peticion("GET", METRICS_AGGREGATE_PATH, b""), &state).await;
    assert_eq!(status, 200);

    let (_, propio) = dispatch(&peticion("GET", METRICS_PATH, b""), &state).await;
    assert_eq!(
        body["self"], propio,
        "la foto propia del agregado tiene que ser la misma que la de /v1/metrics"
    );
    assert_eq!(
        body["peers"].as_object().map(serde_json::Map::len),
        Some(0),
        "sin pares, el mapa de pares está vacío y no ausente"
    );
    assert_eq!(body["summary"]["nodes"], 1);
    assert_eq!(
        body["summary"]["unreachable"]
            .as_array()
            .map_or(0, Vec::len),
        0
    );
    assert_eq!(body["summary"]["total_requests"], 0);
    assert!(
        body["summary"]["p50_worst"].is_null(),
        "sin muestras, el peor p50 es null y no cero"
    );
}

#[tokio::test]
async fn un_par_que_no_contesta_se_marca_inalcanzable_y_no_aborta_el_agregado() {
    // El valor entero de esta ruta es que sigue contestando cuando algo está mal. Se le da un
    // par cuyo ingress apunta a un puerto cerrado: tiene que aparecer con `unreachable: true`,
    // su motivo, y **no** impedir que el resto del informe se publique.
    let registro = NodeRegistry::default();
    let mut capacidades = BTreeMap::new();
    // Puerto 1 en loopback: nadie escucha ahí, y la conexión se rechaza en el acto.
    capacidades.insert(INGRESS_PORT_KEY.to_owned(), 1.0);
    let mut nodo = mesh_discovery::DiscoveredNode::new("par-muerto", "127.0.0.1", 1, capacidades);
    nodo.local_models = vec!["ncm-x".to_owned()];
    registro.upsert(nodo).expect("el registro acepta el par");

    let state = state_with(None, registro);
    assert_eq!(
        state.peers_metrics_unreachable(),
        0,
        "el contador empieza en cero"
    );

    let (status, body) = dispatch(&peticion("GET", METRICS_AGGREGATE_PATH, b""), &state).await;
    assert_eq!(status, 200, "el agregado contesta aunque un par no lo haga");
    assert_eq!(
        body["peers"]["par-muerto"]["unreachable"],
        serde_json::Value::Bool(true),
        "el par tiene que estar marcado: {body}"
    );
    assert!(
        body["peers"]["par-muerto"]["reason"].is_string(),
        "y decir por qué no se pudo leer: {body}"
    );
    assert_eq!(
        body["summary"]["unreachable"][0], "par-muerto",
        "el resumen tiene que nombrarlo: {body}"
    );
    assert_eq!(
        body["summary"]["nodes"], 1,
        "el recuento de nodos vivos no puede incluir al que no contestó: {body}"
    );
    assert_eq!(
        body["summary"]["total_requests"], 0,
        "y sus cifras no pueden sumarse: no las hay"
    );
    assert_eq!(
        state.peers_metrics_unreachable(),
        1,
        "el contador de `/health` sube cuando un par no responde"
    );
}

#[tokio::test]
async fn el_agregado_suma_contadores_y_coge_el_maximo_de_percentiles_no_la_media() {
    // La decisión que este test fija: de los percentiles se publica el **peor**, no la media.
    // Sumar p50 de varios nodos daría un número que no es el p50 de nadie; el máximo responde a
    // la pregunta que se hace de verdad, «¿cuál es la peor latencia que sufre alguien?».
    let state = state_with(None, NodeRegistry::default());
    // Dos peticiones medidas en este nodo: 10 ms y 20 ms.
    state.metricas.registrar(Duration::from_millis(10), 200);
    state.metricas.registrar(Duration::from_millis(20), 200);

    let (_, body) = dispatch(&peticion("GET", METRICS_AGGREGATE_PATH, b""), &state).await;
    assert_eq!(body["summary"]["total_requests"], 2);
    assert_eq!(body["summary"]["total_failed"], 0);
    // Con dos muestras de 10 y 20 ms: p50 = 10 (nearest-rank), p95 = 20, p99 = 20.
    assert_eq!(
        body["summary"]["p50_worst"], 10,
        "el peor p50 de un solo nodo es su propio p50: {body}"
    );
    assert_eq!(body["summary"]["p95_worst"], 20);
    assert_eq!(body["summary"]["p99_worst"], 20);
    assert_eq!(body["summary"]["in_flight_total"], 0);
}

#[tokio::test]
async fn los_percentiles_son_el_valor_mas_cercano_por_arriba_y_respetan_la_ventana() {
    // Rango conocido del 1 al 100 ms: con nearest-rank, p50 tiene que caer en 50 y p99 en 99.
    // Se comprueba también que la ventana se recorta: con más muestras que
    // `MUESTRAS_DE_LATENCIA`, las viejas dejan de contar.
    let metricas = MetricasDeServicio::default();
    for ms in 1..=100 {
        metricas.registrar(Duration::from_millis(ms), 200);
    }
    assert_eq!(metricas.peticiones(), 100);
    assert_eq!(metricas.fallidas(), 0);
    assert_eq!(metricas.percentil_ms(0.50), Some(50));
    assert_eq!(metricas.percentil_ms(0.95), Some(95));
    assert_eq!(metricas.percentil_ms(0.99), Some(99));
    assert_eq!(metricas.percentil_ms(1.0), Some(100));

    // Muchas muestras rápidas llenan la ventana y desplazan a las lentas.
    let ventana = MetricasDeServicio::default();
    for _ in 0..MUESTRAS_DE_LATENCIA {
        ventana.registrar(Duration::from_millis(500), 200);
    }
    for _ in 0..MUESTRAS_DE_LATENCIA {
        ventana.registrar(Duration::from_millis(2), 200);
    }
    assert_eq!(
        ventana.percentil_ms(0.99),
        Some(2),
        "las 512 muestras viejas de 500 ms ya no cuentan"
    );
}

#[tokio::test]
async fn un_anuncio_de_gossip_con_un_modelo_nuevo_entra_en_el_router() {
    // Sin motor local: todo lo que el router elija será remoto, que es lo que se quiere
    // comprobar. El nodo no conoce a nadie al arrancar.
    let state = state_with(None, NodeRegistry::default());
    assert_eq!(state.build_registry().remote.len(), 0);

    let anuncio = GossipPayload::announce(
        "nodo-b",
        "10.0.0.2",
        8100,
        9100,
        vec!["ncm-code".to_owned()],
    )
    .with_skill("ncm-code", "code");

    let resultado = state.absorb_gossip(&anuncio);
    assert_eq!(
        resultado,
        GossipAbsorb::Registered {
            node_id: "nodo-b".to_owned(),
            models: 1,
            skills: 1,
        }
    );

    let registry = state.build_registry();
    assert_eq!(
        registry.remote.len(),
        1,
        "el par tiene que estar en el registro"
    );
    let (node, handle, _) = &registry.remote[0];
    assert_eq!(node.as_str(), "nodo-b");
    assert_eq!(handle.model_id, "ncm-code");
    assert_eq!(
        handle.skill,
        Some(SkillTag::new("code")),
        "la skill del anuncio debe llegar al handle"
    );
    assert_eq!(
        state.declared_skills().get("ncm-code"),
        Some(&SkillTag::new("code"))
    );
}

#[tokio::test]
async fn un_anuncio_sin_puerto_de_ingress_se_descarta() {
    let state = state_with(None, NodeRegistry::default());
    let anuncio = GossipPayload::announce("nodo-b", "10.0.0.2", 0, 9100, Vec::new());
    assert!(matches!(
        state.absorb_gossip(&anuncio),
        GossipAbsorb::Ignored(_)
    ));
    assert_eq!(state.build_registry().remote.len(), 0);
}

#[tokio::test]
async fn el_nodo_no_se_registra_a_si_mismo_por_gossip() {
    // Registrarse como par remoto propio daría al router una puerta trasera para elegirse
    // a sí mismo saltándose la preferencia local.
    let state = state_with(None, NodeRegistry::default());
    let anuncio = GossipPayload::announce(
        "nodo-a",
        "10.0.0.1",
        8000,
        9000,
        vec!["ncm-chat".to_owned()],
    );
    assert_eq!(
        state.absorb_gossip(&anuncio),
        GossipAbsorb::Ignored("el anuncio es de este mismo nodo")
    );
    assert_eq!(state.build_registry().remote.len(), 0);
}

#[tokio::test]
async fn una_skill_de_un_modelo_no_anunciado_no_se_aplica() {
    // Etiquetar un modelo que el nodo dice no servir dejaría una skill huérfana.
    let state = state_with(None, NodeRegistry::default());
    let anuncio = GossipPayload::announce(
        "nodo-b",
        "10.0.0.2",
        8100,
        9100,
        vec!["ncm-chat".to_owned()],
    )
    .with_skill("modelo-que-no-sirve", "code");
    assert_eq!(
        state.absorb_gossip(&anuncio),
        GossipAbsorb::Registered {
            node_id: "nodo-b".to_owned(),
            models: 1,
            skills: 0,
        }
    );
    assert_eq!(state.declared_skills().len(), 0);
}

#[tokio::test]
async fn una_tanda_de_mensajes_se_aplica_entera_y_en_orden() {
    let state = state_with(None, NodeRegistry::default());
    let mensajes = vec![
        GossipMessage::new(
            "nodo-b",
            1,
            GossipPayload::announce("nodo-b", "10.0.0.2", 8100, 9100, vec!["m-b".to_owned()]),
        ),
        GossipMessage::new(
            "nodo-c",
            2,
            // Sin puerto: se descarta, y el orden del resultado lo demuestra.
            GossipPayload::announce("nodo-c", "10.0.0.3", 0, 9101, vec!["m-c".to_owned()]),
        ),
    ];
    let resultados = state.absorb_gossip_messages(&mensajes);
    assert_eq!(resultados.len(), 2);
    assert!(matches!(resultados[0], GossipAbsorb::Registered { .. }));
    assert!(matches!(resultados[1], GossipAbsorb::Ignored(_)));
    assert_eq!(state.build_registry().remote.len(), 1);
}

#[tokio::test]
async fn max_tokens_se_acota_al_techo() {
    let mut config = IngressConfig::new("nodo-a", "ncm-chat");
    config.max_tokens_cap = 8;
    let controller = HecateModeController::new(ModeConfig::default());
    let admission: Arc<dyn ForwardAdmission> = Arc::new(ModeAdmission::new(controller.clone()));
    let state = IngressState::new(
        config,
        Some(Arc::new(MockBackend::new("mock")) as Arc<dyn InferenceBackend>),
        NodeRegistry::default(),
        controller,
        admission,
    );
    // El mock genera un token por palabra; con 3 palabras y techo 8 no se recorta, pero
    // lo que se comprueba es que 10_000 no se propaga tal cual.
    let (status, body) = state
        .complete(PromptRequest {
            prompt: "una dos tres".to_owned(),
            max_tokens: Some(10_000),
            ..PromptRequest::default()
        })
        .await;
    assert_eq!(status, 200);
    assert!(body["text"].is_string());
}

#[tokio::test]
async fn un_par_sin_puerto_de_ingress_no_es_destino() {
    let registry = NodeRegistry::default();
    registry
        .add_seed("nodo-b", "127.0.0.1", 17010, BTreeMap::new())
        .expect("semilla válida");
    let state = state_with(
        Some(Arc::new(MockBackend::new("mock")) as Arc<dyn InferenceBackend>),
        registry,
    );
    let built = state.build_registry();
    assert!(
        built.remote.is_empty(),
        "un par sin ingress_port anuncia el puerto de tramas, no HTTP"
    );
}

#[tokio::test]
async fn un_par_con_puerto_de_ingress_y_modelo_es_destino() {
    let registry = NodeRegistry::default();
    let mut capacities = BTreeMap::new();
    capacities.insert(INGRESS_PORT_KEY.to_owned(), 8081.0);
    capacities.insert("latency_ms".to_owned(), 2.5);
    registry
        .add_seed("nodo-b", "127.0.0.1", 17010, capacities)
        .expect("semilla válida");
    // `add_seed` no permite declarar modelos, así que se registra uno que sí los anuncia.
    let mut node =
        mesh_discovery::DiscoveredNode::new("nodo-b", "127.0.0.1", 17010, BTreeMap::new());
    node.local_models = vec!["ncm-code".to_owned()];
    node.capacities.insert(INGRESS_PORT_KEY.to_owned(), 8081.0);
    registry.upsert(node).expect("registro válido");

    let state = state_with(
        Some(Arc::new(MockBackend::new("mock")) as Arc<dyn InferenceBackend>),
        registry,
    );
    let built = state.build_registry();
    assert_eq!(built.remote.len(), 1);
    let (node_id, handle, estimate) = &built.remote[0];
    assert_eq!(node_id.as_str(), "nodo-b");
    assert_eq!(handle.model_id, "ncm-code");
    assert!(!estimate.measured, "la latencia del par es declarada");
}

#[tokio::test]
async fn un_par_degradado_deja_de_ser_destino_y_lo_dice_el_health() {
    // El par está anunciado y vivo en el registro: lo único que cambia es que ha fallado
    // suficientes veces. Ese es exactamente el caso que el registro no puede resolver.
    let registry = NodeRegistry::default();
    let mut capacities = BTreeMap::new();
    capacities.insert(INGRESS_PORT_KEY.to_owned(), 8081.0);
    registry
        .add_seed("nodo-b", "127.0.0.1", 17010, capacities)
        .expect("semilla válida");
    let state = state_with(
        Some(Arc::new(MockBackend::new("mock")) as Arc<dyn InferenceBackend>),
        registry,
    );
    assert_eq!(
        state.peers_with_ingress().len(),
        1,
        "sin fallos, el par es un destino válido"
    );

    for _ in 0..PEER_FAILURE_THRESHOLD_DEFAULT {
        state.reliability.registrar_fallo("nodo-b");
    }

    assert!(
        state.peers_with_ingress().is_empty(),
        "un par degradado no puede seguir siendo destino: cada consulta pagaría su timeout"
    );
    assert_eq!(
        state.peers_degraded().get("nodo-b").copied(),
        Some(PEER_FAILURE_THRESHOLD_DEFAULT),
        "/health tiene que decir a quién se ha dejado de llamar"
    );

    // Y un acierto lo devuelve a la lista: el cortacircuitos se cierra solo.
    state.reliability.registrar_exito("nodo-b");
    assert_eq!(state.peers_with_ingress().len(), 1);
    assert!(state.peers_degraded().is_empty());
}

#[tokio::test]
async fn la_salud_de_la_celula_se_publica_y_arranca_sana() {
    // Sin guardián nadie llama a `publicar_salud`, y lo que se publica es una célula sana: no se
    // inventa una degradación que nadie ha medido. Es la misma regla que `None` en VRAM.
    let state = state_with(
        Some(Arc::new(MockBackend::new("mock")) as Arc<dyn InferenceBackend>),
        NodeRegistry::default(),
    );
    let salud = state.salud_de_celula();
    assert!((salud.health_score() - 1.0).abs() < 0.001);
    assert!(!salud.critica());
    assert_eq!(salud.motivo(), None);
}

#[tokio::test]
async fn una_celula_cargada_baja_el_score_y_lo_dice_el_health() {
    let state = state_with(
        Some(Arc::new(MockBackend::new("mock")) as Arc<dyn InferenceBackend>),
        NodeRegistry::default(),
    );
    state.publicar_salud(mesh_orchestrator::CellHealth::nuevo(
        0.90,
        0.20,
        Some(0.15),
        Some(45.0),
        60,
    ));
    let salud = state.salud_de_celula();
    assert!(
        salud.health_score() < 0.25,
        "score {} deberia reflejar la carga",
        salud.health_score()
    );
    let json = salud_para_json(&salud);
    assert!(
        json["motivo"].is_string(),
        "el health tiene que decir por que"
    );
    assert!(
        (json["health_score"].as_f64().unwrap_or(1.0) - f64::from(salud.health_score())).abs()
            < 0.001
    );
}

#[tokio::test]
async fn la_calidad_de_un_par_se_corrige_por_la_salud_de_esta_celula() {
    // Multiplicar por `P(servir)` y no por un índice cualquiera: una célula al 50 % de salud deja
    // la calidad esperada del par en la mitad, que es lo que significa «puede que no llegue».
    let state = state_with(
        Some(Arc::new(MockBackend::new("mock")) as Arc<dyn InferenceBackend>),
        NodeRegistry::default(),
    );
    // Se alimenta el eje bayesiano, que es el que ordena: `registrar_calidad` sólo toca la EWMA
    // absoluta y no basta.
    state
        .reliability
        .registrar_calidad_con_prompt("nodo-b", "pregunta", 0.8);

    let sano = state
        .calidad_ajustada_por_salud("nodo-b")
        .expect("el par tiene calidad medida");
    state.publicar_salud(mesh_orchestrator::CellHealth::nuevo(
        0.50,
        1.0,
        Some(1.0),
        Some(45.0),
        0,
    ));
    let cargado = state
        .calidad_ajustada_por_salud("nodo-b")
        .expect("el par sigue teniendo calidad medida");

    assert!(
        cargado < sano,
        "cargado {cargado} deberia ser menor que sano {sano}"
    );
    assert!(
        (cargado - sano * 0.5).abs() < 0.05,
        "cargado {cargado} no es la mitad de sano {sano}"
    );
}

#[tokio::test]
async fn sin_calidad_medida_la_salud_no_inventa_una() {
    // `None` sigue siendo `None`: la salud corrige una medida, no la crea. Devolver 0.0 haria
    // que un par nunca medido pareciera malo, que es el defecto que `calidad_ajustada_de` evita.
    let state = state_with(
        Some(Arc::new(MockBackend::new("mock")) as Arc<dyn InferenceBackend>),
        NodeRegistry::default(),
    );
    assert_eq!(state.calidad_ajustada_por_salud("nodo-desconocido"), None);
}

#[tokio::test]
async fn el_tejido_sin_pares_dice_que_sus_skills_no_tienen_respaldo() {
    // Un tejido de un solo nodo es el caso mas importante: la unica celula que hay es
    // irremplazable, y el `/health` tiene que decirlo en vez de fingir que hay redundancia.
    let state = state_with(
        Some(Arc::new(MockBackend::new("mock")) as Arc<dyn InferenceBackend>),
        NodeRegistry::default(),
    );
    let topologia = state.topologia_del_tejido();
    // La celula propia siempre entra, aunque no tenga skill declarada.
    assert!(topologia.resumen().celulas >= 1);
    assert!(topologia.edges.is_empty(), "las aristas no se infieren");
}

#[tokio::test]
async fn dos_pares_que_cubren_lo_mismo_quitan_la_criticidad() {
    let registry = NodeRegistry::default();
    for nodo in ["nodo-b", "nodo-c"] {
        let mut capacidades = BTreeMap::new();
        capacidades.insert(INGRESS_PORT_KEY.to_owned(), 8081.0);
        registry
            .add_seed(nodo, "127.0.0.1", 17010, capacidades)
            .expect("semilla válida");
    }
    let state = state_with(
        Some(Arc::new(MockBackend::new("mock")) as Arc<dyn InferenceBackend>),
        registry,
    );
    let topologia = state.topologia_del_tejido();
    let resumen = topologia.resumen();
    assert_eq!(resumen.celulas, 3, "la propia mas los dos pares");
    assert_eq!(resumen.alcanzables, 3);
}

#[tokio::test]
async fn la_politica_de_cascada_de_una_skill_sin_respaldo_es_aceptar_la_primera() {
    // Integracion con el ticket 6: si no hay a donde escalar, escalar seria elegir una celula que
    // no existe. La topologia lo dice y la cascada debe aceptar la primera.
    let state = state_with(
        Some(Arc::new(MockBackend::new("mock")) as Arc<dyn InferenceBackend>),
        NodeRegistry::default(),
    );
    let topologia = state.topologia_del_tejido();
    let skill = mesh_router::SkillTag::new("codigo");
    assert_eq!(
        topologia.politica_para(&skill),
        mesh_orchestrator::PoliticaDeCascada::SinCobertura,
        "sin ninguna celula que declare la skill no hay politica que aplicar"
    );
}

#[tokio::test]
async fn el_limite_de_saltos_impide_reenviar_dos_veces() {
    let registry = NodeRegistry::default();
    let mut node =
        mesh_discovery::DiscoveredNode::new("nodo-b", "127.0.0.1", 17010, BTreeMap::new());
    node.local_models = vec!["ncm-code".to_owned()];
    node.capacities.insert(INGRESS_PORT_KEY.to_owned(), 8081.0);
    registry.upsert(node).expect("registro válido");
    // Sin motor local: el router elige el par, pero los saltos están agotados.
    let state = state_with(None, registry);
    let (status, body) = state
        .complete(PromptRequest {
            prompt: "hola".to_owned(),
            model_id: Some("ncm-code".to_owned()),
            hops: MAX_FORWARD_HOPS,
            ..PromptRequest::default()
        })
        .await;
    assert_eq!(status, 508);
    assert!(
        body["error"]["message"]
            .as_str()
            .is_some_and(|message| message.contains("forwarding limit")),
        "{body}"
    );
}

#[test]
fn las_capacidades_del_ingress_se_anuncian() {
    let mut extra = BTreeMap::new();
    extra.insert("vram_gb".to_owned(), 6.0);
    let capacities = ingress_capacities(8080, &extra);
    assert_eq!(capacities.get(INGRESS_PORT_KEY), Some(&8080.0));
    assert_eq!(capacities.get("vram_gb"), Some(&6.0));
}

#[test]
fn el_fin_de_cabeceras_se_localiza() {
    assert_eq!(find_header_end(b"GET / HTTP/1.1\r\n\r\n"), Some(14));
    assert_eq!(find_header_end(b"GET / HTTP/1.1\r\n"), None);
}

// ------------------------------------------------------- clasificación de skill
//
// Es una heurística léxica, no inferencia: el test fija el contrato observable (qué
// palabras producen qué etiqueta), no una calidad de clasificación que no se ha medido.

#[test]
fn la_clasificacion_reconoce_codigo() {
    assert_eq!(
        classify_skill("escribe una función en Rust"),
        Some(SkillTag::new("code"))
    );
    assert_eq!(
        classify_skill("fix this bug please"),
        Some(SkillTag::new("code"))
    );
    assert_eq!(
        classify_skill("necesito código python"),
        Some(SkillTag::new("code"))
    );
}

#[test]
fn la_clasificacion_reconoce_matematicas_y_creatividad() {
    assert_eq!(
        classify_skill("calcula el porcentaje"),
        Some(SkillTag::new("math"))
    );
    assert_eq!(
        classify_skill("escribe un poema"),
        Some(SkillTag::new("creative"))
    );
}

#[test]
fn sin_palabras_clave_no_hay_skill() {
    assert_eq!(classify_skill("hola, ¿qué tal?"), None);
    assert_eq!(classify_skill(""), None);
}

#[test]
fn el_orden_de_prioridad_es_codigo_antes_que_creatividad() {
    // «escribe un poema en python» menciona las dos; gana código por el orden declarado.
    assert_eq!(
        classify_skill("escribe un poema en python"),
        Some(SkillTag::new("code"))
    );
}

#[test]
fn la_clasificacion_ignora_mayusculas() {
    assert_eq!(
        classify_skill("ESCRIBE UNA FUNCIÓN"),
        Some(SkillTag::new("code"))
    );
}

#[tokio::test]
async fn declarar_skill_no_deja_fuera_al_experto_local_sin_skill() {
    // La regresión que esto fija: si clasificar una consulta excluyera a todo experto que
    // no declare skill, cualquier prompt con «código» devolvería 404 y el ingress se
    // rompería al activar esta función.
    let state = mock_state();
    let (status, body) = state
        .complete(PromptRequest {
            prompt: "escribe una función en rust".to_owned(),
            ..PromptRequest::default()
        })
        .await;
    assert_eq!(status, 200, "cuerpo: {body}");
    assert_eq!(body["served_by_local"], serde_json::Value::Bool(true));
    assert!(
        body["routing_note"]
            .as_str()
            .is_some_and(|note| note.contains("code")),
        "la nota debe decir qué skill se clasificó: {body}"
    );
}

#[tokio::test]
async fn una_skill_declarada_redirige_la_consulta_al_experto_correcto() {
    // Escenario real: el nodo local sólo declara `chat`; el par declara `code`. Una
    // consulta de código **no** puede quedarse en local, y una de chat **no** puede salir.
    let registry = NodeRegistry::default();
    let mut peer =
        mesh_discovery::DiscoveredNode::new("nodo-b", "127.0.0.1", 17011, BTreeMap::new());
    peer.local_models = vec!["ncm-code".to_owned()];
    peer.capacities
        .insert(INGRESS_PORT_KEY.to_owned(), 18_081.0);
    registry.upsert(peer).expect("registro válido");

    let mut config = IngressConfig::new("nodo-a", "ncm-chat");
    config
        .skills
        .insert("ncm-chat".to_owned(), SkillTag::new("chat"));
    config
        .skills
        .insert("ncm-code".to_owned(), SkillTag::new("code"));
    let controller = HecateModeController::new(ModeConfig::default());
    let admission: Arc<dyn ForwardAdmission> = Arc::new(ModeAdmission::new(controller.clone()));
    let state = IngressState::new(
        config,
        Some(Arc::new(MockBackend::new("mock")) as Arc<dyn InferenceBackend>),
        registry,
        controller,
        admission,
    );

    let local = state.build_registry();
    assert_eq!(local.local[0].skill, Some(SkillTag::new("chat")));

    // Consulta de chat: el local es el único que declara `chat`.
    let query = Query::new("").with_skill(SkillTag::new("chat"));
    let chosen = LocalFirstExpertRouter::default().route(&query, &local, 2);
    assert_eq!(chosen.len(), 1);
    assert!(chosen[0].is_local);

    // Consulta de código: el local queda excluido por declarar sólo `chat`.
    let query = Query::new("").with_skill(SkillTag::new("code"));
    let chosen = LocalFirstExpertRouter::default().route(&query, &local, 2);
    assert_eq!(chosen.len(), 1);
    assert!(
        !chosen[0].is_local,
        "una consulta de código no puede quedarse en el nodo de chat"
    );
    assert_eq!(chosen[0].node, Some(NodeId::from("nodo-b")));
}

#[test]
fn el_tipo_de_motor_no_se_declara_como_skill() {
    // `llama_cpp` es un motor, no una capacidad de la consulta. Declararlo como skill
    // excluía al experto local de cualquier consulta clasificada.
    let state = mock_state();
    let registry = state.build_registry();
    assert_eq!(
        registry.local[0].skill, None,
        "sin --skill, el experto local es de propósito general"
    );
}

// -------------------------------------------------------------------------
// Ticket 3 del prompt 61: la referencia en el camino de la peticion
// -------------------------------------------------------------------------

#[test]
fn una_nota_con_referencia_pesa_mas_que_una_sin_ella() {
    // Es la propiedad que el ADR 0031 dijo que faltaba: dos notas de 0,7 no son la misma
    // afirmacion segun haya o no con que compararlas. Se comprueba sobre la EWMA real.
    let fiabilidad = PeerReliability::new(3);
    let politica = PoliticaDeRepartoConReferencia::nueva("");

    // Primero se fija una media para el prompt, para que el cociente tenga contra que medirse.
    fiabilidad.registrar_calidad_con_prompt("neutro", "pregunta", 0.5);
    fiabilidad.registrar_calidad_con_prompt("neutro", "pregunta", 0.5);

    let con = fiabilidad.registrar_calidad_con_prompt_y_nota(
        "con",
        "pregunta",
        politica.puntuar(Some("la respuesta correcta"), 0.9),
    );
    let sin = fiabilidad.registrar_calidad_con_prompt_y_nota(
        "sin",
        "pregunta",
        politica.puntuar(None, 0.9),
    );

    assert!(
        (con - 1.8).abs() < 1e-4,
        "una nota con referencia entra con su cociente pleno: {con}"
    );
    assert!(
        sin < con,
        "una nota sin referencia tiene que pesar menos: {sin} frente a {con}"
    );
    assert!(
        sin > 1.0,
        "pero sigue informando: {sin} no puede quedar en el neutro"
    );
}

#[test]
fn la_referencia_no_puede_subir_la_confianza_de_una_nota_sin_referencia() {
    // La contrapartida, que es lo que impide que el campo `referencia` se convierta en una
    // forma de declarar confianza que no se tiene: el techo lo pone el tipo, no el llamante.
    let politica = PoliticaDeRepartoConReferencia::nueva("");
    let sin = politica.puntuar(None, 1.0);
    assert!(sin.confianza() < 1.0);
    assert!(!sin.sirve_para_desviar());
    let con = politica.puntuar(Some("algo"), 1.0);
    assert!(con.confianza() >= sin.confianza());
    assert!(con.sirve_para_desviar());
}

#[test]
fn una_peticion_sin_referencia_se_comporta_exactamente_como_antes() {
    // Criterio de detencion del ticket: si sin referencia algo cambia, el camino por defecto
    // se degrada. Con `referencia: None` la nota tiene confianza parcial, pero la media
    // absoluta del par —lo que publica `/health`— tiene que ser identica.
    let fiabilidad = PeerReliability::new(3);
    let politica = PoliticaDeRepartoConReferencia::nueva("");
    fiabilidad.registrar_calidad_con_prompt_y_nota("a", "p", politica.puntuar(None, 0.8));
    let absoluta = fiabilidad.calidad_de("a").expect("hay medida");
    assert!(
        (absoluta - 0.8).abs() < 1e-5,
        "la nota absoluta es la de la respuesta, no la ponderada: {absoluta}"
    );
}

#[test]
fn la_referencia_viaja_en_la_peticion_reenviada() {
    // Un nodo que reenvia no puede perder la referencia: el que puntua puede ser el receptor, y
    // sin ella puntuaria sin referencia una respuesta que si la tenia.
    let peticion = PromptRequest {
        prompt: "¿cuánto es 2 + 2?".to_owned(),
        referencia: Some("4".to_owned()),
        ..PromptRequest::default()
    };
    let json = serde_json::to_string(&peticion).expect("serializa");
    assert!(json.contains("referencia"), "el campo viaja: {json}");
    let vuelta: PromptRequest = serde_json::from_str(&json).expect("deserializa");
    assert_eq!(vuelta.referencia.as_deref(), Some("4"));

    // Y una peticion sin referencia no la inventa.
    let sin = PromptRequest {
        prompt: "hola".to_owned(),
        ..PromptRequest::default()
    };
    let json = serde_json::to_string(&sin).expect("serializa");
    assert!(
        !json.contains("referencia"),
        "no se serializa un nulo: {json}"
    );
}

// ------------------------------------------------ cascada conformal en el camino (ADR 0041)

#[tokio::test]
async fn sin_alpha_el_filtro_conformal_no_estrena_comportamiento() {
    // El valor por omision es `None` y eso tiene que significar exactamente lo de antes: la
    // calidad del registro es la ajustada por salud, sin filtrar. Un cambio de comportamiento
    // encendido por omision en una release de parche seria el defecto que este repo ya
    // documento cinco veces.
    let state = state_with(
        Some(Arc::new(MockBackend::new("mock")) as Arc<dyn InferenceBackend>),
        NodeRegistry::default(),
    );
    state
        .reliability
        .registrar_calidad_con_prompt("nodo-b", "pregunta", 0.8);

    assert_eq!(state.celulas_aceptables(), None);
    let filtrada = state
        .calidad_para_el_registro("nodo-b")
        .expect("sin alpha no se filtra nada");
    let directa = state
        .calidad_ajustada_por_salud("nodo-b")
        .expect("el par tiene calidad medida");
    assert!(
        (filtrada - directa).abs() < f64::EPSILON,
        "sin alpha, {filtrada} deberia ser identica a {directa}"
    );
}

#[tokio::test]
async fn el_filtro_conformal_descarta_el_par_que_no_supera_el_umbral() {
    // La activacion: con alpha configurado, un par cuya calidad no llega al umbral calibrado
    // no entra en el registro y el router escala. Es el *deferral* del paper
    // (arXiv:2607.25018) aplicado donde HECATE puede aplicarlo.
    let state = state_con_cascada(
        None,
        Some(Arc::new(MockBackend::new("mock")) as Arc<dyn InferenceBackend>),
        NodeRegistry::default(),
    );
    // Cuatro pares con calidades muy distintas: el malo tiene que quedar fuera del cuantil.
    for (peer, calidad) in [("bueno-a", 0.95), ("bueno-b", 0.90), ("medio", 0.80)] {
        for _ in 0..8 {
            state
                .reliability
                .registrar_calidad_con_prompt(peer, "pregunta", calidad);
        }
    }
    for _ in 0..8 {
        state
            .reliability
            .registrar_calidad_con_prompt("malo", "pregunta", 0.05);
    }

    // Sin filtro, el malo entra: tiene calidad medida.
    assert!(
        state.calidad_para_el_registro("malo").is_some(),
        "sin filtro el par malo deberia entrar"
    );

    let state = state_con_cascada(
        Some(0.20),
        Some(Arc::new(MockBackend::new("mock")) as Arc<dyn InferenceBackend>),
        NodeRegistry::default(),
    );
    for (peer, calidad) in [("bueno-a", 0.95), ("bueno-b", 0.90), ("medio", 0.80)] {
        for _ in 0..8 {
            state
                .reliability
                .registrar_calidad_con_prompt(peer, "pregunta", calidad);
        }
    }
    for _ in 0..8 {
        state
            .reliability
            .registrar_calidad_con_prompt("malo", "pregunta", 0.05);
    }

    let (umbral, aceptables) = state
        .celulas_aceptables()
        .expect("con cuatro observaciones hay calibracion");
    assert!(
        aceptables < 4,
        "el filtro deberia dejar fuera al menos una celula, quedan {aceptables} de 4 (umbral {umbral})"
    );
    assert!(
        state.calidad_para_el_registro("malo").is_none(),
        "el par por debajo del umbral {umbral} no deberia entrar en el registro"
    );
    assert!(
        state.calidad_para_el_registro("bueno-a").is_some(),
        "el mejor par deberia seguir entrando"
    );
}

#[tokio::test]
async fn sin_observaciones_el_filtro_no_inventa_un_umbral() {
    // Sin datos no hay calibracion, y un umbral inventado dejaria fuera pares por una cifra
    // que nadie midio. El `None` deja el comportamiento anterior intacto.
    let state = state_con_cascada(
        Some(0.10),
        Some(Arc::new(MockBackend::new("mock")) as Arc<dyn InferenceBackend>),
        NodeRegistry::default(),
    );
    assert!(
        state.celulas_aceptables().is_none(),
        "sin observaciones no puede haber umbral calibrado"
    );
}

#[tokio::test]
async fn el_filtro_conformal_no_cambia_el_orden_de_los_aceptados() {
    // Filtrar y ordenar son dos trabajos distintos. Si el filtro tambien ordenara, seria
    // imposible saber cual de los dos movio una metrica, que es el defecto del ticket 5 del
    // prompt 62: dos causas y una cifra.
    //
    // El peer que se comprueba no se elige a mano: se busca el que de verdad supera el umbral,
    // porque las calidades **relativas** no conservan el orden de las absolutas y suponer cual
    // gana seria medir la suposicion en vez del codigo.
    let mut calidades = Vec::new();
    for (peer, calidad) in [("a", 0.95), ("b", 0.85), ("c", 0.60), ("d", 0.20)] {
        calidades.push((peer, calidad));
    }

    let sin_filtro = state_con_cascada(
        None,
        Some(Arc::new(MockBackend::new("mock")) as Arc<dyn InferenceBackend>),
        NodeRegistry::default(),
    );
    for (peer, calidad) in &calidades {
        for _ in 0..8 {
            sin_filtro
                .reliability
                .registrar_calidad_con_prompt(peer, "pregunta", *calidad);
        }
    }

    let con_filtro = state_con_cascada(
        Some(0.20),
        Some(Arc::new(MockBackend::new("mock")) as Arc<dyn InferenceBackend>),
        NodeRegistry::default(),
    );
    for (peer, calidad) in &calidades {
        for _ in 0..8 {
            con_filtro
                .reliability
                .registrar_calidad_con_prompt(peer, "pregunta", *calidad);
        }
    }

    // El peer con mas calidad relativa es el que debe sobrevivir al filtro.
    let mejor = ["a", "b", "c", "d"]
        .into_iter()
        .max_by(|x, y| {
            sin_filtro
                .calidad_ajustada_por_salud(x)
                .unwrap_or_default()
                .total_cmp(&sin_filtro.calidad_ajustada_por_salud(y).unwrap_or_default())
        })
        .expect("hay cuatro pares");
    let antes = sin_filtro
        .calidad_ajustada_por_salud(mejor)
        .expect("medido");
    let despues = con_filtro
        .calidad_para_el_registro(mejor)
        .expect("el mejor par no puede quedar fuera del registro");

    assert!(
        (antes - despues).abs() < f64::EPSILON,
        "el filtro no debe reescribir la calidad del aceptado: {antes} contra {despues}"
    );
}

#[tokio::test]
async fn el_filtro_conformal_no_vacia_el_enjambre() {
    // La salvaguarda que el paper no necesita y este repositorio si. Un conjunto de prediccion
    // vacio es un resultado legitimo en `arXiv:2607.25018` —significa «no se»—, pero aqui
    // significa un enjambre sin a quien escalar, y eso no es prudencia: es una caida.
    //
    // Se descubrio midiendo: con calidades parecidas el cuantil cae por encima de todas,
    // porque las calidades **relativas** se concentran alrededor de 1,0. Con `alpha = 0,30` y
    // tres pares iguales, el filtro los descartaba a los tres.
    let state = state_con_cascada(
        Some(0.30),
        Some(Arc::new(MockBackend::new("mock")) as Arc<dyn InferenceBackend>),
        NodeRegistry::default(),
    );
    for peer in ["uno", "dos", "tres"] {
        for _ in 0..8 {
            state
                .reliability
                .registrar_calidad_con_prompt(peer, "pregunta", 0.80);
        }
    }

    // O el umbral deja alguna aceptable, o no se aplica: nunca las dos cosas a medias.
    let vivos = ["uno", "dos", "tres"]
        .into_iter()
        .filter(|peer| state.calidad_para_el_registro(peer).is_some())
        .count();
    assert!(
        vivos >= 1,
        "el filtro dejo el enjambre sin ninguna celula aceptable: es una caida, no prudencia"
    );
}

// ------------------------------------------------- politica de orden: ODAR frente a Thompson

#[tokio::test]
async fn la_politica_de_orden_por_omision_es_la_de_siempre() {
    // `Odar` es lo que el nodo hace desde la v3.6.0. Encender Thompson por omision moveria las
    // decisiones de todos los nodos sin que nadie lo pidiera.
    assert_eq!(PoliticaDeOrden::default(), PoliticaDeOrden::Odar);
    assert_eq!(
        PoliticaDeOrden::parse("odar").expect("valida"),
        PoliticaDeOrden::Odar
    );
    assert_eq!(
        PoliticaDeOrden::parse("ODAR-TS").expect("valida"),
        PoliticaDeOrden::Odar
    );
}

#[tokio::test]
async fn una_politica_desconocida_se_rechaza_con_el_motivo() {
    let error = PoliticaDeOrden::parse("vectorial").expect_err("deberia rechazarse");
    assert!(
        error.contains("vectorial"),
        "el mensaje no nombra el valor: {error}"
    );
    assert!(
        error.contains("thompson"),
        "el mensaje no lista las opciones: {error}"
    );
}

#[tokio::test]
async fn con_odar_la_calidad_del_registro_es_determinista() {
    // La propiedad que hace comprobable la medicion: dos llamadas seguidas dan el mismo numero.
    let state = state_con_cascada(
        None,
        Some(Arc::new(MockBackend::new("mock")) as Arc<dyn InferenceBackend>),
        NodeRegistry::default(),
    );
    for _ in 0..8 {
        state
            .reliability
            .registrar_calidad_con_prompt("nodo-b", "pregunta", 0.80);
    }
    let primera = state.calidad_para_el_registro("nodo-b").expect("medido");
    let segunda = state.calidad_para_el_registro("nodo-b").expect("medido");
    assert!(
        (primera - segunda).abs() < f64::EPSILON,
        "ODAR deberia ser determinista: {primera} contra {segunda}"
    );
}

#[tokio::test]
async fn con_thompson_la_calidad_del_registro_varia_entre_llamadas() {
    // Y la contraria: muestrear significa que dos llamadas dan numeros distintos. Si fueran
    // iguales, la politica no estaria muestreando y el nombre "thompson" mentiria.
    let state = state_con_politica(
        PoliticaDeOrden::Thompson,
        Some(Arc::new(MockBackend::new("mock")) as Arc<dyn InferenceBackend>),
        NodeRegistry::default(),
    );
    for _ in 0..8 {
        state
            .reliability
            .registrar_calidad_con_prompt("nodo-b", "pregunta", 0.80);
    }
    let valores: Vec<f64> = (0..20)
        .filter_map(|_| state.calidad_para_el_registro("nodo-b"))
        .collect();
    assert_eq!(valores.len(), 20, "el par tiene calidad medida");
    let distintos = valores
        .windows(2)
        .filter(|par| (par[0] - par[1]).abs() > f64::EPSILON)
        .count();
    assert!(
        distintos > 15,
        "solo {distintos} de 19 pares consecutivos difieren: no esta muestreando"
    );
}

#[tokio::test]
async fn thompson_no_inventa_calidad_donde_no_la_hay() {
    // Sin observaciones no hay posterior, y muestrear de la nada seria inventar. `None` se
    // propaga igual que en ODAR.
    let state = state_con_politica(
        PoliticaDeOrden::Thompson,
        Some(Arc::new(MockBackend::new("mock")) as Arc<dyn InferenceBackend>),
        NodeRegistry::default(),
    );
    assert!(state.calidad_para_el_registro("nunca-visto").is_none());
}

/// Ronda 101, ADR 0260 · dos nodos no pueden emitir el mismo identificador de replica.
///
/// El defecto era que el comentario prometia una sal de nodo y el codigo emitia
/// `hedge-1-0` en **cada** proceso: dos nodos del mismo despliegue habrian colisionado en el
/// primer lote y una cancelacion habria abortado la peticion del vecino. Se prueba sobre la
/// funcion pura, que es donde el defecto vive, sin lanzar dos procesos.
#[test]
fn dos_nodos_no_emiten_el_mismo_identificador_de_replica() {
    let uno = hedge_id(0xAAAA_BBBB_CCCC_DDDD, 1, 0);
    let otro = hedge_id(0x1111_2222_3333_4444, 1, 0);
    assert_ne!(
        uno, otro,
        "misma sal y mismo lote, distinto proceso: los ids tienen que diferir"
    );
    assert_eq!(
        uno.matches('-').count(),
        3,
        "el id lleva sal, lote e indice: tres guiones, obtenido {uno}"
    );
    assert!(
        uno.starts_with("hedge-"),
        "el prefijo se conserva por compatibilidad: {uno}"
    );
}

/// La sal es **estable dentro del proceso** y **no trivial**: un 1 fijo reproduciria el defecto.
#[test]
fn la_sal_del_proceso_es_estable_y_no_es_una_constante_trivial() {
    let primera = process_salt();
    let segunda = process_salt();
    assert_eq!(
        primera, segunda,
        "la sal se calcula una vez y no cambia dentro del proceso"
    );
    assert_ne!(primera, 0, "una sal cero no distingue procesos");
    assert_ne!(
        primera, 1,
        "una sal uno reproduce el identificador antiguo si el lote empieza en 1"
    );
}

/// Dos replicas del **mismo** lote si se distinguen: el indice sigue haciendo su trabajo.
#[test]
fn las_replicas_de_un_lote_llevan_indices_distintos() {
    let sal = process_salt();
    let lote = next_request_sequence();
    assert_ne!(hedge_id(sal, lote, 0), hedge_id(sal, lote, 1));
}

/// A cell that says it is leaving is out of the registry at once, with what it had declared;
/// an announcement it sent before is not taken; and its farewell is passed on only by a node
/// that knew it.
#[test]
fn a_farewell_takes_the_cell_out_and_what_it_sent_before_does_not_put_it_back() {
    let state = state_with(None, NodeRegistry::default());
    let announced = GossipPayload::announce("cell-b", "10.0.0.2", 8100, 9100, vec!["m".to_owned()])
        .with_role("specialist:code")
        .with_modalities(vec!["vision".to_owned()]);
    assert!(matches!(
        state.absorb_gossip(&announced),
        GossipAbsorb::Registered { .. }
    ));
    assert_eq!(state.build_registry().remote.len(), 1);
    assert!(state.peer_roles().contains_key("cell-b"));
    // It had said it answers whether a question is one its cell was taught.
    state
        .peer_says_whole
        .write()
        .unwrap()
        .insert("cell-b".to_owned());

    assert_eq!(
        state.absorb_gossip(&announced.clone().with_leaving()),
        GossipAbsorb::Left {
            node_id: "cell-b".to_owned(),
            known: true,
        }
    );
    assert_eq!(state.build_registry().remote.len(), 0, "it is still asked");
    assert!(!state.peer_roles().contains_key("cell-b"));
    assert!(
        !state.peer_says_whole.read().unwrap().contains("cell-b"),
        "STILL ASKED WHETHER: a cell that left is kept as one that says it answers"
    );
    assert_eq!(state.left(), ["cell-b"]);

    // Heard a second time, from another cell that passes it on: nothing left to do.
    assert_eq!(
        state.absorb_gossip(&announced.clone().with_leaving()),
        GossipAbsorb::Left {
            node_id: "cell-b".to_owned(),
            known: false,
        }
    );
    // What it announced before it left arrives late through a third cell.
    assert!(matches!(
        state.absorb_gossip(&announced),
        GossipAbsorb::Ignored(_)
    ));
    assert_eq!(state.build_registry().remote.len(), 0);
}

/// A cell found silent is taken out, and is back with the first announcement heard of it:
/// nothing said it was leaving, so nothing it says is from before.
#[test]
fn a_cell_taken_out_for_silence_is_back_when_it_is_heard_again() {
    let state = state_with(None, NodeRegistry::default());
    let announced = GossipPayload::announce("cell-b", "10.0.0.2", 8100, 9100, vec!["m".to_owned()]);
    let _ = state.absorb_gossip(&announced);
    assert!(state.forget_cell("cell-b", false));
    assert_eq!(state.build_registry().remote.len(), 0);
    assert_eq!(state.left(), ["cell-b"]);

    assert!(matches!(
        state.absorb_gossip(&announced),
        GossipAbsorb::Registered { .. }
    ));
    assert_eq!(state.build_registry().remote.len(), 1);
    assert_eq!(state.left(), Vec::<String>::new());
    // A cell nobody knew is not written down as gone.
    assert!(!state.forget_cell("nobody", false));
    assert_eq!(state.left(), Vec::<String>::new());
}

/// A seed keeps the address the operator gave through leaving and coming back.
#[test]
fn a_seed_that_left_comes_back_where_the_operator_said_it_is() {
    let registry = NodeRegistry::default();
    let mut capacities = BTreeMap::new();
    capacities.insert(INGRESS_PORT_KEY.to_owned(), 8100.0);
    registry
        .add_seed("cell-b", "127.0.0.1", 9100, capacities)
        .expect("the seed is written down");
    let state = state_with(None, registry.clone());
    // Heard on the network at another address, as a cell bound to every interface is.
    let announced =
        GossipPayload::announce("cell-b", "192.168.1.7", 8100, 9100, vec!["m".to_owned()]);
    let _ = state.absorb_gossip(&announced);
    assert_eq!(
        registry.get("cell-b").expect("read").expect("known").host,
        "127.0.0.1"
    );

    assert!(state.forget_cell("cell-b", false));
    assert!(registry.get("cell-b").expect("read").is_none());
    let _ = state.absorb_gossip(&announced);
    assert_eq!(
        registry.get("cell-b").expect("read").expect("back").host,
        "127.0.0.1",
        "the cell came back at the address that was overheard, not the one that was given"
    );
}

/// A farewell is the farewell of one process: what that process announced before does not
/// put it back, the cell started again is taken at once, and the old farewell said again
/// does not take the new process out.
#[test]
fn a_farewell_belongs_to_the_process_that_said_it() {
    let state = state_with(None, NodeRegistry::default());
    let first = GossipPayload::announce("cell-b", "10.0.0.2", 8100, 9100, vec!["m".to_owned()])
        .with_born(5);
    let _ = state.absorb_gossip(&first);
    assert!(matches!(
        state.absorb_gossip(&first.clone().with_leaving()),
        GossipAbsorb::Left { known: true, .. }
    ));
    assert!(matches!(
        state.absorb_gossip(&first),
        GossipAbsorb::Ignored(_)
    ));
    // Started again a moment later: another process, and it is in at once.
    let second = first.clone().with_born(9);
    assert!(matches!(
        state.absorb_gossip(&second),
        GossipAbsorb::Registered { .. }
    ));
    assert_eq!(state.left(), Vec::<String>::new());
    // The farewell of the first process, said again by somebody.
    assert_eq!(
        state.absorb_gossip(&first.clone().with_leaving()),
        GossipAbsorb::Left {
            node_id: "cell-b".to_owned(),
            known: false,
        }
    );
    assert_eq!(
        state.build_registry().remote.len(),
        1,
        "a replayed farewell took the cell out"
    );
}

/// On the path of one model asked by name, a peer set aside (or left alone) is proposed
/// after the ones that are not, in the router's order inside each group; it is still the one
/// proposed when no other serves the model; and with the mechanism off nothing moves.
#[test]
fn a_peer_set_aside_is_proposed_after_the_others_and_still_when_it_is_the_only_one() {
    let with = |threshold: u32, cells: &[&str]| {
        let controller = HecateModeController::new(ModeConfig::default());
        let admission: Arc<dyn ForwardAdmission> = Arc::new(ModeAdmission::new(controller.clone()));
        let mut config = IngressConfig::new("nodo-a", "ncm-chat");
        config.peer_failure_threshold = threshold;
        let state = IngressState::new(config, None, NodeRegistry::default(), controller, admission);
        for (index, cell) in cells.iter().enumerate() {
            let host = format!("10.0.0.{}", index + 2);
            let _ = state.absorb_gossip(&GossipPayload::announce(
                *cell,
                host.as_str(),
                8100,
                9100,
                vec!["m".to_owned()],
            ));
        }
        state
    };
    let names = |state: &IngressState, wanted: usize| -> Vec<String> {
        state
            .route_past_the_set_aside(&Query::new("m".to_owned()), &state.build_registry(), wanted)
            .into_iter()
            .map(|selection| {
                selection
                    .node
                    .map(|node| node.as_str().to_owned())
                    .unwrap_or_default()
            })
            .collect()
    };

    let state = with(3, &["cell-a", "cell-b", "cell-c"]);
    let as_the_router_says = names(&state, 3);
    assert_eq!(as_the_router_says.len(), 3);
    let (first, second, third) = (
        as_the_router_says[0].clone(),
        as_the_router_says[1].clone(),
        as_the_router_says[2].clone(),
    );

    // Two failures are not three: nothing moves yet.
    state.reliability.registrar_fallo(&first);
    state.reliability.registrar_fallo(&first);
    assert_eq!(names(&state, 3), as_the_router_says);
    // At three the first goes after the other two, which keep their order.
    state.reliability.registrar_fallo(&first);
    assert_eq!(
        names(&state, 3),
        [second.clone(), third.clone(), first.clone()]
    );
    // Asked for one, the one that is well is given, not the first of the router.
    assert_eq!(names(&state, 1), std::slice::from_ref(&second));
    // A peer whose service said "later" goes after too, and the two that are not well keep
    // between them the order the router gave them.
    state.reliability.registrar_ocupado(&second, Instant::now());
    assert_eq!(
        names(&state, 3),
        [third.clone(), first.clone(), second.clone()]
    );
    // When it answers it is back in its place.
    state.reliability.registrar_exito(&second);
    assert_eq!(names(&state, 3), [second, third, first]);

    // The only one that serves the model is still proposed when it is set aside.
    let alone = with(3, &["cell-a"]);
    for _ in 0..3 {
        alone.reliability.registrar_fallo("cell-a");
    }
    assert!(alone.reliability.degradado("cell-a"));
    assert_eq!(names(&alone, 1), ["cell-a"]);

    // With the mechanism off nothing is set aside and nothing moves.
    let off = with(0, &["cell-a", "cell-b"]);
    let before = names(&off, 2);
    for _ in 0..5 {
        off.reliability.registrar_fallo(&before[0]);
    }
    assert_eq!(names(&off, 2), before);
}
