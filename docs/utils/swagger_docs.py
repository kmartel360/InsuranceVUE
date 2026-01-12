"""
Add Swagger documentation to all major endpoints in CommApp.
This script adds @swag_from decorators to undocumented endpoints.
"""

# Auth endpoints documentation
auth_docs = {
    'refresh': {
        'tags': ['Authentication'],
        'summary': 'Refresh access token',
        'description': 'Exchange refresh token for new access token',
        'responses': {
            200: {'description': 'New access token generated'},
            400: {'description': 'Missing refresh token'},
            401: {'description': 'Invalid or expired refresh token'}
        }
    },
    'logout': {
        'tags': ['Authentication'],
        'summary': 'User logout',
        'description': 'Revoke refresh token and end session',
        'security': [{'Bearer': []}],
        'responses': {
            200: {'description': 'Logout successful'},
            401: {'description': 'Not authenticated'}
        }
    },
    'register': {
        'tags': ['Authentication'],
        'summary': 'Register new user',
        'description': 'Create new user account with personal information',
        'parameters': [{
            'name': 'body',
            'in': 'body',
            'required': True,
            'schema': {
                'type': 'object',
                'required': ['email', 'password'],
                'properties': {
                    'email': {'type': 'string', 'format': 'email'},
                    'password': {'type': 'string', 'minLength': 8},
                    'first_name': {'type': 'string'},
                    'last_name': {'type': 'string'}
                }
            }
        }],
        'responses': {
            201: {'description': 'User created successfully'},
            400: {'description': 'Invalid data or email already exists'}
        }
    },
    'change_password': {
        'tags': ['Authentication'],
        'summary': 'Change password',
        'description': 'Update user password (requires authentication)',
        'security': [{'Bearer': []}],
        'parameters': [{
            'name': 'body',
            'in': 'body',
            'required': True,
            'schema': {
                'type': 'object',
                'required': ['old_password', 'new_password'],
                'properties': {
                    'old_password': {'type': 'string'},
                    'new_password': {'type': 'string', 'minLength': 8}
                }
            }
        }],
        'responses': {
            200: {'description': 'Password updated successfully'},
            400: {'description': 'Invalid passwords'},
            401: {'description': 'Not authenticated'}
        }
    }
}

# Client endpoints documentation
client_docs = {
    'list_clients': {
        'tags': ['Clients'],
        'summary': 'List all clients',
        'description': 'Get paginated list of clients with filtering and sorting',
        'security': [{'Bearer': []}],
        'parameters': [
            {'name': 'page', 'in': 'query', 'type': 'integer', 'default': 1},
            {'name': 'limit', 'in': 'query', 'type': 'integer', 'default': 50},
            {'name': 'customer_type', 'in': 'query', 'type': 'string', 'enum': ['personal', 'commercial']},
            {'name': 'active', 'in': 'query', 'type': 'boolean'},
            {'name': 'search', 'in': 'query', 'type': 'string', 'description': 'Search in name/email/phone'},
            {'name': 'sort', 'in': 'query', 'type': 'string', 'description': 'Sort field'},
            {'name': 'order', 'in': 'query', 'type': 'string', 'enum': ['asc', 'desc']}
        ],
        'responses': {
            200: {
                'description': 'List of clients with pagination',
                'schema': {
                    'type': 'object',
                    'properties': {
                        'data': {'type': 'array', 'items': {'type': 'object'}},
                        'pagination': {
                            'type': 'object',
                            'properties': {
                                'total': {'type': 'integer'},
                                'page': {'type': 'integer'},
                                'limit': {'type': 'integer'},
                                'pages': {'type': 'integer'}
                            }
                        }
                    }
                }
            }
        }
    },
    'create_client': {
        'tags': ['Clients'],
        'summary': 'Create new client',
        'description': 'Add a new client to the system',
        'security': [{'Bearer': []}],
        'parameters': [{
            'name': 'body',
            'in': 'body',
            'required': True,
            'schema': {
                'type': 'object',
                'required': ['customer_code', 'customer_type'],
                'properties': {
                    'customer_code': {'type': 'string', 'pattern': '^[0-9]{6}$'},
                    'customer_type': {'type': 'string', 'enum': ['personal', 'commercial']},
                    'first_name': {'type': 'string'},
                    'last_name': {'type': 'string'},
                    'company_name': {'type': 'string'},
                    'email': {'type': 'string', 'format': 'email'},
                    'phone': {'type': 'string'},
                    'address': {'type': 'string'},
                    'city': {'type': 'string'},
                    'province': {'type': 'string'},
                    'postal_code': {'type': 'string'}
                }
            }
        }],
        'responses': {
            201: {'description': 'Client created successfully'},
            400: {'description': 'Invalid data or customer_code already exists'}
        }
    },
    'get_client': {
        'tags': ['Clients'],
        'summary': 'Get client by customer code',
        'description': 'Retrieve detailed client information',
        'security': [{'Bearer': []}],
        'parameters': [{
            'name': 'customer_code',
            'in': 'path',
            'required': True,
            'type': 'string',
            'description': '6-digit customer code'
        }],
        'responses': {
            200: {'description': 'Client details'},
            404: {'description': 'Client not found'}
        }
    },
    'client_summary': {
        'tags': ['Clients'],
        'summary': 'Get client summary with terms',
        'description': 'Retrieve client info with all associated insurance terms',
        'security': [{'Bearer': []}],
        'parameters': [{
            'name': 'customer_code',
            'in': 'path',
            'required': True,
            'type': 'string'
        }],
        'responses': {
            200: {'description': 'Client summary with terms list'},
            404: {'description': 'Client not found'}
        }
    }
}

