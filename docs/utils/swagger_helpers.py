"""
Swagger documentation helpers for CommApp API endpoints.
Provides reusable schemas and decorators for consistent API documentation.
"""

# Common response schemas
common_responses = {
    '400': {'description': 'Bad request - invalid or missing parameters'},
    '401': {'description': 'Unauthorized - invalid or missing authentication'},
    '403': {'description': 'Forbidden - insufficient permissions'},
    '404': {'description': 'Not found - resource does not exist'},
    '429': {'description': 'Rate limit exceeded'},
    '500': {'description': 'Internal server error'}
}

pagination_params = [
    {
        'name': 'page',
        'in': 'query',
        'type': 'integer',
        'default': 1,
        'description': 'Page number'
    },
    {
        'name': 'limit',
        'in': 'query',
        'type': 'integer',
        'default': 50,
        'description': 'Items per page (max 500)'
    }
]

pagination_response = {
    'type': 'object',
    'properties': {
        'total': {'type': 'integer', 'description': 'Total number of items'},
        'page': {'type': 'integer', 'description': 'Current page number'},
        'limit': {'type': 'integer', 'description': 'Items per page'},
        'pages': {'type': 'integer', 'description': 'Total number of pages'}
    }
}

# Client schema
client_schema = {
    'type': 'object',
    'properties': {
        'id': {'type': 'integer'},
        'customer_code': {'type': 'string', 'example': '123456'},
        'customer_type': {'type': 'string', 'enum': ['personal', 'commercial']},
        'first_name': {'type': 'string'},
        'last_name': {'type': 'string'},
        'company_name': {'type': 'string'},
        'email': {'type': 'string', 'format': 'email'},
        'phone': {'type': 'string'},
        'address': {'type': 'string'},
        'city': {'type': 'string'},
        'province': {'type': 'string'},
        'postal_code': {'type': 'string'},
        'active': {'type': 'boolean'}
    }
}

# Term/Policy schema
term_schema = {
    'type': 'object',
    'properties': {
        'id': {'type': 'integer'},
        'policy_number': {'type': 'string'},
        'client_id': {'type': 'integer'},
        'client_customer_code': {'type': 'string'},
        'line_of_business': {'type': 'string', 'example': 'Auto'},
        'line_of_business_id': {'type': 'integer'},
        'insurance_company': {'type': 'string'},
        'start_date': {'type': 'string', 'format': 'date'},
        'expiry_date': {'type': 'string', 'format': 'date'},
        'premium': {'type': 'number', 'format': 'decimal'},
        'commission_rate': {'type': 'number', 'format': 'decimal'},
        'actual_commission': {'type': 'number', 'format': 'decimal'},
        'is_active': {'type': 'boolean'},
        'is_renewal': {'type': 'boolean'}
    }
}

def auth_required_note():
    """Returns security requirement for authenticated endpoints"""
    return {'security': [{'Bearer': []}]}
