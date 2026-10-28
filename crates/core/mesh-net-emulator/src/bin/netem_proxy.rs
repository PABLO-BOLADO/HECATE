//! Proxy de línea de órdenes: pone el emulador delante de un nodo sin escribir código.
//!
//! ```text
//! netem-proxy --escucha 127.0.0.1:9001 --destino 127.0.0.1:9000 --retardo-ms 5 --perdida-ppm 1000
//! ```
//!
//! Sirve para el caso que el [ADR 0009](../../../docs/adr/0009-transport-decision.md) dejó abierto
//! cuando no hay Docker: apuntar un `hecate-node` a `127.0.0.1:9001` en vez de a su puerto real y
//! medir con el enlace degradado. Recuerda lo que el crate documenta: esto mide lo que la latencia
//! le hace a la aplicación, no lo que `netem` le hace a TCP.

use std::net::SocketAddr;
use std::process::ExitCode;
use std::time::Duration;

use mesh_net_emulator::{NetemProfile, NetemProxy, Perdida};

const AYUDA: &str = "\
netem-proxy · emulador de enlace para HECATE (sin Docker)

USO:
  netem-proxy --destino <ip:puerto> [opciones]

OBLIGATORIO:
  --destino <addr>       a dónde reenvía el proxy

OPCIONES:
  --escucha <addr>       dirección de escucha (por omisión 127.0.0.1:9001)
  --retardo-ms <n>       retardo por sentido, en milisegundos (por omisión 0)
  --perdida-ppm <n>      partes por millón de tramos afectados (por omisión 0; 10000 = 1 %)
  --modo <retardo|descarte>
                         qué se hace con un tramo afectado (por omisión retardo)
                         · retardo  = la pérdida tal como la ve la aplicación sobre TCP
                         · descarte = tira bytes; modela corrupción, NO pérdida de red
  --semilla <n>          semilla del generador (por omisión 1)
  --ayuda                muestra esto
";

/// Errores de la línea de órdenes, todos con el mismo tratamiento: mensaje y código 2.
struct Args {
    escucha: SocketAddr,
    destino: SocketAddr,
    perfil: NetemProfile,
}

impl Args {
    fn parse(argumentos: &[String]) -> Result<Self, String> {
        let mut escucha = "127.0.0.1:9001".to_owned();
        let mut destino: Option<String> = None;
        let mut retardo_ms = 0_u64;
        let mut perdida_ppm = 0_u32;
        let mut modo = Perdida::Retardo;
        let mut semilla = 1_u64;

        let mut indice = 0;
        while indice < argumentos.len() {
            let clave = argumentos[indice].as_str();
            let valor = || {
                argumentos
                    .get(indice + 1)
                    .cloned()
                    .ok_or_else(|| format!("{clave} necesita un valor"))
            };
            match clave {
                "--destino" => destino = Some(valor()?),
                "--escucha" => escucha = valor()?,
                "--retardo-ms" => {
                    retardo_ms = valor()?
                        .parse()
                        .map_err(|_| "--retardo-ms necesita un número".to_owned())?;
                }
                "--perdida-ppm" => {
                    perdida_ppm = valor()?
                        .parse()
                        .map_err(|_| "--perdida-ppm necesita un número".to_owned())?;
                }
                "--modo" => {
                    modo = match valor()?.as_str() {
                        "retardo" => Perdida::Retardo,
                        "descarte" => Perdida::Descarte,
                        otro => return Err(format!("--modo desconocido: {otro}")),
                    };
                }
                "--semilla" => {
                    semilla = valor()?
                        .parse()
                        .map_err(|_| "--semilla necesita un número".to_owned())?;
                }
                "--ayuda" | "-h" => return Err(String::new()),
                otro => return Err(format!("argumento desconocido: {otro}")),
            }
            indice += 2;
        }

        let destino = destino.ok_or_else(|| "falta --destino".to_owned())?;
        let analizar = |texto: &str| {
            texto
                .parse::<SocketAddr>()
                .map_err(|error| format!("dirección no válida {texto:?}: {error}"))
        };

        Ok(Self {
            escucha: analizar(&escucha)?,
            destino: analizar(&destino)?,
            perfil: NetemProfile {
                retardo: Duration::from_millis(retardo_ms),
                perdida_ppm,
                modo,
                semilla,
            },
        })
    }
}

#[tokio::main]
async fn main() -> ExitCode {
    let argumentos: Vec<String> = std::env::args().skip(1).collect();
    let Args {
        escucha,
        destino,
        perfil,
    } = match Args::parse(&argumentos) {
        Ok(args) => args,
        Err(mensaje) => {
            if mensaje.is_empty() {
                print!("{AYUDA}");
                return ExitCode::SUCCESS;
            }
            eprintln!("error: {mensaje}\n\n{AYUDA}");
            return ExitCode::from(2);
        }
    };

    let proxy = match NetemProxy::start_en(escucha, destino, perfil).await {
        Ok(proxy) => proxy,
        Err(error) => {
            eprintln!("no se pudo escuchar en {escucha}: {error}");
            return ExitCode::FAILURE;
        }
    };

    println!(
        "netem-proxy · {escucha} -> {destino} · {} ms por sentido · {:.3} % de pérdida · modo {:?}",
        perfil.retardo.as_millis(),
        perfil.perdida_fraccion() * 100.0,
        perfil.modo
    );
    println!("Ctrl+C para terminar");

    // El proxy vive hasta que el proceso termina; el resumen se imprime al salir.
    let _ = tokio::signal::ctrl_c().await;
    let stats = proxy.stats();
    println!(
        "\n{} conexiones · {} tramos · {} afectados ({:.3} %) · {} descartados · {} bytes",
        stats.conexiones,
        stats.tramos,
        stats.afectados,
        stats.fraccion_afectada() * 100.0,
        stats.descartados,
        stats.bytes
    );
    ExitCode::SUCCESS
}
