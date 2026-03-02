#!/bin/bash
# Docker run script for Corn-Grand-Model (Linux/Mac/Git Bash)

set -e

echo "========================================="
echo "Corn-Grand-Model - Docker Run"
echo "========================================="
echo ""

# Check if Docker is installed
if ! command -v docker &> /dev/null; then
    echo "Error: Docker is not installed."
    echo "Please install Docker from https://www.docker.com/get-started"
    exit 1
fi

# Check if docker-compose is installed
if ! command -v docker-compose &> /dev/null; then
    # Newer Docker installs expose Compose as a docker plugin.
    echo "Warning: docker-compose not found. Using 'docker compose' instead."
    COMPOSE_CMD="docker compose"
else
    COMPOSE_CMD="docker-compose"
fi

# Check if .env exists
if [ ! -f ".env" ]; then
    echo "[1/4] Creating .env from .env.example..."
    cp .env.example .env
    echo "Please edit .env file with your configuration if needed."
else
    echo "[1/4] .env file found."
fi
echo ""

# Create data directory
echo "[2/4] Ensuring data directory exists..."
mkdir -p data
echo ""

# Build Docker image
echo "[3/4] Building Docker image..."
$COMPOSE_CMD build
echo ""

# Start containers
echo "[4/4] Starting containers..."
$COMPOSE_CMD up -d
echo ""

echo "========================================="
echo "Corn-Grand-Model is running!"
echo "========================================="
echo ""
echo "Access the UI at: http://localhost:8501"
echo "API documentation: http://localhost:8000/docs"
echo ""
echo "Useful commands:"
echo "  View logs (all):      $COMPOSE_CMD logs -f"
echo "  View logs (API):      $COMPOSE_CMD logs -f corn-grand-model-api"
echo "  View logs (UI):       $COMPOSE_CMD logs -f corn-grand-model-ui"
echo "  Stop:                 $COMPOSE_CMD down"
echo "  Restart (API):        $COMPOSE_CMD restart corn-grand-model-api"
echo "  Restart (UI):         $COMPOSE_CMD restart corn-grand-model-ui"
echo "  Status:               $COMPOSE_CMD ps"
echo ""
