from flask import Blueprint, request, jsonify, current_app
from datetime import date
import re

from models import PolicyEvent
from .reports_service import (
    get_top_clients_by_premium, 
    get_clients_missing_contacts,
    get_earnings_by_client_type,
    get_earnings_by_lob_type,
    get_recent_transactions
)

# Import shared utilities
from utils.date import month_window
from utils.serializers import event_to_dict, term_to_dict


def api_earnings_handler():
    try:
        from models import PolicyEvent

        events_q = PolicyEvent.query
        try:
            if hasattr(PolicyEvent, "deleted_at"):
                events_q = events_q.filter(PolicyEvent.deleted_at == None)
        except Exception:
            pass
        events = events_q.all()

        fiscal_years = {}
        for e in events:
            if not e.statement_month:
                continue
            # statement_month is string in YYYY-MM format
            try:
                year_str, month_str = e.statement_month.split('-')
                payment_year = int(year_str)
                payment_month = int(month_str)
            except (ValueError, AttributeError):
                continue
            if payment_month == 12:
                fiscal_year = payment_year + 1
            else:
                fiscal_year = payment_year
            if fiscal_year not in fiscal_years:
                fiscal_years[fiscal_year] = {
                    "fiscal_year": fiscal_year,
                    "total_premium": 0.0,
                    "total_commission": 0.0,
                    "paid_commission": 0.0,
                    "event_count": 0,
                }
            fiscal_years[fiscal_year]["total_premium"] += float(e.premium or 0)
            try:
                comm = float((e.premium or 0) * (e.commission_rate or 0))
            except Exception:
                comm = 0.0
            fiscal_years[fiscal_year]["total_commission"] += comm
            if e.actual_commission is not None:
                fiscal_years[fiscal_year]["paid_commission"] += float(e.actual_commission)
            else:
                fiscal_years[fiscal_year]["paid_commission"] += comm * float(PolicyEvent.AGENT_COMMISSION_SHARE)
            fiscal_years[fiscal_year]["event_count"] += 1

        result = sorted(fiscal_years.values(), key=lambda x: x["fiscal_year"], reverse=True)
        return jsonify(result)
    except Exception as e:
        try:
            current_app.logger.exception("[API EARNINGS] failed")
        except Exception:
            pass
        return jsonify({"error": str(e)}), 500


def api_earnings_year_handler(year):
    try:
        from collections import defaultdict
        from models import PolicyEvent

        events_q = PolicyEvent.query
        try:
            if hasattr(PolicyEvent, "deleted_at"):
                events_q = events_q.filter(PolicyEvent.deleted_at == None)
        except Exception:
            pass

        months = defaultdict(lambda: {"statement_month": None, "premium": 0.0, "paid_commission": 0.0, "event_count": 0})
        for e in events_q.all():
            if not e.statement_month:
                continue
            # statement_month is a string in "YYYY-MM" format
            stmt_str = e.statement_month
            try:
                stmt_year = int(stmt_str[:4])
                stmt_month = int(stmt_str[5:7])
            except (ValueError, IndexError):
                continue
            if stmt_month == 12:
                payment_year = stmt_year + 1
            else:
                payment_year = stmt_year
            if payment_year != year:
                continue
            key = stmt_str
            entry = months[key]
            entry["statement_month"] = key
            entry["premium"] += float(e.premium or 0)
            try:
                comm = float((e.premium or 0) * (e.commission_rate or 0))
            except Exception:
                comm = 0.0
            if e.actual_commission is not None:
                entry["paid_commission"] += float(e.actual_commission)
            else:
                entry["paid_commission"] += comm * float(PolicyEvent.AGENT_COMMISSION_SHARE)
            entry["event_count"] += 1

        months_list = sorted(months.values(), key=lambda x: x["statement_month"])
        totals = {"total_premium": sum(m["premium"] for m in months_list), "paid_commission": sum(m["paid_commission"] for m in months_list), "event_count": sum(m["event_count"] for m in months_list)}
        return jsonify({"fiscal_year": year, "statement_months": [m["statement_month"] for m in months_list], "total_premium": totals["total_premium"], "paid_commission": totals["paid_commission"], "event_count": totals["event_count"], "months": months_list})
    except Exception as e:
        try:
            current_app.logger.exception("[API EARNINGS YEAR] failed")
        except Exception:
            pass
        return jsonify({"error": str(e)}), 500


