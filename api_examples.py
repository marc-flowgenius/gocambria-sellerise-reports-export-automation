#!/usr/bin/env python3
"""
API usage examples for the Gocambria Export Bot.
Run after starting the application with docker-compose up.
"""

import requests
import time
import json

# Configuration
BASE_URL = "http://localhost:8000/api"
USERNAME = "admin"
PASSWORD = "admin123"

def get_auth_token():
    """Get authentication token from Django."""
    # First, we need to create a token via Django admin or API
    # For this example, we'll use session authentication
    return None  # Will use session auth

def create_session():
    """Create authenticated session."""
    session = requests.Session()
    
    # Get CSRF token
    csrf_response = session.get(f"{BASE_URL}/")
    if 'csrftoken' in session.cookies:
        session.headers.update({'X-CSRFToken': session.cookies['csrftoken']})
    
    return session

def test_health_check():
    """Test the health check endpoint."""
    print("=== Testing Health Check ===")
    
    try:
        response = requests.get(f"{BASE_URL}/")
        print(f"Status: {response.status_code}")
        print(f"Response: {response.json()}")
        return response.status_code == 200
    except Exception as e:
        print(f"Health check failed: {e}")
        return False

def test_csv_export():
    """Test CSV export functionality."""
    print("\n=== Testing CSV Export ===")
    
    session = create_session()
    
    # CSV export request
    export_data = {
        "website_url": "https://sellerise.com/reports",
        "export_type": "sales_report",
        "login_credentials": {
            "email": "demo@example.com",
            "password": "demo123"
        },
        "filters": {
            "date_range": {
                "start": "2024-01-01",
                "end": "2024-01-31"
            }
        },
        "download_timeout": 300
    }
    
    try:
        response = session.post(
            f"{BASE_URL}/export/csv/",
            json=export_data,
            headers={"Content-Type": "application/json"}
        )
        
        print(f"Status: {response.status_code}")
        print(f"Response: {response.json()}")
        
        if response.status_code == 202:
            task_id = response.json().get('task_id')
            print(f"Task created with ID: {task_id}")
            
            # Monitor task status
            return monitor_task(session, task_id)
        
        return False
        
    except Exception as e:
        print(f"CSV export failed: {e}")
        return False

def test_selenium_action():
    """Test generic Selenium action."""
    print("\n=== Testing Selenium Action ===")
    
    session = create_session()
    
    # Take screenshot action
    action_data = {
        "action_type": "take_screenshot",
        "parameters": {
            "filename": "test_screenshot.png"
        },
        "timeout": 30
    }
    
    try:
        response = session.post(
            f"{BASE_URL}/selenium/action/",
            json=action_data,
            headers={"Content-Type": "application/json"}
        )
        
        print(f"Status: {response.status_code}")
        print(f"Response: {response.json()}")
        
        if response.status_code == 202:
            task_id = response.json().get('task_id')
            return monitor_task(session, task_id)
        
        return False
        
    except Exception as e:
        print(f"Selenium action failed: {e}")
        return False

def monitor_task(session, task_id, max_wait=120):
    """Monitor task progress."""
    print(f"\n=== Monitoring Task {task_id} ===")
    
    start_time = time.time()
    
    while time.time() - start_time < max_wait:
        try:
            response = session.get(f"{BASE_URL}/tasks/{task_id}/")
            
            if response.status_code == 200:
                task_data = response.json()
                status = task_data.get('status')
                
                print(f"Task status: {status}")
                
                if status == 'completed':
                    print("✓ Task completed successfully!")
                    print(f"Result: {json.dumps(task_data.get('result'), indent=2)}")
                    return True
                elif status == 'failed':
                    print("✗ Task failed!")
                    print(f"Error: {task_data.get('error_message')}")
                    return False
                elif status in ['pending', 'running']:
                    print("⏳ Task still running...")
                    time.sleep(5)
                else:
                    print(f"Unknown status: {status}")
                    return False
            else:
                print(f"Failed to get task status: {response.status_code}")
                return False
                
        except Exception as e:
            print(f"Error monitoring task: {e}")
            return False
    
    print("⏰ Task monitoring timeout")
    return False

def test_task_list():
    """Test task list endpoint."""
    print("\n=== Testing Task List ===")
    
    session = create_session()
    
    try:
        response = session.get(f"{BASE_URL}/tasks/")
        print(f"Status: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            print(f"Found {data.get('count', 0)} tasks")
            
            for task in data.get('results', [])[:3]:  # Show first 3 tasks
                print(f"- {task['task_id']}: {task['task_type']} ({task['status']})")
            
            return True
        
        return False
        
    except Exception as e:
        print(f"Task list failed: {e}")
        return False

def run_all_tests():
    """Run all API tests."""
    print("🚀 Starting API Tests for Gocambria Export Bot")
    print("=" * 50)
    
    tests = [
        ("Health Check", test_health_check),
        ("Task List", test_task_list),
        ("Selenium Action", test_selenium_action),
        # Note: CSV export test disabled as it requires real credentials
        # ("CSV Export", test_csv_export),
    ]
    
    results = []
    
    for test_name, test_func in tests:
        print(f"\nRunning {test_name}...")
        try:
            success = test_func()
            results.append((test_name, success))
            print(f"{'✓' if success else '✗'} {test_name}: {'PASSED' if success else 'FAILED'}")
        except Exception as e:
            results.append((test_name, False))
            print(f"✗ {test_name}: FAILED with error: {e}")
    
    print("\n" + "=" * 50)
    print("📊 Test Results Summary:")
    
    passed = sum(1 for _, success in results if success)
    total = len(results)
    
    for test_name, success in results:
        status = "PASSED" if success else "FAILED"
        icon = "✓" if success else "✗"
        print(f"{icon} {test_name}: {status}")
    
    print(f"\nTotal: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 All tests passed! Your API is working correctly.")
    else:
        print("⚠️  Some tests failed. Check the logs above for details.")
    
    print("\n📚 Next Steps:")
    print("1. Check Selenium Grid UI: http://localhost:4444/ui")
    print("2. Monitor Celery with Flower: http://localhost:5555")
    print("3. Access Django Admin: http://localhost:8000/admin")
    print("4. Use the API endpoints for your automation needs")

if __name__ == "__main__":
    run_all_tests()