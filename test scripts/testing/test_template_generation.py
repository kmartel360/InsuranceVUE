"""
Test Template Generation Script

Tests the migrated templates by generating documents with real policy data.
"""

from app import create_app
from models import DocumentTemplate, Client, Policy, CommercialCoverage
from app.utils.template_service import TemplateService
from app.utils.field_resolver import FieldResolver
import json


def test_template_generation(template_id, client_code, policy_id=None):
    """Test generation for a specific template."""
    
    app = create_app()
    with app.app_context():
        # Get template
        template = DocumentTemplate.query.get(template_id)
        if not template:
            print(f"❌ Template {template_id} not found")
            return False
        
        print(f"\n{'='*80}")
        print(f"Testing: {template.name} (ID: {template_id})")
        print(f"{'='*80}")
        
        # Get client
        client = Client.query.filter_by(customer_code=client_code).first()
        if not client:
            print(f"❌ Client {client_code} not found")
            return False
        
        print(f"✅ Client: {client.name} ({client.customer_code})")
        
        # Get policy if required
        policy = None
        if policy_id:
            policy = Policy.query.get(policy_id)
            if not policy:
                print(f"❌ Policy {policy_id} not found")
                return False
            print(f"✅ Policy: {policy.policy_number} (ID: {policy.id})")
        
        # Test field resolution
        print(f"\n📋 Testing Field Resolution:")
        field_mappings = json.loads(template.field_mappings) if template.field_mappings else {}
        database_fields = field_mappings.get('database_fields', [])
        
        resolved_count = 0
        failed_count = 0
        
        for field_mapping in database_fields[:10]:  # Test first 10 fields
            var_name = field_mapping['variable_name']
            table = field_mapping['source_table']
            field = field_mapping['source_field']
            
            try:
                value = FieldResolver.resolve(table, field, client_code, policy_id)
                if value:
                    print(f"   ✅ {var_name}: '{str(value)[:50]}{'...' if len(str(value)) > 50 else ''}'")
                    resolved_count += 1
                else:
                    print(f"   ⚠️  {var_name}: (empty)")
                    resolved_count += 1
            except Exception as e:
                print(f"   ❌ {var_name}: Error - {str(e)[:60]}")
                failed_count += 1
        
        if len(database_fields) > 10:
            print(f"   ... ({len(database_fields) - 10} more fields)")
        
        print(f"\n📊 Field Resolution Summary:")
        print(f"   Total Fields: {len(database_fields)}")
        print(f"   Resolved: {resolved_count}")
        print(f"   Failed: {failed_count}")
        
        # Test document generation
        print(f"\n🔨 Testing Document Generation:")
        try:
            result = TemplateService.generate_document(
                template_id=template_id,
                client_code=client_code,
                policy_id=policy_id,
                custom_values={},
                generated_by="test_script"
            )
            
            print(f"   ✅ Document generated successfully!")
            print(f"   📄 File: {result['document'].file_path}")
            print(f"   🆔 Document ID: {result['document'].id}")
            print(f"   📝 Log ID: {result['log'].id}")
            
            return True
            
        except Exception as e:
            print(f"   ❌ Generation failed: {e}")
            import traceback
            traceback.print_exc()
            return False


def list_available_data():
    """List available clients and policies for testing."""
    
    app = create_app()
    with app.app_context():
        print("\n" + "="*80)
        print("AVAILABLE TEST DATA")
        print("="*80)
        
        # List clients
        clients = Client.query.filter_by(active=True).limit(5).all()
        print("\n📋 Clients:")
        for c in clients:
            print(f"   - {c.customer_code}: {c.name}")
        
        # List policies
        policies = Policy.query.filter_by(is_active=True).limit(5).all()
        print("\n📋 Policies:")
        for p in policies:
            print(f"   - ID {p.id}: {p.policy_number} (Client: {p.client_customer_code})")
        
        # List templates
        templates = DocumentTemplate.query.filter_by(is_active=True).all()
        print("\n📋 Migrated Templates:")
        for t in templates:
            print(f"   - ID {t.id}: {t.name} ({t.category})")


def main():
    """Main test function."""
    print("="*80)
    print("PHASE 3: TEMPLATE GENERATION TESTING")
    print("="*80)
    
    # List available data
    list_available_data()
    
    print("\n" + "="*80)
    print("INTERACTIVE TEST MODE")
    print("="*80)
    print("You can now test template generation interactively.")
    print("\nCommands:")
    print("  test <template_id> <client_code> [policy_id]")
    print("  list - Show available data")
    print("  quit - Exit")
    print()
    
    while True:
        try:
            cmd = input(">>> ").strip()
            
            if not cmd:
                continue
            
            if cmd.lower() in ['quit', 'exit', 'q']:
                break
            
            if cmd.lower() == 'list':
                list_available_data()
                continue
            
            parts = cmd.split()
            if parts[0].lower() == 'test':
                if len(parts) < 3:
                    print("❌ Usage: test <template_id> <client_code> [policy_id]")
                    continue
                
                template_id = int(parts[1])
                client_code = parts[2]
                policy_id = int(parts[3]) if len(parts) > 3 else None
                
                test_template_generation(template_id, client_code, policy_id)
            else:
                print("❌ Unknown command. Use 'test', 'list', or 'quit'")
        
        except KeyboardInterrupt:
            print("\n\nExiting...")
            break
        except Exception as e:
            print(f"❌ Error: {e}")


if __name__ == "__main__":
    main()
