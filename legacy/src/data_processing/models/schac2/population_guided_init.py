#!/usr/bin/env python3
"""
Population-Guided Initialization Module for SCHAC2

Implements optimized initialization strategy that:
1. Prioritizes most populated nodes for faster convergence
2. Pre-clusters contiguous same-type cells up to population thresholds
3. Reduces initial cluster count through intelligent merging
4. Maintains spatial coherence while improving performance
"""

import numpy as np
import pandas as pd
from typing import List, Dict, Tuple, Optional, Set
from dataclasses import dataclass
from shapely.geometry import Point, Polygon
from shapely.ops import unary_union
import logging
import time

logger = logging.getLogger(__name__)

@dataclass
class PopulationNode:
    """
    Optimized node representation for population-guided clustering
    
    Attributes:
        node_id: Unique identifier
        centroid: Population-weighted centroid coordinates
        geometry: Spatial geometry (Point or Polygon)
        population: Total population
        area_km2: Area in square kilometers
        land_use: Primary land use type
        constituent_cells: List of original cell IDs that form this node
        neighbors: Set of neighboring node IDs
        priority_score: Population-based priority for clustering order
    """
    node_id: int
    centroid: Tuple[float, float]
    geometry: Polygon
    population: float
    area_km2: float
    land_use: str
    constituent_cells: List[int]
    neighbors: Set[int]
    priority_score: float

@dataclass
class PreClusteringConfig:
    """
    Configuration for population-guided pre-clustering
    
    Attributes:
        top_n_nodes: Number of most populated nodes to prioritize (default: 50)
        population_threshold_pct: Max percentage of municipal population per pre-cluster
        max_preclusters_per_landuse: Maximum pre-clusters per land use type
        min_population_for_priority: Minimum population to be considered high-priority
        contiguity_requirement: Whether pre-clusters must be spatially contiguous
        same_landuse_only: Whether to only merge cells of same land use type
        max_merge_distance: Maximum distance for merging cells (meters)
    """
    top_n_nodes: int = 50
    population_threshold_pct: float = 0.05  # 5% of municipal population
    max_preclusters_per_landuse: int = 10
    min_population_for_priority: float = 10.0
    contiguity_requirement: bool = True
    same_landuse_only: bool = True
    max_merge_distance: float = 200.0  # 200 meters

@dataclass
class PreClusteringResult:
    """
    Results from population-guided pre-clustering
    
    Attributes:
        population_nodes: List of optimized population nodes
        n_original_cells: Number of original dasymetric cells
        n_population_nodes: Number of resulting population nodes
        reduction_ratio: Data reduction ratio (original/final)
        priority_nodes: List of high-priority node IDs
        processing_time: Time taken for pre-clustering
        landuse_distribution: Distribution of nodes by land use type
        population_conservation: Population conservation statistics
    """
    population_nodes: List[PopulationNode]
    n_original_cells: int
    n_population_nodes: int
    reduction_ratio: float
    priority_nodes: List[int]
    processing_time: float
    landuse_distribution: Dict[str, int]
    population_conservation: Dict[str, float]

