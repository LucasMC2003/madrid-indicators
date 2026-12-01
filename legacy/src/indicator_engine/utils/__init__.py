"""
Utility Functions Module

Mathematical and computational utilities for the evaluation framework:
- Adaptive KDE with Standard Deviational Ellipse
- IDW interpolation for surface generation
- Spatial analysis helpers
"""

from .adaptive_kde import AdaptiveKDE, StandardDeviationalEllipse
from .interpolation import IDWInterpolator

__all__ = [
    'AdaptiveKDE',
    'StandardDeviationalEllipse', 
    'IDWInterpolator'
]