def api_month_details_handler():
    try:
        from models import PolicyEvent, Client

        q = request.args.get("month")
        if not q:
            return jsonify({"error": "month=YYYY-MM required"}), 400
        try:
            year, month = map(int, q.split("-"))
        except Exception:
            return jsonify({"error": "invalid month format, expected YYYY-MM"}), 400

        month_start, month_end = month_window(year, month)

        events_q = PolicyEvent.query.filter(PolicyEvent.statement_month >= month_start, PolicyEvent.statement_month < month_end)
        try:
            if hasattr(PolicyEvent, "deleted_at"):
                events_q = events_q.filter(PolicyEvent.deleted_at == None)
        except Exception:
            pass

        events = events_q.order_by(PolicyEvent.policy_id.asc().nullslast(), PolicyEvent.id.asc()).all()
        groups = {}
        for e in events:
            key = f"policy:{e.policy_id}" if e.policy_id else f"policy:{e.policy_number}"
            if key not in groups:
                groups[key] = {"events": [], "term": None}
            groups[key]["events"].append(e)
            if e.policy and groups[key]["term"] is None:
                groups[key]["term"] = e.policy

        policies_out = []
        totals = {
            "total_premiums": 0.0,
            "paid_commission": 0.0,
            "new_premiums": 0.0,
            "renewal_premiums": 0.0,
            "adjustment_premiums": 0.0,
            "new_commissions": 0.0,
            "renewal_commissions": 0.0,
            "adjustment_commissions": 0.0
        }

        for key, bucket in groups.items():
            evs = bucket["events"]
            policy = bucket.get("policy")
            first = evs[0]
            client_code = getattr(first, "client_customer_code", None)
            try:
                client = Client.query.filter_by(customer_code=client_code).first() if client_code else None
            except Exception:
                client = None
            ev_list = [event_to_dict(e) for e in evs]
            premium_sum = sum(float(e.premium or 0) for e in evs)
            paid_sum = 0.0
            for e in evs:
                if e.actual_commission is not None:
                    paid_sum += float(e.actual_commission)
                else:
                    try:
                        comm = float((e.premium or 0) * (e.commission_rate or 0))
                    except Exception:
                        comm = 0.0
                    paid_sum += comm * float(PolicyEvent.AGENT_COMMISSION_SHARE)

            # Determine if this policy group is new or renewal
            # Use the policy's is_renewal if available, otherwise check transaction types
            is_renewal = False
            if policy is not None:
                is_renewal = bool(policy.is_renewal)
            else:
                # Fallback: if has renewal transactions, it's a renewal
                if any(((e.transaction_type or "").upper() in ["RWL", "REW", "RII"]) for e in evs):
                    is_renewal = True
                # If only has NBS, it's new business
                elif any((e.transaction_type or "").upper() == "NBS" for e in evs):
                    is_renewal = False

            try:
                client_id_val = getattr(client, "customer_code", None) if client else (getattr(first, "client_customer_code", None) or None)
                client_name_val = getattr(client, "name", None) if client else (getattr(first, "client_customer_code", None) or "")
                customer_code_val = getattr(client, "customer_code", None) if client else (getattr(first, "client_customer_code", None) or "")
                contact_val = getattr(client, "contact", None) if client else None
            except Exception:
                client_id_val = getattr(first, "client_customer_code", None) or None
                client_name_val = getattr(first, "client_customer_code", None) or ""
                customer_code_val = getattr(first, "client_customer_code", None) or ""
                contact_val = None

            policy_obj = {
                "id": getattr(policy, "id", None) if policy else None,
                "client_id": client_id_val,
                "client_name": client_name_val,
                "customer_code": customer_code_val,
                "contact": contact_val,
                "policy_type": (policy.lob.name if policy and policy.lob else None) or (evs[0].lob.name if evs and evs[0] and hasattr(evs[0], "lob") and evs[0].lob else ""),
                "is_renewal": is_renewal,
                "policy_number": policy.policy_number if policy else evs[0].policy_number,
                "start_date": policy.start_date.isoformat() if policy and policy.start_date else (evs[0].start_date.isoformat() if evs[0].start_date else None),
                "expiry_date": policy.expiry_date.isoformat() if policy and policy.expiry_date else (evs[0].expiry_date.isoformat() if evs[0].expiry_date else None),
                "policy_active": (bool(getattr(policy, "active", None)) if policy is not None else None),
                "premium": float(round(premium_sum, 2)),
                "paid_commission": float(round(paid_sum, 2)),
                "events": ev_list,
            }
            policies_out.append(policy_obj)
            totals["total_premiums"] += premium_sum
            totals["paid_commission"] += paid_sum
            
            # Classify premiums/commissions by transaction type
            for e in evs:
                e_premium = float(e.premium or 0)
                if e.actual_commission is not None:
                    e_comm = float(e.actual_commission)
                else:
                    try:
                        comm = float((e.premium or 0) * (e.commission_rate or 0))
                    except Exception:
                        comm = 0.0
                    e_comm = comm * float(PolicyEvent.AGENT_COMMISSION_SHARE)
                
                tx_type = (e.transaction_type or "").upper()
                if tx_type == "NBS":
                    totals["new_premiums"] += e_premium
                    totals["new_commissions"] += e_comm
                elif tx_type in ["RWL", "REW", "RII"]:
                    totals["renewal_premiums"] += e_premium
                    totals["renewal_commissions"] += e_comm
                else:
                    totals["adjustment_premiums"] += e_premium
                    totals["adjustment_commissions"] += e_comm

        policies_out.sort(key=lambda p: (p.get("client_name") or "").lower())
        response = {
            "statement_month": q,
            "total_premiums": float(round(totals["total_premiums"], 2)),
            "paid_commission": float(round(totals["paid_commission"], 2)),
            "new_premiums": float(round(totals["new_premiums"], 2)),
            "renewal_premiums": float(round(totals["renewal_premiums"], 2)),
            "adjustment_premiums": float(round(totals["adjustment_premiums"], 2)),
            "new_commissions": float(round(totals["new_commissions"], 2)),
            "renewal_commissions": float(round(totals["renewal_commissions"], 2)),
            "adjustment_commissions": float(round(totals["adjustment_commissions"], 2)),
            "policies": policies_out,
        }
        return jsonify(response)
    except Exception as e:
        try:
            current_app.logger.exception("[API MONTH DETAILS] failed")
        except Exception:
            pass
        return jsonify({"error": str(e)}), 500


