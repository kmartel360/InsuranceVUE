# System Patterns

## API Validation Standards ⚠️ CRITICAL

**Always use Marshmallow schemas for ALL request/response validation. NEVER write manual validation code.**

Complete guidelines: [API_DEVELOPMENT_STANDARDS.md](../docs/API_DEVELOPMENT_STANDARDS.md)

### Pattern

```python
# 1. Define in schemas.py
class RequestSchema(Schema):
    field = fields.String(required=True)
    nested = fields.Nested(NestedSchema, allow_none=True)

# 2. Use in endpoint
from marshmallow import ValidationError

@api_bp.route('/endpoint', methods=['POST'])
def endpoint():
    try:
        data = schema.load(request.get_json())
    except ValidationError as err:
        return jsonify({'error': 'Validation failed', 'details': err.messages}), 422
```

### Anti-patterns to avoid

- ❌ `if not data: return error` → Use `required=True`
- ❌ `if field not in ['a','b']: return error` → Use `validate.OneOf()`
- ❌ `if isinstance(x, int)` → Use `fields.Integer()`
- ❌ Manual nested validation → Use `fields.Nested()`

## API base paths

- REST API: `/api/*`
- Auth: `/auth/*`

## Authentication (frontend expectation)

- Frontend sends `Authorization: Bearer <token>` if `auth_token` exists in localStorage.
- Backend auth middleware loads user from JWT on each request (see `app/__init__.py` and `app/auth.py`).

## Audit operator header

- Frontend sends `X-Operator: <string>` (see `frontend-new/src/services/api.js`).
- Backend uses `app/utils/audit.py:get_operator()` to resolve operator from `X-Operator`, `X-User`, or `g.current_user.email`.

## Optimistic locking

- Backend provides helpers in `app/utils/optimistic_locking.py`.
- On version mismatch, backend should return **409** with payload:
  - `error: 'Version conflict'`
  - `message`
  - `current_version`
  - `provided_version`
- Frontend maps 409 into a `VERSION_CONFLICT` error in Axios interceptor.

## API docs (APIFairy)

- Swagger UI path: `/apidocs`
- OpenAPI JSON: `/apispec.json`

## Error shape conventions

Not fully standardized yet. Prefer:

- `{'error': '<human label>', 'message': '<details>'}` for client-facing errors.
- Include structured fields for conflict/validation when relevant.
