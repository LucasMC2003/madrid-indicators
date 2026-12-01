#!/usr/bin/env python3
"""
K-Means Clustering Core Module

Implements the core K-means clustering algorithm with population-weighted centroids.
Handles the iterative assignment and update steps until convergence.
"""

import numpy as np
from typing import Optional, Tuple, Dict
from dataclasses import dataclass
import logging

logger = logging.getLogger(__name__)

@dataclass
class ClusteringResult:
    """Results from K-means clustering"""
    final_centroids: np.ndarray
    cluster_assignments: np.ndarray
    n_iterations: int
    final_wcss: float
    convergence_achieved: bool
    converged: bool  # Alias for convergence_achieved
    iteration_wcss_history: list
    cluster_populations: np.ndarray
    cluster_sizes: np.ndarray
    
    def __post_init__(self):
        # Ensure converged is same as convergence_achieved
        if not hasattr(self, 'converged'):
            self.converged = self.convergence_achieved

class KMeansClusteringCore:
    """
    Core K-means clustering algorithm implementation.
    
    Features:
    - Standard K-means with Euclidean distance
    - Population-weighted centroid calculation
    - Convergence detection based on centroid movement
    - WCSS (Within-Cluster Sum of Squares) tracking
    """
    
    def __init__(self,
                 max_iterations: int = 300,
                 tolerance: float = 1e-4,
                 use_population_weights: bool = True):
        """
        Initialize K-means clustering core.
        
        Args:
            max_iterations: Maximum number of iterations
            tolerance: Convergence tolerance for centroid movement
            use_population_weights: Whether to use population-weighted centroids
        """
        self.max_iterations = max_iterations
        self.tolerance = tolerance
        self.use_population_weights = use_population_weights
    
    def fit_predict(self,
                   data: np.ndarray,
                   initial_centroids: np.ndarray,
                   population_weights: Optional[np.ndarray] = None) -> ClusteringResult:
        """
        Perform K-means clustering on the data.
        
        Args:
            data: Data points array of shape (n_points, n_features)
            initial_centroids: Initial centroids of shape (k, n_features)
            population_weights: Population weights for each data point
            
        Returns:
            ClusteringResult with clustering outcomes
        """
        logger.info(f"Starting K-means clustering with {len(initial_centroids)} clusters")
        logger.info(f"Data shape: {data.shape}, Max iterations: {self.max_iterations}")
        
        if self.use_population_weights and population_weights is None:
            raise ValueError("Population weights required when use_population_weights=True")
        
        # Initialize variables
        centroids = initial_centroids.copy()
        n_points, n_features = data.shape
        k = len(centroids)
        
        # Track convergence
        wcss_history = []
        previous_centroids = None
        
        for iteration in range(self.max_iterations):
            # Step 1: Assignment - assign each point to nearest centroid
            distances = self._calculate_distances(data, centroids)
            cluster_assignments = np.argmin(distances, axis=1)
            
            # Calculate WCSS for this iteration
            wcss = self._calculate_wcss(data, centroids, cluster_assignments)
            wcss_history.append(wcss)
            
            logger.debug(f"Iteration {iteration + 1}: WCSS = {wcss:.2f}")
            
            # Step 2: Update - recalculate centroids
            new_centroids = self._update_centroids(
                data, cluster_assignments, k, population_weights
            )
            
            # Check for convergence
            if previous_centroids is not None:
                centroid_movement = np.max(np.linalg.norm(
                    new_centroids - previous_centroids, axis=1
                ))
                
                if centroid_movement < self.tolerance:
                    logger.info(f"Convergence achieved after {iteration + 1} iterations")
                    logger.info(f"Final WCSS: {wcss:.2f}")
                    break
            
            previous_centroids = centroids.copy()
            centroids = new_centroids
        else:
            logger.warning(f"Maximum iterations ({self.max_iterations}) reached without convergence")
        
        # Calculate final statistics
        final_distances = self._calculate_distances(data, centroids)
        final_assignments = np.argmin(final_distances, axis=1)
        final_wcss = self._calculate_wcss(data, centroids, final_assignments)
        
        # Calculate cluster statistics
        cluster_sizes = np.bincount(final_assignments, minlength=k)
        
        if population_weights is not None:
            cluster_populations = np.array([
                population_weights[final_assignments == i].sum()
                for i in range(k)
            ])
        else:
            cluster_populations = cluster_sizes.astype(float)
        
        convergence_achieved = iteration < self.max_iterations - 1
        
        logger.info(f"Clustering complete:")
        logger.info(f"  - Iterations: {iteration + 1}")
        logger.info(f"  - Final WCSS: {final_wcss:.2f}")
        logger.info(f"  - Convergence: {convergence_achieved}")
        logger.info(f"  - Cluster sizes: {cluster_sizes}")
        
        converged = convergence_achieved
        assignments = final_assignments
        wcss = final_wcss
        
        return ClusteringResult(
            final_centroids=centroids,
            cluster_assignments=assignments,
            n_iterations=iteration + 1,
            final_wcss=wcss,
            convergence_achieved=converged,
            converged=converged,
            iteration_wcss_history=wcss_history,
            cluster_populations=cluster_populations,
            cluster_sizes=cluster_sizes
        )
    
    def _calculate_distances(self,
                           data: np.ndarray,
                           centroids: np.ndarray) -> np.ndarray:
        """
        Calculate Euclidean distances from each data point to each centroid.
        
        Args:
            data: Data points array of shape (n_points, n_features)
            centroids: Centroids array of shape (k, n_features)
            
        Returns:
            Distance matrix of shape (n_points, k)
        """
        n_points = len(data)
        k = len(centroids)
        distances = np.zeros((n_points, k))
        
        for i, centroid in enumerate(centroids):
            distances[:, i] = np.linalg.norm(data - centroid, axis=1)
        
        return distances
    
    def _update_centroids(self,
                         data: np.ndarray,
                         cluster_assignments: np.ndarray,
                         k: int,
                         population_weights: Optional[np.ndarray] = None) -> np.ndarray:
        """
        Update centroids based on current cluster assignments.
        
        Args:
            data: Data points array
            cluster_assignments: Current cluster assignments
            k: Number of clusters
            population_weights: Population weights for weighted centroids
            
        Returns:
            Updated centroids array
        """
        n_features = data.shape[1]
        new_centroids = np.zeros((k, n_features))
        
        for cluster_id in range(k):
            cluster_mask = cluster_assignments == cluster_id
            cluster_points = data[cluster_mask]
            
            if len(cluster_points) == 0:
                # Handle empty cluster - keep previous centroid
                logger.warning(f"Empty cluster {cluster_id} detected")
                continue
            
            if self.use_population_weights and population_weights is not None:
                # Population-weighted centroid calculation
                cluster_weights = population_weights[cluster_mask]
                
                if cluster_weights.sum() == 0:
                    # Fallback to arithmetic mean if no population
                    new_centroids[cluster_id] = np.mean(cluster_points, axis=0)
                else:
                    # Weighted mean: μ*j = Σ(pi * xi) / Σ(pi)
                    weighted_sum = np.sum(
                        cluster_points * cluster_weights.reshape(-1, 1), axis=0
                    )
                    weight_sum = np.sum(cluster_weights)
                    new_centroids[cluster_id] = weighted_sum / weight_sum
            else:
                # Standard arithmetic mean
                new_centroids[cluster_id] = np.mean(cluster_points, axis=0)
        
        return new_centroids
    
    def _calculate_wcss(self,
                       data: np.ndarray,
                       centroids: np.ndarray,
                       cluster_assignments: np.ndarray) -> float:
        """
        Calculate Within-Cluster Sum of Squares (WCSS).
        
        WCSS = Σ(j=1 to k) Σ(i∈Cj) ||xi - μj||²
        
        Args:
            data: Data points array
            centroids: Current centroids
            cluster_assignments: Current cluster assignments
            
        Returns:
            WCSS value
        """
        wcss = 0.0
        k = len(centroids)
        
        for cluster_id in range(k):
            cluster_mask = cluster_assignments == cluster_id
            cluster_points = data[cluster_mask]
            
            if len(cluster_points) > 0:
                centroid = centroids[cluster_id]
                squared_distances = np.sum((cluster_points - centroid) ** 2, axis=1)
                wcss += np.sum(squared_distances)
        
        return wcss
    
    def predict(self,
               data: np.ndarray,
               centroids: np.ndarray) -> np.ndarray:
        """
        Predict cluster assignments for new data points.
        
        Args:
            data: New data points to assign
            centroids: Trained centroids
            
        Returns:
            Cluster assignments for new data
        """
        distances = self._calculate_distances(data, centroids)
        return np.argmin(distances, axis=1)
    
    def calculate_cluster_inertia(self,
                                 data: np.ndarray,
                                 cluster_assignments: np.ndarray,
                                 centroid: np.ndarray,
                                 cluster_id: int,
                                 population_weights: Optional[np.ndarray] = None) -> float:
        """
        Calculate inertia (sum of squared distances) for a specific cluster.
        
        Args:
            data: Data points array
            cluster_assignments: Cluster assignments for all points
            centroid: Centroid of the cluster
            cluster_id: ID of the cluster
            population_weights: Optional population weights
            
        Returns:
            Cluster inertia value
        """
        cluster_mask = cluster_assignments == cluster_id
        cluster_points = data[cluster_mask]
        
        if len(cluster_points) == 0:
            return 0.0
        
        # Calculate squared distances to centroid
        squared_distances = np.sum((cluster_points - centroid) ** 2, axis=1)
        
        if self.use_population_weights and population_weights is not None:
            # Weight by population
            cluster_weights = population_weights[cluster_mask]
            return np.sum(squared_distances * cluster_weights)
        else:
            return np.sum(squared_distances)
    
    def get_cluster_statistics(self,
                              data: np.ndarray,
                              result: ClusteringResult,
                              population_weights: Optional[np.ndarray] = None) -> Dict[int, Dict]:
        """
        Calculate detailed statistics for each cluster.
        
        Args:
            data: Original data points
            result: ClusteringResult from clustering
            population_weights: Population weights
            
        Returns:
            Dictionary with cluster statistics
        """
        k = len(result.final_centroids)
        cluster_stats = {}
        
        for cluster_id in range(k):
            cluster_mask = result.cluster_assignments == cluster_id
            cluster_points = data[cluster_mask]
            
            if len(cluster_points) == 0:
                cluster_stats[cluster_id] = {
                    'size': 0,
                    'population': 0.0,
                    'centroid': result.final_centroids[cluster_id].tolist(),
                    'bounds': None,
                    'inertia': 0.0
                }
                continue
            
            # Calculate bounds
            min_coords = np.min(cluster_points, axis=0)
            max_coords = np.max(cluster_points, axis=0)
            
            # Calculate inertia (sum of squared distances to centroid)
            centroid = result.final_centroids[cluster_id]
            squared_distances = np.sum((cluster_points - centroid) ** 2, axis=1)
            inertia = np.sum(squared_distances)
            
            # Population statistics
            if population_weights is not None:
                cluster_population = population_weights[cluster_mask].sum()
                mean_population = population_weights[cluster_mask].mean()
            else:
                cluster_population = len(cluster_points)
                mean_population = 1.0
            
            cluster_stats[cluster_id] = {
                'size': int(result.cluster_sizes[cluster_id]),
                'population': float(cluster_population),
                'mean_population_per_point': float(mean_population),
                'centroid': centroid.tolist(),
                'bounds': {
                    'min': min_coords.tolist(),
                    'max': max_coords.tolist()
                },
                'inertia': float(inertia)
            }
        
        return cluster_stats
    
    def validate_clustering_result(self, result: ClusteringResult, data: np.ndarray) -> bool:
        """
        Validate clustering result for consistency.
        
        Args:
            result: ClusteringResult to validate
            data: Original data points
            
        Returns:
            True if result is valid
        """
        validations = []
        
        # Check assignment array length
        validations.append(len(result.cluster_assignments) == len(data))
        
        # Check cluster assignments are within valid range
        k = len(result.final_centroids)
        validations.append(np.all(result.cluster_assignments >= 0))
        validations.append(np.all(result.cluster_assignments < k))
        
        # Check WCSS is non-negative
        validations.append(result.final_wcss >= 0)
        
        # Check cluster sizes sum to total points
        validations.append(np.sum(result.cluster_sizes) == len(data))
        
        # Check convergence consistency
        if result.convergence_achieved:
            validations.append(result.n_iterations < self.max_iterations)
        
        is_valid = all(validations)
        
        if not is_valid:
            logger.warning("Clustering result validation failed")
        
        return is_valid
