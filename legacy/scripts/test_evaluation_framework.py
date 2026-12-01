#!/usr/bin/env python3
"""
Test Script for Model Evaluation Framework

Tests the complete 4-phase evaluation framework with real municipality data.
Uses Alcorcón as test case since it has complete model outputs available.
"""

import logging
import sys
import os
from pathlib import Path

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent / "src"))

from src.indicator_engine.evaluation.evaluation_orchestrator import (
    ModelEvaluationFramework, 
    create_evaluation_config
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('evaluation_test.log')
    ]
)

logger = logging.getLogger(__name__)


def test_alcorcon_evaluation():
    """Test evaluation framework with Alcorcón municipality data"""
    
    logger.info("Starting evaluation framework test with Alcorcón")
    
    # Create configuration
    config = create_evaluation_config(
        municipality_name="Alcorcón",
        results_directory="results_Alcorcón",
        output_directory="evaluation_results/Alcorcón",
        output_resolution=200.0,  # Use coarser resolution for faster testing
        k_neighbors=3,           # Reduce k for faster proximity calculation
        calculate_ssim=True      # Test full SSIM calculation
    )
    
    logger.info(f"Configuration: {config}")
    
    # Initialize framework
    framework = ModelEvaluationFramework(config)
    
    try:
        # Run complete evaluation (will use sample POI data)
        result = framework.run_complete_evaluation()
        
        # Print summary results
        logger.info("=== EVALUATION RESULTS SUMMARY ===")
        logger.info(f"Municipality: {result.municipality_name}")
        logger.info(f"Total processing time: {result.total_processing_time:.2f}s")
        
        # Print phase timings
        logger.info("\n=== PHASE TIMINGS ===")
        for phase, time_taken in result.processing_times.items():
            logger.info(f"{phase}: {time_taken:.2f}s")
        
        # Print model rankings
        logger.info("\n=== MODEL RANKINGS ===")
        rankings = result.comparison_report['summary']['rankings']
        for i, (model_name, score) in enumerate(rankings, 1):
            metrics = result.metrics_results[model_name]
            if hasattr(metrics, 'mae'):
                logger.info(f"{i}. {model_name}: score={score:.4f}, "
                           f"MAE={metrics.mae:.6f}, RMSE={metrics.rmse:.6f}, "
                           f"SSIM={metrics.ssim_score:.4f}")
            elif isinstance(metrics, dict):
                logger.info(f"{i}. {model_name}: score={score:.4f}, "
                           f"MAE={metrics.get('mae', 'N/A')}, RMSE={metrics.get('rmse', 'N/A')}, "
                           f"SSIM={metrics.get('ssim_score', 'N/A')}, Error: {metrics.get('error', 'Unknown')}")
            else:
                logger.info(f"{i}. {model_name}: score={score:.4f}, Invalid metrics object")
        
        # Print validation results
        logger.info("\n=== VALIDATION RESULTS ===")
        model_validation = result.validation_results['models']
        logger.info(f"Models validated: {model_validation.metadata['available_models'].keys()}")
        logger.info(f"Model validation: {'✓' if model_validation.is_valid else '✗'}")
        
        poi_validation = result.validation_results['poi']
        logger.info(f"POI validation: {'✓' if poi_validation.is_valid else '✗'}")
        if poi_validation.warnings:
            logger.info(f"POI warnings: {poi_validation.warnings}")
        
        # Print surface generation results
        logger.info("\n=== SURFACE GENERATION ===")
        for model_name, surface in result.model_surfaces.items():
            logger.info(f"{model_name}: {surface.surface_array.shape} "
                       f"({surface.metadata['model_type']})")
        
        # Print ground truth metadata
        logger.info("\n=== GROUND TRUTH METADATA ===")
        gt_meta = result.ground_truth_metadata
        logger.info(f"Interpolation points: {gt_meta['interpolation_points']}")
        logger.info(f"POI counts: {gt_meta['poi_counts']}")
        logger.info(f"Processing time: {gt_meta['processing_time']:.2f}s")
        
        # Print output files
        logger.info("\n=== OUTPUT FILES ===")
        for file_type, file_path in result.output_files.items():
            file_size = os.path.getsize(file_path) / 1024  # KB
            logger.info(f"{file_type}: {file_path} ({file_size:.1f} KB)")
        
        logger.info("\n=== TEST COMPLETED SUCCESSFULLY ===")
        return True
        
    except Exception as e:
        logger.error(f"Evaluation failed: {str(e)}")
        import traceback
        logger.error(traceback.format_exc())
        return False


