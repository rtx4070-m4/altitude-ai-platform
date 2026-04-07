//! APEX Gateway — Configuration loaded from environment variables.
use anyhow::Result;
use std::env;

#[derive(Clone, Debug)]
pub struct AppConfig {
    pub host:              String,
    pub port:              u16,
    pub database_url:      String,
    pub redis_url:         String,
    pub jwt_secret:        String,
    pub jwt_expiry_hours:  i64,
    pub ml_service_url:    String,
    pub java_api_url:      String,
    pub db_pool_size:      u32,
    pub rate_limit_requests: u64,
    pub rate_limit_window_secs: u64,
}

impl AppConfig {
    pub fn from_env() -> Result<Self> {
        Ok(Self {
            host:              env::var("HOST").unwrap_or_else(|_| "0.0.0.0".into()),
            port:              env::var("PORT").unwrap_or_else(|_| "8000".into()).parse()?,
            database_url:      env::var("DATABASE_URL")
                .unwrap_or_else(|_| "postgresql://apex:apex_secret_2025@localhost:5432/apex_health".into()),
            redis_url:         env::var("REDIS_URL")
                .unwrap_or_else(|_| "redis://:redis_secret_2025@localhost:6379".into()),
            jwt_secret:        env::var("JWT_SECRET")
                .unwrap_or_else(|_| "super_long_jwt_secret_key_2025_apex_platform".into()),
            jwt_expiry_hours:  env::var("JWT_EXPIRY_HOURS").unwrap_or_else(|_| "24".into()).parse()?,
            ml_service_url:    env::var("ML_SERVICE_URL").unwrap_or_else(|_| "http://localhost:8001".into()),
            java_api_url:      env::var("JAVA_API_URL").unwrap_or_else(|_| "http://localhost:8080".into()),
            db_pool_size:      env::var("DB_POOL_SIZE").unwrap_or_else(|_| "10".into()).parse()?,
            rate_limit_requests: env::var("RATE_LIMIT_REQUESTS").unwrap_or_else(|_| "100".into()).parse()?,
            rate_limit_window_secs: 60,
        })
    }
}
