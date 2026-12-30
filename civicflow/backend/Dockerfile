FROM python:3.11-slim

# System libs for python-magic, lxml, Pillow, and Playwright Chromium
RUN apt-get update && apt-get install -y --no-install-recommends \
    libmagic1 \
    libxml2 \
    libxslt1.1 \
    curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install lean production dependencies first (without heavy local paddleocr)
COPY requirements-prod.txt .
RUN pip install --no-cache-dir -r requirements-prod.txt

# Install Playwright Chromium & OS deps for headless form scraping/execution
RUN playwright install --with-deps chromium

# Copy backend source
COPY . .

# Default production env vars (override in hosting dashboard)
ENV UPLOAD_DIR=/app/uploads \
    PLAYWRIGHT_HEADLESS=true \
    OCR_API_ENABLED=false \
    PORT=8000

RUN mkdir -p /app/uploads/docs /app/uploads/scripts /app/uploads/screenshots /app/uploads/user_docs /app/uploads/temp_sessions

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --start-period=20s --retries=3 \
    CMD curl -f http://localhost:${PORT}/health || exit 1

CMD ["python", "main.py"]
