//! The HTTP of the door: reading one request off a stream and writing one reply on it.
//!
//! Moved out of `ingress.rs` as it was; nothing in it changed. The door speaks the part of
//! HTTP/1.1 it needs and no more: a request with its headers and a body of a declared length,
//! a reply with a length, and a connection that is kept when the caller asked for it.

use super::{
    AsyncRead, AsyncReadExt, AsyncWrite, AsyncWriteExt, BTreeMap, IngressError, MAX_BODY_BYTES,
    MAX_HEADER_BYTES, kept_open,
};

/// Escribe una respuesta JSON y cierra la conexión.
pub(super) async fn write_json<S>(
    stream: &mut S,
    status: u16,
    reason: &str,
    body: &str,
) -> Result<(), IngressError>
where
    S: AsyncWrite + Unpin,
{
    write_body(
        stream,
        status,
        reason,
        "application/json; charset=utf-8",
        body,
    )
    .await
}

/// Escribe una respuesta con el tipo de contenido que se le diga y cierra la conexión.
///
/// Existe porque `GET /v1/tap/export` puede contestar NDJSON, que **no es un valor JSON**: son
/// varias líneas, cada una un objeto. Serializarlo dentro de un `Value` lo convertiría en una
/// cadena con `\n` escapados, que es peor que no ofrecer el formato.
pub(super) async fn write_body<S>(
    stream: &mut S,
    status: u16,
    reason: &str,
    content_type: &str,
    body: &str,
) -> Result<(), IngressError>
where
    S: AsyncWrite + Unpin,
{
    let connection = if kept_open() { "keep-alive" } else { "close" };
    let response = format!(
        "HTTP/1.1 {status} {reason}\r\n\
         Content-Type: {content_type}\r\n\
         Content-Length: {}\r\n\
         Connection: {connection}\r\n\
         \r\n{body}",
        body.len()
    );
    stream.write_all(response.as_bytes()).await?;
    stream.flush().await?;
    Ok(())
}

/// Separa la ruta de la cadena de consulta. `("/v1/tap/export?limit=5", ...)` → `("/v1/tap/export", "limit=5")`.
///
/// `read_request` guarda la línea de petición tal cual, así que la consulta llega pegada a la ruta.
/// Comparar `request.path` con una constante sin separarla haría que `?limit=5` respondiera `404`,
/// que es el tipo de fallo que se descubre en producción y no en la prueba.
pub(super) fn ruta_y_query(path: &str) -> (&str, &str) {
    path.split_once('?').unwrap_or((path, ""))
}

/// Valor de un parámetro de la cadena de consulta, sin distinguir mayúsculas en el nombre.
///
/// No se decodifica el `%XX`: los valores que se aceptan aquí son números y dos palabras fijas, y
/// añadir un decodificador de URL por eso sería código sin usar y sin probar.
pub(super) fn parametro<'a>(query: &'a str, nombre: &str) -> Option<&'a str> {
    query.split('&').find_map(|par| {
        let (clave, valor) = par.split_once('=')?;
        clave.eq_ignore_ascii_case(nombre).then_some(valor)
    })
}

