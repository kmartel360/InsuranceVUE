# Authentication Audit Summary

## Executive Summary

**Date:** 2024
**Status:** 🔴 CRITICAL - 61 of 79 backend endpoints lack authentication

### Key Findings

- **Backend Endpoints:** 79 total
  - ✅ With Authentication: 18 (23%)
  - 🔴 Without Authentication: 61 (77%)

- **Frontend Routes:** 21 total
  - ✅ Global Navigation Guard: ACTIVE
  - ⚠️ Route-Level Protection: NOT USED (relies on global guard)

- **API Calls:** 14 identified in Vue views
  - ✅ Using API Service: 4
  - ⚠️ Raw axios calls: 10

---

## Backend Authentication Status

### Files WITH Authentication (5 files, 18 endpoints)

#### ✅ contact.py (5/5 endpoints protected)

- GET /contacts
- GET /contacts/<int:id>
- POST /contacts
- PUT /contacts/<int:id>
- DELETE /contacts/<int:id>

#### ⚠️ budget.py (3/8 endpoints protected)

- ✅ PUT /budgets/<int:id>
- ✅ POST /budgets/copy-year
- ✅ GET /budgets/projection/<int:year>
- 🔴 GET /budgets - **UNPROTECTED**
- 🔴 GET /budgets/<int:id> - **UNPROTECTED**
- 🔴 POST /budgets - **UNPROTECTED**
- 🔴 PUT /budgets/<int:id>/monthly/<int:month> - **UNPROTECTED**
- 🔴 DELETE /budgets/<int:id> - **UNPROTECTED**

#### ⚠️ home_office_expense.py (3/6 endpoints protected)

- ✅ GET /home-office-expenses
- ✅ POST /home-office-expenses
- ✅ PUT /home-office-expenses/<int:id>
- 🔴 GET /home-office-expenses/<int:id> - **UNPROTECTED**
- 🔴 GET /home-office-expenses/by-year/<int:year> - **UNPROTECTED**
- 🔴 DELETE /home-office-expenses/<int:id> - **UNPROTECTED**

#### ✅ tax_profile.py (3/3 endpoints protected)

- GET /tax-profiles
- POST /tax-profiles
- DELETE /tax-profiles/<int:profile_id>

#### ⚠️ vehicle_expense.py (4/6 endpoints protected)

- ✅ GET /vehicle-expenses
- ✅ POST /vehicle-expenses
- ✅ PUT /vehicle-expenses/<int:id>
- ✅ POST /vehicle-expenses/<int:id>/calculate-cca
- 🔴 GET /vehicle-expenses/<int:id> - **UNPROTECTED**
- 🔴 DELETE /vehicle-expenses/<int:id> - **UNPROTECTED**

### Files WITHOUT Authentication (10 files, 61 endpoints)

#### 🔴 analytics.py (0/2 protected) - CRITICAL

- GET /analytics/book-of-business
- GET /analytics/earnings

#### 🔴 client.py (0/8 protected) - CRITICAL

- GET /clients
- GET /clients/<customer_code>
- POST /clients
- PUT /clients/<customer_code>
- DELETE /clients/<customer_code>
- GET /clients/<customer_code>/todos
- POST /clients/<customer_code>/policies
- POST /clients/<customer_code>/merge/<other_code>

#### 🔴 commercial_coverage.py (0/5 protected) - CRITICAL

- GET /commercial-coverages/<int:id>
- GET /policies/<int:policy_id>/commercial-coverage
- POST/PUT /policies/<int:policy_id>/commercial-coverage
- DELETE /policies/<int:policy_id>/commercial-coverage
- GET /commercial-coverages

#### 🔴 dashboard.py (0/1 protected) - CRITICAL

- GET /dashboard/stats

#### 🔴 insurance_company.py (0/5 protected) - CRITICAL

