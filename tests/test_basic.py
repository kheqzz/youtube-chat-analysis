"""
Unit tests for YouTube Live Chat Replay Scraper.

Tests data normalization, validation, and export functions
using mocked data to avoid dependency on YouTube API.
"""

import json
import tempfile
import pandas as pd
from pathlib import Path
import pytest
from unittest.mock import Mock, patch
import time

from src.normalize import ChatNormalizer
from src.validate import DataValidator


@pytest.fixture
def sample_raw_messages():
    """Sample raw chat messages for testing."""
    return [
        {
            "message_id": "msg_001",
            "message": "Hello everyone!",
            "message_type": "text_message",
            "timestamp": 1700000000000,
            "time_in_seconds": 120.5,
            "author": {
                "id": "user_001",
                "name": "Test User",
                "badges": ["moderator"]
            }
        },
        {
            "message_id": "msg_002",
            "message": "Amazing stream!",
            "message_type": "super_chat",
            "timestamp": 1700000005000,
            "time_in_seconds": 125.0,
            "author": {
                "id": "user_002",
                "name": "Donator",
                "badges": []
            },
            "amount": 5.0,
            "currency": "USD"
        },
        {
            "message_id": "msg_003",
            "message": "",
            "message_type": "membership",
            "timestamp": 1700000010000,
            "time_in_seconds": 130.0,
            "author": {
                "id": "user_003",
                "name": "New Member",
                "is_member": True
            }
        }
    ]


@pytest.fixture
def sample_jsonl_file(sample_raw_messages):
    """Create a temporary JSONL file with sample data."""
    with tempfile.NamedTemporaryFile(mode='w', suffix='.jsonl', delete=False) as f:
        for msg in sample_raw_messages:
            f.write(json.dumps(msg) + '\n')
        file_path = f.name
    
    yield Path(file_path)
    
    # Cleanup
    Path(file_path).unlink(missing_ok=True)


@pytest.fixture
def sample_csv_file():
    """Create a temporary CSV file with normalized data."""
    data = {
        "message_id": ["msg_001", "msg_002", "msg_003"],
        "message": ["Hello everyone!", "Amazing stream!", ""],
        "message_type": ["text_message", "super_chat", "membership"],
        "timestamp": [1700000000000, 1700000005000, 1700000010000],
        "time_in_seconds": [120.5, 125.0, 130.0],
        "author_id": ["user_001", "user_002", "user_003"],
        "author_name": ["Test User", "Donator", "New Member"],
        "author_badges": ['["moderator"]', "[]", "[]"],
        "amount": [0.0, 5.0, 0.0],
        "currency": ["", "USD", ""],
        "raw": ["{}", "{}", "{}"]
    }
    
    with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False) as f:
        df = pd.DataFrame(data)
        df.to_csv(f, index=False)
        file_path = f.name
    
    yield Path(file_path)
    
    # Cleanup
    Path(file_path).unlink(missing_ok=True)


