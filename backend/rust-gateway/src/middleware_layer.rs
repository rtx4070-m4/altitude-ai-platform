//! APEX Gateway — Request ID middleware.
use axum::{extract::Request, middleware::Next, response::Response};
use uuid::Uuid;

pub async fn inject_request_id(mut req: Request, next: Next) -> Response {
    let request_id = Uuid::new_v4().to_string();
    req.headers_mut().insert(
        "x-request-id",
        request_id.parse().expect("valid header value"),
    );
    let mut resp = next.run(req).await;
    resp.headers_mut().insert(
        "x-request-id",
        request_id.parse().expect("valid header value"),
    );
    resp
}
