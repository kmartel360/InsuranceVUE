# Active Context

## Current focus

- Keep backend API docs accessible at `/apidocs` (Swagger UI).
- Reduce frontend/backend contract drift by documenting:
  - endpoints used by the frontend
  - required headers
  - known error shapes

## Known fragility

- Presence of both `flasgger` and `APIFairy` in dependencies can cause confusion; the project currently uses APIFairy.
