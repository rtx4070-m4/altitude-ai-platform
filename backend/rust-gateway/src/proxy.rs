//! APEX Gateway — Reverse proxy to upstream microservices.
//! Routes /api/v1/patients/* → Java API
//! Routes /api/v1/predict/*  → Python ML API
//! Routes /api/v1/federated/* → Python ML API

use axum::{
    body::Body,
    extract::{Request, State},
    http::{Method, StatusCode, Uri},
    response::{IntoResponse, Response},
};
use tracing::{debug, warn};
use crate::AppState;

/// Proxy a request to the Python ML service.
pub async fn proxy_to_ml(State(state): State<AppState>, mut req: Request) -> impl IntoResponse {
    forward_request(&state, req, &state.config.ml_service_url).await
}

/// Proxy a request to the Java Enterprise API.
pub async fn proxy_to_java(State(state): State<AppState>, req: Request) -> impl IntoResponse {
    forward_request(&state, req, &state.config.java_api_url).await
}

async fn forward_request(state: &AppState, req: Request, upstream: &str) -> Response {
    let path  = req.uri().path_and_query().map(|pq| pq.as_str()).unwrap_or("/");
    let url   = format!("{}{}", upstream, path);

    debug!("Proxying {} → {}", req.method(), url);

    // Rebuild request against upstream
    let method  = req.method().clone();
    let headers = req.headers().clone();
    let body    = req.into_body();

    let mut upstream_req = state.http_client.request(
        reqwest::Method::from_bytes(method.as_str().as_bytes()).unwrap_or(reqwest::Method::GET),
        &url,
    );

    // Forward relevant headers
    for (k, v) in &headers {
        if let (Ok(name), Ok(val)) = (k.as_str().parse::<reqwest::header::HeaderName>(), v.to_str()) {
            if name != "host" {
                upstream_req = upstream_req.header(name, val);
            }
        }
    }

    // Forward body
    let body_bytes = axum::body::to_bytes(body, usize::MAX).await.unwrap_or_default();
    if !body_bytes.is_empty() {
        upstream_req = upstream_req.body(body_bytes);
    }

    match upstream_req.send().await {
        Ok(resp) => {
            let status  = resp.status().as_u16();
            let headers = resp.headers().clone();
            let bytes   = resp.bytes().await.unwrap_or_default();

            let mut response = Response::builder()
                .status(status)
                .body(Body::from(bytes))
                .unwrap_or_default();

            for (k, v) in &headers {
                if k.as_str() != "transfer-encoding" {
                    response.headers_mut().insert(k, v.clone());
                }
            }
            response
        }
        Err(e) => {
            warn!("Proxy error to {}: {}", upstream, e);
            (StatusCode::BAD_GATEWAY, format!("Upstream service unavailable: {e}")).into_response()
        }
    }
}

/// Namespace modules for the router
pub mod ml   { pub use super::proxy_to_ml   as proxy_handler; }
pub mod java { pub use super::proxy_to_java as proxy_handler; }
