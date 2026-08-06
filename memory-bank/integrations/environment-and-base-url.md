# Integration Spec: Base URL & Environment Switching

## Backend

- Local dev server: `http://127.0.0.1:5000`
- API base path: `/api`
- Auth base path: `/auth`

## Frontend (authoritative)

- The Axios client is configured in `frontend-new/src/services/api.js`.
- It uses:
  - `VITE_API_BASE_URL` (via `frontend-new/src/config/api.js`) when set
  - otherwise, relative paths (same-origin)

Concretely:

- `baseURL: API_BASE_URL ? `${API_BASE_URL}/api` : '/api'`

## Recommended setups

### Dev (same-origin)

- Run backend on `:5000`.
- Serve frontend in a way that proxies `/api` and `/auth` to the backend (or run frontend against same origin).

### Dev (separate origins)

- Set `VITE_API_BASE_URL=http://127.0.0.1:5000`.
- Ensure CORS is configured appropriately (if needed).

## Gotchas

- If `VITE_API_BASE_URL` includes `/api` already, you’ll end up with `/api/api`.
  - Set it to the **server origin only**, e.g. `http://127.0.0.1:5000`.
