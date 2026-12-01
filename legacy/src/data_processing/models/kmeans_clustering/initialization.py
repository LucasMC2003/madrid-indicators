#!/usr/bin/env python3
"""
K-Means Initialization Module

Implements k-means++ initialization algorithm for intelligent centroid selection.
Ensures well-dispersed initial centroids to improve clustering quality and convergence.
"""

import numpy as np
from typing import Tuple, Optional
from dataclasses import dataclass
from enum import Enum
import logging

logger = logging.getLogger(__name__)

class InitializationMethod(Enum):
    """Available initialization methods for K-means"""
    RANDOM = "random"
    KMEANS_PLUS_PLUS = "kmeans++"
    POPULATION_WEIGHTED = "population_weighted"

@dataclass
class InitializationResult:
    """Results from K-means initialization"""
    initial_centroids: np.ndarray
    initialization_method: InitializationMethod
    n_clusters: int
    initialization_cost: float
    iteration_count: int

class KMeansInitializer:
    """
    Handles initialization of K-means centroids using various methods.
    
    The k-means++ algorithm ensures initial centroids are well-dispersed,
    leading to better clustering results and faster convergence.
    """
    
    def __init__(self, random_state: Optional[int] = None):
        """
        Initialize the K-means initializer.
        
        Args:
            random_state: Random seed for reproducible results
        """
        self.random_state = random_state
        if random_state is not None:
            np.random.seed(random_state)
    
    def initialize_centroids(self,
                           data: np.ndarray,
                           k: int,
                           method: InitializationMethod = InitializationMethod.KMEANS_PLUS_PLUS,
                           population_weights: Optional[np.ndarray] = None) -> InitializationResult:
        """
        Initialize k centroids using the specified method.
        
        Args:
            data: Data points array of shape (n_points, n_features)
            k: Number of clusters
            method: Initialization method to use
            population_weights: Population weights for weighted initialization
            
        Returns:
            InitializationResult with initial centroids and metadata
        """
        logger.info(f"Initializing {k} centroids using {method.value} method")
        
        if k <= 0:
            raise ValueError("Number of clusters k must be positive")
        
        if k > len(data):
            raise ValueError("Number of clusters k cannot exceed number of data points")
        
        if method == InitializationMethod.RANDOM:
            return self._random_initialization(data, k)
        elif method == InitializationMethod.KMEANS_PLUS_PLUS:
            return self._kmeans_plus_plus_initialization(data, k)
        elif method == InitializationMethod.POPULATION_WEIGHTED:
            if population_weights is None:
                raise ValueError("Population weights required for population-weighted initialization")
            return self._population_weighted_initialization(data, k, population_weights)
        else:
            raise ValueError(f"Unknown initialization method: {method}")
    
    def _random_initialization(self, data: np.ndarray, k: int) -> InitializationResult:
        """
        Random initialization: select k random data points as initial centroids.
        
        Args:
            data: Data points array
            k: Number of clusters
            
        Returns:
            InitializationResult with random centroids
        """
        n_points = len(data)
        indices = np.random.choice(n_points, size=k, replace=False)
        initial_centroids = data[indices].copy()
        
        # Calculate initial cost (sum of distances to nearest centroid)
        distances = self._calculate_distances_to_centroids(data, initial_centroids)
        min_distances = np.min(distances, axis=1)
        initial_cost = np.sum(min_distances ** 2)
        
        logger.info(f"Random initialization complete. Initial cost: {initial_cost:.2f}")
        
        return InitializationResult(
            initial_centroids=initial_centroids,
            initialization_method=InitializationMethod.RANDOM,
            n_clusters=k,
            initialization_cost=initial_cost,
            iteration_count=1
        )
    
    def _kmeans_plus_plus_initialization(self, data: np.ndarray, k: int) -> InitializationResult:
        """
        K-means++ initialization: select centroids with probability proportional
        to squared distance from nearest existing centroid.
        
        Args:
            data: Data points array
            k: Number of clusters
            
        Returns:
            InitializationResult with k-means++ centroids
        """
        n_points, n_features = data.shape
        centroids = np.zeros((k, n_features))
        
        # Step 1: Choose first centroid randomly
        first_idx = np.random.randint(0, n_points)
        centroids[0] = data[first_idx]
        
        logger.debug(f"First centroid selected at index {first_idx}")
        
        # Step 2: Choose remaining centroids using k-means++ logic
        for c in range(1, k):
            # Calculate squared distances to nearest existing centroid
            distances = self._calculate_distances_to_centroids(data, centroids[:c])
            min_distances_squared = np.min(distances, axis=1) ** 2
            
            # Choose next centroid with probability proportional to squared distance
            probabilities = min_distances_squared / np.sum(min_distances_squared)
            cumulative_probs = np.cumsum(probabilities)
            
            # Select next centroid
            r = np.random.random()
            next_idx = np.searchsorted(cumulative_probs, r)
            centroids[c] = data[next_idx]
            
            logger.debug(f"Centroid {c+1} selected at index {next_idx} with probability {probabilities[next_idx]:.4f}")
        
        # Calculate final initialization cost
        final_distances = self._calculate_distances_to_centroids(data, centroids)
        min_distances = np.min(final_distances, axis=1)
        initial_cost = np.sum(min_distances ** 2)
        
        logger.info(f"K-means++ initialization complete. Initial cost: {initial_cost:.2f}")
        
        return InitializationResult(
            initial_centroids=centroids,
            initialization_method=InitializationMethod.KMEANS_PLUS_PLUS,
            n_clusters=k,
            initialization_cost=initial_cost,
            iteration_count=k
        )
    
    def _population_weighted_initialization(self,
                                          data: np.ndarray,
                                          k: int,
                                          population_weights: np.ndarray) -> InitializationResult:
        """
        Population-weighted initialization: select centroids with probability
        proportional to population weight, ensuring high-population areas are represented.
        
        Args:
            data: Data points array
            k: Number of clusters
            population_weights: Population weight for each data point
            
        Returns:
            InitializationResult with population-weighted centroids
        """
        if len(population_weights) != len(data):
            raise ValueError("Population weights must match data length")
        
        n_points, n_features = data.shape
        centroids = np.zeros((k, n_features))
        
        # Normalize population weights to probabilities
        probabilities = population_weights / np.sum(population_weights)
        
        # Select k centroids based on population weights (without replacement)
        selected_indices = np.random.choice(
            n_points, 
            size=k, 
            replace=False, 
            p=probabilities
        )
        
        centroids = data[selected_indices].copy()
        
        # Calculate initial cost
        distances = self._calculate_distances_to_centroids(data, centroids)
        min_distances = np.min(distances, axis=1)
        initial_cost = np.sum(min_distances ** 2)
        
        logger.info(f"Population-weighted initialization complete. Initial cost: {initial_cost:.2f}")
        logger.info(f"Selected centroids represent {population_weights[selected_indices].sum():.1f} total population")
        
        return InitializationResult(
            initial_centroids=centroids,
            initialization_method=InitializationMethod.POPULATION_WEIGHTED,
            n_clusters=k,
            initialization_cost=initial_cost,
            iteration_count=1
        )
    
    def _calculate_distances_to_centroids(self,
                                        data: np.ndarray,
                                        centroids: np.ndarray) -> np.ndarray:
        """
        Calculate Euclidean distances from each data point to each centroid.
        
        Args:
            data: Data points array of shape (n_points, n_features)
            centroids: Centroids array of shape (n_centroids, n_features)
            
        Returns:
            Distance matrix of shape (n_points, n_centroids)
        """
        n_points = len(data)
        n_centroids = len(centroids)
        distances = np.zeros((n_points, n_centroids))
        
        for i, centroid in enumerate(centroids):
            distances[:, i] = np.linalg.norm(data - centroid, axis=1)
        
        return distances
    
    def validate_initialization(self,
                              centroids: np.ndarray,
                              data: np.ndarray) -> bool:
        """
        Validate that initialization is suitable for clustering.
        
        Args:
            centroids: Initial centroids array
            data: Data points array
            
        Returns:
            True if initialization is valid
        """
        validations = []
        
        # Check centroid dimensions match data
        validations.append(centroids.shape[1] == data.shape[1])
        
        # Check no duplicate centroids
        unique_centroids = np.unique(centroids, axis=0)
        validations.append(len(unique_centroids) == len(centroids))
        
        # Check centroids are within data bounds
        data_min = np.min(data, axis=0)
        data_max = np.max(data, axis=0)
        
        centroids_in_bounds = np.all(
            (centroids >= data_min) & (centroids <= data_max),
            axis=1
        )
        validations.append(np.all(centroids_in_bounds))
        
        is_valid = all(validations)
        
        if not is_valid:
            logger.warning("Initialization validation failed")
            logger.warning(f"  - Dimension match: {centroids.shape[1] == data.shape[1]}")
            logger.warning(f"  - No duplicates: {len(unique_centroids) == len(centroids)}")
            logger.warning(f"  - Within bounds: {np.all(centroids_in_bounds)}")
        
        return is_valid
    
    def get_initialization_summary(self, result: InitializationResult) -> dict:
        """
        Get summary of initialization result.
        
        Args:
            result: InitializationResult to summarize
            
        Returns:
            Dictionary with initialization summary
        """
        return {
            'method': result.initialization_method.value,
            'n_clusters': result.n_clusters,
            'initial_cost': result.initialization_cost,
            'iteration_count': result.iteration_count,
            'centroid_coordinates': result.initial_centroids.tolist()
        }
