#!/usr/bin/env python3
"""
SCHAC Clustering Core Module

Implements the core hierarchical agglomerative clustering algorithm with
spatial and land-use constraints. Builds the dendrogram through iterative
merging of the closest contiguous clusters.
"""

import numpy as np
from typing import List, Dict, Tuple, Optional, Set
from dataclasses import dataclass
from shapely.geometry import Polygon
from shapely.ops import unary_union
import logging
import time

from .initialization import MicroCluster
from .spatial_analysis import SpatialGraph, SpatialGraphBuilder, ContiguityAnalyzer, DistanceCalculator

logger = logging.getLogger(__name__)

@dataclass
class MergeStep:
    """
    Represents a single merge step in the hierarchical clustering
    
    Attributes:
        step_number: Sequential step number (0-based)
        cluster1_id: ID of first cluster being merged
        cluster2_id: ID of second cluster being merged
        merged_cluster_id: ID of the resulting merged cluster
        merge_distance: Distance at which clusters were merged
        n_clusters_remaining: Number of clusters after this merge
        merged_cluster: The resulting MicroCluster after merge
    """
    step_number: int
    cluster1_id: int
    cluster2_id: int
    merged_cluster_id: int
    merge_distance: float
    n_clusters_remaining: int
    merged_cluster: MicroCluster

@dataclass
class ClusteringResult:
    """
    Results from the hierarchical clustering process
    
    Attributes:
        merge_steps: List of all merge steps performed
        final_clusters: Final set of clusters before optimal cut
        merge_distances: Array of merge distances for dendrogram analysis
        processing_time: Time taken for clustering
        n_initial_clusters: Number of clusters at start
        n_merge_steps: Total number of merge steps performed
        spatial_graph: Final spatial graph state
    """
    merge_steps: List[MergeStep]
    final_clusters: List[MicroCluster]
    merge_distances: np.ndarray
    processing_time: float
    n_initial_clusters: int
    n_merge_steps: int
    spatial_graph: SpatialGraph

