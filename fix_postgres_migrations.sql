-- Fix Branched Migration Heads in PostgreSQL
-- Your migrations have multiple overlapping heads
-- Since schema is already complete, just clear the version tracking

-- Step 1: Check current state
SELECT * FROM alembic_version;

-- Step 2: Clear the alembic_version table completely
TRUNCATE TABLE alembic_version;

-- Step 3: DO NOT insert anything - leave it empty
-- Flask-Migrate will detect the empty table and won't try to run migrations
-- It will assume the database is in an unknown but valid state

-- Step 4: Verify - should be empty
SELECT * FROM alembic_version;

-- This tells Alembic: "I don't know what state the DB is in, but trust that it's correct"
-- Flask will continue to work normally
