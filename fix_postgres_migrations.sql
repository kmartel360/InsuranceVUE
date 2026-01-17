-- Fix Branched Migration Heads in PostgreSQL
-- The migration files have been made idempotent (safe to re-run)
-- Clear version tracking to let migrations run again

-- Step 1: Check current state
SELECT * FROM alembic_version;

-- Step 2: Clear the alembic_version table
-- This allows migrations to run from scratch, but they'll skip existing columns
TRUNCATE TABLE alembic_version;

-- Step 3: Verify - should be empty
SELECT * FROM alembic_version;

-- Now restart Docker - migrations will run but skip existing schema objects
