# Production Deployment Guide

## Overview

This guide covers deploying the Insurance Client Management system to production using Docker, PostgreSQL, and Cloudflare Tunnel on an Unraid server.

## Prerequisites

- Docker and Docker Compose installed
- GitHub account with Docker Hub access
- PostgreSQL 15 client tools (for migrations)
- Cloudflare account (optional, for tunnel)

## 1. Prepare Production Environment

### 1.1 Generate Secure Keys

```bash
# Generate SECRET_KEY
python -c "import secrets; print(secrets.token_hex(32))"

# Generate SECURITY_PASSWORD_SALT
python -c "import secrets; print(secrets.token_hex(32))"

# Generate Database Password
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

### 1.2 Update .env.production

Copy `.env.production` to your server and update all values:

```bash
SECRET_KEY=<generated-secret-key>
SECURITY_PASSWORD_SALT=<generated-salt>
POSTGRES_USER=insurance_user
POSTGRES_PASSWORD=<generated-db-password>
POSTGRES_DB=insurance_db
DB_PASSWORD=<same-as-POSTGRES_PASSWORD>
DOCKERHUB_USERNAME=<your-dockerhub-username>
CLOUDFLARE_TUNNEL_TOKEN=<optional-cloudflare-token>
```

## 2. Data Migration from SQLite to PostgreSQL

### 2.1 Backup Current SQLite Data

```bash
# Export SQLite data to JSON
python migrate_data.py export
```

This creates a timestamped backup file: `backup_YYYYMMDD_HHMMSS.json`

### 2.2 Start PostgreSQL Container

```bash
# Start only the database
docker-compose --env-file .env.production up -d db

# Wait for PostgreSQL to be ready
docker-compose --env-file .env.production exec db pg_isready -U insurance_user
```

### 2.3 Import Data to PostgreSQL

```bash
# Import JSON backup to PostgreSQL
python migrate_data.py import

# Or run full migration (export + import)
python migrate_data.py
```

### 2.4 Verify Data Migration

```bash
# Connect to PostgreSQL
docker-compose --env-file .env.production exec db psql -U insurance_user -d insurance_db

# Check table counts
SELECT
    schemaname,
    tablename,
    (SELECT COUNT(*) FROM quote.tablename) as row_count
FROM pg_tables
WHERE schemaname = 'public'
ORDER BY tablename;

# Exit
\q
```

## 3. GitHub Actions Setup

### 3.1 Configure GitHub Secrets

In your GitHub repository settings (Settings → Secrets and variables → Actions):

- `DOCKERHUB_USERNAME`: Your Docker Hub username
- `DOCKERHUB_TOKEN`: Docker Hub access token (create at https://hub.docker.com/settings/security)

### 3.2 Trigger Build

```bash
# Push to main branch to trigger automatic build
git push origin main

# Or manually trigger workflow
# Go to Actions tab → Build and Publish Docker Images → Run workflow
```

### 3.3 Verify Images

Check Docker Hub for new images:

- `<username>/insurance_backend:latest`
- `<username>/insurance_frontend:latest`

## 4. Deploy with Docker Compose

### 4.1 Pull Latest Images

```bash
# Pull both images
docker pull <username>/insurance_backend:latest
docker pull <username>/insurance_frontend:latest
```

### 4.2 Start All Services

```bash
# Start all services
docker-compose --env-file .env.production up -d

# Check status
docker-compose --env-file .env.production ps

# View logs
docker-compose --env-file .env.production logs -f
```

### 4.3 Verify Services

```bash
# Check backend health
curl http://localhost:5000/api/health

# Check frontend (should return index.html)
curl http://localhost:8080
```

## 5. Cloudflare Tunnel Setup (Optional)

### 5.1 Create Tunnel

1. Go to Cloudflare Zero Trust Dashboard
2. Navigate to Access → Tunnels
3. Create a new tunnel: "insurance-app"
4. Copy the tunnel token

### 5.2 Update .env.production

```bash
CLOUDFLARE_TUNNEL_TOKEN=<your-tunnel-token>
```

### 5.3 Configure Public Hostname

In Cloudflare dashboard:

- **Public hostname**: `insurance.yourdomain.com`
- **Service**: `http://frontend:80`

### 5.4 Enable Cloudflare Service

```bash
# Uncomment cloudflared service in docker-compose.yml
# Then restart
docker-compose --env-file .env.production up -d cloudflared
```

## 6. Create Admin User

### 6.1 Connect to Database

```bash
docker-compose --env-file .env.production exec db psql -U insurance_user -d insurance_db
```

### 6.2 Create User

```sql
-- Generate password hash (use bcrypt with 12 rounds)
-- Use a tool or Python:
-- python -c "from werkzeug.security import generate_password_hash; print(generate_password_hash('YourSecurePassword123!'))"

-- Insert admin user
INSERT INTO "user" (email, password, active, fs_uniquifier, confirmed_at)
VALUES (
    'admin@yourcompany.com',
    '<bcrypt-hash>',
    true,
    gen_random_uuid()::text,
    NOW()
);

-- Get user ID
SELECT id FROM "user" WHERE email = 'admin@yourcompany.com';

-- Create personal info
INSERT INTO personal_info (
    user_id, first_name, last_name, phone,
    address, city, province, postal_code, country
)
VALUES (
    <user-id>,
    'Admin',
    'User',
    '555-0100',
    '123 Main St',
    'Toronto',
    'ON',
    'M1M 1M1',
    'Canada'
);

-- Exit
\q
```

