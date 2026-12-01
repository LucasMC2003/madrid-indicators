#!/usr/bin/env python3
"""
Generate CSV output file with all Alcobendas nodes using parcel-based dasymetric model
"""

import sys
import os
sys.path.append('/Users/<user>/Documents/TFG/Engine/src')

import logging
from pathlib import Path
from parcel_based_dasymetric import ParcelBasedDasymetricModel, ParcelBasedDasymetricConfig

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def main():
    """Generate Alcobendas nodes CSV file"""
    logger.info("=== GENERATING ALCOBENDAS NODES CSV ===")
    
    # Configuration
    config = ParcelBasedDasymetricConfig(
        municipality_code="28006",
        expected_population=116000,
        export_formats=['csv', 'geojson', 'summary']
    )
    
    # File paths
    rural_cat_path = "/Users/<user>/Documents/TFG/Engine/Raw-data/28_R_17012025_CAT_descomprimidos/28006R_17012025.CAT"
    urban_cat_path = "/Users/<user>/Documents/TFG/Engine/Raw-data/28_U_17012025_CAT_descomprimidos/28006U_17012025.CAT"
    parcela_path = "/Users/<user>/Documents/TFG/Engine/Raw-data/28_UA_17012025_SHP/28006uA 28306 ALCOBENDAS/PARCELA.shp"
    
    # Output directory
    output_dir = "/Users/<user>/Documents/TFG/Engine/src/data_processing/models/dasymetric/alcobendas_results"
    
    # Initialize model
    model = ParcelBasedDasymetricModel(config)
    
    # Run model
    logger.info("Running parcel-based dasymetric model...")
    result = model.run_complete_model(
        rural_cat_path=rural_cat_path,
        urban_cat_path=urban_cat_path,
        parcela_path=parcela_path
    )
    
    # Export results
    logger.info("Exporting results...")
    exported_files = model.export_results(result, output_dir)
    
    # Print summary
    logger.info("=== GENERATION COMPLETE ===")
    logger.info(f"Total nodes generated: {len(result.nodes)}")
    logger.info(f"Area coverage: {result.coverage_stats['area_coverage_ratio']:.1%}")
    logger.info(f"Population conservation: {result.coverage_stats['population_conservation_ratio']:.1%}")
    logger.info(f"Processing time: {result.processing_time:.2f} seconds")
    
    logger.info("\nExported files:")
    for file_type, file_path in exported_files.items():
        logger.info(f"  {file_type}: {file_path}")
    
    logger.info("\nStrategy breakdown:")
    for strategy, count in result.coverage_stats['strategy_breakdown'].items():
        population = result.coverage_stats['strategy_population'][strategy]
        logger.info(f"  {strategy}: {count} nodes, {population:,} people")
    
    logger.info("\nValidation results:")
    for validation, passed in result.validation_results.items():
        status = "✅ PASSED" if passed else "❌ FAILED"
        logger.info(f"  {validation}: {status}")
    
    return result, exported_files

if __name__ == "__main__":
    main()
