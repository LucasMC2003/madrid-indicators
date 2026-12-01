#!/usr/bin/env python3
"""
Test script for comprehensive visualization framework with Alcobendas data.
Generates all visualization types: single model, comparison, grid, and comprehensive suite.
"""

import logging
import sys
import os
from pathlib import Path

# Add src to path for imports
sys.path.append(str(Path(__file__).parent / "src"))

from visualization import (
    VisualizationOrchestrator,
    ModelType,
    StyleConfig
)
from shared.config.paths import (
    alcobendas_dir,
    resolve_first_existing,
)

def setup_logging():
    """Configure logging for visualization testing."""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    return logging.getLogger(__name__)

def test_single_model_visualizations(orchestrator, logger):
    """Test individual model visualizations."""
    logger.info("=== Testing Single Model Visualizations ===")
    
    # Test SCHAC2 model
    try:
        logger.info("Generating SCHAC2 single model visualization...")
        orchestrator.create_single_model_visualization(
            model_name="schac2",
            output_path=str(alcobendas_dir() / "alcobendas_schac2_single_model.png"),
            title="Alcobendas - SCHAC2 Population Model",
            show_nodes=True,
            show_areas=True,
            show_labels=False,
            show_legend=True
        )
        logger.info("✅ SCHAC2 single model visualization completed")
    except Exception as e:
        logger.error(f"❌ SCHAC2 single model failed: {e}")
    
    # Test K-means model
    try:
        logger.info("Generating K-means single model visualization...")
        orchestrator.create_single_model_visualization(
            model_name="kmeans",
            output_path=str(alcobendas_dir() / "alcobendas_kmeans_single_model.png"),
            title="Alcobendas - K-means Clustering Model",
            show_nodes=True,
            show_areas=True,
            show_labels=False,
            show_legend=True
        )
        logger.info("✅ K-means single model visualization completed")
    except Exception as e:
        logger.error(f"❌ K-means single model failed: {e}")
    
    # Test Dasymetric model (with complexity handling)
    try:
        logger.info("Generating Dasymetric single model visualization...")
        orchestrator.create_single_model_visualization(
            model_name="dasymetric",
            output_path=str(alcobendas_dir() / "alcobendas_dasymetric_single_model.png"),
            title="Alcobendas - Dasymetric Population Model",
            show_nodes=True,
            show_areas=False,  # Avoid clutter with many parcels
            show_labels=False,
            show_legend=True
        )
        logger.info("✅ Dasymetric single model visualization completed")
    except Exception as e:
        logger.error(f"❌ Dasymetric single model failed: {e}")
    
    # Test Centroid model
    try:
        logger.info("Generating Centroid single model visualization...")
        orchestrator.create_single_model_visualization(
            model_name="centroid",
            output_path=str(alcobendas_dir() / "alcobendas_centroid_single_model.png"),
            title="Alcobendas - Centroid Population Model",
            show_nodes=True,
            show_areas=True,
            show_labels=False,
            show_legend=True
        )
        logger.info("✅ Centroid single model visualization completed")
    except Exception as e:
        logger.error(f"❌ Centroid single model failed: {e}")

def test_comparison_visualizations(orchestrator, logger):
    """Test model comparison visualizations."""
    logger.info("=== Testing Comparison Visualizations ===")
    
    # SCHAC2 vs K-means comparison
    try:
        logger.info("Generating SCHAC2 vs K-means comparison...")
        orchestrator.create_comparison_visualization(
            model1_name="schac2",
            model2_name="kmeans",
            comparison_mode="overlay",
            output_path=str(alcobendas_dir() / "alcobendas_schac2_vs_kmeans_overlay.png"),
            title="Alcobendas - SCHAC2 vs K-means Comparison"
        )
        logger.info("✅ SCHAC2 vs K-means comparison completed")
    except Exception as e:
        logger.error(f"❌ SCHAC2 vs K-means comparison failed: {e}")
    
    # Side-by-side comparison
    try:
        logger.info("Generating side-by-side comparison...")
        orchestrator.create_comparison_visualization(
            model1_name="schac2",
            model2_name="kmeans",
            comparison_mode="side_by_side",
            output_path=str(alcobendas_dir() / "alcobendas_schac2_vs_kmeans_side_by_side.png"),
            title="Alcobendas - Model Comparison Side by Side"
        )
        logger.info("✅ Side-by-side comparison completed")
    except Exception as e:
        logger.error(f"❌ Side-by-side comparison failed: {e}")

