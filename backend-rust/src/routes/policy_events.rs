use axum::{
    Json, Router,
    extract::{Path, Query, State},
    http::StatusCode,
    response::IntoResponse,
    routing::{get, post},
};
use chrono::NaiveDate;
use rust_decimal::Decimal;
use serde::{Deserialize, Serialize};
use serde_json::json;
use sqlx::postgres::Postgres;
use sqlx::QueryBuilder;

use crate::{
    auth::extractor::CurrentUser,
    error::{ApiResult, AppError},
    state::AppState,
};

pub fn router() -> Router<AppState> {
    Router::new()
        .route("/api/policy-events", get(list_policy_events).post(create_policy_event))
        .route(
            "/api/policy-events/{id}",
            get(get_policy_event).put(update_policy_event).delete(delete_policy_event),
        )
}

// ─── Row type ─────────────────────────────────────────────────────────────────

#[derive(Debug, Serialize, sqlx::FromRow)]
pub struct PolicyEventRow {
    pub id: i32,
    pub policy_id: i32,
    pub client_customer_code: Option<String>,
    pub policy_number: Option<String>,
    pub transaction_type: Option<String>,
    pub start_date: Option<NaiveDate>,
    pub expiry_date: Option<NaiveDate>,
    pub transaction_date: Option<NaiveDate>,
    pub line_of_business_id: Option<i32>,
    pub insurance_company_id: Option<i32>,
    pub premium: Option<Decimal>,
    pub commission_rate: Option<Decimal>,
    pub actual_commission: Option<Decimal>,
    pub statement_month: Option<String>,
    pub commission_calculation_id: Option<i32>,
    pub processed_by_user_id: Option<i32>,
    pub created_at: Option<NaiveDate>,
    pub updated_at: Option<NaiveDate>,
    pub commission_agreement_id: Option<i32>,
    pub transaction_category: Option<String>,
    pub notes: Option<String>,
    pub branch_id: Option<i32>,
    pub writing_user_id: Option<i32>,
}

const EVENT_SELECT: &str =
    "SELECT id, policy_id, client_customer_code, policy_number,
            transaction_type, start_date, expiry_date, transaction_date,
            line_of_business_id, insurance_company_id,
            premium, commission_rate, actual_commission, statement_month,
            commission_calculation_id, processed_by_user_id,
            created_at, updated_at,
            commission_agreement_id, transaction_category,
            notes, branch_id, writing_user_id
     FROM policy_event
     WHERE deleted_at IS NULL";

// ─── Query params ─────────────────────────────────────────────────────────────

#[derive(Debug, Deserialize, Default)]
pub struct ListEventsParams {
    pub search: Option<String>,
    pub statement_month: Option<String>,
    pub policy_id: Option<i32>,
    pub per_page: Option<i64>,
}

// ─── GET /api/policy-events ───────────────────────────────────────────────────

pub async fn list_policy_events(
    State(state): State<AppState>,
    _user: CurrentUser,
    Query(params): Query<ListEventsParams>,
) -> ApiResult<impl IntoResponse> {
    let per_page = params.per_page.unwrap_or(100).min(500).max(1);

    let mut qb: QueryBuilder<Postgres> = QueryBuilder::new(EVENT_SELECT);

    if let Some(ref s) = params.search {
        let like = format!("%{}%", s);
        qb.push(" AND policy_number ILIKE ").push_bind(like);
    }
    if let Some(ref sm) = params.statement_month {
        qb.push(" AND statement_month = ").push_bind(sm.clone());
    }
    if let Some(pid) = params.policy_id {
        qb.push(" AND policy_id = ").push_bind(pid);
    }

    qb.push(" ORDER BY transaction_date DESC NULLS LAST");
    qb.push(" LIMIT ").push_bind(per_page);

    let rows = qb
        .build_query_as::<PolicyEventRow>()
        .fetch_all(&state.db)
        .await
        .map_err(AppError::Database)?;

    Ok(Json(json!(rows)))
}

// ─── GET /api/policy-events/:id ───────────────────────────────────────────────

