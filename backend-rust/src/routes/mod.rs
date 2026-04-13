pub mod activities;
pub mod analytics;
pub mod budget;
pub mod clients;
pub mod commercial_applications;
pub mod commissions;
pub mod contacts;
pub mod dashboard;
pub mod documents;
pub mod email_templates;
pub mod health;
pub mod insurance_companies;
pub mod line_of_business;
pub mod organizations;
pub mod policies;
pub mod policy_events;
pub mod prospects;
pub mod referrals;
pub mod statements;
pub mod system_settings;
pub mod template_management;
pub mod templates;
pub mod todos;
pub mod user_management;
pub mod users;

use axum::Router;
use crate::state::AppState;

pub fn router() -> Router<AppState> {
    Router::new()
        .merge(health::router())
        .merge(clients::router())
        .merge(policies::router())
        .merge(policy_events::router())
        .merge(todos::router())
        .merge(contacts::router())
        .merge(insurance_companies::router())
        .merge(line_of_business::router())
        .merge(referrals::router())
        .merge(activities::router())
        .merge(prospects::router())
        .merge(dashboard::router())
        .merge(users::router())
        .merge(organizations::router())
        .merge(system_settings::router())
        .merge(commissions::router())
        .merge(statements::router())
        .merge(budget::router())
        .merge(analytics::router())
        .merge(email_templates::router())
        .merge(user_management::router())
        .merge(documents::router())
        .merge(templates::router())
        .merge(commercial_applications::router())
        .merge(template_management::router())
}
