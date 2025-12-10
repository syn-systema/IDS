FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    g++ \
    && rm -rf /var/lib/apt/lists/*

# Copy shared packages first (for caching)
COPY packages/ /app/packages/

# Install shared packages
RUN pip install --no-cache-dir \
    /app/packages/sid_schemas \
    /app/packages/sid_common

# Copy service requirements and install
COPY services/preprocessing/pyproject.toml /app/
RUN pip install --no-cache-dir -e .

# Download spaCy model
RUN python -m spacy download en_core_web_sm

# Copy service source code
COPY services/preprocessing/src /app/src

# Set Python path
ENV PYTHONPATH=/app/src:/app/packages/sid_schemas/src:/app/packages/sid_common/src

# Run the service
CMD ["python", "-m", "preprocessing.main"]
