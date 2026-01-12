from typing import Callable
from decimal import Decimal
from datetime import datetime, date
from flask import Blueprint, request, jsonify, current_app
from flasgger import swag_from

from models import db, Term, PolicyEvent, Client, LineOfBusiness, CommercialCoverage, InsuranceCompany
from utils.formatters import format_currency
from utils.pagination import paginate, get_sort_params, apply_sorting
from utils.filters import apply_filters
from utils.optimistic_locking import check_version, increment_version
from utils.query_optimization import optimize_term_query
from utils.business.event_handler import PolicyEventHandler


def _parse_date(s):
    if not s:
        return None
    try:
        if isinstance(s, date):
            return s
        return datetime.strptime(s, "%Y-%m-%d").date()
    except Exception:
        try:
            return datetime.fromisoformat(s).date()
        except Exception:
            return None


def _term_to_dict(t: Term, include_events=False):
    try:
        premium = float(t.premium or 0)
    except Exception:
        premium = 0.0
    try:
        commission_rate = float(t.commission_rate or 0)
    except Exception:
        commission_rate = 0.0
    commission_amount = premium * commission_rate
    paid_commission = (
        float(t.actual_commission) if getattr(t, "actual_commission", None) is not None else commission_amount * float(PolicyEvent.AGENT_COMMISSION_SHARE)
    )
    data = {
        "id": t.id,
        "client_id": getattr(t, "client_id", None) if hasattr(t, "client_id") else getattr(t, "client_customer_code", None),
        "client_customer_code": getattr(t, "client_customer_code", None) if hasattr(t, "client_customer_code") else None,
        "policy_number": t.policy_number,
        "line_of_business": t.lob.name if t.lob else None,
        "line_of_business_id": t.line_of_business_id,
        "start_date": t.start_date.isoformat() if getattr(t, "start_date", None) else None,
        "expiry_date": t.expiry_date.isoformat() if getattr(t, "expiry_date", None) else None,
        "is_renewal": bool(t.is_renewal),
        "premium": float(round(premium, 2)) if t.premium is not None else None,
        "is_active": bool(getattr(t, "is_active", getattr(t, "active", True))),
        "latest_premium": float(round(float(t.latest_premium), 2)) if getattr(t, "latest_premium", None) is not None else None,
        "actual_commission": float(round(float(t.actual_commission), 2)) if getattr(t, "actual_commission", None) is not None else None,
        "commission_rate": float(t.commission_rate or 0) if t.commission_rate is not None else None,
        "statement_month": t.statement_month.isoformat() if getattr(t, "statement_month", None) else None,
        "insurance_company": t.insurance_company_rel.name if t.insurance_company_rel else None,
        "insurance_company_id": t.insurance_company_id,
        "events_json": t.events_json if hasattr(t, "events_json") and t.events_json else None,
    }
    if include_events:
        try:
            evs = PolicyEvent.query.filter_by(policy_id=t.id).order_by(PolicyEvent.start_date.asc()).all()
        except Exception:
            evs = []
        def _event_to_dict(e: PolicyEvent):
            try:
                premium_v = float(e.premium or 0)
            except Exception:
                premium_v = 0.0
            try:
                commission_rate_v = float(e.commission_rate or 0)
            except Exception:
                commission_rate_v = 0.0
            commission_amount_v = premium_v * commission_rate_v
            paid_v = (
                float(e.actual_commission) if getattr(e, "actual_commission", None) is not None else commission_amount_v * float(PolicyEvent.AGENT_COMMISSION_SHARE)
            )
            
            # Handle statement_month: can be string (YYYY-MM) or date object
            statement_month_val = None
            if hasattr(e, "statement_month") and e.statement_month:
                if isinstance(e.statement_month, str):
                    statement_month_val = e.statement_month
                elif hasattr(e.statement_month, 'isoformat'):
                    statement_month_val = e.statement_month.isoformat()
            
            return {
                "id": e.id,
                "term_id": e.policy_id,  # Serialize as term_id for frontend compatibility
                "policy_number": e.policy_number,
                "transaction_type": e.transaction_type,
                "start_date": e.start_date.isoformat() if getattr(e, "start_date", None) else None,
                "expiry_date": e.expiry_date.isoformat() if getattr(e, "expiry_date", None) else None,
                "premium": float(round(premium_v, 2)),
                "commission_rate": commission_rate_v,
                "commission_amount": float(round(commission_amount_v, 2)),
                "paid_commission": float(round(paid_v, 2)),
                "actual_commission": float(round(float(e.actual_commission), 2)) if getattr(e, "actual_commission", None) is not None else None,
                "statement_month": statement_month_val,
                "line_of_business": e.lob.name if e.lob else None,
                "line_of_business_id": e.line_of_business_id,
                "insurance_company_id": getattr(e, "insurance_company_id", None),
            }
        data["events"] = [_event_to_dict(ev) for ev in evs]
        # compute aggregated premium from events if available
        try:
            total_prem = 0.0
            for ev in evs:
                try:
                    total_prem += float(ev.premium or 0)
                except Exception:
                    try:
                        total_prem += float(getattr(ev, "premium", 0) or 0)
                    except Exception:
                        pass
            if total_prem > 0:
                data["premium"] = float(round(total_prem, 2))
                try:
                    data["premium_formatted"] = format_currency(float(round(total_prem, 2)))
                except Exception:
                    pass
        except Exception:
            pass
    # include commercial coverage if present
    try:
        cov = CommercialCoverage.query.filter_by(policy_id=t.id).first()
        if cov:
            data.update({k: getattr(cov, k) for k in [
                "general_aggregate", "each_occurrence", "products_and_completed_operations_aggregate",
                "personal_and_advertising_injury_liability", "medical_payments"
            ] if hasattr(cov, k)})
    except Exception:
        pass
    # compute latest_commission: prefer explicit term.actual_commission, else use Term.latest_commission() if available, else paid_commission
    try:
        if getattr(t, "actual_commission", None) is not None:
            latest_val = float(round(float(t.actual_commission), 2))
        elif hasattr(t, "latest_commission"):
            latest_val = float(round(float(t.latest_commission() or 0.0), 2))
        else:
            latest_val = float(round(float(data.get("paid_commission", 0.0)), 2))
    except Exception:
        latest_val = float(round(float(data.get("paid_commission", 0.0)), 2))
    data["latest_commission"] = latest_val
    try:
        data["latest_commission_formatted"] = format_currency(latest_val)
    except Exception:
        pass
    # latest_premium: prefer aggregated premium (from events when included), else term premium
    try:
        latest_premium = float(round(float(data.get("premium", 0.0) or 0.0), 2))
    except Exception:
        latest_premium = 0.0
    data["latest_premium"] = latest_premium
    try:
        data["latest_premium_formatted"] = format_currency(latest_premium)
    except Exception:
        pass
    return data