def test_multi_model_grid(orchestrator, logger):
    """Test multi-model grid visualization."""
    logger.info("=== Testing Multi-Model Grid Visualization ===")
    
    try:
        logger.info("Generating multi-model grid...")
        orchestrator.create_grid_visualization(
            output_path="results_Alcobendas/alcobendas_all_models_grid.png",
            # Keep existing filename for suite grid; legacy-compatible name can be adjusted later
            title="Alcobendas - All Population Models Comparison",
            show_statistics=True,
            grid_layout=None
        )
        logger.info("✅ Multi-model grid visualization completed")
    except Exception as e:
        logger.error(f"❌ Multi-model grid failed: {e}")

def test_comprehensive_suite(orchestrator, logger):
    """Test comprehensive visualization suite generation."""
    logger.info("=== Testing Comprehensive Visualization Suite ===")
    
    try:
        logger.info("Generating comprehensive visualization suite...")
        results = orchestrator.create_comprehensive_visualization_suite(
            output_dir=str(alcobendas_dir() / "visualization_suite")
        )
        
        logger.info("✅ Comprehensive suite completed")
        logger.info(f"Generated {len(results)} visualizations:")
        for viz_type, path in results.items():
            logger.info(f"  - {viz_type}: {path}")
            
    except Exception as e:
        logger.error(f"❌ Comprehensive suite failed: {e}")

def main():
    """Main test function."""
    logger = setup_logging()
    logger.info("Starting Alcobendas visualization framework testing...")
    
    # Initialize orchestrator with Alcobendas data
    try:
        orchestrator = VisualizationOrchestrator(
            municipality="alcobendas",
            output_dir="results_Alcobendas"
        )
        logger.info("✅ Visualization orchestrator initialized")
        
        # Load available models
        logger.info("Loading available models...")
        
        # Load SCHAC2 model
        try:
            orchestrator.load_model_data(
                model_name="schac2",
                model_type=ModelType.SCHAC2,
                data_path=str(resolve_first_existing(
                    Path("results/results_Alcobendas/schac2_population_nodes.csv"),
                    Path("results_Alcobendas/schac2_population_nodes.csv"),
                ))
            )
            logger.info("✅ SCHAC2 model loaded")
        except Exception as e:
            logger.error(f"❌ Failed to load SCHAC2: {e}")
        
        # Load K-means model
        try:
            orchestrator.load_model_data(
                model_name="kmeans",
                model_type=ModelType.KMEANS,
                data_path=str(resolve_first_existing(
                    Path("results/results_Alcobendas/kmeans_clusters.csv"),
                    Path("results_Alcobendas/kmeans_clusters.csv"),
                ))
            )
            logger.info("✅ K-means model loaded")
        except Exception as e:
            logger.error(f"❌ Failed to load K-means: {e}")
        
        # Load Dasymetric model
        try:
            orchestrator.load_model_data(
                model_name="dasymetric",
                model_type=ModelType.DASYMETRIC,
                data_path=str(resolve_first_existing(
                    Path("results/results_Alcobendas/alcobendas_nodes.csv"),
                    Path("results_Alcobendas/alcobendas_nodes.csv"),
                ))
            )
            logger.info("✅ Dasymetric model loaded")
        except Exception as e:
            logger.error(f"❌ Failed to load Dasymetric: {e}")
        
        # Load Centroid model
        try:
            orchestrator.load_model_data(
                model_name="centroid",
                model_type=ModelType.CENTROID,
                data_path="results_Alcobendas/cluster_centroids.csv"
            )
            logger.info("✅ Centroid model loaded")
        except Exception as e:
            logger.error(f"❌ Failed to load Centroid: {e}")
        
        # Create output directory
        os.makedirs(str(alcobendas_dir() / "visualization_suite"), exist_ok=True)
        
        # Run all tests
        test_single_model_visualizations(orchestrator, logger)
        test_comparison_visualizations(orchestrator, logger)
        test_multi_model_grid(orchestrator, logger)
        test_comprehensive_suite(orchestrator, logger)
        
        logger.info("🎉 All Alcobendas visualization tests completed!")
        
    except Exception as e:
        logger.error(f"❌ Failed to initialize orchestrator: {e}")
        return 1
    
    return 0

if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)
