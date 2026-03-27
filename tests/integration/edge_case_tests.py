import urllib.request
import json
import sys

BASE_URL = "http://127.0.0.1:8000"
TOKEN = "dev-key-123"

def test_unauthorized():
    print("[*] Testing 401 Unauthorized...")
    req = urllib.request.Request(f"{BASE_URL}/agents/")
    req.add_header("Authorization", "Bearer invalid-token")
    try:
        urllib.request.urlopen(req)
        print("[!] FAILED: Access allowed with bad token")
    except urllib.error.HTTPError as e:
        print(f"[+] PASSED: Received {e.code}")

def test_not_found():
    print("[*] Testing 404 Not Found...")
    req = urllib.request.Request(f"{BASE_URL}/sessions/non-existent-id999")
    req.add_header("Authorization", f"Bearer {TOKEN}")
    req.get_method = lambda: "DELETE"
    try:
        urllib.request.urlopen(req)
        print("[!] FAILED: Delete allowed for non-existent session")
    except urllib.error.HTTPError as e:
        print(f"[+] PASSED: Received {e.code}")

def test_malformed_json():
    print("[*] Testing 422 Unprocessable Entity (Malformed JSON)...")
    req = urllib.request.Request(f"{BASE_URL}/sessions/")
    req.add_header("Authorization", f"Bearer {TOKEN}")
    req.add_header("Content-Type", "application/json")
    # Missing agent_id
    data = json.dumps({"incorrect_field": "value"}).encode()
    try:
        urllib.request.urlopen(req, data=data)
        print("[!] FAILED: Session created with missing agent_id")
    except urllib.error.HTTPError as e:
        print(f"[+] PASSED: Received {e.code}")

if __name__ == "__main__":
    test_unauthorized()
    test_not_found()
    test_malformed_json()
