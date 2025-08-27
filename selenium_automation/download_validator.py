#!/usr/bin/env python3
"""
Download Validator - Test download functionality and dialog handling
"""

import os
import time
import logging
from selenium_driver import SeleniumDriverManager

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def test_download_setup():
    """Test basic download setup and configuration."""
    print("🔧 Testing download setup...")
    
    # Check download directory
    download_dir = "/app/downloads"
    if os.path.exists(download_dir):
        print(f"✅ Download directory exists: {download_dir}")
        print(f"📂 Directory permissions: {oct(os.stat(download_dir).st_mode)[-3:]}")
        
        # List existing files
        files = os.listdir(download_dir)
        print(f"📋 Existing files: {len(files)} files")
        for f in files[:5]:  # Show first 5 files
            print(f"   - {f}")
        if len(files) > 5:
            print(f"   ... and {len(files) - 5} more files")
    else:
        print(f"❌ Download directory does not exist: {download_dir}")
        return False
    
    # Check screenshots directory
    screenshots_dir = "/app/screenshots"
    if not os.path.exists(screenshots_dir):
        os.makedirs(screenshots_dir, exist_ok=True)
        print(f"📁 Created screenshots directory: {screenshots_dir}")
    
    return True

def test_system_tools():
    """Test availability of system automation tools."""
    print("🛠️ Testing system automation tools...")
    
    import subprocess
    
    tools = {
        'xdotool': ['xdotool', '--version'],
        'wmctrl': ['wmctrl', '-h'],
        'pyautogui': ['python3', '-c', 'import pyautogui; print(pyautogui.__version__)'],
    }
    
    results = {}
    
    for tool_name, cmd in tools.items():
        try:
            result = subprocess.run(
                cmd, 
                capture_output=True, 
                timeout=5,
                text=True
            )
            if result.returncode == 0:
                print(f"✅ {tool_name}: Available")
                results[tool_name] = True
            else:
                print(f"⚠️ {tool_name}: Command failed (exit code {result.returncode})")
                results[tool_name] = False
        except subprocess.TimeoutExpired:
            print(f"⏰ {tool_name}: Command timed out")
            results[tool_name] = False
        except FileNotFoundError:
            print(f"❌ {tool_name}: Not installed")
            results[tool_name] = False
        except Exception as e:
            print(f"❌ {tool_name}: Error - {e}")
            results[tool_name] = False
    
    return results

def test_chrome_configuration():
    """Test Chrome configuration for downloads."""
    print("🌐 Testing Chrome configuration...")
    
    try:
        with SeleniumDriverManager() as driver_manager:
            # Create driver with download settings
            driver = driver_manager.create_driver(headless=True)
            print("✅ Chrome driver created successfully")
            
            # Test navigation to a simple page
            result = driver_manager.navigate_to_url("https://httpbin.org/get")
            if result["success"]:
                print("✅ Basic navigation works")
                
                # Test JavaScript execution
                try:
                    js_result = driver.execute_script("return navigator.userAgent;")
                    print(f"✅ JavaScript execution works: {js_result[:50]}...")
                except Exception as e:
                    print(f"⚠️ JavaScript execution failed: {e}")
                
                # Test CDP commands
                try:
                    driver.execute_cdp_cmd('Browser.getVersion', {})
                    print("✅ Chrome DevTools Protocol is accessible")
                except Exception as e:
                    print(f"⚠️ CDP commands failed: {e}")
                    
            else:
                print(f"❌ Navigation failed: {result.get('error')}")
                return False
            
    except Exception as e:
        print(f"❌ Chrome configuration test failed: {e}")
        return False
    
    return True

def test_download_with_simple_file():
    """Test download functionality with a simple file."""
    print("📥 Testing download with simple file...")
    
    # Clean download directory first
    download_dir = "/app/downloads"
    initial_files = set(os.listdir(download_dir))
    
    try:
        with SeleniumDriverManager() as driver_manager:
            driver = driver_manager.create_driver(headless=True)
            
            # Navigate to a page with a downloadable file
            test_url = "https://httpbin.org/json"
            result = driver_manager.navigate_to_url(test_url)
            
            if result["success"]:
                print("✅ Navigated to test download page")
                
                # Use JavaScript to trigger download
                download_js = """
                var link = document.createElement('a');
                link.href = 'data:text/plain;charset=utf-8,Hello%20World%0AThis%20is%20a%20test%20download%20file.';
                link.download = 'test_download.txt';
                document.body.appendChild(link);
                link.click();
                document.body.removeChild(link);
                """
                
                driver.execute_script(download_js)
                print("🔄 Download triggered via JavaScript")
                
                # Wait for download
                timeout = 30
                start_time = time.time()
                
                while (time.time() - start_time) < timeout:
                    current_files = set(os.listdir(download_dir))
                    new_files = current_files - initial_files
                    
                    completed_files = [
                        f for f in new_files 
                        if not f.endswith('.crdownload') and not f.endswith('.tmp')
                    ]
                    
                    if completed_files:
                        print(f"✅ Download completed: {completed_files}")
                        
                        # Check file content
                        for filename in completed_files:
                            filepath = os.path.join(download_dir, filename)
                            try:
                                with open(filepath, 'r') as f:
                                    content = f.read()
                                print(f"📄 File content preview: {content[:100]}...")
                            except Exception as e:
                                print(f"⚠️ Could not read file {filename}: {e}")
                        
                        return True
                    
                    time.sleep(1)
                
                print("⏰ Download test timed out")
                return False
                
            else:
                print(f"❌ Failed to navigate to test page: {result.get('error')}")
                return False
                
    except Exception as e:
        print(f"❌ Download test failed: {e}")
        return False

def main():
    """Run all download validation tests."""
    print("🚀 Starting Download Validation Tests")
    print("=" * 50)
    
    tests = [
        ("Download Setup", test_download_setup),
        ("System Tools", test_system_tools),
        ("Chrome Configuration", test_chrome_configuration),
        ("Simple Download Test", test_download_with_simple_file),
    ]
    
    results = {}
    
    for test_name, test_func in tests:
        print(f"\n🔍 Running: {test_name}")
        print("-" * 30)
        
        try:
            result = test_func()
            results[test_name] = result
            status = "✅ PASS" if result else "❌ FAIL"
            print(f"\n{status}: {test_name}")
        except Exception as e:
            results[test_name] = False
            print(f"\n💥 ERROR in {test_name}: {e}")
    
    # Summary
    print("\n" + "=" * 50)
    print("📊 Test Results Summary:")
    
    for test_name, result in results.items():
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"  {status}: {test_name}")
    
    passed = sum(1 for r in results.values() if r)
    total = len(results)
    
    print(f"\n🏆 Overall: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 All tests passed! Download functionality should work correctly.")
    else:
        print("⚠️ Some tests failed. Check the output above for details.")
    
    return passed == total

if __name__ == "__main__":
    main()