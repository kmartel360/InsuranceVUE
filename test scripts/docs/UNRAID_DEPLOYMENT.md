# Unraid Deployment Guide

## Prerequisites

- Docker Hub account with images pushed
- Generated secure keys (SECRET_KEY, SECURITY_PASSWORD_SALT, DB_PASSWORD)

## Step 1: Create Docker Network

In Unraid terminal:

```bash
docker network create insurance-network
```

## Step 2: Deploy PostgreSQL Container

**Via Unraid Docker UI:**

1. Go to Docker tab → Add Container
2. Set the following:
   - **Name:** `insurance_db`
   - **Repository:** `postgres:15-alpine`
   - **Network Type:** `Custom: insurance-network`
   - **Port Mappings:** `6332` (host) → `5432` (container)

   **Environment Variables:**
   - `POSTGRES_DB` = `insurance_db`
   - `POSTGRES_USER` = `insurance_user`
   - `POSTGRES_PASSWORD` = `[your-secure-password]`

   **Path Mappings:**
   - `/mnt/user/appdata/insurance/postgres` → `/var/lib/postgresql/data`
   - `/mnt/user/appdata/insurance/init_db.sql` → `/docker-entrypoint-initdb.d/init_db.sql`

**Or via CLI:**

```bash
docker run -d \
  --name insurance_db \
  --network insurance-network \
  -p 6332:5432 \
  -e POSTGRES_DB=insurance_db \
  -e POSTGRES_USER=insurance_user \
  -e POSTGRES_PASSWORD=YOUR_SECURE_PASSWORD \
  -v /mnt/user/appdata/insurance/postgres:/var/lib/postgresql/data \
  -v /mnt/user/appdata/insurance/init_db.sql:/docker-entrypoint-initdb.d/init_db.sql \
  --restart unless-stopped \
  postgres:15-alpine
```

**Upload init_db.sql to Unraid:**

```bash
# Copy init_db.sql to Unraid
mkdir -p /mnt/user/appdata/insurance
# Upload init_db.sql to /mnt/user/appdata/insurance/init_db.sql
```

## Step 3: Wait for Database Initialization

```bash
# Check logs
docker logs -f insurance_db

# Wait for: "database system is ready to accept connections"
```

## Step 4: Import Data from SQLite

**On your local machine:**

```bash
# Export SQLite data
python migrate_data.py export

# This creates backup_YYYYMMDD_HHMMSS.json
```

**Transfer and import on Unraid:**

```bash
# Upload the JSON file to Unraid
# Then run import (you'll need to have the script on Unraid)

# Or connect remotely:
DATABASE_URL=postgresql://insurance_user:YOUR_PASSWORD@YOUR_UNRAID_IP:6332/insurance_db \
python migrate_data.py import
```

## Step 5: Deploy Backend Container

**Via Unraid Docker UI:**

1. Go to Docker tab → Add Container
2. Set the following:
   - **Name:** `insurance_backend`
   - **Repository:** `YOUR_DOCKERHUB_USERNAME/insurance_backend:latest`
   - **Network Type:** `Custom: insurance-network`
   - **Port Mappings:** `5000` (host) → `5000` (container)

   **Environment Variables:**
   - `SECRET_KEY` = `[your-64-char-secret]`
   - `SECURITY_PASSWORD_SALT` = `[your-64-char-salt]`
   - `DATABASE_URL` = `postgresql://insurance_user:YOUR_PASSWORD@insurance_db:5432/insurance_db`
   - `FLASK_ENV` = `production`
   - `SESSION_TYPE` = `sqlalchemy`
   - `SESSION_SQLALCHEMY_TABLE` = `sessions`
   - `SKIP_MIGRATIONS` = `true` (if data already imported)

   **Path Mappings:**
   - `/mnt/user/appdata/insurance/instance` → `/app/instance`
   - `/mnt/user/appdata/insurance/docs` → `/app/docs`

**Or via CLI:**

```bash
docker run -d \
  --name insurance_backend \
  --network insurance-network \
  -p 5000:5000 \
  -e SECRET_KEY=YOUR_SECRET_KEY \
  -e SECURITY_PASSWORD_SALT=YOUR_SALT \
  -e DATABASE_URL=postgresql://insurance_user:YOUR_PASSWORD@insurance_db:5432/insurance_db \
  -e FLASK_ENV=production \
  -e SESSION_TYPE=sqlalchemy \
  -e SESSION_SQLALCHEMY_TABLE=sessions \
  -e SKIP_MIGRATIONS=true \
  -v /mnt/user/appdata/insurance/instance:/app/instance \
  -v /mnt/user/appdata/insurance/docs:/app/docs \
  --restart unless-stopped \
  YOUR_DOCKERHUB_USERNAME/insurance_backend:latest
```

