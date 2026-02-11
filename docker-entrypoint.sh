#!/bin/bash
set -e

# Set default values
PUID=${PUID:-99}
PGID=${PGID:-100}
UMASK=${UMASK:-000}

echo "Starting with PUID=$PUID, PGID=$PGID, UMASK=$UMASK"

# Set umask
umask $UMASK

# Create group if it doesn't exist
if ! getent group $PGID >/dev/null 2>&1; then
    echo "Creating group with GID $PGID"
    groupadd -g $PGID appgroup
else
    echo "Group with GID $PGID already exists"
fi

# Create user if it doesn't exist
if ! getent passwd $PUID >/dev/null 2>&1; then
    echo "Creating user with UID $PUID"
    useradd -u $PUID -g $PGID -d /app -s /bin/bash appuser
else
    echo "User with UID $PUID already exists"
fi

# Create necessary directories with proper permissions
mkdir -p /app/instance/exported_certificates
mkdir -p /app/instance/document_templates
mkdir -p /app/instance/generated_documents
mkdir -p /app/docs/clientcertificates
mkdir -p /app/docs/clientdocuments
mkdir -p /app/flask_session

# Set ownership of application directories
echo "Setting ownership of /app directories to $PUID:$PGID"
chown -R $PUID:$PGID /app/instance /app/docs /app/flask_session 2>/dev/null || true

# Set directory permissions
chmod -R 777 /app/instance /app/docs /app/flask_session 2>/dev/null || true

echo "Running database migrations..."
# Run migrations as the app user
if [ "${SKIP_MIGRATIONS}" != "true" ]; then
    su-exec $PUID:$PGID python run_migrations.py || {
        echo "Migrations failed, but continuing..."
    }
else
    echo "Skipping migrations (SKIP_MIGRATIONS=true)"
fi

echo "Starting application as user $PUID:$PGID with umask $UMASK"

# Execute the command as the specified user
exec su-exec $PUID:$PGID "$@"
