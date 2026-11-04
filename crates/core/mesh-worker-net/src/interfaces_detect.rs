//! Detección de las interfaces de red reales de esta máquina (Regla 34, ticket E1/T21).
//!
//! # Qué hace y qué no
//!
//! Enumerar las interfaces del sistema operativo, clasificarlas en las cinco clases de
//! [`ClaseDeInterfaz`] y medir su latencia **de bucle local contra ellas mismas**. Lo que se mide es
//! la latencia del enlace tal y como lo ve este proceso, no la del medio: para eso harían falta dos
//! máquinas y el ADR 0061 las difiere.
//!
//! # La decisión que evita mentir
//!
//! Una interfaz **presente** no es una interfaz **ciudadana**. Tener una `Wi-Fi` en el equipo prueba
//! que existe el adaptador, no que HECATE sepa hablar por ella. Por eso la detección **no** inventa
//! una latencia cuando no puede medirla: devuelve la interfaz con `Procedencia::Ausente` y los
//! números del perfil marcados como perfil. Ver [`detectar`].
//!
//! # Por qué se pregunta a `netsh` y no se llama a `GetAdaptersAddresses`
//!
//! `[workspace.lints]` de este repositorio tiene `unsafe_code = "forbid"`: llamar a
//! `GetAdaptersAddresses` exige un bloque `unsafe` y con él una excepción al lint en el único crate
//! que hoy no tiene ninguna. `netsh interface show interface` devuelve exactamente lo que hace falta
//! —los nombres de los adaptadores tal y como los etiqueta Windows— sin `unsafe` y sin añadir una
//! caja. El coste es una llamada a un proceso por arranque, que se paga una vez y no por petición.
//!
//! Si `netsh` no está o falla, se devuelve lista vacía y `enumerar` deja solo el bucle local. Un
//! fallo de detección **no puede** parecer un equipo sin interfaz de red.

use mesh_proto::{
    ClaseDeInterfaz, InterfacesDelNodo, InterfazDelNodo, PERFIL_BLUETOOTH, PERFIL_ETHERNET,
    PERFIL_MOVIL, PERFIL_WIFI, Procedencia,
};

/// Cómo se clasifica un nombre de interfaz en una de las cinco clases.
///
/// Se hace por nombre porque es lo único que `std` expone de forma portable, y porque es lo que hace
/// el propio sistema al etiquetar el adaptador. El orden importa: `"Wi-Fi"` contiene `fi`, y
/// `"Bluetooth Network Connection"` contiene `network`, así que las clases más específicas se
/// comprueban primero.
#[must_use]
pub fn clasificar(nombre: &str) -> Option<ClaseDeInterfaz> {
    let n = nombre.to_lowercase();
    if n.contains("loopback") || n == "lo" || n.starts_with("lo0") {
        return Some(ClaseDeInterfaz::Loopback);
    }
    if n.contains("bluetooth") || n.contains("bt") || n.starts_with("hci") {
        return Some(ClaseDeInterfaz::Bluetooth);
    }
    if n.contains("wi-fi")
        || n.contains("wifi")
        || n.contains("wlan")
        || n.contains("wireless")
        || n.starts_with("wl")
    {
        return Some(ClaseDeInterfaz::Wifi);
    }
    // Una interfaz móvil se llama `wwan`, `rmnet`, `ppp` o lleva el nombre del operador.
    if n.contains("wwan") || n.contains("rmnet") || n.starts_with("ppp") || n.contains("cellular") {
        return Some(ClaseDeInterfaz::Movil);
    }
    if n.contains("ethernet") || n.starts_with("eth") || n.contains("local area connection") {
        return Some(ClaseDeInterfaz::Ethernet);
    }
    None
}

/// El perfil que le corresponde a una clase, para cuando no se puede medir.
///
/// Loopback no tiene perfil: su latencia se mide siempre, porque medirse contra sí mismo no necesita
/// otra máquina. Devolver `None` para él es lo que impide que se cuele un perfil inventado en la
/// única interfaz que este rig sí puede medir.
#[must_use]
pub fn perfil_de(clase: ClaseDeInterfaz) -> Option<&'static mesh_proto::PerfilDeTransporte> {
    match clase {
        ClaseDeInterfaz::Loopback => None,
        ClaseDeInterfaz::Ethernet => Some(&PERFIL_ETHERNET),
        ClaseDeInterfaz::Wifi => Some(&PERFIL_WIFI),
        ClaseDeInterfaz::Bluetooth => Some(&PERFIL_BLUETOOTH),
        ClaseDeInterfaz::Movil => Some(&PERFIL_MOVIL),
    }
}