- GET /insurance-companies
- GET /insurance-companies/<int:id>
- POST /insurance-companies
- PUT /insurance-companies/<int:id>
- DELETE /insurance-companies/<int:id>

#### 🔴 policy.py (0/6 protected) - CRITICAL

- GET /policies
- GET /policies/<int:id>
- POST /policies
- PUT /policies/<int:id>
- DELETE /policies/<int:id>
- POST /policies/<int:id>/actions

#### 🔴 policy_event.py (0/5 protected) - CRITICAL

- GET /policy-events
- GET /policy-events/<int:id>
- POST /policy-events
- PUT /policy-events/<int:id>
- DELETE /policy-events/<int:id>

#### 🔴 policy_type.py (0/5 protected) - CRITICAL

- GET /policy-types
- GET /policy-types/<int:id>
- POST /policy-types
- PUT /policy-types/<int:id>
- DELETE /policy-types/<int:id>

#### 🔴 tax.py (0/1 protected) - CRITICAL

- GET /tax-categories

#### 🔴 todo.py (0/5 protected) - CRITICAL

- GET /todos
- GET /todos/<int:id>
- POST /todos
- PUT /todos/<int:id>
- DELETE /todos/<int:id>

#### 🔴 user.py (0/8 protected) - CRITICAL

- GET /users/me
- PUT /users/me
- GET /users
- GET /users/<int:id>
- POST /users
- PUT /users/<int:id>
- DELETE /users/<int:id>
- POST /users/me/change-password

---

## Frontend Authentication Status

### Current Implementation

**Global Navigation Guard:** ✅ ACTIVE

```javascript
router.beforeEach((to, from, next) => {
  const token = localStorage.getItem("auth_token");
  const publicPages = ["/login", "/register"];
  const authRequired = !publicPages.includes(to.path);

  if (authRequired && !token) {
    return next("/login");
  }

  if (!authRequired && token) {
    return next("/");
  }

  next();
});
```

**Route Protection:** ⚠️ RELIES ON GLOBAL GUARD ONLY

All routes default to protected except:

- `/login`
- `/register`

### Routes Protected by Global Guard (19 routes)

- `/` (dashboard)
- `/clients`
- `/clients/:customerCode`
- `/policies`
- `/policies/:policyId/commercial-coverage`
- `/todos`
- `/contacts`
- `/certificates`
- `/insurance-companies`
- `/insurance-companies/:id`
- `/budget`
- `/renewals`
- `/analytics/book-of-business`
- `/analytics/earnings`
- `/tax-estimator`
- `/account-settings`
- `/register` (public but redirects if logged in)
- `/forgot-password` (public)
- `/:pathMatch(.*)*` (catch-all)

### API Calls in Views

**Files with raw axios calls (should use API services):**

1. contacts.vue - GET/POST /api/contacts
2. insurance-companies.vue - GET/POST /api/insurance-companies
3. renewals.vue - GET /api/policy-types
4. AccountSettingsAccount.vue - GET/PUT /api/users/me
5. AccountSettingsSecurity.vue - POST /api/users/me/change-password
6. book-of-business.vue - GET /api/analytics/book-of-business
7. earnings.vue - GET /api/analytics/earnings

**Files using API services (good):**

- budget.vue - uses budgetApi service

---

## Security Configuration

### Backend JWT Configuration

- **Secret Key:** Environment variable `SECRET_KEY`
- **Algorithm:** HS256
- **Token Expiry:** 24 hours
- **Token Storage:** Frontend localStorage

### CORS Configuration

- **Allowed Origins:** Production domains configured
- **Allowed Methods:** GET, POST, PUT, DELETE, OPTIONS
- **Allowed Headers:** Content-Type, Authorization, x-operator, X-Operator

### Password Security

- **Hashing:** Argon2-cffi
- **Algorithm:** argon2id (secure against GPU/side-channel attacks)

---

## Critical Risks

### 🔴 HIGH RISK - Direct API Access

**Issue:** 61 backend endpoints have NO authentication checks

