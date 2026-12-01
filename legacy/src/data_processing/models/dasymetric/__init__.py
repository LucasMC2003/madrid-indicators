#!/usr/bin/env python3
"""
Dasymetric Population Redistribution Model

A complete implementation of the 4-step dasymetric algorithm for spatial population analysis.
"""

from .data_preparation import DasymetricDataPreparator, PreparationResult
from .class_weights import DasymetricClassWeights, WeightingMethod, LandUseClass
from .population_redistribution import PopulationRedistributor, RedistributionResult
from .final_surface import PopulationSurfaceGenerator, PopulationSurface
from .dasymetric_model import DasymetricModel, DasymetricConfig, DasymetricResult, run_dasymetric_model_simple

__version__ = "1.0.0"
__author__ = "TFG Engine Development Team"

__all__ = [
    # Main model classes
    'DasymetricModel',
    'DasymetricConfig', 
    'DasymetricResult',
    
    # Step processors
    'DasymetricDataPreparator',
    'DasymetricClassWeights',
    'PopulationRedistributor',
    'PopulationSurfaceGenerator',
    
    # Result classes
    'PreparationResult',
    'WeightingMethod',
    'LandUseClass',
    'RedistributionResult',
    'PopulationSurface',
    
    # Convenience functions
    'run_dasymetric_model_simple'
]