/// Lee una petición completa: cabeceras y cuerpo por `Content-Length`.
pub(super) async fn read_request<S>(stream: &mut S) -> Result<HttpRequest, IngressError>
where
    S: AsyncRead + Unpin,
{
    let mut buffer: Vec<u8> = Vec::with_capacity(1024);
    let mut chunk = [0u8; 1024];
    let header_end = loop {
        if let Some(index) = find_header_end(&buffer) {
            break index;
        }
        if buffer.len() > MAX_HEADER_BYTES {
            return Err(IngressError::TooLarge(format!(
                "the headers are larger than {MAX_HEADER_BYTES} bytes"
            )));
        }
        let read = stream.read(&mut chunk).await?;
        if read == 0 {
            return Err(IngressError::BadRequest(
                "the connection was closed before the headers were complete".to_owned(),
            ));
        }
        buffer.extend_from_slice(&chunk[..read]);
    };

    let head = String::from_utf8_lossy(&buffer[..header_end]).into_owned();
    let mut lines = head.split("\r\n");
    let request_line = lines
        .next()
        .ok_or_else(|| IngressError::BadRequest("the request line is missing".to_owned()))?;
    let mut parts = request_line.split(' ');
    let method = parts
        .next()
        .filter(|value| !value.is_empty())
        .ok_or_else(|| IngressError::BadRequest("the method is missing".to_owned()))?
        .to_owned();
    let path = parts
        .next()
        .filter(|value| !value.is_empty())
        .ok_or_else(|| IngressError::BadRequest("the path is missing".to_owned()))?
        .to_owned();

    let mut content_length: Option<usize> = None;
    let mut headers: BTreeMap<String, String> = BTreeMap::new();
    for line in lines {
        let Some((name, value)) = line.split_once(':') else {
            continue;
        };
        let name = name.trim();
        let value = value.trim();
        if name.eq_ignore_ascii_case("transfer-encoding") {
            return Err(IngressError::BadRequest(
                "Transfer-Encoding is not supported: use Content-Length".to_owned(),
            ));
        }
        if name.eq_ignore_ascii_case("content-length") {
            content_length = Some(value.parse().map_err(|_| {
                IngressError::BadRequest(format!("Content-Length is not a number: {value}"))
            })?);
        }
        headers.insert(name.to_lowercase(), value.to_owned());
    }
    // `Content-Length` sólo se exige cuando la petición **puede** traer cuerpo.
    //
    // Antes se exigía siempre, y eso hacía que un `GET /health` sin `Content-Length` —que es HTTP
    // perfectamente válido: un GET no tiene cuerpo— se rechazara con un `400` y, peor, que la
    // conexión se cerrara **sin responder nada**, porque el error de lectura aborta antes de
    // escribir. Lo destapó la verificación de pares de la `v2.3.0`: el cliente HTTP del crate
    // manda `GET` sin `Content-Length` (RFC 9110: es correcto omitirlo cuando no hay cuerpo) y
    // recibía una conexión cerrada en vez de un estado, así que un par **vivo** parecía muerto.
    //
    // Efecto colateral que esto arregla: el propio `GET /health` del nodo era inalcanzable con un
    // cliente HTTP estándar. El test que lo comprobaba mandaba `Content-Length: 0` a mano y por
    // eso no lo detectó.
    let content_length = match content_length {
        Some(length) => length,
        // Sin longitud en un método con cuerpo declarado no se puede adivinar el tamaño.
        None if method.eq_ignore_ascii_case("POST")
            || method.eq_ignore_ascii_case("PUT")
            || method.eq_ignore_ascii_case("PATCH") =>
        {
            return Err(IngressError::BadRequest(format!(
                "a {method} request needs Content-Length"
            )));
        }
        // `GET`, `HEAD`, `DELETE`, `OPTIONS`: sin longitud no hay cuerpo, y eso es válido.
        None => 0,
    };
    if content_length > MAX_BODY_BYTES {
        return Err(IngressError::TooLarge(format!(
            "the body is larger than {MAX_BODY_BYTES} bytes"
        )));
    }

    // The body is read into room made for it, in pieces the size of what a socket hands
    // over: a question with a picture is megabytes, and it was read a kilobyte at a time
    // into a buffer that grew as it went.
    let mut body = Vec::with_capacity(content_length.max(buffer.len() - (header_end + 4)));
    body.extend_from_slice(&buffer[header_end + 4..]);
    if body.len() < content_length {
        let mut piece = vec![0u8; (content_length - body.len()).min(64 * 1024)];
        while body.len() < content_length {
            let read = stream.read(&mut piece).await?;
            if read == 0 {
                break;
            }
            body.extend_from_slice(&piece[..read]);
        }
    }
    body.truncate(content_length);
    Ok(HttpRequest {
        method,
        path,
        headers,
        body,
    })
}

/// Posición del primer `\r\n\r\n`, si lo hay.
pub(super) fn find_header_end(buffer: &[u8]) -> Option<usize> {
    buffer.windows(4).position(|window| window == b"\r\n\r\n")
}

/// Petición HTTP ya leída.
pub(super) struct HttpRequest {
    pub(super) method: String,
    pub(super) path: String,
    /// Cabeceras con el nombre en minúsculas.
    ///
    /// Se normalizan al leer porque HTTP/1.1 declara los nombres insensibles a mayúsculas y un
    /// cliente puede mandar `Authorization`, `authorization` o `AUTHORIZATION`. Comparar el nombre
    /// tal cual llegó haría que la autenticación funcionara o no según el cliente.
    pub(super) headers: BTreeMap<String, String>,
    pub(super) body: Vec<u8>,
}

impl HttpRequest {
    /// Valor de una cabecera, sin distinguir mayúsculas en el nombre.
    pub(super) fn header(&self, name: &str) -> Option<&str> {
        self.headers.get(&name.to_lowercase()).map(String::as_str)
    }
}
