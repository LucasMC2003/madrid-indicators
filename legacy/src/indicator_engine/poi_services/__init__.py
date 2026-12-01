"""
Point of Interest Services Module

Handles loading and spatial indexing of essential services (pharmacies, schools)
used as proxies for residential population density in the evaluation framework.
"""

from .poi_loader import POILoader
from .spatial_indexer import SpatialIndexer

__all__ = [
    'POILoader',
    'SpatialIndexer'
]