**Attack Vector:**

1. Attacker opens browser developer tools
2. Finds API base URL: `https://api.kmartel.com`
3. Makes direct API calls bypassing frontend auth:
   ```bash
   curl https://api.kmartel.com/api/clients
   curl https://api.kmartel.com/api/policies
   curl -X DELETE https://api.kmartel.com/api/clients/ABC123
   ```

**Impact:**

- ✅ Full read access to all client data, policies, budgets, analytics
- ✅ Full write access to create/modify/delete records
- ✅ No audit trail (requests don't require authentication)
- ✅ Data breach risk
- ✅ Regulatory compliance violations (GDPR, PIPEDA)

### ⚠️ MEDIUM RISK - Frontend-Only Protection

**Issue:** Frontend navigation guard can be bypassed

**Reality Check:**

- Frontend auth only prevents UI navigation
- Does NOT prevent direct HTTP requests to API
- Any tool (Postman, curl, Python requests) can access unprotected endpoints

### ⚠️ MEDIUM RISK - Inconsistent Auth Patterns

**Issue:** Some endpoints have auth, others don't

**Problems:**

- Confusion for developers
- Easy to forget auth on new endpoints
- Maintenance burden

---

## Recommendations

### Phase 1: Immediate Critical Fixes (Priority: URGENT)

#### 1. Add Global Auth Middleware (RECOMMENDED)

**File:** `app/__init__.py` or `app/extensions.py`

```python
from flask import request, g, jsonify
from functools import wraps
import jwt

PUBLIC_ENDPOINTS = [
    '/auth/login',
    '/auth/register',
    '/auth/forgot-password',
    '/auth/reset-password',
    '/health',
]

@app.before_request
def authenticate_request():
    """Global authentication check for all API requests"""
    # Skip auth for public endpoints
    if request.path in PUBLIC_ENDPOINTS:
        return None

    # Skip auth for OPTIONS requests (CORS preflight)
    if request.method == 'OPTIONS':
        return None

    # Check for Authorization header
    auth_header = request.headers.get('Authorization')
    if not auth_header or not auth_header.startswith('Bearer '):
        return jsonify({'error': 'Authentication required'}), 401

    token = auth_header.split(' ')[1]
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        g.current_user_id = payload['user_id']
        g.current_user_email = payload['email']
        return None
    except jwt.ExpiredSignatureError:
        return jsonify({'error': 'Token expired'}), 401
    except jwt.InvalidTokenError:
        return jsonify({'error': 'Invalid token'}), 401
```

**Benefits:**

- ✅ Protects ALL endpoints by default
- ✅ Explicit whitelist for public endpoints
- ✅ Prevents forgetting auth on new endpoints
- ✅ Centralized auth logic

#### 2. OR: Add `require_auth()` to All Unprotected Endpoints

**Effort:** HIGH (61 endpoints × 2-3 lines each)

**Template to add to each endpoint:**

```python
def require_auth():
    """Check if user is authenticated"""
    user_id = getattr(g, 'current_user_id', None)
    if not user_id:
        return jsonify({'error': 'Authentication required'}), 401
    return None

@api_bp.route('/endpoint', methods=['GET'])
def get_endpoint():
    auth_error = require_auth()
    if auth_error:
        return auth_error

    # ... rest of endpoint logic
```

### Phase 2: Frontend Hardening (Priority: HIGH)

#### 1. Convert Raw Axios to API Services

**Create API service files for:**

- `src/services/clientApi.js`
- `src/services/policyApi.js`
- `src/services/analyticsApi.js`
- `src/services/insuranceCompanyApi.js`
- `src/services/userApi.js`

**Benefits:**

- ✅ Centralized API call logic
- ✅ Consistent error handling
- ✅ Easier to add request/response interceptors
- ✅ Better testability

#### 2. Add Route-Level Meta Tags (OPTIONAL)

While the global guard works, explicit meta tags improve clarity:

```javascript
{
  path: '/clients',
  component: ClientsView,
  meta: { requiresAuth: true }
}
```

### Phase 3: Security Best Practices (Priority: MEDIUM)

#### 1. Token Refresh Mechanism

**Current:** Tokens expire after 24 hours, forcing re-login

**Improvement:** Add refresh token endpoint

```python
@auth_bp.route('/refresh', methods=['POST'])
def refresh_token():
    # Validate existing token
    # Issue new token with extended expiry
    pass
```

#### 2. Audit Logging

**Current:** X-Operator header for audit trails

**Verify:**

- All write operations log operator
- Audit logs are immutable
- Regular audit log review process

#### 3. Rate Limiting

**Add:** Flask-Limiter to prevent brute force attacks

```python
from flask_limiter import Limiter

limiter = Limiter(
    app,
    key_func=lambda: request.headers.get('X-Real-IP', request.remote_addr)
)

@auth_bp.route('/login', methods=['POST'])
@limiter.limit("5 per minute")
def login():
    # ... login logic
```

#### 4. Security Headers

Add to `app/extensions.py`:

```python
@app.after_request
def set_security_headers(response):
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['X-Frame-Options'] = 'DENY'
    response.headers['X-XSS-Protection'] = '1; mode=block'
    response.headers['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains'
    return response
```

---

## Testing Plan

### 1. Test Unauthenticated Access

```bash
# Should return 401 Unauthorized
curl https://api.kmartel.com/api/clients
curl https://api.kmartel.com/api/policies
curl https://api.kmartel.com/api/dashboard/stats
```

### 2. Test Authenticated Access

```bash
# Login to get token
TOKEN=$(curl -X POST https://api.kmartel.com/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"user@example.com","password":"password"}' \
  | jq -r '.access_token')

# Should return 200 OK with data
curl https://api.kmartel.com/api/clients \
  -H "Authorization: Bearer $TOKEN"
```

### 3. Test Token Expiry

```bash
# Use expired token - should return 401
curl https://api.kmartel.com/api/clients \
  -H "Authorization: Bearer <expired_token>"
```

### 4. Test Public Endpoints

```bash
# Should work without token
curl https://api.kmartel.com/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"test@example.com","password":"pass"}'
```

---

## Implementation Priority

1. **CRITICAL (Do First):** Add global auth middleware OR add require_auth() to all 61 endpoints
2. **HIGH:** Test all endpoints with/without auth
3. **HIGH:** Convert raw axios calls to API services
4. **MEDIUM:** Add token refresh mechanism
5. **MEDIUM:** Add rate limiting to login endpoint
6. **LOW:** Add security headers
7. **LOW:** Add route-level meta tags (optional)

---

## Compliance Notes

### GDPR/PIPEDA Implications

- **Current State:** Personal data exposed via unprotected API endpoints
- **Risk:** Data breach, unauthorized access, regulatory fines
- **Required:** All endpoints accessing personal data MUST have authentication

### Audit Requirements

- All data access must be logged with user identity
- Unprotected endpoints cannot log who accessed data
- Required for SOC 2, ISO 27001 compliance

---

## Appendix: Files Modified During Audit

### Audit Scripts Created

- `audit_backend_auth.py` - Scans all backend endpoints for auth
- `audit_frontend_auth.py` - Scans frontend routes and API calls
- `AUTH_AUDIT_SUMMARY.md` - This comprehensive report

### Recent Security Improvements (Completed)

- ✅ Added global axios interceptor in `frontend-new/src/main.js`
- ✅ Fixed contact.py with require_auth() checks
- ✅ Added JWT token generation in auth.py
- ✅ Implemented Argon2 password hashing

### Still Required (Pending)

- 🔴 Add authentication to 61 unprotected endpoints
- ⚠️ Convert 10 raw axios calls to API services
- ⚠️ Add token refresh mechanism
- ⚠️ Add rate limiting
