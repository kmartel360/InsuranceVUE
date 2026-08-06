#!/bin/bash
# Update Insurance Management Containers on Unraid
# Run this script on the Unraid server

set -e

echo "=== Updating Insurance Management Containers ==="
echo ""

# Configuration
DOCKER_USERNAME="kmartel41"
BACKEND_IMAGE="${DOCKER_USERNAME}/insurance-backend:latest"
FRONTEND_IMAGE="${DOCKER_USERNAME}/insurance-frontend:latest"
# Load these from environment or a local .env file — never hardcode credentials here
: "${DATABASE_URL:?DATABASE_URL must be set}"
: "${SECRET_KEY:?SECRET_KEY must be set}"
: "${JWT_SECRET_KEY:?JWT_SECRET_KEY must be set}"

# Stop and remove existing containers
echo "Stopping existing containers..."
docker stop insurance_backend insurance_frontend 2>/dev/null || true
docker rm insurance_backend insurance_frontend 2>/dev/null || true
echo "✓ Containers stopped and removed"
echo ""

# Pull latest images
echo "Pulling latest images..."
docker pull $BACKEND_IMAGE
docker pull $FRONTEND_IMAGE
echo "✓ Images pulled successfully"
echo ""

# Start backend container
echo "Starting backend container..."
docker run -d \
  --name insurance_backend \
  --network bridge \
  -p 5000:5000 \
  -e DATABASE_URL="$DATABASE_URL" \
  -e SECRET_KEY="$SECRET_KEY" \
  -e JWT_SECRET_KEY="$JWT_SECRET_KEY" \
  -e FLASK_ENV=production \
  -e CORS_ORIGINS="https://insurance.kmartel.com,https://api.kmartel.com,http://localhost:5173" \
  --restart unless-stopped \
  $BACKEND_IMAGE

if [ $? -eq 0 ]; then
    echo "✓ Backend container started"
else
    echo "✗ Backend container failed to start"
    docker logs insurance_backend
    exit 1
fi
echo ""

# Wait for backend to be ready
echo "Waiting for backend to be ready..."
sleep 5

# Check backend health
if curl -f http://localhost:5000/api/health 2>/dev/null; then
    echo "✓ Backend is healthy"
else
    echo "⚠ Backend health check failed (this may be normal if no health endpoint)"
fi
echo ""

# Start frontend container
echo "Starting frontend container..."
docker run -d \
  --name insurance_frontend \
  --network bridge \
  -p 8080:80 \
  --restart unless-stopped \
  $FRONTEND_IMAGE

if [ $? -eq 0 ]; then
    echo "✓ Frontend container started"
else
    echo "✗ Frontend container failed to start"
    docker logs insurance_frontend
    exit 1
fi
echo ""

# Show container status
echo "=== Container Status ==="
docker ps --filter "name=insurance" --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"
echo ""

# Show recent logs
echo "=== Recent Backend Logs ==="
docker logs --tail 20 insurance_backend
echo ""

echo "=== Deployment Complete ==="
echo ""
echo "Access the application at:"
echo "  Frontend: https://insurance.kmartel.com"
echo "  Backend API: https://api.kmartel.com"
echo ""
echo "Verify deployment:"
echo "  1. Check login works"
echo "  2. Check dashboard loads"
echo "  3. Check browser console for errors"
echo ""
echo "To view logs:"
echo "  docker logs -f insurance_backend"
echo "  docker logs -f insurance_frontend"