# Term/Policy endpoints documentation
term_docs = {
    'list_terms': {
        'tags': ['Terms'],
        'summary': 'List all insurance terms',
        'description': 'Get paginated list of insurance policies/terms',
        'security': [{'Bearer': []}],
        'parameters': [
            {'name': 'page', 'in': 'query', 'type': 'integer', 'default': 1},
            {'name': 'limit', 'in': 'query', 'type': 'integer', 'default': 50},
            {'name': 'is_active', 'in': 'query', 'type': 'boolean'},
            {'name': 'is_renewal', 'in': 'query', 'type': 'boolean'},
            {'name': 'line_of_business', 'in': 'query', 'type': 'string'}
        ],
        'responses': {
            200: {'description': 'List of terms with pagination'}
        }
    },
    'client_terms': {
        'tags': ['Terms'],
        'summary': 'Get terms for specific client',
        'description': 'Retrieve all insurance terms for a client',
        'security': [{'Bearer': []}],
        'parameters': [{
            'name': 'customer_code',
            'in': 'path',
            'required': True,
            'type': 'string'
        }],
        'responses': {
            200: {'description': 'List of client terms'},
            404: {'description': 'Client not found'}
        }
    },
    'create_term': {
        'tags': ['Terms'],
        'summary': 'Create new insurance term',
        'description': 'Add new insurance policy for a client',
        'security': [{'Bearer': []}],
        'parameters': [
            {
                'name': 'customer_code',
                'in': 'path',
                'required': True,
                'type': 'string'
            },
            {
                'name': 'body',
                'in': 'body',
                'required': True,
                'schema': {
                    'type': 'object',
                    'required': ['policy_number', 'line_of_business_id'],
                    'properties': {
                        'policy_number': {'type': 'string'},
                        'line_of_business_id': {'type': 'integer'},
                        'insurance_company': {'type': 'string'},
                        'start_date': {'type': 'string', 'format': 'date'},
                        'expiry_date': {'type': 'string', 'format': 'date'},
                        'premium': {'type': 'number'},
                        'commission_rate': {'type': 'number'}
                    }
                }
            }
        ],
        'responses': {
            201: {'description': 'Term created successfully'},
            400: {'description': 'Invalid data'}
        }
    }
}

