import httpx
import time
import sys

BASE_URL = "http://127.0.0.1:8000"
TOKEN = "dev-key-123"
HEADERS = {"Authorization": f"Bearer {TOKEN}"}

def check_endpoint(endpoint):
    url = f"{BASE_URL}{endpoint}"
    try:
        r = httpx.get(url, headers=HEADERS, timeout=5.0)
        print(f"[+] {endpoint} -> {r.status_code}")
        if r.status_code != 200 and r.status_code != 201:
            print(f"    Error Body: {r.text}")
            return False
        return True
    except Exception as e:
        print(f"[!] {endpoint} Connection Failed: {e}")
        return False

def run_suite():
    print("[*] Starting Pentellia Stabilization Suite...")
    
    # 1. Health
    if not check_endpoint("/health"):
        print("[-] Critical Failure: Server Unreachable.")
        return
        
    # 2. Agents
    check_endpoint("/agents/")
    
    # 3. Session Creation Flow
    print("[*] Testing Session Creation...")
    try:
        r = httpx.post(f"{BASE_URL}/sessions/", json={"agent_id": "pentester", "mode": "agentic"}, headers=HEADERS)
        if r.status_code == 201:
            sid = r.json()["session_id"]
            print(f"[+] Session Created: {sid}")
            
            # 4. Prompt Injection
            check_endpoint(f"/sessions/{sid}/prompt") # Should be 405 or 200 depending on route
            
            # 5. Cleanup
            rd = httpx.delete(f"{BASE_URL}/sessions/{sid}", headers=HEADERS)
            print(f"[+] Session Deleted: {rd.status_code}")
        else:
            print(f"[-] Session Creation Failed: {r.status_code} {r.text}")
    except Exception as e:
        print(f"[!] Session Flow Crashed: {e}")

if __name__ == "__main__":
    run_suite()
