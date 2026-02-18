# Use the official Python 3.11 image as the base image
ARG REGISTRY
FROM ${REGISTRY}/midas_base_images_python:3.12-slim AS base

ENV DOCKER_BUILDKIT = 1

# Copy the application code to the container
COPY ./app/ /app

# Set the working directory inside the container
WORKDIR /app
FROM base AS final

COPY app/requirements.txt .

# Install Python dependencies
RUN pip install --trusted-host pypi.python.org --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt


RUN apt-get update && \
    apt-get upgrade -y && \
    apt-get clean && \
    rm -rf /var/lib/apt/lists/*


# Expose the port your app runs on (change if different)
EXPOSE 5001

# Run the FastAPI application using uvicorn server
CMD ["uvicorn", "appmain:app", "--host", "0.0.0.0", "--port", "5001","--workers", "6"]

