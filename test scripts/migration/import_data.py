"""
Import script for commapp_export.json data.
Maps clients, terms (policies), and events from the JSON export to the database.

Updated to handle the new JSON structure from commapp_export.
"""
import json
import sys
from datetime import datetime
from decimal import Decimal
from app import create_app
from app.extensions import db
import models

def parse_date(date_str):
    """Parse date string to date object"""
    if not date_str:
        return None
    try:
        return datetime.strptime(date_str, "%Y-%m-%d").date()
    except:
        return None

def import_client(client_data):
    """Import a single client and return the Client object"""
    customer_code = str(client_data['customer_code']).zfill(6)  # Ensure 6 digits
    
    # Check if client exists
    existing_client = models.Client.query.filter_by(customer_code=customer_code).first()
    
    if existing_client:
        print(f"  Client {customer_code} ({client_data.get('name', 'N/A')}) already exists, updating...")
        client = existing_client
    else:
        print(f"  Creating client {customer_code}: {client_data.get('name', 'N/A')}")
        client = models.Client(customer_code=customer_code)
    
    # Update client fields
    client.name = client_data.get('name', '')
    client.active = client_data.get('active', True)
    client.customer_type = client_data.get('customer_type')
    client.first_name = client_data.get('first_name')
    client.last_name = client_data.get('last_name')
    client.first_name_2 = client_data.get('first_name_2')
    client.last_name_2 = client_data.get('last_name_2')
    client.company_name = client_data.get('company_name')
    client.contact = client_data.get('contact')
    client.phone = client_data.get('phone')
    client.email = client_data.get('email')
    client.address = client_data.get('address')
    client.address1 = client_data.get('address1')
    client.address2 = client_data.get('address2')
    client.city = client_data.get('city')
    client.province = client_data.get('province')
    client.postal_code = client_data.get('postal_code')
    
    # Handle created_at
    if client_data.get('created_at'):
        client.created_at = parse_date(client_data['created_at'])
    
    # Handle _version for optimistic locking
    if '_version' in client_data:
        client._version = client_data['_version']
    
    if not existing_client:
        db.session.add(client)
    
    return client

def import_policy(term_data, client_customer_code):
    """Import a single policy (term) and return the Policy object"""
    # Generate a policy number from the term data
    # Using term_id and dates to create a unique identifier
    term_id = term_data.get('id')
    start_date = parse_date(term_data.get('start_date'))
    expiry_date = parse_date(term_data.get('expiry_date'))
    
    if not start_date or not expiry_date:
        print(f"    WARNING: Term {term_id} missing dates, skipping")
        return None
    
    # Use the policy_number from JSON if available, otherwise create one
    policy_number = term_data.get('policy_number')
    if not policy_number:
        policy_number = f"POLICY-{client_customer_code}-{term_id}"
    
    # Check if policy exists
    existing_policy = models.Policy.query.filter_by(
        policy_number=policy_number
    ).first()
    
    if existing_policy:
        print(f"    Policy {policy_number} already exists, updating...")
        policy = existing_policy
    else:
        print(f"    Creating policy {policy_number}")
        policy = models.Policy(policy_number=policy_number)
    
    # Update policy fields
    policy.client_customer_code = client_customer_code
    policy.start_date = start_date
    policy.expiry_date = expiry_date
    policy.is_renewal = term_data.get('is_renewal', False)
    
    # Map line_of_business_id to policy_type
    lob_id = term_data.get('line_of_business_id')
    if lob_id:
        policy.line_of_business_id = lob_id
    
    # Insurance company
    ins_company_id = term_data.get('insurance_company_id')
    if ins_company_id:
        policy.insurance_company_id = ins_company_id
    
    # Premium and commission data
    premium = term_data.get('premium')
    if premium is not None:
        policy.premium = Decimal(str(premium))
    
    commission_rate = term_data.get('commission_rate')
    if commission_rate is not None:
        policy.commission_rate = Decimal(str(commission_rate))
    
    actual_commission = term_data.get('actual_commission')
    if actual_commission is not None:
        policy.actual_commission = Decimal(str(actual_commission))
    
    # Set statement_month if available in term data
    statement_month_str = term_data.get('statement_month')
    if statement_month_str:
        # statement_month can be YYYY-MM or YYYY-MM-DD format
        if len(statement_month_str) > 7:
            policy.statement_month = parse_date(statement_month_str)
        else:
            policy.statement_month = parse_date(statement_month_str + "-01")
    
    # Use events to determine latest_premium if not provided
    if term_data.get('events'):
        # Calculate cumulative premium from events
        cumulative_premium = Decimal('0')
        for event in term_data['events']:
            event_premium = event.get('premium')
            if event_premium is not None:
                cumulative_premium += Decimal(str(event_premium))
        
        if cumulative_premium != 0:
            policy.latest_premium = cumulative_premium
        elif policy.premium:
            policy.latest_premium = policy.premium
    elif policy.premium:
        policy.latest_premium = policy.premium
    
    # Check if policy is expired
    policy.is_active = term_data.get('is_active', True)
    if policy.expiry_date and policy.expiry_date < datetime.now().date():
        policy.is_active = False
        print(f"      Policy expired on {policy.expiry_date}, marking as inactive")
    
    policy.created_at = parse_date(term_data.get('created_at')) or datetime.now().date()
    
    # Handle _version for optimistic locking
    if '_version' in term_data:
        policy._version = term_data['_version']
    
    if not existing_policy:
        db.session.add(policy)
    
    # Flush to get policy.id for events
    db.session.flush()
    
    return policy

