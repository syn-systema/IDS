FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Copy shared packages first (for caching)
COPY packages/ /app/packages/

# Install shared packages
RUN pip install --no-cache-dir \
    /app/packages/sid_schemas \
    /app/packages/sid_common

# Copy service requirements and install
COPY services/truth_validation/pyproject.toml /app/
RUN pip install --no-cache-dir -e .

# Copy service source code
COPY services/truth_validation/src /app/src

# Set Python path
ENV PYTHONPATH=/app/src:/app/packages/sid_schemas/src:/app/packages/sid_common/src

# Run the service
CMD ["python", "-m", "truth_validation.main"]
