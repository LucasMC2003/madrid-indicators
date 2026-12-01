#!/usr/bin/env python3
"""
SCHAC Spatial Analysis Module

Handles spatial contiguity detection and distance calculations between clusters.
Implements efficient algorithms for neighbor detection and average linkage distance.
"""

import numpy as np
from typing import Dict, Set, List, Tuple, Optional
from dataclasses import dataclass
from scipy.spatial.distance import pdist, squareform
import logging

from .initialization import MicroCluster

logger = logging.getLogger(__name__)

@dataclass
class SpatialGraph:
    """
    Represents the spatial relationship graph between clusters
    
    Attributes:
        adjacency_matrix: Boolean matrix indicating contiguity
        distance_matrix: Matrix of average linkage distances
        cluster_ids: List of cluster IDs corresponding to matrix indices
        contiguous_pairs: Set of tuples representing contiguous cluster pairs
    """
    adjacency_matrix: np.ndarray
    distance_matrix: np.ndarray
    cluster_ids: List[int]
    contiguous_pairs: Set[Tuple[int, int]]

class ContiguityAnalyzer:
    """
    Analyzes spatial contiguity between clusters using Queen's case connectivity
    """
    
    def __init__(self, tolerance: float = 1e-6):
        """
        Initialize contiguity analyzer
        
        Args:
            tolerance: Tolerance for geometric operations
        """
        self.tolerance = tolerance
    
    def analyze_contiguity(self, 
                          clusters: List[MicroCluster]) -> Dict[int, Set[int]]:
        """
        Analyze contiguity relationships between all clusters
        
        Args:
            clusters: List of micro-clusters
            
        Returns:
            Dictionary mapping cluster_id to set of contiguous neighbor IDs
        """
        logger.info(f"Analyzing contiguity for {len(clusters)} clusters")
        
        contiguity_map = {}
        
        # Initialize with existing neighbor information from initialization
        for cluster in clusters:
            contiguity_map[cluster.cluster_id] = cluster.neighbors.copy()
        
        return contiguity_map
    
    def is_contiguous(self, 
                     cluster1: MicroCluster, 
                     cluster2: MicroCluster) -> bool:
        """
        Check if two clusters are spatially contiguous (share border or vertex)
        
        Args:
            cluster1: First cluster
            cluster2: Second cluster
            
        Returns:
            True if clusters are contiguous
        """
        # Check if they are already marked as neighbors
        if cluster2.cluster_id in cluster1.neighbors:
            return True
        
        # Geometric contiguity check using touches or intersects
        try:
            return (cluster1.geometry.touches(cluster2.geometry) or 
                   cluster1.geometry.intersects(cluster2.geometry))
        except Exception as e:
            logger.warning(f"Geometric contiguity check failed for clusters "
                          f"{cluster1.cluster_id} and {cluster2.cluster_id}: {e}")
            return False
    
    def update_contiguity_after_merge(self, 
                                    contiguity_map: Dict[int, Set[int]],
                                    merged_cluster_id: int,
                                    absorbed_cluster_ids: List[int]) -> Dict[int, Set[int]]:
        """
        Update contiguity relationships after cluster merge
        
        Args:
            contiguity_map: Current contiguity relationships
            merged_cluster_id: ID of the resulting merged cluster
            absorbed_cluster_ids: IDs of clusters that were absorbed
            
        Returns:
            Updated contiguity map
        """
        # Collect all neighbors of absorbed clusters
        new_neighbors = set()
        for absorbed_id in absorbed_cluster_ids:
            if absorbed_id in contiguity_map:
                new_neighbors.update(contiguity_map[absorbed_id])
        
        # Remove self-references and absorbed clusters
        new_neighbors.discard(merged_cluster_id)
        for absorbed_id in absorbed_cluster_ids:
            new_neighbors.discard(absorbed_id)
        
        # Update merged cluster's neighbors
        if merged_cluster_id in contiguity_map:
            contiguity_map[merged_cluster_id].update(new_neighbors)
        else:
            contiguity_map[merged_cluster_id] = new_neighbors
        
        # Update neighbors to point to merged cluster
        for neighbor_id in new_neighbors:
            if neighbor_id in contiguity_map:
                # Remove references to absorbed clusters
                for absorbed_id in absorbed_cluster_ids:
                    contiguity_map[neighbor_id].discard(absorbed_id)
                # Add reference to merged cluster
                contiguity_map[neighbor_id].add(merged_cluster_id)
        
        # Remove absorbed clusters from contiguity map
        for absorbed_id in absorbed_cluster_ids:
            contiguity_map.pop(absorbed_id, None)
        
        return contiguity_map

