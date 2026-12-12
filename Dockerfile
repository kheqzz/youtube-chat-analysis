FROM python:3.11-slim

# Create non-root user
RUN useradd -m -s /bin/bash appuser && chown -R appuser:appuser /app

# Set working directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies with proper order (numpy first!)
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir 'numpy>=2.0.0' && \
    pip install --no-cache-dir streamlit==1.28.1 plotly pandas pyarrow && \
    rm -rf /usr/local/lib/python3.11/site-packages/pip

# Copy application code
COPY . .

# Create necessary directories with proper permissions
RUN mkdir -p data/raw data/processed data/metadata && \
    chown -R appuser:appuser /app

# Switch to non-root user
USER appuser

# Set environment variables
ENV PYTHONPATH=/app
ENV STREAMLIT_SERVER_PORT=8501
ENV STREAMLIT_SERVER_ADDRESS=0.0.0.0
ENV STREAMLIT_BROWSER_GATHER_USAGE_STATS=false
ENV STREAMLIT_SERVER_HEADLESS=true

# Expose port
EXPOSE 8501

# Run dashboard
CMD ["streamlit", "run", "dashboard.py", "--server.port=8501", "--server.address=0.0.0.0"]