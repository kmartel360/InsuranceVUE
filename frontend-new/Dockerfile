# Frontend Dockerfile
FROM node:20-alpine AS builder

WORKDIR /app

# Build argument for API URL
ARG VITE_API_BASE_URL=https://api.kmartel.com
ENV VITE_API_BASE_URL=$VITE_API_BASE_URL

# Copy package files
COPY package*.json ./

# Copy the build-icons script and iconify plugin files needed for postinstall
COPY src/plugins/iconify ./src/plugins/iconify

# Install dependencies (this will run postinstall)
RUN npm install --legacy-peer-deps

# Copy rest of source code
COPY . .

# Build for production with the API URL
RUN npm run build

# Production stage with nginx
FROM nginx:alpine

# Copy built assets from builder
COPY --from=builder /app/dist /usr/share/nginx/html

# Copy nginx configuration
COPY nginx-frontend.conf /etc/nginx/conf.d/default.conf

# Expose port
EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
