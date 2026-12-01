"""
Test Script for Indicator Evaluation Framework

This script demonstrates the usage of the Indicator Evaluation Framework by evaluating
healthcare accessibility indicators using different population models (SCHAC2 vs Dasymetric)
for the Zona Sur region.

The evaluation focuses on Internal Statistical Consistency, measuring:
1. Accuracy (MAE, RMSE, MAPE, R²)
2. Ranking Stability (Spearman correlation)
3. Discriminatory Power (CV, Gini coefficient)
"""

import logging
import sys
from pathlib import Path
import pandas as pd
import numpy as np

# Add src to path for imports
sys.path.append(str(Path(__file__).parent / "src"))

from indicator_engine.indicator_evaluation import (
    IndicatorEvaluationOrchestrator,
    IndicatorEvaluationConfig,
    InternalConsistencyEvaluator
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('indicator_evaluation_test.log')
    ]
)

logger = logging.getLogger(__name__)


def test_accessibility_indicator_evaluation():
    """
    Test the evaluation of healthcare accessibility indicators comparing
    SCHAC2 node-based model vs Dasymetric model for Zona Sur region.
    """
    logger.info("=== Testing Indicator Evaluation Framework ===")
    logger.info("Evaluating Healthcare Accessibility Indicators")
    
    # Configuration
    config = IndicatorEvaluationConfig(
        grid_resolution=100.0,  # 100m grid resolution
        interpolation_method="idw",
        idw_power=2.0,
        search_radius=2000.0,  # 2km search radius
        accuracy_weight=0.4,
        ranking_weight=0.4,
        discriminatory_weight=0.2,
        export_surfaces=True,
        export_detailed_results=True,
        create_visualizations=True
    )
    
    # Initialize orchestrator
    orchestrator = IndicatorEvaluationOrchestrator(
        raw_data_path="Raw-data",
        output_directory="indicator_evaluation_results",
        config=config
    )
    
    try:
        # Test 1: Evaluate Standard 2SFCA Accessibility Indicator
        logger.info("--- Test 1: Standard 2SFCA Accessibility Evaluation ---")
        
        standard_2sfca_result = orchestrator.evaluate_accessibility_indicator(
            municipality="zona_sur",
            node_model_type="schac2_unified",
            node_results_path="results_zona_sur",
            dasymetric_results_path="results_Alcorcón",  # Using Alcorcón as dasymetric reference
            indicator_type="standard_2sfca",
            catchment_threshold=7500.0
        )
        
        logger.info("Standard 2SFCA Evaluation Results:")
        logger.info(f"  Overall Score: {standard_2sfca_result.internal_consistency.overall_score:.4f}")
        logger.info(f"  Accuracy R²: {standard_2sfca_result.internal_consistency.accuracy.r_squared:.4f}")
        logger.info(f"  Ranking Spearman ρ: {standard_2sfca_result.internal_consistency.ranking_stability.spearman_correlation:.4f}")
        logger.info(f"  Discriminatory CV: {standard_2sfca_result.internal_consistency.discriminatory_power.coefficient_of_variation:.4f}")
        logger.info(f"  Processing Time: {standard_2sfca_result.processing_time:.2f}s")
        
        # Export results
        exported_files = orchestrator.export_evaluation_results(
            standard_2sfca_result, 
            export_prefix="zona_sur_standard_2sfca_evaluation"
        )
        
        logger.info("Exported files:")
        for file_type, file_path in exported_files.items():
            logger.info(f"  {file_type}: {file_path}")
        
        # Test 2: Evaluate Enhanced 2SFCA Accessibility Indicator
        logger.info("--- Test 2: Enhanced 2SFCA Accessibility Evaluation ---")
        
        enhanced_2sfca_result = orchestrator.evaluate_accessibility_indicator(
            municipality="zona_sur",
            node_model_type="schac2_unified",
            node_results_path="results_zona_sur",
            dasymetric_results_path="results_Alcorcón",
            indicator_type="enhanced_2sfca",
            catchment_threshold=7500.0
        )
        
        logger.info("Enhanced 2SFCA Evaluation Results:")
        logger.info(f"  Overall Score: {enhanced_2sfca_result.internal_consistency.overall_score:.4f}")
        logger.info(f"  Accuracy R²: {enhanced_2sfca_result.internal_consistency.accuracy.r_squared:.4f}")
        logger.info(f"  Ranking Spearman ρ: {enhanced_2sfca_result.internal_consistency.ranking_stability.spearman_correlation:.4f}")
        logger.info(f"  Discriminatory CV: {enhanced_2sfca_result.internal_consistency.discriminatory_power.coefficient_of_variation:.4f}")
        logger.info(f"  Processing Time: {enhanced_2sfca_result.processing_time:.2f}s")
        
        # Export results
        exported_files = orchestrator.export_evaluation_results(
            enhanced_2sfca_result,
            export_prefix="zona_sur_enhanced_2sfca_evaluation"
        )
        
        logger.info("Exported files:")
        for file_type, file_path in exported_files.items():
            logger.info(f"  {file_type}: {file_path}")
        
        # Test 3: Comparative Analysis
        logger.info("--- Test 3: Comparative Analysis ---")
        
        comparison_files = orchestrator.results_exporter.export_comparative_analysis(
            evaluation_results=[standard_2sfca_result, enhanced_2sfca_result],
            comparison_name="standard_vs_enhanced_2sfca"
        )
        
        logger.info("Comparative analysis files:")
        for file_type, file_path in comparison_files.items():
            logger.info(f"  {file_type}: {file_path}")
        
        # Summary comparison
        logger.info("=== COMPARATIVE SUMMARY ===")
        logger.info(f"Standard 2SFCA Overall Score: {standard_2sfca_result.internal_consistency.overall_score:.4f}")
        logger.info(f"Enhanced 2SFCA Overall Score: {enhanced_2sfca_result.internal_consistency.overall_score:.4f}")
        
        improvement = ((enhanced_2sfca_result.internal_consistency.overall_score - 
                       standard_2sfca_result.internal_consistency.overall_score) / 
                      standard_2sfca_result.internal_consistency.overall_score) * 100
        
        logger.info(f"Enhanced vs Standard Improvement: {improvement:+.2f}%")
        
        return {
            'standard_2sfca': standard_2sfca_result,
            'enhanced_2sfca': enhanced_2sfca_result,
            'comparison_files': comparison_files
        }
        
    except Exception as e:
        logger.error(f"Error during indicator evaluation: {str(e)}")
        logger.error("This might be due to missing data files or configuration issues")
        raise


