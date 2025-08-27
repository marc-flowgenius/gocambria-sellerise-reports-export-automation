# GoCambria Export Bot

A production-ready Django web automation application for exporting data from Sellerise.com. Built with Selenium WebDriver and Google Drive integration for automated report downloads and cloud storage.

## 🚀 Quick Start

### Prerequisites

- **Docker & Docker Compose** (required for containerized setup)
- **Git** for version control
- **Python 3.10+** (if running locally without Docker)

### 1. Clone and Setup

```bash
git clone <repository-url>
cd gocambria-export-bot
```

### 2. Environment Configuration

Create your environment configuration:

```bash
cp .env.example .env
```

**Edit `.env` with your settings:**

```env
# Django Settings
DEBUG=False
SECRET_KEY=your-super-secret-key-here-change-this-in-production
ALLOWED_HOSTS=localhost,127.0.0.1,your-domain.com

# Database
DB_NAME=gocambria_bot
DB_USER=postgres
DB_PASSWORD=your-secure-password
DB_HOST=db
DB_PORT=5432

# Selenium Configuration
SELENIUM_HUB_HOST=selenium-hub
SELENIUM_HUB_PORT=4444

# Sellerise Credentials (REQUIRED)
SELLERISE_EMAIL=your-sellerise-email@example.com
SELLERISE_PASSWORD=your-sellerise-password

# Google Drive Integration (OPTIONAL)
GOOGLE_DRIVE_SERVICE_ACCOUNT_PATH=/app/service_account.json
GOOGLE_DRIVE_FOLDER_ID=your-shared-drive-id-here

# Django Superuser (for admin access)
DJANGO_SUPERUSER_USERNAME=admin
DJANGO_SUPERUSER_EMAIL=admin@yourcompany.com
DJANGO_SUPERUSER_PASSWORD=secure-admin-password
```

### 3. Sellerise Credentials Setup (Required)

Configure your Sellerise login credentials for automated report downloads:

1. **Add your Sellerise credentials to `.env`:**
```env
SELLERISE_EMAIL=your-sellerise-email@example.com
SELLERISE_PASSWORD=your-sellerise-password
```

⚠️ **Security Note:** Never commit your actual credentials to git. The `.env` file is ignored and your credentials stay secure.

### 4. Google Drive Setup (Optional)

If you want automatic Google Drive uploads:

1. **Create a Google Cloud Project**
2. **Enable Google Drive API**
3. **Create Service Account** and download JSON key
4. **Place service account JSON** as `service_account.json` in project root
5. **Create a Shared Drive** (not regular folder) in Google Drive
6. **Share the Shared Drive** with your service account email
7. **Copy the Shared Drive ID** and add to `.env`

### 5. Start Application

**Using Docker (Recommended):**
```bash
# Start all services
docker-compose up -d

# View logs
docker-compose logs -f web

# Check service status
docker-compose ps
```

**Local Development:**
```bash
# Install dependencies
pip install -r requirements.txt

# Run migrations
python manage.py migrate

# Create superuser
python manage.py createsuperuser

# Start development server
python manage.py runserver
```

### 6. Verify Installation

```bash
# Health check
curl http://localhost:8000/api/

# Expected response: {"status": "healthy", "timestamp": "..."}
```

## 🔧 Service URLs

| Service | URL | Description |
|---------|-----|-------------|
| **Web Application** | http://localhost:8000 | Main Django application |
| **API Health Check** | http://localhost:8000/api/ | API status endpoint |
| **Django Admin** | http://localhost:8000/admin/ | Admin interface |
| **Selenium Grid** | http://localhost:4444/ui | Selenium Grid console |
| **Database** | localhost:5432 | PostgreSQL database |

## 📡 API Endpoints

### Core Automation Endpoints

#### Start Browser Session
```bash
POST /api/run-browser/
Content-Type: application/json

{
    "headless": false,
    "timeout": 60,
    "marketplace_name": "Ancient_Bliss_CA",
    "report_type": "payouts"
}

# Response:
{
    "success": true,
    "message": "Browser automation completed successfully",
    "details": {
        "files_downloaded": 5,
        "drive_upload_status": "success",
        "drive_folder_id": "1JY1filaTXd5EqHiRIjvq-ITc955_-PoH"
    }
}
```

