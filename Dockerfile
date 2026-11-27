# Backend Dockerfile
FROM python:3.14-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    gosu \
    postgresql-client \
    libreoffice \
    libreoffice-writer \
    libreoffice-calc \
    libreoffice-java-common \
    default-jre-headless \
    libmagic1 \
    fontconfig \
    fonts-dejavu-core \
    tesseract-ocr \
    pdftk-java \
    && mkdir -p /usr/share/fonts/custom \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements and install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
ENV COPILOT_CLI_EXTRACT_DIR=/opt/copilot-runtime
RUN python -m copilot download-runtime \
    && chmod -R a+rX /opt/copilot-runtime

# Copy entrypoint script first
COPY docker-entrypoint.sh /usr/local/bin/
RUN chmod +x /usr/local/bin/docker-entrypoint.sh

# Copy application code
COPY . .

# Create necessary directories
RUN mkdir -p instance/exported_certificates docs/clientcertificates

# Expose port
EXPOSE 5000

# Set entrypoint to handle PUID/PGID/UMASK
ENTRYPOINT ["/usr/local/bin/docker-entrypoint.sh"]

# Use gunicorn with Uvicorn ASGI workers (pure FastAPI; access logs emitted as structured JSON by gateway_guards)
CMD ["gunicorn", "-k", "uvicorn.workers.UvicornWorker", "--bind", "0.0.0.0:5000", "--workers", "4", "--timeout", "120", "--access-logfile", "/dev/null", "--error-logfile", "-", "app.asgi:app"]
