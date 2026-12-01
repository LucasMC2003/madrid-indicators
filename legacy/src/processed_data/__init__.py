"""
Processed Data Module

This module provides a unified pipeline for processing multiple municipalities
with all available models (Dasymetric, K-means, SCHAC, SCHAC2).

The module creates a standardized directory structure for each municipality
and runs all models in sequence, allowing for comprehensive analysis and
comparison across different clustering approaches.
"""

from .municipality_processor import (
    MunicipalityProcessor,
    ProcessingConfig,
    ProcessingResult
)

from .batch_processor import (
    BatchProcessor,
    BatchConfig,
    BatchResult
)

from .data_loader import (
    MunicipalityDataLoader,
    MunicipalityData,
    DataValidationError
)

__all__ = [
    'MunicipalityProcessor',
    'ProcessingConfig', 
    'ProcessingResult',
    'BatchProcessor',
    'BatchConfig',
    'BatchResult',
    'MunicipalityDataLoader',
    'MunicipalityData',
    'DataValidationError'
]
