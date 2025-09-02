# Production Deployment Guide

This guide covers the production deployment of the Gocambria Export Bot using Docker Compose with optimized configurations.

## 🚀 Quick Start

```bash
# 1. Clone the repository
git clone <repository-url>
cd gocambria-export-bot

# 2. Copy and configure environment file
cp .env.production .env.production.local
nano .env.production.local  # Edit with your production values

# 3. Deploy with monitoring (recommended)
docker-compose -f docker-compose.production.yml --profile monitoring up -d

# 4. Or deploy without monitoring
docker-compose -f docker-compose.production.yml up -d
```

## 📋 Prerequisites

- Docker Engine 20.10+
- Docker Compose 2.0+
- Minimum 4GB RAM
- Minimum 20GB disk space
- SSL certificates (for HTTPS)

## 🔧 Configuration

### Environment Variables

**Required Configuration (must be changed):**

```env
# Security
SECRET_KEY=your-secure-secret-key-here
ALLOWED_HOSTS=yourdomain.com,www.yourdomain.com

# Database
DB_PASSWORD=secure-database-password
DB_USER=your_db_user
DB_NAME=your_db_name

# Redis
REDIS_PASSWORD=secure-redis-password

# Email (for error notifications)
EMAIL_HOST=smtp.your-provider.com
EMAIL_HOST_USER=your-email@domain.com
EMAIL_HOST_PASSWORD=your-email-password
```

**Optional Configuration:**

```env
# Scaling
CHROME_REPLICAS=2
CHROME_MAX_INSTANCES=2
CELERY_WORKERS=2
GUNICORN_WORKERS=4

# Monitoring
PROMETHEUS_PORT=9090
GRAFANA_PORT=3000
GRAFANA_PASSWORD=secure-grafana-password
```

### SSL Certificates

Place your SSL certificates in the `nginx/ssl/` directory:

```
nginx/ssl/
├── cert.pem          # Your SSL certificate
├── private.key       # Your private key
└── ca-bundle.crt     # Certificate authority bundle
```

## 🏗️ Architecture

The production setup includes:

- **Nginx**: Reverse proxy with SSL termination
- **Django App**: Main application server (Gunicorn)
- **PostgreSQL**: Database with optimized settings
- **Redis**: Caching and session storage
- **Selenium Grid**: Browser automation
- **Celery**: Background task processing
- **Monitoring**: Prometheus & Grafana (optional)

## 📊 Services

### Core Services

| Service | Description | Ports | Resources |
|---------|-------------|-------|-----------|
| nginx | Reverse proxy | 80, 443 | - |
| web | Django application | 8000 | 1GB RAM, 1 CPU |
| db | PostgreSQL database | 5432 | - |
| redis | Cache & sessions | 6379 | - |
| selenium-hub | Selenium Grid hub | 4444 | - |
| chrome | Chrome nodes | - | 1GB RAM, 1 CPU |

### Background Services

| Service | Description | Resources |
|---------|-------------|-----------|
| celery-worker | Background tasks | 512MB RAM, 0.5 CPU |
| celery-beat | Scheduled tasks | 256MB RAM, 0.25 CPU |
| logrotate | Log management | - |

### Monitoring Services (Optional)

| Service | Description | Ports |
|---------|-------------|-------|
| prometheus | Metrics collection | 9090 |
| grafana | Metrics visualization | 3000 |

## 🚀 Deployment Steps

### 1. Server Preparation

```bash
# Update system
sudo apt update && sudo apt upgrade -y

# Install Docker
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh

# Install Docker Compose
sudo apt install docker-compose-plugin

# Create deployment directory
mkdir -p /opt/gocambria
cd /opt/gocambria
```

### 2. Application Setup

```bash
# Clone repository
git clone <repository-url> .

# Create required directories
mkdir -p nginx/ssl logs

# Set up environment
cp .env.production .env.production.local
# Edit .env.production.local with your values

# Set proper permissions
chmod 600 .env.production.local
chmod 755 nginx/ssl
```

### 3. SSL Certificate Setup

```bash
# Option 1: Let's Encrypt (recommended)
sudo apt install certbot
sudo certbot certonly --standalone -d yourdomain.com -d www.yourdomain.com

# Copy certificates
sudo cp /etc/letsencrypt/live/yourdomain.com/fullchain.pem nginx/ssl/cert.pem
sudo cp /etc/letsencrypt/live/yourdomain.com/privkey.pem nginx/ssl/private.key
sudo cp /etc/letsencrypt/live/yourdomain.com/chain.pem nginx/ssl/ca-bundle.crt

# Option 2: Custom certificates
# Copy your certificates to nginx/ssl/
```

### 4. Deploy Application

```bash
# Build and start services
docker-compose -f docker-compose.production.yml up -d

# Check status
docker-compose -f docker-compose.production.yml ps

# View logs
docker-compose -f docker-compose.production.yml logs -f
```

