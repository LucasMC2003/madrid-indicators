"""
Data Processing Module

This module is responsible for ingesting raw geospatial and demographic data
and applying selected models (node-based, dasymetric) to transform it into
"""

# Import available modules with error handling
_available_modules = []

try:
    from .models.municipality import Municipality
    _available_modules.append("Municipality")
except ImportError:
    pass

try:
    from .models.node import Node
    _available_modules.append("Node")
except ImportError:
    pass

try:
    from .models.base_processing_model import ProcessingModelBase
    _available_modules.append("ProcessingModelBase")
except ImportError:
    pass

try:
    from .etl_coordinator import ETLCoordinator
    _available_modules.append("ETLCoordinator")
except ImportError:
    pass

try:
    from .ingestion.shapefile_loader import ShapefileLoader
    _available_modules.append("ShapefileLoader")
except ImportError:
    pass

try:
    from .ingestion.archive_extractor import ArchiveExtractor
    _available_modules.append("ArchiveExtractor")
except ImportError:
    pass

try:
    from .validation.data_validator import DataValidator
    _available_modules.append("DataValidator")
except ImportError:
    pass

try:
    from .transformation.coordinate_transformer import CoordinateTransformer
    _available_modules.append("CoordinateTransformer")
except ImportError:
    pass

# Always import dasymetric model
from .models.dasymetric import DasymetricModel, DasymetricConfig, DasymetricResult
_available_modules.extend(["DasymetricModel", "DasymetricConfig", "DasymetricResult"])

__all__ = _available_modules
