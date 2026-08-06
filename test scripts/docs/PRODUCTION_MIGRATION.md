# Production Database Migration Instructions

## Prerequisites

- SSH access to production server
- Production database credentials
- Backup of production database completed

## Step 1: Backup Production Database

```bash
# Create a backup before making any changes
pg_dump -h <host> -U <username> -d <database_name> > backup_$(date +%Y%m%d_%H%M%S).sql

# Or if using environment variables
pg_dump $DATABASE_URL > backup_$(date +%Y%m%d_%H%M%S).sql
```

## Step 2: Deploy Code Changes

```bash
# SSH into production server
ssh user@your-production-server

# Navigate to application directory
cd /path/to/insurance-client-management

# Pull latest changes
git pull origin main

# Rebuild Docker container
docker-compose build insurance_backend

# Or pull if using pre-built images
docker-compose pull insurance_backend
```

## Step 3: Run Database Migration

```bash
# Run migration inside the Docker container
docker exec insurance_backend flask db upgrade

# Or if container is not running yet:
docker-compose run --rm insurance_backend flask db upgrade

# Verify migration completed successfully
docker exec insurance_backend flask db current
```

## Step 4: Verify Database Changes

```bash
# Connect to PostgreSQL
psql $DATABASE_URL

# Or manually:
psql -h <host> -U <username> -d <database_name>

# Verify referral table exists
\dt referral

# Check table structure
\d referral

# Should show:
# - id (integer, primary key)
# - referrer_customer_code (varchar(10), foreign key to client)
# - prospect_name (varchar(256), not null)
# - prospect_phone (varchar(32))
# - prospect_email (varchar(256))
# - status (varchar(32), not null, default 'new')
# - notes (text)
# - created_at (date, not null)
# - updated_at (date, not null)
# - converted_customer_code (varchar(10), foreign key to client)
# - Indexes on: referrer_customer_code, status

# Exit psql
\q
```

## Step 5: Restart Application

```bash
# Restart Docker container
docker-compose restart insurance_backend

# Or stop and start for a clean restart
docker-compose stop insurance_backend
docker-compose up -d insurance_backend

# View logs to ensure it started correctly
docker-compose logs -f insurance_backend
```

## Step 6: Deploy Frontend Changes

```bash
# Navigate to frontend directory
cd frontend-new

# Install dependencies (if needed)
npm install

# Build for production
npm run build

# Deploy built files to web server
# (Method depends on your hosting setup)
rsync -avz dist/ user@webserver:/var/www/html/
```

## Step 7: Verify Everything Works

1. Access the application in browser
2. Login and navigate to Marketing page
3. Verify segments load correctly
4. Test creating a referral
5. Test updating referral status
6. Check that all CRUD operations work

## Rollback Instructions (If Needed)

```bash
# If something goes wrong, rollback the migration
docker exec insurance_backend flask db downgrade -1

# Or restore from backup
docker exec -i <postgres_container_name> psql -U <username> -d <database_name> < backup_YYYYMMDD_HHMMSS.sql

# Then restart the application
docker-compose restart insurance_backend
```

## Migration File Location

The migration file is located at:

```
migrations/versions/ddffcde98e95_add_referral_tracking_table.py
```

## Key Changes

1. **New Table:** `referral` table for tracking client referrals
2. **New API Endpoints:** `/api/referrals` (GET, POST, PUT, DELETE)
3. **Frontend Changes:**
   - New Marketing page at `/marketing`
   - 8 client segments for targeted outreach
   - Referral tracking interface

## Troubleshooting

### Issue: Foreign key constraint error

**Solution:** Ensure client table exists and has proper customer_code column

### Issue: Migration already applied

**Solution:** Check `flask db current` - if already at ddffcde98e95, migration is complete

### Issue: Multiple heads detected

**Solution:** Run `flask db heads` to see conflicting migrations, then merge or resolve conflicts

### Issue: Permission denied

**Solution:** Ensure database user has CREATE TABLE and CREATE INDEX permissions

## Support

If issues occur during migration:

1. Check application logs: `docker-compose logs -f insurance_backend`
2. Check database logs: `docker-compose logs -f <postgres_container_name>`
3. Access container shell: `docker exec -it insurance_backend bash`
4. Verify database connection: `docker exec insurance_backend flask db current`

## Post-Migration Tasks

- [ ] Verify referral table was created
- [ ] Test creating a referral through the UI
- [ ] Test all referral statuses work
- [ ] Verify email copy and CSV export functions
- [ ] Monitor application logs for errors
- [ ] Update any monitoring/alerting rules if needed
