#!/usr/bin/env python3
"""
Batch Processing Script for All Municipalities

This script processes all available municipalities through the complete pipeline:
- Dasymetric Model
- K-means Clustering
- SCHAC (Spatially Constrained Hierarchical Agglomerative Clustering)
- SCHAC2 (Optimized SCHAC)

Usage:
    python run_batch_processing.py [options]

Options:
    --municipalities: Comma-separated list of municipality codes to process (e.g., "001,006,007")
    --population-threshold: Minimum population threshold for processing
    --max-workers: Number of parallel workers (default: 4)
    --skip-existing: Skip municipalities with existing output directories (default: True)
    --models: Comma-separated list of models to run (dasymetric,kmeans,schac,schac2)
    --output-dir: Output directory for results (default: outputs/processed_municipalities)
"""

import sys
import argparse
from pathlib import Path
import logging
from datetime import datetime

# Add project root to path
project_root = Path(__file__).parent.parent.parent
sys.path.append(str(project_root))

from src.processed_data.batch_processor import BatchProcessor, BatchConfig
from src.processed_data.municipality_processor import ProcessingConfig
from src.processed_data.data_loader import MunicipalityDataLoader

def setup_logging(log_level: str = "INFO"):
    """Setup logging configuration"""
    logging.basicConfig(
        level=getattr(logging, log_level.upper()),
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.StreamHandler(sys.stdout)
        ]
    )

def parse_arguments():
    """Parse command line arguments"""
    parser = argparse.ArgumentParser(
        description="Batch process municipalities through all models",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__
    )
    
    parser.add_argument(
        '--municipalities',
        type=str,
        help='Comma-separated list of municipality codes to process (e.g., "001,006,007")'
    )
    
    parser.add_argument(
        '--population-threshold',
        type=int,
        help='Minimum population threshold for processing'
    )
    
    parser.add_argument(
        '--max-workers',
        type=int,
        default=4,
        help='Number of parallel workers (default: 4)'
    )
    
    parser.add_argument(
        '--skip-existing',
        action='store_true',
        default=True,
        help='Skip municipalities with existing output directories'
    )
    
    parser.add_argument(
        '--no-skip-existing',
        action='store_false',
        dest='skip_existing',
        help='Process all municipalities, even if output directories exist'
    )
    
    parser.add_argument(
        '--models',
        type=str,
        default='dasymetric,kmeans,schac2',
        help='Comma-separated list of models to run (dasymetric,kmeans,schac2). Note: schac is disabled due to inefficiency'
    )
    
    parser.add_argument(
        '--output-dir',
        type=str,
        default='outputs/processed_municipalities',
        help='Output directory for results (default: outputs/processed_municipalities)'
    )
    
    parser.add_argument(
        '--log-level',
        type=str,
        default='INFO',
        choices=['DEBUG', 'INFO', 'WARNING', 'ERROR'],
        help='Logging level (default: INFO)'
    )
    
    parser.add_argument(
        '--dry-run',
        action='store_true',
        help='Show what would be processed without actually processing'
    )
    
    parser.add_argument(
        '--auto-confirm',
        action='store_true',
        help='Automatically confirm processing without user prompt (for background execution)'
    )
    
    return parser.parse_args()