#### Close All Browser Sessions
```bash
POST /api/close-browsers/

# Response:
{
    "success": true,
    "message": "All browser sessions closed",
    "closed_sessions": 3
}
```

#### Test Google Drive Upload
```bash
POST /api/test-google-drive/

# Response:
{
    "success": true,
    "message": "Google Drive test completed",
    "upload_status": "success",
    "files_uploaded": 2
}
```

#### Health Check
```bash
GET /api/

# Response:
{
    "status": "healthy",
    "timestamp": "2025-08-27T16:30:00Z",
    "version": "1.0.0"
}
```

## 📂 Project Structure

```
gocambria-export-bot/
├── 📁 gocambria_bot/              # Django project settings
│   ├── settings.py                # Main Django configuration
│   ├── urls.py                    # URL routing
│   └── wsgi.py                    # WSGI application
├── 📁 selenium_automation/        # Main automation app
│   ├── selenium_driver.py         # 🔥 Core automation logic
│   ├── views.py                   # API endpoints
│   ├── urls.py                    # App URL patterns
│   └── download_validator.py      # File validation
├── 📁 downloads/                  # Downloaded files storage
│   └── payouts/                   # Organized by report type
├── 📁 screenshots/                # Debug screenshots
├── docker-compose.yml             # 🐳 Service orchestration
├── Dockerfile                     # Web app container
├── Dockerfile.chrome              # Chrome container
├── requirements.txt               # Python dependencies
├── service_account.json           # 🔑 Google service account
└── .env                          # 🔒 Environment variables
```

## 🔧 Configuration Options

### Selenium Configuration

**Supported Report Types:**
- `payouts` - Payout reports
- `pnl` - Profit & Loss reports  
- `product_summary` - Product summaries
- `extended_info` - Extended information reports

**Browser Options:**
```python
{
    "headless": true,           # Run browser in background
    "timeout": 60,              # Page load timeout (seconds)
    "download_timeout": 300,    # File download timeout (seconds)
    "window_size": "1920,1080"  # Browser window dimensions
}
```

### Google Drive Integration

**Required Setup:**
1. Google Cloud Project with Drive API enabled
2. Service Account with JSON key file
3. Shared Drive (not regular folder)
4. Service account must have access to Shared Drive

**File Organization:**
```
Your Shared Drive/
└── payouts_2025-08-27-16-30/     # Timestamped folders
    ├── report1.xlsx
    ├── report2.xlsx
    └── report3.xlsx
```

## 🐛 Development & Debugging

### Local Development Setup

```bash
# Clone repository
git clone <repo-url>
cd gocambria-export-bot

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Setup database
python manage.py migrate
python manage.py createsuperuser

# Run development server
python manage.py runserver
```

### Docker Development

```bash
# Build and start services
docker-compose up --build

# View logs
docker-compose logs -f web
docker-compose logs -f chrome

# Access running container
docker-compose exec web bash
docker-compose exec chrome bash

# Restart specific service
docker-compose restart web
```

### Debugging Browser Issues

**Enable Visual Mode:**
```json
{
    "headless": false,
    "debug": true
}
```

**Access VNC (if available):**
- URL: http://localhost:7900
- Password: secret

**Check Screenshots:**
```bash
# Screenshots are saved to ./screenshots/
ls -la screenshots/
```

### Database Access

```bash
# Access PostgreSQL
docker-compose exec db psql -U postgres -d gocambria_bot

# Common commands:
\dt              # List tables
\d table_name    # Describe table
SELECT * FROM ...;
```

## 📋 Troubleshooting

### Common Issues

#### 1. Chrome Node Connection Failed
**Problem:** Cannot connect to Selenium Grid
```bash
# Check if hub is running
curl http://localhost:4444/wd/hub/status

# Restart selenium services
docker-compose restart selenium-hub chrome
```

#### 2. Google Drive Upload Fails
**Problem:** Service account storage quota exceeded
**Solution:** Use Shared Drive instead of regular folder
```bash
# Check current folder type in .env
cat .env | grep GOOGLE_DRIVE_FOLDER_ID

# Update to Shared Drive ID
GOOGLE_DRIVE_FOLDER_ID=your-shared-drive-id
```

#### 3. Files Not Downloading
**Problem:** Download timeout or permission issues
```bash
# Check download directory permissions
docker-compose exec web ls -la /app/downloads/

# Increase timeout in request
{
    "download_timeout": 600  // 10 minutes
}
```

