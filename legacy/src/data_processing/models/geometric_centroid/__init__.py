"""
Geometric Centroid Model Package

This package implements the geometric centroid model for population nuclei identification.
The geometric centroid represents the geographic center of a polygon, serving as a baseline
model for comparison with more sophisticated population-aware approaches.
"""

from .geometric_centroid_calculator import GeometricCentroidCalculator
from .geometric_centroid_model import GeometricCentroidModel

__all__ = ['GeometricCentroidCalculator', 'GeometricCentroidModel']
