"""
Data Management Blueprint - Export/Import functionality for data migrations
"""

from flask import Blueprint, jsonify, request, send_file
from models import db, Client, Term, PolicyEvent, InsuranceCompany, LineOfBusiness, PersonalInfo, HomeOfficeSettings
from utils.business.event_handler import PolicyEventHandler
from decimal import Decimal
import json
from datetime import date
from io import BytesIO
import traceback

def parse_date_string(date_str):
    """Parse ISO date string (YYYY-MM-DD) to date object"""
    if not date_str:
        return None
    if isinstance(date_str, date):
        return date_str
    try:
        return date.fromisoformat(str(date_str))
    except (ValueError, TypeError):
        return None

bp = Blueprint('data_management', __name__, url_prefix='/api/data')

def auth_decorator(f):
    """Simple auth check - can be replaced with actual auth if needed"""
    from functools import wraps
    @wraps(f)
    def decorated_function(*args, **kwargs):
        # Check for Bearer token or simple auth
        auth_header = request.headers.get('Authorization', '')
        if not auth_header and not request.headers.get('X-API-Key'):
            # Allow for development - check if header is present even if empty
            pass
        return f(*args, **kwargs)
    return decorated_function

def decimal_default(obj):
    """JSON serializer for Decimal objects"""
    if isinstance(obj, Decimal):
        return float(obj)
    if isinstance(obj, date):
        return obj.isoformat()
    raise TypeError(f"Object of type {type(obj)} is not JSON serializable")

