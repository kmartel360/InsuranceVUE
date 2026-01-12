from typing import Callable
from decimal import Decimal
from flask import Blueprint, request, jsonify
from flasgger import swag_from
import json
import traceback
from datetime import datetime

from models import db, Client, Term, PolicyEvent
from utils.pagination import paginate, get_sort_params, apply_sorting
from utils.filters import apply_filters
from utils.optimistic_locking import check_version, increment_version
from utils.query_optimization import optimize_client_query


def _format_currency(amount: float) -> str:
    try:
        return f"${float(amount):,.2f}"
    except Exception:
        return "$0.00"


# Client-specific todos (moved from app.py)
def api_client_todos(customer_code):
    from models import TodoItem

    try:
        todos = (
            TodoItem.query.filter_by(client_customer_code=str(customer_code))
            .order_by(
                TodoItem.follow_up_date.asc().nullslast(),
                TodoItem.created_at.desc().nullslast(),
            )
            .all()
        )
        return jsonify(
            [
                {
                    "id": t.id,
                    "note": t.note,
                    "client_customer_code": getattr(
                        t, "client_customer_code", None
                    ),
                    "completed_by": getattr(t, "completed_by", None),
                    "follow_up_date": (
                        t.follow_up_date.isoformat() if t.follow_up_date else None
                    ),
                    "completed": t.completed,
                    "completed_at": (
                        t.completed_at.isoformat() if t.completed_at else None
                    ),
                    "reminder_sent": t.reminder_sent,
                    "created_at": (
                        t.created_at.isoformat() if t.created_at else None
                    ),
                }
                for t in todos
            ]
        )
    except Exception:
        return jsonify([])


# Merge client (moved from app.py)
def api_merge_client(customer_code, other_code):
    from models import BackfillAudit, Policy

    target = Client.query.get_or_404(customer_code)
    other = Client.query.get_or_404(other_code)

    # Check for dry_run flag (query param ?dry_run=1 or JSON { dry_run: true })
    dry_run = False
    try:
        if request.args.get("dry_run") in ("1", "true", "True"):
            dry_run = True
    except Exception:
        pass
    try:
        data = request.get_json(silent=True) or {}
        if isinstance(data, dict) and data.get("dry_run"):
            dry_run = True
    except Exception:
        pass

    # Prepare lists/counts of affected rows
    terms = Term.query.filter_by(client_customer_code=other.customer_code).all()
    term_ids = [t.id for t in terms]

    # Legacy Policy rows if present
    legacy_policy_ids = []
    try:
        policies = Policy.query.filter_by(
            client_customer_code=other.customer_code
        ).all()
        legacy_policy_ids = [p.id for p in policies]
    except Exception:
        try:
            policies = Policy.query.filter_by(
                client_id=getattr(other, "id", None)
            ).all()
            legacy_policy_ids = [p.id for p in policies]
        except Exception:
            legacy_policy_ids = []

    # PolicyEvent rows
    events = PolicyEvent.query.filter_by(
        client_customer_code=other.customer_code
    ).all()
    event_ids = [e.id for e in events]

    preview = {
        "target_customer_code": target.customer_code,
        "other_customer_code": other.customer_code,
        "terms_count": len(term_ids),
        "term_ids_sample": term_ids[:20],
        "legacy_policy_count": len(legacy_policy_ids),
        "legacy_policy_ids_sample": legacy_policy_ids[:20],
        "events_count": len(event_ids),
        "event_ids_sample": event_ids[:50],
    }

    # If dry_run requested, return the preview without modifying DB
    if dry_run:
        return jsonify({"dry_run": True, "preview": preview})

    # Otherwise perform the destructive merge
    try:
        # Reassign Terms
        for t in terms:
            t.client_customer_code = target.customer_code

        # Reassign legacy Policy rows if present
        try:
            policies = Policy.query.filter_by(
                client_customer_code=other.customer_code
            ).all()
            for p in policies:
                p.client_customer_code = target.customer_code
        except Exception:
            try:
                policies = Policy.query.filter_by(
                    client_id=getattr(other, "id", None)
                ).all()
                for p in policies:
                    if hasattr(p, "client_customer_code"):
                        p.client_customer_code = target.customer_code
            except Exception:
                pass

        # Reassign PolicyEvent rows
        for e in events:
            e.client_customer_code = target.customer_code

        # Commit reassigned rows
        db.session.commit()

        # Delete the other client
        db.session.delete(other)
        db.session.commit()

        # Record an audit entry for the change
        try:
            operator = (
                request.headers.get("X-Operator")
                or request.headers.get("X-User")
                or "web"
            )
            note = f"Merged client {other.customer_code} into {target.customer_code}. Terms: {term_ids}, Events: {event_ids}, LegacyPolicies: {legacy_policy_ids}"
            audit = BackfillAudit(
                operator=operator,
                event_ids=json.dumps(
                    {
                        "terms": term_ids,
                        "events": event_ids,
                        "policies": legacy_policy_ids,
                    }
                ),
                total_paid=None,
                note=note,
            )
            db.session.add(audit)
            db.session.commit()
        except Exception:
            try:
                db.session.rollback()
            except Exception:
                pass

        return jsonify(
            {
                "status": "merged",
                "message": f"Merged client {other.customer_code} into {target.customer_code}.",
                "details": preview,
            }
        )
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": f"Failed to merge: {str(e)}", "traceback": traceback.format_exc()}), 500


