#!/usr/bin/env python3
"""
K-Means Evaluation Metrics Module

Implements evaluation metrics for K-means clustering, including WCSS calculation
and the Elbow method for optimal k selection.
"""

import numpy as np
import matplotlib.pyplot as plt
from typing import List, Tuple, Optional, Dict
from dataclasses import dataclass
import logging

logger = logging.getLogger(__name__)

@dataclass
class EvaluationResult:
    """Results from K-means evaluation"""
    k_values: List[int]
    wcss_values: List[float]
    silhouette_scores: Optional[List[float]] = None
    optimal_k_elbow: Optional[int] = None
    optimal_k_silhouette: Optional[int] = None
    elbow_score: Optional[float] = None
    best_silhouette_score: Optional[float] = None
    evaluation_method: str = "elbow"
    total_evaluation_time: float = 0.0

class KMeansEvaluator:
    """
    Evaluates K-means clustering results and determines optimal number of clusters.
    
    Features:
    - WCSS calculation for different k values
    - Elbow method for optimal k selection
    - Silhouette Score method for optimal k selection
    - Visualization of evaluation results
    - Statistical analysis of clustering quality
    
    Silhouette Score ranges from -1 to +1:
    - High values indicate good cluster cohesion and separation
    - Values near 0 indicate overlapping clusters
    - Negative values indicate poor clustering
    """
    
    def __init__(self):
        """Initialize K-means evaluator."""
        pass
    
    def evaluate_k_range(self,
                        data: np.ndarray,
                        k_range: Tuple[int, int],
                        population_weights: Optional[np.ndarray] = None,
                        initialization_method: str = "kmeans++",
                        max_iterations: int = 300,
                        n_trials: int = 1,
                        random_state: Optional[int] = None,
                        method: str = "elbow") -> EvaluationResult:
        """
        Evaluate K-means clustering for a range of k values.
        
        Args:
            data: Scaled data points for clustering
            k_range: Range of k values to evaluate (min_k, max_k)
            population_weights: Population weights for weighted clustering
            initialization_method: Centroid initialization method
            max_iterations: Maximum iterations per clustering
            n_trials: Number of trials per k value
            random_state: Random seed for reproducibility
            method: Evaluation method ('elbow', 'silhouette', or 'both')
            
        Returns:
            EvaluationResult with optimal k and evaluation metrics
        """
        import time
        start_time = time.time()
        
        logger.info(f"Evaluating k range {k_range} using {method} method")
        
        k_values = list(range(k_range[0], k_range[1] + 1))
        wcss_values = []
        silhouette_scores = [] if method in ['silhouette', 'both'] else None
        
        # Import clustering components
        from .initialization import KMeansInitializer, InitializationMethod
        from .clustering_core import KMeansClusteringCore
        
        # Initialize components
        initializer = KMeansInitializer(random_state=random_state)
        clusterer = KMeansClusteringCore(
            max_iterations=max_iterations,
            tolerance=1e-4,
            use_population_weights=population_weights is not None
        )
        
        # Map initialization method
        init_method_map = {
            "kmeans++": InitializationMethod.KMEANS_PLUS_PLUS,
            "random": InitializationMethod.RANDOM,
            "population_weighted": InitializationMethod.POPULATION_WEIGHTED
        }
        init_method = init_method_map.get(initialization_method, InitializationMethod.KMEANS_PLUS_PLUS)
        
        # Evaluate each k value
        for k in k_values:
            logger.debug(f"Evaluating k = {k}")
            
            best_wcss = float('inf')
            best_silhouette = -1.0
            best_assignments = None
            
            # Run multiple trials and take the best result
            for trial in range(n_trials):
                try:
                    # Initialize centroids
                    init_result = initializer.initialize_centroids(
                        data, k, init_method, population_weights
                    )
                    
                    # Perform clustering
                    clustering_result = clusterer.fit_predict(
                        data, init_result.initial_centroids, population_weights
                    )
                    
                    # Track best WCSS for this k
                    if clustering_result.final_wcss < best_wcss:
                        best_wcss = clustering_result.final_wcss
                        best_assignments = clustering_result.cluster_assignments
                        
                except Exception as e:
                    logger.warning(f"Trial {trial + 1} failed for k={k}: {e}")
                    continue
            
            if best_wcss == float('inf'):
                logger.error(f"All trials failed for k={k}")
                best_wcss = 0.0
                best_assignments = np.zeros(len(data), dtype=int)
            
            wcss_values.append(best_wcss)
            
            # Calculate Silhouette Score if requested
            if method in ['silhouette', 'both'] and k > 1:
                try:
                    silhouette_score = self._calculate_silhouette_score(
                        data, best_assignments, population_weights
                    )
                    silhouette_scores.append(silhouette_score)
                    logger.debug(f"k={k}: WCSS={best_wcss:.2f}, Silhouette={silhouette_score:.3f}")
                except Exception as e:
                    logger.warning(f"Silhouette calculation failed for k={k}: {e}")
                    silhouette_scores.append(0.0)
            else:
                logger.debug(f"k={k}: WCSS={best_wcss:.2f}")
        
        # Find optimal k using requested method(s)
        optimal_k_elbow, elbow_score = None, None
        optimal_k_silhouette, best_silhouette_score = None, None
        
        if method in ['elbow', 'both']:
            optimal_k_elbow, elbow_score = self._find_elbow_point(k_values, wcss_values)
        
        if method in ['silhouette', 'both'] and silhouette_scores:
            optimal_k_silhouette, best_silhouette_score = self._find_best_silhouette(k_values, silhouette_scores)
        
        total_time = time.time() - start_time
        
        logger.info(f"Evaluation completed in {total_time:.2f} seconds")
        if optimal_k_elbow:
            logger.info(f"Optimal k (Elbow method): {optimal_k_elbow}")
        if optimal_k_silhouette:
            logger.info(f"Optimal k (Silhouette method): {optimal_k_silhouette} (score: {best_silhouette_score:.3f})")
        
        return EvaluationResult(
            k_values=k_values,
            wcss_values=wcss_values,
            silhouette_scores=silhouette_scores,
            optimal_k_elbow=optimal_k_elbow,
            optimal_k_silhouette=optimal_k_silhouette,
            elbow_score=elbow_score,
            best_silhouette_score=best_silhouette_score,
            evaluation_method=method,
            total_evaluation_time=total_time
        )
    
    def _find_elbow_point(self,
                         k_values: List[int],
                         wcss_values: List[float]) -> Tuple[Optional[int], Optional[float]]:
        """
        Find the elbow point in the WCSS curve using the "elbow method".
        
        The elbow point is where the rate of WCSS decrease sharply flattens,
        indicating diminishing returns from additional clusters.
        
        Args:
            k_values: List of k values
            wcss_values: Corresponding WCSS values
            
        Returns:
            Tuple of (optimal_k, elbow_score)
        """
        if len(k_values) < 3:
            logger.warning("Need at least 3 k values for elbow detection")
            return None, None
        
        # Calculate second derivatives (curvature) to find elbow
        k_array = np.array(k_values)
        wcss_array = np.array(wcss_values)
        
        # Normalize values to [0, 1] for better elbow detection
        k_norm = (k_array - k_array.min()) / (k_array.max() - k_array.min())
        wcss_norm = (wcss_array - wcss_array.min()) / (wcss_array.max() - wcss_array.min())
        
        # Calculate distances from each point to the line connecting first and last points
        line_start = np.array([k_norm[0], wcss_norm[0]])
        line_end = np.array([k_norm[-1], wcss_norm[-1]])
        
        distances = []
        for i in range(len(k_norm)):
            point = np.array([k_norm[i], wcss_norm[i]])
            distance = self._point_to_line_distance(point, line_start, line_end)
            distances.append(distance)
        
        # Find point with maximum distance (elbow point)
        elbow_idx = np.argmax(distances)
        optimal_k = k_values[elbow_idx]
        elbow_score = distances[elbow_idx]
        
        logger.debug(f"Elbow detection: k={optimal_k}, score={elbow_score:.4f}")
        
        return optimal_k, elbow_score
    
    def _point_to_line_distance(self,
                               point: np.ndarray,
                               line_start: np.ndarray,
                               line_end: np.ndarray) -> float:
        """
        Calculate perpendicular distance from point to line segment.
        
        Args:
            point: Point coordinates
            line_start: Line start coordinates
            line_end: Line end coordinates
            
        Returns:
            Perpendicular distance
        """
        line_vec = line_end - line_start
        point_vec = point - line_start
        
        line_len = np.linalg.norm(line_vec)
        if line_len == 0:
            return np.linalg.norm(point_vec)
        
        line_unitvec = line_vec / line_len
        proj_length = np.dot(point_vec, line_unitvec)
        proj_point = line_start + proj_length * line_unitvec
        
        return np.linalg.norm(point - proj_point)
    
    def plot_evaluation_curves(self,
                              result: EvaluationResult,
                              output_path: Optional[str] = None,
                              show_plot: bool = True) -> None:
        """
        Plot evaluation curves (Elbow and/or Silhouette).
        
        Args:
            result: EvaluationResult from k-range evaluation
            output_path: Path to save the plot (optional)
            show_plot: Whether to display the plot
        """    
        # Determine subplot layout
        has_silhouette = result.silhouette_scores is not None
        n_plots = 2 if has_silhouette else 1
        
        plt.figure(figsize=(15, 6) if has_silhouette else (10, 6))
        
        # Plot WCSS curve (Elbow method)
        if has_silhouette:
            plt.subplot(1, 2, 1)
        
        plt.plot(result.k_values, result.wcss_values, 'bo-', linewidth=2, markersize=8)
        
        # Mark optimal k if found
        if result.optimal_k_elbow is not None:
            optimal_idx = result.k_values.index(result.optimal_k_elbow)
            plt.plot(result.optimal_k_elbow, result.wcss_values[optimal_idx], 
                    'ro', markersize=12, label=f'Optimal k = {result.optimal_k_elbow}')
        
        plt.xlabel('Number of Clusters (k)', fontsize=12)
        plt.ylabel('Within-Cluster Sum of Squares (WCSS)', fontsize=12)
        plt.title('Elbow Method for Optimal k Selection', fontsize=14, fontweight='bold')
        plt.grid(True, alpha=0.3)
        if result.optimal_k_elbow is not None:
            plt.legend()
        
        # Add WCSS annotations
        for i, (k, wcss) in enumerate(zip(result.k_values, result.wcss_values)):
            plt.annotate(f'{wcss:.0f}', (k, wcss), textcoords="offset points", 
                        xytext=(0,10), ha='center', fontsize=9)
        
        # Plot Silhouette Score curve if available
        if has_silhouette and result.silhouette_scores:
            plt.subplot(1, 2, 2)
            
            # Silhouette scores start from k=2, ensure proper alignment
            k_start = 2  # Silhouette calculation starts from k=2
            k_silhouette = list(range(k_start, k_start + len(result.silhouette_scores)))
            
            plt.plot(k_silhouette, result.silhouette_scores, 'go-', linewidth=2, markersize=8)
            
            # Mark optimal k if found
            if result.optimal_k_silhouette is not None and result.optimal_k_silhouette in k_silhouette:
                optimal_idx = k_silhouette.index(result.optimal_k_silhouette)
                plt.plot(result.optimal_k_silhouette, result.silhouette_scores[optimal_idx], 
                        'ro', markersize=12, label=f'Optimal k = {result.optimal_k_silhouette}')
            
            plt.xlabel('Number of Clusters (k)', fontsize=12)
            plt.ylabel('Silhouette Score', fontsize=12)
            plt.title('Silhouette Method for Optimal k Selection', fontsize=14, fontweight='bold')
            plt.grid(True, alpha=0.3)
            if result.optimal_k_silhouette is not None:
                plt.legend()
            
            # Add Silhouette score annotations
            for k, score in zip(k_silhouette, result.silhouette_scores):
                plt.annotate(f'{score:.3f}', (k, score), textcoords="offset points", 
                            xytext=(0,10), ha='center', fontsize=9)
        
        plt.tight_layout()
        
        # Save plot if requested
        if output_path:
            plt.savefig(output_path, dpi=300, bbox_inches='tight')
            logger.info(f"Evaluation curves saved to: {output_path}")
        
        if show_plot:
            plt.show()
        else:
            plt.close()
    
    def plot_elbow_curve(self,
                        result: EvaluationResult,
                        output_path: Optional[str] = None,
                        show_plot: bool = True) -> None:
        """
        Plot the Elbow curve for WCSS values (backward compatibility).
        
        Args:
            result: EvaluationResult from k-range evaluation
            output_path: Path to save the plot (optional)
            show_plot: Whether to display the plot
        """
        # Create a copy with only elbow data for backward compatibility
        elbow_result = EvaluationResult(
            k_values=result.k_values,
            wcss_values=result.wcss_values,
            silhouette_scores=None,
            optimal_k_elbow=result.optimal_k_elbow,
            optimal_k_silhouette=None,
            elbow_score=result.elbow_score,
            best_silhouette_score=None,
            evaluation_method="elbow",
            total_evaluation_time=result.total_evaluation_time
        )
        
        self.plot_evaluation_curves(elbow_result, output_path, show_plot)
        
        return output_path or ""
    
    def calculate_silhouette_score(self,
                                  data: np.ndarray,
                                  cluster_assignments: np.ndarray) -> float:
        """
        Calculate silhouette score for clustering quality assessment.
        
        Args:
            data: Original data points
            cluster_assignments: Cluster assignments for each point
            
        Returns:
            Average silhouette score
        """
        from sklearn.metrics import silhouette_score
        
        if len(np.unique(cluster_assignments)) < 2:
            logger.warning("Need at least 2 clusters for silhouette score")
            return 0.0
        
        try:
            score = silhouette_score(data, cluster_assignments)
            return float(score)
        except Exception as e:
            logger.error(f"Failed to calculate silhouette score: {e}")
            return 0.0
    
    def _calculate_silhouette_score(self,
                                   data: np.ndarray,
                                   cluster_assignments: np.ndarray,
                                   population_weights: Optional[np.ndarray] = None) -> float:
        """
        Calculate Silhouette Score for clustering result.
        
        Silhouette Score measures cluster cohesion and separation:
        - For each point: s(i) = (b(i) - a(i)) / max(a(i), b(i))
        - a(i): mean distance to other points in same cluster (cohesion)
        - b(i): mean distance to points in nearest neighboring cluster (separation)
        - Score ranges from -1 to +1, higher is better
        
        Args:
            data: Data points
            cluster_assignments: Cluster assignments for each point
            population_weights: Optional population weights
            
        Returns:
            Average Silhouette Score across all points
        """
        n_points = len(data)
        n_clusters = len(np.unique(cluster_assignments))
        
        if n_clusters <= 1:
            return 0.0
        
        silhouette_scores = np.zeros(n_points)
        
        # Calculate pairwise distances (optimized for memory)
        for i in range(n_points):
            cluster_i = cluster_assignments[i]
            
            # Calculate a(i): mean distance to points in same cluster
            same_cluster_mask = (cluster_assignments == cluster_i) & (np.arange(n_points) != i)
            same_cluster_points = data[same_cluster_mask]
            
            if len(same_cluster_points) == 0:
                a_i = 0.0
            else:
                distances_same = np.linalg.norm(same_cluster_points - data[i], axis=1)
                if population_weights is not None:
                    weights_same = population_weights[same_cluster_mask]
                    a_i = np.average(distances_same, weights=weights_same)
                else:
                    a_i = np.mean(distances_same)
            
            # Calculate b(i): mean distance to nearest neighboring cluster
            b_i = float('inf')
            
            for cluster_j in np.unique(cluster_assignments):
                if cluster_j == cluster_i:
                    continue
                
                other_cluster_mask = cluster_assignments == cluster_j
                other_cluster_points = data[other_cluster_mask]
                
                if len(other_cluster_points) > 0:
                    distances_other = np.linalg.norm(other_cluster_points - data[i], axis=1)
                    if population_weights is not None:
                        weights_other = population_weights[other_cluster_mask]
                        mean_distance = np.average(distances_other, weights=weights_other)
                    else:
                        mean_distance = np.mean(distances_other)
                    
                    b_i = min(b_i, mean_distance)
            
            # Calculate silhouette score for point i
            if b_i == float('inf') or max(a_i, b_i) == 0:
                silhouette_scores[i] = 0.0
            else:
                silhouette_scores[i] = (b_i - a_i) / max(a_i, b_i)
        
        # Return weighted average if population weights provided
        if population_weights is not None:
            return np.average(silhouette_scores, weights=population_weights)
        else:
            return np.mean(silhouette_scores)
    
    def _find_best_silhouette(self,
                             k_values: List[int],
                             silhouette_scores: List[float]) -> Tuple[Optional[int], Optional[float]]:
        """
        Find optimal k based on highest Silhouette Score.
        
        Args:
            k_values: List of k values evaluated
            silhouette_scores: Corresponding Silhouette Scores (starting from k=2)
            
        Returns:
            Tuple of (optimal_k, best_silhouette_score)
        """
        if not silhouette_scores or len(silhouette_scores) == 0:
            return None, None
        
        # Find k with highest silhouette score
        # silhouette_scores[0] corresponds to k=2, silhouette_scores[1] to k=3, etc.
        best_idx = np.argmax(silhouette_scores)
        optimal_k = best_idx + 2  # +2 because silhouette starts from k=2
        best_score = silhouette_scores[best_idx]
        
        logger.debug(f"Best Silhouette Score: {best_score:.3f} at k={optimal_k}")
        
        return optimal_k, best_score
    
    def get_clustering_quality_metrics(self,
                                     data: np.ndarray,
                                     cluster_assignments: np.ndarray,
                                     centroids: np.ndarray,
                                     population_weights: Optional[np.ndarray] = None) -> Dict:
        """
        Calculate comprehensive clustering quality metrics.
        
        Args:
            data: Original data points
            cluster_assignments: Cluster assignments
            centroids: Final centroids
            population_weights: Population weights
            
        Returns:
            Dictionary with quality metrics
        """
        metrics = {}
        
        # Basic metrics
        n_clusters = len(np.unique(cluster_assignments))
        n_points = len(data)
        
        # WCSS calculation
        wcss = 0.0
        for k in range(n_clusters):
            cluster_mask = cluster_assignments == k
            cluster_points = data[cluster_mask]
            if len(cluster_points) > 0:
                centroid = centroids[k]
                squared_distances = np.sum((cluster_points - centroid) ** 2, axis=1)
                wcss += np.sum(squared_distances)
        
        # Silhouette score
        silhouette = self.calculate_silhouette_score(data, cluster_assignments)
        
        # Cluster balance (how evenly distributed points are across clusters)
        cluster_sizes = np.bincount(cluster_assignments)
        cluster_balance = np.std(cluster_sizes) / np.mean(cluster_sizes) if np.mean(cluster_sizes) > 0 else 0
        
        # Population metrics if available
        if population_weights is not None:
            cluster_populations = np.array([
                population_weights[cluster_assignments == k].sum()
                for k in range(n_clusters)
            ])
            population_balance = np.std(cluster_populations) / np.mean(cluster_populations) if np.mean(cluster_populations) > 0 else 0
            total_population = population_weights.sum()
        else:
            cluster_populations = cluster_sizes.astype(float)
            population_balance = cluster_balance
            total_population = float(n_points)
        
        metrics = {
            'n_clusters': n_clusters,
            'n_points': n_points,
            'wcss': wcss,
            'silhouette_score': silhouette,
            'cluster_balance': cluster_balance,
            'population_balance': population_balance,
            'total_population': total_population,
            'cluster_sizes': cluster_sizes.tolist(),
            'cluster_populations': cluster_populations.tolist(),
            'mean_cluster_size': float(np.mean(cluster_sizes)),
            'mean_cluster_population': float(np.mean(cluster_populations))
        }
        
        return metrics
    
    def compare_clustering_results(self,
                                 results: List[Tuple[int, Dict]],
                                 criteria: str = "silhouette") -> Dict:
        """
        Compare multiple clustering results and rank them.
        
        Args:
            results: List of (k, metrics_dict) tuples
            criteria: Ranking criteria ("silhouette", "wcss", "balance")
            
        Returns:
            Dictionary with ranked results
        """
        if not results:
            return {}
        
        # Sort results based on criteria
        if criteria == "silhouette":
            # Higher silhouette score is better
            sorted_results = sorted(results, key=lambda x: x[1].get('silhouette_score', 0), reverse=True)
        elif criteria == "wcss":
            # Lower WCSS is better
            sorted_results = sorted(results, key=lambda x: x[1].get('wcss', float('inf')))
        elif criteria == "balance":
            # Lower balance (more even distribution) is better
            sorted_results = sorted(results, key=lambda x: x[1].get('cluster_balance', float('inf')))
        else:
            raise ValueError(f"Unknown criteria: {criteria}")
        
        comparison = {
            'ranking_criteria': criteria,
            'ranked_results': [
                {
                    'rank': i + 1,
                    'k': k,
                    'metrics': metrics
                }
                for i, (k, metrics) in enumerate(sorted_results)
            ],
            'best_k': sorted_results[0][0] if sorted_results else None
        }
        
        return comparison
