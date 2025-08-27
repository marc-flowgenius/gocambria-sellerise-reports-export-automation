# Contributing to GoCambria Export Bot

Thank you for your interest in contributing to GoCambria Export Bot! This guide will help you get started with development and contribution.

## 🚀 Quick Development Setup

### Prerequisites

- Python 3.10+
- Docker & Docker Compose
- Git
- Basic knowledge of Django, Selenium, and REST APIs

### 1. Fork and Clone

```bash
# Fork the repository on GitHub first, then:
git clone https://github.com/YOUR_USERNAME/gocambria-export-bot.git
cd gocambria-export-bot
git remote add upstream https://github.com/ORIGINAL_OWNER/gocambria-export-bot.git
```

### 2. Development Environment

**Option A: Docker Development (Recommended)**
```bash
# Copy environment template
cp .env.example .env

# Add your Sellerise credentials to .env
# SELLERISE_EMAIL=your-email@example.com  
# SELLERISE_PASSWORD=your-password

# Start development environment
docker-compose up -d --build

# View logs
docker-compose logs -f web
```

**Option B: Local Development**
```bash
# Create virtual environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Setup database (requires PostgreSQL)
python manage.py migrate
python manage.py createsuperuser

# Start development server
python manage.py runserver
```

### 3. Verify Setup

```bash
# Test API endpoint
curl http://localhost:8000/api/

# Test Selenium Grid (if using Docker)
curl http://localhost:4444/wd/hub/status
```

## 📁 Project Architecture

### Core Components

```
selenium_automation/
├── selenium_driver.py      # 🔥 Main automation logic
├── views.py                # REST API endpoints  
├── urls.py                 # URL routing
├── download_validator.py   # File validation
└── models.py               # Database models (if any)
```

### Key Files to Understand

1. **`selenium_driver.py`** - Core automation class
   - Browser management
   - Site navigation and interaction
   - File download handling
   - Google Drive integration

2. **`views.py`** - API endpoints
   - Request handling
   - Response formatting
   - Error handling

3. **`docker-compose.yml`** - Service orchestration
   - Web app container
   - Selenium Grid setup
   - Database configuration

## 🛠️ Development Workflow

### Making Changes

1. **Create a feature branch**
```bash
git checkout -b feature/your-feature-name
```

2. **Make your changes**
   - Follow existing code patterns
   - Add tests for new functionality
   - Update documentation if needed

3. **Test your changes**
```bash
# Run existing tests
python manage.py test

# Test manually
curl -X POST http://localhost:8000/api/run-browser/ \
  -H "Content-Type: application/json" \
  -d '{"headless": true, "marketplace_name": "test"}'
```

4. **Code Quality**
```bash
# Format code (if tools are available)
black .
flake8 .

# Check for common issues
python manage.py check
```

### Commit Guidelines

**Commit Message Format:**
```
type(scope): short description

Longer explanation if needed

- List any breaking changes
- Reference issue numbers (#123)
```

**Types:**
- `feat`: New feature
- `fix`: Bug fix
- `docs`: Documentation changes
- `style`: Code style changes
- `refactor`: Code refactoring
- `test`: Adding tests
- `chore`: Maintenance tasks

**Examples:**
```bash
git commit -m "feat(driver): add support for new report type"
git commit -m "fix(upload): resolve Google Drive timeout issues"
git commit -m "docs(readme): update API documentation"
```

## 🧪 Testing

### Manual Testing

**Test Basic Functionality:**
```bash
# Health check
curl http://localhost:8000/api/

# Test browser automation
curl -X POST http://localhost:8000/api/run-browser/ \
  -H "Content-Type: application/json" \
  -d '{
    "headless": false,
    "marketplace_name": "Test_Marketplace",
    "report_type": "payouts"
  }'

# Test Google Drive (if configured)
curl -X POST http://localhost:8000/api/test-google-drive/
```

### Debugging Tips

**Enable Debug Mode:**
```env
DEBUG=True
```

**View Browser Actions (Visual Mode):**
```json
{
  "headless": false,
  "debug": true
}
```

**Check Logs:**
```bash
# Application logs
docker-compose logs -f web

# Selenium logs
docker-compose logs -f chrome

# Database logs  
docker-compose logs -f db
```

**Access Containers:**
```bash
# Web container
docker-compose exec web bash

# Database
docker-compose exec db psql -U postgres -d gocambria_bot
```

## 🔧 Adding New Features

### Adding a New Export Type

1. **Update `selenium_driver.py`**
```python
def export_new_report_type(self):
    """Export new report type."""
    try:
        # Add your automation logic here
        # Navigate to the report page
        # Set filters
        # Download files
        pass
    except Exception as e:
        logger.error(f"Failed to export new report: {e}")
        return {"success": False, "error": str(e)}
```

2. **Update `views.py`**
```python
# Add validation for the new report type
VALID_REPORT_TYPES = ['payouts', 'pnl', 'product_summary', 'new_report_type']
```

3. **Test the new feature**
4. **Update documentation**

