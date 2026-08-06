# Product Context

## Users

- Operators (internal staff) managing clients/policies/todos.
- Admins performing setup/maintenance (reference data, templates).

## Key workflows

- Find and manage clients (search/filter/pagination).
- Create/update policies and policy events.
- Track follow-ups (todos) tied to client codes.
- Auditability: record operator and changes.

## Constraints

- Multi-user editing: prevent silent overwrites (optimistic locking).
- Auditability: capture who performed changes (operator header / JWT user).