class PopulationGuidedInitializer:
    """
    Implements population-guided initialization for SCHAC2
    
    This class optimizes the initialization phase by:
    1. Identifying and prioritizing high-population nodes
    2. Pre-clustering contiguous cells of same land use type
    3. Creating optimized spatial graph with reduced complexity
    4. Maintaining population conservation and spatial coherence
    """
    
    def __init__(self, config: PreClusteringConfig):
        """
        Initialize the population-guided initializer
        
        Args:
            config: Pre-clustering configuration parameters
        """
        self.config = config
        self.logger = logging.getLogger(f"{__name__}.{self.__class__.__name__}")
    
    def initialize_from_dasymetric(self, 
                                 dasymetric_data: pd.DataFrame,
                                 population_column: str = 'population',
                                 x_column: str = 'nucleus_x',
                                 y_column: str = 'nucleus_y',
                                 landuse_column: str = 'terrain') -> PreClusteringResult:
        """
        Create optimized population nodes from dasymetric data
        
        Args:
            dasymetric_data: Input dasymetric cell data
            population_column: Column name for population values
            x_column: Column name for x coordinates
            y_column: Column name for y coordinates  
            landuse_column: Column name for land use classification
            
        Returns:
            PreClusteringResult with optimized population nodes
        """
        start_time = time.time()
        
        self.logger.info(f"Starting population-guided initialization with {len(dasymetric_data)} cells")
        
        # Filter populated cells
        populated_data = dasymetric_data[dasymetric_data[population_column] > 0].copy()
        self.logger.info(f"Filtered to {len(populated_data)} populated cells")
        
        # Calculate municipal population for thresholds
        total_population = populated_data[population_column].sum()
        population_threshold = total_population * self.config.population_threshold_pct
        
        # Step 1: Identify priority nodes (most populated)
        priority_nodes = self._identify_priority_nodes(
            populated_data, population_column, x_column, y_column
        )
        
        # Step 2: Create initial population nodes
        initial_nodes = self._create_initial_nodes(
            populated_data, population_column, x_column, y_column, landuse_column
        )
        
        # Step 3: Build spatial neighborhood graph
        spatial_graph = self._build_spatial_graph(initial_nodes)
        
        # Step 4: Perform population-guided pre-clustering
        optimized_nodes = self._perform_preclustering(
            initial_nodes, spatial_graph, population_threshold
        )
        
        # Step 5: Calculate statistics and validate
        processing_time = time.time() - start_time
        
        result = self._create_result(
            optimized_nodes, len(dasymetric_data), priority_nodes, 
            processing_time, total_population
        )
        
        self.logger.info(f"Pre-clustering completed in {processing_time:.2f}s")
        self.logger.info(f"Reduced {len(dasymetric_data)} cells to {len(optimized_nodes)} nodes "
                        f"(reduction ratio: {result.reduction_ratio:.2f})")
        
        return result
    
    def _identify_priority_nodes(self, 
                               data: pd.DataFrame,
                               pop_col: str,
                               x_col: str,
                               y_col: str) -> List[int]:
        """
        Identify high-priority nodes based on population
        
        Args:
            data: Populated cell data
            pop_col: Population column name
            x_col: X coordinate column
            y_col: Y coordinate column
            
        Returns:
            List of priority node indices
        """
        # Sort by population and select top N
        sorted_data = data.sort_values(pop_col, ascending=False)
        
        # Filter by minimum population threshold
        high_pop_data = sorted_data[
            sorted_data[pop_col] >= self.config.min_population_for_priority
        ]
        
        # Select top N nodes
        top_n = min(self.config.top_n_nodes, len(high_pop_data))
        priority_indices = high_pop_data.head(top_n).index.tolist()
        
        self.logger.info(f"Identified {len(priority_indices)} priority nodes "
                        f"(population range: {high_pop_data[pop_col].iloc[-1]:.1f} - "
                        f"{high_pop_data[pop_col].iloc[0]:.1f})")
        
        return priority_indices
    
    def _create_initial_nodes(self,
                            data: pd.DataFrame,
                            pop_col: str,
                            x_col: str,
                            y_col: str,
                            landuse_col: str) -> List[PopulationNode]:
        """
        Create initial population nodes from dasymetric cells
        
        Args:
            data: Populated cell data
            pop_col: Population column name
            x_col: X coordinate column
            y_col: Y coordinate column
            landuse_col: Land use column name
            
        Returns:
            List of initial PopulationNode objects
        """
        nodes = []
        
        for idx, row in data.iterrows():
            # Create point geometry (assuming 100m cells)
            cell_size = 100  # meters
            x, y = row[x_col], row[y_col]
            
            # Create square polygon for cell
            half_size = cell_size / 2
            geometry = Polygon([
                (x - half_size, y - half_size),
                (x + half_size, y - half_size),
                (x + half_size, y + half_size),
                (x - half_size, y + half_size)
            ])
            
            # Calculate priority score (population density + absolute population)
            area_km2 = (cell_size * cell_size) / 1_000_000  # Convert to km²
            density = row[pop_col] / area_km2 if area_km2 > 0 else 0
            priority_score = row[pop_col] * 0.7 + density * 0.3
            
            node = PopulationNode(
                node_id=int(idx),
                centroid=(x, y),
                geometry=geometry,
                population=row[pop_col],
                area_km2=area_km2,
                land_use=str(row.get(landuse_col, 'Unknown')),
                constituent_cells=[int(idx)],
                neighbors=set(),
                priority_score=priority_score
            )
            
            nodes.append(node)
        
        self.logger.info(f"Created {len(nodes)} initial population nodes")
        return nodes
    
    def _build_spatial_graph(self, nodes: List[PopulationNode]) -> Dict[int, Set[int]]:
        """
        Build spatial neighborhood graph between nodes
        
        Args:
            nodes: List of population nodes
            
        Returns:
            Dictionary mapping node_id to set of neighbor node_ids
        """
        self.logger.info("Building spatial neighborhood graph")
        
        spatial_graph = {node.node_id: set() for node in nodes}
        node_dict = {node.node_id: node for node in nodes}
        
        # Use spatial indexing for efficiency
        for i, node1 in enumerate(nodes):
            for j, node2 in enumerate(nodes[i+1:], i+1):
                # Check if nodes are within merge distance
                distance = np.sqrt(
                    (node1.centroid[0] - node2.centroid[0])**2 + 
                    (node1.centroid[1] - node2.centroid[1])**2
                )
                
                if distance <= self.config.max_merge_distance:
                    # Check contiguity if required
                    if self.config.contiguity_requirement:
                        if node1.geometry.touches(node2.geometry) or node1.geometry.intersects(node2.geometry):
                            spatial_graph[node1.node_id].add(node2.node_id)
                            spatial_graph[node2.node_id].add(node1.node_id)
                    else:
                        spatial_graph[node1.node_id].add(node2.node_id)
                        spatial_graph[node2.node_id].add(node1.node_id)
        
        # Update neighbor sets in nodes
        for node in nodes:
            node.neighbors = spatial_graph[node.node_id]
        
        total_connections = sum(len(neighbors) for neighbors in spatial_graph.values()) // 2
        self.logger.info(f"Built spatial graph with {total_connections} connections")
        
        return spatial_graph
    
    def _perform_preclustering(self,
                             nodes: List[PopulationNode],
                             spatial_graph: Dict[int, Set[int]],
                             population_threshold: float) -> List[PopulationNode]:
        """
        Perform population-guided pre-clustering
        
        Args:
            nodes: Initial population nodes
            spatial_graph: Spatial neighborhood graph
            population_threshold: Maximum population per pre-cluster
            
        Returns:
            List of optimized population nodes after pre-clustering
        """
        self.logger.info(f"Starting pre-clustering with population threshold: {population_threshold:.1f}")
        
        node_dict = {node.node_id: node for node in nodes}
        merged_nodes = set()  # Track which nodes have been merged
        result_nodes = []
        
        # Sort nodes by priority score (highest first)
        sorted_nodes = sorted(nodes, key=lambda x: x.priority_score, reverse=True)
        
        for seed_node in sorted_nodes:
            if seed_node.node_id in merged_nodes:
                continue
                
            # Start a new pre-cluster with this seed
            cluster_nodes = [seed_node]
            cluster_population = seed_node.population
            cluster_node_ids = {seed_node.node_id}
            
            # Greedily add compatible neighbors
            candidates = list(seed_node.neighbors - merged_nodes)
            
            while candidates and cluster_population < population_threshold:
                # Find best candidate (same land use, highest priority)
                best_candidate = None
                best_score = -1
                
                for candidate_id in candidates:
                    if candidate_id in merged_nodes:
                        continue
                        
                    candidate = node_dict[candidate_id]
                    
                    # Check compatibility
                    if (self.config.same_landuse_only and 
                        candidate.land_use != seed_node.land_use):
                        continue
                    
                    # Check population threshold
                    if cluster_population + candidate.population > population_threshold:
                        continue
                    
                    # Check contiguity with cluster
                    if self.config.contiguity_requirement:
                        is_contiguous = any(
                            candidate_id in node_dict[cluster_node.node_id].neighbors
                            for cluster_node in cluster_nodes
                        )
                        if not is_contiguous:
                            continue
                    
                    # Score candidate
                    score = candidate.priority_score
                    if score > best_score:
                        best_candidate = candidate
                        best_score = score
                
                if best_candidate is None:
                    break
                
                # Add best candidate to cluster
                cluster_nodes.append(best_candidate)
                cluster_population += best_candidate.population
                cluster_node_ids.add(best_candidate.node_id)
                merged_nodes.add(best_candidate.node_id)
                
                # Update candidates with new neighbors
                new_candidates = best_candidate.neighbors - merged_nodes - cluster_node_ids
                candidates.extend(new_candidates)
                candidates = list(set(candidates) - merged_nodes)
            
            # Mark seed as merged
            merged_nodes.add(seed_node.node_id)
            
            # Create merged node
            merged_node = self._merge_nodes(cluster_nodes)
            result_nodes.append(merged_node)
        
        self.logger.info(f"Pre-clustering created {len(result_nodes)} optimized nodes")
        return result_nodes
    
    def _merge_nodes(self, nodes: List[PopulationNode]) -> PopulationNode:
        """
        Merge multiple nodes into a single optimized node
        
        Args:
            nodes: List of nodes to merge
            
        Returns:
            Single merged PopulationNode
        """
        if len(nodes) == 1:
            return nodes[0]
        
        # Calculate merged properties
        total_population = sum(node.population for node in nodes)
        total_area = sum(node.area_km2 for node in nodes)
        
        # Population-weighted centroid
        if total_population > 0:
            weighted_x = sum(node.centroid[0] * node.population for node in nodes) / total_population
            weighted_y = sum(node.centroid[1] * node.population for node in nodes) / total_population
        else:
            weighted_x = sum(node.centroid[0] for node in nodes) / len(nodes)
            weighted_y = sum(node.centroid[1] for node in nodes) / len(nodes)
        
        # Merge geometries
        geometries = [node.geometry for node in nodes]
        merged_geometry = unary_union(geometries)
        
        # Determine primary land use (most common)
        landuse_counts = {}
        for node in nodes:
            landuse_counts[node.land_use] = landuse_counts.get(node.land_use, 0) + 1
        primary_landuse = max(landuse_counts.keys(), key=landuse_counts.get)
        
        # Collect all constituent cells
        all_cells = []
        for node in nodes:
            all_cells.extend(node.constituent_cells)
        
        # Merge neighbor sets
        all_neighbors = set()
        node_ids = {node.node_id for node in nodes}
        for node in nodes:
            all_neighbors.update(node.neighbors - node_ids)  # Exclude internal connections
        
        # Calculate priority score
        density = total_population / total_area if total_area > 0 else 0
        priority_score = total_population * 0.7 + density * 0.3
        
        # Create merged node with new ID
        merged_node = PopulationNode(
            node_id=min(node.node_id for node in nodes),  # Use minimum ID
            centroid=(weighted_x, weighted_y),
            geometry=merged_geometry,
            population=total_population,
            area_km2=total_area,
            land_use=primary_landuse,
            constituent_cells=all_cells,
            neighbors=all_neighbors,
            priority_score=priority_score
        )
        
        return merged_node
    
    def _create_result(self,
                      nodes: List[PopulationNode],
                      n_original: int,
                      priority_nodes: List[int],
                      processing_time: float,
                      total_population: float) -> PreClusteringResult:
        """
        Create pre-clustering result with statistics
        
        Args:
            nodes: Final optimized nodes
            n_original: Number of original cells
            priority_nodes: List of priority node IDs
            processing_time: Processing time in seconds
            total_population: Total municipal population
            
        Returns:
            PreClusteringResult with comprehensive statistics
        """
        # Calculate statistics
        n_nodes = len(nodes)
        reduction_ratio = n_original / n_nodes if n_nodes > 0 else 1.0
        
        # Land use distribution
        landuse_dist = {}
        for node in nodes:
            landuse_dist[node.land_use] = landuse_dist.get(node.land_use, 0) + 1
        
        # Population conservation
        final_population = sum(node.population for node in nodes)
        conservation_rate = final_population / total_population if total_population > 0 else 0.0
        
        population_conservation = {
            'original_population': total_population,
            'final_population': final_population,
            'conservation_rate': conservation_rate,
            'population_loss': total_population - final_population
        }
        
        return PreClusteringResult(
            population_nodes=nodes,
            n_original_cells=n_original,
            n_population_nodes=n_nodes,
            reduction_ratio=reduction_ratio,
            priority_nodes=priority_nodes,
            processing_time=processing_time,
            landuse_distribution=landuse_dist,
            population_conservation=population_conservation
        )
