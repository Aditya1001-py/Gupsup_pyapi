# === Builder stage ===
FROM python:3.12-slim AS builder

WORKDIR /build

# Install build dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
  build-essential \
  libffi-dev \
  libssl-dev \
  bash \
  dos2unix \
  curl \
  && apt-get clean && rm -rf /var/lib/apt/lists/*

# Create virtual environment
RUN python -m venv /venv
ENV PATH="/venv/bin:$PATH"

# Install Python dependencies
COPY ./requirements.txt .
RUN pip install --no-cache-dir --upgrade pip \
  && pip install --no-cache-dir -r requirements.txt

# Copy source files
COPY ./app /build/app
COPY .env /build/.env

# Load env vars from .env and run app.main using bash
RUN bash -c "set -o allexport && source /build/.env && python -m app.main && set +o allexport"
RUN rm /build/.env


# === Runtime stage ===
FROM python:3.12-slim

WORKDIR /code

# Environment variables
ENV PYTHONUNBUFFERED=1 \
    PYTHONPATH=/code \
    PATH="/venv/bin:$PATH"

# Install runtime dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
  libffi-dev \
  libssl-dev \
  bash \
  dos2unix \
  curl \
  && apt-get clean && rm -rf /var/lib/apt/lists/*

# Copy virtual environment and app from builder
COPY --from=builder /venv /venv
COPY --from=builder /build/app /code/app
COPY ./start.sh /code/start.sh

# Fix script line endings and permissions
RUN dos2unix /code/start.sh && chmod +x /code/start.sh

# Expose application ports
EXPOSE 8000
EXPOSE 5555

# Start the app
CMD ["bash", "-c", "/code/start.sh"]
