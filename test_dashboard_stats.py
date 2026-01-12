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
    
    # Now test dashboard stats endpoint
    stats_url = 'http://192.168.0.19:5000/api/dashboard/stats?month=2026-01'
    headers = {
        'Authorization': f'Bearer {token}',
        'Content-Type': 'application/json',
        'X-Operator': 'test-user'
    }
    
    print("\nTesting dashboard stats endpoint...")
    try:
        stats_response = requests.get(stats_url, headers=headers)
        print(f"Stats Status: {stats_response.status_code}")
        print(f"Stats Response: {stats_response.text}")
        
        if stats_response.status_code == 200:
            data = stats_response.json()
            print(f"\nDashboard stats:")
            print(json.dumps(data, indent=2))
        else:
            print(f"Error response: {stats_response.text}")
    except Exception as e:
        print(f"Exception occurred: {e}")
else:
    print(f"Login failed: {login_response.text}")
