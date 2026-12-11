"""
Data Validation and Quality Checks

Validate normalized datasets for integrity, consistency, and completeness.
Generate validation reports and identify data quality issues.
"""

import json
import logging
import pandas as pd
import numpy as np
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime, timezone

from config import (
    RAW_DATA_FILE,
    ALL_EVENTS_CSV,
    TEXT_EVENTS_CSV,
    VALIDATION_REPORT_FILE,
    REQUIRED_FIELDS,
    MAX_TIMESTAMP_DIFF,
    MIN_TIMESTAMP,
    CSV_ENCODING,
)

logger = logging.getLogger(__name__)


class DataValidator:
    """Validate chat datasets for quality and integrity."""
    
    def __init__(self):
        self.validation_report = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "status": "not_started",
            "checks": {},
            "summary": {},
            "errors": [],
            "warnings": [],
        }
    
    def validate(
        self,
        raw_file: Optional[Path] = None,
        all_events_file: Optional[Path] = None,
        text_events_file: Optional[Path] = None,
    ) -> Dict[str, Any]:
        """
        Validate all datasets and generate quality report.
        
        Args:
            raw_file: Raw JSONL file path
            all_events_file: All events CSV file path
            text_events_file: Text events CSV file path
            
        Returns:
            Validation report dictionary
        """
        raw_file = raw_file or RAW_DATA_FILE
        all_events_file = all_events_file or ALL_EVENTS_CSV
        text_events_file = text_events_file or TEXT_EVENTS_CSV
        
        self.validation_report.update({
            "status": "in_progress",
            "input_files": {
                "raw": str(raw_file),
                "all_events": str(all_events_file),
                "text_events": str(text_events_file),
            },
        })
        
        logger.info("Starting data validation...")
        
        try:
            # Run validation checks
            checks = {}
            
            # Check 1: File existence
            checks["file_existence"] = self._check_file_existence(
                raw_file, all_events_file, text_events_file
            )
            
            # Check 2: Raw data validation
            if raw_file.exists():
                checks["raw_data"] = self._validate_raw_data(raw_file)
            
            # Check 3: All events validation
            if all_events_file.exists():
                checks["all_events"] = self._validate_dataset(all_events_file, "all_events")
            
            # Check 4: Text events validation
            if text_events_file.exists():
                checks["text_events"] = self._validate_dataset(text_events_file, "text_events")
            
            # Check 5: Consistency between datasets
            if all_events_file.exists() and text_events_file.exists():
                checks["consistency"] = self._check_dataset_consistency(
                    all_events_file, text_events_file
                )
            
            # Check 6: Chronological consistency
            if all_events_file.exists():
                checks["chronology"] = self._check_chronological_consistency(all_events_file)
            
            # Update report
            self.validation_report["checks"] = checks
            self.validation_report["status"] = "completed"
            
            # Generate summary
            self._generate_summary()
            
            # Save report
            self._save_validation_report()
            
            logger.info("Data validation completed")
            
            return self.validation_report
            
        except Exception as e:
            self.validation_report.update({
                "status": "failed",
                "error": str(e),
            })
            logger.error(f"Validation failed: {e}")
            
            # Save partial report
            self._save_validation_report()
            
            raise
    
    def _check_file_existence(
        self, raw_file: Path, all_events_file: Path, text_events_file: Path
    ) -> Dict[str, Any]:
        """Check if required files exist."""
        result = {
            "raw_file_exists": raw_file.exists(),
            "all_events_file_exists": all_events_file.exists(),
            "text_events_file_exists": text_events_file.exists(),
            "all_files_exist": (
                raw_file.exists() and 
                all_events_file.exists() and 
                text_events_file.exists()
            ),
        }
        
        # Add warnings for missing files
        if not raw_file.exists():
            self.validation_report["warnings"].append("Raw data file not found")
        
        if not all_events_file.exists():
            self.validation_report["warnings"].append("All events file not found")
        
        if not text_events_file.exists():
            self.validation_report["warnings"].append("Text events file not found")
        
        return result
    
    def _validate_raw_data(self, raw_file: Path) -> Dict[str, Any]:
        """Validate raw JSONL data."""
        result = {
            "total_lines": 0,
            "valid_json_lines": 0,
            "invalid_json_lines": 0,
            "unique_message_ids": set(),
            "duplicates": 0,
            "line_errors": [],
        }
        
        try:
            with open(raw_file, 'r', encoding='utf-8') as f:
                message_ids = set()
                
                for line_number, line in enumerate(f, 1):
                    result["total_lines"] += 1
                    
                    try:
                        data = json.loads(line.strip())
                        
                        # Check for message_id
                        message_id = data.get('message_id') or data.get('id')
                        if message_id:
                            if message_id in message_ids:
                                result["duplicates"] += 1
                            else:
                                message_ids.add(message_id)
                        
                        result["valid_json_lines"] += 1
                        
                    except json.JSONDecodeError as e:
                        result["invalid_json_lines"] += 1
                        result["line_errors"].append({
                            "line": line_number,
                            "error": str(e),
                        })
                    
                    # Check every 1000 lines
                    if line_number % 1000 == 0:
                        logger.debug(f"Processed {line_number} raw data lines...")
            
            result["unique_message_ids"] = len(message_ids)
            
            # Check for issues
            if result["invalid_json_lines"] > 0:
                error_msg = f"{result['invalid_json_lines']} invalid JSON lines found"
                self.validation_report["errors"].append(error_msg)
            
            if result["duplicates"] > 0:
                warning_msg = f"{result['duplicates']} duplicate message IDs in raw data"
                self.validation_report["warnings"].append(warning_msg)
            
            return result
            
        except Exception as e:
            error_msg = f"Raw data validation failed: {str(e)}"
            self.validation_report["errors"].append(error_msg)
            raise
    
    def _validate_dataset(self, dataset_file: Path, dataset_name: str) -> Dict[str, Any]:
        """Validate a normalized dataset (CSV)."""
        result = {
            "total_rows": 0,
            "valid_rows": 0,
            "missing_required_fields": 0,
            "field_issues": {},
            "timestamp_issues": 0,
            "duplicate_ids": 0,
            "data_types": {},
        }
        
        try:
            # Read dataset
            df = pd.read_csv(dataset_file, encoding=CSV_ENCODING)
            result["total_rows"] = len(df)
            
            if result["total_rows"] == 0:
                warning_msg = f"{dataset_name} dataset is empty"
                self.validation_report["warnings"].append(warning_msg)
                return result
            
            # Check required fields
            for field in REQUIRED_FIELDS:
                if field in df.columns:
                    missing = df[field].isna().sum()
                    if missing > 0:
                        result["missing_required_fields"] += missing
                        result["field_issues"][field] = {
                            "missing": int(missing),
                            "percentage": float(missing / len(df) * 100),
                        }
                else:
                    result["missing_required_fields"] += len(df)
                    result["field_issues"][field] = {
                        "missing": len(df),
                        "percentage": 100.0,
                    }
            
            # Check for duplicates in message_id
            if 'message_id' in df.columns:
                duplicates = df['message_id'].duplicated().sum()
                result["duplicate_ids"] = int(duplicates)
                
                if duplicates > 0:
                    warning_msg = f"{dataset_name}: {duplicates} duplicate message IDs found"
                    self.validation_report["warnings"].append(warning_msg)
            
            # Check timestamp validity
            if 'timestamp' in df.columns:
                # Check for unrealistic timestamps
                invalid_timestamps = (
                    (df['timestamp'] < MIN_TIMESTAMP) |
                    (df['timestamp'] > datetime.now(timezone.utc).timestamp() * 1000 + 86400000)  # Future +1 day
                ).sum()
                result["timestamp_issues"] = int(invalid_timestamps)
                
                if invalid_timestamps > 0:
                    error_msg = f"{dataset_name}: {invalid_timestamps} invalid timestamps found"
                    self.validation_report["errors"].append(error_msg)
            
            # Check data types
            for col in df.columns:
                result["data_types"][col] = str(df[col].dtype)
            
            result["valid_rows"] = len(df) - result["missing_required_fields"]
            
            return result
            
        except Exception as e:
            error_msg = f"{dataset_name} validation failed: {str(e)}"
            self.validation_report["errors"].append(error_msg)
            raise
    
    def _check_dataset_consistency(
        self, all_events_file: Path, text_events_file: Path
    ) -> Dict[str, Any]:
        """Check consistency between all events and text events datasets."""
        result = {
            "all_events_count": 0,
            "text_events_count": 0,
            "text_subset_check": False,
            "missing_text_events": 0,
            "inconsistent_ids": 0,
        }
        
        try:
            # Read both datasets
            df_all = pd.read_csv(all_events_file, encoding=CSV_ENCODING)
            df_text = pd.read_csv(text_events_file, encoding=CSV_ENCODING)
            
            result["all_events_count"] = len(df_all)
            result["text_events_count"] = len(df_text)
            
            # Check if text events is a subset of all events
            if 'message_id' in df_all.columns and 'message_id' in df_text.columns:
                text_ids = set(df_text['message_id'].dropna().unique())
                all_ids = set(df_all['message_id'].dropna().unique())
                
                # All text IDs should be in all events
                missing_ids = text_ids - all_ids
                result["missing_text_events"] = len(missing_ids)
                result["text_subset_check"] = (len(missing_ids) == 0)
                
                if missing_ids:
                    warning_msg = f"{len(missing_ids)} text events not found in all events dataset"
                    self.validation_report["warnings"].append(warning_msg)
            
            return result
            
        except Exception as e:
            error_msg = f"Dataset consistency check failed: {str(e)}"
            self.validation_report["errors"].append(error_msg)
            return result
    
    def _check_chronological_consistency(self, dataset_file: Path) -> Dict[str, Any]:
        """Check if timestamps are in chronological order."""
        result = {
            "total_rows": 0,
            "chronological_rows": 0,
            "out_of_order_rows": 0,
            "max_time_gap_seconds": 0,
            "min_time_gap_seconds": 0,
            "avg_time_gap_seconds": 0,
        }
        
        try:
            df = pd.read_csv(dataset_file, encoding=CSV_ENCODING)
            result["total_rows"] = len(df)
            
            if 'timestamp' not in df.columns or len(df) < 2:
                return result
            
            # Sort by timestamp
            df_sorted = df.sort_values('timestamp').reset_index(drop=True)
            
            # Calculate time gaps
            timestamps = df_sorted['timestamp'].values
            time_gaps = np.diff(timestamps) / 1000.0  # Convert to seconds
            
            if len(time_gaps) > 0:
                result["max_time_gap_seconds"] = float(time_gaps.max())
                result["min_time_gap_seconds"] = float(time_gaps.min())
                result["avg_time_gap_seconds"] = float(time_gaps.mean())
                
                # Check for negative time gaps (out of order)
                out_of_order = (time_gaps < 0).sum()
                result["out_of_order_rows"] = int(out_of_order)
                result["chronological_rows"] = len(time_gaps) - out_of_order
                
                if out_of_order > 0:
                    warning_msg = f"{out_of_order} messages are out of chronological order"
                    self.validation_report["warnings"].append(warning_msg)
            
            return result
            
        except Exception as e:
            error_msg = f"Chronological consistency check failed: {str(e)}"
            self.validation_report["errors"].append(error_msg)
            return result
    
    def _generate_summary(self) -> None:
        """Generate validation summary."""
        checks = self.validation_report["checks"]
        
        summary = {
            "overall_status": "PASS",
            "total_checks": len(checks),
            "passed_checks": 0,
            "failed_checks": 0,
            "warning_checks": 0,
            "total_errors": len(self.validation_report["errors"]),
            "total_warnings": len(self.validation_report["warnings"]),
            "datasets_valid": False,
        }
        
        # Check each validation result
        for check_name, check_result in checks.items():
            if isinstance(check_result, dict):
                # File existence check
                if check_name == "file_existence":
                    if not check_result.get("all_files_exist", False):
                        summary["failed_checks"] += 1
                    else:
                        summary["passed_checks"] += 1
                
                # Raw data check
                elif check_name == "raw_data":
                    if check_result.get("invalid_json_lines", 0) > 0:
                        summary["warning_checks"] += 1
                    else:
                        summary["passed_checks"] += 1
                
                # Dataset checks
                elif check_name in ["all_events", "text_events"]:
                    if check_result.get("missing_required_fields", 0) > 0:
                        summary["failed_checks"] += 1
                    elif check_result.get("timestamp_issues", 0) > 0:
                        summary["failed_checks"] += 1
                    else:
                        summary["passed_checks"] += 1
                
                # Consistency check
                elif check_name == "consistency":
                    if not check_result.get("text_subset_check", False):
                        summary["warning_checks"] += 1
                    else:
                        summary["passed_checks"] += 1
        
        # Determine overall status
        if summary["total_errors"] > 0 or summary["failed_checks"] > 0:
            summary["overall_status"] = "FAIL"
        elif summary["total_warnings"] > 0 or summary["warning_checks"] > 0:
            summary["overall_status"] = "WARNING"
        
        # Check if datasets are valid for analysis
        if (
            checks.get("file_existence", {}).get("all_files_exist", False) and
            summary["overall_status"] in ["PASS", "WARNING"]
        ):
            summary["datasets_valid"] = True
        
        self.validation_report["summary"] = summary
    
    def _save_validation_report(self) -> None:
        """Save validation report to file."""
        try:
            with open(VALIDATION_REPORT_FILE, 'w', encoding='utf-8') as f:
                # Convert sets to lists for JSON serialization
                report = self.validation_report.copy()
                
                def convert_sets(obj):
                    if isinstance(obj, set):
                        return list(obj)
                    elif isinstance(obj, dict):
                        return {k: convert_sets(v) for k, v in obj.items()}
                    elif isinstance(obj, list):
                        return [convert_sets(item) for item in obj]
                    return obj
                
                report = convert_sets(report)
                json.dump(report, f, indent=2, ensure_ascii=False)
            
            logger.info(f"Validation report saved to {VALIDATION_REPORT_FILE}")
            
        except Exception as e:
            logger.error(f"Could not save validation report: {e}")
    
    def get_report(self) -> Dict[str, Any]:
        """Get current validation report."""
        return self.validation_report.copy()


if __name__ == "__main__":
    # Example usage
    import sys
    
    # Configure logging
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )
    
    validator = DataValidator()
    
    try:
        report = validator.validate()
        
        # Print summary
        summary = report.get("summary", {})
        print(f"Validation Status: {summary.get('overall_status', 'UNKNOWN')}")
        print(f"Total Errors: {summary.get('total_errors', 0)}")
        print(f"Total Warnings: {summary.get('total_warnings', 0)}")
        print(f"Datasets Valid: {summary.get('datasets_valid', False)}")
        
        if report.get("errors"):
            print("\nErrors:")
            for error in report["errors"]:
                print(f"  - {error}")
        
        if report.get("warnings"):
            print("\nWarnings:")
            for warning in report["warnings"]:
                print(f"  - {warning}")
        
    except Exception as e:
        print(f"Validation failed: {e}")
        sys.exit(1)