FROM python:3.11-slim

WORKDIR /app

# Runtime libraries only (WeasyPrint needs Pango; wheels cover the rest). The -dev
# packages are deliberately not installed: they pull in compilers' headers, glib dev
# files and a system Python that only add vulnerable packages to the image.
# dist-upgrade picks up Debian security fixes released since the base image was built.
RUN apt-get update \
    && apt-get -y dist-upgrade \
    && apt-get install -y --no-install-recommends \
        sqlite3 \
        libpango-1.0-0 \
        libpangoft2-1.0-0 \
        libcairo2 \
        fonts-dejavu \
        fonts-liberation \
    && apt-get autoremove -y \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first (separate layer for better caching)
COPY requirements.txt .

# Install Python dependencies (cached unless requirements.txt changes)
# Newer pip/setuptools/wheel than the base image ships
RUN pip install --no-cache-dir --upgrade pip setuptools wheel \
    && pip install --no-cache-dir -r requirements.txt

# Copy application files
COPY . .

# Ensure runtime directories exist (static asset dirs are already in repo)
RUN mkdir -p instance static/custom/font static/custom/theme

# Set environment variables
ENV FLASK_APP=app.py
ENV PYTHONUNBUFFERED=1

# Expose port
EXPOSE 5000

# Make startup scripts executable
RUN chmod +x startup/start.sh startup/docker.sh

# Run the application via startup script
CMD ["./startup/docker.sh"]