def register(app):
    bp = Blueprint("terms", __name__)
    auth_decorator: Callable = getattr(app, "jwt_required", lambda f: f)
    
    print(f"[DEBUG] Registering terms blueprint routes...")

    def _get_client_by_id_or_code(identifier):
        """
        Lookup client by integer ID or customer_code (string).
        Supports dual-key architecture after migration.
        """
        # Try as integer ID first (more efficient)
        try:
            client_id = int(identifier)
            client = Client.query.get(client_id)
            if client:
                return client
        except (ValueError, TypeError):
            pass
        
        # Fall back to customer_code lookup
        client = Client.query.filter_by(customer_code=str(identifier)).first()
        return client

    @bp.route("/terms", methods=["GET"])
    @auth_decorator
    @swag_from({
        'tags': ['Terms'],
        'summary': 'List terms',
        'description': 'List all terms with optional pagination, filtering, and includes (events, client).',
        'security': [{'Bearer': []}],
        'parameters': [
            {'name': 'page', 'in': 'query', 'type': 'integer'},
            {'name': 'limit', 'in': 'query', 'type': 'integer'},
            {'name': 'include', 'in': 'query', 'type': 'string', 'description': 'Comma-separated includes: events, client'},
            {'name': 'client_id', 'in': 'query', 'type': 'integer'},
            {'name': 'policy_number', 'in': 'query', 'type': 'string'},
            {'name': 'line_of_business_id', 'in': 'query', 'type': 'integer'},
            {'name': 'is_active', 'in': 'query', 'type': 'string'},
            {'name': 'sort', 'in': 'query', 'type': 'string'},
            {'name': 'order', 'in': 'query', 'type': 'string', 'enum': ['asc', 'desc']}
        ],
        'responses': {200: {'description': 'List of terms (paginated if page/limit provided)'}}
    })
    def list_all_policies():
        """List all policies with optional pagination, sorting, and filtering."""
        # Check if pagination is requested
        use_pagination = request.args.get('page') is not None or request.args.get('limit') is not None
        
        # Get filter parameters
        client_id = request.args.get('client_id', type=int)
        policy_number = request.args.get('policy_number')
        line_of_business_id = request.args.get('line_of_business_id', type=int)
        is_active = request.args.get('is_active')
        
        # Build query
        query = Term.query
        
        # Check if events should be included (for eager loading)
        include = (request.args.get("include") or "").lower()
        include_events = "events" in include
        include_client = "client" in include
        
        # Apply query optimization (eager loading) when including relationships
        if include_events or include_client:
            query = optimize_term_query(query, include_events=include_events, include_client=include_client)
        
        # Apply basic filters (legacy support)
        if client_id:
            query = query.filter(Term.client_id == client_id)
        if policy_number:
            query = query.filter(Term.policy_number.like(f"%{policy_number}%"))
        if line_of_business_id:
            query = query.filter(Term.line_of_business_id == line_of_business_id)
        if is_active is not None:
            active_bool = is_active.lower() in ('true', '1', 'yes')
            query = query.filter(Term.is_active == active_bool)
        
        # Apply advanced filters (supports filter[field_operator]=value)
        query = apply_filters(
            query,
            Term,
            allowed_fields=['policy_number', 'premium', 'commission_rate', 'is_active', 
                            'start_date', 'expiry_date', 'statement_month', 'is_renewal',
                            'line_of_business_id', 'insurance_company_id', 'client_id']
        )
        
        # Get sort parameters
        sort_field, sort_order = get_sort_params(
            allowed_fields=['policy_number', 'start_date', 'expiry_date', 'premium', 'created_at'],
            default_sort='start_date',
            default_order='desc'
        )
        
        # Apply sorting
        query = apply_sorting(query, Term, sort_field, sort_order)
        
        if use_pagination:
            # Paginated response
            pagination_result = paginate(query)
            
            # Serialize terms
            result = [_term_to_dict(t, include_events=include_events) for t in pagination_result.items]
            
            # Return paginated response
            response = pagination_result.to_dict()
            response["data"] = result
            return jsonify(response)
        else:
            # Legacy non-paginated response
            terms = query.all()
            result = [_term_to_dict(t, include_events=include_events) for t in terms]
            return jsonify(result)

    @bp.route("/clients/<string:customer_code>/terms", methods=["GET", "POST"])
    @auth_decorator
    @swag_from({
        'tags': ['Terms'],
        'summary': 'List or create terms for a client',
        'description': 'GET returns policies for a client. POST creates a new term for the client.',
        'security': [{'Bearer': []}],
        'parameters': [
            {'name': 'customer_code', 'in': 'path', 'required': True, 'type': 'string'},
            {'name': 'include', 'in': 'query', 'type': 'string', 'description': 'Comma-separated includes: events'},
            {'name': 'body', 'in': 'body', 'required': False, 'schema': {
                'type': 'object',
                'required': ['policy_number', 'start_date'],
                'properties': {
                    'policy_number': {'type': 'string'},
                    'line_of_business_id': {'type': 'integer'},
                    'start_date': {'type': 'string', 'format': 'date'},
                    'expiry_date': {'type': 'string', 'format': 'date'},
                    'premium': {'type': 'number'},
                    'commission_rate': {'type': 'number'},
                    'actual_commission': {'type': 'number'}
                }
            }}
        ],
        'responses': {200: {'description': 'List of client policies'}, 201: {'description': 'Created term'}, 400: {'description': 'Invalid data'}, 404: {'description': 'Client not found'}}
    })
    def list_or_create_policies(customer_code):
        # Lookup client by ID or customer_code (supports both after migration)
        client = _get_client_by_id_or_code(customer_code)
        if not client:
            return jsonify({"error": f"Client {customer_code} not found"}), 404
        
        if request.method == 'GET':
            include = (request.args.get("include") or "").lower()
            include_events = "events" in include
            # Use client.customer_code for the query (works regardless of how they looked up the client)
            terms = Term.query.filter_by(client_customer_code=client.customer_code).order_by(Term.policy_number.asc(), Term.start_date.desc()).all()
            policies = {}
            for t in terms:
                if t.policy_number not in policies:
                    policies[t.policy_number] = {"policy_number": t.policy_number, "terms": []}
                policies[t.policy_number]["terms"].append(_term_to_dict(t, include_events=include_events))
            return jsonify(list(policies.values()))

        # POST -> create term
        data = request.get_json() or {}
        policy_number = data.get("policy_number")
        line_of_business_id = data.get("line_of_business_id") or data.get("policy_type_id")
        line_of_business_name = data.get("policy_type") or data.get("line_of_business")
        start_date = _parse_date(data.get("start_date"))
        expiry_date = _parse_date(data.get("expiry_date"))
        premium = data.get("premium")
        commission_rate = data.get("commission_rate")
        is_renewal = bool(data.get("is_renewal"))
        statement_month = _parse_date(data.get("statement_month"))
        actual_commission = data.get("actual_commission") or data.get("paid_commission")
        insurance_company_id = data.get("insurance_company_id")
        # Fallback: if insurance_company string provided, try to find or create it
        insurance_company_name = data.get("insurance_company")

        if not policy_number or not start_date:
            return jsonify({"error": "policy_number and start_date required"}), 400

        try:
            premium_val = Decimal(str(premium)) if premium is not None and premium != "" else None
        except Exception:
            return jsonify({"error": "invalid premium"}), 400

        try:
            commission_val = (
                Decimal(str(commission_rate)) if commission_rate is not None and commission_rate != "" else None
            )
        except Exception:
            return jsonify({"error": "invalid commission_rate"}), 400

        try:
            actual_val = (
                Decimal(str(actual_commission)) if actual_commission is not None and actual_commission != "" else None
            )
        except Exception:
            return jsonify({"error": "invalid actual_commission"}), 400

        # Client already looked up at top of function, no need to look up again

        # Resolve LOB id if a name was provided
        lob_row = None
        if not line_of_business_id and line_of_business_name:
            lob_row = LineOfBusiness.query.filter_by(name=line_of_business_name).first()
            if lob_row:
                line_of_business_id = lob_row.id

        if not line_of_business_id:
            return jsonify({"error": "line_of_business_id (policy_type id) is required"}), 400

        try:
            lob_row = lob_row or LineOfBusiness.query.get(line_of_business_id)
        except Exception:
            lob_row = None

        if not lob_row:
            return jsonify({"error": "invalid line_of_business_id"}), 400

        # If commission_rate not provided, use LOB rate
        if commission_val is None:
            commission_val = lob_row.commission_rate

        term = Term(
            client_id=client.id,  # Integer FK for efficient queries
            client_customer_code=client.customer_code,  # External system identifier (PERMANENT)
            policy_number=policy_number,
            line_of_business_id=lob_row.id,
            start_date=(start_date or date.today()),
            expiry_date=expiry_date,
            is_renewal=is_renewal,
            premium=premium_val,
            commission_rate=commission_val,
            actual_commission=actual_val,
            statement_month=statement_month,
            insurance_company_id=insurance_company_id,
        )
        db.session.add(term)
        db.session.commit()
        return jsonify(_term_to_dict(term)), 201

    @bp.route("/terms/<int:term_id>", methods=["GET", "PUT", "DELETE"])
    @auth_decorator
    @swag_from({
        'tags': ['Terms'],
        'summary': 'Get, update, or delete a term',
        'description': 'Retrieve, update, or delete a term by its integer ID.',
        'security': [{'Bearer': []}],
        'parameters': [
            {'name': 'term_id', 'in': 'path', 'required': True, 'type': 'integer'}
        ],
        'responses': {200: {'description': 'Term object'}, 404: {'description': 'Term not found'}, 400: {'description': 'Invalid request'}}
    })
    def policy_detail(term_id):
        policy = Term.query.get_or_404(term_id)
        if request.method == "GET":
            return jsonify(_term_to_dict(policy, include_events=True))
        if request.method == "DELETE":
            db.session.delete(policy)
            db.session.commit()
            return jsonify({"status": "deleted"})
        # PUT
        data = request.get_json() or {}
        
        # Optimistic locking check
        if "_version" in data:
            check_version(policy, data["_version"])
        
        if "policy_number" in data:
            policy.policy_number = data.get("policy_number")
        if "start_date" in data:
            policy.start_date = _parse_date(data.get("start_date"))
        if "expiry_date" in data:
            policy.expiry_date = _parse_date(data.get("expiry_date"))
        if "premium" in data:
            try:
                policy.premium = Decimal(str(data.get("premium"))) if data.get("premium") not in (None, "") else None
            except Exception:
                pass
        if "commission_rate" in data:
            try:
                policy.commission_rate = Decimal(str(data.get("commission_rate"))) if data.get("commission_rate") not in (None, "") else None
            except Exception:
                pass
        if "actual_commission" in data:
            try:
                policy.actual_commission = Decimal(str(data.get("actual_commission"))) if data.get("actual_commission") not in (None, "") else None
            except Exception:
                pass
        if "is_renewal" in data:
            policy.is_renewal = bool(data.get("is_renewal"))
        if "active" in data:
            try:
                policy.active = bool(data.get("active"))
            except Exception:
                pass
        if "insurance_company_id" in data:
            policy.insurance_company_id = data.get("insurance_company_id")
        if "insurance_company" in data:
            policy.insurance_company = data.get("insurance_company")
        
        # Increment version for optimistic locking
        increment_version(policy)
        
        db.session.commit()
        return jsonify(_term_to_dict(policy, include_events=True))

    @bp.route("/terms/<int:term_id>/events", methods=["POST"])
    @auth_decorator
    @swag_from({
        'tags': ['Terms','Events'],
        'summary': 'Create a policy event for a term',
        'description': 'Create an event (transaction) for the specified term and update policy state.',
        'security': [{'Bearer': []}],
        'parameters': [
            {'name': 'term_id', 'in': 'path', 'required': True, 'type': 'integer'},
            {'name': 'body', 'in': 'body', 'required': True, 'schema': {
                'type': 'object',
                'required': ['transaction_type'],
                'properties': {
                    'transaction_type': {'type': 'string'},
                    'start_date': {'type': 'string', 'format': 'date'},
                    'expiry_date': {'type': 'string', 'format': 'date'},
                    'premium': {'type': 'number'},
                    'commission_rate': {'type': 'number'},
                    'actual_commission': {'type': 'number'},
                    'statement_month': {'type': 'string'}
                }
            }}
        ],
        'responses': {201: {'description': 'Event created'}, 400: {'description': 'Invalid data'}, 500: {'description': 'Server error'}}
    })
    def create_event(term_id):
        policy = Term.query.get_or_404(term_id)
        data = request.get_json() or {}
        
        # Use PolicyEventHandler for unified business logic
        handler = PolicyEventHandler()
        
        try:
            # Prepare event data
            event_data = {
                'transaction_type': data.get('transaction_type'),
                'start_date': data.get('start_date'),
                'expiry_date': data.get('expiry_date'),
                'premium': data.get('premium'),
                'commission_rate': data.get('commission_rate'),
                'actual_commission': data.get('actual_commission'),
                'statement_month': data.get('statement_month'),
                'line_of_business_id': data.get('line_of_business_id'),
                'insurance_company_id': data.get('insurance_company_id'),
                'policy_number': data.get('policy_number')
            }
            
            # Create event and update policy state atomically
            ev = handler.create_event(policy, event_data)
            
            db.session.commit()
            return jsonify({"event": ev.id}), 201
            
        except ValueError as e:
            db.session.rollback()
            return jsonify({"error": str(e)}), 400
        except Exception as e:
            db.session.rollback()
            return jsonify({"error": f"Failed to create event: {str(e)}"}), 500

    @bp.route("/events/<int:event_id>", methods=["GET", "PUT", "DELETE"])
    @auth_decorator
    @swag_from({
        'tags': ['Events'],
        'summary': 'Get, update, or delete an event',
        'description': 'Retrieve or modify a policy event by ID.',
        'security': [{'Bearer': []}],
        'parameters': [
            {'name': 'event_id', 'in': 'path', 'required': True, 'type': 'integer'}
        ],
        'responses': {200: {'description': 'Event object'}, 404: {'description': 'Event not found'}}
    })
    def event_detail(event_id):
        ev = PolicyEvent.query.get_or_404(event_id)
        if request.method == "GET":
            # reuse the same event dict structure
            return jsonify({
                "id": ev.id,
                "term_id": ev.policy_id,  # Serialize as term_id for frontend compatibility
                "policy_number": ev.policy_number,
                "transaction_type": ev.transaction_type,
                "start_date": ev.start_date.isoformat() if getattr(ev, "start_date", None) else None,
                "expiry_date": ev.expiry_date.isoformat() if getattr(ev, "expiry_date", None) else None,
                "premium": float(ev.premium or 0),
                "commission_rate": float(ev.commission_rate or 0),
            })
        if request.method == "DELETE":
            # Use event handler to properly update policy state after deletion
            handler = PolicyEventHandler()
            handler.delete_event(ev)
            db.session.commit()
            return jsonify({"status": "deleted"})
        
        # PUT: Update event fields
        data = request.get_json() or {}
        if "transaction_type" in data:
            ev.transaction_type = data.get("transaction_type")
        if "policy_number" in data:
            ev.policy_number = data.get("policy_number")
        if "start_date" in data:
            ev.start_date = _parse_date(data.get("start_date"))
        if "expiry_date" in data:
            ev.expiry_date = _parse_date(data.get("expiry_date"))
        if "premium" in data:
            try:
                ev.premium = Decimal(str(data.get("premium"))) if data.get("premium") not in (None, "") else None
            except Exception:
                pass
        if "commission_rate" in data:
            try:
                ev.commission_rate = Decimal(str(data.get("commission_rate"))) if data.get("commission_rate") not in (None, "") else None
            except Exception:
                pass
        if "actual_commission" in data:
            try:
                ev.actual_commission = Decimal(str(data.get("actual_commission"))) if data.get("actual_commission") not in (None, "") else None
            except Exception:
                pass
        if "line_of_business_id" in data:
            try:
                ev.line_of_business_id = int(data.get("line_of_business_id")) if data.get("line_of_business_id") not in (None, "") else None
            except Exception:
                pass
        if "insurance_company_id" in data:
            try:
                ev.insurance_company_id = int(data.get("insurance_company_id")) if data.get("insurance_company_id") not in (None, "") else None
            except Exception:
                pass
        # Accept statement_month as a date string (YYYY-MM or YYYY-MM-DD); parse into date
        if "statement_month" in data:
            ev.statement_month = _parse_date(data.get("statement_month"))
        
        db.session.flush()
        
        # Rebuild policy state after updating event
        policy = Term.query.get(ev.policy_id)
        if policy:
            handler = PolicyEventHandler()
            handler.rebuild_policy_state(policy)
        
        db.session.commit()
        return jsonify({"id": ev.id})

    print(f"[DEBUG] Registering blueprint '{bp.name}' with prefix '/api'")
    app.register_blueprint(bp, url_prefix="/api")
    print(f"[DEBUG] Terms blueprint registered successfully")

