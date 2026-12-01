#!/usr/bin/env python3
"""
Simple test script for indicator visualization module using Alcobendas population data.

This script:
1. Loads Alcobendas SCHAC2 population nodes
2. Creates synthetic accessibility indicators based on population density
3. Tests the indicator visualization module with interpolation
4. Generates continuous surface maps with different methods
"""

import sys
import os
import logging
import pandas as pd
import numpy as np
from pathlib import Path

# Add src to path for imports
sys.path.append(str(Path(__file__).parent / 'src'))

from visualization.indicators import (
    IndicatorVisualizationOrchestrator, 
    InterpolationMethod
)

def setup_logging():
    """Configure logging for the test."""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler('indicator_visualization_simple_test.log'),
            logging.StreamHandler()
        ]
    )
    return logging.getLogger(__name__)

def create_synthetic_accessibility_data(logger):
    """Create synthetic accessibility indicators from Alcobendas population data."""
    logger.info("=== STEP 1: Creating Synthetic Accessibility Data ===")
    
    try:
        # Load Alcobendas SCHAC2 population nodes
        population_file = "results_Alcobendas/schac2_population_nodes.csv"
        if not os.path.exists(population_file):
            raise FileNotFoundError(f"Population file not found: {population_file}")
        
        logger.info(f"Loading population data from: {population_file}")
        df = pd.read_csv(population_file)
        
        logger.info(f"Loaded {len(df)} population nodes")
        logger.info(f"Columns: {list(df.columns)}")
        
        # Create synthetic accessibility indicators based on population density
        # Higher population density areas get lower accessibility (more competition)
        # Add some spatial variation and noise for realistic patterns
        
        np.random.seed(42)  # For reproducible results
        
        # Base accessibility inversely related to population density
        base_accessibility = 1.0 / (df['population_density_per_km2'] / 100000 + 1)
        
        # Add spatial clustering effect (nodes close to center get higher accessibility)
        center_x = df['centroid_x'].mean()
        center_y = df['centroid_y'].mean()
        
        # Calculate distance from center
        distance_from_center = np.sqrt(
            (df['centroid_x'] - center_x)**2 + 
            (df['centroid_y'] - center_y)**2
        )
        
        # Normalize distance and create accessibility boost for central areas
        max_distance = distance_from_center.max()
        centrality_boost = 1 - (distance_from_center / max_distance) * 0.5
        
        # Combine base accessibility with centrality and add noise
        accessibility_score = (
            base_accessibility * centrality_boost + 
            np.random.normal(0, 0.001, len(df))  # Small random variation
        )
        
        # Ensure positive values and scale to reasonable range (0-1)
        accessibility_score = np.clip(accessibility_score, 0.001, None)
        accessibility_score = accessibility_score / accessibility_score.max()
        
        # Add accessibility score to dataframe
        df['accessibility_score'] = accessibility_score
        
        # Create output file
        output_file = "results_Alcobendas/alcobendas_accessibility_synthetic.csv"
        df.to_csv(output_file, index=False)
        
        logger.info(f"✅ Synthetic accessibility data created: {output_file}")
        logger.info(f"Accessibility score range: {accessibility_score.min():.4f} - {accessibility_score.max():.4f}")
        logger.info(f"Mean accessibility: {accessibility_score.mean():.4f}")
        
        return output_file
        
    except Exception as e:
        logger.error(f"❌ Error creating synthetic data: {e}")
        return None

def test_single_indicator_visualization(accessibility_file, logger):
    """Test single indicator visualization with different interpolation methods."""
    logger.info("=== STEP 2: Testing Single Indicator Visualizations ===")
    
    try:
        # Initialize indicator visualization orchestrator
        indicator_orchestrator = IndicatorVisualizationOrchestrator(
            municipality="alcobendas",
            output_dir="results_Alcobendas/indicator_visualization"
        )
        
        # Municipality boundary path for Alcobendas
        boundary_path = "Raw-data/28_UA_17012025_SHP/28006uA 28014 ALCOBENDAS/28006.shp"
        
        if not os.path.exists(boundary_path):
            logger.warning(f"Boundary file not found: {boundary_path}")
            logger.info("Proceeding without boundary clipping")
            boundary_path = None
        
        # Test different interpolation methods
        interpolation_methods = [
            InterpolationMethod.IDW,
            InterpolationMethod.LINEAR,
            InterpolationMethod.CUBIC
        ]
        
        results = []
        
        for method in interpolation_methods:
            logger.info(f"Testing interpolation method: {method.value}")
            
            try:
                # First load the indicator data
                success = indicator_orchestrator.load_indicator_data(
                    indicator_name="healthcare_accessibility",
                    data_path=accessibility_file,
                    indicator_column="accessibility_score"
                )
                
                if not success:
                    logger.error(f"Failed to load indicator data for {method.value}")
                    continue
                
                # Generate surface
                surface_success = indicator_orchestrator.generate_indicator_surface(
                    indicator_name="healthcare_accessibility",
                    interpolation_method=method,
                    grid_resolution=100,
                    municipality_boundary_path=boundary_path
                )
                
                if not surface_success:
                    logger.error(f"Failed to generate surface for {method.value}")
                    continue
                
                # Create visualization
                result = indicator_orchestrator.create_indicator_visualization(
                    indicator_name="healthcare_accessibility",
                    color_scheme="accessibility",
                    title=f"Healthcare Accessibility - Alcobendas ({method.value})",
                    show_contours=True,
                    show_nodes=True
                )
                
                if result:
                    logger.info(f"✅ {method.value} visualization created successfully")
                    results.append(result)
                else:
                    logger.warning(f"⚠️ {method.value} visualization failed")
                    
            except Exception as e:
                logger.error(f"❌ Error with {method.value} method: {e}")
                continue
        
        return results
        
    except Exception as e:
        logger.error(f"❌ Error in single indicator visualization: {e}")
        return []