pub async fn get_policy_event(
    State(state): State<AppState>,
    _user: CurrentUser,
    Path(id): Path<i32>,
) -> ApiResult<impl IntoResponse> {
    let row = sqlx::query_as::<_, PolicyEventRow>(
        &format!("{} AND id = $1", EVENT_SELECT),
    )
    .bind(id)
    .fetch_optional(&state.db)
    .await
    .map_err(AppError::Database)?
    .ok_or(AppError::NotFound)?;

    Ok(Json(row))
}

// ─── POST /api/policy-events ──────────────────────────────────────────────────

#[derive(Debug, Deserialize)]
pub struct CreateEventBody {
    pub transaction_type: String,
    pub start_date: NaiveDate,
    pub expiry_date: NaiveDate,
    pub premium: Decimal,
    pub statement_month: String,
    // For NBS (new policy)
    pub client_customer_code: Option<String>,
    pub policy_number: Option<String>,
    pub insurance_company_id: Option<i32>,
    pub line_of_business_id: Option<i32>,
    // For existing policy events
    pub policy_id: Option<i32>,
    // Optional fields
    pub commission_rate: Option<Decimal>,
    pub commission_agreement_id: Option<i32>,
    pub transaction_date: Option<NaiveDate>,
    pub notes: Option<String>,
    pub branch_id: Option<i32>,
    pub writing_user_id: Option<i32>,
}

