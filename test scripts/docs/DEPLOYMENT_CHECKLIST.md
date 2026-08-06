# Production Deployment Checklist

**Date**: January 12, 2026

## Issues to Fix

1. ❌ Backend CORS blocking preflight requests (missing Access-Control-Allow-Origin)
2. ❌ Frontend not sending auth tokens (using raw axios)
3. ❌ Dashboard stats endpoint error (EXTRACT on VARCHAR)
4. ❌ Policies actions endpoint 500 errors
5. ❌ Missing X-Operator header in CORS config

## Backend Files to Update

### Critical Files (Authentication & CORS)

- [ ] `app/extensions.py` - CORS configuration with all necessary headers
- [ ] `app/auth.py` - Password utilities + forgot password endpoints
- [ ] `app/utils/password.py` - NEW FILE for password hashing
- [ ] `models.py` - Removed Flask-Security mixins

### API Endpoints

- [ ] `app/api/dashboard.py` - Fixed statement_month query
- [ ] `app/api/user.py` - Updated password functions
- [ ] `app/utils/audit.py` - Removed Flask-Security references

### Dependencies

- [ ] `requirements.txt` - Removed Flask-Security-Too, kept argon2-cffi

## Frontend Files to Update

- [ ] `src/main.js` - Global axios interceptor for auth
- [ ] `src/views/pages/budget.vue` - Use budgetApi instead of raw axios
- [ ] `src/pages/forgot-password.vue` - NEW FILE
- [ ] `src/plugins/router/routes.js` - Forgot password route

## Deployment Steps

### Step 1: Build Docker Images Locally

```powershell
# Build backend
docker build -t kmartel41/insurance-backend:latest .

# Build frontend with API_BASE_URL
docker build -t kmartel41/insurance-frontend:latest `
  --build-arg VITE_API_BASE_URL=https://api.kmartel.com `
  ./frontend-new
```

### Step 2: Push to Docker Hub

```powershell
docker push kmartel41/insurance-backend:latest
docker push kmartel41/insurance-frontend:latest
```

### Step 3: Update Containers on Unraid

```bash
# SSH to Unraid server
ssh root@192.168.0.19

# Stop containers
docker stop insurance_backend insurance_frontend

# Remove old containers
docker rm insurance_backend insurance_frontend

# Pull latest images
docker pull kmartel41/insurance-backend:latest
docker pull kmartel41/insurance-frontend:latest

# Recreate backend container
docker run -d \
  --name insurance_backend \
  --network bridge \
  -p 5000:5000 \
  -e DATABASE_URL=postgresql://insurance_user:adminadmin@192.168.0.19:6332/insurance_db \
  -e SECRET_KEY=your-secret-key-here \
  -e JWT_SECRET_KEY=your-jwt-secret-here \
  --restart unless-stopped \
  kmartel41/insurance-backend:latest

# Recreate frontend container
docker run -d \
  --name insurance_frontend \
  --network bridge \
  -p 8080:80 \
  --restart unless-stopped \
  kmartel41/insurance-frontend:latest
```

### Step 4: Verify Deployment

- [ ] Login works: https://insurance.kmartel.com/login
- [ ] Dashboard loads without errors
- [ ] Budget page loads data
- [ ] Analytics pages load data
- [ ] No CORS errors in console
- [ ] Policy actions work

## CORS Configuration Check

Ensure `app/extensions.py` has:

```python
allowed_origins = [
    'http://localhost:5173',  # Dev
    'http://localhost:8080',  # Local frontend container
    'https://insurance.kmartel.com',  # Production
]

cors = CORS(
    resources={
        r"/api/*": {
            "origins": allowed_origins,
            "methods": ["GET", "POST", "PUT", "DELETE", "OPTIONS"],
            "allow_headers": ["Content-Type", "Authorization", "x-operator", "X-Operator"],
            "expose_headers": ["Content-Type", "Authorization"],
            "supports_credentials": True
        },
        r"/auth/*": {
            "origins": allowed_origins,
            "methods": ["GET", "POST", "OPTIONS"],
            "allow_headers": ["Content-Type", "Authorization", "x-operator", "X-Operator"],
            "expose_headers": ["Content-Type", "Authorization"],
            "supports_credentials": True
        }
    }
)
```

## Verification Tests

### Test 1: Auth Flow

```bash
curl -X POST https://api.kmartel.com/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"kmartel@all-risks.com","password":"adminadmin"}'
```

### Test 2: Dashboard Stats

```bash
curl https://api.kmartel.com/api/dashboard/stats?month=2026-01 \
  -H "Authorization: Bearer <token>"
```

### Test 3: CORS Preflight

```bash
curl -X OPTIONS https://api.kmartel.com/api/clients \
  -H "Origin: https://insurance.kmartel.com" \
  -H "Access-Control-Request-Method: GET" \
  -H "Access-Control-Request-Headers: Authorization,Content-Type"
```

## Rollback Plan

If issues occur:

1. Tag current images: `docker tag kmartel41/insurance-backend:latest kmartel41/insurance-backend:backup`
2. Revert to previous version if available
3. Check logs: `docker logs insurance_backend` and `docker logs insurance_frontend`
