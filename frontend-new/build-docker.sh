#!/bin/bash
# Build script for frontend Docker image

# Set your Docker Hub username
DOCKERHUB_USERNAME="your-dockerhub-username"

# Build arguments
API_URL="https://api.kmartel.com"

echo "Building frontend Docker image..."
echo "API URL: $API_URL"

# Build the image
docker build \
  --build-arg VITE_API_BASE_URL=$API_URL \
  -t $DOCKERHUB_USERNAME/insurance_frontend:latest \
  -f Dockerfile \
  .

if [ $? -eq 0 ]; then
  echo "✅ Build successful!"
  echo ""
  echo "To push to Docker Hub:"
  echo "  docker push $DOCKERHUB_USERNAME/insurance_frontend:latest"
  echo ""
  echo "To run locally:"
  echo "  docker run -d -p 8080:80 $DOCKERHUB_USERNAME/insurance_frontend:latest"
else
  echo "❌ Build failed!"
  exit 1
fi
