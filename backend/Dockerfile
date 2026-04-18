# Use an official Python runtime as a parent image
FROM python:3.10-slim

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE 1
ENV PYTHONUNBUFFERED 1
ENV PYTHONUTF8 1

# Install system dependencies required for psycopg2 and other packages
RUN apt-get update && apt-get install -y \
    build-essential \
    libpq-dev \
    gcc \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Set the working directory in the container
WORKDIR /app

# Copy requirement first to leverage Docker cache
COPY backend/requirements.txt /app/backend/

# Install Python dependencies
RUN pip install --upgrade pip
RUN pip install --no-cache-dir -r /app/backend/requirements.txt

# The code will be mounted as a volume so you don't need to rebuild
# the container every time you change a Python file.
# The entrypoint launches main.py which starts FastAPI and start_system.py

# Switch working directory to backend
WORKDIR /app/backend

# Run main.py on standard ports
CMD ["python", "main.py"]
