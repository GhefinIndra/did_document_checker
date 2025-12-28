# Use an official Python runtime as a parent image
FROM python:3.9-slim

# Set the working directory in the container
WORKDIR /app

# Copy the pyproject.toml and optionally poetry.lock files
COPY pyproject.toml .

# Install system dependencies needed for Python packages
RUN apt-get update && apt-get install -y \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Install uv package manager
RUN pip install --no-cache-dir uv

# Install Python dependencies using uv from pyproject.toml
RUN uv pip install --system --no-cache streamlit requests python-dotenv

# Copy the application files
COPY streamlit_api_tester.py .

# Make port 8501 available to the world outside this container
EXPOSE 8501

# Define environment variable for Streamlit
ENV STREAMLIT_SERVER_HEADLESS=true
ENV STREAMLIT_BROWSER_GATHER_USAGE_STATS=false

# Run streamlit_api_tester.py when the container launches
CMD ["streamlit", "run", "streamlit_api_tester.py", "--server.port=8501", "--server.address=0.0.0.0"]