**If data imported, mark migrations as complete:**

```bash
docker exec insurance_backend flask db stamp head
```

**Then update to run migrations normally (optional for future):**

```bash
docker stop insurance_backend
docker rm insurance_backend

# Re-run with SKIP_MIGRATIONS=false for future updates
```

## Step 6: Deploy Frontend Container

**Via Unraid Docker UI:**

1. Go to Docker tab → Add Container
2. Set the following:
   - **Name:** `insurance_frontend`
   - **Repository:** `YOUR_DOCKERHUB_USERNAME/insurance_frontend:latest`
   - **Network Type:** `Custom: insurance-network`
   - **Port Mappings:** `8080` (host) → `80` (container)

**Or via CLI:**

```bash
docker run -d \
  --name insurance_frontend \
  --network insurance-network \
  -p 8080:80 \
  --restart unless-stopped \
  YOUR_DOCKERHUB_USERNAME/insurance_frontend:latest
```

## Step 7: Configure Cloudflare Tunnel (Optional)

**Via CLI:**

```bash
docker run -d \
  --name insurance_cloudflared \
  --network insurance-network \
  --restart unless-stopped \
  cloudflare/cloudflared:latest \
  tunnel --no-autoupdate run --token YOUR_CLOUDFLARE_TUNNEL_TOKEN
```

**In Cloudflare Dashboard:**

- Set Public Hostname to point to `http://insurance_frontend:80`

## Step 8: Verify Deployment

**Check all containers:**

```bash
docker ps -a
```

**Test backend:**

```bash
curl http://YOUR_UNRAID_IP:5000/api/health
```

**Test frontend:**

```bash
curl http://YOUR_UNRAID_IP:8080
```

## Step 9: Create Admin User

```bash
docker exec -it insurance_backend python -c "
from app import create_app, db
from app.models import User, PersonalInfo
from flask_security import hash_password
import uuid

app = create_app()
with app.app_context():
    user = User(
        email='admin@yourcompany.com',
        password=hash_password('YourSecurePassword123!'),
        active=True,
        fs_uniquifier=str(uuid.uuid4())
    )
    db.session.add(user)
    db.session.commit()

    personal_info = PersonalInfo(
        user_id=user.id,
        first_name='Admin',
        last_name='User',
        phone='555-0100'
    )
    db.session.add(personal_info)
    db.session.commit()
    print(f'Admin user created: {user.email}')
"
```

## Updating Containers

When new images are pushed to Docker Hub:

```bash
# Pull latest images
docker pull YOUR_DOCKERHUB_USERNAME/insurance_backend:latest
docker pull YOUR_DOCKERHUB_USERNAME/insurance_frontend:latest

# Restart backend (with migrations enabled)
docker stop insurance_backend
docker rm insurance_backend
# Re-run docker run command with SKIP_MIGRATIONS=false

# Restart frontend
docker stop insurance_frontend
docker rm insurance_frontend
# Re-run docker run command
```

## Backup Strategy

**Database Backup:**

```bash
docker exec insurance_db pg_dump -U insurance_user insurance_db > backup_$(date +%Y%m%d).sql
```

**Restore Database:**

```bash
cat backup_20260112.sql | docker exec -i insurance_db psql -U insurance_user insurance_db
```

## Troubleshooting

**View logs:**

```bash
docker logs -f insurance_db
docker logs -f insurance_backend
docker logs -f insurance_frontend
```

**Restart container:**

```bash
docker restart insurance_backend
```

**Shell into container:**

```bash
docker exec -it insurance_backend sh
docker exec -it insurance_db psql -U insurance_user -d insurance_db
```

**Network issues:**

```bash
docker network inspect insurance-network
```

## File Locations on Unraid

- Database data: `/mnt/user/appdata/insurance/postgres/`
- Certificates: `/mnt/user/appdata/insurance/instance/exported_certificates/`
- Documents: `/mnt/user/appdata/insurance/docs/`
- Logs: Use `docker logs` command
