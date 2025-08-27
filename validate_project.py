#!/usr/bin/env python3
"""
Simple project validation script to check file structure and basic syntax.
"""

import os
import sys
import ast
import yaml
import json

def validate_python_syntax(file_path):
    """Validate Python file syntax."""
    try:
        with open(file_path, 'r') as f:
            content = f.read()
        ast.parse(content)
        return True, "Valid"
    except SyntaxError as e:
        return False, f"Syntax error: {e}"
    except Exception as e:
        return False, f"Error: {e}"

def validate_yaml_syntax(file_path):
    """Validate YAML file syntax."""
    try:
        with open(file_path, 'r') as f:
            yaml.safe_load(f)
        return True, "Valid"
    except yaml.YAMLError as e:
        return False, f"YAML error: {e}"
    except Exception as e:
        return False, f"Error: {e}"

def check_file_exists(file_path):
    """Check if file exists."""
    return os.path.exists(file_path)

def main():
    """Main validation function."""
    project_root = "/home/marc/projects/flowgenius/gocambria-export-bot"
    os.chdir(project_root)
    
    print("=== Project Structure Validation ===")
    
    # Required files
    required_files = [
        "manage.py",
        "requirements.txt",
        "Dockerfile",
        "docker-compose.yml",
        "gocambria_bot/__init__.py",
        "gocambria_bot/settings.py",
        "gocambria_bot/urls.py",
        "gocambria_bot/wsgi.py",
        "gocambria_bot/asgi.py",
        "gocambria_bot/celery.py",
        "selenium_automation/__init__.py",
        "selenium_automation/apps.py",
        "selenium_automation/models.py",
        "selenium_automation/views.py",
        "selenium_automation/urls.py",
        "selenium_automation/serializers.py",
        "selenium_automation/tasks.py",
        "selenium_automation/selenium_driver.py",
        "selenium_automation/admin.py",
    ]
    
    print("\n1. Checking file existence:")
    missing_files = []
    for file_path in required_files:
        if check_file_exists(file_path):
            print(f"✓ {file_path}")
        else:
            print(f"✗ {file_path} - MISSING")
            missing_files.append(file_path)
    
    if missing_files:
        print(f"\nMissing files: {len(missing_files)}")
        return False
    
    print("\n2. Validating Python syntax:")
    python_files = [f for f in required_files if f.endswith('.py')]
    syntax_errors = []
    
    for file_path in python_files:
        is_valid, message = validate_python_syntax(file_path)
        if is_valid:
            print(f"✓ {file_path}")
        else:
            print(f"✗ {file_path} - {message}")
            syntax_errors.append((file_path, message))
    
    if syntax_errors:
        print(f"\nSyntax errors found: {len(syntax_errors)}")
        return False
    
    print("\n3. Validating Docker Compose:")
    is_valid, message = validate_yaml_syntax("docker-compose.yml")
    if is_valid:
        print("✓ docker-compose.yml")
    else:
        print(f"✗ docker-compose.yml - {message}")
        return False
    
    print("\n4. Checking directory structure:")
    required_dirs = [
        "downloads",
        "screenshots", 
        "logs",
        "selenium_automation/migrations"
    ]
    
    for dir_path in required_dirs:
        if os.path.exists(dir_path):
            print(f"✓ {dir_path}/")
        else:
            print(f"✗ {dir_path}/ - MISSING")
            return False
    
    print("\n=== Validation Summary ===")
    print("✓ All files present")
    print("✓ Python syntax valid")
    print("✓ Docker Compose valid")
    print("✓ Directory structure correct")
    print("\n🎉 Project structure validation PASSED!")
    
    print("\n=== Next Steps ===")
    print("1. Run: docker-compose up -d")
    print("2. Wait for all services to be healthy")
    print("3. Check API: curl http://localhost:8000/api/")
    print("4. Access admin: http://localhost:8000/admin/ (admin/admin123)")
    print("5. Monitor with Flower: http://localhost:5555/")
    
    return True

if __name__ == "__main__":
    try:
        success = main()
        sys.exit(0 if success else 1)
    except Exception as e:
        print(f"Validation failed with error: {e}")
        sys.exit(1)