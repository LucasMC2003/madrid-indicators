"""
Data Processing Models

Contains the core data model classes and processing model implementations.
"""

# Import available modules
try:
    from .municipality import Municipality
    _has_municipality = True
except ImportError:
    _has_municipality = False

try:
    from .node import Node
    _has_node = True
except ImportError:
    _has_node = False

try:
    from .base_processing_model import ProcessingModelBase
    _has_base_model = True
except ImportError:
    _has_base_model = False

# Import dasymetric model
from .dasymetric import DasymetricModel, DasymetricConfig, DasymetricResult

# Build __all__ list dynamically
__all__ = ["DasymetricModel", "DasymetricConfig", "DasymetricResult"]

if _has_municipality:
    __all__.append("Municipality")
if _has_node:
    __all__.append("Node")
if _has_base_model:
    __all__.append("ProcessingModelBase")