pub async fn create_policy_event(
    State(state): State<AppState>,
    user: CurrentUser,
    Json(body): Json<CreateEventBody>,
) -> ApiResult<impl IntoResponse> {
    let tx_type = body.transaction_type.to_uppercase();

    if tx_type == "NBS" {
        // Validate NBS fields
        let client_cc = body.client_customer_code.as_deref()
            .ok_or_else(|| AppError::BadRequest("client_customer_code required for NBS".into()))?;
        let policy_number = body.policy_number.as_deref()
            .ok_or_else(|| AppError::BadRequest("policy_number required for NBS".into()))?;
        let ic_id = body.insurance_company_id
            .ok_or_else(|| AppError::BadRequest("insurance_company_id required for NBS".into()))?;
        let lob_id = body.line_of_business_id
            .ok_or_else(|| AppError::BadRequest("line_of_business_id required for NBS".into()))?;

        // Check client exists
        let client_exists: bool = sqlx::query_scalar!(
            "SELECT EXISTS(SELECT 1 FROM client WHERE customer_code = $1)",
            client_cc
        )
        .fetch_one(&state.db)
        .await
        .map_err(AppError::Database)?
        .unwrap_or(false);

        if !client_exists {
            return Err(AppError::BadRequest(format!("Client {} not found", client_cc)));
        }

        // Check policy number uniqueness
        let exists: bool = sqlx::query_scalar!(
            "SELECT EXISTS(SELECT 1 FROM policy WHERE policy_number = $1)",
            policy_number
        )
        .fetch_one(&state.db)
        .await
        .map_err(AppError::Database)?
        .unwrap_or(false);

        if exists {
            return Err(AppError::Conflict(format!(
                "Policy number {} already exists", policy_number
            )));
        }

        let branch_id = body.branch_id.or(user.branch_id);
        let writing_user_id = body.writing_user_id.or(Some(user.id));
        let commission_rate = body.commission_rate.unwrap_or(Decimal::ZERO);

        let mut tx = state.db.begin().await.map_err(AppError::Database)?;

        let policy_id = sqlx::query_scalar::<_, i32>(
            "INSERT INTO policy
             (client_customer_code, policy_number, insurance_company_id,
              line_of_business_id, start_date, expiry_date,
              premium, latest_premium, commission_rate,
              commission_agreement_id, branch_id, writing_user_id,
              is_active, is_renewal, term_type, policy_status, billing_type,
              created_at, updated_at, _version)
             VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,
                     true, false, 'NBS', 'active', 'company_bill',
                     CURRENT_DATE, CURRENT_DATE, 1)
             RETURNING id",
        )
        .bind(client_cc)
        .bind(policy_number)
        .bind(ic_id)
        .bind(lob_id)
        .bind(body.start_date)
        .bind(body.expiry_date)
        .bind(body.premium)
        .bind(body.premium)
        .bind(commission_rate)
        .bind(body.commission_agreement_id)
        .bind(branch_id)
        .bind(writing_user_id)
        .fetch_one(&mut *tx)
        .await
        .map_err(AppError::Database)?;

        let effective_tx_date = body.transaction_date.unwrap_or(body.start_date);

        let event_id = sqlx::query_scalar::<_, i32>(
            "INSERT INTO policy_event
             (policy_id, client_customer_code, policy_number, transaction_type,
              start_date, expiry_date, transaction_date,
              premium, commission_rate, commission_agreement_id,
              statement_month, notes, branch_id, writing_user_id,
              line_of_business_id, insurance_company_id,
              transaction_category, created_at, updated_at)
             VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15,$16,
                     'inception', CURRENT_DATE, CURRENT_DATE)
             RETURNING id",
        )
        .bind(policy_id)
        .bind(client_cc)
        .bind(policy_number)
        .bind(&tx_type)
        .bind(body.start_date)
        .bind(body.expiry_date)
        .bind(effective_tx_date)
        .bind(body.premium)
        .bind(commission_rate)
        .bind(body.commission_agreement_id)
        .bind(&body.statement_month)
        .bind(body.notes.as_deref())
        .bind(branch_id)
        .bind(writing_user_id)
        .bind(lob_id)
        .bind(ic_id)
        .fetch_one(&mut *tx)
        .await
        .map_err(AppError::Database)?;

        tx.commit().await.map_err(AppError::Database)?;

        let event_row = sqlx::query_as::<_, PolicyEventRow>(
            &format!("{} AND id = $1", EVENT_SELECT),
        )
        .bind(event_id)
        .fetch_one(&state.db)
        .await
        .map_err(AppError::Database)?;

        return Ok((
            StatusCode::CREATED,
            Json(json!({
                "message": "Policy and NBS event created successfully",
                "event": event_row,
                "policy_id": policy_id,
            })),
        ));
    }

    // ── Non-NBS: attach to existing policy ───────────────────────────────────
    let policy_id = body.policy_id
        .ok_or_else(|| AppError::BadRequest("policy_id required for non-NBS events".into()))?;

    let policy = sqlx::query!(
        "SELECT id, client_customer_code, policy_number,
                line_of_business_id, insurance_company_id,
                branch_id, writing_user_id, commission_agreement_id,
                issued_at
         FROM policy WHERE id = $1",
        policy_id
    )
    .fetch_optional(&state.db)
    .await
    .map_err(AppError::Database)?
    .ok_or_else(|| AppError::BadRequest(format!("Policy {} not found", policy_id)))?;

    let commission_rate = body.commission_rate.unwrap_or(Decimal::ZERO);
    let agreement_id = body.commission_agreement_id
        .or(policy.commission_agreement_id);
    let branch_id = body.branch_id.or(policy.branch_id).or(user.branch_id);
    let writing_user_id = body.writing_user_id.or(policy.writing_user_id).or(Some(user.id));
    let effective_tx_date = body.transaction_date.unwrap_or(body.start_date);
    let tx_cat = super::policies::event_category(&tx_type);

    let mut tx = state.db.begin().await.map_err(AppError::Database)?;

    let event_id = sqlx::query_scalar::<_, i32>(
        "INSERT INTO policy_event
         (policy_id, client_customer_code, policy_number, transaction_type,
          start_date, expiry_date, transaction_date,
          premium, commission_rate, commission_agreement_id,
          statement_month, notes, branch_id, writing_user_id,
          line_of_business_id, insurance_company_id,
          transaction_category, created_at, updated_at)
         VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15,$16,$17,
                 CURRENT_DATE, CURRENT_DATE)
         RETURNING id",
    )
    .bind(policy_id)
    .bind(&policy.client_customer_code)
    .bind(&policy.policy_number)
    .bind(&tx_type)
    .bind(body.start_date)
    .bind(body.expiry_date)
    .bind(effective_tx_date)
    .bind(body.premium)
    .bind(commission_rate)
    .bind(agreement_id)
    .bind(&body.statement_month)
    .bind(body.notes.as_deref())
    .bind(branch_id)
    .bind(writing_user_id)
    .bind(body.line_of_business_id.or(policy.line_of_business_id))
    .bind(body.insurance_company_id.or(policy.insurance_company_id))
    .bind(tx_cat)
    .fetch_one(&mut *tx)
    .await
    .map_err(AppError::Database)?;

    // Run commission calculation if policy is issued and agreement set
    if policy.issued_at.is_some() {
        if let Some(agr_id) = agreement_id {
            crate::services::commission_calculator::run_for_event(
                &mut tx, event_id, policy_id, agr_id, user.id,
            )
            .await?;
        }
    }

    tx.commit().await.map_err(AppError::Database)?;

    let event_row = sqlx::query_as::<_, PolicyEventRow>(
        &format!("{} AND id = $1", EVENT_SELECT),
    )
    .bind(event_id)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    Ok((
        StatusCode::CREATED,
        Json(json!({
            "message": format!("{} event created successfully", tx_type),
            "event": event_row,
        })),
    ))
}