def import_event(event_data, policy, client_customer_code):
    """Import a single policy event"""
    event_id = event_data.get('id')
    
    # Check if event exists (by original id combined with policy_id)
    # Since event IDs might not be unique across all policies, we check policy_id + event characteristics
    start_date = parse_date(event_data.get('start_date'))
    statement_month = event_data.get('statement_month')
    transaction_type = event_data.get('transaction_type')
    
    existing_event = models.PolicyEvent.query.filter_by(
        policy_id=policy.id,
        transaction_type=transaction_type,
        start_date=start_date,
        statement_month=statement_month
    ).first()
    
    if existing_event:
        print(f"      Event {event_id} ({transaction_type}) already exists, skipping")
        return existing_event
    
    print(f"      Creating event {event_id}: {transaction_type}")
    
    event = models.PolicyEvent()
    event.policy_id = policy.id
    event.client_customer_code = client_customer_code
    event.policy_number = policy.policy_number
    event.transaction_type = transaction_type
    event.start_date = start_date
    event.expiry_date = parse_date(event_data.get('expiry_date'))
    
    # Transaction date if available
    transaction_date = event_data.get('transaction_date')
    if transaction_date:
        event.transaction_date = parse_date(transaction_date)
    
    # Premium
    premium = event_data.get('premium')
    if premium is not None:
        event.premium = Decimal(str(premium))
    
    # Commission rate
    commission_rate = event_data.get('commission_rate')
    if commission_rate is not None:
        event.commission_rate = Decimal(str(commission_rate))
    
    # Actual commission (already the agent's share from the export)
    actual_comm = event_data.get('actual_commission')
    if actual_comm is not None:
        event.actual_commission = Decimal(str(actual_comm))
    
    # Line of business
    lob_id = event_data.get('line_of_business_id')
    if lob_id:
        event.line_of_business_id = lob_id
    
    # Insurance company
    ins_company_id = event_data.get('insurance_company_id')
    if ins_company_id:
        event.insurance_company_id = ins_company_id
    
    # Statement month (already in YYYY-MM format)
    event.statement_month = statement_month
    
    # Handle created_at and deleted_at
    if event_data.get('created_at'):
        event.created_at = parse_date(event_data['created_at'])
    if event_data.get('deleted_at'):
        event.deleted_at = parse_date(event_data['deleted_at'])
    
    db.session.add(event)
    return event

def import_data(json_file_path):
    """Main import function"""
    print(f"Loading data from {json_file_path}...")
    
    with open(json_file_path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    clients_data = data.get('clients', [])
    print(f"Found {len(clients_data)} clients to import")
    
    stats = {
        'clients': 0,
        'policies': 0,
        'events': 0,
        'errors': 0
    }
    
    for i, client_data in enumerate(clients_data, 1):
        try:
            print(f"\n[{i}/{len(clients_data)}] Processing client {client_data.get('customer_code')}...")
            
            # Import client
            client = import_client(client_data)
            stats['clients'] += 1
            
            # Import terms (policies)
            terms = client_data.get('terms', [])
            for term_data in terms:
                try:
                    policy = import_policy(term_data, client.customer_code)
                    if policy:
                        stats['policies'] += 1
                        
                        # Import events
                        events = term_data.get('events', [])
                        for event_data in events:
                            try:
                                import_event(event_data, policy, client.customer_code)
                                stats['events'] += 1
                            except Exception as e:
                                print(f"        ERROR importing event {event_data.get('id')}: {e}")
                                stats['errors'] += 1
                
                except Exception as e:
                    print(f"      ERROR importing term {term_data.get('id')}: {e}")
                    stats['errors'] += 1
            
            # Commit after each client to avoid losing all progress on error
            db.session.commit()
            
        except Exception as e:
            print(f"  ERROR importing client {client_data.get('customer_code')}: {e}")
            db.session.rollback()
            stats['errors'] += 1
    
    print("\n" + "="*60)
    print("Import Summary:")
    print(f"  Clients:  {stats['clients']}")
    print(f"  Policies: {stats['policies']}")
    print(f"  Events:   {stats['events']}")
    print(f"  Errors:   {stats['errors']}")
    print("="*60)

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python import_data.py <path_to_json_file>")
        sys.exit(1)
    
    json_file = sys.argv[1]
    
    app = create_app()
    with app.app_context():
        import_data(json_file)
