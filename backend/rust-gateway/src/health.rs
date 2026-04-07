//! APEX Gateway — Health check handlers.
use axum::Json;
use serde_json::{json, Value};
use std::time::{SystemTime, UNIX_EPOCH};

pub async fn health_check()   -> Json<Value> { Json(json!({"status":"ok","service":"apex-gateway","version":"1.0.0"})) }
pub async fn readiness_check()-> Json<Value> { Json(json!({"status":"ready"})) }
pub async fn liveness_check() -> Json<Value> { Json(json!({"status":"alive","ts": SystemTime::now().duration_since(UNIX_EPOCH).unwrap().as_secs()})) }
