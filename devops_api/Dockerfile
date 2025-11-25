FROM python:3.9-slim

WORKDIR /code

# Install system dependencies for git operations
RUN apt-get update && apt-get install -y \
    git \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY ./app /code/app

# Create directory for local repo clones
RUN mkdir -p /code/local_repo

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD python -c "import requests; requests.get('http://localhost:8000/')" || exit 1

# Run application (--reload disabled to allow background scheduler to run)
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
