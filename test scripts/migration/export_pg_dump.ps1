# Export commercial application template data using PostgreSQL pg_dump (Windows/PowerShell)
#
# Usage:
#   .\scripts\migration\export_pg_dump.ps1 [-OutputFile "path\to\output.sql"]
#
# Default output: scripts\migration\exports\commercial_templates.sql

param(
    [string]$OutputFile = "scripts\migration\exports\commercial_templates.sql",
    [string]$DbHost = "localhost",
    [string]$DbPort = "6552",
    [string]$DbUser = "insurance_user",
    [string]$DbName = "insurance_db"
)

$ErrorActionPreference = "Stop"

# Create output directory
$outputDir = Split-Path -Parent $OutputFile
if (-not (Test-Path $outputDir)) {
    New-Item -ItemType Directory -Path $outputDir -Force | Out-Null
}

Write-Host "=== Exporting Commercial Application Template Data ===" -ForegroundColor Cyan
Write-Host "Database: $DbName@$DbHost`:$DbPort"
Write-Host "Output: $OutputFile"
Write-Host ""

# Tables to export
$tables = @(
    "section_library",
    "application_components",
    "component_sections",
    "application_types",
    "coverage_types",
    "commercial_document_templates"
)

# Build table list for pg_dump
$tableArgs = $tables | ForEach-Object { "-t", $_ }

# Export data only with column inserts (more portable)
Write-Host "Exporting tables: $($tables -join ', ')" -ForegroundColor Yellow

$pgDumpArgs = @(
    "-h", $DbHost,
    "-p", $DbPort,
    "-U", $DbUser,
    "-d", $DbName
) + $tableArgs + @(
    "--data-only",
    "--column-inserts",
    "--no-owner",
    "--no-privileges",
    "-f", $OutputFile
)

try {
    & pg_dump @pgDumpArgs
    
    if ($LASTEXITCODE -eq 0) {
        Write-Host ""
        Write-Host "✓ Export successful!" -ForegroundColor Green
        Write-Host "  File: $OutputFile"
        $fileSize = (Get-Item $OutputFile).Length
        Write-Host "  Size: $([math]::Round($fileSize / 1KB, 2)) KB"
        Write-Host ""
        Write-Host "Next steps:" -ForegroundColor Cyan
        Write-Host "  1. Copy $OutputFile to production server"
        Write-Host "  2. Copy instance\document_templates\*.docx to production"
        Write-Host "  3. Run: psql -h production-host -U user -d db -f $(Split-Path -Leaf $OutputFile)"
    } else {
        throw "pg_dump failed with exit code $LASTEXITCODE"
    }
} catch {
    Write-Host ""
    Write-Host "✗ Export failed: $_" -ForegroundColor Red
    exit 1
}
