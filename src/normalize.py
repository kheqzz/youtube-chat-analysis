"""
Data Normalization and Deduplication

Normalize raw chat data into structured format with consistent schema.
Handle missing values, deduplicate events, and create separate datasets.
"""

import json
import logging
import pandas as pd
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple
import hashlib
import time

from config import (
    RAW_DATA_FILE,
    ALL_EVENTS_CSV,
    ALL_EVENTS_PARQUET,
    TEXT_EVENTS_CSV,
    TEXT_EVENTS_PARQUET,
    NORMALIZED_SCHEMA,
    REQUIRED_FIELDS,
    TEXT_EVENT_TYPES,
    CSV_ENCODING,
    PARQUET_COMPRESSION,
    CHUNK_SIZE,
)

logger = logging.getLogger(__name__)


class ChatNormalizer:
    """Normalize and deduplicate chat data."""
    
    def __init__(self):
        self.schema = NORMALIZED_SCHEMA
        self.required_fields = REQUIRED_FIELDS
        self.text_event_types = TEXT_EVENT_TYPES
    
    def normalize(
        self,
        input_file: Optional[Path] = None,
        output_all: Optional[Path] = None,
        output_text: Optional[Path] = None,
        chunk_size: Optional[int] = None,
    ) -> Dict[str, Any]:
        """
        Normalize raw JSONL data into structured datasets.
        
        Args:
            input_file: Input JSONL file (default: config.RAW_DATA_FILE)
            output_all: Output CSV for all events (default: config.ALL_EVENTS_CSV)
            output_text: Output CSV for text events (default: config.TEXT_EVENTS_CSV)
            chunk_size: Number of rows per processing chunk
            
        Returns:
            Dictionary with normalization statistics
        """
        input_file = input_file or RAW_DATA_FILE
        output_all = output_all or ALL_EVENTS_CSV
        output_text = output_text or TEXT_EVENTS_CSV
        chunk_size = chunk_size or CHUNK_SIZE
        
        logger.info(f"Starting normalization from {input_file}")
        
        if not input_file.exists():
            raise FileNotFoundError(f"Input file not found: {input_file}")
        
        # Read and normalize data in chunks
        all_rows = []
        text_rows = []
        unique_ids = set()
        duplicates = 0
        
        try:
            with open(input_file, 'r', encoding='utf-8') as f:
                line_number = 0
                
                for line in f:
                    line_number += 1
                    
                    try:
                        # Parse JSON line
                        raw_data = json.loads(line.strip())
                        
                        # Normalize the data
                        normalized = self._normalize_row(raw_data, line_number)
                        
                        # Check for duplicates
                        message_id = normalized.get('message_id')
                        if message_id and message_id in unique_ids:
                            duplicates += 1
                            logger.debug(f"Duplicate message_id at line {line_number}: {message_id}")
                            continue
                        
                        if message_id:
                            unique_ids.add(message_id)
                        
                        # Add to all events
                        all_rows.append(normalized)
                        
                        # Check if it's a text event
                        if self._is_text_event(normalized):
                            text_rows.append(normalized)
                        
                        # Process in chunks
                        if len(all_rows) >= chunk_size:
                            self._write_chunk(
                                all_rows, text_rows, 
                                output_all, output_text,
                                is_first_chunk=(line_number <= chunk_size)
                            )
                            all_rows = []
                            text_rows = []
                    
                    except json.JSONDecodeError as e:
                        logger.warning(f"Invalid JSON at line {line_number}: {e}")
                        continue
                    except Exception as e:
                        logger.warning(f"Error processing line {line_number}: {e}")
                        continue
            
            # Write remaining rows
            if all_rows:
                self._write_chunk(
                    all_rows, text_rows, 
                    output_all, output_text,
                    is_first_chunk=False,
                    is_final_chunk=True
                )
            
            # Create Parquet files from CSV
            self._create_parquet_files(output_all, output_text)
            
            stats = {
                "total_rows": line_number,
                "normalized_rows": len(unique_ids),
                "duplicates_removed": duplicates,
                "text_rows": len(text_rows) if text_rows else self._count_rows(output_text),
                "output_files": {
                    "all_events_csv": str(output_all),
                    "all_events_parquet": str(ALL_EVENTS_PARQUET),
                    "text_events_csv": str(output_text),
                    "text_events_parquet": str(TEXT_EVENTS_PARQUET),
                },
            }
            
            logger.info(f"Normalization completed: {stats}")
            return stats
            
        except Exception as e:
            logger.error(f"Normalization failed: {e}")
            raise
    
    def _normalize_row(self, raw_data: Dict[str, Any], line_number: int) -> Dict[str, Any]:
        """Normalize a single raw data row."""
        normalized = {}
        
        # Extract message_id
        normalized['message_id'] = self._extract_message_id(raw_data)
        
        # Extract message text
        normalized['message'] = self._extract_message(raw_data)
        
        # Extract message type
        normalized['message_type'] = self._extract_message_type(raw_data)
        
        # Extract timestamps
        timestamp, time_in_seconds = self._extract_timestamps(raw_data)
        normalized['timestamp'] = timestamp
        normalized['time_in_seconds'] = time_in_seconds
        
        # Extract author info
        author_id, author_name = self._extract_author_info(raw_data)
        normalized['author_id'] = author_id
        normalized['author_name'] = author_name
        
        # Extract badges
        normalized['author_badges'] = self._extract_badges(raw_data)
        
        # Extract payment info
        amount, currency = self._extract_payment_info(raw_data)
        normalized['amount'] = amount
        normalized['currency'] = currency
        
        # Store raw data as JSON string
        normalized['raw'] = json.dumps(raw_data, ensure_ascii=False)
        
        return normalized
    
    def _extract_message_id(self, data: Dict[str, Any]) -> str:
        """Extract unique message identifier."""
        # Try various possible fields
        message_id = data.get('message_id') or data.get('id') or data.get('uid')
        
        if not message_id:
            # Generate hash as fallback
            content = json.dumps(data, sort_keys=True)
            message_id = hashlib.md5(content.encode()).hexdigest()
        
        return str(message_id)
    
    def _extract_message(self, data: Dict[str, Any]) -> str:
        """Extract message text."""
        message = data.get('message') or data.get('text') or data.get('body')
        
        if isinstance(message, dict):
            # Sometimes message is a dict with 'text' field
            message = message.get('text', '')
        
        return str(message) if message else ''
    
    def _extract_message_type(self, data: Dict[str, Any]) -> str:
        """Extract message type."""
        message_type = data.get('message_type') or data.get('type')
        
        if not message_type:
            # Infer from other fields
            if data.get('amount'):
                message_type = 'super_chat'
            else:
                # Safely check if author is a dict with is_member field
                author = data.get('author')
                if isinstance(author, dict) and author.get('is_member'):
                    message_type = 'membership'
                else:
                    message_type = 'text_message'
        
        return str(message_type)
    
    def _extract_timestamps(self, data: Dict[str, Any]) -> Tuple[int, float]:
        """Extract timestamp and time_in_seconds."""
        # Try to get timestamp (Unix milliseconds)
        timestamp = data.get('timestamp')
        
        if isinstance(timestamp, (int, float)):
            # Assume it's in milliseconds
            pass
        elif 'time_in_seconds' in data:
            # Convert from seconds to milliseconds
            timestamp = int(data['time_in_seconds'] * 1000)
        else:
            # Use current time as fallback
            timestamp = int(time.time() * 1000)
        
        # Get time_in_seconds
        time_in_seconds = data.get('time_in_seconds')
        if time_in_seconds is None and timestamp:
            # Convert from milliseconds to seconds
            time_in_seconds = timestamp / 1000.0
        
        return int(timestamp), float(time_in_seconds) if time_in_seconds is not None else 0.0
    
    def _extract_author_info(self, data: Dict[str, Any]) -> Tuple[str, str]:
        """Extract author ID and name."""
        author = data.get('author', {})
        
        if isinstance(author, dict):
            author_id = author.get('id') or author.get('channel_id')
            author_name = author.get('name') or author.get('display_name')
        else:
            author_id = ''
            author_name = str(author) if author else ''
        
        return str(author_id) if author_id else '', str(author_name) if author_name else ''
    
    def _extract_badges(self, data: Dict[str, Any]) -> str:
        """Extract author badges as JSON string."""
        author = data.get('author', {})
        
        if isinstance(author, dict):
            badges = author.get('badges') or author.get('author_badges')
        else:
            badges = data.get('badges')
        
        if badges:
            return json.dumps(badges, ensure_ascii=False)
        return ''
    
    def _extract_payment_info(self, data: Dict[str, Any]) -> Tuple[float, str]:
        """Extract payment amount and currency."""
        amount = data.get('amount')
        currency = data.get('currency') or data.get('currency_code')
        
        if amount:
            try:
                amount = float(amount)
            except (ValueError, TypeError):
                amount = 0.0
        else:
            amount = 0.0
        
        return amount, str(currency) if currency else ''
    
    def _is_text_event(self, normalized_data: Dict[str, Any]) -> bool:
        """Check if event should be included in text dataset."""
        message_type = normalized_data.get('message_type', '')
        message_text = normalized_data.get('message', '')
        
        # Check if it's a text event type
        if message_type in self.text_event_types:
            # Also ensure it has some text content
            return bool(message_text.strip())
        
        return False
    
    def _write_chunk(
        self,
        all_rows: List[Dict[str, Any]],
        text_rows: List[Dict[str, Any]],
        output_all: Path,
        output_text: Path,
        is_first_chunk: bool,
        is_final_chunk: bool = False,
    ) -> None:
        """Write a chunk of data to CSV files."""
        try:
            # Convert to DataFrames
            df_all = pd.DataFrame(all_rows)
            df_text = pd.DataFrame(text_rows) if text_rows else pd.DataFrame()
            
            # Write all events
            mode = 'w' if is_first_chunk else 'a'
            header = is_first_chunk
            
            df_all.to_csv(
                output_all, 
                mode=mode,
                header=header,
                index=False,
                encoding=CSV_ENCODING
            )
            
            # Write text events (if any)
            if not df_text.empty:
                # For text file, we need to handle header differently
                text_mode = 'w' if is_first_chunk else 'a'
                text_header = is_first_chunk
                
                df_text.to_csv(
                    output_text,
                    mode=text_mode,
                    header=text_header,
                    index=False,
                    encoding=CSV_ENCODING
                )
            
            logger.debug(f"Written chunk: {len(all_rows)} all events, {len(text_rows)} text events")
            
        except Exception as e:
            logger.error(f"Error writing chunk: {e}")
            raise
    
    def _create_parquet_files(self, csv_all: Path, csv_text: Path) -> None:
        """Create Parquet files from CSV files."""
        try:
            if csv_all.exists():
                df_all = pd.read_csv(csv_all, encoding=CSV_ENCODING)
                df_all.to_parquet(
                    ALL_EVENTS_PARQUET,
                    compression=PARQUET_COMPRESSION,
                    index=False
                )
                logger.info(f"Created Parquet file: {ALL_EVENTS_PARQUET}")
            
            if csv_text.exists():
                df_text = pd.read_csv(csv_text, encoding=CSV_ENCODING)
                df_text.to_parquet(
                    TEXT_EVENTS_PARQUET,
                    compression=PARQUET_COMPRESSION,
                    index=False
                )
                logger.info(f"Created Parquet file: {TEXT_EVENTS_PARQUET}")
                
        except Exception as e:
            logger.error(f"Error creating Parquet files: {e}")
            raise
    
    def _count_rows(self, file_path: Path) -> int:
        """Count rows in a CSV file."""
        if not file_path.exists():
            return 0
        
        try:
            # Read just to count rows efficiently
            df = pd.read_csv(file_path, encoding=CSV_ENCODING, nrows=0)
            with open(file_path, 'r', encoding='utf-8') as f:
                # Subtract 1 for header
                return sum(1 for _ in f) - 1
        except:
            return 0


if __name__ == "__main__":
    # Example usage
    import sys
    
    # Configure logging
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )
    
    normalizer = ChatNormalizer()
    
    input_file = None
    if len(sys.argv) > 1:
        input_file = Path(sys.argv[1])
    
    try:
        result = normalizer.normalize(input_file=input_file)
        print(f"Normalization completed: {result}")
    except Exception as e:
        print(f"Normalization failed: {e}")
        sys.exit(1)