### 5. Post-Deployment Setup

```bash
# Create Django superuser
docker-compose -f docker-compose.production.yml exec web python manage.py createsuperuser

# Run health checks
curl -k https://yourdomain.com/health/

# Test API
curl -k https://yourdomain.com/api/
```

## 🔍 Monitoring & Maintenance

### Health Checks

All services include health checks:

```bash
# Check service health
docker-compose -f docker-compose.production.yml ps

# View health check logs
docker inspect --format='{{range .State.Health.Log}}{{.Output}}{{end}}' container_name
```

### Monitoring (with Prometheus & Grafana)

```bash
# Deploy with monitoring
docker-compose -f docker-compose.production.yml --profile monitoring up -d

# Access Grafana
# URL: https://yourdomain.com:3000
# Default: admin / (password from .env file)

# Access Prometheus
# URL: https://yourdomain.com:9090
```

### Log Management

```bash
# View application logs
docker-compose -f docker-compose.production.yml logs web

# View nginx logs
docker-compose -f docker-compose.production.yml logs nginx

# View all logs
docker-compose -f docker-compose.production.yml logs
```

### Backup Strategy

```bash
# Database backup
docker-compose -f docker-compose.production.yml exec db pg_dump -U $DB_USER $DB_NAME > backup_$(date +%Y%m%d).sql

# Full backup script
#!/bin/bash
DATE=$(date +%Y%m%d_%H%M%S)
mkdir -p backups/$DATE

# Database backup
docker-compose -f docker-compose.production.yml exec -T db pg_dump -U $DB_USER $DB_NAME > backups/$DATE/database.sql

# Application data
cp -r downloads backups/$DATE/
cp -r media backups/$DATE/

# Compress backup
tar -czf backups/backup_$DATE.tar.gz backups/$DATE/
rm -rf backups/$DATE/
```

## 🔧 Scaling

### Horizontal Scaling

```bash
# Scale Chrome nodes
docker-compose -f docker-compose.production.yml up -d --scale chrome=4

# Scale Celery workers
docker-compose -f docker-compose.production.yml up -d --scale celery-worker=3
```

### Resource Limits

Adjust resources in docker-compose.production.yml:

```yaml
services:
  web:
    deploy:
      resources:
        limits:
          memory: 2G
          cpus: '2'
        reservations:
          memory: 1G
          cpus: '1'
```

## 🛠️ Troubleshooting

### Common Issues

1. **SSL Certificate Issues**
   ```bash
   # Check certificate validity
   openssl x509 -in nginx/ssl/cert.pem -text -noout
   
   # Test SSL configuration
   nginx -t
   ```

2. **Database Connection Issues**
   ```bash
   # Check database status
   docker-compose -f docker-compose.production.yml exec db pg_isready
   
   # Connect to database
   docker-compose -f docker-compose.production.yml exec db psql -U $DB_USER -d $DB_NAME
   ```

3. **Selenium Issues**
   ```bash
   # Check Selenium hub status
   curl http://localhost:4444/wd/hub/status
   
   # View Chrome node logs
   docker-compose -f docker-compose.production.yml logs chrome
   ```

### Performance Optimization

1. **Database Optimization**
   - Monitor slow queries
   - Add database indices
   - Configure connection pooling

2. **Application Optimization**
   - Monitor memory usage
   - Profile slow endpoints
   - Configure caching

3. **Infrastructure Optimization**
   - Monitor disk space
   - Configure log rotation
   - Monitor network latency

## 🔒 Security Checklist

- [ ] Change all default passwords
- [ ] Configure SSL certificates
- [ ] Set up firewall rules
- [ ] Enable security headers
- [ ] Configure rate limiting
- [ ] Set up monitoring alerts
- [ ] Regular security updates
- [ ] Backup strategy in place

## 📈 Performance Tuning

### Recommended Server Specs

**Minimum (Light usage):**
- 2 CPU cores
- 4GB RAM
- 50GB SSD

**Recommended (Production):**
- 4 CPU cores
- 8GB RAM
- 100GB SSD

**High Performance:**
- 8+ CPU cores
- 16GB+ RAM
- 200GB+ NVMe SSD

### Database Tuning

```sql
-- Add these to PostgreSQL configuration
shared_buffers = 256MB
effective_cache_size = 1GB
work_mem = 4MB
maintenance_work_mem = 64MB
max_connections = 200
```

## 🆘 Support

For issues and questions:

1. Check logs: `docker-compose -f docker-compose.production.yml logs`
2. Verify configuration: Review `.env.production.local`
3. Check health status: `docker-compose -f docker-compose.production.yml ps`
4. Monitor resources: `docker stats`

## 📝 Version History

- v1.0.0 - Initial production deployment configuration
- Includes optimized Docker setup
- Full monitoring stack
- Security hardening
- Scalability features