class DistanceCalculator:
    """
    Calculates distances between clusters using average linkage criterion
    """
    
    def __init__(self, distance_metric: str = 'euclidean'):
        """
        Initialize distance calculator
        
        Args:
            distance_metric: Distance metric to use ('euclidean', 'manhattan')
        """
        self.distance_metric = distance_metric
    
    def calculate_average_linkage_distance(self, 
                                         cluster1: MicroCluster, 
                                         cluster2: MicroCluster) -> float:
        """
        Calculate average linkage distance between two clusters
        
        Mathematical formulation:
        d(C_α, C_β) = (1 / |C_α| * |C_β|) * Σ Σ distance(c_i, c_j)
        
        Args:
            cluster1: First cluster
            cluster2: Second cluster
            
        Returns:
            Average linkage distance
        """
        # For micro-clusters (single cells), this is just the Euclidean distance
        # between centroids. For merged clusters, we would need to track
        # all original cell positions.
        
        x1, y1 = cluster1.centroid
        x2, y2 = cluster2.centroid
        
        if self.distance_metric == 'euclidean':
            return np.sqrt((x2 - x1)**2 + (y2 - y1)**2)
        elif self.distance_metric == 'manhattan':
            return abs(x2 - x1) + abs(y2 - y1)
        else:
            raise ValueError(f"Unknown distance metric: {self.distance_metric}")
    
    def calculate_distance_matrix(self, 
                                clusters: List[MicroCluster]) -> np.ndarray:
        """
        Calculate distance matrix for all cluster pairs
        
        Args:
            clusters: List of clusters
            
        Returns:
            Symmetric distance matrix
        """
        n_clusters = len(clusters)
        distance_matrix = np.zeros((n_clusters, n_clusters))
        
        for i in range(n_clusters):
            for j in range(i + 1, n_clusters):
                distance = self.calculate_average_linkage_distance(
                    clusters[i], clusters[j]
                )
                distance_matrix[i, j] = distance
                distance_matrix[j, i] = distance  # Symmetric
        
        return distance_matrix
    
    def update_distances_after_merge(self, 
                                   distance_matrix: np.ndarray,
                                   cluster_lookup: Dict[int, MicroCluster],
                                   merged_cluster: MicroCluster,
                                   absorbed_cluster_ids: List[int]) -> np.ndarray:
        """
        Update distance matrix after cluster merge using average linkage
        
        Args:
            distance_matrix: Current distance matrix
            cluster_lookup: Mapping of cluster_id to cluster
            merged_cluster: The resulting merged cluster
            absorbed_cluster_ids: IDs of absorbed clusters
            
        Returns:
            Updated distance matrix
        """
        # For simplicity, recalculate distances to the merged cluster
        # In a full implementation, we would use the average linkage update formula
        
        merged_id = merged_cluster.cluster_id
        
        # Update distances from merged cluster to all others
        for other_id, other_cluster in cluster_lookup.items():
            if other_id != merged_id and other_id not in absorbed_cluster_ids:
                distance = self.calculate_average_linkage_distance(
                    merged_cluster, other_cluster
                )
                # Update both directions
                if merged_id < len(distance_matrix) and other_id < len(distance_matrix):
                    distance_matrix[merged_id, other_id] = distance
                    distance_matrix[other_id, merged_id] = distance
        
        return distance_matrix

