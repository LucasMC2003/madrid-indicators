#!/usr/bin/env python3
"""
SCHAC Dendrogram Analysis Module

Analyzes the hierarchical clustering dendrogram to find the optimal cut point
using inconsistency coefficient and other criteria. Implements the mathematical
formulation for optimal cluster selection.
"""

import numpy as np
from typing import List, Dict, Tuple, Optional
from dataclasses import dataclass
import logging

from .clustering_core import MergeStep, ClusteringResult

logger = logging.getLogger(__name__)

@dataclass
class InconsistencyAnalysis:
    """
    Results from inconsistency coefficient analysis
    
    Attributes:
        inconsistency_coefficients: Array of inconsistency values
        optimal_cut_step: Step number for optimal cut
        optimal_n_clusters: Number of clusters at optimal cut
        max_inconsistency: Maximum inconsistency coefficient
        distance_jumps: Array of distance jumps between consecutive merges
    """
    inconsistency_coefficients: np.ndarray
    optimal_cut_step: int
    optimal_n_clusters: int
    max_inconsistency: float
    distance_jumps: np.ndarray

@dataclass
class OptimalCutResult:
    """
    Results from optimal cut analysis
    
    Attributes:
        optimal_n_clusters: Optimal number of clusters
        cut_distance: Distance threshold for the cut
        cut_step: Merge step where cut should be applied
        method_used: Method used for determining optimal cut
        inconsistency_analysis: Detailed inconsistency analysis
        quality_metrics: Quality metrics for the cut
    """
    optimal_n_clusters: int
    cut_distance: float
    cut_step: int
    method_used: str
    inconsistency_analysis: InconsistencyAnalysis
    quality_metrics: Dict

