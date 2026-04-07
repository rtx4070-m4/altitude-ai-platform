//! APEX Health AI Platform — Rust API Gateway
//! High-performance, memory-safe API gateway built with Axum.

use axum::{
    middleware,
    routing::{delete, get, post, put},
    Router,
};
use std::{net::SocketAddr, sync::Arc, time::Duration};
use tokio::signal;
use tower::ServiceBuilder;
use tower_http::{
    compression::CompressionLayer,
    cors::{Any, CorsLayer},
    timeout::TimeoutLayer,
    trace::TraceLayer,
};
use tracing::info;
use tracing_subscriber::{layer::SubscriberExt, util::SubscriberInitExt, EnvFilter};

mod auth;
mod config;
mod error;
mod health;
mod metrics;
mod middleware_layer;
mod models;
mod proxy;
mod rate_limit;

use config::AppConfig;
use rate_limit::RateLimiter;

#[derive(Clone)]
pub struct AppState {
    pub config:       Arc<AppConfig>,
    pub db:           sqlx::PgPool,
    pub redis:        redis::aio::ConnectionManager,
    pub rate_limiter: Arc<RateLimiter>,
    pub http_client:  reqwest::Client,
}

impl axum::extract::FromRef<AppState> for AppState {
    fn from_ref(state: &AppState) -> Self { state.clone() }
}

#[tokio::main]
async fn main() -> anyhow::Result<()> {
    tracing_subscriber::registry()
        .with(EnvFilter::try_from_default_env()
            .unwrap_or_else(|_| "apex_gateway=debug,tower_http=info".into()))
        .with(tracing_subscriber::fmt::layer())
        .init();

    dotenvy::dotenv().ok();
    let config = Arc::new(AppConfig::from_env()?);
    info!("APEX Gateway starting on {}:{}", config.host, config.port);

    let db = sqlx::postgres::PgPoolOptions::new()
        .max_connections(config.db_pool_size)
        .connect(&config.database_url)
        .await?;
    info!("PostgreSQL connected");

    let redis_client = redis::Client::open(config.redis_url.as_str())?;
    let redis = redis::aio::ConnectionManager::new(redis_client).await?;
    info!("Redis connected");

    let http_client = reqwest::Client::builder()
        .timeout(Duration::from_secs(60))
        .pool_max_idle_per_host(20)
        .build()?;

    let rate_limiter = Arc::new(RateLimiter::new(
        config.rate_limit_requests, config.rate_limit_window_secs
    ));

    let state = AppState { config: Arc::clone(&config), db, redis, rate_limiter, http_client };

    let app = build_router(state);
    let addr: SocketAddr = format!("{}:{}", config.host, config.port).parse()?;
    info!("Listening on http://{}", addr);

    let listener = tokio::net::TcpListener::bind(addr).await?;
    axum::serve(listener, app)
        .with_graceful_shutdown(shutdown_signal())
        .await?;

    info!("Gateway shutdown complete");
    Ok(())
}

fn build_router(state: AppState) -> Router {
    let cors = CorsLayer::new()
        .allow_origin(Any)
        .allow_methods(Any)
        .allow_headers(Any);

    let mw = ServiceBuilder::new()
        .layer(TraceLayer::new_for_http())
        .layer(CompressionLayer::new())
        .layer(cors)
        .layer(TimeoutLayer::new(Duration::from_secs(30)));

    Router::new()
        // Health
        .route("/health",       get(health::health_check))
        .route("/health/ready", get(health::readiness_check))
        .route("/health/live",  get(health::liveness_check))
        .route("/metrics",      get(metrics::prometheus_metrics))
        // Auth
        .route("/api/v1/auth/login",    post(auth::login))
        .route("/api/v1/auth/refresh",  post(auth::refresh_token))
        .route("/api/v1/auth/logout",   post(auth::logout))
        .route("/api/v1/auth/register", post(auth::register))
        // Patient routes → Java API
        .route("/api/v1/patients",             get(proxy::java::proxy_handler).post(proxy::java::proxy_handler))
        .route("/api/v1/patients/:id",         get(proxy::java::proxy_handler).put(proxy::java::proxy_handler))
        .route("/api/v1/patients/:id/vitals",  get(proxy::java::proxy_handler).post(proxy::java::proxy_handler))
        .route("/api/v1/patients/:id/labs",    get(proxy::java::proxy_handler))
        .route("/api/v1/patients/:id/risk",    get(proxy::java::proxy_handler))
        .route("/api/v1/patients/:id/fhir",    get(proxy::java::proxy_handler))
        // ML / Prediction routes → Python ML API
        .route("/api/v1/predict/risk",         post(proxy::ml::proxy_handler))
        .route("/api/v1/predict/batch",        post(proxy::ml::proxy_handler))
        .route("/api/v1/predict/models",       get(proxy::ml::proxy_handler))
        .route("/api/v1/models/train",         post(proxy::ml::proxy_handler))
        .route("/api/v1/models/jobs",          get(proxy::ml::proxy_handler))
        .route("/api/v1/models/jobs/:id",      get(proxy::ml::proxy_handler).delete(proxy::ml::proxy_handler))
        // Federated
        .route("/api/v1/federated/sessions",        post(proxy::ml::proxy_handler))
        .route("/api/v1/federated/rounds/:id",      get(proxy::ml::proxy_handler))
        .route("/api/v1/federated/rounds/:id/submit", post(proxy::ml::proxy_handler))
        .route("/api/v1/federated/nodes",           get(proxy::ml::proxy_handler).post(proxy::ml::proxy_handler))
        .route("/api/v1/federated/history",         get(proxy::ml::proxy_handler))
        .route("/api/v1/federated/privacy-budget",  get(proxy::ml::proxy_handler))
        // Simulation
        .route("/api/v1/simulation/run",       post(proxy::ml::proxy_handler))
        .route("/api/v1/simulation",           get(proxy::ml::proxy_handler))
        .route("/api/v1/simulation/:id",       get(proxy::ml::proxy_handler))
        // Analytics
        .route("/api/v1/analytics/cohort",     get(proxy::ml::proxy_handler))
        .route("/api/v1/analytics/trends",     get(proxy::ml::proxy_handler))
        // Fallback
        .fallback(|| async { (axum::http::StatusCode::NOT_FOUND, "Not Found") })
        .with_state(state)
        .layer(mw)
        .layer(middleware::from_fn(middleware_layer::inject_request_id))
}

async fn shutdown_signal() {
    let ctrl_c = async { signal::ctrl_c().await.expect("Ctrl-C handler failed") };
    #[cfg(unix)]
    let terminate = async {
        signal::unix::signal(signal::unix::SignalKind::terminate())
            .expect("signal handler failed").recv().await;
    };
    #[cfg(not(unix))]
    let terminate = std::future::pending::<()>();
    tokio::select! { _ = ctrl_c => {}, _ = terminate => {} }
    tracing::warn!("Shutdown signal received");
}