class SCHACClusteringCore:
    """
    Core hierarchical agglomerative clustering engine with spatial constraints
    """
    
    def __init__(self, 
                 land_use_constraint: bool = True,
                 distance_metric: str = 'euclidean',
                 min_clusters: int = 2):
        """
        Initialize SCHAC clustering core
        
        Args:
            land_use_constraint: Whether to enforce land-use compatibility
            distance_metric: Distance metric for linkage calculation
            min_clusters: Minimum number of clusters to maintain
        """
        self.land_use_constraint = land_use_constraint
        self.distance_metric = distance_metric
        self.min_clusters = min_clusters
        
        # Initialize spatial analysis components
        self.contiguity_analyzer = ContiguityAnalyzer()
        self.distance_calculator = DistanceCalculator(distance_metric)
        self.spatial_graph_builder = SpatialGraphBuilder(
            self.contiguity_analyzer, 
            self.distance_calculator
        )
    
    def perform_hierarchical_clustering(self, 
                                      initial_clusters: List[MicroCluster]) -> ClusteringResult:
        """
        Perform complete hierarchical agglomerative clustering
        
        Args:
            initial_clusters: List of initial micro-clusters
            
        Returns:
            ClusteringResult with merge history and final state
        """
        start_time = time.time()
        
        logger.info(f"Starting hierarchical clustering with {len(initial_clusters)} initial clusters")
        
        # Initialize working variables
        current_clusters = initial_clusters.copy()
        cluster_lookup = {cluster.cluster_id: cluster for cluster in current_clusters}
        merge_steps = []
        next_cluster_id = max(cluster.cluster_id for cluster in current_clusters) + 1
        
        # Build initial spatial graph
        spatial_graph = self.spatial_graph_builder.build_spatial_graph(current_clusters)
        
        # Perform iterative merging
        step_number = 0
        while len(current_clusters) > self.min_clusters:
            # Find closest contiguous pair
            closest_pair = self.spatial_graph_builder.find_closest_contiguous_pair(
                spatial_graph, current_clusters, self.land_use_constraint
            )
            
            if closest_pair is None:
                logger.warning(f"No more valid merge pairs found at step {step_number}. "
                             f"Stopping with {len(current_clusters)} clusters.")
                break
            
            cluster1_id, cluster2_id, merge_distance = closest_pair
            
            # Perform merge
            merged_cluster = self._merge_clusters(
                cluster_lookup[cluster1_id], 
                cluster_lookup[cluster2_id],
                next_cluster_id
            )
            
            # Record merge step
            merge_step = MergeStep(
                step_number=step_number,
                cluster1_id=cluster1_id,
                cluster2_id=cluster2_id,
                merged_cluster_id=next_cluster_id,
                merge_distance=merge_distance,
                n_clusters_remaining=len(current_clusters) - 1,
                merged_cluster=merged_cluster
            )
            merge_steps.append(merge_step)
            
            # Update data structures
            current_clusters = [c for c in current_clusters 
                              if c.cluster_id not in [cluster1_id, cluster2_id]]
            current_clusters.append(merged_cluster)
            
            # Update cluster lookup
            del cluster_lookup[cluster1_id]
            del cluster_lookup[cluster2_id]
            cluster_lookup[next_cluster_id] = merged_cluster
            
            # Update spatial graph
            spatial_graph = self._update_spatial_graph_after_merge(
                spatial_graph, current_clusters, merged_cluster, 
                [cluster1_id, cluster2_id]
            )
            
            logger.debug(f"Step {step_number}: Merged clusters {cluster1_id} and {cluster2_id} "
                        f"into {next_cluster_id} (distance: {merge_distance:.2f})")
            
            step_number += 1
            next_cluster_id += 1
        
        processing_time = time.time() - start_time
        
        # Extract merge distances for dendrogram analysis
        merge_distances = np.array([step.merge_distance for step in merge_steps])
        
        logger.info(f"Hierarchical clustering completed in {processing_time:.2f} seconds")
        logger.info(f"Performed {len(merge_steps)} merge steps")
        logger.info(f"Final number of clusters: {len(current_clusters)}")
        
        return ClusteringResult(
            merge_steps=merge_steps,
            final_clusters=current_clusters,
            merge_distances=merge_distances,
            processing_time=processing_time,
            n_initial_clusters=len(initial_clusters),
            n_merge_steps=len(merge_steps),
            spatial_graph=spatial_graph
        )
    
    def _merge_clusters(self, 
                       cluster1: MicroCluster, 
                       cluster2: MicroCluster,
                       new_cluster_id: int) -> MicroCluster:
        """
        Merge two clusters into a new cluster
        
        Args:
            cluster1: First cluster to merge
            cluster2: Second cluster to merge
            new_cluster_id: ID for the new merged cluster
            
        Returns:
            New merged MicroCluster
        """
        # Combine populations
        total_population = cluster1.population + cluster2.population
        
        # Calculate population-weighted centroid
        if total_population > 0:
            x1, y1 = cluster1.centroid
            x2, y2 = cluster2.centroid
            
            new_x = (cluster1.population * x1 + cluster2.population * x2) / total_population
            new_y = (cluster1.population * y1 + cluster2.population * y2) / total_population
            new_centroid = (new_x, new_y)
        else:
            # Fallback to geometric centroid
            x1, y1 = cluster1.centroid
            x2, y2 = cluster2.centroid
            new_centroid = ((x1 + x2) / 2, (y1 + y2) / 2)
        
        # Merge geometries
        try:
            merged_geometry = unary_union([cluster1.geometry, cluster2.geometry])
            if hasattr(merged_geometry, 'geoms'):
                # Handle MultiPolygon case - take the largest polygon
                largest_polygon = max(merged_geometry.geoms, key=lambda p: p.area)
                merged_geometry = largest_polygon
        except Exception as e:
            logger.warning(f"Geometry merge failed for clusters {cluster1.cluster_id} "
                          f"and {cluster2.cluster_id}: {e}")
            # Fallback to convex hull of centroids
            from shapely.geometry import Point
            merged_geometry = Point(new_centroid).buffer(100)  # 100m buffer
        
        # Calculate new area
        new_area = merged_geometry.area
        
        # Determine land use (prioritize the cluster with more population)
        if cluster1.population >= cluster2.population:
            new_land_use = cluster1.land_use
        else:
            new_land_use = cluster2.land_use
        
        # Combine original cell IDs
        new_original_cell_ids = cluster1.original_cell_ids.union(cluster2.original_cell_ids)
        
        # Combine neighbors (excluding the merged clusters themselves)
        new_neighbors = cluster1.neighbors.union(cluster2.neighbors)
        new_neighbors.discard(cluster1.cluster_id)
        new_neighbors.discard(cluster2.cluster_id)
        
        return MicroCluster(
            cluster_id=new_cluster_id,
            population=total_population,
            centroid=new_centroid,
            geometry=merged_geometry,
            land_use=new_land_use,
            area=new_area,
            original_cell_ids=new_original_cell_ids,
            neighbors=new_neighbors
        )
    
    def _update_spatial_graph_after_merge(self, 
                                        spatial_graph: SpatialGraph,
                                        current_clusters: List[MicroCluster],
                                        merged_cluster: MicroCluster,
                                        absorbed_cluster_ids: List[int]) -> SpatialGraph:
        """
        Update spatial graph after cluster merge
        
        Args:
            spatial_graph: Current spatial graph
            current_clusters: Updated list of clusters
            merged_cluster: The newly merged cluster
            absorbed_cluster_ids: IDs of clusters that were absorbed
            
        Returns:
            Updated spatial graph
        """
        # For efficiency, rebuild the spatial graph
        # In a production implementation, we would incrementally update
        return self.spatial_graph_builder.build_spatial_graph(current_clusters)
    
    def get_clustering_statistics(self, result: ClusteringResult) -> Dict:
        """
        Calculate statistics about the clustering process
        
        Args:
            result: ClusteringResult to analyze
            
        Returns:
            Dictionary of clustering statistics
        """
        stats = {
            'n_initial_clusters': result.n_initial_clusters,
            'n_final_clusters': len(result.final_clusters),
            'n_merge_steps': result.n_merge_steps,
            'processing_time': result.processing_time,
            'merge_distance_stats': {}
        }
        
        if len(result.merge_distances) > 0:
            stats['merge_distance_stats'] = {
                'min': float(np.min(result.merge_distances)),
                'max': float(np.max(result.merge_distances)),
                'mean': float(np.mean(result.merge_distances)),
                'std': float(np.std(result.merge_distances)),
                'median': float(np.median(result.merge_distances))
            }
        
        # Final cluster statistics
        if result.final_clusters:
            populations = [cluster.population for cluster in result.final_clusters]
            areas = [cluster.area for cluster in result.final_clusters]
            
            stats['final_cluster_stats'] = {
                'population_stats': {
                    'total': sum(populations),
                    'mean': np.mean(populations),
                    'std': np.std(populations),
                    'min': min(populations),
                    'max': max(populations)
                },
                'area_stats': {
                    'total_km2': sum(areas) / 1_000_000,
                    'mean_km2': np.mean(areas) / 1_000_000,
                    'std_km2': np.std(areas) / 1_000_000,
                    'min_km2': min(areas) / 1_000_000,
                    'max_km2': max(areas) / 1_000_000
                }
            }
        
        return stats
    
    def validate_clustering_result(self, result: ClusteringResult) -> Dict[str, bool]:
        """
        Validate the clustering result
        
        Args:
            result: ClusteringResult to validate
            
        Returns:
            Dictionary of validation checks
        """
        validations = {}
        
        # Check if we have merge steps
        validations['has_merge_steps'] = len(result.merge_steps) > 0
        
        # Check if merge distances are non-decreasing (hierarchical property)
        if len(result.merge_distances) > 1:
            validations['non_decreasing_distances'] = all(
                result.merge_distances[i] <= result.merge_distances[i+1] 
                for i in range(len(result.merge_distances)-1)
            )
        else:
            validations['non_decreasing_distances'] = True
        
        # Check if final clusters have positive populations
        validations['positive_populations'] = all(
            cluster.population > 0 for cluster in result.final_clusters
        )
        
        # Check if cluster IDs are unique
        cluster_ids = [cluster.cluster_id for cluster in result.final_clusters]
        validations['unique_cluster_ids'] = len(cluster_ids) == len(set(cluster_ids))
        
        # Check if all clusters have valid geometries
        validations['valid_geometries'] = all(
            cluster.geometry.is_valid for cluster in result.final_clusters
        )
        
        # Overall validation
        validations['overall_valid'] = all(validations.values())
        
        return validations
