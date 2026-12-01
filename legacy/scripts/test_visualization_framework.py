"""
Test script for the spatial model visualization framework.

This script demonstrates the visualization capabilities using Zona Sur data,
creating single model views, comparisons, and multi-model grids.
"""

import sys
import os
import logging
from pathlib import Path

# Add src to path for imports
sys.path.append(os.path.join(os.path.dirname(__file__), 'src'))

from visualization import (
    VisualizationOrchestrator, 
    ModelType,
    create_zona_sur_models_config
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def test_single_model_visualization():
    """Test single model visualization with SCHAC2 data."""
    logger.info("=== Testing Single Model Visualization ===")
    
    try:
        # Initialize orchestrator
        orchestrator = VisualizationOrchestrator("zona_sur", "test_visualization_outputs")
        
        # Load SCHAC2 model
        schac2_path = "results_zona_sur/zona_sur_schac2_unified.csv"
        if not Path(schac2_path).exists():
            logger.error(f"SCHAC2 data file not found: {schac2_path}")
            return False
        
        success = orchestrator.load_model_data(
            "SCHAC2 Unified", 
            ModelType.SCHAC2, 
            schac2_path,
            description="Unified SCHAC2 population nodes for Zona Sur"
        )
        
        if not success:
            logger.error("Failed to load SCHAC2 model")
            return False
        
        # Create single model visualization
        output_path = orchestrator.create_single_model_visualization(
            "SCHAC2 Unified",
            show_nodes=True,
            show_areas=True,
            show_population=True,
            show_labels=False
        )
        
        logger.info(f"✅ Single model visualization created: {output_path}")
        return True
        
    except Exception as e:
        logger.error(f"❌ Single model visualization failed: {str(e)}")
        return False


def test_comparison_visualization():
    """Test comparison visualization with multiple models."""
    logger.info("=== Testing Comparison Visualization ===")
    
    try:
        # Initialize orchestrator
        orchestrator = VisualizationOrchestrator("zona_sur", "test_visualization_outputs")
        
        # Load available models
        models_loaded = 0
        
        # Load SCHAC2 model
        schac2_path = "results_zona_sur/zona_sur_schac2_unified.csv"
        if Path(schac2_path).exists():
            orchestrator.load_model_data("SCHAC2 Unified", ModelType.SCHAC2, schac2_path)
            models_loaded += 1
        
        # Try to load K-means model
        kmeans_path = "outputs/kmeans_clustering_final/kmeans_clusters.csv"
        if Path(kmeans_path).exists():
            orchestrator.load_model_data("K-means Clusters", ModelType.KMEANS, kmeans_path)
            models_loaded += 1
        
        # Try to load dasymetric model (if available)
        dasymetric_path = "results_zona_sur/zona_sur_dasymetric_nodes.csv"
        if Path(dasymetric_path).exists():
            orchestrator.load_model_data("Dasymetric Nodes", ModelType.DASYMETRIC, dasymetric_path)
            models_loaded += 1
        
        if models_loaded < 2:
            logger.warning("Need at least 2 models for comparison visualization")
            return False
        
        # Get loaded model names
        model_names = list(orchestrator.loaded_models.keys())
        
        # Create overlay comparison
        output_path = orchestrator.create_comparison_visualization(
            model_names[0], model_names[1],
            comparison_mode="overlay",
            show_nodes=True,
            show_areas=True,
            show_population=True
        )
        
        logger.info(f"✅ Overlay comparison created: {output_path}")
        
        # Create side-by-side comparison
        output_path = orchestrator.create_comparison_visualization(
            model_names[0], model_names[1],
            comparison_mode="side_by_side",
            show_nodes=True,
            show_areas=True,
            show_population=True
        )
        
        logger.info(f"✅ Side-by-side comparison created: {output_path}")
        return True
        
    except Exception as e:
        logger.error(f"❌ Comparison visualization failed: {str(e)}")
        return False


def test_grid_visualization():
    """Test multi-model grid visualization."""
    logger.info("=== Testing Grid Visualization ===")
    
    try:
        # Initialize orchestrator
        orchestrator = VisualizationOrchestrator("zona_sur", "test_visualization_outputs")
        
        # Load available models using configuration
        models_config = create_zona_sur_models_config()
        loaded_count = orchestrator.load_models_from_directory(models_config)
        
        if loaded_count == 0:
            logger.error("No models loaded for grid visualization")
            return False
        
        logger.info(f"Loaded {loaded_count} models for grid visualization")
        
        # Create grid visualization
        output_path = orchestrator.create_grid_visualization(
            show_nodes=True,
            show_areas=True,
            show_population=True,
            shared_colorscale=True
        )
        
        logger.info(f"✅ Grid visualization created: {output_path}")
        return True
        
    except Exception as e:
        logger.error(f"❌ Grid visualization failed: {str(e)}")
        return False


def test_comprehensive_suite():
    """Test comprehensive visualization suite generation."""
    logger.info("=== Testing Comprehensive Visualization Suite ===")
    
    try:
        # Initialize orchestrator
        orchestrator = VisualizationOrchestrator("zona_sur", "test_visualization_outputs")
        
        # Load available models
        models_config = create_zona_sur_models_config()
        loaded_count = orchestrator.load_models_from_directory(models_config)
        
        if loaded_count == 0:
            logger.error("No models loaded for comprehensive suite")
            return False
        
        # Try to load municipality boundary
        orchestrator.load_municipality_boundary()
        
        # Create comprehensive suite
        results = orchestrator.create_comprehensive_visualization_suite(
            show_nodes=True,
            show_areas=True,
            show_population=True
        )
        
        # Report results
        total_files = sum(len(files) for files in results.values())
        logger.info(f"✅ Comprehensive suite created: {total_files} files")
        logger.info(f"  - Single models: {len(results['single_models'])}")
        logger.info(f"  - Comparisons: {len(results['comparisons'])}")
        logger.info(f"  - Grids: {len(results['grids'])}")
        
        return True
        
    except Exception as e:
        logger.error(f"❌ Comprehensive suite failed: {str(e)}")
        return False


def test_voronoi_generation():
    """Test Voronoi diagram generation for K-means visualization."""
    logger.info("=== Testing Voronoi Generation ===")
    
    try:
        from visualization.core.spatial_utils import VoronoiGenerator
        import pandas as pd
        
        # Create sample points
        sample_data = pd.DataFrame({
            'centroid_x': [433000, 434000, 435000, 436000],
            'centroid_y': [4467000, 4468000, 4469000, 4470000],
            'population': [1000, 1500, 800, 1200]
        })
        
        # Generate Voronoi regions
        voronoi_gen = VoronoiGenerator()
        voronoi_gdf = voronoi_gen.generate_voronoi_from_dataframe(sample_data)
        
        logger.info(f"✅ Generated {len(voronoi_gdf)} Voronoi regions")
        return True
        
    except Exception as e:
        logger.error(f"❌ Voronoi generation failed: {str(e)}")
        return False


def main():
    """Run all visualization framework tests."""
    logger.info("🎨 Starting Visualization Framework Tests")
    logger.info("=" * 60)
    
    # Create output directory
    output_dir = Path("test_visualization_outputs")
    output_dir.mkdir(exist_ok=True)
    
    # Run tests
    tests = [
        ("Voronoi Generation", test_voronoi_generation),
        ("Single Model Visualization", test_single_model_visualization),
        ("Comparison Visualization", test_comparison_visualization),
        ("Grid Visualization", test_grid_visualization),
        ("Comprehensive Suite", test_comprehensive_suite)
    ]
    
    results = {}
    
    for test_name, test_func in tests:
        logger.info(f"\n🧪 Running: {test_name}")
        try:
            results[test_name] = test_func()
        except Exception as e:
            logger.error(f"❌ Test '{test_name}' crashed: {str(e)}")
            results[test_name] = False
    
    # Summary
    logger.info("\n" + "=" * 60)
    logger.info("📊 TEST RESULTS SUMMARY")
    logger.info("=" * 60)
    
    passed = sum(1 for result in results.values() if result)
    total = len(results)
    
    for test_name, result in results.items():
        status = "✅ PASS" if result else "❌ FAIL"
        logger.info(f"{status} - {test_name}")
    
    logger.info(f"\n🎯 Overall: {passed}/{total} tests passed")
    
    if passed == total:
        logger.info("🎉 All visualization framework tests completed successfully!")
        logger.info(f"📁 Check outputs in: {output_dir.absolute()}")
    else:
        logger.warning(f"⚠️  {total - passed} test(s) failed")
    
    return passed == total


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
