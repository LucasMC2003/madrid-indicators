#!/usr/bin/env python3
"""
Test script to validate the complete integration of visualization tools
within the evaluation framework for Alcorcón models.
"""

import logging
import sys
import numpy as np
from pathlib import Path

# Add src to path for imports
sys.path.append(str(Path(__file__).parent / "src"))

from indicator_engine.evaluation import (
    ProximityIndicator, 
    NodeSurfaceGenerator, 
    SurfaceNormalizer, 
    MetricsCalculator,
    EvaluationVisualizer,
    VisualizationIntegrator
)
from indicator_engine.poi_services import POILoader
def setup_logging(level=logging.INFO):
    """Simple logging setup for testing."""
    logging.basicConfig(
        level=level,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[logging.StreamHandler()]
    )

def test_integrated_visualization_framework():
    """
    Test the complete integration of visualization tools within the evaluation framework.
    """
    setup_logging(level=logging.INFO)
    logger = logging.getLogger(__name__)
    
    logger.info("=== Testing Integrated Visualization Framework ===")
    
    # Test configuration
    municipality_name = "Alcorcón"
    output_dir = Path("evaluation_results") / municipality_name
    output_dir.mkdir(parents=True, exist_ok=True)
    
    try:
        # 1. Load model data
        logger.info("Step 1: Loading model data")
        
        # K-means model data
        kmeans_path = Path("results_Alcorcón/kmeans_clusters.csv")
        if not kmeans_path.exists():
            logger.error(f"K-means data not found: {kmeans_path}")
            return False
            
        # SCHAC2 model data
        schac2_path = Path("results_Alcorcón/schac2_population_nodes.csv")
        if not schac2_path.exists():
            logger.error(f"SCHAC2 data not found: {schac2_path}")
            return False
        
        logger.info("✅ Model data files found")
        
        # 2. Initialize evaluation components
        logger.info("Step 2: Initializing evaluation components")
        
        # POI data for ground truth
        poi_loader = POILoader()
        proximity_indicator = ProximityIndicator(k_neighbors=5)
        surface_generator = NodeSurfaceGenerator()
        surface_normalizer = SurfaceNormalizer()
        metrics_calculator = MetricsCalculator()
        
        # Initialize visualization framework
        visualizer = EvaluationVisualizer(output_directory=str(output_dir))
        
        logger.info("✅ All evaluation components initialized")
        
        # 3. Test visualization framework components
        logger.info("Step 3: Testing visualization framework components")
        
        # Test that all required methods exist
        required_methods = [
            'create_comprehensive_evaluation_report',
            'create_3d_surface_visualization',
            'create_2d_comparison_visualization',
            'create_metrics_visualization',
            'create_analysis_summary'
        ]
        
        for method_name in required_methods:
            if not hasattr(visualizer, method_name):
                logger.error(f"Missing method: {method_name}")
                return False
            logger.info(f"✅ Method exists: {method_name}")
        
        # 4. Test VisualizationIntegrator
        logger.info("Step 4: Testing VisualizationIntegrator")
        
        class MockEvaluationFramework:
            def __init__(self):
                self.name = "MockFramework"
        
        mock_framework = MockEvaluationFramework()
        integrated_framework = VisualizationIntegrator.integrate_with_evaluation_framework(
            mock_framework, 
            enable_visualizations=True,
            output_directory=str(output_dir)
        )
        
        # Verify integration
        if not hasattr(integrated_framework, 'visualizer'):
            logger.error("Visualization integration failed - no visualizer attribute")
            return False
        
        if not hasattr(integrated_framework, 'create_visualizations'):
            logger.error("Visualization integration failed - no create_visualizations method")
            return False
        
        logger.info("✅ VisualizationIntegrator working correctly")
        
        # 5. Test mock data visualization
        logger.info("Step 5: Testing visualization with mock data")
        
        # Create mock surfaces for testing
        grid_size = (50, 50)
        
        # Mock ground truth surface (proximity pattern)
        x, y = np.meshgrid(np.linspace(0, 1, grid_size[1]), np.linspace(0, 1, grid_size[0]))
        center_x, center_y = 0.5, 0.5
        ground_truth_surface = np.sqrt((x - center_x)**2 + (y - center_y)**2) * 1000  # Distance in meters
        
        # Transform to accessibility
        max_distance = np.max(ground_truth_surface)
        ground_truth_transformed = 1 - (ground_truth_surface / max_distance)
        
        # Mock model surfaces
        model_surfaces = {
            'kmeans': np.random.rand(*grid_size) * 0.8 + 0.1,  # Random surface [0.1, 0.9]
            'schac2': np.random.rand(*grid_size) * 0.7 + 0.2   # Random surface [0.2, 0.9]
        }
        
        # Mock metrics
        from indicator_engine.evaluation.metrics_calculator import MetricsResult
        
        mock_metrics = {
            'kmeans': MetricsResult(
                mae=0.15,
                rmse=0.22,
                ssim_score=0.75,
                ssim_components={'luminance': 0.8, 'contrast': 0.7, 'structure': 0.75},
                pixel_count=2500,
                valid_pixel_count=2500,
                processing_time=0.5,
                additional_metrics={'r_squared': 0.68, 'correlation': 0.82}
            ),
            'schac2': MetricsResult(
                mae=0.12,
                rmse=0.18,
                ssim_score=0.82,
                ssim_components={'luminance': 0.85, 'contrast': 0.8, 'structure': 0.82},
                pixel_count=2500,
                valid_pixel_count=2500,
                processing_time=0.3,
                additional_metrics={'r_squared': 0.74, 'correlation': 0.86}
            )
        }
        
        # Mock normalization results
        from indicator_engine.evaluation.surface_normalizer import NormalizationResult
        
        mock_normalization = {
            'kmeans': NormalizationResult(
                normalized_surface=model_surfaces['kmeans'],
                original_range=(0.0, 100.0),
                normalization_stats={
                    'method': 'min_max',
                    'original_min': 0.0,
                    'original_max': 100.0,
                    'normalized_min': 0.0,
                    'normalized_max': 1.0
                },
                processing_time=0.1
            ),
            'schac2': NormalizationResult(
                normalized_surface=model_surfaces['schac2'],
                original_range=(0.0, 120.0),
                normalization_stats={
                    'method': 'min_max',
                    'original_min': 0.0,
                    'original_max': 120.0,
                    'normalized_min': 0.0,
                    'normalized_max': 1.0
                },
                processing_time=0.1
            )
        }
        
        # Test bounds
        bounds = (429000, 4468000, 433000, 4472000)  # Alcorcón approximate bounds
        
        # Create comprehensive visualization report
        logger.info("Creating comprehensive visualization report...")
        
        output_files = visualizer.create_comprehensive_evaluation_report(
            ground_truth_surface=ground_truth_surface,
            ground_truth_transformed=ground_truth_transformed,
            model_surfaces=model_surfaces,
            model_metrics=mock_metrics,
            normalization_results=mock_normalization,
            bounds=bounds,
            municipality_name=municipality_name
        )
        
        # Verify all output files were created
        logger.info("Step 6: Verifying output files")
        
        expected_files = [
            '3d_visualization',
            '2d_comparison', 
            'metrics_visualization',
            'analysis_summary'
        ]
        
        for file_type in expected_files:
            if file_type not in output_files:
                logger.error(f"Missing output file type: {file_type}")
                return False
            
            file_path = Path(output_files[file_type])
            if not file_path.exists():
                logger.error(f"Output file not created: {file_path}")
                return False
            
            logger.info(f"✅ Created: {file_path.name}")
        
        # 7. Test theoretical coherence
        logger.info("Step 7: Testing theoretical coherence")
        
        # Verify that visualization framework follows evaluation phases
        evaluation_phases = [
            "Phase 0: Data validation and preprocessing",
            "Phase 1: Ground truth surface generation (proximity indicators)",
            "Phase 2: Model surface generation (KDE-based)",
            "Phase 3: Individual surface normalization", 
            "Phase 4: Metrics calculation and comparison"
        ]
        
        # Check that analysis summary includes these phases
        import json
        with open(output_files['analysis_summary'], 'r') as f:
            summary = json.load(f)
        
        if 'evaluation_framework' not in summary:
            logger.error("Analysis summary missing evaluation framework section")
            return False
        
        if 'phases' not in summary['evaluation_framework']:
            logger.error("Analysis summary missing phases information")
            return False
        
        summary_phases = summary['evaluation_framework']['phases']
        for expected_phase in evaluation_phases:
            if expected_phase not in summary_phases:
                logger.error(f"Missing evaluation phase: {expected_phase}")
                return False
        
        logger.info("✅ Theoretical coherence validated")
        
        # 8. Final validation
        logger.info("Step 8: Final validation")
        
        # Check that normalization method is documented correctly
        if summary['evaluation_summary']['normalization_method'] != 'individual':
            logger.error("Incorrect normalization method in summary")
            return False
        
        # Check that ground truth transformation is documented
        expected_transformation = "accessibility = 1 - proximity"
        if summary['evaluation_summary']['ground_truth_transformation'] != expected_transformation:
            logger.error("Incorrect ground truth transformation in summary")
            return False
        
        # Check that best model is identified
        if 'best_performing_model' not in summary['evaluation_summary']:
            logger.error("Best performing model not identified")
            return False
        
        logger.info("✅ All validation checks passed")
        
        logger.info("=== INTEGRATION TEST SUCCESSFUL ===")
        logger.info(f"✅ Visualization framework fully integrated")
        logger.info(f"✅ All components working correctly")
        logger.info(f"✅ Theoretical coherence validated")
        logger.info(f"✅ Output files created: {len(output_files)}")
        logger.info(f"📁 Results saved to: {output_dir}")
        
        return True
        
    except Exception as e:
        logger.error(f"Integration test failed: {str(e)}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = test_integrated_visualization_framework()
    sys.exit(0 if success else 1)
