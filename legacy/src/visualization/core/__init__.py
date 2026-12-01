"""
Core visualization components for spatial model comparison.

This module provides the foundational classes and utilities for visualizing
and comparing different spatial population models on maps.
"""

from .base_visualizer import BaseVisualizer
from .spatial_utils import SpatialUtils, VoronoiGenerator
from .style_config import StyleConfig, ModelColorScheme

__all__ = [
    'BaseVisualizer',
    'SpatialUtils', 
    'VoronoiGenerator',
    'StyleConfig',
    'ModelColorScheme'
]
