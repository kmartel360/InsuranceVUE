# PrimeVue Frontend Dockerfile
FROM node:24-alpine AS builder

WORKDIR /app

# Build arguments injected at build time into the Vite bundle
ARG VITE_API_BASE_URL=https://api.kmartel.com
ENV VITE_API_BASE_URL=$VITE_API_BASE_URL

ARG VITE_GOOGLE_MAPS_KEY
ENV VITE_GOOGLE_MAPS_KEY=$VITE_GOOGLE_MAPS_KEY

# Enable pnpm via corepack (required for catalog: protocol in package.json)
RUN corepack enable && corepack prepare pnpm@latest --activate

# Copy package files and workspace config, then install dependencies
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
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

# Entrypoint writes runtime env vars into /config.js before nginx starts
COPY docker-entrypoint.sh /docker-entrypoint.sh
RUN chmod +x /docker-entrypoint.sh

EXPOSE 80

ENTRYPOINT ["/docker-entrypoint.sh"]
