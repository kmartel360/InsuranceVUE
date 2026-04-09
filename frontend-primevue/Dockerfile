# PrimeVue Frontend Dockerfile
FROM node:22-alpine AS builder

WORKDIR /app

# Enable corepack so pnpm is available without a separate install step
RUN corepack enable

# Build argument for API URL - injected at build time into the Vite bundle
ARG VITE_API_BASE_URL=https://api.kmartel.com
ENV VITE_API_BASE_URL=$VITE_API_BASE_URL

# Copy package files and install dependencies
COPY package.json pnpm-lock.yaml ./
RUN pnpm install --frozen-lockfile

# Copy source and build
COPY . .
RUN pnpm run build

# Production stage with nginx
FROM nginx:alpine

# Copy built assets from builder
COPY --from=builder /app/dist /usr/share/nginx/html

# Copy nginx configuration
COPY nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
