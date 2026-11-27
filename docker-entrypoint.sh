#!/bin/bash
set -e

# Set default values
PUID=${PUID:-99}
PGID=${PGID:-100}
UMASK=${UMASK:-007}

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

# Set ownership and group-only permissions (no world-writable PII files)
echo "Setting ownership and permissions of /app directories"
chown -R "$PUID:$PGID" /app/instance /app/docs "$HOME" 2>/dev/null || true
chmod -R u+rwX,g+rwX,o-rwx /app/instance /app/docs "$HOME" 2>/dev/null || true

echo "Running database migrations..."
if [ "${SKIP_MIGRATIONS}" != "true" ]; then
    if [ "$(id -u)" -eq 0 ] && command -v gosu >/dev/null 2>&1; then
        gosu "$PUID:$PGID" python scripts/run_migrations.py
    else
        python scripts/run_migrations.py
    fi
else
    echo "Skipping migrations (SKIP_MIGRATIONS=true)"
fi

echo "Starting application with umask $UMASK"

# Enforce ASGI UvicornWorker for any gunicorn invocation (handles legacy Unraid/Compose
# overrides that still pass `run:app`, omit `-k uvicorn.workers.UvicornWorker`, or specify
# a WSGI worker class such as `-k sync` / `--worker-class gthread`).
if [ $# -gt 0 ] && [ "$(basename "$1")" = "gunicorn" ]; then
    gunicorn_bin="$1"
    shift
    upgraded=("$gunicorn_bin")
    has_asgi_worker=false
    rewrote=false
    skip_next=false

    for arg in "$@"; do
        if [ "$skip_next" = true ]; then
            skip_next=false
            case "$arg" in
                *uvicorn*|*Uvicorn*)
                    upgraded+=("-k" "$arg")
                    has_asgi_worker=true
                    ;;
                *)
                    rewrote=true
                    ;;
            esac
            continue
        fi

        case "$arg" in
            -k|--worker-class)
                skip_next=true
                ;;
            --worker-class=*)
                worker_val="${arg#--worker-class=}"
                case "$worker_val" in
                    *uvicorn*|*Uvicorn*)
                        upgraded+=("$arg")
                        has_asgi_worker=true
                        ;;
                    *)
                        rewrote=true
                        ;;
                esac
                ;;
            run:app)
                upgraded+=("app.asgi:app")
                rewrote=true
                ;;
            *)
                upgraded+=("$arg")
                ;;
        esac
    done

    if [ "$has_asgi_worker" = false ]; then
        upgraded=("$gunicorn_bin" "-k" "uvicorn.workers.UvicornWorker" "${upgraded[@]:1}")
        rewrote=true
    fi

    if [ "$rewrote" = true ]; then
        echo "Enforcing ASGI UvicornWorker for gunicorn: ${upgraded[*]}"
    fi
    if [ "$(id -u)" -eq 0 ] && command -v gosu >/dev/null 2>&1; then
        exec gosu "$PUID:$PGID" "${upgraded[@]}"
    fi
    exec "${upgraded[@]}"
fi

# Drop privileges from root to PUID:PGID before launching the app process
if [ "$(id -u)" -eq 0 ] && command -v gosu >/dev/null 2>&1; then
    exec gosu "$PUID:$PGID" "$@"
fi
exec "$@"
