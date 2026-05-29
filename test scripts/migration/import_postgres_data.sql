-- Import production data into PostgreSQL
-- This file contains commands to safely import postgres_data.sql

-- Step 1: Drop all data but keep table structure
-- This is safer than dropping tables since we want to preserve the schema

TRUNCATE TABLE alembic_version CASCADE;
TRUNCATE TABLE audit_logs CASCADE;
TRUNCATE TABLE budget_month CASCADE;
TRUNCATE TABLE budget CASCADE;
TRUNCATE TABLE client_document CASCADE;
TRUNCATE TABLE commercial_coverage CASCADE;
TRUNCATE TABLE contacts CASCADE;
TRUNCATE TABLE document_generation_log CASCADE;
TRUNCATE TABLE document_templates CASCADE;
TRUNCATE TABLE documents CASCADE;
TRUNCATE TABLE email_template CASCADE;
TRUNCATE TABLE home_office_expense CASCADE;
TRUNCATE TABLE home_office_settings CASCADE;
TRUNCATE TABLE policy_event CASCADE;
TRUNCATE TABLE policy CASCADE;
TRUNCATE TABLE referral CASCADE;
TRUNCATE TABLE client CASCADE;
TRUNCATE TABLE insurance_company CASCADE;
TRUNCATE TABLE personal_info CASCADE;
TRUNCATE TABLE policy_type CASCADE;
TRUNCATE TABLE document_categories CASCADE;
TRUNCATE TABLE tax_category CASCADE;
TRUNCATE TABLE tax_bracket CASCADE;
TRUNCATE TABLE tax_profile CASCADE;
TRUNCATE TABLE todo_items CASCADE;
TRUNCATE TABLE vehicle_expense CASCADE;
TRUNCATE TABLE refresh_tokens CASCADE;
TRUNCATE TABLE roles_users CASCADE;
TRUNCATE TABLE users CASCADE;
TRUNCATE TABLE roles CASCADE;
TRUNCATE TABLE system_settings CASCADE;

-- Step 2: Now you can run the postgres_data.sql file
-- The file will create tables (which will be skipped since they exist)
-- and insert all the data

-- Run this command in your terminal:
-- docker exec -i <container_name> psql -U <username> -d <database> < postgres_data.sql

-- Or connect to the database and run:
-- \i postgres_data.sql
