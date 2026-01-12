"""
Query optimization utilities for SQLAlchemy.

Provides helpers for:
- Eager loading relationships (avoiding N+1 queries)
- Query profiling and analysis
- Batch loading strategies
"""

from sqlalchemy.orm import joinedload, selectinload, subqueryload
from functools import wraps
import time


def with_eager_loading(query, model_class, relationships):
    """
    Add eager loading to query for specified relationships.
    
    Args:
        query: SQLAlchemy query
        model_class: Model class
        relationships: List of relationship names or tuples (name, strategy)
    
    Strategies:
        - 'joined': Use JOIN (best for one-to-one, small one-to-many)
        - 'selectin': Use separate SELECT IN (best for larger one-to-many)
        - 'subquery': Use subquery (alternative to selectin)
    
    Example:
        query = Client.query
        query = with_eager_loading(query, Client, [
            'terms',  # Default to selectin
            ('terms.events', 'joined')  # Nested relationship with strategy
        ])
    
    Returns:
        Query with eager loading applied
    """
    for rel in relationships:
        if isinstance(rel, tuple):
            rel_name, strategy = rel
        else:
            rel_name = rel
            strategy = 'selectin'  # Default strategy
        
        # Parse nested relationships (e.g., 'terms.events')
        rel_parts = rel_name.split('.')
        
        if strategy == 'joined':
            loader = joinedload
        elif strategy == 'selectin':
            loader = selectinload
        elif strategy == 'subquery':
            loader = subqueryload
        else:
            raise ValueError(f"Unknown loading strategy: {strategy}")
        
        # Build nested loader
        current_loader = loader(getattr(model_class, rel_parts[0]))
        for part in rel_parts[1:]:
            current_loader = current_loader.joinedload(part)
        
        query = query.options(current_loader)
    
    return query


def optimize_client_query(query, include_terms=False, include_events=False):
    """
    Optimize Client query with eager loading.
    
    Args:
        query: Client query
        include_terms: Load related terms
        include_events: Load term events (requires include_terms=True)
    
    Returns:
        Optimized query
    """
    from models import Client
    
    if include_terms:
        # Load terms with selectin (efficient for one-to-many)
        query = query.options(selectinload(Client.terms))
        
        if include_events:
            # Load events for each term
            query = query.options(
                selectinload(Client.terms).selectinload('events')
            )
    
    return query


def optimize_term_query(query, include_events=False, include_client=False):
    """
    Optimize Term query with eager loading.
    
    Args:
        query: Term query
        include_events: Load related events
        include_client: Load related client
    
    Returns:
        Optimized query
    """
    from models import Term
    
    if include_events:
        query = query.options(selectinload(Term.events))
    
    if include_client:
        # Use joined load for many-to-one relationship
        query = query.options(joinedload(Term.client_rel))
    
    # Always eager load LOB and insurance company (small lookups)
    query = query.options(
        joinedload(Term.lob),
        joinedload(Term.insurance_company_rel)
    )
    
    return query


def profile_query(name=None):
    """
    Decorator to profile query execution time.
    
    Usage:
        @profile_query('get_clients')
        def get_clients():
            return Client.query.all()
    """
    def decorator(f):
        @wraps(f)
        def wrapped(*args, **kwargs):
            query_name = name or f.__name__
            start_time = time.time()
            
            result = f(*args, **kwargs)
            
            elapsed = time.time() - start_time
            print(f"[QUERY PROFILE] {query_name}: {elapsed:.3f}s")
            
            return result
        
        return wrapped
    return decorator


def batch_load(query, batch_size=100):
    """
    Load query results in batches to reduce memory usage.
    
    Args:
        query: SQLAlchemy query
        batch_size: Number of records per batch
    
    Yields:
        Batches of records
    
    Example:
        query = Client.query.filter(Client.active == True)
        for batch in batch_load(query, batch_size=50):
            for client in batch:
                process_client(client)
    """
    offset = 0
    while True:
        batch = query.limit(batch_size).offset(offset).all()
        if not batch:
            break
        
        yield batch
        offset += batch_size


def get_query_count(query):
    """
    Get count of query results efficiently.
    
    Uses COUNT(*) instead of loading all records.
    """
    from sqlalchemy import func
    return query.session.query(func.count()).select_from(query.statement.alias()).scalar()


def optimize_aggregation_query(model_class, group_by_field, aggregate_fields):
    """
    Build optimized aggregation query.
    
    Args:
        model_class: Model to query
        group_by_field: Field to group by (string or column)
        aggregate_fields: Dict of {output_name: (column, func)}
    
    Example:
        # Total premium by line of business
        query = optimize_aggregation_query(
            Term,
            'line_of_business_id',
            {
                'total_premium': (Term.premium, func.sum),
                'count': (Term.id, func.count)
            }
        )
        results = query.all()
    
    Returns:
        Query ready for execution
    """
    from sqlalchemy import func
    
    if isinstance(group_by_field, str):
        group_column = getattr(model_class, group_by_field)
    else:
        group_column = group_by_field
    
    # Build select columns
    select_columns = [group_column]
    
    for output_name, (column, agg_func) in aggregate_fields.items():
        if isinstance(column, str):
            column = getattr(model_class, column)
        select_columns.append(agg_func(column).label(output_name))
    
    # Build query
    from models import db
    query = db.session.query(*select_columns).group_by(group_column)
    
    return query


# Common query patterns for CommApp

def get_active_clients_with_terms():
    """Get active clients with their terms (optimized)"""
    from models import Client
    
    query = Client.query.filter(Client.active == True)
    query = optimize_client_query(query, include_terms=True)
    
    return query.all()


def get_terms_expiring_soon(days=90):
    """Get terms expiring in next N days (optimized)"""
    from models import Term
    from datetime import date, timedelta
    
    today = date.today()
    future_date = today + timedelta(days=days)
    
    query = Term.query.filter(
        Term.is_active == True,
        Term.expiry_date >= today,
        Term.expiry_date <= future_date
    )
    
    query = optimize_term_query(query, include_client=True)
    
    return query.all()


def get_monthly_commission_totals(year, month):
    """Get commission totals for a month (optimized aggregation)"""
    from models import PolicyEvent
    from sqlalchemy import func, extract
    from datetime import date
    
    target_date = date(year, month, 1)
    
    query = PolicyEvent.query.filter(
        extract('year', PolicyEvent.statement_month) == year,
        extract('month', PolicyEvent.statement_month) == month
    )
    
    # Aggregate
    result = query.with_entities(
        func.sum(PolicyEvent.premium).label('total_premium'),
        func.sum(PolicyEvent.actual_commission).label('total_commission'),
        func.count(PolicyEvent.id).label('count')
    ).first()
    
    return {
        'total_premium': float(result.total_premium or 0),
        'total_commission': float(result.total_commission or 0),
        'count': result.count or 0
    }


def detect_n_plus_1_queries():
    """
    Enable SQLAlchemy query logging to detect N+1 patterns.
    
    Add this to app config during development:
        app.config['SQLALCHEMY_ECHO'] = True
    
    Or use this function to enable temporarily.
    """
    import logging
    logging.basicConfig()
    logging.getLogger('sqlalchemy.engine').setLevel(logging.INFO)
    
    print("SQLAlchemy query logging enabled. Watch for repeated queries!")
    print("Common N+1 pattern: One query for main records, then N queries for related data")
    print("Fix: Use joinedload(), selectinload(), or subqueryload()")
