"""
Creates a snapshot of the 34 @ts-nocheck Vue files into
frontend-new/src/_deprecated/ts-migration-phase2-backups/
preserving the relative path structure.
Run this before each phase-2 session to have a file-system restore point.
"""
import os
import shutil

src_base = r'D:\Insurance Client Management\frontend-new\src'
dest_base = r'D:\Insurance Client Management\frontend-new\src\_deprecated\ts-migration-phase2-backups'

files = [
    r'views\admin\organizations\LineOfBusinessList.vue',
    r'views\admin\template-management\application-types-simple.vue',
    r'views\admin\template-management\application-types.vue',
    r'views\admin\template-management\ApplicationBuilder.vue',
    r'views\admin\template-management\index.vue',
    r'views\admin\template-management\templates-simple.vue',
    r'views\admin\template-management\templates.vue',
    r'views\admin\template-management\VisualBuilder.vue',
    r'views\commercial-applications\ApplicationWizard.vue',
    r'views\commercial-applications\steps\DynamicStep.vue',
    r'views\commercial-applications\steps\Step7Coverage.vue',
    r'views\dashboard\AnalyticsTotalProfitLineCharts.vue',
    r'views\dashboard\AnalyticsUserTable.vue',
    r'views\dashboard\AnalyticsWeeklyOverview.vue',
    r'views\dashboard\cards\AnalyticsCards.vue',
    r'views\dashboard\cards\ClientCards.vue',
    r'views\dashboard\cards\FinancialCards.vue',
    r'views\dashboard\cards\OperationalCards.vue',
    r'views\dashboard\cards\PerformanceCards.vue',
    r'views\dashboard\cards\StatsCards.vue',
    r'views\dashboard\dashboard.vue',
    r'views\pages\account-settings\AccountSettingsAccount.vue',
    r'views\pages\account-settings\AccountSettingsSecurity.vue',
    r'views\pages\admin\DataMigration.vue',
    r'views\pages\admin\document-categories.vue',
    r'views\pages\admin\SystemSettings.vue',
    r'views\pages\admin\templates-unified.vue',
    r'views\pages\admin\templates.vue',
    r'views\pages\admin\UserForm.vue',
    r'views\pages\admin\UserManagement.vue',
    r'views\pages\business\TaxDocuments.vue',
    r'views\pages\business\VehicleExpenses.vue',
    r'views\pages\email-templates.vue',
    r'views\pages\marketing\index.vue',
]

backed_up = 0
for f in files:
    src = os.path.join(src_base, f)
    dst = os.path.join(dest_base, f)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copy2(src, dst)
    backed_up += 1

print(f'Backed up {backed_up} files to:')
print(f'  {dest_base}')
print('\nTo restore a file: copy from _deprecated/ts-migration-phase2-backups/<path> back to src/<path>')
