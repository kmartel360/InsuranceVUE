#!/bin/bash
set -e

# Set default values
PUID=${PUID:-99}
PGID=${PGID:-100}
UMASK=${UMASK:-000}

echo "Starting with PUID=$PUID, PGID=$PGID, UMASK=$UMASK"

# Set umask
umask $UMASK

# Check if user and group exist - if they do, we're good (like on Unraid)
if getent passwd $PUID >/dev/null 2>&1; then
    echo "User with UID $PUID already exists (using existing user)"
else
    echo "Creating user with UID $PUID"
    # Create group first if needed
    if ! getent group $PGID >/dev/null 2>&1; then
        groupadd -g $PGID appgroup || echo "Warning: Could not create group, using existing GID $PGID"
    fi
    # Create user
    useradd -u $PUID -g $PGID -d /app -s /bin/bash appuser || echo "Warning: Could not create user, using existing UID $PUID"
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
    gosu $PUID:$PGID python run_migrations.py || {
        echo "Migrations failed, but continuing..."
    }
else
    echo "Skipping migrations (SKIP_MIGRATIONS=true)"
fi

echo "Starting application as user $PUID:$PGID with umask $UMASK"

# Execute the command as the specified user
exec gosu $PUID:$PGID "$@"
