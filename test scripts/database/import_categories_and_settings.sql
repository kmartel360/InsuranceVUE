-- ============================================================================
-- Import Document Categories and System Settings to PostgreSQL Production DB
-- ============================================================================
-- This script will:
-- 1. Delete all existing document_categories
-- 2. Delete all existing system_settings
-- 3. Insert 22 document categories (17 client/insurance + 5 tax/business)
-- 4. Insert 21 system settings (5 templates + 3 documents + 4 app + 3 email + 6 security)
--
-- Execute in PostgreSQL production database (insurance_db)
-- ============================================================================

BEGIN;

-- ============================================================================
-- STEP 1: Clear existing data
-- ============================================================================

DELETE FROM document_categories;
DELETE FROM system_settings;

-- Reset sequences (optional - only if you want IDs to start from 1)
-- ALTER SEQUENCE document_categories_id_seq RESTART WITH 1;
-- ALTER SEQUENCE system_settings_id_seq RESTART WITH 1;

-- ============================================================================
-- STEP 2: Insert Document Categories (22 total)
-- ============================================================================

-- CLIENT/INSURANCE DOCUMENT CATEGORIES (17)
INSERT INTO document_categories (name, description, sort_order, category_type, requires_policy, is_active, created_at, updated_at) VALUES
('MVR', 'Motor Vehicle Records', 1, 'client_document', FALSE, TRUE, NOW(), NOW()),
('AUTOPLUS', 'AutoPlus Reports', 2, 'client_document', FALSE, TRUE, NOW(), NOW()),
('LICENSE', 'Driver Licenses', 3, 'client_document', FALSE, TRUE, NOW(), NOW()),
('OWNERSHIP', 'Vehicle Ownership Documents', 4, 'client_document', FALSE, TRUE, NOW(), NOW()),
('AUTO NB', 'Auto New Business', 5, 'client_document', TRUE, TRUE, NOW(), NOW()),
('HOME NB', 'Home New Business', 6, 'client_document', TRUE, TRUE, NOW(), NOW()),
('CANCELLATION', 'Policy Cancellation Documents', 7, 'client_document', TRUE, TRUE, NOW(), NOW()),
('POLICY CHANGE', 'Policy Change Requests', 8, 'client_document', TRUE, TRUE, NOW(), NOW()),
('QUOTE', 'Insurance Quotes', 9, 'client_document', FALSE, TRUE, NOW(), NOW()),
('UNDERWRITING', 'Underwriting Documents', 10, 'client_document', TRUE, TRUE, NOW(), NOW()),
('HOME NB CHECKLIST', 'Home New Business Checklist', 11, 'client_document', TRUE, TRUE, NOW(), NOW()),
('AUTO NB CHECKLIST', 'Auto New Business Checklist', 12, 'client_document', TRUE, TRUE, NOW(), NOW()),
('CERTIFICATE', 'Generated Insurance Certificates', 13, 'client_document', TRUE, TRUE, NOW(), NOW()),
('COMMERCIAL CERTIFICATE', 'Commercial Insurance Certificates', 14, 'client_document', TRUE, TRUE, NOW(), NOW()),
('AUTO BINDER', 'Auto Insurance Binders', 15, 'client_document', TRUE, TRUE, NOW(), NOW()),
('HOME BINDER', 'Home Insurance Binders', 16, 'client_document', TRUE, TRUE, NOW(), NOW()),
('LIABILITY SLIP', 'Liability Insurance Slips', 17, 'client_document', TRUE, TRUE, NOW(), NOW());

-- TAX/BUSINESS DOCUMENT CATEGORIES (5)
INSERT INTO document_categories (name, description, sort_order, category_type, requires_policy, is_active, created_at, updated_at) VALUES
('RECEIPT', 'Business Expense Receipt', 18, 'tax_document', FALSE, TRUE, NOW(), NOW()),
('INVOICE', 'Business Invoice', 19, 'tax_document', FALSE, TRUE, NOW(), NOW()),
('BANK STATEMENT', 'Bank Statement', 20, 'tax_document', FALSE, TRUE, NOW(), NOW()),
('TAX FORM', 'Tax Forms T4 T5 etc', 21, 'tax_document', FALSE, TRUE, NOW(), NOW()),
('MILEAGE LOG', 'Vehicle Mileage Log', 22, 'tax_document', FALSE, TRUE, NOW(), NOW());

-- ============================================================================
-- STEP 3: Insert System Settings (21 total)
-- ============================================================================

