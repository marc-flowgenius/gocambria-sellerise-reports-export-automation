#!/bin/bash
# GoCambria Export Bot - Development Setup Script
# This script helps new developers get started quickly

set -e  # Exit on any error

echo "🚀 GoCambria Export Bot - Development Setup"
echo "==========================================="

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Function to print colored output
print_status() {
    echo -e "${GREEN}✅ $1${NC}"
}

print_warning() {
    echo -e "${YELLOW}⚠️  $1${NC}"
}

print_error() {
    echo -e "${RED}❌ $1${NC}"
}

print_info() {
    echo -e "${BLUE}ℹ️  $1${NC}"
}

# Check if running in project directory
if [ ! -f "docker-compose.yml" ]; then
    print_error "Please run this script from the project root directory"
    exit 1
fi

print_info "Starting development environment setup..."

# Step 1: Check prerequisites
echo
echo "📋 Checking prerequisites..."

# Check Docker
if command -v docker &> /dev/null; then
    DOCKER_VERSION=$(docker --version)
    print_status "Docker found: $DOCKER_VERSION"
else
    print_error "Docker not found. Please install Docker first."
    echo "Visit: https://docs.docker.com/get-docker/"
    exit 1
fi

# Check Docker Compose
if command -v docker-compose &> /dev/null; then
    COMPOSE_VERSION=$(docker-compose --version)
    print_status "Docker Compose found: $COMPOSE_VERSION"
else
    print_error "Docker Compose not found. Please install Docker Compose."
    exit 1
fi

# Check Git
if command -v git &> /dev/null; then
    print_status "Git found"
else
    print_warning "Git not found. Recommended for development."
fi

# Step 2: Setup environment file
echo
echo "⚙️  Setting up environment configuration..."

if [ ! -f ".env" ]; then
    if [ -f ".env.example" ]; then
        cp .env.example .env
        print_status "Created .env from .env.example"
        print_warning "IMPORTANT: Please edit .env with your configuration:"
        echo "  📧 Add your Sellerise credentials (SELLERISE_EMAIL, SELLERISE_PASSWORD)"
        echo "  🔑 Configure Google Drive integration (optional)"
    else
        print_warning ".env.example not found. You'll need to create .env manually"
    fi
else
    print_info ".env already exists"
fi

# Step 3: Create necessary directories
echo
echo "📁 Creating necessary directories..."

mkdir -p downloads/{payouts,pnl,product_summary,extended_info}
print_status "Created download directories"

mkdir -p screenshots
print_status "Created screenshots directory"

mkdir -p logs
print_status "Created logs directory"

# Step 4: Set up service account (if needed)
echo
echo "🔑 Google Drive Integration Setup..."

if [ ! -f "service_account.json" ]; then
    print_warning "service_account.json not found"
    echo "  📝 To enable Google Drive integration:"
    echo "     1. Create a Google Cloud Project"
    echo "     2. Enable Google Drive API" 
    echo "     3. Create a Service Account"
    echo "     4. Download the JSON key as 'service_account.json'"
    echo "     5. Place it in the project root"
    echo "     6. Update GOOGLE_DRIVE_FOLDER_ID in .env with your Shared Drive ID"
else
    print_status "service_account.json found"
fi

# Step 5: Build and start services
echo
echo "🐳 Building and starting Docker services..."

print_info "This may take a few minutes for the first build..."

if docker-compose up -d --build; then
    print_status "Docker services started successfully"
else
    print_error "Failed to start Docker services"
    exit 1
fi

# Step 6: Wait for services to be ready
echo
echo "⏳ Waiting for services to be ready..."

# Wait for web service
print_info "Waiting for web service..."
for i in {1..30}; do
    if curl -s http://localhost:8000/api/ > /dev/null 2>&1; then
        print_status "Web service is ready"
        break
    fi
    if [ $i -eq 30 ]; then
        print_warning "Web service taking longer than expected"
        break
    fi
    sleep 2
done

# Wait for Selenium Grid
print_info "Waiting for Selenium Grid..."
for i in {1..30}; do
    if curl -s http://localhost:4444/wd/hub/status > /dev/null 2>&1; then
        print_status "Selenium Grid is ready"
        break
    fi
    if [ $i -eq 30 ]; then
        print_warning "Selenium Grid taking longer than expected"
        break
    fi
    sleep 2
done

# Step 7: Verify setup
echo
echo "🔍 Verifying setup..."

# Check web service
WEB_RESPONSE=$(curl -s http://localhost:8000/api/ || echo "failed")
if [[ $WEB_RESPONSE == *"healthy"* ]]; then
    print_status "Web service is responding correctly"
else
    print_warning "Web service may not be fully ready yet"
fi

# Check Selenium Grid
SELENIUM_RESPONSE=$(curl -s http://localhost:4444/wd/hub/status || echo "failed")
if [[ $SELENIUM_RESPONSE == *"ready"* ]]; then
    print_status "Selenium Grid is ready"
else
    print_warning "Selenium Grid may not be fully ready yet"
fi

# Step 8: Display setup summary
echo
echo "🎉 Setup Complete!"
echo "=================="
echo
echo "🌐 Service URLs:"
echo "   • Web Application:    http://localhost:8000"
echo "   • API Health Check:   http://localhost:8000/api/"
echo "   • Django Admin:       http://localhost:8000/admin/"
echo "   • Selenium Grid:      http://localhost:4444/ui"
echo
echo "🛠️  Development Commands:"
echo "   • View logs:          docker-compose logs -f web"
echo "   • Restart service:    docker-compose restart web" 
echo "   • Stop all:          docker-compose down"
echo "   • Rebuild:           docker-compose up -d --build"
echo
echo "🧪 Test the setup:"
echo "   curl http://localhost:8000/api/"
echo
echo "📚 Next steps:"
echo "   1. Review and edit .env file if needed"
echo "   2. Set up Google Drive integration (optional)"
echo "   3. Read CONTRIBUTING.md for development guidelines"
echo "   4. Check README.md for detailed documentation"

# Check if any services failed to start
if ! docker-compose ps | grep -q "Up"; then
    echo
    print_warning "Some services may not have started correctly."
    echo "Run 'docker-compose ps' to check service status"
    echo "Run 'docker-compose logs' to see detailed logs"
fi

echo
print_info "Happy coding! 🚀"