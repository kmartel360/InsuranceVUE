import urllib.request
import json

# Test budget endpoint
url = "http://192.168.0.19:5000/api/budgets"

print(f"Testing: {url}")
print("=" * 80)

try:
    # Add Authorization header like the frontend would
    req = urllib.request.Request(url, headers={
        'Content-Type': 'application/json'
    })
    with urllib.request.urlopen(req) as response:
        status = response.status
        body = response.read().decode('utf-8')
        
        print(f"✅ Status: {status}")
        print(f"Response length: {len(body)} bytes")
        
        # Parse JSON
        data = json.loads(body)
        print(f"Response type: {type(data)}")
        print(f"Response: {json.dumps(data, indent=2)[:500]}")
            
except urllib.error.HTTPError as e:
    print(f"❌ HTTP Error {e.code}")
    body = e.read().decode('utf-8')
    print(f"Response: {body[:500]}")
except Exception as e:
    print(f"❌ Error: {e}")
