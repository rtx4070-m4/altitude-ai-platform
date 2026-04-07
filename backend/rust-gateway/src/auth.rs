//! APEX Gateway — JWT Authentication & Authorization

use axum::{
    async_trait,
    extract::{FromRequestParts, State},
    http::request::Parts,
    response::{IntoResponse, Json},
};
use chrono::{Duration, Utc};
use jsonwebtoken::{decode, encode, DecodingKey, EncodingKey, Header, Validation};
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use uuid::Uuid;

use crate::{error::AppError, AppState};

#[derive(Debug, Serialize, Deserialize, Clone)]
pub struct Claims {
    pub sub:   Uuid,
    pub email: String,
    pub role:  String,
    pub iat:   i64,
    pub exp:   i64,
    pub jti:   Uuid,
}

impl Claims {
    pub fn new(user_id: Uuid, email: String, role: String, expiry_hours: i64) -> Self {
        let now = Utc::now();
        Self {
            sub: user_id, email, role,
            iat: now.timestamp(),
            exp: (now + Duration::hours(expiry_hours)).timestamp(),
            jti: Uuid::new_v4(),
        }
    }
}

#[async_trait]
impl<S> FromRequestParts<S> for Claims
where
    S: Send + Sync,
    AppState: axum::extract::FromRef<S>,
{
    type Rejection = AppError;
    async fn from_request_parts(parts: &mut Parts, state: &S) -> Result<Self, Self::Rejection> {
        let app_state = AppState::from_ref(state);
        let token = extract_bearer(parts)?;
        verify_token(&token, &app_state.config.jwt_secret)
    }
}

fn extract_bearer(parts: &Parts) -> Result<String, AppError> {
    let header = parts.headers.get("Authorization")
        .and_then(|v| v.to_str().ok())
        .ok_or_else(|| AppError::Unauthorized("Missing Authorization header".into()))?;
    if !header.starts_with("Bearer ") {
        return Err(AppError::Unauthorized("Use Bearer <token>".into()));
    }
    Ok(header[7..].to_string())
}

pub fn verify_token(token: &str, secret: &str) -> Result<Claims, AppError> {
    decode::<Claims>(token, &DecodingKey::from_secret(secret.as_bytes()), &Validation::default())
        .map(|d| d.claims)
        .map_err(|e| AppError::Unauthorized(format!("Invalid token: {e}")))
}

pub fn create_token(claims: &Claims, secret: &str) -> Result<String, AppError> {
    encode(&Header::default(), claims, &EncodingKey::from_secret(secret.as_bytes()))
        .map_err(|e| AppError::Internal(format!("Token error: {e}")))
}

#[derive(Deserialize)] pub struct LoginRequest { pub email: String, pub password: String }
#[derive(Serialize)]   pub struct LoginResponse { pub access_token: String, pub refresh_token: String, pub token_type: String, pub expires_in: i64, pub user: UserInfo }
#[derive(Serialize)]   pub struct UserInfo { pub id: Uuid, pub email: String, pub role: String, pub first_name: Option<String>, pub last_name: Option<String> }

pub async fn login(State(state): State<AppState>, Json(payload): Json<LoginRequest>)
    -> Result<Json<LoginResponse>, AppError>
{
    let user = sqlx::query!(
        "SELECT id, email, password_hash, role::TEXT as role, first_name, last_name, is_active FROM users WHERE email = $1",
        payload.email
    )
    .fetch_optional(&state.db).await
    .map_err(|e| AppError::Database(e.to_string()))?
    .ok_or_else(|| AppError::Unauthorized("Invalid credentials".into()))?;

    if !user.is_active { return Err(AppError::Unauthorized("Account disabled".into())); }
    let valid = bcrypt::verify(&payload.password, &user.password_hash)
        .map_err(|_| AppError::Internal("Bcrypt error".into()))?;
    if !valid { return Err(AppError::Unauthorized("Invalid credentials".into())); }

    let role = user.role.unwrap_or_else(|| "researcher".into());
    let claims = Claims::new(user.id, user.email.clone(), role.clone(), state.config.jwt_expiry_hours);
    let access_token  = create_token(&claims, &state.config.jwt_secret)?;
    let refresh_claims = Claims::new(user.id, user.email.clone(), role.clone(), 24 * 30);
    let refresh_token = create_token(&refresh_claims, &state.config.jwt_secret)?;

    let hash = format!("{:x}", Sha256::digest(access_token.as_bytes()));
    let _ = sqlx::query!(
        "INSERT INTO user_sessions (user_id, token_hash, refresh_token, expires_at) VALUES ($1, $2, $3, NOW() + interval '24 hours')",
        user.id, hash, refresh_token
    ).execute(&state.db).await;

    Ok(Json(LoginResponse {
        access_token, refresh_token, token_type: "Bearer".into(),
        expires_in: state.config.jwt_expiry_hours * 3600,
        user: UserInfo { id: user.id, email: user.email, role, first_name: user.first_name, last_name: user.last_name },
    }))
}

pub async fn refresh_token(State(state): State<AppState>, Json(body): Json<serde_json::Value>)
    -> Result<Json<serde_json::Value>, AppError>
{
    let token = body["refresh_token"].as_str().ok_or_else(|| AppError::BadRequest("Missing refresh_token".into()))?;
    let claims = verify_token(token, &state.config.jwt_secret)?;
    let new_claims = Claims::new(claims.sub, claims.email, claims.role, state.config.jwt_expiry_hours);
    let new_token = create_token(&new_claims, &state.config.jwt_secret)?;
    Ok(Json(serde_json::json!({"access_token": new_token, "token_type": "Bearer", "expires_in": state.config.jwt_expiry_hours * 3600})))
}

pub async fn logout(claims: Claims, State(state): State<AppState>)
    -> Result<Json<serde_json::Value>, AppError>
{
    let _ = sqlx::query!(
        "DELETE FROM user_sessions WHERE user_id = $1", claims.sub
    ).execute(&state.db).await;
    Ok(Json(serde_json::json!({"message": "Logged out"})))
}

pub async fn register(State(state): State<AppState>, Json(body): Json<serde_json::Value>)
    -> Result<Json<serde_json::Value>, AppError>
{
    let email    = body["email"].as_str().ok_or_else(|| AppError::BadRequest("Missing email".into()))?;
    let password = body["password"].as_str().ok_or_else(|| AppError::BadRequest("Missing password".into()))?;
    if password.len() < 8 { return Err(AppError::BadRequest("Password too short".into())); }
    let hash = bcrypt::hash(password, bcrypt::DEFAULT_COST).map_err(|e| AppError::Internal(e.to_string()))?;
    let user_id = sqlx::query_scalar!(
        "INSERT INTO users (email, password_hash, role) VALUES ($1, $2, 'researcher') RETURNING id",
        email, hash
    ).fetch_one(&state.db).await
    .map_err(|e| if e.to_string().contains("unique") { AppError::Conflict("Email already registered".into()) } else { AppError::Database(e.to_string()) })?;
    Ok(Json(serde_json::json!({"user_id": user_id, "message": "Registered successfully"})))
}
