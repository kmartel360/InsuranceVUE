from flask import Blueprint, request, jsonify, current_app
from datetime import datetime, date, timedelta
from sqlalchemy import text, or_
from models import db
from utils.pagination import paginate, get_sort_params, apply_sorting


def register(app):
    bp = Blueprint("todos", __name__)

    @bp.route("/todos", methods=["GET", "POST"])
    def api_todos():
        from models import TodoItem

        client_q = request.args.get("client") or request.args.get("client_customer_code")

        if request.method == "GET":
            try:
                q = TodoItem.query
                
                # Filter by client
                if client_q:
                    q = q.filter(TodoItem.client_customer_code == client_q)
                
                # Filter by priority (comma-separated: ?priority=high,urgent)
                priority = request.args.get('priority')
                if priority:
                    priorities = [p.strip() for p in priority.split(',')]
                    q = q.filter(TodoItem.priority.in_(priorities))
                
                # Filter by category
                category = request.args.get('category')
                if category:
                    q = q.filter(TodoItem.category == category)
                
                # Filter by status (active, overdue, completed)
                status = request.args.get('status')
                if status == 'completed':
                    q = q.filter(TodoItem.completed == True)
                elif status == 'active':
                    q = q.filter(TodoItem.completed == False)
                    q = q.filter(or_(TodoItem.follow_up_date >= date.today(), TodoItem.follow_up_date == None))
                elif status == 'overdue':
                    q = q.filter(TodoItem.completed == False)
                    q = q.filter(TodoItem.follow_up_date < date.today())
                
                # Filter overdue only (?overdue=true)
                if request.args.get('overdue') == 'true':
                    q = q.filter(TodoItem.completed == False)
                    q = q.filter(TodoItem.follow_up_date < date.today())
                
                # Filter by days parameter (upcoming + overdue)
                days_param = request.args.get('days', type=int)
                if days_param is not None:
                    cutoff_date = date.today() + timedelta(days=days_param)
                    # Include all to-dos with follow_up_date <= cutoff_date (includes past due)
                    q = q.filter(
                        or_(
                            TodoItem.follow_up_date <= cutoff_date,
                            TodoItem.follow_up_date == None
                        )
                    )
                
                # Apply sorting
                sort_field, sort_order = get_sort_params(
                    allowed_fields=['priority', 'follow_up_date', 'created_at', 'completed', 'category'],
                    default_sort='follow_up_date',
                    default_order='asc'
                )
                q = apply_sorting(q, TodoItem, sort_field, sort_order)
                
                # Check for pagination
                page = request.args.get('page', type=int)
                limit = request.args.get('limit', type=int)
                
                if page or limit:
                    # Return paginated response using to_dict()
                    result = paginate(q)
                    return jsonify(result.to_dict(lambda t: t.to_dict()))
                
                # Return non-paginated response for backward compatibility
                todos = q.all()
                return jsonify([t.to_dict() for t in todos])
            except Exception as e:
                current_app.logger.exception("Error listing todos")
                return jsonify({"error": str(e)}), 500

        # POST request
        try:
            data = request.get_json() or {}
            note = data.get("note", "").strip()
            
            if not note:
                return jsonify({"error": "note is required"}), 400

            # Create todo with new fields
            todo = TodoItem(
                note=note,
                description=data.get("description"),
                priority=data.get("priority", "medium"),
                category=data.get("category", "general")
            )
            
            # Handle client link
            client_customer_code = data.get("client_customer_code") or data.get("client")
            if client_customer_code:
                # Resolve client to get both id and customer_code
                from models import Client
                client = Client.query.filter_by(customer_code=client_customer_code).first()
                if client:
                    todo.client_id = client.id  # Integer FK
                    todo.client_customer_code = client.customer_code  # External identifier
                else:
                    # Client doesn't exist, just set customer_code
                    todo.client_customer_code = client_customer_code
            
            # Handle follow_up_date
            follow_up_date = data.get("follow_up_date")
            if follow_up_date:
                try:
                    todo.follow_up_date = datetime.strptime(follow_up_date, "%Y-%m-%d").date()
                except Exception:
                    return jsonify({"error": "invalid date format"}), 400

            # Handle completion
            if data.get("completed"):
                todo.completed = True
                todo.completed_at = datetime.utcnow().date()
                todo.completed_by = data.get("completed_by")

            db.session.add(todo)
            db.session.commit()

            return jsonify(todo.to_dict()), 201
        except Exception as e:
            db.session.rollback()
            current_app.logger.exception("Error creating todo")
            return jsonify({"error": str(e)}), 500
        except Exception as e:
            db.session.rollback()
            current_app.logger.exception("Error creating todo")
            return jsonify({"error": str(e)}), 500

    @bp.route("/todos/<int:todo_id>", methods=["PUT", "DELETE"])
    def api_todo_item(todo_id):
        from models import TodoItem

        try:
            todo = TodoItem.query.get_or_404(todo_id)

            if request.method == "DELETE":
                db.session.delete(todo)
                db.session.commit()
                return jsonify({"status": "deleted"})

            # PUT request
            data = request.get_json() or {}

            # Update basic fields
            if "note" in data:
                todo.note = data["note"]
            
            if "description" in data:
                todo.description = data["description"]
            
            if "priority" in data:
                todo.priority = data["priority"]
            
            if "category" in data:
                todo.category = data["category"]
            
            if "completed_by" in data:
                todo.completed_by = data.get("completed_by")
                
            # Update client link
            if "client_customer_code" in data:
                new_code = data.get("client_customer_code")
                if new_code:
                    # Resolve client to populate both id and customer_code
                    from models import Client
                    client = Client.query.filter_by(customer_code=new_code).first()
                    if client:
                        todo.client_id = client.id
                        todo.client_customer_code = client.customer_code
                    else:
                        todo.client_customer_code = new_code
                else:
                    # Clear client link
                    todo.client_id = None
                    todo.client_customer_code = None
            
            # Update follow_up_date        
            if "follow_up_date" in data:
                if data["follow_up_date"]:
                    try:
                        todo.follow_up_date = datetime.strptime(data["follow_up_date"], "%Y-%m-%d").date()
                    except Exception:
                        return jsonify({"error": "invalid date format"}), 400
                else:
                    todo.follow_up_date = None
            
            # Update completion status        
            if "completed" in data:
                todo.completed = data["completed"]
                if todo.completed:
                    todo.completed_at = datetime.utcnow().date()
                    if "completed_by" in data:
                        todo.completed_by = data.get("completed_by")
                else:
                    todo.completed_at = None

            todo.updated_at = datetime.utcnow().date()
            db.session.commit()

            return jsonify(todo.to_dict())
        except Exception as e:
            db.session.rollback()
            current_app.logger.exception("Error updating/deleting todo")
            return jsonify({"error": str(e)}), 500
        except Exception as e:
            db.session.rollback()
            current_app.logger.exception("Error updating/deleting todo")
            return jsonify({"error": str(e)}), 500

    app.register_blueprint(bp, url_prefix="/api")
