#!/bin/sh
set -eu

# Inject runtime environment variables into a config.js served by nginx.
# This lets you pass VITE_GOOGLE_MAPS_KEY (and future keys) as a Docker
# runtime env var instead of baking them in at image build time.
cat > /usr/share/nginx/html/config.js <<EOF
window.APP_CONFIG = {
  GOOGLE_MAPS_KEY: "${VITE_GOOGLE_MAPS_KEY:-}"
};
EOF

# Render same-origin reverse-proxy upstream and container DNS resolver into nginx config.
# Default targets Docker Compose service `backend:5000`; override via BACKEND_UPSTREAM
# (e.g. http://insurance_backend:5000 or http://192.168.0.19:5000 on Unraid).
BACKEND_UPSTREAM="$(printf '%s' "${BACKEND_UPSTREAM:-http://backend:5000}" | sed 's:/*$::')"
NGINX_RESOLVER="${NGINX_RESOLVER:-$(awk '/^nameserver[[:space:]]+/{print $2; exit}' /etc/resolv.conf 2>/dev/null || true)}"
if [ -z "$NGINX_RESOLVER" ]; then
  NGINX_RESOLVER="127.0.0.11"
fi
case "$NGINX_RESOLVER" in
  *:*) NGINX_RESOLVER="[$NGINX_RESOLVER]" ;;
esac

sed \
  -e "s|__BACKEND_UPSTREAM__|${BACKEND_UPSTREAM}|g" \
  -e "s|__NGINX_RESOLVER__|${NGINX_RESOLVER}|g" \
  /etc/nginx/conf.d/default.conf.template > /etc/nginx/conf.d/default.conf

exec nginx -g "daemon off;"