# Report endpoints documentation
report_docs = {
    'earnings': {
        'tags': ['Reports'],
        'summary': 'Get earnings report',
        'description': 'Financial earnings summary for specified year',
        'security': [{'Bearer': []}],
        'parameters': [{
            'name': 'year',
            'in': 'path',
            'type': 'integer',
            'description': 'Year for report (optional, defaults to current year)'
        }],
        'responses': {
            200: {'description': 'Earnings summary with total commission and premiums'}
        }
    },
    'renewals': {
        'tags': ['Reports'],
        'summary': 'Get upcoming renewals',
        'description': 'List of insurance policies expiring soon',
        'security': [{'Bearer': []}],
        'parameters': [
            {'name': 'days', 'in': 'query', 'type': 'integer', 'default': 60, 'description': 'Look ahead days'},
            {'name': 'active_only', 'in': 'query', 'type': 'boolean', 'default': True}
        ],
        'responses': {
            200: {'description': 'List of expiring terms'}
        }
    },
    'month_details': {
        'tags': ['Reports'],
        'summary': 'Get monthly details',
        'description': 'Detailed breakdown of transactions for a specific month',
        'security': [{'Bearer': []}],
        'parameters': [
            {'name': 'year', 'in': 'query', 'type': 'integer', 'required': True},
            {'name': 'month', 'in': 'query', 'type': 'integer', 'required': True, 'minimum': 1, 'maximum': 12}
        ],
        'responses': {
            200: {'description': 'Monthly transaction details'}
        }
    }
}

# Export endpoints documentation
export_docs = {
    'auto_certificate': {
        'tags': ['Exports'],
        'summary': 'Export auto certificate',
        'description': 'Generate certificate document for auto insurance',
        'security': [{'Bearer': []}],
        'parameters': [{
            'name': 'term_id',
            'in': 'path',
            'required': True,
            'type': 'integer',
            'description': 'Insurance term ID'
        }],
        'responses': {
            200: {'description': 'Word document generated', 'content': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'},
            404: {'description': 'Term not found'}
        }
    },
    'home_certificate': {
        'tags': ['Exports'],
        'summary': 'Export home certificate',
        'description': 'Generate certificate document for home insurance',
        'security': [{'Bearer': []}],
        'parameters': [{
            'name': 'term_id',
            'in': 'path',
            'required': True,
            'type': 'integer'
        }],
        'responses': {
            200: {'description': 'Word document generated'},
            404: {'description': 'Term not found'}
        }
    },
    'commercial_certificate': {
        'tags': ['Exports'],
        'summary': 'Export commercial certificate',
        'description': 'Generate certificate document for commercial insurance',
        'security': [{'Bearer': []}],
        'parameters': [{
            'name': 'term_id',
            'in': 'path',
            'required': True,
            'type': 'integer'
        }],
        'responses': {
            200: {'description': 'Word document generated'},
            404: {'description': 'Term not found'}
        }
    }
}

# Budget/Expense endpoints documentation
budget_docs = {
    'list_expenses': {
        'tags': ['Budget'],
        'summary': 'List expenses',
        'description': 'Get all expense records with optional filtering',
        'security': [{'Bearer': []}],
        'parameters': [
            {'name': 'year', 'in': 'query', 'type': 'integer'},
            {'name': 'category', 'in': 'query', 'type': 'string'},
            {'name': 'is_deductible', 'in': 'query', 'type': 'boolean'}
        ],
        'responses': {
            200: {'description': 'List of expenses'}
        }
    },
    'create_expense': {
        'tags': ['Budget'],
        'summary': 'Create expense',
        'description': 'Add new expense record',
        'security': [{'Bearer': []}],
        'parameters': [{
            'name': 'body',
            'in': 'body',
            'required': True,
            'schema': {
                'type': 'object',
                'required': ['category', 'amount', 'date'],
                'properties': {
                    'category': {'type': 'string'},
                    'amount': {'type': 'number'},
                    'date': {'type': 'string', 'format': 'date'},
                    'description': {'type': 'string'},
                    'is_deductible': {'type': 'boolean'},
                    'tax_category': {'type': 'string'}
                }
            }
        }],
        'responses': {
            201: {'description': 'Expense created'},
            400: {'description': 'Invalid data'}
        }
    }
}

# Settings endpoints documentation
settings_docs = {
    'lines_of_business': {
        'tags': ['Settings'],
        'summary': 'Get lines of business',
        'description': 'List all insurance lines of business with commission rates',
        'responses': {
            200: {
                'description': 'List of LOBs',
                'schema': {
                    'type': 'array',
                    'items': {
                        'type': 'object',
                        'properties': {
                            'id': {'type': 'integer'},
                            'name': {'type': 'string'},
                            'commission_rate': {'type': 'number'}
                        }
                    }
                }
            }
        }
    },
    'insurance_companies': {
        'tags': ['Settings'],
        'summary': 'Get insurance companies',
        'description': 'List all insurance provider companies',
        'responses': {
            200: {'description': 'List of insurance companies'}
        }
    }
}
