#!/bin/bash

# YouTube Chat Dashboard Deployment Script for Portainer
# Based on self-hosted-deployment skill

set -e

# Portainer configuration
PORTAINER_URL="https://100.125.73.37:9443"
PORTAINER_ACCESS_TOKEN="${PORTAINER_ACCESS_TOKEN}"
ENDPOINT_ID=3  # local Docker endpoint

# Stack configuration
STACK_NAME="youtube-chat-dashboard"
STACK_DESCRIPTION="YouTube Live Chat Replay Dashboard with Streamlit"

# Docker Compose content
DOCKER_COMPOSE_CONTENT=$(cat << 'EOF'
version: '3.8'

services:
  youtube-chat-dashboard:
    build: .
    container_name: youtube-chat-dashboard
    ports:
      - "8501:8501"
    environment:
      - PYTHONPATH=/app
      - STREAMLIT_SERVER_PORT=8501
      - STREAMLIT_SERVER_ADDRESS=0.0.0.0
      - STREAMLIT_BROWSER_GATHER_USAGE_STATS=false
    volumes:
      - ./data:/app/data
      - ./config.py:/app/config.py
      - ./src:/app/src
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8501"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 40s
    networks:
      - youtube-chat-network

networks:
  youtube-chat-network:
    driver: bridge
EOF
)

echo "🚀 Deploying YouTube Chat Dashboard to Portainer..."
echo "Portainer URL: $PORTAINER_URL"
echo "Stack Name: $STACK_NAME"
echo "Endpoint ID: $ENDPOINT_ID"

# Check if stack already exists
echo "🔍 Checking for existing stack..."
EXISTING_STACKS=$(curl -s -X GET "$PORTAINER_URL/api/stacks" \
  -H "X-Api-Key: $PORTAINER_ACCESS_TOKEN" \
  --insecure)

# Find stack ID if exists
STACK_ID=$(echo "$EXISTING_STACKS" | jq -r ".[] | select(.Name == \"$STACK_NAME\") | .Id // empty")

if [ -n "$STACK_ID" ]; then
  echo "📝 Updating existing stack (ID: $STACK_ID)..."
  
  # Update stack
  RESPONSE=$(curl -s -X PUT "$PORTAINER_URL/api/stacks/$STACK_ID?endpointId=$ENDPOINT_ID" \
    -H "X-Api-Key: $PORTAINER_ACCESS_TOKEN" \
    -H "Content-Type: application/json" \
    --insecure \
    -d "$(jq -n \
      --arg stackFileContent "$DOCKER_COMPOSE_CONTENT" \
      --argjson prune true \
      --argjson repullImage true \
      '{
        stackFileContent: $stackFileContent,
        prune: $prune,
        repullImage: $repullImage,
        env: []
      }')")
  
  echo "✅ Stack update response:"
  echo "$RESPONSE" | jq .
  
else
  echo "🆕 Creating new stack..."
  
  # Create new stack
  RESPONSE=$(curl -s -X POST "$PORTAINER_URL/api/stacks/create/standalone/string?endpointId=$ENDPOINT_ID" \
    -H "X-Api-Key: $PORTAINER_ACCESS_TOKEN" \
    -H "Content-Type: application/json" \
    --insecure \
    -d "$(jq -n \
      --arg name "$STACK_NAME" \
      --arg stackFileContent "$DOCKER_COMPOSE_CONTENT" \
      --argjson env "[]" \
      '{
        name: $name,
        stackFileContent: $stackFileContent,
        env: $env
      }')")
  
  echo "✅ Stack creation response:"
  echo "$RESPONSE" | jq .
  
  STACK_ID=$(echo "$RESPONSE" | jq -r '.Id // empty')
fi

if [ -n "$STACK_ID" ]; then
  echo "📊 Stack deployed successfully with ID: $STACK_ID"
  
  # Wait for container to start
  echo "⏳ Waiting for container to start..."
  sleep 10
  
  # Check container status
  echo "🔍 Checking container status..."
  CONTAINERS=$(curl -s -X GET "$PORTAINER_URL/api/endpoints/$ENDPOINT_ID/docker/containers/json?all=1" \
    -H "X-Api-Key: $PORTAINER_ACCESS_TOKEN" \
    --insecure)
  
  OUR_CONTAINER=$(echo "$CONTAINERS" | jq -r ".[] | select(.Names[0] == \"/youtube-chat-dashboard\")")
  
  if [ -n "$OUR_CONTAINER" ]; then
    CONTAINER_ID=$(echo "$OUR_CONTAINER" | jq -r '.Id')
    STATE=$(echo "$OUR_CONTAINER" | jq -r '.State')
    STATUS=$(echo "$OUR_CONTAINER" | jq -r '.Status')
    
    echo "📦 Container Status:"
    echo "  ID: $CONTAINER_ID"
    echo "  State: $STATE"
    echo "  Status: $STATUS"
    
    if [ "$STATE" = "running" ]; then
      echo "✅ Dashboard is running!"
      echo "🌐 Access at: http://$(hostname -I | awk '{print $1}'):8501"
      echo "   or: http://localhost:8501"
    else
      echo "⚠️ Container is not running. State: $STATE"
      echo "Check logs with:"
      echo "  curl -X GET \"$PORTAINER_URL/api/endpoints/$ENDPOINT_ID/docker/containers/$CONTAINER_ID/logs?stdout=1&stderr=1\" \\"
      echo "    -H \"X-Api-Key: \$PORTAINER_ACCESS_TOKEN\" --insecure"
    fi
  else
    echo "⚠️ Container not found yet. It may still be starting."
  fi
  
else
  echo "❌ Failed to get stack ID from response"
  exit 1
fi

echo "🎉 Deployment script completed!"