// ─── PUT /api/policy-events/:id ──────────────────────────────────────────────

#[derive(Debug, Deserialize)]
pub struct UpdateEventBody {
    pub start_date: Option<NaiveDate>,
    pub expiry_date: Option<NaiveDate>,
    pub transaction_date: Option<NaiveDate>,
    pub premium: Option<Decimal>,
    pub commission_rate: Option<Decimal>,
    pub actual_commission: Option<Decimal>,
    pub commission_agreement_id: Option<i32>,
    pub statement_month: Option<String>,
    pub notes: Option<String>,
    pub policy_number: Option<String>,
    pub line_of_business_id: Option<i32>,
    pub insurance_company_id: Option<i32>,
    pub branch_id: Option<i32>,
    pub writing_user_id: Option<i32>,
}

pub async fn update_policy_event(
    State(state): State<AppState>,
    user: CurrentUser,
    Path(id): Path<i32>,
    Json(body): Json<UpdateEventBody>,
) -> ApiResult<impl IntoResponse> {
    // Verify event exists
    let event = sqlx::query!(
        "SELECT pe.id, pe.policy_id, pe.commission_agreement_id, pe.policy_number,
                p.issued_at, p.writing_user_id as policy_writing_user_id
         FROM policy_event pe
         LEFT JOIN policy p ON p.id = pe.policy_id
         WHERE pe.id = $1 AND pe.deleted_at IS NULL",
        id
    )
    .fetch_optional(&state.db)
    .await
    .map_err(AppError::Database)?
    .ok_or(AppError::NotFound)?;

    let mut qb: QueryBuilder<Postgres> =
        QueryBuilder::new("UPDATE policy_event SET updated_at = CURRENT_DATE");

    if let Some(v) = body.start_date {
        qb.push(", start_date = ").push_bind(v);
    }
    if let Some(v) = body.expiry_date {
        qb.push(", expiry_date = ").push_bind(v);
    }
    if let Some(v) = body.transaction_date {
        qb.push(", transaction_date = ").push_bind(v);
    }
    if let Some(v) = body.premium {
        qb.push(", premium = ").push_bind(v);
    }
    if let Some(v) = body.commission_rate {
        qb.push(", commission_rate = ").push_bind(v);
    }
    if let Some(v) = body.actual_commission {
        qb.push(", actual_commission = ").push_bind(v);
    }
    if let Some(v) = body.commission_agreement_id {
        qb.push(", commission_agreement_id = ").push_bind(v);
    }
    if let Some(ref v) = body.statement_month {
        qb.push(", statement_month = ").push_bind(v.clone());
    }
    if let Some(ref v) = body.notes {
        qb.push(", notes = ").push_bind(v.clone());
    }
    if let Some(ref v) = body.policy_number {
        qb.push(", policy_number = ").push_bind(v.clone());
    }
    if let Some(v) = body.line_of_business_id {
        qb.push(", line_of_business_id = ").push_bind(v);
    }
    if let Some(v) = body.insurance_company_id {
        qb.push(", insurance_company_id = ").push_bind(v);
    }
    if let Some(v) = body.branch_id {
        qb.push(", branch_id = ").push_bind(v);
    }
    if let Some(v) = body.writing_user_id {
        qb.push(", writing_user_id = ").push_bind(v);
    }

    qb.push(" WHERE id = ").push_bind(id);
    qb.build().execute(&state.db).await.map_err(AppError::Database)?;

    // If policy_number changed, sync to parent policy
    if let Some(ref new_pn) = body.policy_number {
        sqlx::query!(
            "UPDATE policy SET policy_number = $1 WHERE id = $2",
            new_pn, event.policy_id
        )
        .execute(&state.db)
        .await
        .map_err(AppError::Database)?;
    }

    // Re-run commission calc for issued policies when premium or agreement changed
    let agreement_id = body.commission_agreement_id.or(event.commission_agreement_id);
    if (body.premium.is_some() || body.commission_agreement_id.is_some())
        && event.issued_at.is_some()
    {
        if let Some(agr_id) = agreement_id {
            let mut tx = state.db.begin().await.map_err(AppError::Database)?;
            crate::services::commission_calculator::run_for_event(
                &mut tx,
                id,
                event.policy_id,
                agr_id,
                event.policy_writing_user_id.unwrap_or(user.id),
            )
            .await?;
            tx.commit().await.map_err(AppError::Database)?;
        }
    }

    let updated = sqlx::query_as::<_, PolicyEventRow>(
        &format!("{} AND id = $1", EVENT_SELECT),
    )
    .bind(id)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    Ok(Json(json!({
        "message": "Event updated successfully",
        "event": updated,
    })))
}

