#!/bin/bash
# Export commercial application template data using PostgreSQL pg_dump
#
# Usage:
#   bash scripts/migration/export_pg_dump.sh [output_file]
#
# Default output: scripts/migration/exports/commercial_templates.sql

set -e  # Exit on error

# Configuration from environment or defaults
DB_HOST="${DB_HOST:-localhost}"
DB_PORT="${DB_PORT:-5432}"
DB_USER="${DB_USER:-postgres}"
DB_NAME="${DB_NAME:-insurance_db}"
OUTPUT_FILE="${1:-scripts/migration/exports/commercial_templates.sql}"

# Create output directory
mkdir -p "$(dirname "$OUTPUT_FILE")"

echo "=== Exporting Commercial Application Template Data ==="
echo "Database: $DB_NAME@$DB_HOST:$DB_PORT"
echo "Output: $OUTPUT_FILE"
echo ""

# Tables to export
TABLES=(
    "section_library"
    "application_components"
    "component_sections"
    "application_types"
    "coverage_types"
    "commercial_document_templates"
)

# Build table list for pg_dump
TABLE_ARGS=""
for table in "${TABLES[@]}"; do
    TABLE_ARGS="$TABLE_ARGS -t $table"
done

# Export data only with column inserts (more portable)
echo "Exporting tables: ${TABLES[*]}"
pg_dump -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "$DB_NAME" \
    $TABLE_ARGS \
    --data-only \
    --column-inserts \
    --no-owner \
    --no-privileges \
    -f "$OUTPUT_FILE"

if [ $? -eq 0 ]; then
    echo ""
    echo "✓ Export successful!"
    echo "  File: $OUTPUT_FILE"
    echo "  Size: $(du -h "$OUTPUT_FILE" | cut -f1)"
    echo ""
    echo "Next steps:"
    echo "  1. Copy $OUTPUT_FILE to production server"
    echo "  2. Copy instance/document_templates/*.docx to production"
    echo "  3. Run: psql -h production-host -U user -d db -f $(basename "$OUTPUT_FILE")"
else
    echo ""
    echo "✗ Export failed"
    exit 1
fi
