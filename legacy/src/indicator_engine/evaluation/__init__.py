"""
Evaluation Framework Module

Core components for the 4-phase model evaluation framework:
- Phase 0: Data validation
- Phase 1: Ground truth generation with proximity indicators
- Phase 2: Model surface generation (grid and node-based)
- Phase 3: Surface normalization
- Phase 4: Metrics calculation (MAE, RMSE, SSIM)
"""

from .data_validator import ModelDataValidator, POIDataValidator
from .proximity_indicator import ProximityIndicator
from .surface_generator import GridSurfaceGenerator, NodeSurfaceGenerator
from .surface_normalizer import SurfaceNormalizer
from .metrics_calculator import MetricsCalculator
from .evaluation_orchestrator import ModelEvaluationFramework
from .visualization_framework import EvaluationVisualizer, VisualizationIntegrator

__all__ = [
    'ModelDataValidator',
    'POIDataValidator',
    'ProximityIndicator',
    'GridSurfaceGenerator',
    'NodeSurfaceGenerator',
    'SurfaceNormalizer',
    'MetricsCalculator',
    'ModelEvaluationFramework',
    'EvaluationVisualizer',
    'VisualizationIntegrator'
]
