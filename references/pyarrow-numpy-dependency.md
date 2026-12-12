# PyArrow NumPy 2.0+ Dependency Conflict

## Problem

When deploying Python Streamlit/Analytical dashboards with pyarrow to Portainer, you may encounter:

```
ImportError: pyarrow requires NumPy 2.0 or newer, found 1.26.4
```

This happens because:
- Modern pyarrow versions require numpy>=2.0
- Python 3.11+ images often come with numpy 1.x
- Installing pyarrow after numpy 1.x fails

## Solution

**Option 1: Install in correct order (recommended)**
```yaml
command: >
  sh -c "pip install --quiet numpy>=2.0.0 pyarrow==15.0.0 && streamlit run app.py"
```

**Option 2: Pin both versions**
```yaml
command: >
  sh -c "pip install numpy==2.0.3 pyarrow==15.0.0 streamlit==1.28.1 pandas==2.1.4 && streamlit run app.py"
```

**Option 3: Use pip constraints file**
```
# constraints.txt
numpy>=2.0.0,<3.0.0
pyarrow>=15.0.0
```

```yaml
command: >
  sh -c "pip install --constraint constraints.txt streamlit pandas && streamlit run app.py"
```

## Streamlit Dashboard Deployment Template

```yaml
version: '3.8'
services:
  dashboard:
    image: python:3.11-slim
    ports:
      - "8502:8501"  # User preference: 8502
    command: >
      sh -c "pip install --quiet numpy>=2.0.0 streamlit plotly pandas pyarrow &&
             streamlit run dashboard.py --server.port=8501 --server.address=0.0.0.0 --server.headless=true"
    volumes:
      - ./app:/app
    working_dir: /app
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8501"]
      interval: 60s
      timeout: 15s
     Retries: 3
start_period: 60s
```

## Related Issues

- Container keeps restarting due to dependency errors
- Image build fails at pip install stage
- Streamlit app crashes on startup due to import errors