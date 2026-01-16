from flask import jsonify, request
from apifairy import authenticate, body, response, other_responses
from app.extensions import db
from app.utils.pagination import paginate, get_sort_params, apply_sorting
from app.utils.filters import apply_filters
from app.utils.query_optimization import optimize_todo_query
from . import api_bp
from .schemas import TodoItemSchema
import models

todo_schema = TodoItemSchema()
todos_schema = TodoItemSchema(many=True)


@api_bp.route('/todos', methods=['GET'])
def get_todos():
    """
    Get all todo items with optional pagination, filtering, and sorting.
    
    Query Parameters:
    - page: Page number for pagination
    - limit: Items per page (max 500, default 50)
    - sort: Sort field (follow_up_date, created_at, priority)
    - order: Sort order (asc, desc)
    - include: Comma-separated includes (client)
    - filter[field_operator]=value: Advanced filtering
    
    Examples:
    - /todos?filter[client_customer_code_eq]=123456
    - /todos?filter[completed_eq]=false&sort=follow_up_date&order=asc
    - /todos?filter[priority_eq]=urgent&filter[category_eq]=follow_up
    """
    use_pagination = request.args.get('page') is not None or request.args.get('limit') is not None
    
    # Parse includes
    include = (request.args.get('include') or '').lower()
    include_client = 'client' in include
    
    # Get sort parameters
    sort_field, sort_order = get_sort_params(
        allowed_fields=['follow_up_date', 'created_at', 'priority', 'category', 'completed'],
        default_sort='follow_up_date',
        default_order='asc'
    )
    
    # Build query with optimization
    todos_q = models.TodoItem.query
    todos_q = optimize_todo_query(todos_q, include_client=include_client)
    
    # Apply filters
    todos_q = apply_filters(
        todos_q,
        models.TodoItem,
        allowed_fields=['client_customer_code', 'completed', 'priority', 'category',
                        'follow_up_date', 'completed_at', 'created_at', 'note']
    )
    
    # Apply sorting with nulls last for follow_up_date
    if sort_field == 'follow_up_date':
        field = getattr(models.TodoItem, sort_field)
        if sort_order == 'desc':
            todos_q = todos_q.order_by(field.desc().nullslast())
        else:
            todos_q = todos_q.order_by(field.asc().nullslast())
    else:
        todos_q = apply_sorting(todos_q, models.TodoItem, sort_field, sort_order)
    
    if use_pagination:
        pagination_result = paginate(todos_q)
        # Serialize using schema
        result = todos_schema.dump(pagination_result.items)
        response_data = pagination_result.to_dict()
        response_data['data'] = result
        return jsonify(response_data)
    else:
        todos = todos_q.all()
        return jsonify(todos_schema.dump(todos))


@api_bp.route('/todos/<int:id>', methods=['GET'])
@response(todo_schema)
@other_responses({404: 'Todo item not found'})
def get_todo(id):
    """Get a todo item by ID"""
    todo = models.TodoItem.query.get_or_404(id)
    return todo


@api_bp.route('/todos', methods=['POST'])
@body(todo_schema)
@response(todo_schema, 201)
def create_todo(todo):
    """Create a new todo item"""
    db.session.add(todo)
    db.session.commit()
    return todo


@api_bp.route('/todos/<int:id>', methods=['PUT'])
@response(todo_schema)
@other_responses({404: 'Todo item not found'})
def update_todo(id):
    """Update a todo item"""
    import logging
    from flask import request
    from datetime import datetime, date
    logger = logging.getLogger(__name__)
    
    try:
        data = request.get_json()
        logger.info(f"Updating todo {id} with data: {data}")
        
        existing = models.TodoItem.query.get_or_404(id)
        
        # Update only the fields that are provided
        updatable_fields = ['note', 'description', 'follow_up_date', 'completed', 
                           'completed_at', 'priority', 'category', 'client_customer_code',
                           'completed_by']
        
        for field in updatable_fields:
            if field in data:
                value = data[field]
                
                # Convert ISO date strings to Python date objects for date fields
                if field in ['follow_up_date', 'completed_at'] and value:
                    if isinstance(value, str):
                        # Parse ISO format date strings (YYYY-MM-DD or ISO 8601 with time)
                        try:
                            if 'T' in value:
                                # ISO 8601 format with time (e.g., '2026-01-16T10:38:56.234Z')
                                parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
                                value = parsed.date()
                            else:
                                # Simple date format (e.g., '2026-01-23')
                                value = datetime.strptime(value, '%Y-%m-%d').date()
                        except ValueError as ve:
                            logger.warning(f"Could not parse date {value} for field {field}: {ve}")
                            value = None
                
                logger.debug(f"Setting {field} = {value}")
                setattr(existing, field, value)
        
        db.session.commit()
        logger.info(f"Successfully updated todo {id}")
        return existing
    except Exception as e:
        logger.error(f"Error updating todo {id}: {str(e)}", exc_info=True)
        db.session.rollback()
        raise


@api_bp.route('/todos/<int:id>', methods=['DELETE'])
@other_responses({404: 'Todo item not found'})
def delete_todo(id):
    """Delete a todo item"""
    todo = models.TodoItem.query.get_or_404(id)
    db.session.delete(todo)
    db.session.commit()
    return '', 204
