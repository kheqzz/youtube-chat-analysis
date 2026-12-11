"""
Export module for YouTube Live Chat Replay Scraper.

Additional export functionality for specialized formats and analyses.
"""

import pandas as pd
import json
from pathlib import Path
from typing import Dict, Any, Optional
import logging

from config import (
    ALL_EVENTS_CSV,
    TEXT_EVENTS_CSV,
    ALL_EVENTS_PARQUET,
    TEXT_EVENTS_PARQUET,
    CSV_ENCODING,
    METADATA_DIR,
)

logger = logging.getLogger(__name__)


class ChatExporter:
    """Export chat data to various formats and prepare for analysis."""
    
    def __init__(self):
        self.export_dir = METADATA_DIR / "exports"
        self.export_dir.mkdir(parents=True, exist_ok=True)
    
    def export_summary_statistics(self, output_file: Optional[Path] = None) -> Dict[str, Any]:
        """
        Export summary statistics of the chat data.
        
        Args:
            output_file: Output JSON file path
            
        Returns:
            Dictionary with summary statistics
        """
        output_file = output_file or self.export_dir / "summary_statistics.json"
        
        logger.info("Exporting summary statistics...")
        
        try:
            # Read datasets
            df_all = pd.read_csv(ALL_EVENTS_CSV, encoding=CSV_ENCODING)
            df_text = pd.read_csv(TEXT_EVENTS_CSV, encoding=CSV_ENCODING)
            
            if df_all.empty:
                logger.warning("All events dataset is empty")
                return {}
            
            # Basic statistics
            stats = {
                "dataset_sizes": {
                    "all_events": len(df_all),
                    "text_events": len(df_text),
                },
                "time_range": {},
                "event_types": {},
                "top_users": {},
                "message_length": {},
                "payment_statistics": {},
            }
            
            # Time range
            if 'timestamp' in df_all.columns:
                timestamps = df_all['timestamp'].dropna()
                if not timestamps.empty:
                    stats["time_range"] = {
                        "start_timestamp": int(timestamps.min()),
                        "end_timestamp": int(timestamps.max()),
                        "duration_seconds": (timestamps.max() - timestamps.min()) / 1000,
                        "start_human": pd.to_datetime(timestamps.min(), unit='ms').isoformat(),
                        "end_human": pd.to_datetime(timestamps.max(), unit='ms').isoformat(),
                    }
            
            # Event type distribution
            if 'message_type' in df_all.columns:
                type_counts = df_all['message_type'].value_counts().to_dict()
                stats["event_types"] = {
                    "counts": type_counts,
                    "percentages": {k: v/len(df_all)*100 for k, v in type_counts.items()},
                }
            
            # Top users by message count
            if 'author_name' in df_all.columns:
                top_users = df_all['author_name'].value_counts().head(20).to_dict()
                stats["top_users"] = {
                    "by_message_count": top_users,
                    "total_unique_users": df_all['author_name'].nunique(),
                }
            
            # Message length statistics
            if 'message' in df_text.columns:
                message_lengths = df_text['message'].str.len()
                stats["message_length"] = {
                    "mean": float(message_lengths.mean()),
                    "median": float(message_lengths.median()),
                    "std": float(message_lengths.std()),
                    "min": int(message_lengths.min()),
                    "max": int(message_lengths.max()),
                    "total_characters": int(message_lengths.sum()),
                }
            
            # Payment statistics (if available)
            if 'amount' in df_all.columns and 'currency' in df_all.columns:
                payment_df = df_all[df_all['amount'] > 0]
                if not payment_df.empty:
                    stats["payment_statistics"] = {
                        "total_paid_messages": len(payment_df),
                        "total_amount": float(payment_df['amount'].sum()),
                        "average_amount": float(payment_df['amount'].mean()),
                        "currency_distribution": payment_df['currency'].value_counts().to_dict(),
                        "top_donators": payment_df.groupby('author_name')['amount']
                                                .sum()
                                                .sort_values(ascending=False)
                                                .head(10)
                                                .to_dict(),
                    }
            
            # Save to file
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(stats, f, indent=2, ensure_ascii=False)
            
            logger.info(f"Summary statistics exported to {output_file}")
            
            return stats
            
        except Exception as e:
            logger.error(f"Failed to export summary statistics: {e}")
            raise
    
    def export_for_eda(self, output_dir: Optional[Path] = None) -> Dict[str, Any]:
        """
        Export datasets optimized for exploratory data analysis.
        
        Args:
            output_dir: Output directory for EDA files
            
        Returns:
            Dictionary with export results
        """
        output_dir = output_dir or self.export_dir / "eda"
        output_dir.mkdir(parents=True, exist_ok=True)
        
        logger.info(f"Exporting datasets for EDA to {output_dir}")
        
        try:
            # Read all events
            df_all = pd.read_csv(ALL_EVENTS_CSV, encoding=CSV_ENCODING)
            
            if df_all.empty:
                logger.warning("Dataset is empty, skipping EDA export")
                return {"status": "skipped", "reason": "empty_dataset"}
            
            # 1. Time-series data for temporal analysis
            if 'timestamp' in df_all.columns and 'time_in_seconds' in df_all.columns:
                time_data = df_all[['timestamp', 'time_in_seconds', 'message_type', 'author_name']].copy()
                
                # Add derived time features
                time_data['datetime'] = pd.to_datetime(time_data['timestamp'], unit='ms')
                time_data['hour'] = time_data['datetime'].dt.hour
                time_data['minute'] = time_data['datetime'].dt.minute
                time_data['second'] = time_data['datetime'].dt.second
                
                time_data.to_csv(output_dir / "time_series.csv", index=False, encoding=CSV_ENCODING)
            
            # 2. User activity data
            if 'author_name' in df_all.columns and 'author_id' in df_all.columns:
                user_activity = df_all.groupby(['author_id', 'author_name']).agg({
                    'message_id': 'count',
                    'timestamp': ['min', 'max'],
                }).reset_index()
                
                user_activity.columns = ['author_id', 'author_name', 'message_count', 'first_message', 'last_message']
                
                # Calculate activity duration
                user_activity['activity_duration_seconds'] = (
                    user_activity['last_message'] - user_activity['first_message']
                ) / 1000
                
                user_activity.to_csv(output_dir / "user_activity.csv", index=False, encoding=CSV_ENCODING)
            
            # 3. Event type timeline
            if 'message_type' in df_all.columns and 'time_in_seconds' in df_all.columns:
                # Bin by time intervals (e.g., every 60 seconds)
                df_all['time_bin'] = (df_all['time_in_seconds'] // 60) * 60
                event_timeline = df_all.groupby(['time_bin', 'message_type']).size().unstack(fill_value=0)
                event_timeline.to_csv(output_dir / "event_timeline.csv", encoding=CSV_ENCODING)
            
            # 4. Text data for NLP
            df_text = pd.read_csv(TEXT_EVENTS_CSV, encoding=CSV_ENCODING)
            if not df_text.empty:
                text_data = df_text[['message_id', 'message', 'author_name', 'timestamp', 'message_type']].copy()
                text_data.to_csv(output_dir / "text_data.csv", index=False, encoding=CSV_ENCODING)
            
            # 5. Summary file
            summary = {
                "export_time": pd.Timestamp.now().isoformat(),
                "total_messages": len(df_all),
                "total_text_messages": len(df_text) if not df_text.empty else 0,
                "unique_users": df_all['author_name'].nunique() if 'author_name' in df_all.columns else 0,
                "time_range_minutes": (
                    (df_all['timestamp'].max() - df_all['timestamp'].min()) / 60000
                    if 'timestamp' in df_all.columns and not df_all.empty else 0
                ),
                "files_generated": [f.name for f in output_dir.iterdir() if f.is_file()],
            }
            
            with open(output_dir / "export_summary.json", 'w', encoding='utf-8') as f:
                json.dump(summary, f, indent=2, ensure_ascii=False)
            
            logger.info(f"EDA export completed. Files generated: {summary['files_generated']}")
            
            return summary
            
        except Exception as e:
            logger.error(f"Failed to export for EDA: {e}")
            raise
    
    def export_to_excel(self, output_file: Optional[Path] = None) -> str:
        """
        Export all data to Excel format with multiple sheets.
        
        Args:
            output_file: Output Excel file path
            
        Returns:
            Path to exported Excel file
        """
        output_file = output_file or self.export_dir / "youtube_chat_analysis.xlsx"
        
        logger.info(f"Exporting to Excel: {output_file}")
        
        try:
            # Read datasets
            df_all = pd.read_csv(ALL_EVENTS_CSV, encoding=CSV_ENCODING)
            df_text = pd.read_csv(TEXT_EVENTS_CSV, encoding=CSV_ENCODING)
            
            with pd.ExcelWriter(output_file, engine='openpyxl') as writer:
                # All events sheet
                df_all.to_excel(writer, sheet_name='All Events', index=False)
                
                # Text events sheet
                if not df_text.empty:
                    df_text.to_excel(writer, sheet_name='Text Events', index=False)
                
                # Summary sheet
                summary_data = {
                    'Metric': [
                        'Total Messages',
                        'Text Messages',
                        'Unique Users',
                        'Time Range (minutes)',
                        'Super Chat Count',
                        'Membership Events',
                    ],
                    'Value': [
                        len(df_all),
                        len(df_text),
                        df_all['author_name'].nunique() if 'author_name' in df_all.columns else 0,
                        (df_all['timestamp'].max() - df_all['timestamp'].min()) / 60000 
                        if 'timestamp' in df_all.columns and not df_all.empty else 0,
                        len(df_all[df_all['message_type'] == 'super_chat']) 
                        if 'message_type' in df_all.columns else 0,
                        len(df_all[df_all['message_type'] == 'membership']) 
                        if 'message_type' in df_all.columns else 0,
                    ]
                }
                pd.DataFrame(summary_data).to_excel(writer, sheet_name='Summary', index=False)
                
                # Event type distribution sheet
                if 'message_type' in df_all.columns:
                    type_dist = df_all['message_type'].value_counts().reset_index()
                    type_dist.columns = ['Event Type', 'Count']
                    type_dist['Percentage'] = type_dist['Count'] / len(df_all) * 100
                    type_dist.to_excel(writer, sheet_name='Event Types', index=False)
            
            logger.info(f"Excel export completed: {output_file}")
            
            return str(output_file)
            
        except ImportError:
            logger.error("openpyxl not installed. Install with: pip install openpyxl")
            raise
        except Exception as e:
            logger.error(f"Failed to export to Excel: {e}")
            raise


def export_pipeline():
    """Run complete export pipeline."""
    import logging
    logging.basicConfig(level=logging.INFO)
    
    exporter = ChatExporter()
    
    results = {}
    
    try:
        # Export summary statistics
        stats = exporter.export_summary_statistics()
        results["summary_statistics"] = stats
        
        # Export for EDA
        eda_results = exporter.export_for_eda()
        results["eda_export"] = eda_results
        
        # Try Excel export (optional)
        try:
            excel_file = exporter.export_to_excel()
            results["excel_export"] = excel_file
        except Exception as e:
            logger.warning(f"Excel export skipped: {e}")
            results["excel_export"] = "skipped"
        
        return results
        
    except Exception as e:
        logger.error(f"Export pipeline failed: {e}")
        raise


if __name__ == "__main__":
    # Example usage
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == "summary":
        exporter = ChatExporter()
        stats = exporter.export_summary_statistics()
        print(json.dumps(stats, indent=2))
    elif len(sys.argv) > 1 and sys.argv[1] == "eda":
        exporter = ChatExporter()
        results = exporter.export_for_eda()
        print(json.dumps(results, indent=2))
    elif len(sys.argv) > 1 and sys.argv[1] == "excel":
        exporter = ChatExporter()
        file_path = exporter.export_to_excel()
        print(f"Excel file created: {file_path}")
    else:
        # Run complete pipeline
        results = export_pipeline()
        print("Export pipeline completed:")
        print(json.dumps(results, indent=2))