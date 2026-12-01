"""
Indicator Engine Module

This module provides comprehensive model evaluation framework for spatial population
distribution models. It implements a functional evaluation approach that converts
all model outputs to continuous surfaces for objective comparison.

Components:
- evaluation: Core evaluation framework with 4-phase algorithm
- poi_services: Point of Interest data loading and spatial indexing
- utils: Utility functions for interpolation and adaptive KDE
"""

from .evaluation.evaluation_orchestrator import ModelEvaluationFramework
from .evaluation.data_validator import ModelDataValidator, POIDataValidator
from .evaluation.proximity_indicator import ProximityIndicator
from .evaluation.surface_generator import GridSurfaceGenerator, NodeSurfaceGenerator
from .evaluation.surface_normalizer import SurfaceNormalizer
from .evaluation.metrics_calculator import MetricsCalculator

__all__ = [
    'ModelEvaluationFramework',
    'ModelDataValidator',
    'POIDataValidator', 
    'ProximityIndicator',
    'GridSurfaceGenerator',
    'NodeSurfaceGenerator',
    'SurfaceNormalizer',
    'MetricsCalculator'
]