def register(app):
    """Register the clients blueprint on `app`.

    This function is called from `commapp_blueprints.register_blueprints()`
    after the main app is created so we can access app-provided helpers
    such as `app.jwt_required` if present.
    """

    bp = Blueprint("clients", __name__)

    # Pick up a jwt decorator if the app provided one; otherwise use no-op
    auth_decorator: Callable = getattr(app, "jwt_required", lambda f: f)


    def _term_to_dict(t: Term, include_events: bool = False):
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
            float(t.actual_commission)
            if getattr(t, "actual_commission", None) is not None
            else commission_amount * float(PolicyEvent.AGENT_COMMISSION_SHARE)
        )
        data = {
            "id": t.id,
            "policy_number": t.policy_number,
            "line_of_business": t.lob.name if t.lob else None,
            "line_of_business_id": t.line_of_business_id,
            "start_date": t.start_date.isoformat() if getattr(t, "start_date", None) else None,
            "expiry_date": t.expiry_date.isoformat() if getattr(t, "expiry_date", None) else None,
            "premium": round(premium, 2),
            "commission_rate": commission_rate,
            "commission_amount": round(commission_amount, 2),
            "paid_commission": round(paid_commission, 2),
            "actual_commission": (
                float(round(float(t.actual_commission), 2))
                if getattr(t, "actual_commission", None) is not None
                else None
            ),
            "is_active": bool(getattr(t, "is_active", getattr(t, "active", True))),
            "insurance_company_id": getattr(t, "insurance_company_id", None),
            "insurance_company": t.insurance_company_rel.name if getattr(t, "insurance_company_rel", None) else None,
            "has_commercial_coverage": getattr(t, "has_commercial_coverage", False) if hasattr(t, "has_commercial_coverage") else False,
        }

        if include_events:
            try:
                evs = (
                    PolicyEvent.query.filter_by(policy_id=t.id)
                    .order_by(PolicyEvent.created_at.desc())
                    .all()
                )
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
                    float(e.actual_commission)
                    if getattr(e, "actual_commission", None) is not None
                    else commission_amount_v * float(PolicyEvent.AGENT_COMMISSION_SHARE)
                )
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
                    "actual_commission": (
                        float(round(float(e.actual_commission), 2))
                        if getattr(e, "actual_commission", None) is not None
                        else None
                    ),
                    "statement_month": e.statement_month if getattr(e, "statement_month", None) else None,
                    "line_of_business": e.lob.name if e.lob else None,
                    "line_of_business_id": e.line_of_business_id,
                    "insurance_company_id": getattr(e, "insurance_company_id", None),
                    "insurance_company": e.insurance_company_rel.name if getattr(e, "insurance_company_rel", None) else None,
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
                        data["premium_formatted"] = _format_currency(float(round(total_prem, 2)))
                    except Exception:
                        pass
            except Exception:
                pass

        # latest_premium: prefer aggregated premium (from events when included), else term premium
        try:
            latest_premium = float(round(float(data.get("premium", 0.0) or 0.0), 2))
        except Exception:
            latest_premium = 0.0
        data["latest_premium"] = latest_premium
        try:
            data["latest_premium_formatted"] = _format_currency(latest_premium)
        except Exception:
            pass

        # Add latest_commission: prefer explicit term.actual_commission, else use Term.latest_commission() if available, else paid_commission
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
            data["latest_commission_formatted"] = _format_currency(latest_val)
        except Exception:
            pass
        return data


    def _client_to_dict(c: Client):
        return {
            "id": getattr(c, "id", None),  # Integer PK (efficient for FKs)
            "customer_code": c.customer_code,  # External system identifier (PERMANENT)
            "name": c.name,
            "customer_type": getattr(c, "customer_type", None),
            "first_name": getattr(c, "first_name", None),
            "last_name": getattr(c, "last_name", None),
            "first_name_2": getattr(c, "first_name_2", None),
            "last_name_2": getattr(c, "last_name_2", None),
            "company_name": getattr(c, "company_name", None),
            "contact": getattr(c, "contact", None),
            "phone": getattr(c, "phone", None),
            "email": getattr(c, "email", None),
            "address": getattr(c, "address", None),
            "address1": getattr(c, "address1", None),
            "address2": getattr(c, "address2", None),
            "city": getattr(c, "city", None),
            "province": getattr(c, "province", None),
            "postal_code": getattr(c, "postal_code", None),
            "active": bool(getattr(c, "active", True)),
            "created_at": c.created_at.isoformat() if getattr(c, "created_at", None) else None,
            "updated_at": c.updated_at.isoformat() if getattr(c, "updated_at", None) else None,
        }


    def _register_list_create():
        @swag_from({
            'tags': ['Clients'],
            'summary': 'List or create clients',
            'description': 'GET: List all clients with optional pagination, filtering, and includes. POST: Create a new client.',
            'security': [{'Bearer': []}],
            'parameters': [
                {'name': 'page', 'in': 'query', 'type': 'integer', 'description': 'Page number (enables pagination)'},
                {'name': 'limit', 'in': 'query', 'type': 'integer', 'description': 'Items per page (default 50, max 500)'},
                {'name': 'include', 'in': 'query', 'type': 'string', 'description': 'Comma-separated: terms, events'},
                {'name': 'filter[field_operator]', 'in': 'query', 'type': 'string', 'description': 'Filter by field (e.g., filter[customer_type]=personal)'},
                {'name': 'sort', 'in': 'query', 'type': 'string', 'enum': ['name', 'customer_code', 'created_at', 'updated_at']},
                {'name': 'order', 'in': 'query', 'type': 'string', 'enum': ['asc', 'desc']},
                {'name': 'body', 'in': 'body', 'description': 'Client data (POST only)', 'schema': {
                    'type': 'object',
                    'required': ['name'],
                    'properties': {
                        'name': {'type': 'string', 'example': 'John Doe'},
                        'customer_code': {'type': 'string', 'pattern': '^[0-9]{6}$', 'example': '123456'},
                        'customer_type': {'type': 'string', 'enum': ['personal', 'commercial']},
                        'first_name': {'type': 'string'},
                        'last_name': {'type': 'string'},
                        'company_name': {'type': 'string'},
                        'email': {'type': 'string', 'format': 'email'},
                        'phone': {'type': 'string'},
                        'address': {'type': 'string'},
                        'address1': {'type': 'string'},
                        'address2': {'type': 'string'},
                        'city': {'type': 'string'},
                        'province': {'type': 'string', 'example': 'ON'},
                        'postal_code': {'type': 'string'}
                    }
                }}
            ],
            'responses': {
                200: {'description': 'List of clients (GET)', 'schema': {
                    'type': 'object',
                    'properties': {
                        'data': {'type': 'array', 'items': {'type': 'object'}},
                        'pagination': {'type': 'object', 'properties': {
                            'total': {'type': 'integer'},
                            'page': {'type': 'integer'},
                            'limit': {'type': 'integer'},
                            'pages': {'type': 'integer'}
                        }}
                    }
                }},
                201: {'description': 'Client created (POST)'},
                400: {'description': 'Invalid data'}
            }
        })
        def api_clients():
            if request.method == "GET":
                include = (request.args.get("include") or "").lower()
                include_terms = "terms" in include
                include_events = "events" in include

                # Check if pagination is requested
                use_pagination = request.args.get('page') is not None or request.args.get('limit') is not None
                
                # Get sort parameters
                sort_field, sort_order = get_sort_params(
                    allowed_fields=['name', 'customer_code', 'created_at', 'updated_at'],
                    default_sort='name',
                    default_order='asc'
                )
                
                # Build query with filtering and sorting
                clients_q = Client.query
                
                # Apply query optimization (eager loading) when including terms
                if include_terms:
                    clients_q = optimize_client_query(clients_q, include_terms=True, include_events=include_events)
                
                # Apply advanced filters (supports filter[field_operator]=value)
                clients_q = apply_filters(
                    clients_q,
                    Client,
                    allowed_fields=['name', 'customer_code', 'email', 'phone', 'active', 
                                    'province', 'city', 'customer_type', 'created_at', 'updated_at']
                )
                
                clients_q = apply_sorting(clients_q, Client, sort_field, sort_order)
                
                if use_pagination:
                    # Paginated response
                    pagination_result = paginate(clients_q)
                    
                    # Serialize clients with includes
                    result = []
                    for c in pagination_result.items:
                        cd = _client_to_dict(c)
                        if include_terms:
                            terms = (
                                Term.query.filter_by(client_id=c.id)
                                .order_by(Term.policy_number.asc(), Term.start_date.desc())
                                .all()
                            )
                            policies = {}
                            for t in terms:
                                if t.policy_number not in policies:
                                    policies[t.policy_number] = {
                                        "policy_number": t.policy_number,
                                        "terms": [],
                                    }
                                policies[t.policy_number]["terms"].append(
                                    _term_to_dict(t, include_events=include_events)
                                )
                            cd["policies"] = list(policies.values())
                            try:
                                total_paid = 0.0
                                for pol in cd.get("policies", []):
                                    for tt in pol.get("terms", []):
                                        total_paid += float(tt.get("paid_commission", 0) or 0)
                                cd["total_paid_commission"] = float(round(total_paid, 2))
                                cd["total_paid_commission_formatted"] = _format_currency(cd["total_paid_commission"])
                            except Exception:
                                cd["total_paid_commission"] = 0.0
                                cd["total_paid_commission_formatted"] = _format_currency(0.0)
                        result.append(cd)
                    
                    # Return paginated response
                    response = pagination_result.to_dict()
                    response["data"] = result
                    return jsonify(response)
                else:
                    # Legacy non-paginated response for backward compatibility
                    clients = clients_q.all()
                    result = []
                    for c in clients:
                        cd = _client_to_dict(c)
                        if include_terms:
                            terms = (
                                Term.query.filter_by(client_id=c.id)
                                .order_by(Term.policy_number.asc(), Term.start_date.desc())
                                .all()
                            )
                            policies = {}
                            for t in terms:
                                if t.policy_number not in policies:
                                    policies[t.policy_number] = {
                                        "policy_number": t.policy_number,
                                        "terms": [],
                                    }
                                policies[t.policy_number]["terms"].append(
                                    _term_to_dict(t, include_events=include_events)
                                )
                            cd["policies"] = list(policies.values())
                            try:
                                total_paid = 0.0
                                for pol in cd.get("policies", []):
                                    for tt in pol.get("terms", []):
                                        total_paid += float(tt.get("paid_commission", 0) or 0)
                                cd["total_paid_commission"] = float(round(total_paid, 2))
                                cd["total_paid_commission_formatted"] = _format_currency(cd["total_paid_commission"])
                            except Exception:
                                cd["total_paid_commission"] = 0.0
                                cd["total_paid_commission_formatted"] = _format_currency(0.0)
                        result.append(cd)
                    return jsonify(result)

            # POST: create client
            data = request.get_json() or {}
            name = data.get("name")
            customer_code = data.get("customer_code")
            contact = data.get("contact")
            phone = data.get("phone")
            email = data.get("email")
            address = data.get("address")
            customer_type = data.get("customer_type")
            first_name = data.get("first_name")
            last_name = data.get("last_name")
            first_name_2 = data.get("first_name_2")
            last_name_2 = data.get("last_name_2")
            company_name = data.get("company_name")
            address1 = data.get("address1")
            address2 = data.get("address2")
            city = data.get("city")
            province = data.get("province")
            postal_code = data.get("postal_code")

            if not name:
                return jsonify({"error": "name required"}), 400

            if not customer_code:
                # reuse model helper if available
                try:
                    customer_code = Client.generate_customer_code()
                except Exception:
                    return jsonify({"error": "failed to generate customer_code"}), 500
            else:
                # basic validation: 6-digit numeric
                if not (isinstance(customer_code, str) and customer_code.isdigit() and len(customer_code) == 6):
                    return jsonify({"error": "customer_code must be a 6-digit number"}), 400
                exists = Client.query.filter(Client.customer_code == customer_code).first()
                if exists:
                    return jsonify({"error": "customer_code must be unique"}), 400

            c = Client(
                name=name,
                customer_code=customer_code,
                contact=contact,
                phone=phone,
                email=email,
                address=address,
                customer_type=customer_type,
                first_name=first_name,
                last_name=last_name,
                first_name_2=first_name_2,
                last_name_2=last_name_2,
                company_name=company_name,
                address1=address1,
                address2=address2,
                city=city,
                province=province,
                postal_code=postal_code,
            )
            db.session.add(c)
            db.session.commit()
            return jsonify(_client_to_dict(c)), 201

        # Apply auth decorator and register
        api_clients_wrapped = auth_decorator(api_clients)
        # Register both the empty and slash routes to avoid a 308 redirect
        # which breaks CORS preflight requests. Use strict_slashes=False
        # so both `/api/clients` and `/api/clients/` are accepted.
        bp.add_url_rule("", endpoint="clients_list", view_func=api_clients_wrapped, methods=["GET", "POST"], strict_slashes=False)
        bp.add_url_rule("/", endpoint="clients_list_slash", view_func=api_clients_wrapped, methods=["GET", "POST"], strict_slashes=False)


    def _register_detail():
        @swag_from({
            'tags': ['Clients'],
            'summary': 'Get, update, or delete a client',
            'description': 'Retrieve, update, or delete a client by integer ID or 6-digit customer_code.',
            'security': [{'Bearer': []}],
            'parameters': [
                {'name': 'identifier', 'in': 'path', 'required': True, 'type': 'string', 'description': 'Integer ID or 6-digit customer_code'},
                {'name': 'include', 'in': 'query', 'type': 'string', 'description': 'Comma-separated includes: terms, events'},
            ],
            'responses': {
                200: {'description': 'Client object'},
                400: {'description': 'Invalid identifier'},
                404: {'description': 'Client not found'}
            }
        })
        def api_client_detail(identifier):
            """
            Get/update/delete client by ID (integer) or customer_code (string).
            Supports dual-key architecture: /api/clients/42 OR /api/clients/CUST01
            """
            if not identifier or identifier in ("null", "undefined"):
                return jsonify({"error": "invalid identifier"}), 400
            
            # Try to determine if identifier is integer ID or customer_code
            c = None
            if identifier.isdigit() and len(identifier) <= 10:
                # Could be either ID or customer_code (6 digits)
                # Try ID first (more efficient), fall back to customer_code
                try:
                    c = Client.query.get(int(identifier))
                except:
                    pass
                if not c:
                    c = Client.query.filter_by(customer_code=identifier).first()
            else:
                # Non-numeric or too long for customer_code, assume customer_code
                c = Client.query.filter_by(customer_code=identifier).first()
            
            if not c:
                return jsonify({"error": "Client not found"}), 404
            
            if request.method == "GET":
                include = (request.args.get("include") or "").lower()
                include_terms = "terms" in include
                include_events = "events" in include
                cd = _client_to_dict(c)
                if include_terms:
                    # Use client_id for efficient query
                    terms = (
                        Term.query.filter_by(client_id=c.id)
                        .order_by(Term.policy_number.asc(), Term.start_date.desc())
                        .all()
                    )
                    policies = {}
                    for t in terms:
                        if t.policy_number not in policies:
                            policies[t.policy_number] = {"policy_number": t.policy_number, "terms": []}
                        policies[t.policy_number]["terms"].append(_term_to_dict(t, include_events=include_events))
                    cd["policies"] = list(policies.values())
                return jsonify(cd)

            if request.method == "DELETE":
                db.session.delete(c)
                db.session.commit()
                return jsonify({"status": "deleted"})

            data = request.get_json() or {}
            
            # Optimistic locking check
            if "_version" in data:
                check_version(c, data["_version"])
            
            c.name = data.get("name", c.name)
            if "customer_code" in data:
                new_code = data.get("customer_code", "").strip()
                if not (isinstance(new_code, str) and new_code.isdigit() and len(new_code) == 6):
                    return jsonify({"error": "customer_code must be a 6-digit number"}), 400
                if new_code != c.customer_code:
                    clash = Client.query.filter(Client.customer_code == new_code).first()
                    if clash:
                        return jsonify({"error": "customer_code must be unique"}), 400
                    # Simple UPDATE - no need for create-reassign-delete with dual-key architecture
                    # child tables use client_id (integer FK) as primary reference
                    old_code = c.customer_code
                    c.customer_code = new_code
                    # Also update denormalized client_customer_code in child tables for external system compatibility
                    try:
                        Term.query.filter_by(client_customer_code=old_code).update({"client_customer_code": new_code})
                        PolicyEvent.query.filter_by(client_customer_code=old_code).update({"client_customer_code": new_code})
                        from models import TodoItem
                        TodoItem.query.filter_by(client_customer_code=old_code).update({"client_customer_code": new_code})
                        db.session.commit()
                    except Exception as e:
                        db.session.rollback()
                        return jsonify({"error": f"Failed to update customer_code: {str(e)}"}), 500

            c.contact = data.get("contact", c.contact)
            if "phone" in data:
                c.phone = data.get("phone")
            if "email" in data:
                c.email = data.get("email")
            if "address" in data:
                c.address = data.get("address")
            if "customer_type" in data:
                c.customer_type = data.get("customer_type")
            if "first_name" in data:
                c.first_name = data.get("first_name")
            if "last_name" in data:
                c.last_name = data.get("last_name")
            if "first_name_2" in data:
                c.first_name_2 = data.get("first_name_2")
            if "last_name_2" in data:
                c.last_name_2 = data.get("last_name_2")
            if "company_name" in data:
                c.company_name = data.get("company_name")
            if "address1" in data:
                c.address1 = data.get("address1")
            if "address2" in data:
                c.address2 = data.get("address2")
            if "city" in data:
                c.city = data.get("city")
            if "province" in data:
                c.province = data.get("province")
            if "postal_code" in data:
                c.postal_code = data.get("postal_code")
            if "active" in data:
                c.active = bool(data.get("active"))
            
            # Increment version for optimistic locking
            increment_version(c)
            
            try:
                db.session.commit()
                return jsonify(_client_to_dict(c))
            except Exception as e:
                try:
                    db.session.rollback()
                except Exception:
                    pass
                return jsonify({"error": str(e)}), 500

        api_client_detail_wrapped = auth_decorator(api_client_detail)
        # Accept both integer ID and string customer_code: /api/clients/42 OR /api/clients/CUST01
        bp.add_url_rule("/<string:identifier>", endpoint="client_detail", view_func=api_client_detail_wrapped, methods=["GET", "PUT", "DELETE"])

    _register_list_create()
    _register_detail()

    # Client-specific todos (moved from app.py)
    def api_client_todos(customer_code):
        from models import TodoItem

        try:
            todos = (
                TodoItem.query.filter_by(client_customer_code=str(customer_code))
                .order_by(
                    TodoItem.follow_up_date.asc().nullslast(),
                    TodoItem.created_at.desc().nullslast(),
                )
                .all()
            )
            return jsonify(
                [
                    {
                        "id": t.id,
                        "note": t.note,
                        "client_customer_code": getattr(t, "client_customer_code", None),
                        "completed_by": getattr(t, "completed_by", None),
                        "follow_up_date": (
                            t.follow_up_date.isoformat() if t.follow_up_date else None
                        ),
                        "completed": t.completed,
                        "completed_at": (
                            t.completed_at.isoformat() if t.completed_at else None
                        ),
                        "reminder_sent": t.reminder_sent,
                        "created_at": (t.created_at.isoformat() if t.created_at else None),
                    }
                    for t in todos
                ]
            )
        except Exception:
            return jsonify([])

    # Merge client (moved from app.py)
    def api_merge_client(customer_code, other_code):
        from models import BackfillAudit

        target = Client.query.get_or_404(customer_code)
        other = Client.query.get_or_404(other_code)

        dry_run = False
        try:
            if request.args.get("dry_run") in ("1", "true", "True"):
                dry_run = True
        except Exception:
            pass
        try:
            data = request.get_json(silent=True) or {}
            if isinstance(data, dict) and data.get("dry_run"):
                dry_run = True
        except Exception:
            pass

        terms = Term.query.filter_by(client_customer_code=other.customer_code).all()
        term_ids = [t.id for t in terms]

        legacy_policy_ids = []
        try:
            policies = Policy.query.filter_by(client_customer_code=other.customer_code).all()
            legacy_policy_ids = [p.id for p in policies]
        except Exception:
            try:
                policies = Policy.query.filter_by(client_id=getattr(other, "id", None)).all()
                legacy_policy_ids = [p.id for p in policies]
            except Exception:
                legacy_policy_ids = []

        events = PolicyEvent.query.filter_by(client_customer_code=other.customer_code).all()
        event_ids = [e.id for e in events]

        preview = {
            "target_customer_code": target.customer_code,
            "other_customer_code": other.customer_code,
            "terms_count": len(term_ids),
            "term_ids_sample": term_ids[:20],
            "legacy_policy_count": len(legacy_policy_ids),
            "legacy_policy_ids_sample": legacy_policy_ids[:20],
            "events_count": len(event_ids),
            "event_ids_sample": event_ids[:50],
        }

        if dry_run:
            return jsonify({"dry_run": True, "preview": preview})

        try:
            # Update all Terms to point to target client (both FKs)
            for t in terms:
                t.client_id = target.id
                t.client_customer_code = target.customer_code

            # Update legacy Policy rows if present
            try:
                policies = Policy.query.filter_by(client_customer_code=other.customer_code).all()
                for p in policies:
                    p.client_id = target.id
                    p.client_customer_code = target.customer_code
            except Exception:
                try:
                    policies = Policy.query.filter_by(client_id=getattr(other, "id", None)).all()
                    for p in policies:
                        p.client_id = target.id
                        if hasattr(p, "client_customer_code"):
                            p.client_customer_code = target.customer_code
                except Exception:
                    pass

            # Update PolicyEvents to point to target client (both FKs)
            for e in events:
                e.client_id = target.id
                e.client_customer_code = target.customer_code

            db.session.commit()

            db.session.delete(other)
            db.session.commit()

            try:
                operator = request.headers.get("X-Operator") or request.headers.get("X-User") or "web"
                note = f"Merged client {other.customer_code} into {target.customer_code}. Terms: {term_ids}, Events: {event_ids}, LegacyPolicies: {legacy_policy_ids}"
                audit = BackfillAudit(
                    operator=operator,
                    event_ids=json.dumps({"terms": term_ids, "events": event_ids, "policies": legacy_policy_ids}),
                    total_paid=None,
                    note=note,
                )
                db.session.add(audit)
                db.session.commit()
            except Exception:
                try:
                    db.session.rollback()
                except Exception:
                    pass

            return jsonify({"status": "merged", "message": f"Merged client {other.customer_code} into {target.customer_code}.", "details": preview})
        except Exception as e:
            db.session.rollback()
            return jsonify({"error": f"Failed to merge: {str(e)}", "traceback": traceback.format_exc()}), 500

    # Register client todos route
    @bp.route("/<string:customer_code>/todos", methods=["GET"])
    @swag_from({
        'tags': ['Clients'],
        'summary': 'List todos for a client',
        'description': 'Retrieve todo items for the specified client customer_code',
        'parameters': [
            {'name': 'customer_code', 'in': 'path', 'required': True, 'type': 'string'}
        ],
        'responses': {200: {'description': 'List of todo items'}}
    })
    def client_todos_route(customer_code):
        return api_client_todos(customer_code)
    
    # Register client merge route
    @bp.route("/<string:customer_code>/merge/<string:other_code>", methods=["POST"])
    @auth_decorator
    @swag_from({
        'tags': ['Clients'],
        'summary': 'Merge another client into target client',
        'description': 'Merge data from other client into target client. Use ?dry_run=1 to preview changes.',
        'security': [{'Bearer': []}],
        'parameters': [
            {'name': 'customer_code', 'in': 'path', 'required': True, 'type': 'string'},
            {'name': 'other_code', 'in': 'path', 'required': True, 'type': 'string'},
            {'name': 'dry_run', 'in': 'query', 'type': 'string', 'description': 'Set to 1 or true to preview'}
        ],
        'responses': {200: {'description': 'Merge result or preview'}, 500: {'description': 'Merge failed'}}
    })
    def client_merge_route(customer_code, other_code):
        return api_merge_client(customer_code, other_code)
    
    # Insurance companies endpoint
    @bp.route("/companies", methods=["GET"])
    @auth_decorator
    @swag_from({
        'tags': ['Clients'],
        'summary': 'List insurance companies',
        'description': 'Return a list of insurance companies used in the application',
        'security': [{'Bearer': []}],
        'responses': {200: {'description': 'List of companies'}}
    })
    def get_insurance_companies():
        from models import InsuranceCompany
        companies = InsuranceCompany.query.order_by(InsuranceCompany.name).all()
        return jsonify([{
            "id": c.id,
            "name": c.name
        } for c in companies])
    
    # Lightweight terms endpoint for book of business queries
    @bp.route("/terms-summary", methods=["GET"])
    @auth_decorator
    @swag_from({
        'tags': ['Terms'],
        'summary': 'Lightweight terms summary',
        'description': 'Get lightweight term data for book-of-business queries, optimized for reporting',
        'security': [{'Bearer': []}],
        'parameters': [
            {'name': 'active', 'in': 'query', 'type': 'boolean', 'description': 'Filter active terms', 'default': True},
            {'name': 'insurance_company_id', 'in': 'query', 'type': 'integer', 'description': 'Filter by insurance company id'}
        ],
        'responses': {200: {'description': 'List of term summaries'}}
    })
    def get_terms_summary():
        """Get lightweight term data for reporting (no full event history) - optimized with eager loading"""
        from models import Term
        from sqlalchemy.orm import joinedload
        
        active_only = request.args.get('active', 'true').lower() == 'true'
        insurance_company_id = request.args.get('insurance_company_id', type=int)
        
        query = Term.query.options(
            joinedload(Term.client_rel),
            joinedload(Term.insurance_company_rel)
        )
        if active_only:
            query = query.filter_by(is_active=True)
        if insurance_company_id:
            query = query.filter_by(insurance_company_id=insurance_company_id)
        
        terms = query.all()
        return jsonify([{
            "id": t.id,
            "client_id": t.client_id,
            "client_name": t.client_rel.name if t.client_rel else None,
            "policy_number": t.policy_number,
            "latest_premium": float(t.latest_premium) if t.latest_premium else float(t.premium) if t.premium else 0.0,
            "is_active": t.is_active,
            "insurance_company_id": t.insurance_company_id,
            "insurance_company": t.insurance_company_rel.name if t.insurance_company_rel else None,
            "start_date": t.start_date.isoformat() if t.start_date else None,
            "expiry_date": t.expiry_date.isoformat() if t.expiry_date else None,
        } for t in terms])

    # Register blueprint on app
    app.register_blueprint(bp, url_prefix="/api/clients")