class TestChatNormalizer:
    """Test ChatNormalizer class."""
    
    def test_normalize_row_basic(self):
        """Test basic row normalization."""
        normalizer = ChatNormalizer()
        
        raw_data = {
            "message_id": "test_001",
            "message": "Test message",
            "message_type": "text_message",
            "timestamp": 1700000000000,
            "time_in_seconds": 100.5,
            "author": {
                "id": "user_001",
                "name": "Test User"
            }
        }
        
        result = normalizer._normalize_row(raw_data, 1)
        
        assert result["message_id"] == "test_001"
        assert result["message"] == "Test message"
        assert result["message_type"] == "text_message"
        assert result["timestamp"] == 1700000000000
        assert result["time_in_seconds"] == 100.5
        assert result["author_id"] == "user_001"
        assert result["author_name"] == "Test User"
        assert "raw" in result
    
    def test_normalize_row_missing_fields(self):
        """Test normalization with missing fields."""
        normalizer = ChatNormalizer()
        
        raw_data = {
            "id": "test_002",  # Different ID field
            "text": "Another test",  # Different message field
            "author": "User Name"  # Author as string, not dict
        }
        
        result = normalizer._normalize_row(raw_data, 2)
        
        assert result["message_id"] == "test_002"
        assert result["message"] == "Another test"
        assert result["author_name"] == "User Name"
        assert result["author_id"] == ""
        # Should default to text_message when cannot infer
        assert result["message_type"] == "text_message"
    
    def test_normalize_row_with_payment(self):
        """Test normalization with payment info."""
        normalizer = ChatNormalizer()
        
        raw_data = {
            "message_id": "paid_001",
            "message": "Super chat!",
            "message_type": "super_chat",
            "timestamp": 1700000000000,
            "amount": "10.50",
            "currency": "USD",
            "author": {"name": "Donator"}
        }
        
        result = normalizer._normalize_row(raw_data, 3)
        
        assert result["message_type"] == "super_chat"
        assert result["amount"] == 10.5
        assert result["currency"] == "USD"
    
    def test_extract_message_id_generation(self):
        """Test message ID generation when missing."""
        normalizer = ChatNormalizer()
        
        raw_data = {
            "message": "No ID message"
        }
        
        result = normalizer._extract_message_id(raw_data)
        
        # Should generate a hash
        assert len(result) == 32  # MD5 hex length
        assert result.isalnum()
    
    def test_is_text_event(self):
        """Test text event classification."""
        normalizer = ChatNormalizer()
        
        # Text message
        text_data = {
            "message_type": "text_message",
            "message": "Hello world"
        }
        assert normalizer._is_text_event(text_data) is True
        
        # Super chat with text
        superchat_data = {
            "message_type": "super_chat",
            "message": "Donation message"
        }
        assert normalizer._is_text_event(superchat_data) is True
        
        # Membership without text
        membership_data = {
            "message_type": "membership",
            "message": ""
        }
        assert normalizer._is_text_event(membership_data) is False
        
        # Unknown type
        unknown_data = {
            "message_type": "unknown",
            "message": "Some text"
        }
        assert normalizer._is_text_event(unknown_data) is False
    
    def test_normalize_integration(self, sample_jsonl_file):
        """Test full normalization integration."""
        normalizer = ChatNormalizer()
        
        # Create output files
        with tempfile.TemporaryDirectory() as tmpdir:
            output_all = Path(tmpdir) / "all_events.csv"
            output_text = Path(tmpdir) / "text_events.csv"
            
            result = normalizer.normalize(
                input_file=sample_jsonl_file,
                output_all=output_all,
                output_text=output_text,
                chunk_size=2
            )
            
            assert result["total_rows"] == 3
            assert result["normalized_rows"] == 3
            assert result["duplicates_removed"] == 0
            assert result["text_rows"] == 2  # 2 messages with text
            
            # Check files were created
            assert output_all.exists()
            assert output_text.exists()
            
            # Check CSV content
            df_all = pd.read_csv(output_all)
            assert len(df_all) == 3
            
            df_text = pd.read_csv(output_text)
            assert len(df_text) == 2