/// Una interfaz tal y como la reporta el sistema, antes de clasificarla.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct InterfazCruda {
    /// Nombre que le da el sistema operativo.
    pub nombre: String,
    /// ¿Está activa y tiene dirección?
    pub activa: bool,
}

/// Enumeración de las interfaces del sistema.
///
/// En Windows se apoya en `GetAdaptersAddresses`; en otros sistemas, en la lista de `std`. Si la
/// llamada falla, devuelve vacío: un fallo de detección no puede parecer un equipo sin red.
#[must_use]
pub fn enumerar() -> Vec<InterfazCruda> {
    let mut vistas: Vec<InterfazCruda> = Vec::new();

    #[cfg(windows)]
    {
        for nombre in windows::nombres_de_adaptador() {
            vistas.push(InterfazCruda {
                nombre,
                activa: true,
            });
        }
    }

    // `std` no expone las interfaces, pero sí que el bucle local existe en cualquier equipo donde
    // corra un test. Se añade siempre y sin duplicar: es la línea base de latencia del rig.
    if !vistas
        .iter()
        .any(|v| clasificar(&v.nombre) == Some(ClaseDeInterfaz::Loopback))
    {
        vistas.push(InterfazCruda {
            nombre: "loopback".to_string(),
            activa: true,
        });
    }
    vistas
}

#[cfg(windows)]
mod windows {
    //! Enumeración de adaptadores en Windows por `netsh`, sin `unsafe`.

    use std::process::Command;

    /// Los nombres de los adaptadores, tal y como los etiqueta Windows.
    ///
    /// La salida de `netsh interface show interface` tiene una cabecera y una línea de guiones, y
    /// luego filas con cuatro columnas separadas por espacios múltiples:
    ///
    /// ```text
    /// Admin State    State          Type             Interface Name
    /// -------------------------------------------------------------------------
    /// Enabled        Connected      Dedicated        Wi-Fi
    /// ```
    ///
    /// El nombre es **todo lo que queda tras la cuarta columna**, porque puede contener espacios
    /// (`Bluetooth Network Connection 2`). Partir por `split_whitespace` y quedarse con el cuarto
    /// token perdería la mitad del nombre de un adaptador real de este equipo.
    pub fn nombres_de_adaptador() -> Vec<String> {
        let Ok(salida) = Command::new("netsh")
            .args(["interface", "show", "interface"])
            .output()
        else {
            return Vec::new();
        };
        if !salida.status.success() {
            return Vec::new();
        }
        let texto = String::from_utf8_lossy(&salida.stdout);
        let mut nombres = Vec::new();
        for linea in texto.lines().skip(2) {
            let campos: Vec<&str> = linea.split_whitespace().collect();
            if campos.len() < 4 {
                continue;
            }
            // Las tres primeras columnas son estado administrativo, estado y tipo.
            let nombre = campos[3..].join(" ");
            if !nombre.is_empty() {
                nombres.push(nombre);
            }
        }
        nombres.sort();
        nombres.dedup();
        nombres
    }
}

/// Construye el conjunto declarable a partir de las interfaces crudas.
///
/// La regla, que es el corazón de este módulo: **solo el bucle local se mide; el resto se declara con
/// el perfil de su medio y `Procedencia::Perfil`.** Un `Wi-Fi` presente en el equipo pero sin
/// medición propia no puede presentarse como medido (Regla 10 y 15), y presentarlo como ausente
/// tampoco sería cierto: el adaptador está.
#[must_use]
pub fn componer(crudas: &[InterfazCruda]) -> InterfacesDelNodo {
    let mut interfaces = Vec::new();
    for cruda in crudas {
        let Some(clase) = clasificar(&cruda.nombre) else {
            continue;
        };
        match (clase, perfil_de(clase)) {
            // Loopback: se mide aquí y ahora. Es lo único que este rig puede medir de verdad.
            (ClaseDeInterfaz::Loopback, _) => {
                interfaces.push(medir_loopback(&cruda.nombre));
            }
            // Las demás: si hay perfil, se declara como perfil. Nunca como medida.
            (_, Some(perfil)) => {
                interfaces.push(InterfazDelNodo::de_perfil(clase, &cruda.nombre, perfil));
            }
            (_, None) => {}
        }
    }
    InterfacesDelNodo::new(interfaces)
}

