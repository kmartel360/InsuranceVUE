# Project Brief

## Goal

Deliver an Insurance Client Management system with a Flask API + Vue (Materio) frontend that supports day-to-day brokerage workflows: clients, policies, todos, tax/budget and supporting reference data.

## Scope

- Flask backend under `app/` with SQLAlchemy models (in `models.py`) and Marshmallow schemas.
- Frontend under `frontend-new/` calling the backend via Axios.
- API documentation via APIFairy.

## Non-goals

- This folder is not an exhaustive user manual.
- This folder is not a substitute for tests.

## Success criteria

- Frontend and backend agree on endpoint paths, required headers, and payload shapes.
- Breaking changes are documented and coordinated.
- Common integration pitfalls are recorded once and reused.
