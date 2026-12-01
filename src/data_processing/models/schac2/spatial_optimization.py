#!/usr/bin/env python3
"""
Spatial Optimization Module for SCHAC2

Implements optimized spatial analysis with reduced computational complexity:
1. Fast spatial indexing using R-tree or grid-based approaches
2. Efficient contiguity detection with geometric optimizations
3. Incremental spatial graph updates during clustering
4. Memory-efficient spatial data structures
"""

import numpy as np
from typing import List, Dict, Tuple, Optional, Set
from dataclasses import dataclass
import logging
from rtree import index
from shapely.geometry import Point, Polygon
from shapely.ops import unary_union

from .population_guided_init import PopulationNode

logger = logging.getLogger(__name__)

@dataclass
class FastSpatialGraph:
    """
    Memory-efficient spatial graph representation
    
    Attributes:
        adjacency_dict: Dictionary mapping node_id to neighbor set
        node_positions: Dictionary mapping node_id to centroid coordinates
        spatial_index: R-tree spatial index for fast queries
        total_connections: Total number of spatial connections
    """
    adjacency_dict: Dict[int, Set[int]]
    node_positions: Dict[int, Tuple[float, float]]
    spatial_index: index.Index
    total_connections: int

class SpatialOptimizer:
    """
    Optimized spatial operations for SCHAC2
    
    Provides fast spatial analysis methods with reduced complexity:
    - R-tree indexing for efficient spatial queries
    - Optimized contiguity detection
    - Incremental graph updates
    """
    
    def __init__(self, max_search_distance: float = 200.0):
        """
        Initialize spatial optimizer
        
        Args:
            max_search_distance: Maximum distance for spatial queries (meters)
        """
        self.max_search_distance = max_search_distance
        self.logger = logging.getLogger(f"{__name__}.{self.__class__.__name__}")
    
    def build_spatial_index(self, nodes: List[PopulationNode]) -> index.Index:
        """
        Build R-tree spatial index for fast spatial queries
        
        Args:
            nodes: List of population nodes
            
        Returns:
            R-tree spatial index
        """
        self.logger.info(f"Building spatial index for {len(nodes)} nodes")
        
        # Create R-tree index
        spatial_idx = index.Index()
        
        for node in nodes:
            # Get bounding box of node geometry
            bounds = node.geometry.bounds  # (minx, miny, maxx, maxy)
            spatial_idx.insert(node.node_id, bounds)
        
        self.logger.info("Spatial index built successfully")
        return spatial_idx
    
    def detect_fast_contiguity(self, 
                             nodes: List[PopulationNode],
                             spatial_idx: index.Index) -> Dict[int, Set[int]]:
        """
        Fast contiguity detection using spatial indexing
        
        Args:
            nodes: List of population nodes
            spatial_idx: R-tree spatial index
            
        Returns:
            Dictionary mapping node_id to set of contiguous neighbor IDs
        """
        self.logger.info("Detecting spatial contiguity with optimized algorithm")
        
        node_dict = {node.node_id: node for node in nodes}
        contiguity_map = {node.node_id: set() for node in nodes}
        
        for node in nodes:
            # Get candidate neighbors using spatial index
            bounds = node.geometry.bounds
            # Expand bounds by search distance
            expanded_bounds = (
                bounds[0] - self.max_search_distance,
                bounds[1] - self.max_search_distance,
                bounds[2] + self.max_search_distance,
                bounds[3] + self.max_search_distance
            )
            
            candidate_ids = list(spatial_idx.intersection(expanded_bounds))
            
            # Check actual contiguity with candidates
            for candidate_id in candidate_ids:
                if candidate_id == node.node_id:
                    continue
                
                candidate_node = node_dict[candidate_id]
                
                # Fast distance check first
                distance = np.sqrt(
                    (node.centroid[0] - candidate_node.centroid[0])**2 +
                    (node.centroid[1] - candidate_node.centroid[1])**2
                )
                
                if distance <= self.max_search_distance:
                    # Detailed geometric check
                    if (node.geometry.touches(candidate_node.geometry) or 
                        node.geometry.intersects(candidate_node.geometry)):
                        contiguity_map[node.node_id].add(candidate_id)
        
        total_connections = sum(len(neighbors) for neighbors in contiguity_map.values()) // 2
        self.logger.info(f"Detected {total_connections} spatial connections")
        
        return contiguity_map