class SpatialGraphBuilder:
    """
    Builds and maintains the spatial graph for SCHAC clustering
    """
    
    def __init__(self, 
                 contiguity_analyzer: Optional[ContiguityAnalyzer] = None,
                 distance_calculator: Optional[DistanceCalculator] = None):
        """
        Initialize spatial graph builder
        
        Args:
            contiguity_analyzer: Contiguity analyzer instance
            distance_calculator: Distance calculator instance
        """
        self.contiguity_analyzer = contiguity_analyzer or ContiguityAnalyzer()
        self.distance_calculator = distance_calculator or DistanceCalculator()
    
    def build_spatial_graph(self, 
                          clusters: List[MicroCluster]) -> SpatialGraph:
        """
        Build complete spatial graph with contiguity and distances
        
        Args:
            clusters: List of micro-clusters
            
        Returns:
            SpatialGraph with adjacency and distance matrices
        """
        logger.info(f"Building spatial graph for {len(clusters)} clusters")
        
        n_clusters = len(clusters)
        cluster_ids = [cluster.cluster_id for cluster in clusters]
        
        # Build adjacency matrix
        adjacency_matrix = np.zeros((n_clusters, n_clusters), dtype=bool)
        contiguous_pairs = set()
        
        for i, cluster1 in enumerate(clusters):
            for neighbor_id in cluster1.neighbors:
                # Find index of neighbor
                try:
                    j = cluster_ids.index(neighbor_id)
                    adjacency_matrix[i, j] = True
                    adjacency_matrix[j, i] = True  # Symmetric
                    
                    # Store as sorted tuple to avoid duplicates
                    pair = tuple(sorted([cluster1.cluster_id, neighbor_id]))
                    contiguous_pairs.add(pair)
                except ValueError:
                    # Neighbor not in current cluster list (may have been merged)
                    continue
        
        # Calculate distance matrix
        distance_matrix = self.distance_calculator.calculate_distance_matrix(clusters)
        
        logger.info(f"Spatial graph built with {len(contiguous_pairs)} contiguous pairs")
        
        return SpatialGraph(
            adjacency_matrix=adjacency_matrix,
            distance_matrix=distance_matrix,
            cluster_ids=cluster_ids,
            contiguous_pairs=contiguous_pairs
        )
    
    def find_closest_contiguous_pair(self, 
                                   spatial_graph: SpatialGraph,
                                   clusters: List[MicroCluster],
                                   land_use_constraint: bool = True) -> Optional[Tuple[int, int, float]]:
        """
        Find the closest pair of contiguous clusters that satisfy constraints
        
        Args:
            spatial_graph: Current spatial graph
            clusters: List of current clusters
            land_use_constraint: Whether to enforce land-use compatibility
            
        Returns:
            Tuple of (cluster1_id, cluster2_id, distance) or None if no valid pair
        """
        cluster_lookup = {cluster.cluster_id for cluster in clusters}
        cluster_dict = {cluster.cluster_id: cluster for cluster in clusters}
        
        min_distance = float('inf')
        best_pair = None
        
        # Check all contiguous pairs
        for cluster1_id, cluster2_id in spatial_graph.contiguous_pairs:
            # Skip if clusters no longer exist (may have been merged)
            if cluster1_id not in cluster_lookup or cluster2_id not in cluster_lookup:
                continue
            
            cluster1 = cluster_dict[cluster1_id]
            cluster2 = cluster_dict[cluster2_id]
            
            # Apply land-use constraint if enabled
            if land_use_constraint and cluster1.land_use != cluster2.land_use:
                continue
            
            # Find indices in current cluster list
            try:
                idx1 = spatial_graph.cluster_ids.index(cluster1_id)
                idx2 = spatial_graph.cluster_ids.index(cluster2_id)
                distance = spatial_graph.distance_matrix[idx1, idx2]
                
                if distance < min_distance:
                    min_distance = distance
                    best_pair = (cluster1_id, cluster2_id, distance)
            except ValueError:
                # Cluster not found in spatial graph
                continue
        
        return best_pair
