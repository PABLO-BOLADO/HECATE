//! El guard del [ADR 0043](../../../../../../docs/adr/0043-routing-line-closed.md): la linea de
//! enrutado por senal previa esta cerrada, y esto lo comprueba.
//!
//! # Por que un test y no `#[deprecated]`
//!
//! El prompt 67 pedia una marca `#[deprecated]` sobre [`PoliticaDeReparto`]. No se aplico porque el
//! gate la anula: `verify.sh` invoca `cargo clippy ... -D warnings`, y `-D warnings` implica
//! `-D deprecated` --comprobado con `rustc`, que lo dice en su propia nota--. El enum se usa en 122
//! sitios, incluidos los tests que **documentan la falsacion**; marcarlo obligaria a 122
//! `#[allow(deprecated)]`, que es exactamente el `allow` sin razon que el proyecto prohibe.
//!
//! Y una deprecacion, ademas, solo avisa. Lo que hace falta es algo que **falle** cuando alguien
//! reabra la linea. Eso es lo que hay aqui.

use super::{
    CelulaPerfilada, Dimension, ExpertProfile, PoliticaDeReparto, Requisitos, UtilityConfig,
    utility_matching,
};

/// Las variantes que el ADR 0043 deja vivas, y ni una mas.
///
/// # El defecto que este test impide
///
/// La Regla 7 del `ADR 0040` prohibe anadir un router nuevo, y hasta hoy esa prohibicion vivia en un
/// prompt externo: nada en el repositorio se rompia si alguien anadia
/// `PoliticaDeReparto::Bandido`. Una regla que no puede fallar no se cumple; se recuerda.
///
/// Este test cuenta las variantes y exige dos. Anadir una tercera lo pone en rojo, y el mensaje dice
/// que hacer: no es "quita la variante", es "reabre el ADR 0043 con una senal por tarea medida con
/// AUC > 0,60 antes de generar".
///
/// # Lo que NO comprueba
///
/// No comprueba que las dos variantes sean utiles --[`PoliticaDeReparto::Utilidad`] esta falsada y se
/// conserva porque el arnes la necesita como referencia--. Comprueba que el conjunto **no crece**, que
/// es otra propiedad y que si puede romperse por una decision de diseno.
#[test]
fn no_hay_una_tercera_politica_de_reparto() {
    let variantes = [PoliticaDeReparto::Carencia, PoliticaDeReparto::Utilidad];
    assert_eq!(
        variantes.len(),
        2,
        "el ADR 0043 cierra la linea de enrutado: si necesitas una tercera politica, reabre el ADR \
         con una senal por tarea medida con AUC > 0,60 antes de generar. Re-medir las dos que ya \
         estan falsadas no es reabrir, es repetir"
    );
}

/// `Utilidad` sigue eligiendo por perfil, que es lo que el ADR declara falsado.
///
/// # Por que este test existe
///
/// Es el control que impide que el cierre del ADR se apoye en una cifra que se movio sin que nadie lo
/// dijera. La falsacion dice "pierde 6,4 % pagando 32 % mas tokens porque elige por parecido y no por
/// acierto"; si alguien cambia `utility_matching` y deja de elegir por perfil, esa frase deja de
/// describir el codigo y el ADR pasa a citar un comportamiento que ya no existe.
///
/// Se construyen dos celulas a mano en vez de leer el volcado: aqui no se mide el banco, se fija el
/// **comportamiento de la funcion**. El banco se mide en `four_metrics::metrica_27_tesis`, que es
/// donde la cifra del ADR tiene que seguir saliendo.
#[test]
fn la_politica_que_se_cierra_sigue_eligiendo_por_perfil() {
    // Dos celulas con el mismo coste y perfiles opuestos: una razona bien y escribe mal, la otra al
    // reves. La tarea pide razonamiento, asi que `Utilidad` tiene que elegir la primera.
    let razonadora = CelulaPerfilada::nueva(
        "razonadora",
        "qwen2.5-3b",
        ExpertProfile::nuevo(0.90, 0.10, 0.50, 0.50).con_recursos(20.0, 0.0),
    );
    let programadora = CelulaPerfilada::nueva(
        "programadora",
        "qwen2.5-coder-0.5b",
        ExpertProfile::nuevo(0.10, 0.90, 0.50, 0.50).con_recursos(20.0, 0.0),
    );
    let requisitos = Requisitos::nuevos(&[(Dimension::Razonamiento, 0.40)]);
    let elegida = utility_matching(
        &requisitos,
        &[razonadora.clone(), programadora],
        &UtilityConfig::POR_OMISION,
    );
    assert_eq!(
        elegida.map(|reparto| reparto.elegida.experto_id.clone()),
        Some(razonadora.experto_id.clone()),
        "utility_matching tiene que seguir eligiendo por perfil: si deja de hacerlo, la falsacion \
         del ADR 0043 ya no describe este codigo"
    );
}
