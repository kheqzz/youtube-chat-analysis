#!/usr/bin/env python3
"""
Alternative YouTube Chat Dashboard Deployment for Portainer
Using pre-built Docker images instead of building from source
"""

import os
import sys
import json
import time
import requests

# Suppress SSL warnings
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# Portainer configuration
PORTAINER_URL = "https://100.125.73.37:9443"
PORTAINER_ACCESS_TOKEN = os.getenv("PORTAINER_ACCESS_TOKEN", "")
ENDPOINT_ID = 3  # local Docker endpoint

# Stack configuration
STACK_NAME = "youtube-chat-dashboard-v4"
STACK_DESCRIPTION = "YouTube Live Chat Replay Dashboard with Streamlit (numpy>=2.0, port 8502)"

# Docker Compose content using volume mounts for code
DOCKER_COMPOSE_CONTENT = """version: '3.8'

services:
  youtube-chat-dashboard:
    image: python:3.11-slim
    container_name: youtube-chat-dashboard
    ports:
      - "8502:8502"
    environment:
      - PYTHONPATH=/app
    volumes:
      - /opt/data/youtube-chat-analysis:/app
    working_dir: /app
    command: >
      sh -c "pip install --upgrade pip && pip install numpy>=2.0.0 pyarrow>=15.0.0 streamlit==1.28.1 plotly==5.17.0 pandas==2.1.4 &&
             streamlit run dashboard.py --server.port=8502 --server.address=0.0.0.0"
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8502"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 60s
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
        elif method == "DELETE":
            response = requests.delete(url, headers=headers, verify=False)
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

def delete_existing_stack(stack_name):
    """Delete existing stack by name."""
    print(f"🗑️ Checking for existing stack '{stack_name}'...")
    
    # Get all stacks
    stacks = make_request("GET", f"{PORTAINER_URL}/api/stacks")
    if stacks is None:
        return False
    
    # Find and delete stack
    for stack in stacks:
        if stack.get("Name") == stack_name:
            stack_id = stack.get("Id")
            print(f"🗑️ Deleting stack {stack_id}...")
            
            response = make_request("DELETE", f"{PORTAINER_URL}/api/stacks/{stack_id}")
            if response is None:
                print(f"❌ Failed to delete stack {stack_id}")
                return False
            
            print(f"✅ Deleted stack {stack_id}")
            return True
    
    print(f"ℹ️ No existing stack '{stack_name}' found")
    return True

def create_stack():
    """Create new stack in Portainer."""
    print("🆕 Creating new stack with pre-built approach...")
    
    url = f"{PORTAINER_URL}/api/stacks/create/standalone/string?endpointId={ENDPOINT_ID}"
    
    data = {
        "name": STACK_NAME,
        "stackFileContent": DOCKER_COMPOSE_CONTENT,
        "env": []
    }
    
    response = make_request("POST", url, data)
    if response is None:
        return None
    
    print("✅ Stack creation initiated")
    return response

def check_container_status():
    """Check if container is running."""
    print("🔍 Checking container status...")
    
    url = f"{PORTAINER_URL}/api/endpoints/{ENDPOINT_ID}/docker/containers/json?all=1"
    containers = make_request("GET", url)
    
    if containers is None:
        print("⚠️ Failed to get containers")
        return None
    
    for container in containers:
        names = container.get("Names", [])
        if names and "/youtube-chat-dashboard" in names[0]:
            return container
    
    return None

def main():
    """Main deployment function."""
    print("🚀 Alternative Deployment: YouTube Chat Dashboard to Portainer")
    print(f"Portainer URL: {PORTAINER_URL}")
    print(f"Stack Name: {STACK_NAME}")
    print(f"Endpoint ID: {ENDPOINT_ID}")
    
    if not PORTAINER_ACCESS_TOKEN:
        print("❌ PORTAINER_ACCESS_TOKEN environment variable not set")
        sys.exit(1)
    
    # Delete any existing stack with same name
    delete_existing_stack(STACK_NAME)
    
    # Create new stack
    response = create_stack()
    if response is None:
        print("❌ Failed to create stack")
        sys.exit(1)
    
    stack_id = response.get("Id")
    if not stack_id:
        print("❌ Failed to get stack ID from response")
        sys.exit(1)
    
    print(f"📊 Stack created with ID: {stack_id}")
    
    # Wait and check container status multiple times
    max_attempts = 10
    for attempt in range(max_attempts):
        print(f"⏳ Waiting for container to start... (attempt {attempt + 1}/{max_attempts})")
        time.sleep(15)
        
        container = check_container_status()
        if container:
            state = container.get("State", "unknown")
            status = container.get("Status", "unknown")
            
            print(f"📦 Container found! State: {state}, Status: {status}")
            
            if state == "running":
                print("✅ Dashboard is running!")
                print("🌐 Access at: http://<server-ip>:8501")
                print("   Dashboard features:")
                print("   - Dataset overview and statistics")
                print("   - Message analysis and visualization")
                print("   - Temporal analysis and trends")
                print("   - Event type analysis")
                print("   - Data validation reports")
                break
            else:
                print(f"⚠️ Container state: {state}, waiting...")
        else:
            print("⏳ Container not found yet, waiting...")
    
    if not container:
        print("⚠️ Container not found after waiting. Please check Portainer UI for details.")
    
    print("\n🎉 Deployment completed!")
    print(f"\n📋 Next steps:")
    print(f"1. Access dashboard at: http://<server-ip>:8501")
    print(f"2. Check logs in Portainer UI if needed")
    print(f"3. Run the scraper pipeline to collect data")
    print(f"4. Load data files into dashboard for analysis")

if __name__ == "__main__":
    main()