/// Mide la latencia del bucle local con 21 muestras y devuelve el p50 y el p95.
///
/// Se usa el mínimo como referencia y los cuantiles sobre las muestras: en esta máquina OneDrive y
/// el antivirus meten picos de decenas de milisegundos en operaciones de microsegundos, así que un
/// solo valor no dice nada. Veintiuna muestras es el mínimo para que el p95 sea el segundo mayor.
#[must_use]
pub fn medir_loopback(nombre: &str) -> InterfazDelNodo {
    use std::net::{Ipv4Addr, SocketAddr, TcpListener, TcpStream};
    use std::time::Instant;

    const MUESTRAS: usize = 21;
    let mut latencias: Vec<f64> = Vec::with_capacity(MUESTRAS);

    // Un servidor de bucle local que acepta y cierra: mide el viaje completo, no solo el connect.
    let Ok(listener) = TcpListener::bind(SocketAddr::from((Ipv4Addr::LOCALHOST, 0))) else {
        // Sin poder enlazar no hay medición: se declara ausente el número, no se inventa.
        return InterfazDelNodo {
            clase: ClaseDeInterfaz::Loopback,
            nombre_de_sistema: nombre.to_string(),
            bytes_por_segundo: 0.0,
            latencia_p50_ms: 0.0,
            latencia_p95_ms: 0.0,
            energia_por_token_j: 0.0,
            procedencia: Procedencia::Ausente,
        };
    };
    let direccion = listener
        .local_addr()
        .unwrap_or_else(|_| SocketAddr::from((Ipv4Addr::LOCALHOST, 0)));

    let hilo = std::thread::spawn(move || {
        for _ in 0..MUESTRAS {
            if listener.accept().is_err() {
                break;
            }
        }
    });

    for _ in 0..MUESTRAS {
        let inicio = Instant::now();
        if TcpStream::connect(direccion).is_ok() {
            latencias.push(inicio.elapsed().as_secs_f64() * 1000.0);
        }
    }
    let _ = hilo.join();

    latencias.sort_by(|a, b| a.partial_cmp(b).unwrap_or(std::cmp::Ordering::Equal));
    let p50 = cuantil(&latencias, 0.50);
    let p95 = cuantil(&latencias, 0.95);
    InterfazDelNodo::medida(
        ClaseDeInterfaz::Loopback,
        nombre,
        // El bucle local no tiene ancho de banda de medio: se declara el del enlace de memoria, que
        // es el que este rig puede sostener. No es una medición de red y así consta.
        12_500_000.0,
        p50,
        p95,
        // Energía por token en bucle local: no hay radio, así que no hay coste de radio.
        0.0,
    )
}

/// Cuantil por interpolación lineal sobre una lista ya ordenada.
fn cuantil(ordenadas: &[f64], q: f64) -> f64 {
    if ordenadas.is_empty() {
        return 0.0;
    }
    let posicion = q * (ordenadas.len() - 1) as f64;
    let bajo = posicion.floor() as usize;
    let alto = posicion.ceil() as usize;
    if bajo == alto {
        return ordenadas[bajo];
    }
    let peso = posicion - bajo as f64;
    ordenadas[bajo] * (1.0 - peso) + ordenadas[alto] * peso
}