-- TEMPLATE SYSTEM SETTINGS (5)
INSERT INTO system_settings (key, value, value_type, category, description, is_editable, created_at, updated_at) VALUES
('template_storage_path', 'instance/document_templates', 'string', 'templates', 'Base directory for storing document templates', TRUE, NOW(), NOW()),
('feature_template_system_enabled', 'False', 'boolean', 'templates', 'Enable/disable the document template system', TRUE, NOW(), NOW()),
('template_max_upload_size_mb', '10', 'integer', 'templates', 'Maximum template file size in MB', TRUE, NOW(), NOW()),
('template_generation_timeout_seconds', '30', 'integer', 'templates', 'Timeout for document generation in seconds', TRUE, NOW(), NOW()),
('template_enable_generation_history', 'True', 'boolean', 'templates', 'Enable logging of document generation history', TRUE, NOW(), NOW());

-- DOCUMENT SYSTEM SETTINGS (3)
INSERT INTO system_settings (key, value, value_type, category, description, is_editable, created_at, updated_at) VALUES
('document_storage_path', 'instance/documents', 'string', 'documents', 'Base directory for storing uploaded documents', TRUE, NOW(), NOW()),
('document_max_upload_size_mb', '50', 'integer', 'documents', 'Maximum document upload size in MB', TRUE, NOW(), NOW()),
('document_allowed_extensions', 'pdf,doc,docx,xls,xlsx,png,jpg,jpeg', 'string', 'documents', 'Allowed file extensions for document uploads', TRUE, NOW(), NOW());

-- APPLICATION SETTINGS (4)
INSERT INTO system_settings (key, value, value_type, category, description, is_editable, created_at, updated_at) VALUES
('app_name', 'Insurance Client Management', 'string', 'application', 'Application name', TRUE, NOW(), NOW()),
('app_version', '1.0.0', 'string', 'application', 'Application version', FALSE, NOW(), NOW()),
('session_timeout_minutes', '60', 'integer', 'application', 'User session timeout in minutes', TRUE, NOW(), NOW()),
('enable_audit_logging', 'True', 'boolean', 'application', 'Enable audit logging for all operations', TRUE, NOW(), NOW());

-- EMAIL SETTINGS (3)
INSERT INTO system_settings (key, value, value_type, category, description, is_editable, created_at, updated_at) VALUES
('email_enabled', 'False', 'boolean', 'email', 'Enable email notifications', TRUE, NOW(), NOW()),
('email_from_address', 'noreply@insurance.com', 'string', 'email', 'Default from email address', TRUE, NOW(), NOW()),
('email_from_name', 'Insurance Client Management', 'string', 'email', 'Default from name', TRUE, NOW(), NOW());

-- SECURITY SETTINGS (6)
INSERT INTO system_settings (key, value, value_type, category, description, is_editable, created_at, updated_at) VALUES
('password_min_length', '8', 'integer', 'security', 'Minimum password length', TRUE, NOW(), NOW()),
('password_require_uppercase', 'True', 'boolean', 'security', 'Require uppercase letters in passwords', TRUE, NOW(), NOW()),
('password_require_numbers', 'True', 'boolean', 'security', 'Require numbers in passwords', TRUE, NOW(), NOW()),
('password_require_special', 'False', 'boolean', 'security', 'Require special characters in passwords', TRUE, NOW(), NOW()),
('max_login_attempts', '5', 'integer', 'security', 'Maximum failed login attempts before lockout', TRUE, NOW(), NOW()),
('account_lockout_minutes', '15', 'integer', 'security', 'Account lockout duration in minutes', TRUE, NOW(), NOW());

-- ============================================================================
-- STEP 4: Verify the import
-- ============================================================================

-- Check document categories
SELECT 
    'Document Categories' as table_name,
    COUNT(*) as total_count,
    SUM(CASE WHEN category_type = 'client_document' THEN 1 ELSE 0 END) as client_insurance,
    SUM(CASE WHEN category_type = 'tax_document' THEN 1 ELSE 0 END) as tax_business
FROM document_categories;

-- Check system settings
SELECT 
    'System Settings' as table_name,
    COUNT(*) as total_count,
    SUM(CASE WHEN category = 'templates' THEN 1 ELSE 0 END) as templates,
    SUM(CASE WHEN category = 'documents' THEN 1 ELSE 0 END) as documents,
    SUM(CASE WHEN category = 'application' THEN 1 ELSE 0 END) as application,
    SUM(CASE WHEN category = 'email' THEN 1 ELSE 0 END) as email,
    SUM(CASE WHEN category = 'security' THEN 1 ELSE 0 END) as security
FROM system_settings;

-- List all document categories
SELECT id, name, category_type, requires_policy, sort_order, is_active 
FROM document_categories 
ORDER BY sort_order;

-- List all system settings
SELECT id, key, value, category, description 
FROM system_settings 
ORDER BY category, key;

COMMIT;

-- ============================================================================
-- ROLLBACK (if something goes wrong)
-- ============================================================================
-- If you need to rollback the transaction, run: ROLLBACK;
-- ============================================================================
