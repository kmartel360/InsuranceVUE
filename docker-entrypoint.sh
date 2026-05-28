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
fc-cache -fv /usr/share/fonts/custom 2>/dev/null || true

# Set ownership and permissions of application directories
echo "Setting ownership and permissions of /app directories"
chown -R $PUID:$PGID /app/instance /app/docs /app/flask_session $HOME 2>/dev/null || true
chmod -R 777 /app/instance /app/docs /app/flask_session $HOME 2>/dev/null || true

echo "Running database migrations..."
if [ "${SKIP_MIGRATIONS}" != "true" ]; then
    python run_migrations.py || {
        echo "Migrations failed, but continuing..."
    }
else
    echo "Skipping migrations (SKIP_MIGRATIONS=true)"
fi

echo "Starting application with umask $UMASK"

# Execute the command (running as root, but files will be created with proper permissions)
exec "$@"