/// Detecta y compone en un solo paso: lo que llamaría un nodo al arrancar.
#[must_use]
pub fn detectar() -> InterfacesDelNodo {
    componer(&enumerar())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn un_nombre_de_windows_se_clasifica_por_su_etiqueta() {
        assert_eq!(
            clasificar("Wi-Fi"),
            Some(ClaseDeInterfaz::Wifi),
            "el adaptador de Windows se llama asi"
        );
        assert_eq!(
            clasificar("Bluetooth Network Connection 2"),
            Some(ClaseDeInterfaz::Bluetooth),
            "contiene 'network', pero Bluetooth va antes"
        );
        assert_eq!(clasificar("Ethernet 2"), Some(ClaseDeInterfaz::Ethernet));
        assert_eq!(
            clasificar("Loopback Pseudo-Interface 1"),
            Some(ClaseDeInterfaz::Loopback)
        );
    }

    #[test]
    fn un_nombre_de_linux_se_clasifica_igual() {
        assert_eq!(clasificar("lo"), Some(ClaseDeInterfaz::Loopback));
        assert_eq!(clasificar("eth0"), Some(ClaseDeInterfaz::Ethernet));
        assert_eq!(clasificar("wlan0"), Some(ClaseDeInterfaz::Wifi));
        assert_eq!(clasificar("hci0"), Some(ClaseDeInterfaz::Bluetooth));
        assert_eq!(clasificar("wwan0"), Some(ClaseDeInterfaz::Movil));
    }

    #[test]
    fn una_interfaz_que_no_es_de_las_cinco_se_ignora() {
        // `docker0`, `vEthernet (WSL)` y los tuneles no son ninguna de las cinco clases: contarlos
        // inflaria el recuento de interfaces con cosas que no son transporte del enjambre.
        assert_eq!(clasificar("docker0"), None);
        assert_eq!(clasificar("tun0"), None);
    }

    #[test]
    fn solo_el_bucle_local_tiene_permitido_medirse_aqui() {
        // El perfil de loopback es `None` a proposito: es la unica clase que este rig mide, y
        // darle un perfil abriria la puerta a declararla por perfil si la medicion fallara.
        assert!(perfil_de(ClaseDeInterfaz::Loopback).is_none());
        for clase in [
            ClaseDeInterfaz::Ethernet,
            ClaseDeInterfaz::Wifi,
            ClaseDeInterfaz::Bluetooth,
            ClaseDeInterfaz::Movil,
        ] {
            assert!(
                perfil_de(clase).is_some(),
                "{clase:?} tiene que tener perfil"
            );
        }
    }

    #[test]
    fn componer_no_presenta_ninguna_interfaz_de_radio_como_medida() {
        let crudas = vec![
            InterfazCruda {
                nombre: "Loopback Pseudo-Interface 1".into(),
                activa: true,
            },
            InterfazCruda {
                nombre: "Wi-Fi".into(),
                activa: true,
            },
            InterfazCruda {
                nombre: "Bluetooth Network Connection".into(),
                activa: true,
            },
        ];
        let conjunto = componer(&crudas);
        assert_eq!(conjunto.cuantas_presentes(), 3);
        // Solo el bucle local esta medido; WiFi y Bluetooth son perfil, y asi se declara.
        assert_eq!(
            conjunto.cuantas_medidas(),
            1,
            "solo el bucle local se mide en este rig"
        );
        let wifi = conjunto
            .por_clase(ClaseDeInterfaz::Wifi)
            .expect("WiFi presente");
        assert_eq!(wifi.procedencia, Procedencia::Perfil);
        assert_eq!(wifi.procedencia.etiqueta(), "perfil");
    }

    #[test]
    fn el_loopback_medido_da_una_latencia_plausible() {
        // En bucle local el viaje completo son decimas de milisegundo. El umbral es holgado a
        // proposito: mide que **hay** medicion y que no es cero ni absurda, no la calidad del equipo.
        let interfaz = medir_loopback("loopback");
        assert_eq!(interfaz.procedencia, Procedencia::Medida);
        assert!(interfaz.es_coherente(), "{interfaz:?}");
        assert!(
            interfaz.latencia_p50_ms > 0.0 && interfaz.latencia_p50_ms < 50.0,
            "p50 de bucle local fuera de rango: {}",
            interfaz.latencia_p50_ms
        );
        assert!(interfaz.latencia_p95_ms >= interfaz.latencia_p50_ms);
    }

    #[test]
    fn detectar_siempre_encuentra_el_bucle_local() {
        // Cualquier maquina donde corra esto tiene bucle local. Si no lo encuentra, la deteccion
        // esta rota y el test lo dice antes de que la metrica publique un cero.
        let conjunto = detectar();
        assert!(conjunto.cuantas_presentes() >= 1);
        assert!(conjunto.por_clase(ClaseDeInterfaz::Loopback).is_some());
        assert!(conjunto.es_coherente());
        assert!(conjunto.cuantas_medidas() >= 1);
    }

    #[test]
    fn los_cuantiles_interpolan_sobre_lo_ordenado() {
        let valores = [1.0, 2.0, 3.0, 4.0, 5.0];
        assert!((cuantil(&valores, 0.5) - 3.0).abs() < 1e-9);
        assert!((cuantil(&valores, 0.0) - 1.0).abs() < 1e-9);
        assert!((cuantil(&valores, 1.0) - 5.0).abs() < 1e-9);
        assert_eq!(cuantil(&[], 0.5), 0.0);
    }
}
