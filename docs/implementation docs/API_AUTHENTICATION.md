# API Authentication Guide

## Overview

The API uses JWT (JSON Web Token) Bearer authentication integrated with APIFairy decorators.

## Authentication Flow

### 1. Register a New User

```bash
POST /auth/register
Content-Type: application/json

{
  "email": "user@example.com",
  "username": "johndoe",
  "password": "securepassword123"
}
```

**Response:**

```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "user": {
    "id": 1,
    "email": "user@example.com",
    "username": "johndoe",
    "active": true,
    "is_admin": false,
    "roles": []
  },
  "message": "Registration successful"
}
```

### 2. Login

```bash
POST /auth/login
Content-Type: application/json

{
  "email": "user@example.com",
  "password": "securepassword123"
}
```

**Response:**

```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "user": {
    "id": 1,
    "email": "user@example.com",
    "username": "johndoe",
    "active": true,
    "is_admin": false,
    "roles": []
  }
}
```

### 3. Use Token in API Requests

Include the token in the `Authorization` header:

```bash
GET /api/clients
Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
```

## Implementation in API Routes

### Import Required Components

```python
from apifairy import authenticate, body, response, other_responses
from app.auth import token_auth
```

### Add @authenticate Decorator

```python
@api_bp.route('/clients', methods=['GET'])
@authenticate(token_auth)  # Requires valid Bearer token
@other_responses({401: 'Unauthorized', 500: 'Internal server error'})
def get_clients():
    """Get all clients - requires authentication"""
    # Access current user via g.current_user
    from flask import g
    current_user = g.current_user

    # Your route logic here
    clients = models.Client.query.all()
    return jsonify({'data': clients})
```

### Complete Example with All Decorators

```python
@api_bp.route('/clients/<customer_code>', methods=['PUT'])
@authenticate(token_auth)  # JWT authentication required
@body(client_schema)       # Request body validation
@response(client_schema)   # Response serialization
@other_responses({
    400: 'Invalid request data',
    401: 'Unauthorized',  # From @authenticate
    404: 'Client not found',
    409: 'Version conflict',
    500: 'Internal server error'
})
def update_client(customer_code, args):
    """Update a client - requires authentication"""
    from flask import g

    # Get authenticated user
    current_user = g.current_user
    print(f"Client updated by: {current_user.username}")

    # Route logic
    existing_client = models.Client.query.get_or_404(customer_code)
    # ... update logic ...
    return existing_client
```

## Token Details

- **Algorithm:** HS256
- **Expiration:** 24 hours
- **Secret:** Configured via `SECRET_KEY` environment variable
- **Storage:** Frontend should store in localStorage or sessionStorage
- **Renewal:** Implement token refresh logic when approaching expiration

## Error Responses

### 401 Unauthorized

```json
{
  "error": "Unauthorized",
  "message": "Invalid or expired authentication token"
}
```

### 401 Authentication Required

```json
{
  "error": "Authentication required",
  "message": "Please provide a valid Bearer token"
}
```

## Frontend Integration

### Store Token After Login

```javascript
// Login response
const response = await axios.post("/auth/login", {
  email: "user@example.com",
  password: "password123",
});

// Store token
localStorage.setItem("jwt_token", response.data.access_token);
localStorage.setItem("user", JSON.stringify(response.data.user));
```

### Add Token to API Requests

```javascript
// In your API client (e.g., src/services/api.js)
import axios from "axios";

const apiClient = axios.create({
  baseURL: "/api",
});

// Request interceptor to add token
apiClient.interceptors.request.use((config) => {
  const token = localStorage.getItem("jwt_token");
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// Response interceptor to handle 401
apiClient.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      // Token expired or invalid - redirect to login
      localStorage.removeItem("jwt_token");
      localStorage.removeItem("user");
      window.location.href = "/login";
    }
    return Promise.reject(error);
  },
);

export default apiClient;
```

### Using in Vue Components

```javascript
import apiClient from "@/services/api";

// All requests automatically include Bearer token
const response = await apiClient.get("/clients");
```

## Testing with cURL

```bash
# Get token
TOKEN=$(curl -X POST http://localhost:5000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"user@example.com","password":"password123"}' \
  | jq -r '.access_token')

# Use token in API request
curl http://localhost:5000/api/clients \
  -H "Authorization: Bearer $TOKEN"
```

## Testing with Swagger UI

1. Go to `/apidocs`
2. Click the **Authorize** button (lock icon)
3. Enter: `Bearer your-jwt-token-here`
4. Click **Authorize**
5. All subsequent requests will include the token

## Optional: Make Authentication Optional for Some Routes

If you want some routes to work with OR without authentication:

```python
@api_bp.route('/clients', methods=['GET'])
@authenticate(token_auth, optional=True)  # Token optional
@other_responses({500: 'Internal server error'})
def get_clients():
    """Get all clients - authentication optional"""
    from flask import g

    # Check if user is authenticated
    if hasattr(g, 'current_user') and g.current_user:
        # User is authenticated - may return more data
        include_sensitive = True
    else:
        # Anonymous access - return public data only
        include_sensitive = False

    # Your logic here
    pass
```

## Security Best Practices

1. **Always use HTTPS in production** to prevent token interception
2. **Set short token expiration** (24 hours recommended)
3. **Implement token refresh mechanism** for long sessions
4. **Store tokens securely** (httpOnly cookies preferred over localStorage)
5. **Validate tokens on every request** (handled automatically by @authenticate)
6. **Rotate SECRET_KEY regularly** in production
7. **Monitor for suspicious activity** (multiple failed auth attempts)

## Current Status

✅ JWT auth system configured  
✅ `token_auth` object created  
✅ APIFairy integration ready  
✅ Error handlers configured  
⏳ Add @authenticate to protected routes (in progress)

## Next Steps

1. **Add @authenticate to all routes that should be protected**
2. **Test authentication flow end-to-end**
3. **Update frontend to handle 401 responses**
4. **Implement token refresh logic**
5. **Add role-based access control** (use user.roles for authorization)
