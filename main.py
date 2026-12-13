"""
Command Line Interface for YouTube Live Chat Replay Scraper

Main entry point for the scraper with command-line interface.
"""

import argparse
import logging
import sys
from pathlib import Path

# Add src directory to Python path
src_dir = Path(__file__).parent / "src"
sys.path.insert(0, str(src_dir))

from extractor import YouTubeChatExtractor
from normalize import ChatNormalizer
from validate import DataValidator
import config

# Configure logging
logging.basicConfig(
    level=config.LOG_LEVEL,
    format=config.LOG_FORMAT,
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(config.PROJECT_ROOT / "scraper.log")
    ]
)

logger = logging.getLogger(__name__)


def scrape_command(args):
    """Handle scrape command."""
    logger.info(f"Starting scrape command for URL: {args.url}")
    
    extractor = YouTubeChatExtractor(cookies_file=args.cookies_file)
    
    try:
        result = extractor.scrape(
            url=args.url,
            max_messages=args.max_messages,
            resume=args.resume,
        )
        
        print("\n=== Scraping Completed ===")
        print(f"Status: {result['status']}")
        print(f"Total messages: {result['total_messages']}")
        print(f"Output file: {result['output_file']}")
        print(f"Duration: {result['duration_seconds']:.2f} seconds")
        
        if result['status'] == 'completed':
            print("\nNext steps:")
            print("1. Run 'python main.py validate' to check data quality")
            print("2. Run 'python main.py export' to create analysis datasets")
            print("3. Or run 'python main.py all --url <URL>' for complete pipeline")
        
        return 0
        
    except Exception as e:
        logger.error(f"Scraping failed: {e}")
        print(f"Error: {e}")
        return 1


def normalize_command(args):
    """Handle normalize command."""
    logger.info("Starting normalize command")
    
    normalizer = ChatNormalizer()
    
    try:
        result = normalizer.normalize(
            chunk_size=args.chunk_size,
        )
        
        print("\n=== Normalization Completed ===")
        print(f"Total rows processed: {result['total_rows']}")
        print(f"Normalized rows: {result['normalized_rows']}")
        print(f"Duplicates removed: {result['duplicates_removed']}")
        print(f"Text rows: {result['text_rows']}")
        
        print("\nOutput files:")
        for key, path in result['output_files'].items():
            print(f"  {key}: {path}")
        
        return 0
        
    except Exception as e:
        logger.error(f"Normalization failed: {e}")
        print(f"Error: {e}")
        return 1


def validate_command(args):
    """Handle validate command."""
    logger.info("Starting validate command")
    
    validator = DataValidator()
    
    try:
        report = validator.validate()
        summary = report['summary']
        
        print("\n=== Validation Report ===")
        print(f"Overall Status: {summary['overall_status']}")
        print(f"Datasets Valid: {summary['datasets_valid']}")
        print(f"Total Errors: {summary['total_errors']}")
        print(f"Total Warnings: {summary['total_warnings']}")
        
        if report['errors']:
            print("\nErrors:")
            for error in report['errors']:
                print(f"  • {error}")
        
        if report['warnings']:
            print("\nWarnings:")
            for warning in report['warnings']:
                print(f"  • {warning}")
        
        print(f"\nReport saved to: {config.VALIDATION_REPORT_FILE}")
        
        return 0 if summary['overall_status'] in ['PASS', 'WARNING'] else 1
        
    except Exception as e:
        logger.error(f"Validation failed: {e}")
        print(f"Error: {e}")
        return 1


def export_command(args):
    """Handle export command - runs normalize and validate."""
    logger.info("Starting export command")
    
    # First normalize
    print("Step 1: Normalizing data...")
    normalizer = ChatNormalizer()
    
    try:
        norm_result = normalizer.normalize(chunk_size=args.chunk_size)
        print(f"  ✓ Normalized {norm_result['normalized_rows']} rows")
    except Exception as e:
        print(f"  ✗ Normalization failed: {e}")
        return 1
    
    # Then validate
    print("\nStep 2: Validating data...")
    validator = DataValidator()
    
    try:
        val_report = validator.validate()
        summary = val_report['summary']
        
        status_symbol = "✓" if summary['overall_status'] in ['PASS', 'WARNING'] else "✗"
        print(f"  {status_symbol} Validation status: {summary['overall_status']}")
        
        if summary['total_errors'] > 0:
            print(f"  ⚠ Found {summary['total_errors']} errors")
        if summary['total_warnings'] > 0:
            print(f"  ⚠ Found {summary['total_warnings']} warnings")
        
        return 0 if summary['overall_status'] in ['PASS', 'WARNING'] else 1
        
    except Exception as e:
        print(f"  ✗ Validation failed: {e}")
        return 1


