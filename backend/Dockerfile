# Backend Dockerfile
FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libpq-dev \
    curl \
    texlive-latex-base \
    texlive-latex-extra \
    texlive-fonts-recommended \
    texlive-fonts-extra \
    texlive-xetex \
    texlive-luatex \
    fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy alembic configuration
COPY backend/alembic.ini ./alembic.ini
COPY backend/alembic ./alembic

# Copy application code
COPY backend/app ./app

# Copy tools package (required for AI integration, document generation, fetch_page, verify_pdf)
COPY tools ./tools

# Copy LaTeX templates (cover.cls and fonts for cover letter generation)
COPY cover_letters ./cover_letters

# Create upload directory
RUN mkdir -p /app/uploads/resumes /app/uploads/generated

# Expose port
EXPOSE 8000

# Run with uvicorn
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]