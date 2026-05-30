#!/bin/sh
# Inject runtime environment variables into a config.js served by nginx.
# This lets you pass VITE_GOOGLE_MAPS_KEY (and future keys) as a Docker
# runtime env var instead of baking them in at image build time.

cat > /usr/share/nginx/html/config.js <<EOF
window.APP_CONFIG = {
  GOOGLE_MAPS_KEY: "${VITE_GOOGLE_MAPS_KEY:-}"
};
EOF

exec nginx -g "daemon off;"