def all_command(args):
    """Handle all command - runs complete pipeline."""
    logger.info(f"Starting complete pipeline for URL: {args.url}")
    
    print("=== YouTube Live Chat Replay Scraper ===\n")
    
    # Step 1: Scrape
    print("Step 1: Scraping chat messages...")
    extractor = YouTubeChatExtractor(cookies_file=args.cookies_file)
    
    try:
        scrape_result = extractor.scrape(
            url=args.url,
            max_messages=args.max_messages,
            resume=False,
        )
        
        if scrape_result['status'] != 'completed':
            print(f"  ✗ Scraping failed: {scrape_result.get('error', 'Unknown error')}")
            return 1
        
        print(f"  ✓ Scraped {scrape_result['total_messages']} messages")
        
    except Exception as e:
        print(f"  ✗ Scraping failed: {e}")
        return 1
    
    # Step 2: Normalize and Export
    print("\nStep 2: Normalizing and exporting data...")
    normalizer = ChatNormalizer()
    
    try:
        norm_result = normalizer.normalize(chunk_size=args.chunk_size)
        print(f"  ✓ Normalized {norm_result['normalized_rows']} rows")
        print(f"  ✓ Created {norm_result['text_rows']} text events")
    except Exception as e:
        print(f"  ✗ Normalization failed: {e}")
        return 1
    
    # Step 3: Validate
    print("\nStep 3: Validating data quality...")
    validator = DataValidator()
    
    try:
        val_report = validator.validate()
        summary = val_report['summary']
        
        if summary['overall_status'] == 'PASS':
            print(f"  ✓ All checks passed")
        elif summary['overall_status'] == 'WARNING':
            print(f"  ⚠ Validation passed with warnings")
        else:
            print(f"  ✗ Validation failed")
        
        if summary['total_errors'] > 0:
            print(f"    Errors: {summary['total_errors']}")
        if summary['total_warnings'] > 0:
            print(f"    Warnings: {summary['total_warnings']}")
        
        # Final status
        print("\n=== Pipeline Completed ===")
        print(f"Status: {'SUCCESS' if summary['datasets_valid'] else 'FAILED'}")
        print(f"Total messages: {scrape_result['total_messages']}")
        print(f"Validated rows: {norm_result['normalized_rows']}")
        print(f"Text dataset size: {norm_result['text_rows']}")
        
        print("\nOutput files:")
        print(f"  • Raw data: {config.RAW_DATA_FILE}")
        print(f"  • All events: {config.ALL_EVENTS_CSV}")
        print(f"  • Text events: {config.TEXT_EVENTS_CSV}")
        print(f"  • Validation report: {config.VALIDATION_REPORT_FILE}")
        
        return 0 if summary['datasets_valid'] else 1
        
    except Exception as e:
        print(f"  ✗ Validation failed: {e}")
        return 1


def main():
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        description="YouTube Live Chat Replay Scraper for Sentiment Analysis",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    
    subparsers = parser.add_subparsers(dest='command', help='Command to execute')
    
    # Scrape command
    scrape_parser = subparsers.add_parser('scrape', help='Scrape chat messages from YouTube')
    scrape_parser.add_argument('--url', required=True, help='YouTube video URL')
    scrape_parser.add_argument('--max-messages', type=int, help='Maximum number of messages to scrape')
    scrape_parser.add_argument('--resume', action='store_true', help='Resume from existing data')
    scrape_parser.add_argument('--cookies-file', type=str, help='Path to Netscape cookies file for session')
    scrape_parser.set_defaults(func=scrape_command)
    
    # Normalize command
    normalize_parser = subparsers.add_parser('normalize', help='Normalize raw data')
    normalize_parser.add_argument('--chunk-size', type=int, default=config.CHUNK_SIZE,
                                 help=f'Chunk size for processing (default: {config.CHUNK_SIZE})')
    normalize_parser.set_defaults(func=normalize_command)
    
    # Validate command
    validate_parser = subparsers.add_parser('validate', help='Validate data quality')
    validate_parser.set_defaults(func=validate_command)
    
    # Export command
    export_parser = subparsers.add_parser('export', help='Export normalized datasets')
    export_parser.add_argument('--chunk-size', type=int, default=config.CHUNK_SIZE,
                              help=f'Chunk size for processing (default: {config.CHUNK_SIZE})')
    export_parser.set_defaults(func=export_command)
    
    # All command (complete pipeline)
    all_parser = subparsers.add_parser('all', help='Run complete pipeline: scrape → normalize → validate')
    all_parser.add_argument('--url', required=True, help='YouTube video URL')
    all_parser.add_argument('--max-messages', type=int, help='Maximum number of messages to scrape')
    all_parser.add_argument('--chunk-size', type=int, default=config.CHUNK_SIZE,
                           help=f'Chunk size for processing (default: {config.CHUNK_SIZE})')
    all_parser.add_argument('--cookies-file', type=str, help='Path to Netscape cookies file for session')
    all_parser.set_defaults(func=all_command)
    
    # Parse arguments
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        return 1
    
    try:
        return args.func(args)
    except AttributeError:
        parser.print_help()
        return 1


if __name__ == "__main__":
    sys.exit(main())