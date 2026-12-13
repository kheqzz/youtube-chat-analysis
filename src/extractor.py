"""
YouTube Live Chat Replay Extractor

Main module for extracting chat messages from YouTube live replay.
Uses chat-downloader library to fetch messages and events.
"""

import json
import logging
import time
import os
from pathlib import Path
from typing import Dict, Any, Optional, Iterator
import chat_downloader

from config import (
    RAW_DATA_FILE,
    MAX_MESSAGES,
    RETRY_TIMEOUT,
    MAX_ATTEMPTS,
    INACTIVITY_TIMEOUT,
    BUFFER_SIZE,
    METADATA_FILE,
    EXTRACTION_LOG_FILE,
)

logger = logging.getLogger(__name__)


class YouTubeChatExtractor:
    """Extract chat messages from YouTube live replay."""
    
    def __init__(self, cookies_file: Optional[str] = None):
        # Support session cookies from a Netscape cookie file
        self.cookies_file = cookies_file
        self.chat_downloader = self._create_chat_downloader(cookies_file)
        self.extraction_log = {
            "start_time": None,
            "end_time": None,
            "status": "not_started",
            "video_url": None,
            "total_messages": 0,
            "error": None,
            "cookies_used": bool(cookies_file),
        }
    
    def _create_chat_downloader(self, cookies_file: Optional[str] = None):
        """Create ChatDownloader instance with optional cookies."""
        if cookies_file and os.path.exists(cookies_file):
            # Parse Netscape cookie file
            import http.cookiejar
            import http.cookiejar as hc
            
            cookiejar = http.cookiejar.MozillaCookieJar()
            
            try:
                with open(cookies_file, 'r') as f:
                    cookiejar.load(f, 'utf-8')
                
                # Convert to dict for chat_downloader
                cookies_dict = {}
                for cookie in cookiejar:
                    cookies_dict[cookie.name] = cookie.value
                
                # Create with cookies
                return chat_downloader.ChatDownloader(cookies=cookies_dict)
            except Exception as e:
                logger.warning(f"Could not parse cookies file {cookies_file}: {e}")
                return chat_downloader.ChatDownloader()
        else:
            return chat_downloader.ChatDownloader()
    
    def scrape(
        self,
        url: str,
        output_file: Optional[Path] = None,
        max_messages: Optional[int] = None,
        resume: bool = False,
    ) -> Dict[str, Any]:
        """
        Scrape chat messages from YouTube live replay.
        
        Args:
            url: YouTube video URL
            output_file: Path to output JSONL file (default: config.RAW_DATA_FILE)
            max_messages: Maximum number of messages to extract (None for all)
            resume: Whether to resume from existing file
            
        Returns:
            Dictionary with extraction statistics
        """
        output_file = output_file or RAW_DATA_FILE
        max_messages = max_messages or MAX_MESSAGES
        
        self.extraction_log.update({
            "start_time": time.time(),
            "video_url": url,
            "status": "in_progress",
        })
        
        logger.info(f"Starting extraction for URL: {url}")
        logger.info(f"Output file: {output_file}")
        logger.info(f"Max messages: {max_messages}")
        
        # Check if file exists for resume
        start_position = 0
        if resume and output_file.exists():
            try:
                # Count existing lines
                with open(output_file, 'r', encoding='utf-8') as f:
                    start_position = sum(1 for _ in f)
                logger.info(f"Resuming from position: {start_position}")
            except Exception as e:
                logger.warning(f"Could not read existing file: {e}")
        
        # Prepare extraction options
        options = {
            "chat_type": "live",  # or 'archive' for replay
            "max_messages": max_messages,
            "retry_timeout": RETRY_TIMEOUT,
            "max_attempts": MAX_ATTEMPTS,
            "inactivity_timeout": INACTIVITY_TIMEOUT,
            "buffer_size": BUFFER_SIZE,
        }
        
        total_messages = 0
        error = None
        
        try:
            # Open output file for writing (append if resuming)
            mode = 'a' if resume and start_position > 0 else 'w'
            with open(output_file, mode, encoding='utf-8', buffering=BUFFER_SIZE) as f:
                # Get chat generator
                chat = self.chat_downloader.get_chat(url, **options)
                
                # Extract and write messages
                for message in chat:
                    total_messages += 1
                    
                    # Write as JSONL
                    json_line = json.dumps(message, ensure_ascii=False)
                    f.write(json_line + '\n')
                    
                    # Flush periodically
                    if total_messages % 1000 == 0:
                        f.flush()
                        logger.info(f"Extracted {total_messages} messages...")
                    
                    # Check if we've reached the limit
                    if max_messages and total_messages >= max_messages:
                        logger.info(f"Reached max messages limit: {max_messages}")
                        break
                
                f.flush()
            
            self.extraction_log.update({
                "end_time": time.time(),
                "status": "completed",
                "total_messages": total_messages,
            })
            
            logger.info(f"Extraction completed. Total messages: {total_messages}")
            
            # Save extraction log
            self._save_extraction_log()
            
            # Try to get and save video metadata
            self._save_video_metadata(url)
            
        except Exception as e:
            error = str(e)
            self.extraction_log.update({
                "end_time": time.time(),
                "status": "failed",
                "error": error,
                "total_messages": total_messages,
            })
            logger.error(f"Extraction failed: {error}")
            
            # Save partial log
            self._save_extraction_log()
            
            raise
        
        return {
            "total_messages": total_messages,
            "output_file": str(output_file),
            "status": self.extraction_log["status"],
            "duration_seconds": self.extraction_log["end_time"] - self.extraction_log["start_time"],
        }
    
    def _save_extraction_log(self) -> None:
        """Save extraction log to file."""
        try:
            with open(EXTRACTION_LOG_FILE, 'w', encoding='utf-8') as f:
                json.dump(self.extraction_log, f, indent=2, ensure_ascii=False)
            logger.debug(f"Extraction log saved to {EXTRACTION_LOG_FILE}")
        except Exception as e:
            logger.warning(f"Could not save extraction log: {e}")
    
    def _save_video_metadata(self, url: str) -> None:
        """Attempt to get and save video metadata."""
        try:
            # Try to get video info through the chat downloader
            # Note: chat-downloader doesn't have a direct metadata method
            # We'll save basic info from the extraction log
            metadata = {
                "url": url,
                "extraction_time": time.time(),
                "extraction_status": self.extraction_log["status"],
                "total_messages": self.extraction_log["total_messages"],
            }
            
            with open(METADATA_FILE, 'w', encoding='utf-8') as f:
                json.dump(metadata, f, indent=2, ensure_ascii=False)
            logger.debug(f"Video metadata saved to {METADATA_FILE}")
        except Exception as e:
            logger.warning(f"Could not save video metadata: {e}")
    
    def get_extraction_status(self) -> Dict[str, Any]:
        """Get current extraction status."""
        return self.extraction_log.copy()


if __name__ == "__main__":
    # Example usage
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: python extractor.py <youtube_url> [max_messages]")
        sys.exit(1)
    
    url = sys.argv[1]
    max_messages = int(sys.argv[2]) if len(sys.argv) > 2 else None
    
    # Configure logging
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )
    
    extractor = YouTubeChatExtractor()
    try:
        result = extractor.scrape(url, max_messages=max_messages)
        print(f"Extraction completed: {result}")
    except Exception as e:
        print(f"Extraction failed: {e}")
        sys.exit(1)