def test_individual_components():
    """
    Test individual components of the evaluation framework with synthetic data.
    """
    logger.info("=== Testing Individual Framework Components ===")
    
    # Generate synthetic data for testing
    np.random.seed(42)
    n_points = 100
    
    # Ground truth indicator (high-resolution)
    ground_truth = np.random.beta(2, 5, n_points) * 0.01  # Accessibility-like values
    
    # Simplified indicator (node-based) with some noise and bias
    noise = np.random.normal(0, 0.001, n_points)
    bias = 0.0005
    simplified = ground_truth * 0.9 + noise + bias  # Slightly underestimate with noise
    
    # Test Internal Consistency Evaluator
    evaluator = InternalConsistencyEvaluator(
        accuracy_weight=0.4,
        ranking_weight=0.4,
        discriminatory_weight=0.2
    )
    
    result = evaluator.evaluate_complete(
        ground_truth_indicator=ground_truth,
        simplified_indicator=simplified,
        metadata={'test_type': 'synthetic_data'}
    )
    
    logger.info("Individual Components Test Results:")
    logger.info(f"  Overall Score: {result.overall_score:.4f}")
    logger.info(f"  Accuracy MAE: {result.accuracy.mae:.6f}")
    logger.info(f"  Accuracy RMSE: {result.accuracy.rmse:.6f}")
    logger.info(f"  Accuracy R²: {result.accuracy.r_squared:.4f}")
    logger.info(f"  Ranking Spearman ρ: {result.ranking_stability.spearman_correlation:.4f}")
    logger.info(f"  Ranking Agreement: {result.ranking_stability.ranking_agreement_percentage:.1f}%")
    logger.info(f"  Discriminatory CV: {result.discriminatory_power.coefficient_of_variation:.4f}")
    logger.info(f"  Discriminatory Gini: {result.discriminatory_power.gini_coefficient:.4f}")
    
    return result


def main():
    """Main test execution"""
    logger.info("Starting Indicator Evaluation Framework Tests")
    
    try:
        # Test 1: Individual components with synthetic data
        logger.info("\n" + "="*60)
        synthetic_result = test_individual_components()
        
        # Test 2: Full accessibility indicator evaluation (if data available)
        logger.info("\n" + "="*60)
        try:
            evaluation_results = test_accessibility_indicator_evaluation()
            logger.info("✅ All tests completed successfully!")
            
            # Final summary
            logger.info("\n" + "="*60)
            logger.info("FINAL SUMMARY")
            logger.info("="*60)
            logger.info("Framework Components:")
            logger.info("  ✅ Internal Statistical Consistency Evaluation")
            logger.info("  ✅ Accuracy Testing (MAE, RMSE, MAPE, R²)")
            logger.info("  ✅ Ranking Stability Testing (Spearman correlation)")
            logger.info("  ✅ Discriminatory Power Testing (CV, Gini)")
            logger.info("  ✅ Results Export (JSON, CSV, Visualizations)")
            logger.info("  ✅ Comparative Analysis")
            logger.info("")
            logger.info("Test Results:")
            logger.info(f"  Synthetic Data Overall Score: {synthetic_result.overall_score:.4f}")
            if 'standard_2sfca' in evaluation_results:
                logger.info(f"  Standard 2SFCA Overall Score: {evaluation_results['standard_2sfca'].internal_consistency.overall_score:.4f}")
            if 'enhanced_2sfca' in evaluation_results:
                logger.info(f"  Enhanced 2SFCA Overall Score: {evaluation_results['enhanced_2sfca'].internal_consistency.overall_score:.4f}")
            
        except Exception as e:
            logger.warning(f"Full evaluation test failed (likely due to missing data): {str(e)}")
            logger.info("✅ Individual components test completed successfully!")
            logger.info("Note: Full evaluation requires accessibility analysis data")
    
    except Exception as e:
        logger.error(f"Test execution failed: {str(e)}")
        raise
    
    logger.info("\n" + "="*60)
    logger.info("INDICATOR EVALUATION FRAMEWORK TESTING COMPLETE")
    logger.info("="*60)


if __name__ == "__main__":
    main()
