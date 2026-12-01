#!/usr/bin/env python3
"""
Calculate healthcare accessibility for Fuenlabrada municipality using 2SFCA model.
Tests the model with SCHAC2 population distribution data.
"""

import logging
import sys
from pathlib import Path

# Add src to path for imports
sys.path.append(str(Path(__file__).parent / "src"))

from indicator_engine.accessibility import AccessibilityOrchestrator

def setup_logging():
    """Setup logging configuration."""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[logging.StreamHandler()]
    )

def main():
    """Calculate accessibility for Fuenlabrada using SCHAC2 model."""
    setup_logging()
    logger = logging.getLogger(__name__)
    
    logger.info("=== Healthcare Accessibility Analysis for Fuenlabrada ===")
    
    try:
        # Initialize orchestrator
        orchestrator = AccessibilityOrchestrator(
            raw_data_path="Raw-data",
            output_directory="accessibility_results",
            catchment_threshold=5000.0,  # 5km catchment area
            distance_method="euclidean"
        )
        
        # Run complete analysis for Fuenlabrada with SCHAC2 model
        municipality = "Fuenlabrada"
        model_type = "schac2"
        model_results_path = "results_Fuenlabrada"
        
        logger.info(f"Municipality: {municipality}")
        logger.info(f"Population model: {model_type}")
        logger.info(f"Catchment threshold: 5000m")
        
        # Check if model results exist
        results_path = Path(model_results_path)
        if not results_path.exists():
            logger.error(f"Model results directory not found: {model_results_path}")
            logger.info("Please run generate_fuenlabrada_schac2.py first to create population model data")
            return False
        
        # Run complete analysis
        analysis_results = orchestrator.run_complete_analysis(
            municipality=municipality,
            model_type=model_type,
            model_results_path=model_results_path,
            include_health_centers=True
        )
        
        # Extract results
        accessibility_result = analysis_results['accessibility_result']
        output_files = analysis_results['output_files']
        summary_stats = analysis_results['summary_statistics']
        
        # Display summary
        logger.info("=== Analysis Results Summary ===")
        logger.info(f"Total demand points: {accessibility_result.total_demand_points}")
        logger.info(f"Total supply points: {accessibility_result.total_supply_points}")
        logger.info(f"Processing time: {accessibility_result.processing_time:.2f} seconds")
        
        # Display accessibility statistics
        logger.info("=== Accessibility Statistics ===")
        logger.info(f"Min accessibility: {summary_stats['accessibility_min']:.6f}")
        logger.info(f"Max accessibility: {summary_stats['accessibility_max']:.6f}")
        logger.info(f"Mean accessibility: {summary_stats['accessibility_mean']:.6f}")
        logger.info(f"Median accessibility: {summary_stats['accessibility_median']:.6f}")
        logger.info(f"Zero accessibility points: {summary_stats['zero_accessibility_count']} ({summary_stats['zero_accessibility_percentage']:.1f}%)")
        
        # Display supply statistics
        logger.info("=== Supply Ratio Statistics ===")
        logger.info(f"Min supply ratio: {summary_stats['supply_ratio_min']:.6f}")
        logger.info(f"Max supply ratio: {summary_stats['supply_ratio_max']:.6f}")
        logger.info(f"Mean supply ratio: {summary_stats['supply_ratio_mean']:.6f}")
        
        # Display output files
        logger.info("=== Output Files ===")
        for file_type, file_path in output_files.items():
            logger.info(f"{file_type}: {file_path}")
        
        logger.info("✅ Healthcare accessibility analysis completed successfully!")
        return True
        
    except Exception as e:
        logger.error(f"Analysis failed: {str(e)}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
