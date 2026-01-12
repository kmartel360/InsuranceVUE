# Build script for frontend Docker image (PowerShell)

# Set your Docker Hub username
$DOCKERHUB_USERNAME = "your-dockerhub-username"

# Build arguments
$API_URL = "https://api.kmartel.com"

Write-Host "Building frontend Docker image..." -ForegroundColor Cyan
Write-Host "API URL: $API_URL" -ForegroundColor Yellow

# Build the image
docker build `
  --build-arg VITE_API_BASE_URL=$API_URL `
  -t "${DOCKERHUB_USERNAME}/insurance_frontend:latest" `
  -f Dockerfile `
  .

if ($LASTEXITCODE -eq 0) {
  Write-Host "`n✅ Build successful!" -ForegroundColor Green
  Write-Host "`nTo push to Docker Hub:" -ForegroundColor Cyan
  Write-Host "  docker push ${DOCKERHUB_USERNAME}/insurance_frontend:latest" -ForegroundColor White
  Write-Host "`nTo run locally:" -ForegroundColor Cyan
  Write-Host "  docker run -d -p 8080:80 ${DOCKERHUB_USERNAME}/insurance_frontend:latest" -ForegroundColor White
} else {
  Write-Host "`n❌ Build failed!" -ForegroundColor Red
  exit 1
}
