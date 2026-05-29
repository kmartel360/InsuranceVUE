# Import PostgreSQL data from postgres_data.sql
# This script imports data into the PostgreSQL database running in Docker

# Configuration - UPDATE THESE VALUES
$CONTAINER_NAME = "insurance-flask"  # Your Docker container name
$DB_USER = "postgres"                # Your PostgreSQL username
$DB_NAME = "insurance_db"            # Your database name
$SQL_FILE = "postgres_data.sql"      # The SQL dump file

Write-Host "Importing PostgreSQL data..." -ForegroundColor Cyan
Write-Host "Container: $CONTAINER_NAME" -ForegroundColor Yellow
Write-Host "Database: $DB_NAME" -ForegroundColor Yellow
Write-Host "File: $SQL_FILE" -ForegroundColor Yellow
Write-Host ""

# Check if Docker container is running
$containerRunning = docker ps --filter "name=$CONTAINER_NAME" --format "{{.Names}}"
if (-not $containerRunning) {
    Write-Host "ERROR: Container '$CONTAINER_NAME' is not running!" -ForegroundColor Red
    Write-Host "Start your Docker container first." -ForegroundColor Yellow
    exit 1
}

# Check if SQL file exists
if (-not (Test-Path $SQL_FILE)) {
    Write-Host "ERROR: File '$SQL_FILE' not found!" -ForegroundColor Red
    exit 1
}

Write-Host "Importing data into PostgreSQL..." -ForegroundColor Cyan

# Import the SQL file into PostgreSQL
$result = Get-Content $SQL_FILE | docker exec -i $CONTAINER_NAME psql -U $DB_USER -d $DB_NAME 2>&1

if ($LASTEXITCODE -eq 0) {
    Write-Host ""
    Write-Host "SUCCESS: Data imported successfully!" -ForegroundColor Green
    Write-Host ""
    Write-Host "Imported tables:" -ForegroundColor Cyan
    Write-Host "  - alembic_version (migration tracking)" -ForegroundColor White
    Write-Host "  - audit_logs" -ForegroundColor White
    Write-Host "  - budget & budget_month" -ForegroundColor White
    Write-Host "  - client & client_document" -ForegroundColor White
    Write-Host "  - commercial_coverage" -ForegroundColor White
    Write-Host "  - contacts" -ForegroundColor White
    Write-Host "  - document_* (categories, templates, generation logs)" -ForegroundColor White
    Write-Host "  - documents" -ForegroundColor White
    Write-Host "  - email_template" -ForegroundColor White
    Write-Host "  - home_office_* (expense, settings)" -ForegroundColor White
    Write-Host "  - insurance_company" -ForegroundColor White
    Write-Host "  - personal_info" -ForegroundColor White
    Write-Host "  - policy, policy_event, policy_type" -ForegroundColor White
    Write-Host "  - referral" -ForegroundColor White
    Write-Host "  - refresh_tokens" -ForegroundColor White
    Write-Host "  - roles & roles_users" -ForegroundColor White
    Write-Host "  - system_settings" -ForegroundColor White
    Write-Host "  - tax_* (bracket, category, profile)" -ForegroundColor White
    Write-Host "  - todo_items" -ForegroundColor White
    Write-Host "  - users" -ForegroundColor White
    Write-Host "  - vehicle_expense" -ForegroundColor White
    Write-Host ""
    Write-Host "Your Docker container should now start successfully!" -ForegroundColor Green
} else {
    Write-Host ""
    Write-Host "ERROR: Import failed!" -ForegroundColor Red
    Write-Host "Check the output above for error details." -ForegroundColor Yellow
    Write-Host ""
    Write-Host "Last few lines of output:" -ForegroundColor Yellow
    $result | Select-Object -Last 20
    exit 1
}
