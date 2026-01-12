"""
Imports blueprint

Handles import-related endpoints moved from app.py as part of PR-003b:
- POST /api/import/excel
- POST /api/import/resolve
- POST /api/settings/import-clients-csv
"""
import csv
import io
import re
from datetime import datetime, timedelta, date
from decimal import Decimal
from typing import Optional

from flask import Blueprint, request, jsonify, current_app

# Import shared utilities
from utils.date import parse_date
from utils.formatters import format_currency
from utils.serializers import event_to_dict
from utils.business import resolve_line_of_business
from utils.business.insurance_company import determine_insurance_company


# Blueprint registration
def register(app):
    """Register the imports blueprint"""
    bp = Blueprint("imports", __name__, url_prefix="/api")
    
    # Keep local helper functions that are import-specific
    def add_year(d):
        try:
            return d.replace(year=d.year + 1)
        except Exception:
            # handle Feb 29 -> Feb 28
            return d.replace(month=2, day=28, year=d.year + 1)

    def rebuild_term_cache(term):
        """Rebuild events_json cache and update latest_premium/is_active for a term after import"""
        from models import PolicyEvent
        
        try:
            events = PolicyEvent.query.filter_by(policy_id=term.id).order_by(
                PolicyEvent.start_date.asc()
            ).all()
            
            if not events:
                term.events_json = {"events": [], "is_active": term.is_active, "latest_premium": 0}
                return
            
            # Rebuild events array in cache
            events_list = []
            latest_premium = term.premium or Decimal('0')
            is_active = True
            
            for event in events:
                events_list.append({
                    'id': event.id,
                    'transaction_type': event.transaction_type,
                    'premium': float(event.premium) if event.premium else 0,
                    'start_date': event.start_date.isoformat() if event.start_date else None,
                    'commission_rate': float(event.commission_rate) if event.commission_rate else 0,
                    'actual_commission': float(event.actual_commission) if event.actual_commission else None,
                })
                
                # Track latest premium based on transaction type
                tx_type = str(event.transaction_type).upper() if event.transaction_type else ''
                if tx_type in ('NBS', 'RWL', 'RII', 'REW'):
                    if event.premium is not None:
                        latest_premium = event.premium
                elif tx_type in ('PCH',):
                    current = latest_premium or term.premium or Decimal('0')
                    if event.premium is not None:
                        latest_premium = current + event.premium
                
                # Track active state
                if tx_type in ('XLC', 'CANCEL'):
                    is_active = False
                elif tx_type in ('REI', 'REINSTATE', 'REINSTATEMENT'):
                    is_active = True
            
            # Update term cache
            term.events_json = {
                'events': events_list,
                'is_active': is_active,
                'latest_premium': float(latest_premium) if latest_premium else 0
            }
            term.latest_premium = latest_premium
            term.is_active = is_active
            
        except Exception as e:
            current_app.logger.warning(f"Failed to rebuild term cache: {e}")
            term.events_json = {"events": [], "is_active": term.is_active, "latest_premium": 0}

    # Import endpoints
    @bp.route("/import/excel", methods=["POST"])
    def api_import_excel():
        # Lazy imports for heavy dependencies
        try:
            import pandas as pd
        except ImportError:
            return jsonify({"error": "pandas not available; install pandas for Excel import"}), 400

        from models import Client, Term, PolicyEvent, LineOfBusiness, db

        if "file" not in request.files:
            return jsonify({"error": "no file part"}), 400
        file = request.files["file"]
        if file.filename == "":
            return jsonify({"error": "no selected file"}), 400

        statement_month = parse_date(request.form.get("statement_month"))
        if not statement_month:
            return jsonify({"error": "statement_month is required"}), 400

        try:
            # Read file bytes and try to parse as Excel first, fall back to CSV
            file_bytes = file.read()
            from io import BytesIO, StringIO

            try:
                df = pd.read_excel(BytesIO(file_bytes))
            except Exception:
                # Fallback to CSV parsing
                text = file_bytes.decode("utf-8", errors="replace")
                df = pd.read_csv(StringIO(text))
            results = {
                "processed": 0,
                "clients_created": 0,
                "terms_created": 0,
                "events_created": 0,
                "duplicates_skipped": 0,
                "errors": [],
            }
            # Track processed invoice numbers in memory to prevent duplicates
            processed_invoices = set()
            # track created event summaries for debugging/visibility
            created_events = []
            # keep object references so we can flush and produce authoritative created_event data
            _new_event_objs = []
            # Track terms that had events added for cache rebuild
            modified_terms = set()

            # Normalize column names
            df.columns = [c.strip() for c in df.columns]

            unknown_lobs = []
            for index, row in df.iterrows():
                results["processed"] += 1
                try:
                    client_name = row["Insured Name"]
                    # Handle pandas NaN values which are not easily checked with 'is None'
                    if pd.isna(client_name) or not str(client_name).strip():
                        results["errors"].append(
                            {
                                "row": index + 2,
                                "error": "Missing or invalid Insured Name",
                            }
                        )
                        continue

                    client = Client.query.filter_by(name=client_name).first()
                    if not client:
                        client = Client(
                            name=client_name,
                            customer_code=Client.generate_customer_code(),
                        )
                        db.session.add(client)
                        results["clients_created"] += 1

                    # Map LOB: prefer configured aliases in LineOfBusiness table
                    lob_raw = str(row["Line of Business"]).strip().upper()
                    
                    # For commercial policies, enhance with commission rate for better resolution
                    broker_commission = row.get("% Broker Commission")
                    if broker_commission and any(x in lob_raw for x in ["CPROP", "CGL", "LIAB", "CKPGE", "COMM", "EANDO", "XLIB"]):
                        # Create enhanced string like "CPROP 12.5%" for better resolution
                        lob_raw_enhanced = f"{lob_raw} {broker_commission}%"
                        lob_obj = resolve_line_of_business(lob_raw_enhanced)
                    else:
                        lob_obj = resolve_line_of_business(lob_raw)
                    
                    lob_mapped = None
                    if lob_obj:
                        lob_mapped = lob_obj.name
                    else:
                        # Fallback heuristics for common codes (when not found by resolve_line_of_business)
                        if lob_raw in ["OAUTO", "OAUTB"]:
                            lob_mapped = "Auto"
                        elif any(x in lob_raw for x in ["HOME", "TENANT", "TENAN", "CONDO"]):
                            lob_mapped = "Home"
                        # Note: GARAG/FLEET fallback removed - should be handled by LineOfBusiness table
                    
                    # Set customer_type based on policy type
                    is_commercial_policy = any(x in lob_raw for x in ["CPROP", "CGL", "LIAB", "CKPGE", "COMM", "EANDO", "XLIB"])
                    is_fleet_garage = any(x in lob_raw for x in ["FLEET", "GARAG"])
                    
                    if is_commercial_policy or is_fleet_garage:
                        client.customer_type = "commercial"
                    else:
                        # Only set to personal if not already commercial (preserve existing commercial status)
                        if not client.customer_type:
                            client.customer_type = "personal"

                    # Determine insurance company from policy number pattern
                    policy_number = str(row.get("Policy Number", "")).strip()
                    detected_company = determine_insurance_company(policy_number)
                    
                    # Get or create insurance company if detected
                    insurance_company = None
                    if detected_company:
                        from models import InsuranceCompany
                        insurance_company = InsuranceCompany.query.filter_by(name=detected_company).first()
                        if not insurance_company:
                            insurance_company = InsuranceCompany(name=detected_company)
                            db.session.add(insurance_company)
                            db.session.flush()  # Get ID for use in term creation
                    if not lob_mapped:
                        # Try to use the spreadsheet's broker commission to select a commercial LOB
                        try:
                            broker_raw = row.get("% Broker Commission") or row.get(
                                "Broker Commission"
                            )
                            if broker_raw is not None and str(broker_raw).strip() != "":
                                try:
                                    br = Decimal(str(broker_raw))
                                    # normalize percentages like '12.5' -> 0.125 when >1
                                    if br > 1:
                                        br = br / Decimal("100")
                                    # find LOB with similar commission_rate (prefer names containing 'COMM')
                                    candidates = LineOfBusiness.query.order_by(
                                        LineOfBusiness.name
                                    ).all()
                                    best = None
                                    best_diff = None
                                    for lob_c in candidates:
                                        try:
                                            rate = Decimal(lob_c.commission_rate or 0)
                                        except Exception:
                                            rate = Decimal("0")
                                        diff = abs(rate - br)
                                        if best is None or diff < best_diff:
                                            best = lob_c
                                            best_diff = diff
                                    if (
                                        best is not None
                                        and best_diff is not None
                                        and best_diff <= Decimal("0.01")
                                    ):
                                        lob_mapped = best.name
                                except Exception:
                                    pass
                        except Exception:
                            pass

                    if not lob_mapped:
                        # Serialize row values so frontend can present them for mapping
                        row_data = {
                            c: (None if pd.isna(row.get(c)) else str(row.get(c)))
                            for c in df.columns
                        }
                        unknown_lobs.append(
                            {
                                "row": index + 2,
                                "client": row.get("Insured Name", ""),
                                "policy_number": row.get("Policy Number", ""),
                                "lob_value": lob_raw,
                                "premium": row.get("Premium", ""),
                                "transaction": row.get("Transaction", ""),
                                "row_data": row_data,
                            }
                        )
                        continue

                    # Expiry and start date logic
                    inv_date = parse_date(row["Invoice Eff Date"])
                    # Ensure term start_date is not null: prefer inv_date, then statement_month, then today
                    start_date_val = inv_date or statement_month or date.today()
                    # expiry: one year after invoice date when present, else one year after start_date
                    expiry_date = (
                        (inv_date + timedelta(days=365))
                        if inv_date
                        else add_year(start_date_val)
                    )

                    # Find existing term(s) and decide whether to reuse or create a new term.
                    transaction_type = str(row.get("Transaction", "")).upper()
                    is_renewal = transaction_type in ["RWL", "REW", "RII"]

                    # Try to find any term for this policy. Prefer the most-recent by start_date.
                    term = (
                        Term.query.filter_by(policy_number=row["Policy Number"]) \
                        .order_by(Term.start_date.desc().nullslast()) \
                        .first()
                    )

                    # Handle cancellations and reinstatements at the Term level for the matched term
                    if transaction_type == "XLC" and term:
                        term.active = False
                    elif transaction_type == "REI" and term:
                        term.active = True

                    # If there's an existing term that exactly matches the start_date, reuse it
                    same_start_term = None
                    try:
                        if start_date_val is not None:
                            same_start_term = Term.query.filter_by(
                                policy_number=row["Policy Number"],
                                start_date=start_date_val,
                            ).first()
                    except Exception:
                        same_start_term = None

                    if same_start_term:
                        term = same_start_term
                    else:
                        # If this row represents a renewal transaction and the most-recent existing term
                        # has an earlier start_date, create a new Term for the renewal (instead of
                        # attaching the renewal event to the old term).
                        create_new_term = False
                        if is_renewal:
                            if term is None:
                                create_new_term = True
                            else:
                                try:
                                    if term.start_date is None or (
                                        start_date_val is not None
                                        and start_date_val > term.start_date
                                    ):
                                        create_new_term = True
                                except Exception:
                                    create_new_term = True

                        # If no existing term and this looks like new business, create a term
                        if not create_new_term and term is None:
                            if transaction_type in ["NBS", "NEW", "NB"]:
                                create_new_term = True
                            
                        # If we still don't have a term after all checks, create one
                        # This handles cases like PCH (policy changes) for policies that don't exist yet
                        if not create_new_term and term is None:
                            create_new_term = True

                        if create_new_term:
                            term = Term(
                                client_customer_code=client.customer_code,
                                client_id=client.id,
                                policy_number=row["Policy Number"],
                                line_of_business_id=lob_obj.id if lob_obj else None,
                                start_date=start_date_val or date.today(),
                                expiry_date=expiry_date,
                                is_renewal=is_renewal,
                                insurance_company_id=insurance_company.id if insurance_company else None,
                            )
                            db.session.add(term)
                            results["terms_created"] += 1

                    # Commission rate logic: prefer lob_obj found earlier or resolve by name; fallback to % Broker Commission
                    if not lob_obj and lob_mapped:
                        lob_obj = LineOfBusiness.query.filter_by(
                            name=lob_mapped
                        ).first()
                    commission_rate = (
                        lob_obj.commission_rate
                        if lob_obj
                        else (
                            Decimal(str(row["% Broker Commission"]))
                            if "% Broker Commission" in row
                            and row["% Broker Commission"]
                            else Decimal("0.0")
                        )
                    )
                    # Flush new terms to ensure they get IDs for duplicate checking
                    if term and not term.id:
                        db.session.flush()

                    # Ensure we have a valid term before creating events
                    if not term:
                        results["errors"].append({
                            "row": index + 2,
                            "error": f"Could not find or create term for policy {row['Policy Number']}"
                        })
                        continue

                    # Handle REW (rewrite) logic: REW replaces ALL RWL on same start date
                    if transaction_type == "REW" and term and term.id:
                        # Look for all existing RWL events to replace (including positive and negative)
                        existing_rwls = PolicyEvent.query.filter_by(
                            term_id=term.id,
                            transaction_type="RWL",
                            start_date=start_date_val
                        ).all()
                        if existing_rwls:
                            current_app.logger.info(f"REW replacing {len(existing_rwls)} RWL event(s) for policy {row['Policy Number']}")
                            for rwl_event in existing_rwls:
                                db.session.delete(rwl_event)
                            results["events_replaced"] = results.get("events_replaced", 0) + len(existing_rwls)

                    # Extract invoice number for duplicate detection
                    invoice_number = str(row["Invoice Number"]) if row["Invoice Number"] else None
                    
                    # Duplicate check - use in-memory tracking
                    if invoice_number:
                        if invoice_number in processed_invoices:
                            results["duplicates_skipped"] += 1
                            continue  # Skip this row
                        # Add to processed set
                        processed_invoices.add(invoice_number)

                    # Calculate premium and actual_commission
                    premium_val = (
                        Decimal(str(row["Premium"]))
                        if row["Premium"]
                        else Decimal("0.0")
                    )
                    # Calculate actual_commission: premium × commission_rate × agent_share (65%)
                    agent_share = Decimal('0.65')
                    actual_commission_val = premium_val * commission_rate * agent_share if commission_rate else None
                    
                    # Set transaction_date logic:
                    # 1. Default to statement_month (first day of month)
                    # 2. For PCH/XLC in same month as NBS/RWL, set to start_date + 1 day
                    from datetime import timedelta
                    transaction_date_val = None
                    if statement_month:
                        # Parse statement_month to get first day of month
                        try:
                            if isinstance(statement_month, str):
                                # Format: YYYY-MM
                                year, month = map(int, statement_month.split('-'))
                                transaction_date_val = date(year, month, 1)
                            else:
                                # Already a date object
                                transaction_date_val = statement_month.replace(day=1)
                        except Exception:
                            transaction_date_val = None
                    
                    # Check if this is PCH/XLC and there's a NBS/RWL in same month
                    if row["Transaction"] in ("PCH", "XLC") and statement_month and start_date_val:
                        try:
                            # Find NBS/RWL events for same term in same statement month
                            base_events = PolicyEvent.query.filter(
                                PolicyEvent.policy_id == term.id,
                                PolicyEvent.transaction_type.in_(["NBS", "RWL"]),
                                PolicyEvent.statement_month == statement_month
                            ).order_by(PolicyEvent.start_date.desc()).first()
                            
                            if base_events and base_events.start_date:
                                # Set transaction_date to base event's start_date + 1 day
                                transaction_date_val = base_events.start_date + timedelta(days=1)
                        except Exception:
                            pass  # Keep default transaction_date
                    
                    event = PolicyEvent(
                        term=term,
                        client_customer_code=client.customer_code,
                        client_id=client.id,
                        policy_number=row["Policy Number"],
                        transaction_type=row["Transaction"],
                        start_date=start_date_val,
                        expiry_date=expiry_date,
                        transaction_date=transaction_date_val,
                        premium=premium_val,
                        commission_rate=commission_rate,
                        actual_commission=actual_commission_val,
                        statement_month=statement_month,
                        line_of_business_id=lob_obj.id if lob_obj else None,
                    )
                    db.session.add(event)
                    _new_event_objs.append(event)
                    modified_terms.add(term.id)  # Track term for cache rebuild
                    results["events_created"] += 1
                except Exception as e:
                    results["errors"].append({"row": index + 2, "error": str(e)})

            # If there are unknown LOBs: commit the processed rows so far, and return unknowns to the UI
            # so the user can resolve remaining rows without losing already-imported data.
            if unknown_lobs:
                try:
                    current_app.logger.info(
                        "[IMPORT] unknown_lobs detected; flushing %d new events",
                        len(_new_event_objs),
                    )
                    try:
                        db.session.flush()
                        current_app.logger.info("[IMPORT] flush successful")
                    except Exception as ex:
                        current_app.logger.exception("[IMPORT] flush failed: %s", ex)
                    # Build authoritative created_events from flushed objects
                    try:
                        created_events = [event_to_dict(e) for e in _new_event_objs]
                    except Exception:
                        current_app.logger.exception("[IMPORT] building created_events failed")
                    try:
                        db.session.commit()
                        current_app.logger.info("[IMPORT] commit successful")
                        
                        # Rebuild events_json cache for all modified terms
                        try:
                            terms_to_rebuild = Term.query.filter(
                                Term.id.in_(list(modified_terms))
                            ).all()
                            for t in terms_to_rebuild:
                                rebuild_term_cache(t)
                            db.session.commit()
                            current_app.logger.info(f"[IMPORT] rebuilt {len(terms_to_rebuild)} term caches")
                        except Exception as cache_err:
                            current_app.logger.warning(f"[IMPORT] cache rebuild failed: {cache_err}")
                    except Exception as ex:
                        current_app.logger.exception("[IMPORT] commit failed: %s", ex)
                except Exception:
                    try:
                        db.session.rollback()
                    except Exception:
                        pass
                # Return unknowns so UI can request mappings (status 200 with payload)
                return jsonify(
                    {
                        "unknown_lobs": unknown_lobs,
                        "results": results,
                        "created_events": created_events,
                        "statement_month": statement_month.isoformat(),
                    }
                )

            # No unknowns: commit all staged changes
            # Before committing, flush so we can include accurate event details (ids, timestamps)
            try:
                db.session.flush()
            except Exception:
                pass
            try:
                created_events = [event_to_dict(e) for e in _new_event_objs]
            except Exception:
                pass
            db.session.commit()
            
            # Rebuild events_json cache for all modified terms
            try:
                if modified_terms:
                    terms_to_rebuild = Term.query.filter(
                        Term.id.in_(list(modified_terms))
                    ).all()
                    for t in terms_to_rebuild:
                        rebuild_term_cache(t)
                    db.session.commit()
                    current_app.logger.info(f"[IMPORT] rebuilt {len(terms_to_rebuild)} term caches")
            except Exception as cache_err:
                current_app.logger.warning(f"[IMPORT] cache rebuild failed: {cache_err}")
            
            # Ensure all result keys are present and integers
            for k in [
                "processed",
                "clients_created",
                "terms_created",
                "events_created",
            ]:
                if k not in results or results[k] is None:
                    results[k] = 0
                else:
                    results[k] = int(results[k])
            # If there are unknown LOBs, return them (with row data) so the caller can provide mappings.
            if unknown_lobs:
                # Return OK with unknown_lobs payload so frontend can prompt user for mappings
                return jsonify(
                    {
                        "unknown_lobs": unknown_lobs,
                        "results": results,
                        "created_events": created_events,
                        "statement_month": statement_month.isoformat(),
                    }
                )
            return jsonify({**results, "created_events": created_events})
        except Exception as e:
            db.session.rollback()
            return jsonify({"error": str(e)}), 500

    @bp.route("/import/resolve", methods=["POST"])
    def api_import_resolve():
        """Resolve unknown LOB rows provided inline. Expects JSON: { rows: [ { row_data: {...}, lob_mapped: 'Auto' }, ... ], statement_month: 'YYYY-MM-DD' }"""
        try:
            from models import Client, Term, PolicyEvent, LineOfBusiness, db

            data = request.get_json() or {}
            rows = data.get("rows", [])
            statement_month = (
                parse_date(data.get("statement_month"))
                if data.get("statement_month")
                else None
            )
            if not rows:
                return jsonify({"error": "rows are required"}), 400

            results = {
                "processed": 0,
                "clients_created": 0,
                "terms_created": 0,
                "events_created": 0,
                "errors": [],
            }
            created_events = []
            _new_event_objs = []
            modified_terms = set()  # Track terms for cache rebuild
            _new_event_objs = []
            for r in rows:
                try:
                    row = r.get("row_data") if isinstance(r, dict) else r
                    lob_mapped = r.get("lob_mapped") if isinstance(r, dict) else None
                    lob_raw = (
                        (str(row.get("Line of Business", "")).strip().upper())
                        if row
                        else ""
                    )
                    if not lob_mapped:
                        # Try configured aliases
                        lob_obj = resolve_line_of_business(lob_raw)
                        if lob_obj:
                            lob_mapped = lob_obj.name
                        else:
                            # Apply built-in heuristics as fallback
                            if lob_raw in ["OAUTO", "OAUTB"]:
                                lob_mapped = "Auto"
                            elif any(x in lob_raw for x in ["GARAG"]):
                                lob_mapped = "Garage"
                            elif any(
                                x in lob_raw
                                for x in ["HOME", "TENANT", "TENAN", "CONDO"]
                            ):
                                lob_mapped = "Home"
                    if not lob_mapped:
                        # Try to use provided broker commission to determine commercial LOB when lob_mapped not given
                        try:
                            broker_raw = row.get("% Broker Commission") or row.get(
                                "Broker Commission"
                            )
                            if broker_raw is not None and str(broker_raw).strip() != "":
                                try:
                                    br = Decimal(str(broker_raw))
                                    if br > 1:
                                        br = br / Decimal("100")
                                    candidates = LineOfBusiness.query.order_by(
                                        LineOfBusiness.name
                                    ).all()
                                    best = None
                                    best_diff = None
                                    for lob_c in candidates:
                                        try:
                                            rate = Decimal(lob_c.commission_rate or 0)
                                        except Exception:
                                            rate = Decimal("0")
                                        diff = abs(rate - br)
                                        if best is None or diff < best_diff:
                                            best = lob_c
                                            best_diff = diff
                                    if (
                                        best is not None
                                        and best_diff is not None
                                        and best_diff <= Decimal("0.01")
                                    ):
                                        lob_mapped = best.name
                                except Exception:
                                    pass
                        except Exception:
                            pass
                    if not lob_mapped:
                        results["errors"].append(
                            {
                                "row": (
                                    row.get("row", None)
                                    if isinstance(row, dict)
                                    else None
                                ),
                                "error": "lob_mapped required",
                            }
                        )
                        continue

                    # Find or create client
                    client_name = row.get("Insured Name")
                    client = (
                        Client.query.filter_by(name=client_name).first()
                        if client_name
                        else None
                    )
                    if not client:
                        client = Client(
                            name=client_name or "",
                            customer_code=Client.generate_customer_code(),
                        )
                        db.session.add(client)
                        db.session.commit()
                        results["clients_created"] += 1

                    inv_date = parse_date(row.get("Invoice Eff Date"))
                    # Ensure term start_date is set: prefer inv_date, then statement_month, then today
                    start_date_val = inv_date or statement_month or date.today()
                    expiry_date = (
                        (inv_date + timedelta(days=365))
                        if inv_date
                        else add_year(start_date_val)
                    )

                    transaction_type = str(row.get("Transaction", "")).upper()
                    is_renewal = transaction_type in ["RWL", "REW", "RII"]

                    term = (
                        Term.query.filter_by(policy_number=row.get("Policy Number"))
                        .order_by(Term.start_date.desc().nullslast())
                        .first()
                    )

                    # Prefer an existing term that matches the start_date exactly
                    same_start_term = None
                    try:
                        if start_date_val is not None:
                            same_start_term = Term.query.filter_by(
                                policy_number=row.get("Policy Number"),
                                start_date=start_date_val,
                            ).first()
                    except Exception:
                        same_start_term = None

                    if same_start_term:
                        term = same_start_term
                    else:
                        create_new_term = False
                        if is_renewal:
                            if term is None:
                                create_new_term = True
                            else:
                                try:
                                    if term.start_date is None or (
                                        start_date_val is not None
                                        and start_date_val > term.start_date
                                    ):
                                        create_new_term = True
                                except Exception:
                                    create_new_term = True

                        if create_new_term:
                            term = Term(
                                client_customer_code=client.customer_code,
                                client_id=client.id,
                                policy_number=row.get("Policy Number"),
                                line_of_business_id=lob_obj.id if lob_obj else None,
                                start_date=start_date_val,
                                expiry_date=expiry_date,
                                is_renewal=is_renewal,
                            )
                            db.session.add(term)
                            db.session.commit()
                            results["terms_created"] += 1

                    lob_obj = LineOfBusiness.query.filter_by(name=lob_mapped).first()
                    commission_rate = (
                        lob_obj.commission_rate
                        if lob_obj
                        else (
                            Decimal(str(row.get("% Broker Commission")))
                            if row.get("% Broker Commission")
                            else Decimal("0.0")
                        )
                    )

                    # Extract invoice number for this event
                    invoice_number = str(row.get("Invoice Number")) if row.get("Invoice Number") else None

                    # Attach event to Term object so term_id is set automatically
                    # when the session is flushed/committed.
                    # Calculate premium and actual_commission
                    premium_val = (
                        Decimal(str(row.get("Premium")))
                        if row.get("Premium")
                        else Decimal("0.0")
                    )
                    # Calculate actual_commission: premium × commission_rate × agent_share (65%)
                    agent_share = Decimal('0.65')
                    actual_commission_val = premium_val * commission_rate * agent_share if commission_rate else None
                    
                    event = PolicyEvent(
                        term=term,
                        client_customer_code=client.customer_code,
                        client_id=client.id,
                        policy_number=row.get("Policy Number"),
                        transaction_type=row.get("Transaction"),
                        start_date=start_date_val,
                        expiry_date=expiry_date,
                        premium=premium_val,
                        commission_rate=commission_rate,
                        actual_commission=actual_commission_val,
                        statement_month=statement_month,
                        transaction_date=transaction_date_val,
                        line_of_business_id=lob_obj.id if lob_obj else None,
                    )
                    db.session.add(event)
                    _new_event_objs.append(event)
                    modified_terms.add(term.id)  # Track term for cache rebuild
                    results["events_created"] += 1
                    results["processed"] += 1
                except Exception as e:
                    results["errors"].append(
                        {
                            "row": (r.get("row") if isinstance(r, dict) else None),
                            "error": str(e),
                        }
                    )
            current_app.logger.info(
                "[IMPORT] flushing %d new events before commit", len(_new_event_objs)
            )
            try:
                db.session.flush()
                current_app.logger.info("[IMPORT] flush successful")
            except Exception as ex:
                current_app.logger.exception("[IMPORT] flush failed: %s", ex)
            try:
                created_events = [event_to_dict(e) for e in _new_event_objs]
            except Exception:
                current_app.logger.exception("[IMPORT] building created_events failed")
            try:
                db.session.commit()
                current_app.logger.info("[IMPORT] commit successful")
                
                # Rebuild events_json cache for all modified terms
                try:
                    if modified_terms:
                        terms_to_rebuild = Term.query.filter(
                            Term.id.in_(list(modified_terms))
                        ).all()
                        for t in terms_to_rebuild:
                            rebuild_term_cache(t)
                        db.session.commit()
                        current_app.logger.info(f"[IMPORT] rebuilt {len(terms_to_rebuild)} term caches")
                except Exception as cache_err:
                    current_app.logger.warning(f"[IMPORT] cache rebuild failed: {cache_err}")
            except Exception as e:
                current_app.logger.exception("[IMPORT] commit failed: %s", e)
                db.session.rollback()
                return jsonify({"error": str(e)}), 500
            return jsonify({**results, "created_events": created_events})
        except Exception as e:
            return jsonify({"error": str(e)}), 500

    @bp.route("/settings/import-clients-csv", methods=["POST"])
    def import_clients_csv():
        # JWT auth would be checked here in production
        from models import Client, db

        if "file" not in request.files:
            return jsonify({"error": "file required (multipart form-data)"}), 400
        f = request.files["file"]
        try:
            text = f.read().decode("utf-8")
            rdr = csv.DictReader(io.StringIO(text))
        except Exception as e:
            return jsonify({"error": "invalid CSV: " + str(e)}), 400

        inserted = 0
        updated = 0
        try:
            for r in rdr:
                code = (r.get("customer_code") or "").strip()
                if not code:
                    # skip rows without customer_code
                    continue
                c = Client.query.filter_by(customer_code=code).first()
                if c:
                    # update allowed fields if present
                    for fld in (
                        "name",
                        "first_name",
                        "last_name",
                        "company_name",
                        "phone",
                        "email",
                        "address",
                        "address1",
                        "address2",
                        "city",
                        "province",
                        "postal_code",
                        "active",
                    ):
                        if fld in r and r[fld] != "":
                            try:
                                setattr(c, fld, r[fld])
                            except Exception:
                                pass
                    updated += 1
                else:
                    newc = Client(name=r.get("name") or "", customer_code=code)
                    for fld in (
                        "first_name",
                        "last_name",
                        "company_name",
                        "phone",
                        "email",
                        "address",
                        "address1",
                        "address2",
                        "city",
                        "province",
                        "postal_code",
                    ):
                        if fld in r and r[fld] != "":
                            try:
                                setattr(newc, fld, r[fld])
                            except Exception:
                                pass
                    db.session.add(newc)
                    inserted += 1
            db.session.commit()
            return jsonify({"status": "ok", "inserted": inserted, "updated": updated})
        except Exception as e:
            db.session.rollback()
            return jsonify({"error": str(e)}), 500

    # Register the blueprint
    app.register_blueprint(bp)