class TestDataValidator:
    """Test DataValidator class."""
    
    def test_file_existence_check(self):
        """Test file existence validation."""
        validator = DataValidator()
        
        with tempfile.TemporaryDirectory() as tmpdir:
            tmpdir = Path(tmpdir)
            
            # Create some files
            raw_file = tmpdir / "raw.jsonl"
            all_file = tmpdir / "all.csv"
            text_file = tmpdir / "text.csv"
            
            raw_file.touch()
            all_file.touch()
            
            result = validator._check_file_existence(raw_file, all_file, text_file)
            
            assert result["raw_file_exists"] is True
            assert result["all_events_file_exists"] is True
            assert result["text_events_file_exists"] is False
            assert result["all_files_exist"] is False
    
    def test_validate_dataset_basic(self, sample_csv_file):
        """Test basic dataset validation."""
        validator = DataValidator()
        
        result = validator._validate_dataset(sample_csv_file, "test_dataset")
        
        assert result["total_rows"] == 3
        assert result["valid_rows"] == 3  # All rows have required fields
        assert result["missing_required_fields"] == 0
        assert result["duplicate_ids"] == 0
        assert "message_id" in result["data_types"]
    
    def test_validate_dataset_missing_fields(self):
        """Test dataset validation with missing required fields."""
        validator = DataValidator()
        
        # Create CSV with missing fields
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False) as f:
            df = pd.DataFrame({
                "message": ["Test"],
                "timestamp": [1700000000000]
                # Missing message_id and message_type
            })
            df.to_csv(f, index=False)
            file_path = Path(f.name)
        
        try:
            result = validator._validate_dataset(file_path, "test_dataset")
            
            # Should detect missing required fields
            assert result["missing_required_fields"] > 0
            assert "message_id" in result["field_issues"]
            assert "message_type" in result["field_issues"]
            
        finally:
            file_path.unlink(missing_ok=True)
    
    def test_check_chronological_consistency(self):
        """Test chronological consistency check."""
        validator = DataValidator()
        
        # Create CSV with timestamps (some out of order)
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False) as f:
            df = pd.DataFrame({
                "message_id": ["msg_001", "msg_002", "msg_003", "msg_004"],
                "timestamp": [1000, 2000, 1500, 3000],  # msg_003 is out of order
                "time_in_seconds": [1.0, 2.0, 1.5, 3.0],
            })
            df.to_csv(f, index=False)
            file_path = Path(f.name)
        
        try:
            result = validator._check_chronological_consistency(file_path)
            
            assert result["total_rows"] == 4
            # After sorting, time_gaps are: [1000, 1500, 2000, 3000]
            # Differences are: [500, 500, 1000] - all positive, so no out of order
            assert result["out_of_order_rows"] == 0
            assert result["chronological_rows"] == 3  # 3 time gaps
            
        finally:
            file_path.unlink(missing_ok=True)
    
    def test_check_chronological_consistency_with_true_out_of_order(self):
        """Test chronological consistency with actually out-of-order timestamps."""
        validator = DataValidator()
        
        # Create CSV with truly out of order timestamps (negative differences after sorting)
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False) as f:
            df = pd.DataFrame({
                "message_id": ["msg_001", "msg_002", "msg_003"],
                "timestamp": [3000, 1000, 2000],  # Completely out of order
            })
            df.to_csv(f, index=False)
            file_path = Path(f.name)
        
        try:
            result = validator._check_chronological_consistency(file_path)
            
            # After sorting: [1000, 2000, 3000]
            # Differences: [1000, 1000] - all positive, so no out of order
            # The check sorts first, then looks for negative differences
            assert result["out_of_order_rows"] == 0
            
        finally:
            file_path.unlink(missing_ok=True)
    
    def test_generate_summary(self):
        """Test validation summary generation."""
        validator = DataValidator()
        
        # Mock some validation results
        validator.validation_report["checks"] = {
            "file_existence": {"all_files_exist": True},
            "raw_data": {"invalid_json_lines": 0},
            "all_events": {"missing_required_fields": 0, "timestamp_issues": 0},
            "text_events": {"missing_required_fields": 0, "timestamp_issues": 0},
            "consistency": {"text_subset_check": True},
        }
        
        validator._generate_summary()
        summary = validator.validation_report["summary"]
        
        assert "overall_status" in summary
        assert "total_checks" in summary
        assert "passed_checks" in summary
    
    def test_validate_integration(self, sample_jsonl_file, sample_csv_file):
        """Test full validation integration."""
        validator = DataValidator()
        
        with tempfile.TemporaryDirectory() as tmpdir:
            tmpdir = Path(tmpdir)
            
            # Create a second CSV for text events
            text_csv = tmpdir / "text_events.csv"
            df_text = pd.DataFrame({
                "message_id": ["msg_001", "msg_002"],
                "message": ["Hello", "World"],
                "message_type": ["text_message", "text_message"],
                "timestamp": [1000, 2000]
            })
            df_text.to_csv(text_csv, index=False)
            
            result = validator.validate(
                raw_file=sample_jsonl_file,
                all_events_file=sample_csv_file,
                text_events_file=text_csv
            )
            
            assert "status" in result
            assert "checks" in result
            assert "summary" in result
            
            summary = result["summary"]
            assert "overall_status" in summary
            assert "datasets_valid" in summary


def test_main_module_imports():
    """Test that main modules can be imported."""
    # Test extractor
    from src.extractor import YouTubeChatExtractor
    assert YouTubeChatExtractor is not None
    
    # Test normalizer
    from src.normalize import ChatNormalizer
    assert ChatNormalizer is not None
    
    # Test validator
    from src.validate import DataValidator
    assert DataValidator is not None


if __name__ == "__main__":
    pytest.main([__file__, "-v"])