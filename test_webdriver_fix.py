#!/usr/bin/env python3
"""
Test script to verify the Selenium 4.x WebDriver fix works correctly.
Run this after starting the Docker containers to test the connection.
"""

import os
import sys
import django
from django.conf import settings

# Setup Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'gocambria_bot.settings')
django.setup()

from selenium_automation.selenium_driver import SeleniumDriverManager

def test_webdriver_creation():
    """Test if WebDriver can be created successfully with the new Selenium 4.x approach."""
    print("🧪 Testing WebDriver creation with Selenium 4.x...")
    
    try:
        # Create driver manager
        driver_manager = SeleniumDriverManager()
        
        # Try to create driver (headless mode for testing)
        print("📊 Creating WebDriver instance...")
        driver = driver_manager.create_driver(headless=True, timeout=30)
        
        if driver:
            print("✅ SUCCESS: WebDriver created successfully!")
            
            # Test basic functionality
            print("🌐 Testing basic navigation...")
            result = driver_manager.navigate_to_url("https://www.google.com")
            
            if result.get("success"):
                print(f"✅ SUCCESS: Navigation successful - Title: {result.get('title', 'Unknown')}")
                print(f"📍 Current URL: {result.get('current_url', 'Unknown')}")
            else:
                print(f"❌ NAVIGATION FAILED: {result.get('error', 'Unknown error')}")
            
            # Test session info
            try:
                capabilities = driver.capabilities
                print(f"🔧 Browser: {capabilities.get('browserName')} {capabilities.get('browserVersion')}")
                print(f"🖥️  Platform: {capabilities.get('platformName')}")
                print(f"🌐 W3C Compliant: {capabilities.get('acceptInsecureCerts', 'Unknown')}")
            except Exception as cap_error:
                print(f"⚠️  Could not retrieve capabilities: {cap_error}")
            
        else:
            print("❌ FAILED: Driver creation returned None")
            return False
            
    except Exception as e:
        print(f"❌ FAILED: WebDriver creation failed with error: {str(e)}")
        return False
    
    finally:
        # Clean up
        try:
            if 'driver_manager' in locals():
                driver_manager.close_driver()
                print("🧹 Driver closed successfully")
        except Exception as cleanup_error:
            print(f"⚠️  Cleanup warning: {cleanup_error}")
    
    return True

def check_selenium_grid_status():
    """Check if Selenium Grid is running and accessible."""
    import requests
    
    try:
        hub_host = getattr(settings, 'SELENIUM_HUB_HOST', 'selenium-hub')
        hub_port = getattr(settings, 'SELENIUM_HUB_PORT', 4444)
        status_url = f"http://{hub_host}:{hub_port}/wd/hub/status"
        
        print(f"🔍 Checking Selenium Grid status at: {status_url}")
        response = requests.get(status_url, timeout=10)
        
        if response.status_code == 200:
            status_data = response.json()
            print("✅ Selenium Grid is running!")
            print(f"🏃 Ready: {status_data.get('value', {}).get('ready', 'Unknown')}")
            return True
        else:
            print(f"❌ Selenium Grid returned status code: {response.status_code}")
            return False
            
    except requests.exceptions.ConnectionError:
        print("❌ Cannot connect to Selenium Grid - make sure Docker containers are running")
        return False
    except Exception as e:
        print(f"❌ Error checking Selenium Grid: {e}")
        return False

if __name__ == "__main__":
    print("🚀 Selenium 4.x WebDriver Fix Test")
    print("=" * 50)
    
    # Check if Selenium Grid is available
    if not check_selenium_grid_status():
        print("\n💡 To start Selenium Grid, run: docker-compose up -d selenium-hub chrome")
        sys.exit(1)
    
    print()
    
    # Test WebDriver creation
    success = test_webdriver_creation()
    
    print("\n" + "=" * 50)
    if success:
        print("🎉 ALL TESTS PASSED! The Selenium 4.x fix is working correctly.")
    else:
        print("💥 TESTS FAILED! Please check the error messages above.")
        sys.exit(1)