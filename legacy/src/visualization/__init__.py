"""
Spatial model visualization framework.

This module provides comprehensive visualization capabilities for spatial population
distribution models, including single model views, comparisons, and multi-model grids,
as well as continuous indicator surface visualizations.

Components:
- VisualizationOrchestrator: Main coordinator for all visualization types
- ModelType: Enumeration of supported spatial model types  
- StyleConfig: Centralized styling and color scheme management
- Core utilities: BaseVisualizer, SpatialUtils for common functionality
- Specialized visualizers: SingleModel, Comparison, MultiModelGrid
- Indicator visualizations: Continuous surface maps with interpolation
"""

from .visualization_orchestrator import VisualizationOrchestrator
from .core.style_config import ModelType, StyleConfig
from .visualizers.single_model import SingleModelVisualizer
from .visualizers.comparison import ComparisonVisualizer
from .visualizers.multi_model_grid import MultiModelGridVisualizer

# Import indicator visualization components
from .indicators import (
    InterpolationEngine,
    InterpolationMethod,
    IndicatorVisualizer,
    SurfaceGenerator,
    IndicatorVisualizationOrchestrator
)

__all__ = [
    'VisualizationOrchestrator',
    'ModelType',
    'StyleConfig', 
    'SingleModelVisualizer',
    'ComparisonVisualizer',
    'MultiModelGridVisualizer',
    # Indicator visualization exports
    'InterpolationEngine',
    'InterpolationMethod',
    'IndicatorVisualizer',
    'SurfaceGenerator',
    'IndicatorVisualizationOrchestrator'
]
