import requests
import json

# First, login to get a token
login_url = 'http://192.168.0.19:5000/auth/login'
login_data = {
    'email': 'kmartel@all-risks.com',
    'password': 'adminadmin'
}

print("Logging in...")
login_response = requests.post(login_url, json=login_data)
print(f"Login Status: {login_response.status_code}")

if login_response.status_code == 200:
    token = login_response.json().get('access_token')
    print(f"Token received: {token[:50]}...")
    
    # Now test budget endpoint with authentication
    budget_url = 'http://192.168.0.19:5000/api/budgets'
    headers = {
        'Authorization': f'Bearer {token}',
        'Content-Type': 'application/json'
    }
    
    print("\nTesting budget endpoint with auth...")
    budget_response = requests.get(budget_url, headers=headers)
    print(f"Budget Status: {budget_response.status_code}")
    print(f"Budget Response Length: {len(budget_response.text)} bytes")
    
    if budget_response.status_code == 200:
        data = budget_response.json()
        print(f"\nResponse type: {type(data)}")
        if isinstance(data, dict):
            print(f"Response keys: {list(data.keys())}")
            if 'data' in data:
                print(f"Data type: {type(data['data'])}")
                if isinstance(data['data'], list):
                    print(f"Number of budget items: {len(data['data'])}")
                    if len(data['data']) > 0:
                        print(f"First item keys: {list(data['data'][0].keys())}")
        elif isinstance(data, list):
            print(f"Response is a list with {len(data)} items")
            if len(data) > 0:
                print(f"First item keys: {list(data[0].keys())}")
        
        print(f"\nFirst 500 chars of response:")
        print(json.dumps(data, indent=2)[:500])
    else:
        print(f"Error: {budget_response.text}")
else:
    print(f"Login failed: {login_response.text}")
