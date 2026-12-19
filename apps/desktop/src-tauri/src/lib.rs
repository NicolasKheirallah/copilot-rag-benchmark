//! Minimal Tauri 2 shell.
//!
//! The verified browser app is served by the local Python engine. This shell
//! only opens that same authenticated local URL in a native webview. It does
//! not launch or bundle the engine, and it does not persist the launch token.

use std::io;
use tauri::{WebviewUrl, WebviewWindowBuilder};

const ENGINE_URL_ENV: &str = "COPILOT_RAG_BENCHMARK_ENGINE_URL";

fn parse_local_engine_url(raw: &str) -> Result<tauri::Url, io::Error> {
    let url: tauri::Url = raw.parse().map_err(|_| {
        io::Error::new(
            io::ErrorKind::InvalidInput,
            "COPILOT_RAG_BENCHMARK_ENGINE_URL is not a valid URL.",
        )
    })?;
    let host = url.host_str().unwrap_or_default();
    let loopback = matches!(host, "127.0.0.1" | "localhost" | "::1" | "[::1]");
    if url.scheme() != "http" || !loopback {
        return Err(io::Error::new(
            io::ErrorKind::InvalidInput,
            "The desktop shell only opens an http URL on loopback (127.0.0.1, localhost, or ::1).",
        ));
    }
    // Deliberately never log or print the URL: it normally carries the
    // per-process local API bearer token.
    Ok(url)
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .setup(|app| {
            let raw = std::env::var(ENGINE_URL_ENV).map_err(|_| {
                io::Error::new(
                    io::ErrorKind::NotFound,
                    format!(
                        "{ENGINE_URL_ENV} is required. Start the local Python engine and pass its printed Local URL."
                    ),
                )
            })?;
            let url = parse_local_engine_url(&raw)?;
            WebviewWindowBuilder::new(app, "main", WebviewUrl::External(url))
                .title("Copilot RAG Benchmark")
                .inner_size(1440.0, 1000.0)
                .min_inner_size(1024.0, 720.0)
                .build()?;
            Ok(())
        })
        .run(tauri::generate_context!())
        .expect("error while running the Copilot RAG Benchmark desktop shell");
}

#[cfg(test)]
mod tests {
    use super::parse_local_engine_url;

    #[test]
    fn accepts_loopback_http_only() {
        assert!(parse_local_engine_url("http://127.0.0.1:8792/?token=local-test").is_ok());
        assert!(parse_local_engine_url("http://localhost:8792/").is_ok());
        assert!(parse_local_engine_url("http://[::1]:8792/").is_ok());
        assert!(parse_local_engine_url("https://example.com/").is_err());
        assert!(parse_local_engine_url("http://example.com/").is_err());
        assert!(parse_local_engine_url("not a url").is_err());
    }
}
