import urllib.request
import urllib.error
import json

# Test forgot password endpoint
print("=" * 80)
print("Testing Forgot Password API")
print("=" * 80)

# Step 1: Request password reset
url = "http://192.168.0.19:5000/auth/forgot-password"
data = json.dumps({
    "email": "kmartel@all-risks.com"
}).encode('utf-8')

print(f"\n1. Requesting password reset for kmartel@all-risks.com...")
try:
    req = urllib.request.Request(url, data=data, headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(req) as response:
        body = json.loads(response.read().decode('utf-8'))
        print(f"✅ Status: {response.status}")
        print(f"Response: {json.dumps(body, indent=2)}")
        
        reset_token = body.get('reset_token')
        if reset_token:
            print(f"\n🔑 Reset token received!")
            
            # Step 2: Reset password with token
            print(f"\n2. Resetting password with token...")
            reset_url = "http://192.168.0.19:5000/auth/reset-password"
            reset_data = json.dumps({
                "reset_token": reset_token,
                "new_password": "adminadmin"
            }).encode('utf-8')
            
            req2 = urllib.request.Request(reset_url, data=reset_data, headers={'Content-Type': 'application/json'})
            with urllib.request.urlopen(req2) as response2:
                body2 = json.loads(response2.read().decode('utf-8'))
                print(f"✅ Status: {response2.status}")
                print(f"Response: {json.dumps(body2, indent=2)}")
                
                # Step 3: Test login with new password
                print(f"\n3. Testing login with new password...")
                login_url = "http://192.168.0.19:5000/auth/login"
                login_data = json.dumps({
                    "email": "kmartel@all-risks.com",
                    "password": "adminadmin"
                }).encode('utf-8')
                
                req3 = urllib.request.Request(login_url, data=login_data, headers={'Content-Type': 'application/json'})
                with urllib.request.urlopen(req3) as response3:
                    body3 = json.loads(response3.read().decode('utf-8'))
                    print(f"✅ Status: {response3.status}")
                    print(f"✅ Login successful!")
                    print(f"Access token: {body3.get('access_token', '')[:50]}...")
                    
except urllib.error.HTTPError as e:
    print(f"❌ HTTP Error {e.code}: {e.read().decode('utf-8')}")
except Exception as e:
    print(f"❌ Error: {e}")
