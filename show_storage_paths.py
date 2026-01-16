"""
Show current document storage path settings
"""
from app import create_app
from app.utils.settings_service import SettingsService

app = create_app()

with app.app_context():
    print("=" * 70)
    print("DOCUMENT STORAGE PATH SETTINGS")
    print("=" * 70)
    
    storage_base = SettingsService.get('storage_base_path', 'docs', 'documents')
    client_docs_folder = SettingsService.get('client_documents_folder', 'clientdocs', 'documents')
    
    print("\nCurrent Settings:")
    print(f"  storage_base_path       = '{storage_base}'")
    print(f"  client_documents_folder = '{client_docs_folder}'")
    
    print("\nPath Construction:")
    print("  [storage_base_path] / [client_documents_folder] / [customer_code] / [policy_id or 'general']")
    
    print("\nExample for customer 'ABC123', policy '12345':")
    print(f"  With Policy    : PROJECT_ROOT/{storage_base}/{client_docs_folder}/ABC123/12345/")
    print(f"  Without Policy : PROJECT_ROOT/{storage_base}/{client_docs_folder}/ABC123/general/")
    
    print("\nAll Documents (regular + certificates) use the SAME folder structure:")
    print(f"  - Client documents: PROJECT_ROOT/{storage_base}/{client_docs_folder}/ABC123/12345/")
    print(f"  - Certificates    : PROJECT_ROOT/{storage_base}/{client_docs_folder}/ABC123/12345/")
    
    print("\n" + "=" * 70)
    print("NOTES:")
    print("=" * 70)
    print("• Relative paths (e.g., 'docs') are relative to PROJECT_ROOT")
    print("• Absolute paths (e.g., '/mnt/storage') use filesystem root")
    print("• Customer code subfolder is ALWAYS created automatically")
    print("• Policy ID subfolder is ALWAYS added (or 'general' if no policy)")
    print("• Certificates and documents share the SAME folder structure")
    print("• Change settings via /admin/system-settings UI")
    print("=" * 70)