def main():
    """Main execution function"""
    args = parse_arguments()
    
    # Setup logging
    setup_logging(args.log_level)
    logger = logging.getLogger(__name__)
    
    # Define paths
    raw_data_dir = project_root / "Raw-data"
    population_csv_path = project_root / "municipality_population_2021.csv"
    output_base_dir = project_root / args.output_dir
    
    logger.info("🚀 Starting Batch Processing for All Municipalities")
    logger.info(f"📁 Raw data directory: {raw_data_dir}")
    logger.info(f"📊 Population data: {population_csv_path}")
    logger.info(f"💾 Output directory: {output_base_dir}")
    
    # Validate input paths
    if not raw_data_dir.exists():
        logger.error(f"Raw data directory not found: {raw_data_dir}")
        sys.exit(1)
    
    if not population_csv_path.exists():
        logger.error(f"Population CSV not found: {population_csv_path}")
        sys.exit(1)
    
    # Parse municipality filter
    municipality_filter = None
    if args.municipalities:
        municipality_filter = [code.strip().zfill(3) for code in args.municipalities.split(',')]
        logger.info(f"🎯 Processing specific municipalities: {municipality_filter}")
    
    # Parse models to run
    models_to_run = [model.strip().lower() for model in args.models.split(',')]
    valid_models = {'dasymetric', 'kmeans', 'schac', 'schac2'}
    invalid_models = set(models_to_run) - valid_models
    
    if invalid_models:
        logger.error(f"Invalid models specified: {invalid_models}. Valid models: {valid_models}")
        sys.exit(1)
    
    logger.info(f"🔧 Models to run: {models_to_run}")
    
    # Create processing configuration
    processing_config = ProcessingConfig(
        output_base_dir=output_base_dir,
        create_subdirectories=True,
        run_dasymetric='dasymetric' in models_to_run,
        run_kmeans='kmeans' in models_to_run,
        run_schac='schac' in models_to_run,
        run_schac2='schac2' in models_to_run,
        # Dasymetric settings
        dasymetric_cell_size=25.0,
        dasymetric_crs="EPSG:25830",
        # K-means settings
        kmeans_k_range=(2, 15),
        kmeans_method="elbow",
        kmeans_generate_voronoi=True,
        # SCHAC settings
        schac_min_clusters=3,
        schac_max_clusters=20,
        schac_population_weight=0.3,
        # SCHAC2 settings
        schac2_top_n_priority=50,
        schac2_population_threshold_pct=0.05,
        schac2_min_clusters=5,
        schac2_max_clusters=25,
        # Performance settings
        max_processing_time_minutes=120,
        enable_detailed_logging=args.log_level == 'DEBUG'
    )
    
    # Create batch configuration
    batch_config = BatchConfig(
        raw_data_dir=raw_data_dir,
        population_csv_path=population_csv_path,
        output_base_dir=output_base_dir,
        processing_config=processing_config,
        max_workers=args.max_workers,
        municipality_filter=municipality_filter,
        population_threshold=args.population_threshold,
        skip_existing=args.skip_existing,
        log_level=args.log_level,
        save_progress=True
    )
    
    # Initialize batch processor
    batch_processor = BatchProcessor(batch_config)
    
    # Get municipalities to process
    municipalities_to_process = batch_processor.get_municipalities_to_process()
    
    if not municipalities_to_process:
        logger.warning("⚠️  No municipalities to process based on current filters")
        return
    
    # Show summary
    total_population = sum(m.population for m in municipalities_to_process)
    logger.info(f"📋 Found {len(municipalities_to_process)} municipalities to process")
    logger.info(f"👥 Total population: {total_population:,}")
    logger.info(f"⚡ Using {args.max_workers} parallel workers")
    
    if args.population_threshold:
        logger.info(f"🔢 Population threshold: {args.population_threshold:,}")
    
    if args.skip_existing:
        logger.info("⏭️  Skipping municipalities with existing output directories")
    
    # Show sample of municipalities
    logger.info("📝 Sample municipalities to process:")
    for i, muni in enumerate(municipalities_to_process[:5]):
        logger.info(f"   {i+1}. {muni.municipality_name} (Code: {muni.municipality_code}, Pop: {muni.population:,})")
    
    if len(municipalities_to_process) > 5:
        logger.info(f"   ... and {len(municipalities_to_process) - 5} more")
    
    # Dry run mode
    if args.dry_run:
        logger.info("🔍 DRY RUN MODE - No actual processing will be performed")
        logger.info("✅ Dry run completed successfully")
        return
    
    # Confirm processing
    if not args.auto_confirm:
        try:
            response = input(f"\n🤔 Proceed with processing {len(municipalities_to_process)} municipalities? [y/N]: ")
            if response.lower() not in ['y', 'yes']:
                logger.info("❌ Processing cancelled by user")
                return
        except KeyboardInterrupt:
            logger.info("\n❌ Processing cancelled by user")
            return
        except EOFError:
            logger.info("❌ No input available, use --auto-confirm for background execution")
            return
    else:
        logger.info("🚀 Auto-confirming processing (--auto-confirm flag set)")
    
    # Run batch processing
    logger.info("🎬 Starting batch processing...")
    start_time = datetime.now()
    
    try:
        batch_result = batch_processor.run_batch_processing()
        
        # Final summary
        end_time = datetime.now()
        duration = end_time - start_time
        
        logger.info("\n" + "="*80)
        logger.info("🎉 BATCH PROCESSING COMPLETED!")
        logger.info("="*80)
        logger.info(f"📊 Results Summary:")
        logger.info(f"   • Total municipalities: {batch_result.total_municipalities}")
        logger.info(f"   • Processed: {batch_result.processed_municipalities}")
        logger.info(f"   • Successful: {batch_result.successful_municipalities}")
        logger.info(f"   • Failed: {batch_result.failed_municipalities}")
        logger.info(f"   • Skipped: {batch_result.skipped_municipalities}")
        logger.info(f"   • Success rate: {batch_result.get_success_rate():.1%}")
        logger.info(f"")
        logger.info(f"⏱️  Timing:")
        logger.info(f"   • Total time: {duration}")
        logger.info(f"   • Average per municipality: {batch_result.average_processing_time:.1f}s")
        logger.info(f"")
        logger.info(f"📈 Aggregate Statistics:")
        logger.info(f"   • Total dasymetric nodes: {batch_result.total_dasymetric_nodes:,}")
        logger.info(f"   • Total K-means clusters: {batch_result.total_kmeans_clusters}")
        logger.info(f"   • Total SCHAC clusters: {batch_result.total_schac_clusters}")
        logger.info(f"   • Total SCHAC2 clusters: {batch_result.total_schac2_clusters}")
        logger.info(f"")
        logger.info(f"💾 Output directory: {output_base_dir}")
        logger.info(f"📋 Detailed results: {output_base_dir}/batch_summary.json")
        logger.info("="*80)
        
        if batch_result.error_summary:
            logger.warning("⚠️  Error Summary:")
            for error_type, municipalities in batch_result.error_summary.items():
                logger.warning(f"   • {error_type}: {len(municipalities)} municipalities")
                for muni in municipalities[:3]:  # Show first 3
                    logger.warning(f"     - {muni}")
                if len(municipalities) > 3:
                    logger.warning(f"     - ... and {len(municipalities) - 3} more")
        
    except KeyboardInterrupt:
        logger.info("\n❌ Processing interrupted by user")
        sys.exit(1)
    except Exception as e:
        logger.error(f"❌ Batch processing failed: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
