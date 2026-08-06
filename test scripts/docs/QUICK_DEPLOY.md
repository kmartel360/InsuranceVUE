# Quick Deployment Guide

## Current Status

✓ Backend is working correctly on production (192.168.0.19:5000)
✓ All API endpoints tested and passing
✓ CORS configured correctly
✓ Authentication working

## Issue

❌ Frontend in production doesn't have axios interceptor (not sending auth tokens)

## Solution

Deploy updated frontend with global axios interceptor

## Deployment Commands

### Option 1: Quick Update (Recommended)

```powershell
# Build and push both images
cd "D:\Insurance Client Management"
.\build-and-push.ps1
```

Then SSH to Unraid and run:

```bash
ssh root@192.168.0.19
bash update-containers.sh
```

### Option 2: Frontend Only

```powershell
# Build frontend
docker build -t kmartel41/insurance-frontend:latest `
  --build-arg VITE_API_BASE_URL=https://api.kmartel.com `
  ./frontend-new

# Push to Docker Hub
docker push kmartel41/insurance-frontend:latest
```

Then on Unraid:

```bash
docker stop insurance_frontend
docker rm insurance_frontend
docker pull kmartel41/insurance-frontend:latest
docker run -d \
  --name insurance_frontend \
  --network bridge \
  -p 8080:80 \
  --restart unless-stopped \
  kmartel41/insurance-frontend:latest
```

## Files That Were Fixed

### Frontend (src/main.js)

- Added global axios interceptor to inject auth tokens
- Adds Authorization: Bearer <token> to all requests
- Adds X-Operator header from localStorage

### Frontend (src/views/pages/budget.vue)

- Changed from raw axios to budgetApi.getAll()

### Backend (app/api/dashboard.py)

- Fixed statement_month query (was using EXTRACT on VARCHAR)

### Backend (app/extensions.py)

- Already has correct CORS config with X-Operator header

## Post-Deployment Checklist

- [ ] Login at https://insurance.kmartel.com/login
- [ ] Dashboard loads without errors
- [ ] Budget page shows data (not "filter is not a function")
- [ ] Analytics pages show data
- [ ] No CORS errors in console
- [ ] Policy actions work
- [ ] Forgot password link works

## Rollback (if needed)

```bash
# On Unraid
docker stop insurance_frontend
docker rm insurance_frontend
docker run -d --name insurance_frontend --network bridge -p 8080:80 \
  --restart unless-stopped kmartel41/insurance-frontend:previous-tag
```
