#!/usr/bin/env python3
import requests
import urllib3
import json
import os

urllib3.disable_warnings()

PORTAINER_URL = "https://100.125.73.37:9443"
TOKEN = os.getenv("PORTAINER_ACCESS_TOKEN")
ENDPOINT_ID = 3

headers = {"X-Api-Key": TOKEN}

# Delete old stacks
for stack_id in [122]:  # Current stack ID
    try:
        r = requests.delete(f"{PORTAINER_URL}/api/stacks/{stack_id}", headers=headers, verify=False)
        print(f"Deleted stack {stack_id}: {r.status_code}")
    except Exception as e:
        print(f"Stack {stack_id} issue: {e}")

import time
time.sleep(2)

# Read docker-compose.yml
with open('docker-compose.yml') as f:
    compose = f.read()

# Create new stack with prune=true
r = requests.post(
    f"{PORTAINER_URL}/api/stacks/create/standalone/string?endpointId={ENDPOINT_ID}",
    headers=headers,
    json={"name": "youtube-chat-analysis", "stackFileContent": compose, "env": [], "prune": True, "repullImage": True},
    verify=False
)
print(f"New stack creation: {r.status_code}")
if r.status_code == 200:
    print("✅ Stack deployed with rebuilt Docker image")
else:
    print(f"Response: {r.text[:500]}")