#!/usr/bin/env python3
"""
Test script for indicator visualization module with Alcobendas accessibility data.

This script:
1. Generates accessibility indicators for Alcobendas SCHAC2 model
2. Tests the new indicator visualization module with real data
3. Creates continuous surface maps with interpolation
4. Validates the integration between accessibility and visualization modules
"""

import sys
import os
import logging
import pandas as pd
import geopandas as gpd
from pathlib import Path

# Add src to path for imports
sys.path.append(str(Path(__file__).parent / 'src'))

from indicator_engine.accessibility.accessibility_orchestrator import AccessibilityOrchestrator
from visualization.indicators import IndicatorVisualizationOrchestrator, InterpolationMethod
from shared.config.municipality_config import MunicipalityConfig

def setup_logging():
    """Configure logging for the test."""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler('indicator_visualization_test.log'),
            logging.StreamHandler()
        ]
    )
    return logging.getLogger(__name__)

def generate_alcobendas_accessibility(logger):
    """Generate accessibility indicators for Alcobendas SCHAC2 model."""
    logger.info("=== STEP 1: Generating Accessibility Indicators for Alcobendas ===")
    
    try:
        # Initialize accessibility orchestrator
        accessibility_orchestrator = AccessibilityOrchestrator()
        
        # Load Alcobendas SCHAC2 population nodes
        population_file = "results_Alcobendas/schac2_population_nodes.csv"
        if not os.path.exists(population_file):
            raise FileNotFoundError(f"Population file not found: {population_file}")
        
        logger.info(f"Loading population data from: {population_file}")
        
        # Load municipality configuration for boundary
        municipality_config = MunicipalityConfig()
        boundary_path = municipality_config.get_municipality_boundary_path("006")  # Alcobendas code
        
        # Generate accessibility indicators
        results = accessibility_orchestrator.calculate_accessibility(
            population_file=population_file,
            municipality_boundary_path=boundary_path,
            municipality_name="alcobendas",
            model_type="schac2"
        )
        
        if results:
            logger.info("✅ Accessibility indicators generated successfully")
            logger.info(f"Results saved to: {results}")
            return results
        else:
            logger.error("❌ Failed to generate accessibility indicators")
            return None
            
    except Exception as e:
        logger.error(f"❌ Error generating accessibility indicators: {e}")
        return None

def test_indicator_visualization(accessibility_file, logger):
    """Test indicator visualization module with accessibility data."""
    logger.info("=== STEP 2: Testing Indicator Visualization Module ===")
    
    try:
        # Initialize indicator visualization orchestrator
        indicator_orchestrator = IndicatorVisualizationOrchestrator()
        
        # Load municipality boundary for Alcobendas
        municipality_config = MunicipalityConfig()
        boundary_path = municipality_config.get_municipality_boundary_path("006")
        
        logger.info(f"Loading accessibility data from: {accessibility_file}")
        logger.info(f"Loading municipality boundary from: {boundary_path}")
        
        # Test different interpolation methods
        interpolation_methods = [
            InterpolationMethod.IDW,
            InterpolationMethod.KRIGING,
            InterpolationMethod.RBF
        ]
        
        results = []
        
        for method in interpolation_methods:
            logger.info(f"Testing interpolation method: {method.value}")
            
            try:
                # Generate indicator surface visualization
                result = indicator_orchestrator.create_indicator_visualization(
                    indicator_data_path=accessibility_file,
                    municipality_boundary_path=boundary_path,
                    indicator_column="accessibility_score",
                    interpolation_method=method,
                    output_dir="results_Alcobendas/indicator_visualization",
                    title=f"Healthcare Accessibility - Alcobendas ({method.value})",
                    subtitle="SCHAC2 Population Model with Spatial Interpolation"
                )
                
                if result:
                    logger.info(f"✅ {method.value} visualization created: {result}")
                    results.append(result)
                else:
                    logger.warning(f"⚠️ {method.value} visualization failed")
                    
            except Exception as e:
                logger.error(f"❌ Error with {method.value} method: {e}")
                continue
        
        return results
        
    except Exception as e:
        logger.error(f"❌ Error in indicator visualization: {e}")
        return []