def api_renewals_handler():
    try:
        from models import Policy, PolicyEvent, Client

        q = request.args.get("month")
        if not q:
            return jsonify({"error": "month=YYYY-MM required"}), 400
        try:
            year, month = map(int, q.split("-"))
        except Exception:
            return jsonify({"error": "invalid month format, expected YYYY-MM"}), 400

        month_start, month_end = month_window(year, month)
        policies_q = Policy.query.filter(Policy.expiry_date >= month_start, Policy.expiry_date < month_end)
        try:
            if hasattr(Policy, "deleted_at"):
                policies_q = policies_q.filter(Policy.deleted_at == None)
        except Exception:
            pass
        policies = policies_q.order_by(Policy.policy_number.asc(), Policy.start_date.desc()).all()
        out = []
        for p in policies:
            try:
                evs = (PolicyEvent.query.filter_by(policy_id=p.id).order_by(PolicyEvent.start_date.desc().nullslast(), PolicyEvent.id.desc()).all())
                if evs:
                    latest = evs[0]
                    latest_type = (latest.transaction_type or "").upper()
                    has_rei = any(((e.transaction_type or "").upper() == "REI") for e in evs)
                    if latest_type == "XLC" and not has_rei:
                        continue
            except Exception:
                pass
            try:
                client = Client.query.filter_by(customer_code=(getattr(p, "client_customer_code", None) or None)).first()
            except Exception:
                client = None
            pd = term_to_dict(p, include_events=False)
            pd["client_name"] = getattr(client, "name", None) if client else None
            pd["customer_code"] = getattr(client, "customer_code", None) if client else getattr(p, "client_customer_code", None)
            try:
                pd["policy_active"] = bool(getattr(p, "is_active", True))
            except Exception:
                pd["policy_active"] = True
            try:
                evs = (PolicyEvent.query.filter_by(policy_id=p.id).order_by(PolicyEvent.start_date.desc().nullslast(), PolicyEvent.id.desc()).all())
                if evs:
                    latest = evs[0]
                    latest_type = (latest.transaction_type or "").upper()
                    has_rei = any(((e.transaction_type or "").upper() == "REI") for e in evs)
                else:
                    latest_type = None
                    has_rei = False
            except Exception:
                latest_type = None
                has_rei = False
            pd["latest_transaction_type"] = latest_type
            pd["cancelled_no_reinstate"] = (True if latest_type == "XLC" and not has_rei else False)
            try:
                has_renewal = (Policy.query.filter(Policy.policy_number == p.policy_number, Policy.is_renewal == True, Policy.id != p.id).count() > 0)
            except Exception:
                has_renewal = False
            pd["has_renewal"] = has_renewal
            out.append(pd)
        return jsonify({"month": q, "terms": out})
    except Exception as e:
        try:
            current_app.logger.exception("[API RENEWALS] failed")
        except Exception:
            pass
        return jsonify({"error": str(e)}), 500


