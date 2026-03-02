# Multi-stage build for Corn-Grand-Model

# Build stage
FROM python:3.12-slim as builder

WORKDIR /app

# Install build dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    g++ \
    && rm -rf /var/lib/apt/lists/*

# Copy dependency files
COPY pyproject.toml setup.py ./
COPY src ./src

# Install Python dependencies
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -e .

# Runtime stage
FROM python:3.12-slim

WORKDIR /app

# Install runtime dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    tini \
    && rm -rf /var/lib/apt/lists/*

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# Copy Python dependencies from builder
COPY --from=builder /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin

# Copy application code
COPY src ./src
COPY ui ./ui
COPY setup.py pyproject.toml ./
COPY locations.yaml ./
COPY .env.example ./
COPY docker-entrypoint.sh ./docker-entrypoint.sh

# Create data directories and copy seed data
RUN mkdir -p /app/data /app/data/reports
COPY data/predictions.json ./data/predictions.json

# Create non-root user
RUN useradd -m -u 1000 semuser && \
    chown -R semuser:semuser /app && \
    chmod +x /app/docker-entrypoint.sh

USER semuser

# Expose ports
EXPOSE 8501 8000

# Use tini for signal handling when running multiple processes
ENTRYPOINT ["/usr/bin/tini", "--"]

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD curl -f http://localhost:8501/_stcore/health || exit 1

# Default command (run API + Streamlit UI)
CMD ["/app/docker-entrypoint.sh"]
