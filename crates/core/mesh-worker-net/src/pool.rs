//! Pool de conexiones TCP hacia los nodos vecinos.
//!
//! Sin pool, cada salto del pipeline paga un *handshake* TCP completo (SYN, SYN-ACK,
//! ACK): en loopback ~0.1 ms, en una LAN 1 GbE entre 0.3 y 0.6 ms. Con cuatro nodos son
//! tres handshakes por petición; sobre un pipeline de 6 ms eso es un 10-20 % del tiempo
//! total. El pool reutiliza conexiones ya establecidas y activa `TCP_NODELAY` para que
//! Nagle no retenga la trama esperando a más datos.
//!
//! Cada conexión sirve **una** petición a la vez y vuelve al pool solo después de leer
//! la respuesta completa, de modo que no puede haber respuestas cruzadas.

use std::collections::HashMap;
use std::net::SocketAddr;
use std::sync::Arc;

use tokio::net::TcpStream;
use tokio::sync::Mutex;

use crate::{
    error::WorkerError,
    frame::{Frame, io_error},
};

/// Conexiones ociosas que se conservan por vecino.
pub const IDLE_PER_PEER: usize = 32;

/// Pool de conexiones por dirección de vecino.
#[derive(Debug, Default, Clone)]
pub struct PeerPool {
    inner: Arc<Mutex<HashMap<SocketAddr, Vec<TcpStream>>>>,
}

impl PeerPool {
    /// Crea un pool vacío.
    #[must_use]
    pub fn new() -> Self {
        Self::default()
    }

    /// Envía una trama a `peer` y devuelve la respuesta.
    ///
    /// Reutiliza una conexión del pool si existe. Si esa conexión está muerta (el
    /// vecino reinició el proceso), se descarta y se reintenta una vez con una conexión
    /// nueva. El reenvío es idempotente: el mismo payload produce la misma salida, así
    /// que un reintento tras perder la respuesta no corrompe el resultado.
    ///
    /// # Errors
    /// Devuelve [`WorkerError::Peer`] si el vecino no responde o responde con error.
    pub async fn send(&self, peer: SocketAddr, request: &Frame) -> Result<Frame, WorkerError> {
        if let Some(mut stream) = self.checkout(peer).await
            && let Ok(response) = Self::exchange(&mut stream, request).await
        {
            self.checkin(peer, stream).await;
            return Ok(response);
        }
        // Sin conexión en el pool (o conexión muerta): se abre una nueva.
        let mut stream = connect(peer).await?;
        let response = Self::exchange(&mut stream, request).await?;
        self.checkin(peer, stream).await;
        Ok(response)
    }

    async fn exchange(stream: &mut TcpStream, request: &Frame) -> Result<Frame, WorkerError> {
        request.write_to(stream).await?;
        Frame::read_from(stream).await
    }

    async fn checkout(&self, peer: SocketAddr) -> Option<TcpStream> {
        let mut guard = self.inner.lock().await;
        guard.get_mut(&peer)?.pop()
    }

    async fn checkin(&self, peer: SocketAddr, stream: TcpStream) {
        let mut guard = self.inner.lock().await;
        let pool = guard.entry(peer).or_default();
        if pool.len() < IDLE_PER_PEER {
            pool.push(stream);
        }
    }

    /// Conexiones ociosas actuales hacia `peer` (telemetría y tests).
    pub async fn idle(&self, peer: SocketAddr) -> usize {
        let guard = self.inner.lock().await;
        guard.get(&peer).map_or(0, Vec::len)
    }

    /// Número de vecinos con conexiones ociosas.
    pub async fn peers(&self) -> usize {
        let guard = self.inner.lock().await;
        guard.values().filter(|pool| !pool.is_empty()).count()
    }

    /// Vacía el pool (al reconfigurar la topología).
    pub async fn clear(&self) {
        self.inner.lock().await.clear();
    }
}

/// Abre una conexión nueva con `TCP_NODELAY` activado.
///
/// # Errors
/// Devuelve [`WorkerError::Peer`] si el vecino no acepta la conexión.
pub async fn connect(peer: SocketAddr) -> Result<TcpStream, WorkerError> {
    let stream = TcpStream::connect(peer)
        .await
        .map_err(|source| WorkerError::Peer {
            peer: peer.to_string(),
            detail: format!("no se pudo conectar: {source}"),
        })?;
    stream
        .set_nodelay(true)
        .map_err(|source| io_error("TCP_NODELAY", source))?;
    Ok(stream)
}

#[cfg(test)]
mod tests {
    #![allow(
        clippy::len_zero,
        clippy::unwrap_used,
        clippy::expect_used,
        clippy::panic
    )]

    use super::*;
    use crate::frame::{HopHeader, Op};

    #[tokio::test]
    async fn idle_starts_empty() {
        let pool = PeerPool::new();
        let peer: SocketAddr = "127.0.0.1:1".parse().expect("addr");
        assert_eq!(pool.idle(peer).await, 0);
        assert_eq!(pool.peers().await, 0);
        pool.clear().await;
    }

    #[tokio::test]
    async fn send_to_closed_port_fails_with_peer_error() {
        let pool = PeerPool::new();
        let port = crate::testing::free_port();
        let peer: SocketAddr = format!("127.0.0.1:{port}").parse().expect("addr");
        let frame = Frame::new(HopHeader::query(Op::Health), Vec::new());
        let error = pool.send(peer, &frame).await.expect_err("sin servidor");
        assert!(matches!(error, WorkerError::Peer { .. }), "{error}");
    }
}
