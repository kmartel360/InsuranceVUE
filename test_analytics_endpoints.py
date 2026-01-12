import urllib.request
import json

# Test analytics endpoints
endpoints = [
    'http://192.168.0.19:5000/api/analytics/book-of-business',
    'http://192.168.0.19:5000/api/analytics/earnings'
]

for url in endpoints:
    print(f"\nTesting: {url}")
    print("=" * 80)
    
    try:
        req = urllib.request.Request(url, headers={'Content-Type': 'application/json'})
        with urllib.request.urlopen(req) as response:
            status = response.status
            body = response.read().decode('utf-8')
            
            print(f"✅ Status: {status}")
            print(f"Response length: {len(body)} bytes")
            
            # Try to parse JSON
            try:
                data = json.loads(body)
                print(f"JSON keys: {list(data.keys()) if isinstance(data, dict) else 'array'}")
                if isinstance(data, dict):
                    for key, value in list(data.items())[:5]:  # First 5 keys
                        print(f"  {key}: {value}")
            except:
                print(f"First 200 chars: {body[:200]}")
                
    except urllib.error.HTTPError as e:
        print(f"❌ HTTP Error {e.code}")
        print(f"Response: {e.read().decode('utf-8')[:500]}")
    except Exception as e:
        print(f"❌ Error: {e}")
