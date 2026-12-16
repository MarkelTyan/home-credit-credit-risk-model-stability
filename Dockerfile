# 1. Start from the official Python 3.12 image, "slim" = minimal Debian Linux
FROM python:3.12-slim

# 2. Python settings for containers
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# 3. System library LightGBM needs (missing from slim images)
RUN apt-get update \
 && apt-get install -y --no-install-recommends libgomp1 \
 && rm -rf /var/lib/apt/lists/*

# 4. Working folder inside the container
WORKDIR /app

# 5. Install Python packages
COPY requirements.txt .
RUN pip install -r requirements.txt

# 6. Default command; the code itself is NOT copied in
CMD ["python"]