def api_summary_handler():
    try:
        from models import PolicyEvent, Client

        month_arg = request.args.get("month")
        if month_arg:
            try:
                year, mon = month_arg.split("-")
                year = int(year)
                mon = int(mon)
                start, end = month_window(year, mon)
                month_key = f"{year:04d}-{mon:02d}"
            except Exception:
                now = date.today()
                start, end = month_window(now.year, now.month)
                month_key = now.isoformat()[0:7]
        else:
            now = date.today()
            start, end = month_window(now.year, now.month)
            month_key = now.isoformat()[0:7]

        events_q = PolicyEvent.query.filter(PolicyEvent.statement_month >= start, PolicyEvent.statement_month < end)
        try:
            if hasattr(PolicyEvent, "deleted_at"):
                events_q = events_q.filter(PolicyEvent.deleted_at == None)
        except Exception:
            pass

        events = events_q.order_by(PolicyEvent.policy_id.asc().nullslast(), PolicyEvent.id.asc()).all()
        
        # Track unique policies for count
        unique_policies = set()
        
        # Classification logic by transaction type
        totals = {
            "total_premiums": 0.0,
            "paid_commission": 0.0,
            "new_premiums": 0.0,
            "renewal_premiums": 0.0,
            "adjustment_premiums": 0.0,
            "new_commissions": 0.0,
            "renewal_commissions": 0.0,
            "adjustment_commissions": 0.0,
            "policy_count": 0,
            # Detailed breakdown by transaction type
            "by_transaction_type": {}
        }
        
        for e in events:
            if e.policy_id:
                unique_policies.add(e.policy_id)
            
            premium = float(e.premium or 0)
            totals["total_premiums"] += premium
            
            # Calculate commission
            if e.actual_commission is not None:
                paid_comm = float(e.actual_commission)
            else:
                try:
                    comm = float(premium * (e.commission_rate or 0))
                except Exception:
                    comm = 0.0
                paid_comm = comm * float(PolicyEvent.AGENT_COMMISSION_SHARE)
            
            totals["paid_commission"] += paid_comm
            
            # Classify by transaction type
            tx_type = (e.transaction_type or "UNKNOWN").upper()
            
            # Track by individual transaction type
            if tx_type not in totals["by_transaction_type"]:
                totals["by_transaction_type"][tx_type] = {
                    "premium": 0.0,
                    "commission": 0.0,
                    "count": 0
                }
            totals["by_transaction_type"][tx_type]["premium"] += premium
            totals["by_transaction_type"][tx_type]["commission"] += paid_comm
            totals["by_transaction_type"][tx_type]["count"] += 1
            
            # Also categorize into broader groups
            if tx_type == "NBS":
                totals["new_premiums"] += premium
                totals["new_commissions"] += paid_comm
            elif tx_type in ["RWL", "REW", "RII"]:
                totals["renewal_premiums"] += premium
                totals["renewal_commissions"] += paid_comm
            else:
                # Adjustments: XLC, PCH, REI, etc.
                totals["adjustment_premiums"] += premium
                totals["adjustment_commissions"] += paid_comm
        
        totals["policy_count"] = len(unique_policies)

        result = {
            "month": month_key,
            "total_premiums": float(round(totals["total_premiums"], 2)),
            "paid_commission": float(round(totals["paid_commission"], 2)),
            "new_premiums": float(round(totals["new_premiums"], 2)),
            "renewal_premiums": float(round(totals["renewal_premiums"], 2)),
            "adjustment_premiums": float(round(totals["adjustment_premiums"], 2)),
            "new_commissions": float(round(totals["new_commissions"], 2)),
            "renewal_commissions": float(round(totals["renewal_commissions"], 2)),
            "adjustment_commissions": float(round(totals["adjustment_commissions"], 2)),
            "policy_count": totals["policy_count"],
            "by_transaction_type": {
                tx_type: {
                    "premium": float(round(data["premium"], 2)),
                    "commission": float(round(data["commission"], 2)),
                    "count": data["count"]
                }
                for tx_type, data in totals["by_transaction_type"].items()
            }
        }
        return jsonify(result)
    except Exception as e:
        try:
            current_app.logger.exception("[API SUMMARY] failed")
        except Exception:
            pass
        return jsonify({"error": str(e)}), 500


