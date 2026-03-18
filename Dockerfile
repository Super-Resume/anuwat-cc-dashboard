FROM python:3.11-slim

WORKDIR /app

# Copy requirements and install
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application files
COPY server_cloud.py .
COPY generate_dashboard.py .
COPY Renewal_Dashboard.html .

# Copy CSV files if present (optional, can upload via admin)
COPY *.csv ./

# Create data directory for persistent storage
RUN mkdir -p /app/data/csv_uploads

# Environment
ENV PORT=8080
ENV DATA_DIR=/app/data

EXPOSE 8080

CMD ["python3", "server_cloud.py"]
