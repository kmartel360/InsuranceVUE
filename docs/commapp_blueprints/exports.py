"""
Exports Blueprint - CSV/PDF export functionality for commissions, clients, and reports
"""

from io import StringIO, BytesIO
import csv
import io
from datetime import date
from flask import Blueprint, request, Response, jsonify, current_app

from models import Client, Term as Policy, PolicyEvent, LineOfBusiness, InsuranceCompany
from utils.date import month_window


def register(app):
    bp = Blueprint("exports", __name__)
    
    # Get JWT decorator if configured
    jwt_req = getattr(app, "jwt_required", None)
    
    def apply_auth(func):
        """Apply JWT authentication if configured"""
        return jwt_req(func) if jwt_req else func

    # ==================== CLIENT EXPORTS ====================
    
    @bp.route("/export/clients-csv", methods=["GET"])
    @apply_auth
    def export_clients_csv():
        """Export all clients to CSV with complete field set"""
        try:
            si = io.StringIO()
            writer = csv.writer(si)
            
            # Write header with all Client model fields
            writer.writerow([
                "id",
                "customer_code",
                "name",
                "customer_type",
                "first_name",
                "last_name",
                "first_name_2",
                "last_name_2",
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
                "created_at",
                "updated_at",
                "_version"
            ])
            
            clients = Client.query.order_by(Client.customer_code).all()
            for c in clients:
                writer.writerow([
                    c.id,
                    c.customer_code,
                    c.name or "",
                    c.customer_type or "",
                    c.first_name or "",
                    c.last_name or "",
                    c.first_name_2 or "",
                    c.last_name_2 or "",
                    c.company_name or "",
                    c.contact or "",
                    c.phone or "",
                    c.email or "",
                    c.address or "",
                    c.address1 or "",
                    c.address2 or "",
                    c.city or "",
                    c.province or "",
                    c.postal_code or "",
                    "Yes" if c.active else "No",
                    c.created_at.isoformat() if c.created_at else "",
                    c.updated_at.isoformat() if c.updated_at else "",
                    c._version or 1
                ])
            
            output = si.getvalue()
            resp = Response(output, mimetype="text/csv")
            resp.headers["Content-Disposition"] = f"attachment; filename=clients_{date.today().isoformat()}.csv"
            return resp
            
        except Exception as e:
            current_app.logger.exception("[EXPORT CLIENTS CSV] failed")
            return jsonify({"error": str(e)}), 500

    @bp.route("/export/clients-missing-contacts", methods=["GET"])
    @apply_auth
    def export_clients_missing_contacts():
        """Export clients with missing contact information"""
        try:
            si = io.StringIO()
            writer = csv.writer(si)
            writer.writerow([
                "id",
                "customer_code",
                "name",
                "customer_type",
                "missing_fields"
            ])
            
            clients = Client.query.filter_by(active=True).all()
            for c in clients:
                missing = []
                if not c.phone:
                    missing.append("phone")
                if not c.email:
                    missing.append("email")
                if not c.address and not c.address1:
                    missing.append("address")
                
                if missing:
                    writer.writerow([
                        c.id,
                        c.customer_code,
                        c.name or "",
                        c.customer_type or "",
                        ", ".join(missing)
                    ])
            
            output = si.getvalue()
            resp = Response(output, mimetype="text/csv")
            resp.headers["Content-Disposition"] = "attachment; filename=clients_missing_contacts.csv"
            return resp
            
        except Exception as e:
            current_app.logger.exception("[EXPORT MISSING CONTACTS] failed")
            return jsonify({"error": str(e)}), 500

    # ==================== POLICY EXPORTS ====================
    
    @bp.route("/export/policies-csv", methods=["GET"])
    @apply_auth
    def export_policies_csv():
        """Export all policies/terms to CSV with complete field set"""
        try:
            si = io.StringIO()
            writer = csv.writer(si)
            
            # Write header with all Policy model fields
            writer.writerow([
                "id",
                "client_id",
                "client_customer_code",
                "client_name",
                "policy_number",
                "line_of_business",
                "line_of_business_id",
                "insurance_company",
                "insurance_company_id",
                "start_date",
                "expiry_date",
                "is_renewal",
                "premium",
                "latest_premium",
                "commission_rate",
                "actual_commission",
                "is_active",
                "statement_month",
                "created_at",
                "updated_at",
                "_version"
            ])
            
            policies = Policy.query.order_by(Policy.policy_number, Policy.start_date.desc()).all()
            for p in policies:
                client = Client.query.get(p.client_id)
                lob = LineOfBusiness.query.get(p.line_of_business_id) if p.line_of_business_id else None
                ins_co = InsuranceCompany.query.get(p.insurance_company_id) if p.insurance_company_id else None
                
                writer.writerow([
                    p.id,
                    p.client_id,
                    p.client_customer_code,
                    client.name if client else "",
                    p.policy_number or "",
                    lob.name if lob else "",
                    p.line_of_business_id or "",
                    ins_co.name if ins_co else "",
                    p.insurance_company_id or "",
                    p.start_date.isoformat() if p.start_date else "",
                    p.expiry_date.isoformat() if p.expiry_date else "",
                    "Yes" if p.is_renewal else "No",
                    float(p.premium) if p.premium else "",
                    float(p.latest_premium) if p.latest_premium else "",
                    float(p.commission_rate) if p.commission_rate else "",
                    float(p.actual_commission) if p.actual_commission else "",
                    "Yes" if p.is_active else "No",
                    p.statement_month.isoformat() if p.statement_month else "",
                    p.created_at.isoformat() if p.created_at else "",
                    p.updated_at.isoformat() if p.updated_at else "",
                    p._version or 1
                ])
            
            output = si.getvalue()
            resp = Response(output, mimetype="text/csv")
            resp.headers["Content-Disposition"] = f"attachment; filename=policies_{date.today().isoformat()}.csv"
            return resp
            
        except Exception as e:
            current_app.logger.exception("[EXPORT POLICIES CSV] failed")
            return jsonify({"error": str(e)}), 500

    # ==================== COMMISSION EXPORTS ====================
    
    @bp.route("/export/commissions", methods=["GET"])
    @apply_auth
    def export_commissions():
        """Export commission statement for a specific month with complete event details"""
        try:
            # Parse month parameter
            q = request.args.get("month")
            if q:
                try:
                    year, month = map(int, q.split("-"))
                    month_start, month_end = month_window(year, month)
                except Exception:
                    return jsonify({"error": "invalid month format, expected YYYY-MM"}), 400
            else:
                today = date.today()
                month_start, month_end = month_window(today.year, today.month)

            # Query events for the month
            events = PolicyEvent.query.filter(
                PolicyEvent.statement_month >= month_start.isoformat()[:7],
                PolicyEvent.statement_month < month_end.isoformat()[:7]
            ).order_by(PolicyEvent.policy_id, PolicyEvent.start_date).all()
            
            si = StringIO()
            writer = csv.writer(si)
            
            # Write header with complete PolicyEvent fields
            writer.writerow([
                "event_id",
                "policy_id",
                "client_id",
                "client_customer_code",
                "client_name",
                "policy_number",
                "transaction_type",
                "line_of_business",
                "insurance_company",
                "start_date",
                "expiry_date",
                "statement_month",
                "premium",
                "commission_rate",
                "commission_amount",
                "actual_commission",
                "paid_commission"
            ])

            for e in events:
                # Lookup related entities
                client = Client.query.get(e.client_id) if e.client_id else None
                lob = LineOfBusiness.query.get(e.line_of_business_id) if e.line_of_business_id else None
                ins_co = InsuranceCompany.query.get(e.insurance_company_id) if e.insurance_company_id else None
                
                # Calculate commissions
                premium_val = float(e.premium) if e.premium else 0.0
                rate_val = float(e.commission_rate) if e.commission_rate else 0.0
                commission_amount = premium_val * rate_val
                actual_comm = float(e.actual_commission) if e.actual_commission else None
                paid_comm = actual_comm if actual_comm is not None else (commission_amount * 0.65)
                
                writer.writerow([
                    e.id,
                    e.policy_id,
                    e.client_id,
                    e.client_customer_code or "",
                    client.name if client else "",
                    e.policy_number or "",
                    e.transaction_type or "",
                    lob.name if lob else "",
                    ins_co.name if ins_co else "",
                    e.start_date.isoformat() if e.start_date else "",
                    e.expiry_date.isoformat() if e.expiry_date else "",
                    e.statement_month or "",
                    f"{premium_val:.2f}",
                    f"{rate_val:.4f}",
                    f"{commission_amount:.2f}",
                    f"{actual_comm:.2f}" if actual_comm is not None else "",
                    f"{paid_comm:.2f}"
                ])
            
            output = si.getvalue()
            resp = Response(output, mimetype="text/csv")
            resp.headers["Content-Disposition"] = f"attachment; filename=commissions_{month_start.isoformat()[:7]}.csv"
            return resp
            
        except Exception as e:
            current_app.logger.exception("[EXPORT COMMISSIONS] failed")
            return jsonify({"error": str(e)}), 500

    @bp.route("/export/commissions-pdf", methods=["GET"])
    @apply_auth
    def export_commissions_pdf():
        """Export commission statement as PDF for a specific month"""
        try:
            # Lazy import ReportLab
            try:
                from reportlab.pdfgen import canvas as rl_canvas
                from reportlab.lib.pagesizes import letter
                from reportlab.lib.units import inch
            except ImportError:
                return jsonify({"error": "ReportLab library is not installed"}), 500

            # Parse month parameter
            q = request.args.get("month")
            if q:
                try:
                    year, month = map(int, q.split("-"))
                    month_start, month_end = month_window(year, month)
                except Exception:
                    return jsonify({"error": "invalid month format, expected YYYY-MM"}), 400
            else:
                today = date.today()
                month_start, month_end = month_window(today.year, today.month)
                q = f"{today.year}-{today.month:02d}"

            # Query events
            events = PolicyEvent.query.filter(
                PolicyEvent.statement_month >= month_start.isoformat()[:7],
                PolicyEvent.statement_month < month_end.isoformat()[:7]
            ).order_by(PolicyEvent.policy_id, PolicyEvent.start_date).all()

            # Create PDF
            buf = BytesIO()
            c = rl_canvas.Canvas(buf, pagesize=letter)
            width, height = letter
            margin = inch * 0.5
            y = height - margin

            # Header
            c.setFont("Helvetica-Bold", 16)
            c.drawString(margin, y, f"Commission Statement — {q}")
            y -= 30

            # Summary stats
            total_premium = sum(float(e.premium or 0) for e in events)
            total_commission = sum(float(e.actual_commission or 0) if e.actual_commission else (float(e.premium or 0) * float(e.commission_rate or 0) * 0.65) for e in events)
            
            c.setFont("Helvetica", 12)
            c.drawString(margin, y, f"Total Events: {len(events)}")
            y -= 15
            c.drawString(margin, y, f"Total Premium: ${total_premium:,.2f}")
            y -= 15
            c.drawString(margin, y, f"Total Commission: ${total_commission:,.2f}")
            y -= 30

            # Table header
            c.setFont("Helvetica-Bold", 10)
            c.drawString(margin, y, "Client")
            c.drawString(margin + 150, y, "Policy #")
            c.drawString(margin + 250, y, "Type")
            c.drawString(margin + 320, y, "Premium")
            c.drawString(margin + 400, y, "Commission")
            y -= 15
            c.line(margin, y, width - margin, y)
            y -= 5

            # Table rows
            c.setFont("Helvetica", 9)
            for e in events:
                if y < inch:
                    c.showPage()
                    y = height - margin
                    c.setFont("Helvetica", 9)
                
                client = Client.query.get(e.client_id) if e.client_id else None
                premium_val = float(e.premium or 0)
                comm_val = float(e.actual_commission) if e.actual_commission else (premium_val * float(e.commission_rate or 0) * 0.65)
                
                c.drawString(margin, y, (client.name if client else "")[:20])
                c.drawString(margin + 150, y, (e.policy_number or "")[:15])
                c.drawString(margin + 250, y, (e.transaction_type or "")[:10])
                c.drawString(margin + 320, y, f"${premium_val:,.2f}")
                c.drawString(margin + 400, y, f"${comm_val:,.2f}")
                y -= 12

            c.save()
            buf.seek(0)
            
            resp = Response(buf.getvalue(), mimetype="application/pdf")
            resp.headers["Content-Disposition"] = f"attachment; filename=commissions_{q}.pdf"
            return resp
            
        except Exception as e:
            current_app.logger.exception("[EXPORT COMMISSIONS PDF] failed")
            return jsonify({"error": str(e)}), 500

    # ==================== EVENT EXPORTS ====================
    
    @bp.route("/export/events-csv", methods=["GET"])
    @apply_auth
    def export_events_csv():
        """Export all policy events to CSV with complete field set"""
        try:
            si = io.StringIO()
            writer = csv.writer(si)
            
            # Write header with all PolicyEvent fields
            writer.writerow([
                "id",
                "policy_id",
                "client_id",
                "client_customer_code",
                "policy_number",
                "transaction_type",
                "start_date",
                "expiry_date",
                "premium",
                "commission_rate",
                "actual_commission",
                "line_of_business_id",
                "insurance_company_id",
                "statement_month",
                "original_policy_id",
                "created_at",
                "updated_at",
                "deleted_at"
            ])
            
            # Optional filters
            policy_id = request.args.get("policy_id", type=int)
            client_id = request.args.get("client_id", type=int)
            
            query = PolicyEvent.query
            if policy_id:
                query = query.filter_by(policy_id=policy_id)
            if client_id:
                query = query.filter_by(client_id=client_id)
            
            events = query.order_by(PolicyEvent.policy_id, PolicyEvent.start_date.desc()).all()
            
            for e in events:
                writer.writerow([
                    e.id,
                    e.policy_id,
                    e.client_id,
                    e.client_customer_code or "",
                    e.policy_number or "",
                    e.transaction_type or "",
                    e.start_date.isoformat() if e.start_date else "",
                    e.expiry_date.isoformat() if e.expiry_date else "",
                    float(e.premium) if e.premium else "",
                    float(e.commission_rate) if e.commission_rate else "",
                    float(e.actual_commission) if e.actual_commission else "",
                    e.line_of_business_id or "",
                    e.insurance_company_id or "",
                    e.statement_month or "",
                    e.original_policy_id or "",
                    e.created_at.isoformat() if e.created_at else "",
                    e.updated_at.isoformat() if e.updated_at else "",
                    e.deleted_at.isoformat() if e.deleted_at else ""
                ])
            
            output = si.getvalue()
            resp = Response(output, mimetype="text/csv")
            resp.headers["Content-Disposition"] = f"attachment; filename=events_{date.today().isoformat()}.csv"
            return resp
            
        except Exception as e:
            current_app.logger.exception("[EXPORT EVENTS CSV] failed")
            return jsonify({"error": str(e)}), 500

    # ==================== REFERENCE DATA EXPORTS ====================
    
    @bp.route("/export/lines-of-business-csv", methods=["GET"])
    @apply_auth
    def export_lobs_csv():
        """Export all lines of business with commission rates"""
        try:
            si = io.StringIO()
            writer = csv.writer(si)
            
            writer.writerow([
                "id",
                "name",
                "commission_rate"
            ])
            
            lobs = LineOfBusiness.query.order_by(LineOfBusiness.name).all()
            for lob in lobs:
                writer.writerow([
                    lob.id,
                    lob.name or "",
                    float(lob.commission_rate) if lob.commission_rate else ""
                ])
            
            output = si.getvalue()
            resp = Response(output, mimetype="text/csv")
            resp.headers["Content-Disposition"] = "attachment; filename=lines_of_business.csv"
            return resp
            
        except Exception as e:
            current_app.logger.exception("[EXPORT LOBS CSV] failed")
            return jsonify({"error": str(e)}), 500

    @bp.route("/export/insurance-companies-csv", methods=["GET"])
    @apply_auth
    def export_insurance_companies_csv():
        """Export all insurance companies"""
        try:
            si = io.StringIO()
            writer = csv.writer(si)
            
            writer.writerow([
                "id",
                "name",
                "code"
            ])
            
            companies = InsuranceCompany.query.order_by(InsuranceCompany.name).all()
            for co in companies:
                writer.writerow([
                    co.id,
                    co.name or "",
                    co.code or ""
                ])
            
            output = si.getvalue()
            resp = Response(output, mimetype="text/csv")
            resp.headers["Content-Disposition"] = "attachment; filename=insurance_companies.csv"
            return resp
            
        except Exception as e:
            current_app.logger.exception("[EXPORT INSURANCE COMPANIES CSV] failed")
            return jsonify({"error": str(e)}), 500

    app.register_blueprint(bp)
