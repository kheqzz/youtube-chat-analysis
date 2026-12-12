#!/usr/bin/env python3
"""
YouTube Chat Dashboard Deployment Script for Portainer
Python version without jq dependency
"""

import os
import sys
import json
import time
import requests
from pathlib import Path

# Suppress SSL warnings
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# Portainer configuration
PORTAINER_URL = "https://100.125.73.37:9443"
PORTAINER_ACCESS_TOKEN = os.getenv("PORTAINER_ACCESS_TOKEN", "")
ENDPOINT_ID = 3  # local Docker endpoint

# Stack configuration
STACK_NAME = "youtube-chat-dashboard"
STACK_DESCRIPTION = "YouTube Live Chat Replay Dashboard with Streamlit"

# Docker Compose content
DOCKER_COMPOSE_CONTENT = """version: '3.8'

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
    driver: bridge"""

def make_request(method, url, data=None):
    """Make HTTP request to Portainer API."""
    headers = {
        "X-Api-Key": PORTAINER_ACCESS_TOKEN,
        "Content-Type": "application/json",
    }
    
    try:
        if method == "GET":
            response = requests.get(url, headers=headers, verify=False)
        elif method == "POST":
            response = requests.post(url, headers=headers, json=data, verify=False)
        elif method == "PUT":
            response = requests.put(url, headers=headers, json=data, verify=False)
        else:
            raise ValueError(f"Unsupported method: {method}")
        
        response.raise_for_status()
        return response.json() if response.text else {}
    
    except requests.exceptions.RequestException as e:
        print(f"❌ Request failed: {e}")
        if hasattr(e.response, 'text'):
            print(f"Response: {e.response.text}")
        return None
    except json.JSONDecodeError as e:
        print(f"❌ JSON decode error: {e}")
        return None

def get_existing_stacks():
    """Get existing stacks from Portainer."""
    url = f"{PORTAINER_URL}/api/stacks"
    return make_request("GET", url)

def create_new_stack():
    """Create new stack in Portainer."""
    url = f"{PORTAINER_URL}/api/stacks/create/standalone/string?endpointId={ENDPOINT_ID}"
    
    data = {
        "name": STACK_NAME,
        "stackFileContent": DOCKER_COMPOSE_CONTENT,
        "env": []
    }
    
    return make_request("POST", url, data)

def update_existing_stack(stack_id):
    """Update existing stack in Portainer."""
    url = f"{PORTAINER_URL}/api/stacks/{stack_id}?endpointId={ENDPOINT_ID}"
    
    data = {
        "stackFileContent": DOCKER_COMPOSE_CONTENT,
        "prune": True,
        "repullImage": True,
        "env": []
    }
    
    return make_request("PUT", url, data)

def get_containers():
    """Get containers from Portainer."""
    url = f"{PORTAINER_URL}/api/endpoints/{ENDPOINT_ID}/docker/containers/json?all=1"
    return make_request("GET", url)

def main():
    """Main deployment function."""
    print("🚀 Deploying YouTube Chat Dashboard to Portainer...")
    print(f"Portainer URL: {PORTAINER_URL}")
    print(f"Stack Name: {STACK_NAME}")
    print(f"Endpoint ID: {ENDPOINT_ID}")
    
    if not PORTAINER_ACCESS_TOKEN:
        print("❌ PORTAINER_ACCESS_TOKEN environment variable not set")
        sys.exit(1)
    
    # Check for existing stacks
    print("🔍 Checking for existing stack...")
    existing_stacks = get_existing_stacks()
    
    if existing_stacks is None:
        print("❌ Failed to get existing stacks")
        sys.exit(1)
    
    # Find our stack
    stack_id = None
    for stack in existing_stacks:
        if stack.get("Name") == STACK_NAME:
            stack_id = stack.get("Id")
            break
    
    if stack_id:
        print(f"📝 Updating existing stack (ID: {stack_id})...")
        response = update_existing_stack(stack_id)
        
        if response is None:
            print("❌ Failed to update stack")
            sys.exit(1)
        
        print("✅ Stack update successful")
        print(f"Response: {json.dumps(response, indent=2)}")
    
    else:
        print("🆕 Creating new stack...")
        response = create_new_stack()
        
        if response is None:
            print("❌ Failed to create stack")
            sys.exit(1)
        
        print("✅ Stack creation successful")
        print(f"Response: {json.dumps(response, indent=2)}")
        
        stack_id = response.get("Id")
    
    if not stack_id:
        print("❌ Failed to get stack ID from response")
        sys.exit(1)
    
    print(f"📊 Stack deployed successfully with ID: {stack_id}")
    
    # Wait for container to start
    print("⏳ Waiting for container to start...")
    time.sleep(15)
    
    # Check container status
    print("🔍 Checking container status...")
    containers = get_containers()
    
    if containers is None:
        print("⚠️ Failed to get containers")
        return
    
    our_container = None
    for container in containers:
        names = container.get("Names", [])
        if names and "/youtube-chat-dashboard" in names[0]:
            our_container = container
            break
    
    if our_container:
        container_id = our_container.get("Id", "")[:12]
        state = our_container.get("State", "unknown")
        status = our_container.get("Status", "unknown")
        
        print("📦 Container Status:")
        print(f"  ID: {container_id}")
        print(f"  State: {state}")
        print(f"  Status: {status}")
        
        if state == "running":
            print("✅ Dashboard is running!")
            # Try to get host IP
            try:
                import socket
                host_ip = socket.gethostbyname(socket.gethostname())
                print(f"🌐 Access at: http://{host_ip}:8501")
            except:
                print("🌐 Access at: http://localhost:8501")
                print("   or: http://<server-ip>:8501")
        else:
            print(f"⚠️ Container is not running. State: {state}")
            print("Check logs with:")
            print(f"  curl -X GET \"{PORTAINER_URL}/api/endpoints/{ENDPOINT_ID}/docker/containers/{container_id}/logs?stdout=1&stderr=1\" \\")
            print(f"    -H \"X-Api-Key: $PORTAINER_ACCESS_TOKEN\" --insecure")
    else:
        print("⚠️ Container not found yet. It may still be starting.")
    
    print("🎉 Deployment script completed!")

if __name__ == "__main__":
    main()