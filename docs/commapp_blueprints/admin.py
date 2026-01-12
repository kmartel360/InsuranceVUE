from flask import Blueprint, request, jsonify, current_app
import json
from sqlalchemy import text
from models import db
from utils.caching import cache_30min, invalidate_cache
from flasgger import swag_from


def register(app):
    bp = Blueprint("admin", __name__)

    jwt_req = getattr(app, "jwt_required", None)

    @bp.route("/settings/reset-and-seed", methods=["POST"])
    @swag_from({
        'tags': ['Admin'],
        'summary': 'Reset and seed database',
        'description': "Dangerous: reset DB tables and seed sample data. Requires JSON { 'confirm': 'yes' }.",
        'responses': {200: {'description': 'Reset and seeded'}, 400: {'description': 'Missing confirmation'}}
    })
    def api_reset_and_seed():
        data = request.get_json() or {}
        confirm = data.get("confirm")
        if confirm != "yes":
            return (
                jsonify({"error": "must provide JSON { 'confirm': 'yes' } to proceed"}),
                400,
            )
        try:
            db.session.execute(text("DELETE FROM policy_event"))
        except Exception:
            pass
        try:
            db.session.execute(text("DELETE FROM term"))
        except Exception:
            pass
        try:
            db.session.execute(text("DELETE FROM policy"))
        except Exception:
            pass
        try:
            db.session.execute(text("DELETE FROM client"))
        except Exception:
            pass
        db.session.commit()

        try:
            from scripts.sample_data import seed_sample_clients

            summary = seed_sample_clients(
                num_clients=20, start_customer=200000, force=True
            )
        except Exception as e:
            summary = {"error": str(e)}

        return jsonify({"status": "reset", "summary": summary})

    if jwt_req:
        api_reset_and_seed = jwt_req(api_reset_and_seed)

    @bp.route("/settings/clear-transactional-data", methods=["POST"])
    @swag_from({
        'tags': ['Admin'],
        'summary': 'Clear transactional data',
        'description': "Delete transactional tables (policy_event, term, policy, client_document, client). Requires JSON { 'confirm': 'yes' }.",
        'responses': {200: {'description': 'Cleared'}, 400: {'description': 'Missing confirmation'}, 500: {'description': 'Error'}}
    })
    def api_clear_transactional_data():
        data = request.get_json() or {}
        confirm = data.get("confirm")
        if confirm != "yes":
            return (
                jsonify({"error": "must provide JSON { 'confirm': 'yes' } to proceed"}),
                400,
            )

        try:
            # Delete tables where present; ignore missing tables
            try:
                db.session.execute(text("DELETE FROM policy_event"))
            except Exception:
                pass
            try:
                db.session.execute(text("DELETE FROM term"))
            except Exception:
                pass
            try:
                db.session.execute(text("DELETE FROM policy"))
            except Exception:
                pass
            try:
                db.session.execute(text("DELETE FROM client_document"))
            except Exception:
                pass
            try:
                db.session.execute(text("DELETE FROM client"))
            except Exception:
                pass
            db.session.commit()
            return jsonify({"status": "cleared"})
        except Exception as e:
            db.session.rollback()
            return jsonify({"error": str(e)}), 500

    if jwt_req:
        api_clear_transactional_data = jwt_req(api_clear_transactional_data)

    @bp.route("/settings/seed-sample-data", methods=["POST"])
    @swag_from({
        'tags': ['Admin'],
        'summary': 'Seed sample data',
        'description': 'Seed sample clients and related data. Accepts JSON {"force": true}.',
        'responses': {200: {'description': 'Seeded'}, 500: {'description': 'Error'}}
    })
    def api_seed_sample_data():
        data = request.get_json() or {}
        force = bool(data.get("force", False))
        try:
            from scripts.sample_data import seed_sample_clients

            result = seed_sample_clients(
                num_clients=20, start_customer=200000, force=force
            )
            return jsonify({"status": "seeded", "summary": result})
        except Exception as e:
            return jsonify({"status": "error", "error": str(e)}), 500

    if jwt_req:
        api_seed_sample_data = jwt_req(api_seed_sample_data)

    @bp.route("/settings/export-backup", methods=["GET"])
    @swag_from({
        'tags': ['Admin'],
        'summary': 'Export backup data',
        'description': 'Return database export for backup purposes (clients, terms, events, lobs).',
        'responses': {200: {'description': 'Backup JSON'}}
    })
    def api_export_backup():
        try:
            from models import Client, LineOfBusiness, PolicyEvent, Term

            try:
                from models import Budget
            except Exception:
                Budget = None
            try:
                from models import PersonalInfo
            except Exception:
                PersonalInfo = None

            clients = [
                (lambda c: {col.name: getattr(c, col.name) for col in c.__table__.columns})(c)
                for c in Client.query.order_by(Client.customer_code).all()
            ]
            terms = [
                (lambda t: {col.name: getattr(t, col.name) for col in t.__table__.columns})(t)
                for t in Term.query.all()
            ]
            events = [
                (lambda e: {col.name: getattr(e, col.name) for col in e.__table__.columns})(e)
                for e in PolicyEvent.query.all()
            ]
            lobs = []
            for l in LineOfBusiness.query.order_by(LineOfBusiness.name).all():
                try:
                    data = {col.name: getattr(l, col.name) for col in l.__table__.columns}
                except Exception:
                    data = {"id": getattr(l, "id", None), "name": getattr(l, "name", None)}
                lobs.append(data)

            out = {"clients": clients, "terms": terms, "events": events, "policy_types": lobs}
            if Budget is not None:
                try:
                    out["budget"] = [
                        {col.name: getattr(b, col.name) for col in b.__table__.columns}
                        for b in Budget.query.all()
                    ]
                except Exception:
                    out["budget"] = []
            if PersonalInfo is not None:
                try:
                    pi = PersonalInfo.query.first()
                    out["personal_info"] = (
                        {col.name: getattr(pi, col.name) for col in pi.__table__.columns}
                        if pi
                        else {}
                    )
                except Exception:
                    out["personal_info"] = {}

            return jsonify(out)
        except Exception as e:
            try:
                current_app.logger.exception("[ADMIN EXPORT] failed")
            except Exception:
                pass
            return jsonify({"error": str(e)}), 500

    if jwt_req:
        api_export_backup = jwt_req(api_export_backup)

    @bp.route("/months/<month>/delete", methods=["DELETE"])
    def api_delete_month(month):
        try:
            if not month or len(month) < 7:
                return jsonify({"error": "month must be YYYY-MM"}), 400
            try:
                year, mon = map(int, month.split("-"))
            except Exception:
                return jsonify({"error": "invalid month format, expected YYYY-MM"}), 400

            start = None
            end = None
            try:
                from datetime import date

                start = date(year, mon, 1)
                if mon == 12:
                    end = date(year + 1, 1, 1)
                else:
                    end = date(year, mon + 1, 1)
            except Exception:
                return jsonify({"error": "invalid month values"}), 400

            try:
                from models import PolicyEvent

                deleted = (
                    PolicyEvent.query.filter(PolicyEvent.statement_month >= start, PolicyEvent.statement_month < end).delete(synchronize_session=False)
                )
                db.session.commit()
            except Exception as e:
                try:
                    db.session.rollback()
                except Exception:
                    pass
                current_app.logger.exception("[ADMIN DELETE MONTH] delete failed")
                return jsonify({"error": str(e)}), 500

            return jsonify({"message": f"Deleted {deleted} events for {month}", "deleted": deleted})
        except Exception as e:
            current_app.logger.exception("[ADMIN DELETE MONTH] failed")
            return jsonify({"error": str(e)}), 500

    # Temporarily disable JWT requirement for delete month
    # if jwt_req:
    #     api_delete_month = jwt_req(api_delete_month)

    @bp.route("/audits/backfill", methods=["GET"])
    def api_backfill_audits():
        from models import BackfillAudit as _BackfillAudit

        limit = 50
        try:
            limit = int(request.args.get("limit") or 50)
        except Exception:
            limit = 50
        since = request.args.get("since")
        q = _BackfillAudit.query.order_by(_BackfillAudit.ts.desc())
        if since:
            try:
                sd = parse_date(since)
                if sd:
                    q = q.filter(_BackfillAudit.ts >= sd)
            except Exception:
                pass
        audits = q.limit(limit).all()
        out = []
        for a in audits:
            try:
                ev = json.loads(a.event_ids) if a.event_ids else None
            except Exception:
                ev = a.event_ids
            out.append(
                {
                    "id": a.id,
                    "operator": a.operator,
                    "ts": a.ts.isoformat() if a.ts else None,
                    "event_ids": ev,
                    "total_paid": (float(a.total_paid) if a.total_paid is not None else None),
                    "note": a.note,
                }
            )
        return jsonify({"count": len(out), "audits": out})

    if jwt_req:
        api_backfill_audits = jwt_req(api_backfill_audits)

    @bp.route("/export/clients-csv", methods=["GET"])
    def export_clients_csv():
        try:
            from models import Client

            si = io.StringIO()
            writer = None
            clients = Client.query.order_by(Client.customer_code).all()
            for c in clients:
                row = {
                    "id": getattr(c, "id", None),
                    "name": c.name,
                    "customer_code": c.customer_code,
                    "contact": getattr(c, "contact", None),
                    "phone": getattr(c, "phone", None),
                    "email": getattr(c, "email", None),
                    "address": getattr(c, "address", None),
                }
                if writer is None:
                    writer = csv.DictWriter(si, fieldnames=list(row.keys()))
                    writer.writeheader()
                writer.writerow(row)
            output = si.getvalue()
            return Response(
                output,
                mimetype="text/csv",
                headers={"Content-Disposition": "attachment; filename=clients.csv"},
            )
        except Exception as e:
            try:
                current_app.logger.exception("[ADMIN EXPORT CLIENTS CSV] failed")
            except Exception:
                pass
            return jsonify({"error": str(e)}), 500

    if jwt_req:
        export_clients_csv = jwt_req(export_clients_csv)

    @bp.route("/settings/import-clients-csv", methods=["POST"])
    def import_clients_csv():
        if "file" not in request.files:
            return jsonify({"error": "file required (multipart form-data)"}), 400
        f = request.files["file"]
        try:
            text = f.read().decode("utf-8")
            rdr = csv.DictReader(io.StringIO(text))
        except Exception as e:
            return jsonify({"error": "invalid CSV: " + str(e)}), 400
        from models import Client

        inserted = 0
        updated = 0
        try:
            for r in rdr:
                code = (r.get("customer_code") or "").strip()
                if not code:
                    continue
                c = Client.query.filter_by(customer_code=code).first()
                if c:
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
            try:
                current_app.logger.exception("[ADMIN IMPORT CLIENTS CSV] failed")
            except Exception:
                pass
            return jsonify({"error": str(e)}), 500

    if jwt_req:
        import_clients_csv = jwt_req(import_clients_csv)

    @bp.route("/settings/import-backup", methods=["POST"])
    def api_import_backup():
        if "file" not in request.files:
            return jsonify({"error": "file required (multipart form-data)"}), 400
        f = request.files["file"]
        try:
            payload = json.load(f)
        except Exception as e:
            return jsonify({"error": "invalid JSON: " + str(e)}), 400
        confirm = request.form.get("confirm") or request.args.get("confirm")
        if confirm != "yes":
            return jsonify({"error": "must provide 'confirm=yes' to proceed"}), 400

        from models import Client, db

        inserted = {"clients": 0, "clients_updated": 0, "terms": 0, "events": 0}
        try:
            clients = payload.get("clients", [])
            for c in clients:
                code = c.get("customer_code")
                if not code:
                    continue
                existing = Client.query.filter_by(customer_code=code).first()
                if existing:
                    for fld in (
                        "name",
                        "customer_type",
                        "first_name",
                        "last_name",
                        "company_name",
                        "contact",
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
                        if fld in c:
                            setattr(existing, fld, c.get(fld))
                    inserted["clients_updated"] += 1
                else:
                    newc = Client(name=c.get("name") or "", customer_code=code)
                    for fld in (
                        "customer_type",
                        "first_name",
                        "last_name",
                        "company_name",
                        "contact",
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
                        if fld in c:
                            try:
                                setattr(newc, fld, c.get(fld))
                            except Exception:
                                pass
                    db.session.add(newc)
                    inserted["clients"] += 1
            db.session.commit()
            return jsonify({"status": "imported", "summary": inserted})
        except Exception as e:
            db.session.rollback()
            try:
                current_app.logger.exception("[ADMIN IMPORT] failed")
            except Exception:
                pass
            return jsonify({"error": str(e)}), 500

    if jwt_req:
        api_import_backup = jwt_req(api_import_backup)

    # ============================================================================
    # Insurance Company Management
    # ============================================================================

    @bp.route("/admin/insurance-companies", methods=["GET"])
    @cache_30min  # Cache insurance companies list for 30 minutes
    def list_insurance_companies():
        """List all insurance companies."""
        from models import InsuranceCompany
        companies = InsuranceCompany.query.order_by(InsuranceCompany.name).all()
        return jsonify([c.to_dict() for c in companies])

    @bp.route("/admin/insurance-companies", methods=["POST"])
    def create_insurance_company():
        """Create a new insurance company."""
        from models import InsuranceCompany
        data = request.get_json() or {}
        
        if not data.get("name"):
            return jsonify({"error": "name is required"}), 400
        
        # Check for duplicate
        if InsuranceCompany.query.filter_by(name=data["name"]).first():
            return jsonify({"error": "Insurance company with this name already exists"}), 409
        
        try:
            company = InsuranceCompany(
                name=data.get("name"),
                address1=data.get("address1"),
                address2=data.get("address2"),
                city=data.get("city"),
                province=data.get("province"),
                postal_code=data.get("postal_code"),
                phone=data.get("phone"),
                email=data.get("email"),
                website=data.get("website"),
            )
            db.session.add(company)
            db.session.commit()
            # Invalidate cache after creating
            invalidate_cache('/api/admin/insurance-companies')
            return jsonify(company.to_dict()), 201
        except Exception as e:
            db.session.rollback()
            return jsonify({"error": str(e)}), 500

    @bp.route("/admin/insurance-companies/<int:company_id>", methods=["GET"])
    def get_insurance_company(company_id):
        """Get a specific insurance company."""
        from models import InsuranceCompany
        company = InsuranceCompany.query.get_or_404(company_id)
        return jsonify(company.to_dict())

    @bp.route("/admin/insurance-companies/<int:company_id>", methods=["PUT"])
    def update_insurance_company(company_id):
        """Update an insurance company."""
        from models import InsuranceCompany
        company = InsuranceCompany.query.get_or_404(company_id)
        data = request.get_json() or {}
        
        # Check for name duplicate if name is being changed
        if "name" in data and data["name"] != company.name:
            if InsuranceCompany.query.filter_by(name=data["name"]).first():
                return jsonify({"error": "Insurance company with this name already exists"}), 409
            company.name = data["name"]
        
        # Update other fields
        for field in ["address1", "address2", "city", "province", "postal_code", "phone", "email", "website"]:
            if field in data:
                setattr(company, field, data[field])
        
        try:# Invalidate cache after updating
            invalidate_cache('/api/admin/insurance-companies')
            
            db.session.commit()
            return jsonify(company.to_dict())
        except Exception as e:
            db.session.rollback()
            return jsonify({"error": str(e)}), 500

    @bp.route("/admin/insurance-companies/<int:company_id>", methods=["DELETE"])
    def delete_insurance_company(company_id):
        """Delete an insurance company."""
        from models import InsuranceCompany
        company = InsuranceCompany.query.get_or_404(company_id)
        
        try:
            # Invalidate cache after deleting
            invalidate_cache('/api/admin/insurance-companies')
            db.session.delete(company)
            db.session.commit()
            return jsonify({"message": "Insurance company deleted"}), 200
        except Exception as e:
            db.session.rollback()
            return jsonify({"error": str(e)}), 500

    if jwt_req:
        list_insurance_companies = jwt_req(list_insurance_companies)
        create_insurance_company = jwt_req(create_insurance_company)
        get_insurance_company = jwt_req(get_insurance_company)
        update_insurance_company = jwt_req(update_insurance_company)
        delete_insurance_company = jwt_req(delete_insurance_company)

    app.register_blueprint(bp, url_prefix="/api")
