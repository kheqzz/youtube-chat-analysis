# YouTube Live Chat Replay Scraper for Sentiment Analysis

A Python-based data collection pipeline to scrape all available messages and events from a single completed YouTube livestream using its Live Chat Replay feature.

## ⚠️ Current Status & Limitations

**Important Notice**: The `chat-downloader` library currently faces compatibility issues with YouTube's updated APIs. Based on testing, many YouTube videos (including live stream archives) return errors such as:

- `VideoUnplayable`
- `VideoUnavailable`  
- `ParsingError: Unable to parse initial video data`
- `NoChatReplay: Video does not have a chat replay`

**This pipeline is architecture-ready but requires a functional YouTube chat extraction library to work with actual videos.**

## Features (When Functional)

- **Complete Event Capture**: Normal messages, Super Chats, memberships, stickers, gifts, and engagement events
- **Immutable Raw Storage**: JSONL format preserving original payloads
- **Normalized Datasets**: CSV and Parquet exports with consistent schema
- **Data Validation**: Integrity checks and validation reports
- **Fault Tolerance**: Safe resume and checkpointing
- **EDA Ready**: Pre-processed datasets for exploratory analysis

## Project Structure

```
youtube-chat-analysis/
├── data/                    # Data storage
│   ├── raw/                # Raw JSONL files
│   ├── processed/          # Normalized CSV/Parquet datasets  
│   └── metadata/           # Video metadata and extraction logs
├── src/                    # Source code
│   ├── extractor.py       # YouTube chat extraction
│   ├── normalize.py       # Data normalization and deduplication
│   ├── validate.py        # Data validation and quality checks
│   └── export.py          # CSV/Parquet export
├── tests/                  # Unit and integration tests
├── config.py              # Configuration settings
├── main.py               # Command-line interface
├── requirements.txt       # Python dependencies
└── README.md             # This file
```

## Installation

```bash
# Clone repository
git clone <repository-url>
cd youtube-chat-analysis

# Create virtual environment (optional but recommended)
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

## Dependencies

- Python 3.11+
- chat-downloader>=0.2.8 (currently facing YouTube API compatibility issues)
- pandas>=2.0.0
- pyarrow>=15.0.0
- pytest>=7.0.0

## Usage (When Extraction Works)

### Basic Scraping

```bash
# Scrape a YouTube live chat replay (when chat-downloader is functional)
python main.py scrape --url "https://www.youtube.com/watch?v=VIDEO_ID"

# Or use the all-in-one command
python main.py all --url "https://www.youtube.com/watch?v=VIDEO_ID"
```

### Data Processing (Works with Mock Data)

```bash
# Normalize test data
python main.py normalize

# Validate data quality  
python main.py validate

# Export to different formats
python main.py export
```

### Complete Pipeline

```bash
# Run complete pipeline: scrape → normalize → validate
python main.py all --url "https://www.youtube.com/watch?v=VIDEO_ID"
```

## Testing with Mock Data

Since YouTube extraction is currently problematic, the project includes comprehensive unit tests with mock data:

```bash
# Run all tests
pytest tests/ -v

# Test specific components
pytest tests/test_basic.py::TestChatNormalizer -v
pytest tests/test_basic.py::TestDataValidator -v
```

## Data Schema

### Raw JSONL Format
Each line contains the original chat event JSON payload from YouTube.

### Normalized Schema (chat_all.csv/.parquet)

| Field | Type | Description |
|-------|------|-------------|
| `message_id` | string | Unique event identifier |
| `message` | string | Original message text |
| `message_type` | string | Event category (text, superchat, membership, etc.) |
| `timestamp` | int64 | Unix timestamp (milliseconds) |
| `time_in_seconds` | float64 | Video playback timestamp |
| `author_id` | string | Author identifier |
| `author_name` | string | Display name |
| `author_badges` | string | JSON string of author badges |
| `amount` | float64 | Paid message amount (if applicable) |
| `currency` | string | Currency code (if applicable) |
| `raw` | string | Original JSON payload |

### Text-Only Dataset (chat_text.csv/.parquet)
Subset of `chat_all` containing events with meaningful textual content.

## Supported Event Types (When Functional)

- **Normal text messages**
- **Super Chats** (paid messages)
- **Super Stickers** (paid stickers)
- **Membership events**
- **Membership milestone messages**
- **Gift memberships**
- **Viewer engagement events**
- **Other chat-related events**

## Data Validation

The pipeline performs automatic validation checks:

- ✅ Missing message IDs
- ✅ Duplicate event IDs
- ✅ Invalid timestamps
- ✅ Missing required fields
- ✅ Chronological consistency
- ✅ Unicode and emoji preservation
- ✅ Event count consistency

A validation report is generated after extraction.

## Current Issues & Workarounds

### Known Issues

1. **YouTube API Changes**: YouTube frequently changes its internal APIs, breaking chat extraction tools
2. **chat-downloader Compatibility**: Version 0.2.8 fails to parse many video pages
3. **Replay Availability**: Requires specific video permissions and chat replay enabled
4. **Region Restrictions**: Some videos are region-locked

### Potential Workarounds

1. **Alternative Libraries**: Consider `youtube-chat-replay`, `yt-chat`, or direct API calls
2. **Browser Automation**: Use Selenium or Playwright to scrape chat through browser
3. **YouTube Data API**: Official API (limited to recent chat, requires OAuth)
4. **Third-party Services**: Paid services that provide YouTube chat data

## Development

### Running Tests
```bash
pytest tests/ -v
```

### Adding Alternative Extractor
To integrate a different extraction method:

1. Create a new extractor class in `src/extractor_alternative.py`
2. Implement the same interface as `YouTubeChatExtractor`
3. Update `main.py` to support the new extractor
4. Add configuration options in `config.py`

### Code Style
```bash
# Format code (if black/isort configured)
black src/ tests/
isort src/ tests/
```

## Architecture Overview

The pipeline follows a robust ETL (Extract, Transform, Load) pattern:

1. **Extract**: Raw JSONL from YouTube (currently blocked)
2. **Transform**: Normalize, deduplicate, validate
3. **Load**: Export to CSV, Parquet, and analysis formats

All components are modular and can be replaced individually.

## Ethical Considerations

- Only scrape publicly accessible content
- Respect YouTube's Terms of Service
- Do not use for spam or harassment
- Anonymize user data in publications
- Use responsibly for research purposes

## License

MIT License - See LICENSE file for details.

## Acknowledgments

- [chat-downloader](https://github.com/xenova/chat-downloader) for the extraction framework (currently facing compatibility issues)
- YouTube Data API for providing access to public content
- Open-source community for testing and bug reports

## Contributing

Contributions are welcome! Areas needing attention:

1. **Extraction Fix**: Make chat-downloader work with current YouTube
2. **Alternative Extractor**: Implement working extraction method
3. **Testing**: Add integration tests with working videos
4. **Documentation**: Update with working examples

Please open an issue to discuss any changes before submitting a pull request.