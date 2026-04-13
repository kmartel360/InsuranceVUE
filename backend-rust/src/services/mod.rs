/// Business logic services — one module per domain.
///
/// Services are called from route handlers and contain logic that spans
/// multiple tables or requires a database transaction.  They never own an
/// `AppState` reference directly; callers pass in the `PgPool` (or an active
/// `Transaction`) and any config they need.
pub mod commission_calculator;
