# frontend-rust

Vue 3 + PrimeVue frontend targeting the **Rust/Axum** backend on port 5001.

Zero source-code duplication — this directory contains only a Vite config and a
`package.json`. All source files come from `../frontend-primevue/src/`.

## Usage

```powershell
# In one terminal — start the Rust backend
cd backend-rust
cargo run

# In another terminal — start the Vue frontend (port 5175)
cd frontend-rust
npm run dev
# or: cd frontend-primevue && npx vite --config ../frontend-rust/vite.config.ts --port 5175
```

Open http://localhost:5175 — all `/api/*` requests proxy to `http://127.0.0.1:5001`.

## How it works

Scripts in `package.json` change directory into `frontend-primevue/` and pass
`--config ../frontend-rust/vite.config.ts`. Vite then:

1. Uses `frontend-primevue/` as the project root (`index.html`, `src/`, etc.)
2. Applies the config from this directory (port 5175, proxy to :5001, `outDir: ../frontend-rust/dist`)

The single shared `api.ts` file (`frontend-primevue/src/services/api.ts`) uses
relative `/api` paths so both Vite proxies work transparently — no env-var changes
needed.

## Building

```powershell
npm run build   # outputs to frontend-rust/dist/
```

Deploy `dist/` behind nginx (or any static host) and point nginx to the Rust backend.
