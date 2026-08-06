# Frontend Docker Build Instructions

## Building the Docker Image

The frontend Docker image **MUST** be built with the `VITE_API_BASE_URL` build argument to point to your production API.

### Local Build

**PowerShell:**

```powershell
cd frontend-new
docker build --build-arg VITE_API_BASE_URL=https://api.kmartel.com -t yourusername/insurance_frontend:latest .
docker push yourusername/insurance_frontend:latest
```

**Or use the build script:**

```powershell
cd frontend-new
.\build-docker.ps1
```

### GitHub Actions

The workflows are already configured to use the correct API URL:

- `.github/workflows/docker-publish.yml` - Automatic builds on push
- `.github/workflows/manual-build.yml` - Manual trigger

Both will build with `VITE_API_BASE_URL=https://api.kmartel.com`

## Environment Variables

The frontend uses these environment variables at **build time**:

- `VITE_API_BASE_URL` - Base URL for API calls (e.g., `https://api.kmartel.com`)

**Important:** Vite bundles these values at build time, so changing environment variables requires rebuilding the image.

## Deployment

After building with the correct API URL, deploy to Unraid:

```bash
docker run -d \
  --name insurance-frontend \
  --network insurance-net \
  -p 8080:80 \
  --restart unless-stopped \
  yourusername/insurance_frontend:latest
```

## Troubleshooting

If the frontend is still calling the wrong API URL:

1. Check the browser Network tab to see what URL it's calling
2. Verify the image was built with `--build-arg VITE_API_BASE_URL=https://api.kmartel.com`
3. Rebuild and redeploy the image

## Architecture

```
User Browser
    ↓
https://insurance.kmartel.com (Frontend - Static files via nginx)
    ↓
https://api.kmartel.com (Backend - Flask API via Gunicorn)
    ↓
PostgreSQL Database (Port 6332)
```

Both domains should point to your Unraid server through Cloudflare Tunnel or reverse proxy.
