//! El binario pregunta al modelo con la instrucción del contrato (R149, R151).
//!
//! # Qué se prueba aquí, y por qué no basta con leer el fuente
//!
//! R8 pide **activación, no envío**: un ticket cuenta si cambia lo que el binario hace, no si añade
//! un módulo. Un `#[test]` que comprobara `IngressConfig::instruccion_sistema` pasaría en verde
//! aunque nadie leyera el campo en el camino de la petición — es exactamente la forma del defecto
//! que la ronda 62 encontró y que costó +10,68 puntos.
//!
//! Así que aquí se arranca el binario de verdad y se le pone delante un **motor falso** que
//! escucha en un puerto, guarda la ruta y el cuerpo que recibe, y contesta lo que contestaría
//! `llama-server`. El test afirma sobre lo que el binario **manda**, no sobre lo que el código dice
//! que mandaría.
//!
//! # Las dos rutas no son un detalle
//!
//! `llama-server` sirve las dos cosas en el mismo puerto:
//!
//! * `POST /completion` — **continúa texto**. El modelo sigue escribiendo lo que parezca.
//! * `POST /v1/chat/completions` — aplica la **plantilla de chat**. El modelo sabe que le toca
//!   responder.
//!
//! Hasta la ronda 92 el producto usaba sólo la primera, y por eso el modelo gastaba el tope de
//! tokens en una continuación en bucle. La diferencia está medida: la misma tarea devolvía 96
//! tokens de bucle por `/completion` y 6 tokens con la respuesta correcta por la plantilla. Por eso
//! el test afirma sobre la **ruta**, que es lo que cambia el comportamiento del modelo.

use std::io::{BufRead, BufReader, Read, Write};
use std::net::{TcpListener, TcpStream};
use std::process::{Child, Command, Stdio};
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};

/// Una petición que el binario mandó al motor falso.
#[derive(Debug, Clone)]
struct Peticion {
    ruta: String,
    cuerpo: serde_json::Value,
}

/// Motor falso: escucha, guarda lo que recibe y contesta como `llama-server`.
///
/// Contesta a las dos rutas con la forma de cada dialecto porque el test necesita que el binario
/// llegue hasta el final del camino (y publique su respuesta) tanto en el camino nuevo como en el
/// antiguo. Un motor que sólo entendiera una de las dos haría que el test del otro camino midiera
/// un error de red en vez del camino.
struct MotorFalso {
    puerto: u16,
    peticiones: Arc<Mutex<Vec<Peticion>>>,
}

impl MotorFalso {
    /// Arranca el motor en un puerto efímero y devuelve su manejador.
    fn arrancar() -> Self {
        let listener = TcpListener::bind("127.0.0.1:0").expect("bind del motor falso");
        let puerto = listener.local_addr().expect("direccion local").port();
        let peticiones: Arc<Mutex<Vec<Peticion>>> = Arc::new(Mutex::new(Vec::new()));
        let registro = Arc::clone(&peticiones);

        std::thread::spawn(move || {
            for conexion in listener.incoming() {
                let Ok(mut socket) = conexion else { continue };
                let registro = Arc::clone(&registro);
                std::thread::spawn(move || {
                    let _ = atender(&mut socket, &registro);
                });
            }
        });

        Self { puerto, peticiones }
    }

    /// El endpoint que se le pasa al binario con `--backend-endpoint`.
    fn endpoint(&self) -> String {
        format!("http://127.0.0.1:{}", self.puerto)
    }

    /// Las peticiones recibidas hasta ahora, copiadas.
    fn recibidas(&self) -> Vec<Peticion> {
        self.peticiones.lock().expect("registro").clone()
    }

    /// Las peticiones a una ruta concreta.
    fn a_la_ruta(&self, ruta: &str) -> Vec<Peticion> {
        self.recibidas()
            .into_iter()
            .filter(|peticion| peticion.ruta == ruta)
            .collect()
    }
}

