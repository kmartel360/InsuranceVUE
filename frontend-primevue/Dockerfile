# PrimeVue Frontend Dockerfile
FROM node:26-alpine AS builder

WORKDIR /app

# Build arguments injected at build time into the Vite bundle.
# Leave VITE_API_BASE_URL empty so the frontend uses same-origin relative /api
# proxied by nginx to BACKEND_UPSTREAM.
ARG VITE_API_BASE_URL=
ENV VITE_API_BASE_URL=$VITE_API_BASE_URL

ARG VITE_GOOGLE_MAPS_KEY
ENV VITE_GOOGLE_MAPS_KEY=$VITE_GOOGLE_MAPS_KEY

# Install pnpm directly (Corepack is no longer bundled in Node 25+)
RUN npm install -g pnpm@11.7.0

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

# Copy nginx template (rendered at container startup with BACKEND_UPSTREAM & DNS resolver)
RUN rm -f /etc/nginx/conf.d/default.conf
COPY nginx.conf /etc/nginx/conf.d/default.conf.template

# Entrypoint writes runtime env vars into /config.js before nginx starts
COPY docker-entrypoint.sh /docker-entrypoint.sh
RUN chmod +x /docker-entrypoint.sh

EXPOSE 80

ENTRYPOINT ["/docker-entrypoint.sh"]
