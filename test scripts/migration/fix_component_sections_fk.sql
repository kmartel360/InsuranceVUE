-- Fix SWAPPED foreign key constraints on component_sections table
-- Production currently has:
--   component_sections_component_id_fkey -> application_components (CORRECT)
--   section_components_section_id_fkey -> application_components (WRONG - should be section_library)

BEGIN;

-- Drop ALL foreign key constraints (both old and new naming)
ALTER TABLE component_sections DROP CONSTRAINT IF EXISTS section_components_component_id_fkey;
ALTER TABLE component_sections DROP CONSTRAINT IF EXISTS section_components_section_id_fkey;
ALTER TABLE component_sections DROP CONSTRAINT IF EXISTS component_sections_component_id_fkey;
ALTER TABLE component_sections DROP CONSTRAINT IF EXISTS component_sections_section_id_fkey;

-- Add CORRECT foreign key constraints with correct names
ALTER TABLE component_sections 
ADD CONSTRAINT component_sections_component_id_fkey 
FOREIGN KEY (component_id) 
REFERENCES application_components(id) 
ON DELETE CASCADE;

ALTER TABLE component_sections 
ADD CONSTRAINT component_sections_section_id_fkey 
FOREIGN KEY (section_id) 
REFERENCES section_library(id) 
ON DELETE CASCADE;

COMMIT;

-- Verify the constraints are now correct
SELECT 
    conname AS constraint_name,
    conrelid::regclass AS table_name,
    a.attname AS column_name,
    confrelid::regclass AS referenced_table
FROM pg_constraint c
JOIN pg_attribute a ON a.attnum = ANY(c.conkey) AND a.attrelid = c.conrelid
WHERE conrelid = 'component_sections'::regclass
  AND contype = 'f'
ORDER BY conname;
