//! APEX Gateway — Unified error type.
use axum::{http::StatusCode, response::{IntoResponse, Json, Response}};
use serde_json::json;
use thiserror::Error;

#[derive(Debug, Error)]
pub enum AppError {
    #[error("Unauthorized: {0}")]
    Unauthorized(String),
    #[error("Bad request: {0}")]
    BadRequest(String),
    #[error("Not found: {0}")]
    NotFound(String),
    #[error("Conflict: {0}")]
    Conflict(String),
    #[error("Database error: {0}")]
    Database(String),
    #[error("Internal error: {0}")]
    Internal(String),
}

impl IntoResponse for AppError {
    fn into_response(self) -> Response {
        let (status, msg) = match &self {
            AppError::Unauthorized(m) => (StatusCode::UNAUTHORIZED,         m.clone()),
            AppError::BadRequest(m)   => (StatusCode::BAD_REQUEST,          m.clone()),
            AppError::NotFound(m)     => (StatusCode::NOT_FOUND,            m.clone()),
            AppError::Conflict(m)     => (StatusCode::CONFLICT,             m.clone()),
            AppError::Database(m)     => (StatusCode::INTERNAL_SERVER_ERROR, m.clone()),
            AppError::Internal(m)     => (StatusCode::INTERNAL_SERVER_ERROR, m.clone()),
        };
        (status, Json(json!({"error": msg, "type": format!("{:?}", self).split('(').next().unwrap_or("Error")}))).into_response()
    }
}

// Allow using ? with sqlx errors
impl From<sqlx::Error> for AppError {
    fn from(e: sqlx::Error) -> Self { AppError::Database(e.to_string()) }
}
