import requests
import json

# Test login locally
url = "http://127.0.0.1:5000/auth/login"
data = {
    "email": "kmartel@all-risks.com",
    "password": "adminadmin"
}

print(f"Testing login at: {url}")
print(f"Data: {json.dumps(data, indent=2)}")
print("=" * 80)

try:
    response = requests.post(url, json=data, headers={"Content-Type": "application/json"})
    
    print(f"Status Code: {response.status_code}")
    print(f"Headers: {dict(response.headers)}")
    print(f"Response: {response.text}")
    
    if response.status_code == 200:
        print("\n✅ Login successful!")
        token = response.json().get('access_token')
        print(f"Token: {token[:50]}..." if token else "No token")
    else:
        print(f"\n❌ Login failed: {response.status_code}")
        
except Exception as e:
    print(f"❌ Error: {e}")