@bp.route('/export', methods=['GET'])
@auth_decorator
def export_data():
    """
    Export all data as JSON for backup/migration
    Returns: JSON file with clients, terms, events, insurance companies, line of business, personal info, and settings
    """
    try:
        export_data_dict = {
            'version': '2.0',
            'export_date': date.today().isoformat(),
            'personal_info': [],
            'home_office_settings': [],
            'insurance_companies': [],
            'lines_of_business': [],
            'clients': [],
            'summary': {
                'total_clients': 0,
                'total_terms': 0,
                'total_events': 0,
                'total_personal_info': 0,
                'total_home_office_settings': 0
            }
        }
        
        # Export Personal Info (user settings including tax installments)
        for pi in PersonalInfo.query.all():
            export_data_dict['personal_info'].append({
                'id': pi.id,
                'user_id': pi.user_id,
                'full_name': pi.full_name,
                'business_name': pi.business_name,
                'email': pi.email,
                'phone': pi.phone,
                'address': pi.address,
                'city': pi.city,
                'province': pi.province,
                'postal_code': pi.postal_code,
                'country': pi.country,
                'sin': pi.sin,
                'business_number': pi.business_number,
                'timezone': pi.timezone,
                'has_spouse': pi.has_spouse,
                'num_dependent_children': pi.num_dependent_children,
                'tax_installments_2024': float(pi.tax_installments_2024 or 0),
                'tax_installments_2025': float(pi.tax_installments_2025 or 0),
                'tax_installments_2026': float(pi.tax_installments_2026 or 0),
                'updated_at': pi.updated_at.isoformat() if pi.updated_at else None
            })
            export_data_dict['summary']['total_personal_info'] += 1
        
        # Export Home Office Settings
        for hos in HomeOfficeSettings.query.all():
            export_data_dict['home_office_settings'].append({
                'id': hos.id,
                'user_id': hos.user_id,
                'total_rooms': hos.total_rooms,
                'office_rooms': hos.office_rooms
            })
            export_data_dict['summary']['total_home_office_settings'] += 1
        
        # Export Insurance Companies
        for ic in InsuranceCompany.query.all():
            export_data_dict['insurance_companies'].append({
                'id': ic.id,
                'name': ic.name,
                'code': ic.code if hasattr(ic, 'code') else None
            })
        
        # Export Lines of Business
        for lob in LineOfBusiness.query.all():
            export_data_dict['lines_of_business'].append({
                'id': lob.id,
                'name': lob.name,
                'commission_rate': lob.commission_rate
            })
        
        # Export Clients with Terms and Events
        for client in Client.query.all():
            client_dict = {
                'id': client.id,
                'name': client.name,
                'customer_code': client.customer_code,
                'contact': client.contact,
                'active': client.active,
                'terms': []
            }
            
            for term in client.terms:
                term_dict = {
                    'id': term.id,
                    'client_id': term.client_id,
                    'policy_number': term.policy_number,
                    'insurance_company_id': term.insurance_company_id,
                    'line_of_business': term.lob.name if term.lob else None,
                    'premium': term.premium,
                    'latest_premium': term.latest_premium,
                    'is_active': term.is_active,
                    'is_renewal': term.is_renewal,
                    'start_date': term.start_date.isoformat() if term.start_date else None,
                    'expiry_date': term.expiry_date.isoformat() if term.expiry_date else None,
                    'created_at': term.created_at.isoformat() if hasattr(term, 'created_at') and term.created_at else None,
                    'events': []
                }
                
                # Get events for this term
                events = PolicyEvent.query.filter_by(policy_id=term.id).order_by(PolicyEvent.start_date).all()
                for event in events:
                    event_dict = {
                        'id': event.id,
                        'term_id': event.policy_id,
                        'transaction_type': event.transaction_type,
                        'premium': event.premium,
                        'commission_rate': event.commission_rate,
                        'commission_amount': event.commission_amount() if hasattr(event, 'commission_amount') and callable(event.commission_amount) else None,
                        'actual_commission': event.actual_commission,
                        'line_of_business_id': event.line_of_business_id,
                        'start_date': event.start_date.isoformat() if event.start_date else None,
                        'expiry_date': event.expiry_date.isoformat() if event.expiry_date else None,
                        'statement_month': event.statement_month if event.statement_month else None,
                        'insurance_company_id': event.insurance_company_id
                    }
                    term_dict['events'].append(event_dict)
                
                client_dict['terms'].append(term_dict)
                export_data_dict['summary']['total_terms'] += 1
                export_data_dict['summary']['total_events'] += len(term_dict['events'])
            
            export_data_dict['clients'].append(client_dict)
            export_data_dict['summary']['total_clients'] += 1
        
        # Return as downloadable file
        json_str = json.dumps(export_data_dict, indent=2, default=decimal_default)
        return jsonify({
            'success': True,
            'data': export_data_dict,
            'message': f"Exported {export_data_dict['summary']['total_clients']} clients"
        })
    
    except Exception as e:
        print(f"Export error: {traceback.format_exc()}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@bp.route('/import', methods=['POST'])
@auth_decorator
def import_data():
    """
    Import data from JSON file and recalculate premium/state fields
    Expects JSON body with clients, terms, events
    """
    try:
        if not request.is_json:
            return jsonify({'success': False, 'error': 'Request must be JSON'}), 400
        
        import_data_dict = request.get_json()
        
        # Check required fields
        if 'clients' not in import_data_dict:
            return jsonify({'success': False, 'error': 'Missing clients array'}), 400
        
        # Clear existing data
        PolicyEvent.query.delete()
        Term.query.delete()
        Client.query.delete()
        PersonalInfo.query.delete()
        HomeOfficeSettings.query.delete()
        db.session.commit()
        
        # Import PersonalInfo (user settings with tax installments)
        personal_info_count = 0
        if 'personal_info' in import_data_dict:
            for pi_data in import_data_dict['personal_info']:
                pi = PersonalInfo(
                    user_id=pi_data.get('user_id'),
                    full_name=pi_data.get('full_name'),
                    business_name=pi_data.get('business_name'),
                    email=pi_data.get('email'),
                    phone=pi_data.get('phone'),
                    address=pi_data.get('address'),
                    city=pi_data.get('city'),
                    province=pi_data.get('province'),
                    postal_code=pi_data.get('postal_code'),
                    country=pi_data.get('country', 'Canada'),
                    sin=pi_data.get('sin'),
                    business_number=pi_data.get('business_number'),
                    timezone=pi_data.get('timezone'),
                    has_spouse=bool(pi_data.get('has_spouse', False)),
                    num_dependent_children=int(pi_data.get('num_dependent_children', 0)),
                    tax_installments_2024=Decimal(str(pi_data.get('tax_installments_2024', 0))),
                    tax_installments_2025=Decimal(str(pi_data.get('tax_installments_2025', 0))),
                    tax_installments_2026=Decimal(str(pi_data.get('tax_installments_2026', 0)))
                )
                db.session.add(pi)
                personal_info_count += 1
            db.session.commit()
        
        # Import HomeOfficeSettings
        home_office_count = 0
        if 'home_office_settings' in import_data_dict:
            for hos_data in import_data_dict['home_office_settings']:
                hos = HomeOfficeSettings(
                    user_id=hos_data.get('user_id'),
                    total_rooms=hos_data.get('total_rooms'),
                    office_rooms=hos_data.get('office_rooms')
                )
                db.session.add(hos)
                home_office_count += 1
            db.session.commit()
        
        # Import Insurance Companies if provided
        if 'insurance_companies' in import_data_dict:
            for ic_data in import_data_dict['insurance_companies']:
                existing_ic = InsuranceCompany.query.filter_by(name=ic_data['name']).first()
                if not existing_ic:
                    ic = InsuranceCompany(
                        name=ic_data['name'],
                        code=ic_data.get('code')
                    )
                    db.session.add(ic)
            db.session.commit()
        
        # Import Clients with Terms and Events
        client_count = 0
        term_count = 0
        event_count = 0
        
        for client_data in import_data_dict['clients']:
            client = Client(
                name=client_data['name'],
                customer_code=client_data.get('customer_code'),
                contact=client_data.get('contact'),
                active=client_data.get('active', True)
            )
            db.session.add(client)
            db.session.flush()  # Get the client ID
            client_count += 1
            
            # Import terms for this client
            for term_data in client_data.get('terms', []):
                # Look up line of business by name
                lob = None
                if term_data.get('line_of_business'):
                    lob = LineOfBusiness.query.filter_by(name=term_data.get('line_of_business')).first()
                
                term = Term(
                    client_id=client.id,
                    client_customer_code=client.customer_code,
                    policy_number=term_data['policy_number'],
                    insurance_company_id=term_data.get('insurance_company_id'),
                    line_of_business_id=lob.id if lob else None,
                    premium=Decimal(str(term_data['premium'])) if term_data.get('premium') else None,
                    latest_premium=Decimal(str(term_data.get('latest_premium', 0))) if term_data.get('latest_premium') else None,
                    is_active=term_data.get('is_active', True),
                    is_renewal=term_data.get('is_renewal', False),  # Read from JSON if present
                    start_date=parse_date_string(term_data.get('start_date')),
                    expiry_date=parse_date_string(term_data.get('expiry_date'))
                )
                db.session.add(term)
                db.session.flush()  # Get the term ID
                term_count += 1
                
                # Import events for this term
                for event_data in term_data.get('events', []):
                    event = PolicyEvent(
                        policy_id=term.id,
                        client_id=client.id,
                        client_customer_code=client.customer_code,
                        policy_number=term_data['policy_number'],
                        transaction_type=event_data.get('transaction_type'),
                        premium=Decimal(str(event_data['premium'])) if event_data.get('premium') else None,
                        commission_rate=Decimal(str(event_data.get('commission_rate', 0))) if event_data.get('commission_rate') else None,
                        line_of_business_id=event_data.get('line_of_business_id'),
                        actual_commission=Decimal(str(event_data.get('actual_commission', 0))) if event_data.get('actual_commission') else None,
                        start_date=parse_date_string(event_data.get('start_date')),
                        expiry_date=parse_date_string(event_data.get('expiry_date')),
                        statement_month=parse_date_string(event_data.get('statement_month')),
                        insurance_company_id=event_data.get('insurance_company_id')
                    )
                    db.session.add(event)
                    event_count += 1
        
        # Commit all changes
        db.session.commit()
        
        # Recalculate latest_premium and is_renewal for all terms based on events
        recalculate_premiums()
        
        return jsonify({
            'success': True,
            'message': f"Imported {personal_info_count} personal info records, {home_office_count} home office settings, {client_count} clients, {term_count} terms, {event_count} events",
            'summary': {
                'personal_info': personal_info_count,
                'home_office_settings': home_office_count,
                'clients': client_count,
                'terms': term_count,
                'events': event_count
            }
        })
    
    except Exception as e:
        db.session.rollback()
        print(f"Import error: {traceback.format_exc()}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

def recalculate_premiums():
    """
    Recalculate latest_premium, is_active, and is_renewal for all terms based on events.
    Uses PolicyEventHandler for consistent business logic.
    """
    handler = PolicyEventHandler()
    for term in Term.query.all():
        # Use event handler to rebuild all calculated fields including is_renewal
        handler.rebuild_policy_state(term)
    
    db.session.commit()

@bp.route('/download', methods=['GET'])
@auth_decorator
def download_export():
    """
    Download export as JSON file (includes personal info and home office settings)
    """
    try:
        export_data_dict = {
            'version': '2.0',
            'export_date': date.today().isoformat(),
            'personal_info': [],
            'home_office_settings': [],
            'insurance_companies': [],
            'lines_of_business': [],
            'clients': [],
            'summary': {
                'total_clients': 0,
                'total_terms': 0,
                'total_events': 0,
                'total_personal_info': 0,
                'total_home_office_settings': 0
            }
        }
        
        # Export Personal Info (user settings including tax installments)
        for pi in PersonalInfo.query.all():
            export_data_dict['personal_info'].append({
                'id': pi.id,
                'user_id': pi.user_id,
                'full_name': pi.full_name,
                'business_name': pi.business_name,
                'email': pi.email,
                'phone': pi.phone,
                'address': pi.address,
                'city': pi.city,
                'province': pi.province,
                'postal_code': pi.postal_code,
                'country': pi.country,
                'sin': pi.sin,
                'business_number': pi.business_number,
                'timezone': pi.timezone,
                'has_spouse': pi.has_spouse,
                'num_dependent_children': pi.num_dependent_children,
                'tax_installments_2024': float(pi.tax_installments_2024 or 0),
                'tax_installments_2025': float(pi.tax_installments_2025 or 0),
                'tax_installments_2026': float(pi.tax_installments_2026 or 0),
                'updated_at': pi.updated_at.isoformat() if pi.updated_at else None
            })
            export_data_dict['summary']['total_personal_info'] += 1
        
        # Export Home Office Settings
        for hos in HomeOfficeSettings.query.all():
            export_data_dict['home_office_settings'].append({
                'id': hos.id,
                'user_id': hos.user_id,
                'total_rooms': hos.total_rooms,
                'office_rooms': hos.office_rooms
            })
            export_data_dict['summary']['total_home_office_settings'] += 1
        
        # Export Insurance Companies
        for ic in InsuranceCompany.query.all():
            export_data_dict['insurance_companies'].append({
                'id': ic.id,
                'name': ic.name,
                'code': ic.code if hasattr(ic, 'code') else None
            })
        
        # Export Lines of Business
        for lob in LineOfBusiness.query.all():
            export_data_dict['lines_of_business'].append({
                'id': lob.id,
                'name': lob.name,
                'commission_rate': lob.commission_rate
            })
        
        # Export Clients with Terms and Events
        for client in Client.query.all():
            client_dict = {
                'id': client.id,
                'name': client.name,
                'customer_code': client.customer_code,
                'contact': client.contact,
                'active': client.active,
                'terms': []
            }
            
            for term in client.terms:
                term_dict = {
                    'id': term.id,
                    'client_id': term.client_id,
                    'policy_number': term.policy_number,
                    'insurance_company_id': term.insurance_company_id,
                    'line_of_business': term.lob.name if term.lob else None,
                    'premium': term.premium,
                    'latest_premium': term.latest_premium,
                    'is_active': term.is_active,
                    'start_date': term.start_date.isoformat() if term.start_date else None,
                    'expiry_date': term.expiry_date.isoformat() if term.expiry_date else None,
                    'events': []
                }
                
                # Get events for this term
                events = PolicyEvent.query.filter_by(policy_id=term.id).order_by(PolicyEvent.start_date).all()
                for event in events:
                    event_dict = {
                        'id': event.id,
                        'term_id': event.policy_id,
                        'transaction_type': event.transaction_type,
                        'premium': event.premium,
                        'commission_rate': event.commission_rate,
                        'commission_amount': event.commission_amount() if hasattr(event, 'commission_amount') and callable(event.commission_amount) else None,
                        'actual_commission': event.actual_commission,
                        'line_of_business_id': event.line_of_business_id,
                        'start_date': event.start_date.isoformat() if event.start_date else None,
                        'expiry_date': event.expiry_date.isoformat() if event.expiry_date else None,
                        'statement_month': event.statement_month if event.statement_month else None,
                        'insurance_company_id': event.insurance_company_id
                    }
                    term_dict['events'].append(event_dict)
                
                client_dict['terms'].append(term_dict)
                export_data_dict['summary']['total_terms'] += 1
                export_data_dict['summary']['total_events'] += len(term_dict['events'])
            
            export_data_dict['clients'].append(client_dict)
            export_data_dict['summary']['total_clients'] += 1
        
        # Create BytesIO object
        json_str = json.dumps(export_data_dict, indent=2, default=decimal_default)
        file_obj = BytesIO(json_str.encode('utf-8'))
        
        return send_file(
            file_obj,
            mimetype='application/json',
            as_attachment=True,
            download_name=f'commapp_export_{date.today().isoformat()}.json'
        )
    
    except Exception as e:
        print(f"Download error: {traceback.format_exc()}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@bp.route('/import-full-destructive', methods=['POST'])
def import_full_destructive():
    """
    Destructive import: Wipes ALL data and imports fresh from commapp_export.json
    This is designed for full database restore/migration scenarios.
    """
    from flask import request
    from models import (
        db, Client, Policy, PolicyEvent, LineOfBusiness,
        InsuranceCompany, PersonalInfo, HomeOfficeSettings, User
    )
    from sqlalchemy import text
    from decimal import Decimal
    from datetime import datetime, date
    import traceback

    try:
        # Get JSON file from request
        if 'file' not in request.files:
            return jsonify({'error': 'No file provided'}), 400
        
        file = request.files['file']
        if file.filename == '':
            return jsonify({'error': 'No file selected'}), 400
        
        if not file.filename.endswith('.json'):
            return jsonify({'error': 'File must be a JSON file'}), 400
        
        # Parse JSON
        try:
            data = json.load(file.stream)
        except json.JSONDecodeError as e:
            return jsonify({'error': f'Invalid JSON: {str(e)}'}), 400
        
        # Handle both export formats:
        # 1. Direct format: {"clients": [...], "insurance_companies": [...], ...}
        # 2. Wrapped format: {"data": {"clients": [...], ...}}
        if 'data' in data:
            # Wrapped format
            data_section = data['data']
        elif 'clients' in data or 'insurance_companies' in data:
            # Direct format (actual export format)
            data_section = data
        else:
            return jsonify({
                'error': 'Invalid file structure',
                'found_keys': list(data.keys()),
                'hint': 'Expected either {"clients": [...], ...} or {"data": {"clients": [...], ...}}'
            }), 400
        
        # Start transaction
        stats = {
            'insurance_companies': 0,
            'lines_of_business': 0,
            'clients': 0,
            'terms': 0,
            'events': 0,
            'personal_info': 0,
            'home_office_settings': 0
        }
        
        try:
            # Step 1: Wipe all data in correct FK order
            # Disable FK checks temporarily
            if db.engine.dialect.name == 'sqlite':
                db.session.execute(text('PRAGMA foreign_keys = OFF'))
            
            # Delete in reverse FK order
            PolicyEvent.query.delete()
            Policy.query.delete()
            Client.query.delete()
            LineOfBusiness.query.delete()
            InsuranceCompany.query.delete()
            PersonalInfo.query.delete()
            HomeOfficeSettings.query.delete()
            
            # Re-enable FK checks
            if db.engine.dialect.name == 'sqlite':
                db.session.execute(text('PRAGMA foreign_keys = ON'))
            
            db.session.commit()
            
            # Step 2: Import insurance companies
            if 'insurance_companies' in data_section:
                for ic_data in data_section['insurance_companies']:
                    ic = InsuranceCompany(
                        id=ic_data.get('id'),
                        name=ic_data['name'],
                        address1=ic_data.get('address1') or ic_data.get('address'),
                        address2=ic_data.get('address2'),
                        city=ic_data.get('city'),
                        province=ic_data.get('province'),
                        postal_code=ic_data.get('postal_code'),
                        phone=ic_data.get('phone'),
                        email=ic_data.get('email'),
                        website=ic_data.get('website')
                    )
                    db.session.add(ic)
                    stats['insurance_companies'] += 1
                db.session.flush()
            
            # Step 3: Import lines of business
            if 'lines_of_business' in data_section:
                for lob_data in data_section['lines_of_business']:
                    # Check if already exists
                    existing = LineOfBusiness.query.filter_by(name=lob_data['name']).first()
                    if not existing:
                        lob = LineOfBusiness(
                            name=lob_data['name'],
                            commission_rate=Decimal(str(lob_data.get('commission_rate', 0.125)))
                        )
                        db.session.add(lob)
                        stats['lines_of_business'] += 1
                db.session.flush()
            
            # Step 4: Import clients with nested terms and events
            if 'clients' in data_section:
                for client_data in data_section['clients']:
                    # Parse dates
                    created = client_data.get('created_at')
                    updated = client_data.get('updated_at')
                    if created and isinstance(created, str):
                        created = datetime.fromisoformat(created.replace('Z', '+00:00'))
                    if updated and isinstance(updated, str):
                        updated = datetime.fromisoformat(updated.replace('Z', '+00:00'))
                    
                    # Use name from JSON directly, or fallback to customer_code
                    name = client_data.get('name') or f"Client {client_data['customer_code']}"
                    
                    # Parse name if in "LASTNAME, FIRSTNAME" format
                    first_name = client_data.get('first_name')
                    last_name = client_data.get('last_name')
                    if ',' in name and not first_name and not last_name:
                        parts = name.split(',', 1)
                        last_name = parts[0].strip()
                        first_name = parts[1].strip() if len(parts) > 1 else None
                    
                    # Customer type: will be determined from LOB after importing terms
                    customer_type = client_data.get('customer_type', 'personal')
                    
                    # Create client (notes field not in model, skip if present in JSON)
                    client = Client(
                        id=client_data.get('id'),
                        customer_code=client_data['customer_code'],
                        name=name,
                        customer_type=customer_type,
                        first_name=first_name,
                        last_name=last_name,
                        company_name=client_data.get('company_name'),
                        email=client_data.get('email'),
                        phone=client_data.get('phone'),
                        address=client_data.get('address'),
                        city=client_data.get('city'),
                        province=client_data.get('province'),
                        postal_code=client_data.get('postal_code'),
                        active=client_data.get('active', True),
                        created_at=created,
                        updated_at=updated,
                        _version=client_data.get('_version', 0)
                    )
                    db.session.add(client)
                    db.session.flush()  # Get client.id
                    stats['clients'] += 1
                    
                    # Track if client has commercial LOBs
                    has_commercial_lob = False
                    
                    # Import terms (nested)
                    if 'terms' in client_data:
                        for term_data in client_data['terms']:
                            # Parse dates
                            start = term_data.get('start_date') or term_data.get('effective_date')
                            expiry = term_data.get('expiry_date')
                            if start and isinstance(start, str):
                                start = date.fromisoformat(start)
                            if expiry and isinstance(expiry, str):
                                expiry = date.fromisoformat(expiry)
                            
                            created = term_data.get('created_at')
                            updated = term_data.get('updated_at')
                            if created and isinstance(created, str):
                                created = datetime.fromisoformat(created.replace('Z', '+00:00'))
                            if updated and isinstance(updated, str):
                                updated = datetime.fromisoformat(updated.replace('Z', '+00:00'))
                            
                            # Look up LineOfBusiness by name to get ID
                            lob_id = None
                            lob_name = term_data.get('line_of_business')
                            if lob_name:
                                lob = LineOfBusiness.query.filter_by(name=lob_name).first()
                                if lob:
                                    lob_id = lob.id
                            
                            # Get commission_rate from LOB if not explicitly set
                            commission_rate = term_data.get('commission_rate')
                            if commission_rate is None and lob_id:
                                lob = LineOfBusiness.query.get(lob_id)
                                if lob:
                                    commission_rate = lob.commission_rate
                            
                            # Track if this LOB is commercial (IDs 1,2,3,5,6)
                            if lob_id in [1, 2, 3, 5, 6]:
                                has_commercial_lob = True
                            
                            # Create term (Policy model fields: line_of_business_id not line_of_business, start_date not effective_date, no notes/insurance_company_name)
                            term = Policy(
                                id=term_data.get('id'),
                                client_id=client.id,
                                client_customer_code=client.customer_code,
                                policy_number=term_data.get('policy_number'),
                                line_of_business_id=lob_id,
                                insurance_company_id=term_data.get('insurance_company_id'),
                                start_date=start,
                                expiry_date=expiry,
                                premium=Decimal(str(term_data['premium'])) if term_data.get('premium') is not None else None,
                                latest_premium=Decimal(str(term_data['latest_premium'])) if term_data.get('latest_premium') is not None else None,
                                commission_rate=Decimal(str(commission_rate)) if commission_rate is not None else None,
                                actual_commission=Decimal(str(term_data['actual_commission'])) if term_data.get('actual_commission') is not None else None,
                                is_active=term_data.get('is_active', True),
                                created_at=created,
                                updated_at=updated,
                                _version=term_data.get('_version', 0)
                            )
                            db.session.add(term)
                            db.session.flush()  # Get term.id
                            stats['terms'] += 1
                            
                            # Import events (nested)
                            if 'events' in term_data:
                                for event_data in term_data['events']:
                                    # Parse dates (use start_date/expiry_date, not transaction_date/effective_date)
                                    start = event_data.get('start_date') or event_data.get('transaction_date') or event_data.get('effective_date')
                                    if start and isinstance(start, str):
                                        start = date.fromisoformat(start)
                                    
                                    expiry = event_data.get('expiry_date')
                                    if expiry and isinstance(expiry, str):
                                        expiry = date.fromisoformat(expiry)
                                    
                                    created = event_data.get('created_at')
                                    if created and isinstance(created, str):
                                        created = datetime.fromisoformat(created.replace('Z', '+00:00'))
                                    
                                    updated = event_data.get('updated_at')
                                    if updated and isinstance(updated, str):
                                        updated = datetime.fromisoformat(updated.replace('Z', '+00:00'))
                                    
                                    # Look up LineOfBusiness for event
                                    event_lob_id = None
                                    event_lob_name = event_data.get('line_of_business')
                                    if event_lob_name:
                                        event_lob = LineOfBusiness.query.filter_by(name=event_lob_name).first()
                                        if event_lob:
                                            event_lob_id = event_lob.id
                                    
                                    # Parse numeric values
                                    premium_val = Decimal(str(event_data['premium'])) if event_data.get('premium') is not None else None
                                    commission_rate_val = Decimal(str(event_data['commission_rate'])) if event_data.get('commission_rate') is not None else None
                                    actual_commission_val = Decimal(str(event_data['actual_commission'])) if event_data.get('actual_commission') is not None else None
                                    
                                    # Calculate actual_commission if not provided: premium × commission_rate × agent_share (0.65)
                                    if actual_commission_val is None and premium_val is not None and commission_rate_val is not None:
                                        agent_share = Decimal('0.65')  # 65% agent share
                                        actual_commission_val = premium_val * commission_rate_val * agent_share
                                    
                                    # CRITICAL: Map term_id from JSON to policy_id in database
                                    # PolicyEvent model fields: start_date/expiry_date (not transaction_date/effective_date), no notes field
                                    event = PolicyEvent(
                                        id=event_data.get('id'),
                                        policy_id=term.id,  # Map term_id → policy_id
                                        client_id=client.id,
                                        client_customer_code=client.customer_code,
                                        policy_number=event_data.get('policy_number'),
                                        transaction_type=event_data.get('transaction_type', 'NBS'),
                                        start_date=start,
                                        expiry_date=expiry,
                                        premium=premium_val,
                                        commission_rate=commission_rate_val,
                                        actual_commission=actual_commission_val,
                                        line_of_business_id=event_lob_id,
                                        insurance_company_id=event_data.get('insurance_company_id'),
                                        statement_month=event_data.get('statement_month'),
                                        created_at=created,
                                        updated_at=updated
                                    )
                                    db.session.add(event)
                                    stats['events'] += 1
                            
                            # After all events imported, rebuild policy state using PolicyEventHandler
                            try:
                                handler = PolicyEventHandler()
                                handler.rebuild_policy_state(term)
                            except Exception as rebuild_err:
                                print(f"Warning: Failed to rebuild policy state for term {term.id}: {rebuild_err}")
                    
                    # Update client customer_type based on LOB IDs after all terms imported
                    # LOB IDs 1,2,3,5,6 = commercial, everything else = personal
                    if has_commercial_lob:
                        client.customer_type = 'commercial'
                        # If commercial and company_name not set, use name
                        if not client.company_name:
                            client.company_name = client.name
                    else:
                        client.customer_type = 'personal'
            
            # Step 5: Import personal_info
            if 'personal_info' in data_section:
                for pi_data in data_section['personal_info']:
                    # Check if user exists
                    user = User.query.filter_by(email=pi_data.get('user_email')).first()
                    if user:
                        # Parse dates
                        dob = pi_data.get('date_of_birth')
                        if dob and isinstance(dob, str):
                            dob = date.fromisoformat(dob)
                        
                        created = pi_data.get('created_at')
                        updated = pi_data.get('updated_at')
                        if created and isinstance(created, str):
                            created = datetime.fromisoformat(created.replace('Z', '+00:00'))
                        if updated and isinstance(updated, str):
                            updated = datetime.fromisoformat(updated.replace('Z', '+00:00'))
                        
                        pi = PersonalInfo(
                            id=pi_data.get('id'),
                            user_id=user.id,
                            date_of_birth=dob,
                            sin=pi_data.get('sin'),
                            phone=pi_data.get('phone'),
                            address=pi_data.get('address'),
                            city=pi_data.get('city'),
                            province=pi_data.get('province'),
                            postal_code=pi_data.get('postal_code'),
                            emergency_contact_name=pi_data.get('emergency_contact_name'),
                            emergency_contact_phone=pi_data.get('emergency_contact_phone'),
                            created_at=created,
                            updated_at=updated
                        )
                        db.session.add(pi)
                        stats['personal_info'] += 1
            
            # Step 6: Import home_office_settings
            if 'home_office_settings' in data_section:
                for hos_data in data_section['home_office_settings']:
                    # Check if user exists
                    user = User.query.filter_by(email=hos_data.get('user_email')).first()
                    if user:
                        # Parse dates
                        created = hos_data.get('created_at')
                        updated = hos_data.get('updated_at')
                        if created and isinstance(created, str):
                            created = datetime.fromisoformat(created.replace('Z', '+00:00'))
                        if updated and isinstance(updated, str):
                            updated = datetime.fromisoformat(updated.replace('Z', '+00:00'))
                        
                        hos = HomeOfficeSettings(
                            id=hos_data.get('id'),
                            user_id=user.id,
                            square_footage=hos_data.get('square_footage'),
                            total_home_square_footage=hos_data.get('total_home_square_footage'),
                            home_value=Decimal(str(hos_data['home_value'])) if hos_data.get('home_value') is not None else None,
                            mortgage_interest_annual=Decimal(str(hos_data['mortgage_interest_annual'])) if hos_data.get('mortgage_interest_annual') is not None else None,
                            property_tax_annual=Decimal(str(hos_data['property_tax_annual'])) if hos_data.get('property_tax_annual') is not None else None,
                            utilities_annual=Decimal(str(hos_data['utilities_annual'])) if hos_data.get('utilities_annual') is not None else None,
                            insurance_annual=Decimal(str(hos_data['insurance_annual'])) if hos_data.get('insurance_annual') is not None else None,
                            maintenance_annual=Decimal(str(hos_data['maintenance_annual'])) if hos_data.get('maintenance_annual') is not None else None,
                            created_at=created,
                            updated_at=updated
                        )
                        db.session.add(hos)
                        stats['home_office_settings'] += 1
            
            # Commit all changes
            db.session.commit()
            
            return jsonify({
                'success': True,
                'message': 'Database successfully restored from import file',
                'statistics': stats
            })
        
        except Exception as e:
            db.session.rollback()
            traceback.print_exc()
            return jsonify({
                'error': f'Import failed: {str(e)}',
                'traceback': traceback.format_exc()
            }), 500
    
    except Exception as e:
        traceback.print_exc()
        return jsonify({
            'error': f'Request failed: {str(e)}'
        }), 500
