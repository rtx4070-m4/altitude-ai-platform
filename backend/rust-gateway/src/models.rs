//! APEX Gateway — Shared data models.
use serde::{Deserialize, Serialize};
use uuid::Uuid;
use chrono::{DateTime, Utc};

#[derive(Debug, Serialize, Deserialize, Clone)]
pub struct ApiResponse<T: Serialize> {
    pub data:    T,
    pub success: bool,
    pub ts:      DateTime<Utc>,
}

impl<T: Serialize> ApiResponse<T> {
    pub fn ok(data: T) -> Self { Self { data, success: true, ts: Utc::now() } }
}

#[derive(Debug, Serialize, Deserialize)]
pub struct PaginatedResponse<T: Serialize> {
    pub data:  Vec<T>,
    pub total: u64,
    pub page:  u64,
    pub limit: u64,
}