def register(app):
    bp = Blueprint("reports", __name__)

    @bp.route("/earnings", methods=["GET"])
    def api_earnings():
        return api_earnings_handler()

    @bp.route("/earnings/<int:year>", methods=["GET"])
    def api_earnings_year(year):
        return api_earnings_year_handler(year)

    @bp.route("/month-details")
    def api_month_details():
        return api_month_details_handler()

    @bp.route("/renewals")
    def api_renewals():
        return api_renewals_handler()

    @bp.route("/summary", methods=["GET"])
    def api_summary():
        return api_summary_handler()

    @bp.route("/reports/missing-contacts")
    def api_report_missing_contacts():
        """Return clients missing phone, email, or address. Optional query param `field` = phone|email|address"""
        field_filter = request.args.get("field")
        result = get_clients_missing_contacts(field_filter)
        return jsonify(result)

    @bp.route("/reports/top-clients")
    def api_report_top_clients():
        """Return top clients by premium for a given year. Query params: year (YYYY), limit (int)"""
        year_q = request.args.get("year")
        limit = int(request.args.get("limit") or 10)
        try:
            year = int(year_q) if year_q else date.today().year
        except Exception:
            year = date.today().year

        result = get_top_clients_by_premium(year, limit)
        return jsonify(result)

    @bp.route("/earnings/by-type", methods=["GET"])
    def api_earnings_by_type():
        """Return total premiums split by client type (commercial vs personal)"""
        try:
            result = get_earnings_by_client_type()
            return jsonify(result)
        except Exception as e:
            current_app.logger.exception("api_earnings_by_type failed")
            return jsonify({"error": str(e)}), 500

    @bp.route("/earnings/<int:year>/by-type", methods=["GET"])
    def api_earnings_year_by_type(year):
        """Return total premiums for the given fiscal year split by LOB-defined type"""
        try:
            result = get_earnings_by_lob_type(year)
            return jsonify(result)
        except Exception as e:
            current_app.logger.exception("api_earnings_year_by_type failed")
            return jsonify({"error": str(e)}), 500

    @bp.route("/reports/recent-transactions")
    def api_report_recent_transactions():
        """Return recent PolicyEvent transactions. Query params: limit (int)"""
        limit = int(request.args.get("limit") or 10)
        result = get_recent_transactions(limit)
        return jsonify(result)

    app.register_blueprint(bp, url_prefix="/api")