#### 4. Database Connection Issues
```bash
# Check database status
docker-compose exec db pg_isready -U postgres

# Reset database
docker-compose down
docker volume rm gocambria-export-bot_postgres_data
docker-compose up -d
```

#### 5. Port Already in Use
```bash
# Check what's using port 8000
sudo lsof -i :8000

# Kill process
sudo kill -9 <PID>

# Or use different port
docker-compose up -d --scale web=1 -p 8001:8000
```

### Logs and Monitoring

```bash
# Application logs
docker-compose logs -f web

# Selenium logs  
docker-compose logs -f chrome

# Database logs
docker-compose logs -f db

# All logs
docker-compose logs -f

# Log specific service with timestamps
docker-compose logs -f -t web
```

### Performance Tuning

**Scale Chrome Nodes:**
```bash
docker-compose up -d --scale chrome=3
```

**Adjust Memory Limits:**
```yaml
# docker-compose.yml
chrome:
    deploy:
        resources:
            limits:
                memory: 2G
```

**Database Optimization:**
```sql
-- Check database performance
SELECT * FROM pg_stat_activity;

-- Reset connections
SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE state = 'idle';
```

## 🔒 Security Considerations

### Production Deployment

1. **Change Default Passwords**
```env
DB_PASSWORD=your-super-secure-password
DJANGO_SUPERUSER_PASSWORD=admin-secure-password
SECRET_KEY=50-character-random-string
```

2. **Enable HTTPS**
```env
DEBUG=False
SECURE_SSL_REDIRECT=True
SECURE_PROXY_SSL_HEADER=('HTTP_X_FORWARDED_PROTO', 'https')
```

3. **Restrict Access**
```env
ALLOWED_HOSTS=yourdomain.com,api.yourdomain.com
```

4. **Secure File Permissions**
```bash
chmod 600 service_account.json
chmod 600 .env
```

### Network Security

```bash
# Run on internal network only
docker-compose -f docker-compose.prod.yml up -d

# Use reverse proxy (nginx/traefik)
# Block direct access to internal ports
```

## 📦 Deployment

### Docker Production

```bash
# Production build
docker-compose -f docker-compose.prod.yml up -d --build

# Health checks
curl https://yourdomain.com/api/health/

# Monitor containers
docker stats
```

### Environment Variables

**Required:**
- `SECRET_KEY` - Django secret key
- `DB_PASSWORD` - Database password  
- `DJANGO_SUPERUSER_PASSWORD` - Admin password

**Optional:**
- `GOOGLE_DRIVE_SERVICE_ACCOUNT_PATH` - Service account file
- `GOOGLE_DRIVE_FOLDER_ID` - Shared drive ID
- `DEBUG` - Debug mode (False for production)

## 🤝 Contributing

### Development Workflow

1. **Fork repository**
2. **Create feature branch**
```bash
git checkout -b feature/new-export-type
```

3. **Make changes and test**
```bash
# Run tests
python manage.py test

# Check code style  
flake8 .
black .
```

4. **Submit pull request**

### Adding New Features

**New Export Type:**
1. Update `selenium_driver.py` - add selectors
2. Add validation in `views.py`
3. Test with sample data
4. Update documentation

**New API Endpoint:**
1. Add view function in `views.py`
2. Add URL pattern in `urls.py`
3. Add authentication if needed
4. Document in README

## 📞 Support

### Getting Help

1. **Check logs first**
```bash
docker-compose logs -f web
```

2. **Verify configuration**
```bash
curl http://localhost:8000/api/
```

3. **Check service status**
```bash
docker-compose ps
```

4. **Common solutions in Troubleshooting section above**

### Monitoring

**Health Endpoints:**
- `GET /api/` - Application health
- `GET /api/health/` - Detailed health check
- `http://localhost:4444/wd/hub/status` - Selenium Grid status

**Resource Monitoring:**
```bash
# Container resource usage
docker stats

# Disk usage
docker system df

# Network usage
docker network ls
```

---

## 🏷️ Version History

- **v1.0.0** - Initial release with basic automation
- **v1.1.0** - Added Google Drive integration
- **v1.2.0** - Added Shared Drive support and resumable uploads
- **v1.3.0** - Enhanced error handling and retry logic

**Built with ❤️ for automated data export workflows**