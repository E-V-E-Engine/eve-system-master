"""
Test script to send tasks directly to Gemini Worker
Run this after starting the Gemini worker
"""

import requests
import json

def test_gemini_worker():
    """Send a test task to the Gemini worker"""
    
    print("="*60)
    print("🧪 TESTING GEMINI WORKER")
    print("="*60)
    
    # Gemini worker runs on port 5004
    worker_url = "http://localhost:5004"
    
    # Test 1: Health check
    print("\n1️⃣ Testing health endpoint...")
    try:
        response = requests.get(f"{worker_url}/health", timeout=5)
        if response.status_code == 200:
            data = response.json()
            print(f"✅ Worker is healthy!")
            print(f"   Worker ID: {data.get('worker_id')}")
            print(f"   Agent ID: {data.get('agent_id')}")
            print(f"   Specialization: {data.get('specialization')}")
            print(f"   Hardware: CPU={data['hardware']['cpu']}%, RAM={data['hardware']['memory']}%")
        else:
            print(f"❌ Health check failed: HTTP {response.status_code}")
            return
    except Exception as e:
        print(f"❌ Cannot connect to Gemini worker: {e}")
        print(f"\n💡 Make sure the Gemini worker is running:")
        print(f"   cd c:\\Major Project\\eve-system\\backend\\workers")
        print(f"   python gemini_worker.py")
        return
    
    # Test 2: Send a task
    print("\n2️⃣ Sending test task...")
    test_prompt = "Hello! Can you explain what you are and what you can do?"
    
    try:
        response = requests.post(
            f"{worker_url}/execute",
            json={"prompt": test_prompt},
            timeout=30
        )
        
        if response.status_code == 200:
            result = response.json()
            print(f"✅ Task completed successfully!")
            print(f"   Execution time: {result.get('execution_time', 0):.2f}s")
            print(f"\n📨 Response:")
            print("="*60)
            print(result.get('result', 'No response'))
            print("="*60)
        else:
            print(f"❌ Task failed: HTTP {response.status_code}")
            print(f"   Response: {response.text}")
    except Exception as e:
        print(f"❌ Task execution error: {e}")
    
    # Test 3: Check if registered with master
    print("\n3️⃣ Checking master registration...")
    try:
        master_url = "http://localhost:8001"
        
        # Try to get list of agents (need to call the check_agents function)
        import sys
        import os
        sys.path.insert(0, os.path.dirname(__file__))
        from core.database import get_available_agents
        
        agents = get_available_agents()
        gemini_agents = [a for a in agents if 'gemini' in a['capability'].lower()]
        
        if gemini_agents:
            print(f"✅ Gemini worker registered with master!")
            for agent in gemini_agents:
                print(f"   Name: {agent['agent_name']}")
                print(f"   Status: {agent['status']}")
                print(f"   Last heartbeat: {agent['last_heartbeat']}")
        else:
            print(f"⚠️  Gemini worker not found in master's agent registry")
            print(f"   Total agents registered: {len(agents)}")
            if agents:
                print(f"   Registered agents:")
                for a in agents:
                    print(f"      - {a['agent_name']} ({a['capability']})")
    except Exception as e:
        print(f"⚠️  Could not check master registration: {e}")
    
    print("\n" + "="*60)
    print("✅ Testing complete!")
    print("="*60)


if __name__ == "__main__":
    test_gemini_worker()