Or use Python script:

```bash
docker-compose --env-file .env.production exec backend python -c "
from app import create_app, db
from app.models import User, PersonalInfo
from flask_security import hash_password
import uuid

app = create_app()
with app.app_context():
    # Create user
    user = User(
        email='admin@yourcompany.com',
        password=hash_password('YourSecurePassword123!'),
        active=True,
        fs_uniquifier=str(uuid.uuid4())
    )
    db.session.add(user)
    db.session.commit()

    # Create personal info
    personal_info = PersonalInfo(
        user_id=user.id,
        first_name='Admin',
        last_name='User',
        phone='555-0100',
        address='123 Main St',
        city='Toronto',
        province='ON',
        postal_code='M1M 1M1',
        country='Canada'
    )
    db.session.add(personal_info)
    db.session.commit()
    print(f'Admin user created: {user.email}')
"
```

## 7. Monitoring and Maintenance

### 7.1 View Logs

```bash
# All services
docker-compose --env-file .env.production logs -f

# Specific service
docker-compose --env-file .env.production logs -f backend
docker-compose --env-file .env.production logs -f frontend
docker-compose --env-file .env.production logs -f db
```

### 7.2 Restart Services

```bash
# Restart all
docker-compose --env-file .env.production restart

# Restart specific service
docker-compose --env-file .env.production restart backend
```

### 7.3 Update Application

```bash
# Pull latest images
docker-compose --env-file .env.production pull

# Recreate containers
docker-compose --env-file .env.production up -d

# Check status
docker-compose --env-file .env.production ps
```

### 7.4 Database Backups

```bash
# Backup PostgreSQL database
docker-compose --env-file .env.production exec db pg_dump -U insurance_user insurance_db > backup_$(date +%Y%m%d_%H%M%S).sql

# Restore from backup
docker-compose --env-file .env.production exec -T db psql -U insurance_user insurance_db < backup_20240101_120000.sql
```

### 7.5 Session Cleanup

Sessions are automatically managed by Flask-Session, but you can manually clean expired sessions:

```sql
-- Connect to database
docker-compose --env-file .env.production exec db psql -U insurance_user -d insurance_db

-- Delete expired sessions
DELETE FROM sessions WHERE expiry < NOW();
```

## 8. Troubleshooting

### 8.1 Backend Not Starting

```bash
# Check logs
docker-compose --env-file .env.production logs backend

# Common issues:
# - Database not ready: Wait longer or check init_db.sql
# - Migration errors: Check migrations/versions/
# - Missing environment variables: Verify .env.production
```

### 8.2 Frontend Not Loading

```bash
# Check logs
docker-compose --env-file .env.production logs frontend

# Test nginx config
docker-compose --env-file .env.production exec frontend nginx -t

# Check if build artifacts exist
docker-compose --env-file .env.production exec frontend ls -la /usr/share/nginx/html/
```

### 8.3 Database Connection Issues

```bash
# Check if database is running
docker-compose --env-file .env.production ps db

# Test connection
docker-compose --env-file .env.production exec db pg_isready -U insurance_user

# Check credentials in .env.production
```

### 8.4 Cloudflare Tunnel Issues

```bash
# Check tunnel logs
docker-compose --env-file .env.production logs cloudflared

# Verify token
echo $CLOUDFLARE_TUNNEL_TOKEN

# Test without tunnel first
```

## 9. Security Checklist

- [ ] Changed all default passwords
- [ ] Generated secure SECRET_KEY and SECURITY_PASSWORD_SALT
- [ ] Enabled HTTPS (via Cloudflare or reverse proxy)
- [ ] Configured firewall rules (only expose necessary ports)
- [ ] Set up regular database backups
- [ ] Enabled rate limiting (if needed)
- [ ] Reviewed nginx security headers
- [ ] Set up monitoring/alerting
- [ ] Documented admin procedures
- [ ] Tested disaster recovery process

## 10. Unraid-Specific Notes

### 10.1 Docker Compose Plugin

Unraid uses docker-compose as a plugin. Ensure it's installed:

```bash
# Install docker-compose plugin if needed
wget https://github.com/docker/compose/releases/latest/download/docker-compose-linux-x86_64 -O /usr/local/bin/docker-compose
chmod +x /usr/local/bin/docker-compose
```

### 10.2 Persistent Storage

Mount volumes on Unraid array or cache drive:

```yaml
volumes:
  postgres_data:
    driver: local
    driver_opts:
      type: none
      device: /mnt/user/appdata/insurance/postgres
      o: bind
```

### 10.3 Auto-Start

Configure docker-compose to start on boot using Unraid's User Scripts plugin or systemd.

## Support

For issues or questions, contact: admin@yourcompany.com