class DendrogramAnalyzer:
    """
    Analyzes hierarchical clustering dendrograms to find optimal cluster cuts
    """
    
    def __init__(self, 
                 min_clusters: int = 2,
                 max_clusters: Optional[int] = None,
                 inconsistency_depth: int = 2):
        """
        Initialize dendrogram analyzer
        
        Args:
            min_clusters: Minimum number of clusters to consider
            max_clusters: Maximum number of clusters to consider
            inconsistency_depth: Depth for inconsistency coefficient calculation
        """
        self.min_clusters = min_clusters
        self.max_clusters = max_clusters
        self.inconsistency_depth = inconsistency_depth
    
    def find_optimal_cut(self, clustering_result: ClusteringResult) -> OptimalCutResult:
        """
        Find optimal cut point in the dendrogram
        
        Mathematical formulation:
        k = argmax_i (d_{i+1} - d_i)
        
        Args:
            clustering_result: Results from hierarchical clustering
            
        Returns:
            OptimalCutResult with cut recommendations
        """
        logger.info("Analyzing dendrogram for optimal cut point")
        
        merge_distances = clustering_result.merge_distances
        n_initial = clustering_result.n_initial_clusters
        
        if len(merge_distances) == 0:
            logger.warning("No merge steps found, returning single cluster")
            return self._create_single_cluster_result(clustering_result)
        
        # Calculate distance jumps (differences between consecutive merge distances)
        distance_jumps = self._calculate_distance_jumps(merge_distances)
        
        # Calculate inconsistency coefficients
        inconsistency_analysis = self._calculate_inconsistency_coefficients(
            merge_distances, distance_jumps
        )
        
        # Find optimal cut using maximum distance jump
        optimal_cut_step = self._find_optimal_cut_by_distance_jump(
            distance_jumps, n_initial
        )
        
        # Calculate cut distance and number of clusters
        if optimal_cut_step < len(merge_distances):
            cut_distance = merge_distances[optimal_cut_step]
            optimal_n_clusters = n_initial - optimal_cut_step
        else:
            cut_distance = merge_distances[-1] if merge_distances.size > 0 else 0.0
            optimal_n_clusters = self.min_clusters
        
        # Calculate quality metrics
        quality_metrics = self._calculate_quality_metrics(
            clustering_result, optimal_cut_step
        )
        
        logger.info(f"Optimal cut found: {optimal_n_clusters} clusters at distance {cut_distance:.2f}")
        
        return OptimalCutResult(
            optimal_n_clusters=optimal_n_clusters,
            cut_distance=cut_distance,
            cut_step=optimal_cut_step,
            method_used="distance_jump",
            inconsistency_analysis=inconsistency_analysis,
            quality_metrics=quality_metrics
        )
    
    def _calculate_distance_jumps(self, merge_distances: np.ndarray) -> np.ndarray:
        """
        Calculate distance jumps between consecutive merge steps
        
        Args:
            merge_distances: Array of merge distances
            
        Returns:
            Array of distance jumps
        """
        if len(merge_distances) <= 1:
            return np.array([])
        
        # Calculate differences between consecutive distances
        distance_jumps = np.diff(merge_distances)
        
        return distance_jumps
    
    def _calculate_inconsistency_coefficients(self, 
                                            merge_distances: np.ndarray,
                                            distance_jumps: np.ndarray) -> InconsistencyAnalysis:
        """
        Calculate inconsistency coefficients for dendrogram analysis
        
        Args:
            merge_distances: Array of merge distances
            distance_jumps: Array of distance jumps
            
        Returns:
            InconsistencyAnalysis with detailed results
        """
        n_merges = len(merge_distances)
        inconsistency_coefficients = np.zeros(n_merges)
        
        # Calculate inconsistency coefficient for each merge step
        for i in range(n_merges):
            # Define window around current step
            start_idx = max(0, i - self.inconsistency_depth)
            end_idx = min(n_merges, i + self.inconsistency_depth + 1)
            
            # Get distances in window
            window_distances = merge_distances[start_idx:end_idx]
            
            if len(window_distances) > 1:
                # Calculate inconsistency as normalized deviation
                mean_distance = np.mean(window_distances)
                std_distance = np.std(window_distances)
                
                if std_distance > 0:
                    inconsistency_coefficients[i] = (
                        merge_distances[i] - mean_distance
                    ) / std_distance
                else:
                    inconsistency_coefficients[i] = 0.0
            else:
                inconsistency_coefficients[i] = 0.0
        
        # Find optimal cut based on maximum inconsistency
        if len(inconsistency_coefficients) > 0:
            max_inconsistency_idx = np.argmax(inconsistency_coefficients)
            max_inconsistency = inconsistency_coefficients[max_inconsistency_idx]
            optimal_n_clusters = len(merge_distances) - max_inconsistency_idx + 1
        else:
            max_inconsistency_idx = 0
            max_inconsistency = 0.0
            optimal_n_clusters = self.min_clusters
        
        return InconsistencyAnalysis(
            inconsistency_coefficients=inconsistency_coefficients,
            optimal_cut_step=max_inconsistency_idx,
            optimal_n_clusters=optimal_n_clusters,
            max_inconsistency=max_inconsistency,
            distance_jumps=distance_jumps
        )
    
    def _find_optimal_cut_by_distance_jump(self, 
                                         distance_jumps: np.ndarray,
                                         n_initial_clusters: int) -> int:
        """
        Find optimal cut point using maximum distance jump criterion
        
        Mathematical formulation:
        k = argmax_i (d_{i+1} - d_i)
        
        Args:
            distance_jumps: Array of distance jumps
            n_initial_clusters: Number of initial clusters
            
        Returns:
            Optimal cut step index
        """
        if len(distance_jumps) == 0:
            return 0
        
        # Find step with maximum distance jump
        max_jump_idx = np.argmax(distance_jumps)
        
        # Convert to cut step (cut before the maximum jump)
        optimal_cut_step = max_jump_idx
        
        # Ensure we don't exceed cluster count limits
        resulting_clusters = n_initial_clusters - optimal_cut_step
        
        if self.max_clusters is not None:
            if resulting_clusters > self.max_clusters:
                # Find step that gives max_clusters
                optimal_cut_step = n_initial_clusters - self.max_clusters
        
        if resulting_clusters < self.min_clusters:
            # Find step that gives min_clusters
            optimal_cut_step = n_initial_clusters - self.min_clusters
        
        return max(0, optimal_cut_step)
    
    def _calculate_quality_metrics(self, 
                                 clustering_result: ClusteringResult,
                                 cut_step: int) -> Dict:
        """
        Calculate quality metrics for the proposed cut
        
        Args:
            clustering_result: Clustering results
            cut_step: Proposed cut step
            
        Returns:
            Dictionary of quality metrics
        """
        metrics = {}
        
        merge_distances = clustering_result.merge_distances
        n_initial = clustering_result.n_initial_clusters
        
        if len(merge_distances) > 0:
            # Distance-based metrics
            if cut_step < len(merge_distances):
                cut_distance = merge_distances[cut_step]
                metrics['cut_distance'] = float(cut_distance)
                metrics['relative_cut_distance'] = float(
                    cut_distance / merge_distances[-1] if merge_distances[-1] > 0 else 0
                )
            else:
                metrics['cut_distance'] = 0.0
                metrics['relative_cut_distance'] = 0.0
            
            # Cluster count metrics
            resulting_clusters = n_initial - cut_step
            metrics['resulting_clusters'] = resulting_clusters
            metrics['cluster_reduction_ratio'] = float(
                (n_initial - resulting_clusters) / n_initial
            )
            
            # Distance jump at cut
            if cut_step < len(merge_distances) - 1:
                distance_jump = merge_distances[cut_step + 1] - merge_distances[cut_step]
                metrics['distance_jump_at_cut'] = float(distance_jump)
            else:
                metrics['distance_jump_at_cut'] = 0.0
        
        return metrics
    
    def _create_single_cluster_result(self, 
                                    clustering_result: ClusteringResult) -> OptimalCutResult:
        """
        Create result for case with no valid cuts (single cluster)
        
        Args:
            clustering_result: Clustering results
            
        Returns:
            OptimalCutResult for single cluster
        """
        inconsistency_analysis = InconsistencyAnalysis(
            inconsistency_coefficients=np.array([]),
            optimal_cut_step=0,
            optimal_n_clusters=1,
            max_inconsistency=0.0,
            distance_jumps=np.array([])
        )
        
        return OptimalCutResult(
            optimal_n_clusters=1,
            cut_distance=0.0,
            cut_step=0,
            method_used="single_cluster",
            inconsistency_analysis=inconsistency_analysis,
            quality_metrics={'resulting_clusters': 1}
        )
    
    def get_clusters_at_cut(self, 
                          clustering_result: ClusteringResult,
                          cut_step: int) -> List:
        """
        Get the clusters that would result from cutting at a specific step
        
        Args:
            clustering_result: Clustering results
            cut_step: Step at which to cut the dendrogram
            
        Returns:
            List of clusters at the cut point
        """
        if cut_step <= 0:
            return clustering_result.final_clusters
        
        if cut_step >= len(clustering_result.merge_steps):
            # Return initial clusters (no merges applied)
            # This would require tracking initial state
            return []
        
        # For now, return final clusters
        # In a full implementation, we would reconstruct the state at cut_step
        return clustering_result.final_clusters
    
    def analyze_cut_stability(self, 
                            clustering_result: ClusteringResult,
                            cut_result: OptimalCutResult,
                            stability_window: int = 3) -> Dict:
        """
        Analyze stability of the optimal cut by examining nearby cuts
        
        Args:
            clustering_result: Clustering results
            cut_result: Optimal cut result
            stability_window: Number of steps around optimal cut to analyze
            
        Returns:
            Dictionary with stability metrics
        """
        merge_distances = clustering_result.merge_distances
        optimal_step = cut_result.cut_step
        
        stability_metrics = {
            'is_stable': True,
            'stability_score': 1.0,
            'alternative_cuts': []
        }
        
        if len(merge_distances) > stability_window * 2:
            # Analyze cuts in the stability window
            start_step = max(0, optimal_step - stability_window)
            end_step = min(len(merge_distances), optimal_step + stability_window + 1)
            
            # Calculate distance jumps in window
            window_distances = merge_distances[start_step:end_step]
            if len(window_distances) > 1:
                window_jumps = np.diff(window_distances)
                max_jump_in_window = np.max(window_jumps)
                optimal_jump = cut_result.quality_metrics.get('distance_jump_at_cut', 0)
                
                # Stability score based on relative jump size
                if max_jump_in_window > 0:
                    stability_metrics['stability_score'] = float(
                        optimal_jump / max_jump_in_window
                    )
                
                # Check if optimal cut is clearly the best in window
                stability_metrics['is_stable'] = optimal_jump >= max_jump_in_window * 0.8
        
        return stability_metrics