### Adding a New API Endpoint

1. **Add view function in `views.py`**
```python
@api_view(['POST'])
def new_endpoint(request):
    """New API endpoint."""
    try:
        data = request.data
        # Process request
        return Response({'success': True, 'data': result})
    except Exception as e:
        return Response({'success': False, 'error': str(e)})
```

2. **Add URL pattern in `urls.py`**
```python
path("new-endpoint/", new_endpoint, name="new_endpoint"),
```

3. **Update API documentation in README.md**

### Google Drive Integration

**Understanding the Flow:**
1. Service account authentication
2. Shared Drive access (NOT regular folders)
3. File upload with resumable uploads for large files
4. Progress tracking and error handling

**Key Functions:**
- `_authenticate_google_drive()` - Setup credentials
- `_upload_file_to_drive()` - Upload single files
- `_upload_folder_to_drive()` - Upload entire folders
- `_create_drive_folder()` - Create folders

## 🐛 Common Issues & Solutions

### Development Issues

**1. Chrome Node Won't Start**
```bash
# Increase shared memory
docker-compose.yml:
chrome:
  shm_size: 2gb
```

**2. Permission Denied in Downloads**
```bash
# Fix permissions
docker-compose exec web chown -R seluser:seluser /app/downloads
```

**3. Database Connection Failed**
```bash
# Wait for database to be ready
docker-compose logs db
# Look for "database system is ready to accept connections"
```

### Code Issues

**1. Import Errors**
```python
# Check Python path
import sys
print(sys.path)

# Ensure proper imports
from selenium_automation.selenium_driver import DriverManager
```

**2. Selenium Timeouts**
```python
# Increase timeouts for debugging
self.wait = WebDriverWait(self.driver, 30)  # Increased from default
```

## 📋 Code Style Guide

### Python Code Style

**Follow PEP 8 standards:**
- 4 spaces for indentation
- Maximum line length: 88 characters
- Use descriptive variable names
- Add docstrings to functions and classes

**Example:**
```python
def process_download_files(self, marketplace_name: str, report_type: str) -> Dict[str, Any]:
    """
    Process downloaded files and organize them.
    
    Args:
        marketplace_name: Name of the marketplace
        report_type: Type of report being processed
        
    Returns:
        Dict containing success status and details
    """
    try:
        # Implementation here
        return {"success": True, "files_processed": count}
    except Exception as e:
        logger.error(f"Failed to process files: {e}")
        return {"success": False, "error": str(e)}
```

### Error Handling

**Always include proper error handling:**
```python
try:
    # Main logic
    result = perform_action()
    return {"success": True, "data": result}
except SpecificException as e:
    logger.error(f"Specific error: {e}")
    return {"success": False, "error": f"Specific issue: {e}"}
except Exception as e:
    logger.error(f"Unexpected error: {e}")
    return {"success": False, "error": f"Unexpected error: {e}"}
```

### Logging

**Use consistent logging:**
```python
import logging
logger = logging.getLogger(__name__)

# Log levels
logger.debug("Detailed debug information")
logger.info("General information") 
logger.warning("Warning message")
logger.error("Error occurred")
logger.critical("Critical error")
```

## 📤 Submitting Changes

### Before Submitting

1. **Test thoroughly**
   - Manual testing of new features
   - Existing functionality still works
   - No new errors in logs

2. **Update documentation**
   - Update README if needed
   - Add docstrings to new functions
   - Update API documentation

3. **Clean up code**
   - Remove debug print statements
   - Remove commented-out code
   - Follow code style guidelines

### Pull Request Process

1. **Push to your fork**
```bash
git push origin feature/your-feature-name
```

2. **Create Pull Request on GitHub**
   - Use descriptive title
   - Explain what changes were made
   - Reference any related issues
   - Include testing notes

3. **PR Template:**
```markdown
## Changes Made
- Added new export type for XYZ reports
- Fixed timeout issue with large file uploads
- Updated documentation

## Testing
- [x] Manual testing completed
- [x] No breaking changes to existing features
- [x] API endpoints respond correctly

## Related Issues
Closes #123
```

### Code Review Process

- All PRs require review before merging
- Address feedback promptly
- Be open to suggestions
- Update tests if requested

## 🆘 Getting Help

### Resources

- **Project Documentation**: README.md
- **API Documentation**: In README.md
- **Code Comments**: Throughout the codebase

### Communication

- **Issues**: Use GitHub Issues for bugs and feature requests
- **Discussions**: Use GitHub Discussions for questions
- **Documentation**: Check existing docs first

### Debugging Help

**Include in your question:**
1. What you're trying to do
2. What you expected to happen
3. What actually happened
4. Relevant logs/error messages
5. Your environment (Docker/local, OS, etc.)

**Helpful debugging info:**
```bash
# System info
docker --version
python --version
curl http://localhost:8000/api/

# Service status
docker-compose ps

# Recent logs
docker-compose logs --tail=50 web
```

---

Thank you for contributing to GoCambria Export Bot! 🚀