//! APEX Gateway — Prometheus metrics endpoint.
use axum::response::{IntoResponse, Response};
use axum::http::header;

pub async fn prometheus_metrics() -> impl IntoResponse {
    let metrics = format!(
        "# HELP apex_requests_total Total HTTP requests\n\
         # TYPE apex_requests_total counter\n\
         apex_requests_total{{service=\"gateway\"}} 0\n\
         # HELP apex_latency_ms Request latency\n\
         # TYPE apex_latency_ms histogram\n\
         apex_latency_ms_bucket{{le=\"50\"}} 0\n\
         apex_latency_ms_bucket{{le=\"200\"}} 0\n\
         apex_latency_ms_bucket{{le=\"+Inf\"}} 0\n\
         apex_latency_ms_sum 0\n\
         apex_latency_ms_count 0\n"
    );
    ([(header::CONTENT_TYPE, "text/plain; version=0.0.4")], metrics)
}
