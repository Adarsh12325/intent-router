# Dockerfile

FROM python:3.11-slim

# Set work directory
WORKDIR /app

# Install OS deps (optional but useful)
RUN apt-get update && apt-get install -y --no-install-recommends \
    && rm -rf /var/lib/apt/lists/*

# Copy python files
COPY app ./app
COPY requirements.txt .
COPY route_log.jsonl .
COPY .env.example .

# Install Python deps
RUN pip install --no-cache-dir -r requirements.txt

# Runtime env vars
ENV PYTHONUNBUFFERED=1

# By default we will run the CLI app
CMD ["python", "-m", "app.main"]
