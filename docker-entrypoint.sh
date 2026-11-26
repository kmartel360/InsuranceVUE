#!/bin/bash
set -e

# Set default values
PUID=${PUID:-99}
PGID=${PGID:-100}
UMASK=${UMASK:-000}

echo "Starting with PUID=$PUID, PGID=$PGID, UMASK=$UMASK"

# Set umask for file creation
umask $UMASK

# Set HOME directory for LibreOffice (needs writable home for user profile)
export HOME=/app/instance/.libreoffice_home

# Create necessary directories with proper permissions
mkdir -p /app/instance/exported_certificates
mkdir -p /app/instance/document_templates
mkdir -p /app/instance/generated_documents
mkdir -p /app/docs/clientcertificates
mkdir -p /app/docs/clientdocuments
mkdir -p /app/flask_session
mkdir -p $HOME/.cache
mkdir -p $HOME/.config/libreoffice/4/user
mkdir -p /app/instance/fonts

# Refresh font cache so LibreOffice picks up any fonts in instance/fonts/
FONT_COUNT=$(find /usr/share/fonts/custom -type f \( -name "*.ttf" -o -name "*.otf" -o -name "*.TTF" -o -name "*.OTF" \) 2>/dev/null | wc -l)
echo "Custom fonts found in /usr/share/fonts/custom: $FONT_COUNT"
if [ "$FONT_COUNT" -gt 0 ]; then
    find /usr/share/fonts/custom -type f \( -name "*.ttf" -o -name "*.otf" -o -name "*.TTF" -o -name "*.OTF" \) | sort | while read f; do echo "  - $(basename $f)"; done
    fc-cache -f /usr/share/fonts/custom
    echo "Font cache updated."
else
    echo "WARNING: No custom fonts found. Place .ttf/.otf files in instance/fonts/ on the host."
fi

# Set ownership and permissions of application directories
echo "Setting ownership and permissions of /app directories"
chown -R $PUID:$PGID /app/instance /app/docs /app/flask_session $HOME 2>/dev/null || true
chmod -R 777 /app/instance /app/docs /app/flask_session $HOME 2>/dev/null || true

echo "Running database migrations..."
if [ "${SKIP_MIGRATIONS}" != "true" ]; then
    python scripts/run_migrations.py || {
        echo "Migrations failed, but continuing..."
    }
else
    echo "Skipping migrations (SKIP_MIGRATIONS=true)"
fi

echo "Starting application with umask $UMASK"

# Auto-upgrade legacy container command overrides still pointing at WSGI `run:app`
# to Gunicorn + Uvicorn ASGI workers serving `app.asgi:app` (FastAPI + mounted Flask).
if [ "$1" = "gunicorn" ]; then
    has_run_app=false
    has_uvicorn_worker=false
    for arg in "$@"; do
        if [ "$arg" = "run:app" ]; then has_run_app=true; fi
        if [ "$arg" = "uvicorn.workers.UvicornWorker" ]; then has_uvicorn_worker=true; fi
    done
    if [ "$has_run_app" = true ] && [ "$has_uvicorn_worker" = false ]; then
        echo "Upgrading legacy gunicorn 'run:app' command to ASGI 'app.asgi:app' with UvicornWorker..."
        upgraded=("gunicorn" "-k" "uvicorn.workers.UvicornWorker")
        shift
        for arg in "$@"; do
            if [ "$arg" = "run:app" ]; then
                upgraded+=("app.asgi:app")
            else
                upgraded+=("$arg")
            fi
        done
        exec "${upgraded[@]}"
    fi
fi

# Execute the command (running as root, but files will be created with proper permissions)
exec "$@"
