import urllib.request
import json

# Test login against production
url = "http://192.168.0.19:5000/auth/login"
data = json.dumps({
    "email": "kmartel@all-risks.com",
    "password": "adminadmin"
}).encode('utf-8')

print(f"Testing login at: {url}")
print("=" * 80)

try:
    req = urllib.request.Request(url, data=data, headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(req) as response:
        status = response.status
        body = response.read().decode('utf-8')
        
        print(f"Status Code: {status}")
        print(f"Response: {body}")
        
        if status == 200:
            print("\n✅ Login successful!")
            result = json.loads(body)
            token = result.get('access_token')
            print(f"Token: {token[:50]}..." if token else "No token")
        else:
            print(f"\n❌ Login failed: {status}")
            
except urllib.error.HTTPError as e:
    print(f"❌ HTTP Error {e.code}: {e.read().decode('utf-8')}")
except Exception as e:
    print(f"❌ Error: {e}")