/// Atiende una conexión: lee la petición, la apunta y contesta según la ruta.
fn atender(socket: &mut TcpStream, registro: &Arc<Mutex<Vec<Peticion>>>) -> std::io::Result<()> {
    socket.set_read_timeout(Some(Duration::from_secs(10)))?;
    let mut lector = BufReader::new(socket.try_clone()?);

    let mut linea_de_peticion = String::new();
    lector.read_line(&mut linea_de_peticion)?;
    let ruta = linea_de_peticion
        .split_whitespace()
        .nth(1)
        .unwrap_or("/")
        .to_owned();

    let mut longitud = 0_usize;
    loop {
        let mut cabecera = String::new();
        if lector.read_line(&mut cabecera)? == 0 {
            break;
        }
        let limpia = cabecera.trim_end();
        if limpia.is_empty() {
            break;
        }
        if let Some((nombre, valor)) = limpia.split_once(':')
            && nombre.eq_ignore_ascii_case("content-length")
        {
            longitud = valor.trim().parse().unwrap_or(0);
        }
    }

    let mut cuerpo = vec![0_u8; longitud];
    if longitud > 0 {
        lector.read_exact(&mut cuerpo)?;
    }
    let texto = String::from_utf8_lossy(&cuerpo).to_string();
    let json: serde_json::Value = serde_json::from_str(&texto).unwrap_or(serde_json::Value::Null);

    // `/health` lo pide el adaptador para saber si el motor está vivo. No es una generación y no se
    // apunta: contarla ensuciaría las afirmaciones sobre cuántas peticiones de generación hubo.
    if ruta == "/health" {
        return responder(socket, "200 OK", r#"{"status":"ok"}"#);
    }

    registro.lock().expect("registro").push(Peticion {
        ruta: ruta.clone(),
        cuerpo: json,
    });

    if ruta == "/v1/chat/completions" {
        let respuesta = serde_json::json!({
            "choices": [{ "message": { "role": "assistant", "content": "12:00" } }],
            "usage": { "completion_tokens": 3 },
        })
        .to_string();
        responder(socket, "200 OK", &respuesta)
    } else {
        let respuesta = serde_json::json!({
            "content": " Por ejemplo, 10:00, 12:30",
            "timings": { "predicted_n": 64, "predicted_ms": 900.0 },
        })
        .to_string();
        responder(socket, "200 OK", &respuesta)
    }
}

/// Escribe una respuesta HTTP/1.1 con cuerpo JSON.
fn responder(socket: &mut TcpStream, estado: &str, cuerpo: &str) -> std::io::Result<()> {
    let respuesta = format!(
        "HTTP/1.1 {estado}\r\nContent-Type: application/json\r\nContent-Length: {}\r\n\
         Connection: close\r\n\r\n{cuerpo}",
        cuerpo.len()
    );
    socket.write_all(respuesta.as_bytes())?;
    socket.flush()
}

/// Proceso del nodo, con limpieza garantizada aunque el test falle.
struct Nodo {
    child: Child,
    ingress_port: u16,
}

impl Drop for Nodo {
    fn drop(&mut self) {
        let _ = self.child.kill();
        let _ = self.child.wait();
    }
}

/// Arranca un nodo contra el motor falso, con banderas extra al final.
fn arrancar_nodo(motor: &MotorFalso, extra: &[&str]) -> Nodo {
    let mut args = vec![
        "serve".to_owned(),
        "--node-id".to_owned(),
        "nodo-instruccion".to_owned(),
        "--layers".to_owned(),
        "0-5".to_owned(),
        "--listen".to_owned(),
        "127.0.0.1:0".to_owned(),
        "--model".to_owned(),
        "ncm-test".to_owned(),
        "--ingress".to_owned(),
        "127.0.0.1:0".to_owned(),
        "--backend".to_owned(),
        "llama_cpp".to_owned(),
        "--backend-endpoint".to_owned(),
        motor.endpoint(),
        "--no-guard".to_owned(),
        "--no-discovery".to_owned(),
    ];
    args.extend(extra.iter().map(|bandera| (*bandera).to_owned()));

    let mut child = Command::new(env!("CARGO_BIN_EXE_hecate-node"))
        .args(&args)
        .stdout(Stdio::piped())
        .stderr(Stdio::null())
        .spawn()
        .expect("arrancar hecate-node");

    let stdout = child.stdout.take().expect("stdout del nodo");
    let mut lector = BufReader::new(stdout);
    let mut linea = String::new();
    loop {
        linea.clear();
        let leidos = lector.read_line(&mut linea).expect("leer arranque");
        assert_ne!(leidos, 0, "el nodo terminó sin anunciar su arranque");
        if linea.trim_start().starts_with('{') {
            break;
        }
    }
    let anuncio: serde_json::Value =
        serde_json::from_str(linea.trim()).expect("el arranque debe ser JSON");
    let ingress_port = anuncio["ingress_port"]
        .as_u64()
        .expect("el arranque debe anunciar ingress_port") as u16;

    let nodo = Nodo {
        child,
        ingress_port,
    };
    esperar_ingress(nodo.ingress_port);
    nodo
}

/// Espera a que el ingress acepte conexiones.
fn esperar_ingress(port: u16) {
    let limite = Instant::now() + Duration::from_secs(10);
    while Instant::now() < limite {
        if TcpStream::connect(("127.0.0.1", port)).is_ok() {
            return;
        }
        std::thread::sleep(Duration::from_millis(25));
    }
    panic!("el ingress del puerto {port} no abrió a tiempo");
}

/// `GET /health` y devuelve el cuerpo ya parseado.
fn health(port: u16) -> serde_json::Value {
    let mut stream = TcpStream::connect(("127.0.0.1", port)).expect("conectar al ingress");
    stream
        .set_read_timeout(Some(Duration::from_secs(10)))
        .expect("timeout");
    stream
        .write_all(b"GET /health HTTP/1.1\r\nHost: localhost\r\nContent-Length: 0\r\n\r\n")
        .expect("escribir");
    let mut crudo = String::new();
    stream.read_to_string(&mut crudo).expect("leer");
    let (_, cuerpo) = crudo.split_once("\r\n\r\n").expect("cabeceras y cuerpo");
    serde_json::from_str(cuerpo).expect("el cuerpo de /health debe ser JSON")
}

/// `POST /v1/completions` con un enunciado, y devuelve el estado.
fn pide(port: u16, enunciado: &str) -> (u16, String) {
    let cuerpo = serde_json::json!({ "prompt": enunciado, "max_tokens": 32 }).to_string();
    let mut stream = TcpStream::connect(("127.0.0.1", port)).expect("conectar al ingress");
    stream
        .set_read_timeout(Some(Duration::from_secs(30)))
        .expect("timeout");
    let peticion = format!(
        "POST /v1/completions HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\n\
         Content-Type: application/json\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{cuerpo}",
        cuerpo.len()
    );
    stream
        .write_all(peticion.as_bytes())
        .expect("escribir la peticion");
    stream.flush().expect("vaciar");
    let mut crudo = String::new();
    stream
        .read_to_string(&mut crudo)
        .expect("leer la respuesta");
    let (cabeceras, cuerpo_respuesta) = crudo
        .split_once("\r\n\r\n")
        .expect("la respuesta debe tener cabeceras y cuerpo");
    let estado = cabeceras
        .lines()
        .next()
        .and_then(|linea| linea.split_whitespace().nth(1))
        .and_then(|codigo| codigo.parse().ok())
        .expect("la respuesta debe traer un codigo de estado");
    (estado, cuerpo_respuesta.to_owned())
}

/// Pide una tarea y **espera a que el nodo conteste 200**, con un límite de tiempo.
///
/// # Por qué devuelve el cuerpo y por qué hay un reintento
///
/// La primera versión devolvía sólo el código. Cuando la puerta del worktree falló con `502` en vez
/// de `200`, el mensaje decía `left: 502, right: 200` y **no había forma de saber qué había
/// pasado**: el ingress responde `502` desde cinco sitios distintos (motor local, reenvío, lectura
/// replicada, agregación Skill-MoE y selección de experto) y el cuerpo es el único que los
/// distingue. Un test que falla sin decir por qué obliga a reproducir a mano lo que él ya sabía.
///
/// Y el reintento: medido, el test pasaba **seis veces seguidas** en aislado y falló una dentro de
/// la puerta con la máquina cargada por el resto de la suite. Un nodo recién arrancado contra un
/// motor que es a su vez un proceso con su hilo de aceptación puede contestar `5xx` en la primera
/// petición, y en carga eso deja de ser improbable.
///
/// El reintento está **acotado** y **no perdona nada al final**: si tras el plazo el nodo sigue sin
/// dar `200`, el test falla con el último cuerpo, que es lo que dice cuál de los cinco `502` fue. Y
/// cuando hace falta más de un intento, **se imprime**: un test que necesitó tres lo dice en vez de
/// pasar en silencio, que es la diferencia entre tolerar un arranque en frío y esconder un fallo
/// intermitente (R9).
fn pide_hasta_200(port: u16, enunciado: &str) -> String {
    let limite = Instant::now() + Duration::from_secs(20);
    let mut intento = 0_usize;
    // El bucle es `loop` con salida explicita y no `while`: `clippy::pedantic` con `-D warnings`
    // prefiere `loop` cuando la condicion se calcula dentro, y aqui el limite depende del reloj.
    loop {
        intento += 1;
        let (estado, cuerpo) = pide(port, enunciado);
        if estado == 200 {
            if intento > 1 {
                println!("aviso: el nodo necesito {intento} intentos para contestar 200");
            }
            return cuerpo;
        }
        // Reintentar solo tiene sentido con 5xx: un 4xx es una peticion mal formada y repetirla
        // daria el mismo 4xx veinte segundos despues.
        assert!(
            estado >= 500 && Instant::now() <= limite,
            "el nodo no atendio la peticion: estado {estado} tras {intento} intento(s); \
             cuerpo: {cuerpo}"
        );
        std::thread::sleep(Duration::from_millis(100));
    }
}

/// Espera a que el motor falso reciba al menos una petición a esa ruta.
///
/// El ingress responde después de que el motor conteste, así que en teoría la petición ya está
/// apuntada; se espera igualmente porque el apunte lo hace otro hilo y un test que dependa del orden
/// entre hilos es un test que falla una vez de cada cincuenta.
fn esperar_peticion(motor: &MotorFalso, ruta: &str) -> Vec<Peticion> {
    let limite = Instant::now() + Duration::from_secs(10);
    loop {
        let encontradas = motor.a_la_ruta(ruta);
        if !encontradas.is_empty() {
            return encontradas;
        }
        if Instant::now() > limite {
            let todas: Vec<String> = motor
                .recibidas()
                .into_iter()
                .map(|peticion| peticion.ruta)
                .collect();
            panic!("el motor no recibio ninguna peticion a {ruta}; recibio: {todas:?}");
        }
        std::thread::sleep(Duration::from_millis(25));
    }
}

#[test]
fn el_binario_manda_la_instruccion_del_contrato_por_la_plantilla_de_chat() {
    // R151 y R8, el caso que importa: sin pasar ninguna bandera, el binario **pregunta**.
    //
    // Se afirman cuatro cosas que juntas no dejan escapatoria:
    //   1. la petición llega a `/v1/chat/completions` y no a `/completion`;
    //   2. el mensaje de sistema es exactamente el del contrato;
    //   3. el enunciado del cliente va como mensaje de usuario, sin mezclarse con la instrucción;
    //   4. `/health` publica lo mismo que se manda, con su huella.
    let motor = MotorFalso::arrancar();
    let nodo = arrancar_nodo(&motor, &[]);

    pide_hasta_200(nodo.ingress_port, "¿A qué hora abre la biblioteca?");

    let de_chat = esperar_peticion(&motor, "/v1/chat/completions");
    assert!(
        motor.a_la_ruta("/completion").is_empty(),
        "el camino nuevo no debe tocar /completion: ahi se continua texto, no se responde"
    );

    let cuerpo = &de_chat[0].cuerpo;
    let mensajes = cuerpo["messages"]
        .as_array()
        .expect("la plantilla de chat lleva `messages`");
    assert_eq!(mensajes.len(), 2, "dos turnos: sistema y usuario");
    assert_eq!(mensajes[0]["role"], "system");
    assert_eq!(mensajes[1]["role"], "user");
    assert_eq!(
        mensajes[0]["content"], "Responde de forma breve y directa.",
        "el mensaje de sistema tiene que ser el del contrato, palabra por palabra"
    );
    assert_eq!(
        mensajes[1]["content"], "¿A qué hora abre la biblioteca?",
        "el enunciado del cliente va aparte: no se prepende a la instruccion"
    );

    // `/health` publica lo mismo que viaja. Si publicara la constante y mandara otra cosa, el
    // campo existiria y no diria nada.
    let salud = health(nodo.ingress_port);
    assert_eq!(salud["generation"]["mode"], "chat_template");
    assert_eq!(salud["generation"]["system"], mensajes[0]["content"]);
    assert_eq!(
        salud["generation"]["sha256"],
        "ee21afed72064547c4176a394e250bdda94c4da2655eac173a3b031fab9670e2",
        "la huella publicada es la del texto que se manda"
    );
    assert_eq!(salud["generation"]["es_la_del_contrato"], true);
}

#[test]
fn sin_instruccion_el_binario_vuelve_al_camino_antiguo_y_lo_publica() {
    // La otra rama del A/B de R3, con el mismo binario.
    //
    // Esta prueba existe por dos motivos. El primero es que sin ella nadie sabría si
    // `--sin-instruccion` hace algo o si es una bandera que se lee y no gobierna. El segundo es que
    // **reproduce el camino anterior a la ronda 92**, que es lo que hace comparables las mediciones
    // antiguas con las nuevas: si el camino antiguo no se pudiera recuperar, la comparación sería
    // entre dos binarios distintos y no entre dos configuraciones.
    let motor = MotorFalso::arrancar();
    let nodo = arrancar_nodo(&motor, &["--sin-instruccion"]);

    pide_hasta_200(nodo.ingress_port, "¿A qué hora abre la biblioteca?");

    let de_completion = esperar_peticion(&motor, "/completion");
    assert!(
        motor.a_la_ruta("/v1/chat/completions").is_empty(),
        "sin instruccion no se pide plantilla de chat"
    );

    let cuerpo = &de_completion[0].cuerpo;
    assert!(
        cuerpo.get("messages").is_none(),
        "el camino antiguo manda `prompt`, no `messages`"
    );
    assert_eq!(
        cuerpo["prompt"], "¿A qué hora abre la biblioteca?",
        "el enunciado va tal cual, sin instruccion delante"
    );

    let salud = health(nodo.ingress_port);
    assert_eq!(
        salud["generation"]["mode"], "continuation",
        "un nodo sin instruccion tiene que decirlo: las dos rutas devuelven 200"
    );
    assert!(salud["generation"]["system"].is_null());
    assert!(salud["generation"]["sha256"].is_null());
}

#[test]
fn un_texto_de_sistema_puesto_por_el_operador_viaja_y_se_distingue_del_contrato() {
    // Tercera prueba que arranca el binario (R151 pide tres).
    //
    // Lo que demuestra: la bandera `--instruccion-sistema` **gobierna**, no sólo se acepta. Y que
    // `/health` no dice «es la del contrato» cuando no lo es: dos ejecuciones con textos distintos
    // tienen que poder distinguirse desde fuera, o la huella publicada no sirve para comparar nada.
    let motor = MotorFalso::arrancar();
    let texto = "Contesta solo con el numero, sin unidades.";
    let nodo = arrancar_nodo(&motor, &["--instruccion-sistema", texto]);

    pide_hasta_200(nodo.ingress_port, "¿Cuantos lados tiene un triangulo?");

    let de_chat = esperar_peticion(&motor, "/v1/chat/completions");
    let mensajes = de_chat[0].cuerpo["messages"]
        .as_array()
        .expect("plantilla de chat");
    assert_eq!(
        mensajes[0]["content"], texto,
        "el texto del operador viaja literal, no el del contrato"
    );

    let salud = health(nodo.ingress_port);
    assert_eq!(salud["generation"]["system"], texto);
    assert_eq!(
        salud["generation"]["es_la_del_contrato"], false,
        "un texto ajeno no puede declararse como el del contrato: son sistemas distintos"
    );
    assert_ne!(
        salud["generation"]["sha256"],
        "ee21afed72064547c4176a394e250bdda94c4da2655eac173a3b031fab9670e2"
    );
}

#[test]
fn las_dos_banderas_a_la_vez_no_arrancan_y_el_mensaje_dice_por_que() {
    // El test **negativo** que R151 exige.
    //
    // `--instruccion-sistema` y `--sin-instruccion` se contradicen. Elegir una por el operador
    // sería publicar un contrato que nadie pidió, y el silencio sería peor: el nodo arrancaría y
    // las cifras que produzca hablarían de un sistema que no es el que el operador cree.
    //
    // Se comprueba también que el mensaje **nombra** las dos banderas. Un «error de configuración»
    // genérico obliga a leer el código para saber qué se escribió mal.
    let motor = MotorFalso::arrancar();
    let salida = Command::new(env!("CARGO_BIN_EXE_hecate-node"))
        .args([
            "serve",
            "--node-id",
            "nodo-negativo",
            "--layers",
            "0-5",
            "--listen",
            "127.0.0.1:0",
            "--model",
            "ncm-test",
            "--ingress",
            "127.0.0.1:0",
            "--backend",
            "llama_cpp",
            "--backend-endpoint",
            &motor.endpoint(),
            "--no-guard",
            "--no-discovery",
            "--instruccion-sistema",
            "Responde en una linea.",
            "--sin-instruccion",
        ])
        .stdin(Stdio::null())
        .output()
        .expect("ejecutar hecate-node");

    assert!(
        !salida.status.success(),
        "las dos banderas juntas tienen que impedir el arranque"
    );
    let errores = String::from_utf8_lossy(&salida.stderr);
    assert!(
        errores.contains("--instruccion-sistema") && errores.contains("--sin-instruccion"),
        "el mensaje tiene que nombrar las dos banderas; decia: {errores}"
    );
    assert!(
        errores.contains("contradicen"),
        "el mensaje tiene que decir que se contradicen; decia: {errores}"
    );

    // Y no llegó a hablar con el motor: no hay ninguna petición apuntada.
    assert!(
        motor.recibidas().is_empty(),
        "un nodo que no arranca no debe haber pedido nada al motor"
    );
}
