FROM python:3.11-slim

WORKDIR /app

# Create non-root user and assign /app ownership
RUN useradd -m -s /bin/bash appuser && chown -R appuser:appuser /app

# Install curl for Docker healthcheck
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install dependencies globally as root so they are available to all users
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir --upgrade "numpy>=2.0.0" -r requirements.txt && \
    rm -rf /usr/local/lib/python3.11/site-packages/pip

# Copy application code with proper ownership
COPY --chown=appuser:appuser . .

# Create necessary directories with proper permissions
RUN mkdir -p data/raw data/processed data/metadata && \
    chown -R appuser:appuser /app

ENV PYTHONPATH=/app
ENV PATH="/usr/local/bin:/home/appuser/.local/bin:${PATH}"
ENV STREAMLIT_SERVER_PORT=8501
ENV STREAMLIT_SERVER_ADDRESS=0.0.0.0
ENV STREAMLIT_BROWSER_GATHER_USAGE_STATS=false
ENV STREAMLIT_SERVER_HEADLESS=true

EXPOSE 8501

# Fix bind-mount ownership at startup, then drop privileges to appuser
CMD ["sh", "-c", "mkdir -p /app/data/raw /app/data/processed /app/data/metadata && chown -R appuser:appuser /app/data && exec su -s /bin/sh appuser -c 'python -m streamlit run dashboard.py --server.port=8501 --server.address=0.0.0.0'"]
