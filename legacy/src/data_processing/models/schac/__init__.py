#!/usr/bin/env python3
"""
SCHAC (Spatially Constrained Hierarchical Agglomerative Clustering) Module

This module implements a custom hierarchical agglomerative clustering algorithm
designed specifically for urban spatial data analysis. It respects spatial
contiguity and land-use constraints to create meaningful population clusters.

The SCHAC algorithm consists of the following components:
1. Initialization - Convert dasymetric cells to micro-clusters
2. Spatial Analysis - Detect contiguity and compute distances
3. Hierarchical Clustering - Constrained agglomerative clustering
4. Dendrogram Analysis - Optimal cluster selection
5. Post-processing - Island absorption and refinement
6. Output Generation - Population-weighted centroids

Key Features:
- Spatial contiguity constraints (Queen's case)
- Land-use compatibility constraints
- Average linkage distance criterion
- Inconsistency coefficient for optimal cluster selection
- Two post-processing strategies (Option A & Option B)
- Population-weighted centroid calculation
"""

from .initialization import (
    MicroCluster,
    ClusterInitializer,
    InitializationResult
)

from .spatial_analysis import (
    ContiguityAnalyzer,
    DistanceCalculator,
    SpatialGraph
)

from .clustering_core import (
    SCHACClusteringCore,
    ClusteringResult,
    MergeStep
)

from .dendrogram_analysis import (
    DendrogramAnalyzer,
    OptimalCutResult,
    InconsistencyAnalysis
)

from .post_processing import (
    PostProcessor,
    RefinementStrategy,
    RefinementResult
)

from .schac_model import (
    SCHACModel,
    SCHACConfig,
    SCHACResult
)

__all__ = [
    # Initialization
    'MicroCluster',
    'ClusterInitializer', 
    'InitializationResult',
    
    # Spatial Analysis
    'ContiguityAnalyzer',
    'DistanceCalculator',
    'SpatialGraph',
    
    # Clustering Core
    'SCHACClusteringCore',
    'ClusteringResult',
    'MergeStep',
    
    # Dendrogram Analysis
    'DendrogramAnalyzer',
    'OptimalCutResult',
    'InconsistencyAnalysis',
    
    # Post-processing
    'PostProcessor',
    'RefinementStrategy',
    'RefinementResult',
    
    # Main Model
    'SCHACModel',
    'SCHACConfig',
    'SCHACResult'
]

__version__ = "1.0.0"
__author__ = "TFG Engine"
__description__ = "Spatially Constrained Hierarchical Agglomerative Clustering for Urban Analysis"