def test_carabana_evaluation():
    """Test evaluation framework with Carabaña municipality data (smaller, rural)"""
    
    logger.info("Starting evaluation framework test with Carabaña")
    
    # Create configuration for smaller municipality
    config = create_evaluation_config(
        municipality_name="Carabaña",
        results_directory="results_Carabaña",
        output_directory="evaluation_results/Carabaña",
        output_resolution=100.0,  # Higher resolution for smaller area
        k_neighbors=5,
        calculate_ssim=True
    )
    
    # Initialize framework
    framework = ModelEvaluationFramework(config)
    
    try:
        # Run complete evaluation
        result = framework.run_complete_evaluation()
        
        # Print summary
        logger.info("=== CARABAÑA EVALUATION RESULTS ===")
        logger.info(f"Total processing time: {result.total_processing_time:.2f}s")
        
        # Print model rankings
        rankings = result.comparison_report['summary']['rankings']
        for i, (model_name, score) in enumerate(rankings, 1):
            metrics = result.metrics_results[model_name]
            logger.info(f"{i}. {model_name}: MAE={metrics.mae:.6f}, "
                       f"RMSE={metrics.rmse:.6f}, SSIM={metrics.ssim_score:.4f}")
        
        logger.info("=== CARABAÑA TEST COMPLETED ===")
        return True
        
    except Exception as e:
        logger.error(f"Carabaña evaluation failed: {str(e)}")
        return False


def validate_framework_components():
    """Test individual framework components"""
    
    logger.info("Validating framework components")
    
    try:
        # Test imports
        from src.indicator_engine.evaluation.data_validator import ModelDataValidator
        from src.indicator_engine.evaluation.proximity_indicator import ProximityCalculator
        from src.indicator_engine.evaluation.surface_generator import GridSurfaceGenerator
        from src.indicator_engine.evaluation.surface_normalizer import SurfaceNormalizer
        from src.indicator_engine.evaluation.metrics_calculator import MetricsCalculator
        from src.indicator_engine.poi_services.poi_loader import POILoader
        from src.indicator_engine.utils.interpolation import IDWInterpolator
        from src.indicator_engine.utils.adaptive_kde import AdaptiveKDE
        
        logger.info("✓ All imports successful")
        
        # Test basic component initialization
        validator = ModelDataValidator()
        calculator = ProximityCalculator()
        generator = GridSurfaceGenerator()
        normalizer = SurfaceNormalizer()
        metrics = MetricsCalculator()
        loader = POILoader()
        interpolator = IDWInterpolator()
        kde = AdaptiveKDE()
        
        logger.info("✓ All components initialized successfully")
        
        return True
        
    except Exception as e:
        logger.error(f"Component validation failed: {str(e)}")
        return False


def main():
    """Run all tests"""
    
    logger.info("Starting Model Evaluation Framework Tests")
    
    # Test 1: Component validation
    if not validate_framework_components():
        logger.error("Component validation failed, aborting tests")
        return False
    
    # Test 2: Alcorcón evaluation (comprehensive test)
    if not test_alcorcon_evaluation():
        logger.error("Alcorcón evaluation test failed")
        return False
    
    # Test 3: Carabaña evaluation (smaller municipality)
    if not test_carabana_evaluation():
        logger.error("Carabaña evaluation test failed")
        return False
    
    logger.info("🎉 ALL TESTS PASSED SUCCESSFULLY!")
    logger.info("Model Evaluation Framework is ready for production use")
    
    return True


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
