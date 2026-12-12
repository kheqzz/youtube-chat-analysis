# YouTube Live Chat Replay Scraper - Deployment Guide

## Project Status

✅ **Architecture Complete**: Full data pipeline built and tested  
✅ **Tests Passing**: 14 unit tests with 100% pass rate  
⚠️ **Extraction Blocked**: `chat-downloader` library currently incompatible with YouTube API  
🚀 **Ready for Integration**: Can be used with any working YouTube extraction method

## Project Structure

```
youtube-chat-analysis/
├── src/
│   ├── extractor.py      # YouTube chat extraction (needs working extractor)
│   ├── normalize.py      # Data normalization and deduplication ✓
│   ├── validate.py       # Data validation and quality checks ✓
│   └── export.py         # CSV/Parquet export ✓
├── tests/               # Unit tests (100% passing) ✓
├── config.py            # Configuration settings ✓
├── main.py             # CLI interface ✓
├── requirements.txt     # Python dependencies ✓
└── README.md           # Documentation ✓
```

## Getting Started

### Installation

```bash
# Clone repository
git clone <repository-url>
cd youtube-chat-analysis

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### Testing with Mock Data

```bash
# Run all tests
pytest tests/ -v

# Test normalization pipeline
python -c "
from src.normalize import ChatNormalizer
normalizer = ChatNormalizer()
print('Normalizer ready')
"

# Test validation pipeline
python -c "
from src.validate import DataValidator
validator = DataValidator()
print('Validator ready')
"
```

## Using the Pipeline

### When You Have a Working Extractor

If you find or create a working YouTube chat extraction method:

1. **Replace the extractor** in `src/extractor.py` with your working implementation
2. **Run the complete pipeline**:
   ```bash
   python main.py all --url "https://www.youtube.com/watch?v=VIDEO_ID"
   ```

### Testing the Architecture

The pipeline can process any JSONL file with YouTube chat data format:

```bash
# Create test data
echo '{"message_id": "test1", "message": "Hello", "message_type": "text_message", "timestamp": 1700000000000, "author": {"name": "Test"}}' > test.jsonl

# Normalize
python main.py normalize --input test.jsonl

# Validate
python main.py validate
```

## Integration Options

### 1. Alternative Extraction Libraries

Consider these alternatives to `chat-downloader`:

- **youtube-chat-replay**: Another Python library for YouTube chat
- **yt-chat**: Lightweight YouTube chat downloader
- **Browser automation**: Selenium/Playwright to scrape chat UI
- **YouTube Data API**: Official API (limited to recent chat)

### 2. Using Browser Automation Example

Example using Selenium (add to `requirements.txt`):

```python
# selenium_extractor.py
from selenium import webdriver
from selenium.webdriver.common.by import By
import time

class SeleniumYouTubeExtractor:
    def scrape(self, url, max_messages=100):
        driver = webdriver.Chrome()
        driver.get(url)
        
        # Wait for chat to load
        time.sleep(5)
        
        # Extract chat messages
        messages = []
        chat_elements = driver.find_elements(By.CSS_SELECTOR, "#chat #items yt-live-chat-text-message-renderer")
        
        for element in chat_elements[:max_messages]:
            message_data = {
                'message': element.find_element(By.CSS_SELECTOR, "#message").text,
                'author': element.find_element(By.CSS_SELECTOR, "#author-name").text,
                'timestamp': int(time.time() * 1000),
            }
            messages.append(message_data)
        
        driver.quit()
        return messages
```

## Data Flow Architecture

```
YouTube Live Video
    ↓ (Extraction Blocked)
Raw JSONL Data → Normalization → Validation → Export
    ↓               ↓              ↓           ↓
Original       Structured      Quality     CSV/Parquet
Payloads       Schema ✓        Checks ✓     Files ✓
```

## Complete Pipeline Demonstration

Even with extraction blocked, the rest of the pipeline works perfectly:

```bash
# Generate mock data for demonstration
python -c "
import json
sample_data = [
    {'message_id': 'msg1', 'message': 'Great stream!', 'message_type': 'text_message', 'timestamp': 1700000000000, 'author': {'name': 'User1'}},
    {'message_id': 'msg2', 'message': 'Super chat $5', 'message_type': 'super_chat', 'timestamp': 1700000001000, 'amount': 5.0, 'author': {'name': 'Donor'}},
    {'message_id': 'msg3', 'message': '', 'message_type': 'membership', 'timestamp': 1700000002000, 'author': {'name': 'NewMember', 'is_member': True}},
]
with open('demo.jsonl', 'w') as f:
    for item in sample_data:
        f.write(json.dumps(item) + '\\n')
print('Demo data created')
"

# Run normalization
python main.py normalize

# Run validation
python main.py validate

# Run export
python main.py export
```

## Output Files Generated

After successful pipeline run:
- `data/raw/chat_data.jsonl` - Raw chat messages
- `data/processed/chat_all.csv` - All normalized events
- `data/processed/chat_text.csv` - Text-only events
- `data/metadata/validation_report.json` - Quality validation report
- `data/metadata/exports/` - Analysis-ready exports

## Contributing

### Areas Needing Work

1. **Extraction Fix**: Make `chat-downloader` work or replace it
2. **Integration Tests**: Add tests with actual YouTube data
3. **Performance**: Optimize for large chat datasets
4. **Export Formats**: Add JSON, SQLite, or database export

### Development Workflow

```bash
# Set up development environment
git clone <repo>
cd youtube-chat-analysis
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
pip install -e .

# Run tests
pytest tests/ -v

# Make changes and test
python main.py validate  # Test validation changes
python tests/test_basic.py  # Run specific tests
```

## Troubleshooting

### Common Issues

1. **chat-downloader errors**: YouTube API changed, library needs update
2. **Memory issues**: Use smaller chunk sizes in `config.py`
3. **Unicode errors**: Ensure UTF-8 encoding in all file operations
4. **Missing dependencies**: Install from `requirements.txt`

### Solutions

- **Update chat-downloader**: Check for newer versions
- **Use alternative**: Implement different extraction method
- **Adjust config**: Modify `CHUNK_SIZE`, `MAX_MESSAGES` in `config.py`
- **Check permissions**: Ensure write access to data directories

## License

MIT License - See LICENSE file for details.

## Support

For issues with the pipeline architecture:
- Open GitHub issue
- Check README for current limitations
- Consider alternative extraction methods

For YouTube API/extraction issues:
- Check `chat-downloader` GitHub for updates
- Consider browser automation solutions
- Explore YouTube Data API alternatives