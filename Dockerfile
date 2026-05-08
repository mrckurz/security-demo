# INTENTIONALLY INSECURE -- security demo for trivy / grype scanning
# DO NOT USE IN PRODUCTION

# Old base image with many known CVEs
FROM python:3.9-alpine3.13

LABEL maintainer="marc.kurz@fh-hagenberg.at"

# Hard-coded secret -- caught by trivy filesystem secret scan
ENV API_TOKEN="ghp_FAKE_token_for_demo_AAAAAAAAAAAAAAAAAA"

WORKDIR /usr/src/app

# Install python deps with pinned vulnerable versions
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy app
COPY app.py .
COPY templates/ ./templates/

EXPOSE 5001

# Runs as root -- trivy/dockle warning
CMD ["python", "app.py"]