// ─── DELETE /api/policy-events/:id ───────────────────────────────────────────

pub async fn delete_policy_event(
    State(state): State<AppState>,
    _user: CurrentUser,
    Path(id): Path<i32>,
) -> ApiResult<impl IntoResponse> {
    let event = sqlx::query!(
        "SELECT id, policy_id, transaction_type
         FROM policy_event WHERE id = $1 AND deleted_at IS NULL",
        id
    )
    .fetch_optional(&state.db)
    .await
    .map_err(AppError::Database)?
    .ok_or(AppError::NotFound)?;

    let tx_type = event.transaction_type.as_deref().unwrap_or("").to_uppercase();

    // For NBS/RWL: guard against pending sibling events
    if tx_type == "NBS" || tx_type == "RWL" {
        let other_count: i64 = sqlx::query_scalar!(
            "SELECT COUNT(*) FROM policy_event
             WHERE policy_id = $1 AND id != $2 AND deleted_at IS NULL",
            event.policy_id, id
        )
        .fetch_one(&state.db)
        .await
        .map_err(AppError::Database)?
        .unwrap_or(0);

        if other_count > 0 {
            return Err(AppError::BadRequest(format!(
                "Cannot delete {} event: {} sibling event(s) exist. Delete those first.",
                tx_type, other_count
            )));
        }
    }

    let mut tx = state.db.begin().await.map_err(AppError::Database)?;

    if tx_type == "NBS" {
        // Delete entire policy cascade
        sqlx::query!("DELETE FROM policy WHERE id = $1", event.policy_id)
            .execute(&mut *tx)
            .await
            .map_err(AppError::Database)?;
    } else {
        // Soft-delete the event
        sqlx::query!(
            "UPDATE policy_event SET deleted_at = CURRENT_DATE WHERE id = $1",
            id
        )
        .execute(&mut *tx)
        .await
        .map_err(AppError::Database)?;
    }

    tx.commit().await.map_err(AppError::Database)?;

    let policy_deleted = tx_type == "NBS";

    Ok(Json(json!({
        "message": if policy_deleted {
            format!("{} event and associated policy deleted successfully", tx_type)
        } else {
            "Event deleted successfully".to_string()
        },
        "policy_deleted": policy_deleted,
        "deleted_policy_id": if policy_deleted { Some(event.policy_id) } else { None },
    })))
}
