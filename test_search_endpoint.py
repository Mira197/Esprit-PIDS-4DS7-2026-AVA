#!/usr/bin/env python
"""Quick test script to verify /api/search endpoint works."""
import requests
import json
import sys
import time

def test_search():
    """Test the search endpoint with a sample query."""
    url = "http://127.0.0.1:8000/api/search"
    payload = {
        "query": "pregnancy",
        "role": "Pharmacist",
        "budget": 50,
        "target": "All",
        "form": "All",
        "language": "en",
        "mode": "normal"
    }
    
    print(f"Testing {url}")
    print(f"Payload: {json.dumps(payload, indent=2)}")
    print()
    
    try:
        resp = requests.post(url, json=payload, timeout=10)
        print(f"Status: {resp.status_code}")
        print(f"Response: {json.dumps(resp.json(), indent=2)}")
        
        if resp.status_code == 200:
            data = resp.json()
            if data.get("success"):
                matches = data.get("matches", [])
                print(f"\n✅ SUCCESS: Found {len(matches)} matches")
                if matches and len(matches) > 0:
                    print(f"First match: {matches[0].get('name', 'N/A')}")
                return True
            else:
                print(f"\n❌ FAILED: {data.get('message', data.get('error', 'Unknown error'))}")
                return False
        else:
            print(f"\n❌ HTTP {resp.status_code}: {resp.text}")
            return False
            
    except requests.exceptions.ConnectionError:
        print("❌ Connection refused - backend not running")
        print("Start the backend with:")
        print("  cd ai_backend")
        print("  python -m uvicorn app:app --host 0.0.0.0 --port 8000 --reload")
        return False
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

if __name__ == "__main__":
    success = test_search()
    sys.exit(0 if success else 1)
