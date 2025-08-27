# Multi-stage build for production-ready Django application
FROM python:3.11-slim as builder

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# Install system dependencies
RUN apt-get update && apt-get install -y \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Create and set work directory
WORKDIR /app

# Copy requirements and install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Install additional automation tools
RUN pip install pyautogui pynput

# Install system tools for native dialog handling (Linux-specific)
RUN apt-get update && apt-get install -y \
    xdotool \
    wmctrl \
    xvfb \
    && rm -rf /var/lib/apt/lists/*

# Production stage
FROM python:3.11-slim as production

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DJANGO_SETTINGS_MODULE=gocambria_bot.settings

# Install system dependencies and create non-root user
RUN apt-get update && apt-get install -y \
    libpq-dev \
    curl \
    xdotool \
    wmctrl \
    xvfb \
    python3-tk \
    python3-dev \
    scrot \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd -r django \
    && useradd -r -g django django

# Create directories
RUN mkdir -p /app /app/logs /app/downloads /app/screenshots /app/staticfiles \
    && chown -R django:django /app

# Set work directory
WORKDIR /app

# Copy Python dependencies from builder stage
COPY --from=builder /usr/local/lib/python3.11/site-packages/ /usr/local/lib/python3.11/site-packages/
COPY --from=builder /usr/local/bin/ /usr/local/bin/

# Copy application code
COPY . .

# Set ownership and permissions
RUN chown -R django:django /app \
    && chmod +x manage.py

# Switch to non-root user
USER django

# Collect static files
RUN python manage.py collectstatic --noinput || true

# Health check
HEALTHCHECK --interval=30s --timeout=30s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8000/api/ || exit 1

# Expose port
EXPOSE 8000

# Default command
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "4", "--timeout", "120", "gocambria_bot.wsgi:application"]