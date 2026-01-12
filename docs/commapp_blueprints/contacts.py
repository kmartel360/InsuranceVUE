from flask import Blueprint, request, jsonify, current_app
from sqlalchemy import text
from models import db, Contact


def register(app):
    bp = Blueprint("contacts", __name__)

    @bp.route("/contacts", methods=["GET", "POST"])
    def api_contacts():
        if request.method == "GET":
            try:
                q = (request.args.get("q") or request.args.get("search") or "").strip()
                if q:
                    pat = f"%{q}%"
                    rows = db.session.execute(
                        text(
                            "SELECT id,name,address1,address2,city,province,postal_code,created_at FROM contacts WHERE upper(name) LIKE upper(:pat) ORDER BY name LIMIT 50"
                        ),
                        {"pat": pat},
                    ).fetchall()
                else:
                    rows = db.session.execute(
                        text(
                            "SELECT id,name,address1,address2,city,province,postal_code,created_at FROM contacts ORDER BY name"
                        )
                    ).fetchall()

                def row_to_dict(r):
                    if r is None:
                        return None
                    try:
                        if hasattr(r, "_mapping"):
                            return dict(r._mapping)
                        return dict(r)
                    except Exception:
                        try:
                            return {k: r[k] for k in r.keys()}
                        except Exception:
                            return {i: r[i] for i in range(len(r))}

                out = [row_to_dict(r) for r in rows]
                for rec in out:
                    try:
                        v = rec.get("created_at")
                        if v is not None and hasattr(v, "isoformat"):
                            rec["created_at"] = v.isoformat()
                        elif v is not None:
                            rec["created_at"] = str(v)
                    except Exception:
                        pass
                return jsonify(out)
            except Exception as e:
                try:
                    current_app.logger.exception("[API CONTACTS] list failed")
                except Exception:
                    pass
                return jsonify({"error": str(e)}), 500

        # POST: create new contact
        data = request.get_json() or {}
        name = data.get("name")
        if not name:
            return jsonify({"error": "name required"}), 400
        
        try:
            contact = Contact(
                name=name,
                address1=data.get("address1"),
                address2=data.get("address2"),
                city=data.get("city"),
                province=data.get("province"),
                postal_code=data.get("postal_code"),
            )
            db.session.add(contact)
            db.session.commit()
            return jsonify(contact.to_dict()), 201
        except Exception as e:
            try:
                db.session.rollback()
            except Exception:
                pass
            try:
                current_app.logger.exception("[API CONTACTS] create failed")
            except Exception:
                pass
            return jsonify({"error": str(e)}), 500

    @bp.route("/contacts/<int:contact_id>", methods=["GET", "PUT", "DELETE"])
    def api_contact_detail(contact_id):
        if request.method == "GET":
            try:
                row = db.session.execute(
                    text(
                        "SELECT id,name,address1,address2,city,province,postal_code,created_at FROM contacts WHERE id = :id"
                    ),
                    {"id": contact_id},
                ).fetchone()
                if not row:
                    return jsonify({"error": "not found"}), 404
                try:
                    result = dict(row._mapping) if hasattr(row, "_mapping") else dict(row)
                except Exception:
                    try:
                        result = {k: row[k] for k in row.keys()}
                    except Exception:
                        result = {i: row[i] for i in range(len(row))}
                try:
                    v = result.get("created_at")
                    if v is not None and hasattr(v, "isoformat"):
                        result["created_at"] = v.isoformat()
                    elif v is not None:
                        result["created_at"] = str(v)
                except Exception:
                    pass
                return jsonify(result)
            except Exception as e:
                try:
                    current_app.logger.exception("[API CONTACTS] get failed")
                except Exception:
                    pass
                return jsonify({"error": str(e)}), 500

        if request.method == "DELETE":
            try:
                db.session.execute(text("DELETE FROM contacts WHERE id = :id"), {"id": contact_id})
                db.session.commit()
                return jsonify({"status": "deleted"})
            except Exception as e:
                try:
                    db.session.rollback()
                except Exception:
                    pass
                try:
                    current_app.logger.exception("[API CONTACTS] delete failed")
                except Exception:
                    pass
                return jsonify({"error": str(e)}), 500

        data = request.get_json() or {}
        try:
            existing = db.session.execute(text("SELECT id FROM contacts WHERE id = :id"), {"id": contact_id}).fetchone()
            if not existing:
                return jsonify({"error": "not found"}), 404
            name = data.get("name")
            address1 = data.get("address1")
            address2 = data.get("address2")
            city = data.get("city")
            province = data.get("province")
            postal_code = data.get("postal_code")
            db.session.execute(
                text(
                    "UPDATE contacts SET name = :name, address1 = :a1, address2 = :a2, city = :city, province = :prov, postal_code = :pc WHERE id = :id"
                ),
                {
                    "name": name,
                    "a1": address1,
                    "a2": address2,
                    "city": city,
                    "prov": province,
                    "pc": postal_code,
                    "id": contact_id,
                },
            )
            db.session.commit()
            row = db.session.execute(
                text(
                    "SELECT id,name,address1,address2,city,province,postal_code,created_at FROM contacts WHERE id = :id"
                ),
                {"id": contact_id},
            ).fetchone()
            if row is None:
                return jsonify({"error": "not found after update"}), 500
            try:
                result = dict(row._mapping) if hasattr(row, "_mapping") else dict(row)
            except Exception:
                try:
                    result = {k: row[k] for k in row.keys()}
                except Exception:
                    result = {i: row[i] for i in range(len(row))}
            try:
                v = result.get("created_at")
                if v is not None and hasattr(v, "isoformat"):
                    result["created_at"] = v.isoformat()
                elif v is not None:
                    result["created_at"] = str(v)
            except Exception:
                pass
            return jsonify(result)
        except Exception as e:
            try:
                db.session.rollback()
            except Exception:
                pass
            try:
                current_app.logger.exception("[API CONTACTS] update failed")
            except Exception:
                pass
            return jsonify({"error": str(e)}), 500

    app.register_blueprint(bp, url_prefix="/api")