class OptimizedSpatialAnalyzer:
    """
    Main spatial analyzer for SCHAC2 with performance optimizations
    
    Coordinates spatial operations with focus on efficiency:
    - Fast spatial graph construction and updates
    - Optimized neighbor detection
    - Memory-efficient data structures
    """
    
    def __init__(self, max_search_distance: float = 200.0):
        """
        Initialize optimized spatial analyzer
        
        Args:
            max_search_distance: Maximum distance for spatial relationships
        """
        self.max_search_distance = max_search_distance
        self.spatial_optimizer = SpatialOptimizer(max_search_distance)
        self.logger = logging.getLogger(f"{__name__}.{self.__class__.__name__}")
    
    def create_fast_spatial_graph(self, nodes: List[PopulationNode]) -> FastSpatialGraph:
        """
        Create optimized spatial graph from population nodes
        
        Args:
            nodes: List of population nodes
            
        Returns:
            FastSpatialGraph with optimized spatial relationships
        """
        self.logger.info(f"Creating fast spatial graph for {len(nodes)} nodes")
        
        # Build spatial index
        spatial_idx = self.spatial_optimizer.build_spatial_index(nodes)
        
        # Detect contiguity relationships
        adjacency_dict = self.spatial_optimizer.detect_fast_contiguity(nodes, spatial_idx)
        
        # Create node positions dictionary
        node_positions = {node.node_id: node.centroid for node in nodes}
        
        # Update neighbor sets in nodes
        for node in nodes:
            node.neighbors = adjacency_dict[node.node_id]
        
        # Calculate total connections
        total_connections = sum(len(neighbors) for neighbors in adjacency_dict.values()) // 2
        
        fast_graph = FastSpatialGraph(
            adjacency_dict=adjacency_dict,
            node_positions=node_positions,
            spatial_index=spatial_idx,
            total_connections=total_connections
        )
        
        self.logger.info(f"Fast spatial graph created with {total_connections} connections")
        return fast_graph
    
    def update_spatial_graph_after_merge(self,
                                       spatial_graph: FastSpatialGraph,
                                       merged_node: PopulationNode,
                                       removed_node_ids: List[int]) -> FastSpatialGraph:
        """
        Efficiently update spatial graph after node merge
        
        Args:
            spatial_graph: Current spatial graph
            merged_node: New merged node
            removed_node_ids: IDs of nodes that were merged
            
        Returns:
            Updated FastSpatialGraph
        """
        # Create updated adjacency dictionary
        updated_adjacency = spatial_graph.adjacency_dict.copy()
        
        # Remove old nodes
        for node_id in removed_node_ids:
            if node_id in updated_adjacency:
                # Remove connections to this node from all neighbors
                for neighbor_id in updated_adjacency[node_id]:
                    if neighbor_id in updated_adjacency:
                        updated_adjacency[neighbor_id].discard(node_id)
                
                # Remove the node itself
                del updated_adjacency[node_id]
        
        # Add merged node
        updated_adjacency[merged_node.node_id] = merged_node.neighbors.copy()
        
        # Update neighbor connections to point to merged node
        for neighbor_id in merged_node.neighbors:
            if neighbor_id in updated_adjacency:
                updated_adjacency[neighbor_id].add(merged_node.node_id)
        
        # Update node positions
        updated_positions = spatial_graph.node_positions.copy()
        for node_id in removed_node_ids:
            if node_id in updated_positions:
                del updated_positions[node_id]
        updated_positions[merged_node.node_id] = merged_node.centroid
        
        # Update spatial index (simplified - in practice, could be more efficient)
        new_spatial_idx = index.Index()
        bounds = merged_node.geometry.bounds
        new_spatial_idx.insert(merged_node.node_id, bounds)
        
        # Add remaining nodes to index
        for node_id, position in updated_positions.items():
            if node_id != merged_node.node_id:
                # Approximate bounds from position (assuming square cells)
                cell_size = 100  # meters
                half_size = cell_size / 2
                x, y = position
                bounds = (x - half_size, y - half_size, x + half_size, y + half_size)
                new_spatial_idx.insert(node_id, bounds)
        
        # Calculate total connections
        total_connections = sum(len(neighbors) for neighbors in updated_adjacency.values()) // 2
        
        return FastSpatialGraph(
            adjacency_dict=updated_adjacency,
            node_positions=updated_positions,
            spatial_index=new_spatial_idx,
            total_connections=total_connections
        )
    
    def calculate_spatial_coherence(self, nodes: List[PopulationNode]) -> Dict[str, float]:
        """
        Calculate spatial coherence metrics for clustering quality assessment
        
        Args:
            nodes: List of clustered nodes
            
        Returns:
            Dictionary with spatial coherence metrics
        """
        if not nodes:
            return {'coherence_score': 0.0, 'compactness': 0.0, 'connectivity': 0.0}
        
        # Calculate compactness (area to perimeter ratio)
        compactness_scores = []
        for node in nodes:
            if hasattr(node.geometry, 'area') and hasattr(node.geometry, 'length'):
                area = node.geometry.area
                perimeter = node.geometry.length
                if perimeter > 0:
                    # Normalized compactness (circle = 1.0)
                    compactness = (4 * np.pi * area) / (perimeter ** 2)
                    compactness_scores.append(compactness)
        
        avg_compactness = np.mean(compactness_scores) if compactness_scores else 0.0
        
        # Calculate connectivity (average neighbors per node)
        neighbor_counts = [len(node.neighbors) for node in nodes]
        avg_connectivity = np.mean(neighbor_counts) if neighbor_counts else 0.0
        
        # Overall coherence score (weighted combination)
        coherence_score = 0.6 * avg_compactness + 0.4 * (avg_connectivity / 8.0)  # Normalize connectivity
        
        return {
            'coherence_score': coherence_score,
            'compactness': avg_compactness,
            'connectivity': avg_connectivity,
            'compactness_std': np.std(compactness_scores) if compactness_scores else 0.0
        }
    
    def find_isolated_nodes(self, nodes: List[PopulationNode]) -> List[int]:
        """
        Find nodes with no spatial connections (isolated nodes)
        
        Args:
            nodes: List of population nodes
            
        Returns:
            List of isolated node IDs
        """
        isolated_nodes = []
        
        for node in nodes:
            if len(node.neighbors) == 0:
                isolated_nodes.append(node.node_id)
        
        if isolated_nodes:
            self.logger.warning(f"Found {len(isolated_nodes)} isolated nodes")
        
        return isolated_nodes
    
    def calculate_cluster_distances(self, nodes: List[PopulationNode]) -> np.ndarray:
        """
        Calculate distance matrix between cluster centroids
        
        Args:
            nodes: List of clustered nodes
            
        Returns:
            Distance matrix between clusters
        """
        n_nodes = len(nodes)
        distance_matrix = np.zeros((n_nodes, n_nodes))
        
        for i, node1 in enumerate(nodes):
            for j, node2 in enumerate(nodes[i+1:], i+1):
                distance = np.sqrt(
                    (node1.centroid[0] - node2.centroid[0])**2 +
                    (node1.centroid[1] - node2.centroid[1])**2
                )
                distance_matrix[i, j] = distance
                distance_matrix[j, i] = distance
        
        return distance_matrix