def test_surface_statistics(accessibility_file, logger):
    """Test surface generation and statistics calculation."""
    logger.info("=== STEP 3: Testing Surface Statistics ===")
    
    try:
        from visualization.indicators.interpolation_engine import InterpolationEngine
        from visualization.indicators.surface_generator import SurfaceGenerator
        
        # Load data
        df = pd.read_csv(accessibility_file)
        
        # Extract coordinates and values
        x = df['centroid_x'].values
        y = df['centroid_y'].values
        values = df['accessibility_score'].values
        
        logger.info(f"Testing with {len(values)} data points")
        
        # Test interpolation engine
        interpolation_engine = InterpolationEngine()
        
        # Generate interpolated grid
        grid_x, grid_y, grid_values = interpolation_engine.interpolate(
            x, y, values, 
            method=InterpolationMethod.IDW,
            grid_resolution=50
        )
        
        logger.info(f"✅ Interpolation completed: {grid_x.shape} grid")
        
        # Test surface generator
        surface_generator = SurfaceGenerator()
        
        # Generate surface
        surface_data = surface_generator.generate_surface(
            grid_x, grid_y, grid_values,
            crs="EPSG:25830"  # UTM Zone 30N for Madrid
        )
        
        # Calculate statistics
        stats = surface_generator.calculate_surface_statistics(surface_data)
        
        logger.info("✅ Surface statistics:")
        for key, value in stats.items():
            if isinstance(value, float):
                logger.info(f"   {key}: {value:.6f}")
            else:
                logger.info(f"   {key}: {value}")
        
        return True
        
    except Exception as e:
        logger.error(f"❌ Error in surface statistics test: {e}")
        return False

def validate_results(results, logger):
    """Validate the generated visualization results."""
    logger.info("=== STEP 4: Validating Results ===")
    
    try:
        valid_results = []
        
        for result_path in results:
            if result_path and os.path.exists(result_path):
                file_size = os.path.getsize(result_path) / 1024  # KB
                logger.info(f"✅ Valid result: {os.path.basename(result_path)} ({file_size:.1f} KB)")
                valid_results.append(result_path)
            else:
                logger.warning(f"⚠️ Missing result: {result_path}")
        
        # Check output directory
        output_dir = "results_Alcobendas/indicator_visualization"
        if os.path.exists(output_dir):
            all_files = os.listdir(output_dir)
            logger.info(f"Output directory contains {len(all_files)} files:")
            for file in sorted(all_files):
                logger.info(f"   - {file}")
        
        logger.info(f"Validation complete: {len(valid_results)}/{len(results)} results valid")
        return valid_results
        
    except Exception as e:
        logger.error(f"❌ Error validating results: {e}")
        return []

def main():
    """Main test execution."""
    logger = setup_logging()
    logger.info("🚀 Starting Simple Indicator Visualization Test for Alcobendas")
    
    try:
        # Step 1: Create synthetic accessibility data
        accessibility_file = create_synthetic_accessibility_data(logger)
        if not accessibility_file:
            logger.error("❌ Cannot proceed without accessibility data")
            return False
        
        # Step 2: Test single indicator visualizations
        visualization_results = test_single_indicator_visualization(accessibility_file, logger)
        if not visualization_results:
            logger.error("❌ No visualizations generated")
            return False
        
        # Step 3: Test surface statistics
        stats_success = test_surface_statistics(accessibility_file, logger)
        if not stats_success:
            logger.warning("⚠️ Surface statistics test failed")
        
        # Step 4: Validate results
        valid_results = validate_results(visualization_results, logger)
        
        # Summary
        logger.info("=== TEST SUMMARY ===")
        logger.info(f"✅ Synthetic accessibility data: {accessibility_file}")
        logger.info(f"✅ Visualizations created: {len(valid_results)}")
        logger.info(f"✅ Surface statistics test: {'Passed' if stats_success else 'Failed'}")
        
        for result in valid_results:
            logger.info(f"   - {os.path.basename(result)}")
        
        logger.info("🎉 Simple indicator visualization test completed successfully!")
        return True
        
    except Exception as e:
        logger.error(f"❌ Test failed with error: {e}")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
