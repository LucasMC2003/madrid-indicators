#!/usr/bin/env python3
"""
K-Means Clustering Model Package

This package implements a complete K-means clustering algorithm for population data,
designed to work with dasymetric model outputs.

Main Components:
- data_preprocessing: Converts dasymetric outputs to clustering-ready format
- initialization: Implements k-means++ initialization algorithm
- clustering_core: Core K-means algorithm with population-weighted centroids
- evaluation_metrics: WCSS calculation and elbow method for optimal k selection
- kmeans_model: Main orchestrator class

The model follows the mathematical formulation:
- WCSS = Σ(j=1 to k) Σ(i∈Cj) ||xi - μj||²
- Population-weighted centroid: μ*j = Σ(pi * xi) / Σ(pi)
"""

from .data_preprocessing import KMeansDataPreprocessor, PreprocessingResult
from .initialization import KMeansInitializer, InitializationMethod
from .clustering_core import KMeansClusteringCore, ClusteringResult
from .evaluation_metrics import KMeansEvaluator, EvaluationResult
from .voronoi_regions import VoronoiRegionsGenerator, VoronoiResult
from .kmeans_model import KMeansModel, KMeansConfig, KMeansResult

__all__ = [
    'KMeansDataPreprocessor',
    'PreprocessingResult', 
    'KMeansInitializer',
    'InitializationMethod',
    'KMeansClusteringCore',
    'ClusteringResult',
    'KMeansEvaluator',
    'EvaluationResult',
    'VoronoiRegionsGenerator',
    'VoronoiResult',
    'KMeansModel',
    'KMeansConfig',
    'KMeansResult'
]
