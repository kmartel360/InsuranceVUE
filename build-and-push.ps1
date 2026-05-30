# Build and Push Docker Images
# Run this script from the project root directory

Write-Host "=== Building Insurance Management Docker Images ===" -ForegroundColor Cyan
Write-Host ""

# Configuration
$DOCKER_USERNAME = "kmartel41"
$BACKEND_IMAGE = "$DOCKER_USERNAME/insurance-backend"
$FRONTEND_IMAGE = "$DOCKER_USERNAME/insurance-frontend"
$TAG = "latest"
$API_BASE_URL = "https://api.kmartel.com"

# Read Google Maps key — set VITE_GOOGLE_MAPS_KEY in your environment before running
$GOOGLE_MAPS_KEY = $env:VITE_GOOGLE_MAPS_KEY
if (-not $GOOGLE_MAPS_KEY) {
    Write-Host "⚠ VITE_GOOGLE_MAPS_KEY not set — address autocomplete will be disabled in the build" -ForegroundColor Yellow
}

# Check if logged in to Docker Hub
Write-Host "Checking Docker Hub login..." -ForegroundColor Yellow
docker info | Select-String "Username" | Out-Null
if ($LASTEXITCODE -ne 0) {
    Write-Host "Please login to Docker Hub first:" -ForegroundColor Red
    Write-Host "  docker login" -ForegroundColor White
    exit 1
}

Write-Host "✓ Docker Hub logged in" -ForegroundColor Green
Write-Host ""

# Build Backend
Write-Host "=== Building Backend Image ===" -ForegroundColor Cyan
Write-Host "Image: ${BACKEND_IMAGE}:${TAG}" -ForegroundColor White
docker build -t "${BACKEND_IMAGE}:${TAG}" .
if ($LASTEXITCODE -ne 0) {
    Write-Host "✗ Backend build failed" -ForegroundColor Red
    exit 1
}
Write-Host "✓ Backend image built successfully" -ForegroundColor Green
Write-Host ""

# Build Frontend
Write-Host "=== Building Frontend Image ===" -ForegroundColor Cyan
Write-Host "Image: ${FRONTEND_IMAGE}:${TAG}" -ForegroundColor White
Write-Host "API Base URL: $API_BASE_URL" -ForegroundColor White
docker build -t "${FRONTEND_IMAGE}:${TAG}" `
    --build-arg VITE_API_BASE_URL=$API_BASE_URL `
    --build-arg VITE_GOOGLE_MAPS_KEY=$GOOGLE_MAPS_KEY `
    ./frontend-primevue
if ($LASTEXITCODE -ne 0) {
    Write-Host "✗ Frontend build failed" -ForegroundColor Red
    exit 1
}
Write-Host "✓ Frontend image built successfully" -ForegroundColor Green
Write-Host ""

# Push Backend
Write-Host "=== Pushing Backend Image ===" -ForegroundColor Cyan
docker push "${BACKEND_IMAGE}:${TAG}"
if ($LASTEXITCODE -ne 0) {
    Write-Host "✗ Backend push failed" -ForegroundColor Red
    exit 1
}
Write-Host "✓ Backend image pushed successfully" -ForegroundColor Green
Write-Host ""

# Push Frontend
Write-Host "=== Pushing Frontend Image ===" -ForegroundColor Cyan
docker push "${FRONTEND_IMAGE}:${TAG}"
if ($LASTEXITCODE -ne 0) {
    Write-Host "✗ Frontend push failed" -ForegroundColor Red
    exit 1
}
Write-Host "✓ Frontend image pushed successfully" -ForegroundColor Green
Write-Host ""

Write-Host "=== Build and Push Complete ===" -ForegroundColor Green
Write-Host ""
Write-Host "Next steps:" -ForegroundColor Yellow
Write-Host "1. SSH to Unraid: ssh root@192.168.0.19" -ForegroundColor White
Write-Host "2. Run the update script on Unraid" -ForegroundColor White
Write-Host "3. Verify deployment at https://insurance.kmartel.com" -ForegroundColor White