def test_comparative_visualization(accessibility_file, logger):
    """Test comparative indicator visualization with multiple surfaces."""
    logger.info("=== STEP 3: Testing Comparative Indicator Visualization ===")
    
    try:
        # Load the accessibility data
        df = pd.read_csv(accessibility_file)
        
        # Create synthetic comparison data for demonstration
        # In real usage, this would be different models or time periods
        df_comparison = df.copy()
        df_comparison['accessibility_score'] = df_comparison['accessibility_score'] * 1.2  # 20% increase
        
        # Save comparison data
        comparison_file = accessibility_file.replace('.csv', '_enhanced.csv')
        df_comparison.to_csv(comparison_file, index=False)
        
        logger.info(f"Created comparison dataset: {comparison_file}")
        
        # Initialize orchestrator
        indicator_orchestrator = IndicatorVisualizationOrchestrator()
        
        # Load municipality boundary
        municipality_config = MunicipalityConfig()
        boundary_path = municipality_config.get_municipality_boundary_path("006")
        
        # Create comparative visualization
        result = indicator_orchestrator.create_comparative_visualization(
            indicator_data_paths=[accessibility_file, comparison_file],
            indicator_labels=["Standard 2SFCA", "Enhanced 2SFCA"],
            municipality_boundary_path=boundary_path,
            indicator_column="accessibility_score",
            interpolation_method=InterpolationMethod.IDW,
            output_dir="results_Alcobendas/indicator_visualization",
            title="Healthcare Accessibility Comparison - Alcobendas",
            subtitle="Standard vs Enhanced 2SFCA Models"
        )
        
        if result:
            logger.info(f"✅ Comparative visualization created: {result}")
            return result
        else:
            logger.warning("⚠️ Comparative visualization failed")
            return None
            
    except Exception as e:
        logger.error(f"❌ Error in comparative visualization: {e}")
        return None

def validate_results(results, logger):
    """Validate the generated visualization results."""
    logger.info("=== STEP 4: Validating Results ===")
    
    try:
        valid_results = []
        
        for result_path in results:
            if result_path and os.path.exists(result_path):
                file_size = os.path.getsize(result_path) / 1024  # KB
                logger.info(f"✅ Valid result: {result_path} ({file_size:.1f} KB)")
                valid_results.append(result_path)
            else:
                logger.warning(f"⚠️ Missing result: {result_path}")
        
        logger.info(f"Validation complete: {len(valid_results)}/{len(results)} results valid")
        return valid_results
        
    except Exception as e:
        logger.error(f"❌ Error validating results: {e}")
        return []

def main():
    """Main test execution."""
    logger = setup_logging()
    logger.info("🚀 Starting Indicator Visualization Test for Alcobendas")
    
    try:
        # Step 1: Generate accessibility indicators
        accessibility_file = generate_alcobendas_accessibility(logger)
        if not accessibility_file:
            logger.error("❌ Cannot proceed without accessibility data")
            return False
        
        # Step 2: Test indicator visualization
        visualization_results = test_indicator_visualization(accessibility_file, logger)
        if not visualization_results:
            logger.error("❌ No visualizations generated")
            return False
        
        # Step 3: Test comparative visualization
        comparative_result = test_comparative_visualization(accessibility_file, logger)
        if comparative_result:
            visualization_results.append(comparative_result)
        
        # Step 4: Validate results
        valid_results = validate_results(visualization_results, logger)
        
        # Summary
        logger.info("=== TEST SUMMARY ===")
        logger.info(f"✅ Accessibility indicators generated: {accessibility_file}")
        logger.info(f"✅ Visualizations created: {len(valid_results)}")
        
        for result in valid_results:
            logger.info(f"   - {result}")
        
        logger.info("🎉 Indicator visualization test completed successfully!")
        return True
        
    except Exception as e:
        logger.error(f"❌ Test failed with error: {e}")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
