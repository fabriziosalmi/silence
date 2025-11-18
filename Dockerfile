# Silence - Multi-level AI Inference System
FROM python:3.11-slim

# Set working directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    git \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements
COPY requirements.txt requirements-dev.txt ./

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY silence/ ./silence/
COPY tests/ ./tests/
COPY pyproject.toml README.md ./

# Install package
RUN pip install -e .

# Expose API port
EXPOSE 8000

# Expose Prometheus metrics port
EXPOSE 9090

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD python -c "import requests; requests.get('http://localhost:8000/health')"

# Run FastAPI server
CMD ["python", "-m", "uvicorn", "silence.api.server:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
