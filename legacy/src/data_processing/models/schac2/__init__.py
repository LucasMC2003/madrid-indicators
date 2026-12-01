#!/usr/bin/env python3
"""
SCHAC2 - Optimized Spatially Constrained Hierarchical Agglomerative Clustering

An optimized version of SCHAC that uses population-guided pre-clustering and 
efficient initialization strategies to significantly improve performance on 
large datasets while maintaining spatial coherence and clustering quality.

Key Optimizations:
- Population-guided initialization starting with most populated nodes
- Pre-clustering of contiguous same-type cells up to population thresholds
- Reduced search space through intelligent node prioritization
- Optimized spatial graph operations
- Early termination strategies

Modules:
- population_guided_init: Population-guided initialization and pre-clustering
- optimized_clustering: Fast hierarchical clustering with reduced complexity
- spatial_optimization: Optimized spatial analysis and graph operations
- schac2_model: Main orchestrator with performance optimizations
"""

from .population_guided_init import (
    PopulationGuidedInitializer,
    PreClusteringResult,
    PopulationNode,
    PreClusteringConfig
)

from .optimized_clustering import (
    OptimizedClusteringCore,
    FastClusteringResult,
    OptimizedMergeStep
)

from .spatial_optimization import (
    OptimizedSpatialAnalyzer,
    FastSpatialGraph,
    SpatialOptimizer
)

from .schac2_model import (
    SCHAC2Model,
    SCHAC2Config,
    SCHAC2Result
)

__all__ = [
    # Population-guided initialization
    'PopulationGuidedInitializer',
    'PreClusteringResult', 
    'PopulationNode',
    'PreClusteringConfig',
    
    # Optimized clustering
    'OptimizedClusteringCore',
    'FastClusteringResult',
    'OptimizedMergeStep',
    
    # Spatial optimization
    'OptimizedSpatialAnalyzer',
    'FastSpatialGraph',
    'SpatialOptimizer',
    
    # Main model
    'SCHAC2Model',
    'SCHAC2Config', 
    'SCHAC2Result'
]

__version__ = "2.0.0"
__author__ = "TFG Engine"
__description__ = "Optimized Spatially Constrained Hierarchical Agglomerative Clustering"
