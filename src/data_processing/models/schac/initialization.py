#!/usr/bin/env python3
"""
SCHAC Initialization Module

Converts dasymetric output cells into micro-clusters for hierarchical clustering.
Each populated grid cell becomes an individual micro-cluster with spatial and
demographic properties.
"""

import numpy as np
import pandas as pd
import geopandas as gpd
from typing import List, Dict, Tuple, Optional, Set
from dataclasses import dataclass
from shapely.geometry import Point, Polygon
import logging

logger = logging.getLogger(__name__)

@dataclass
class MicroCluster:
    """
    Represents a single micro-cluster (initially a dasymetric grid cell)
    
    Attributes:
        cluster_id: Unique identifier for the cluster
        population: Population count in the cluster
        centroid: (x, y) coordinates of the cluster center
        geometry: Shapely geometry of the cluster boundary
        land_use: Land use category (e.g., "Residential", "Commercial")
        area: Area in square meters
        original_cell_ids: Set of original dasymetric cell IDs in this cluster
        neighbors: Set of neighboring cluster IDs
    """
    cluster_id: int
    population: float
    centroid: Tuple[float, float]
    geometry: Polygon
    land_use: str
    area: float
    original_cell_ids: Set[int]
    neighbors: Set[int]
    
    def __post_init__(self):
        """Initialize neighbors as empty set if not provided"""
        if self.neighbors is None:
            self.neighbors = set()

@dataclass
class InitializationResult:
    """
    Results from the initialization process
    
    Attributes:
        micro_clusters: List of all micro-clusters
        cluster_lookup: Dictionary mapping cluster_id to MicroCluster
        spatial_index: Spatial index for efficient neighbor queries
        total_population: Total population across all clusters
        total_area: Total area covered by all clusters
        n_clusters: Number of micro-clusters created
        processing_time: Time taken for initialization
    """
    micro_clusters: List[MicroCluster]
    cluster_lookup: Dict[int, MicroCluster]
    spatial_index: Dict[int, Set[int]]  # cluster_id -> set of neighbor ids
    total_population: float
    total_area: float
    n_clusters: int
    processing_time: float

class ClusterInitializer:
    """
    Initializes micro-clusters from dasymetric output data
    """
    
    def __init__(self, 
                 min_population_threshold: float = 0.1,
                 default_land_use: str = "Residential"):
        """
        Initialize the cluster initializer
        
        Args:
            min_population_threshold: Minimum population to consider a cell
            default_land_use: Default land use category if not specified
        """
        self.min_population_threshold = min_population_threshold
        self.default_land_use = default_land_use
        
    def initialize_from_dasymetric(self, 
                                 dasymetric_data: pd.DataFrame,
                                 population_column: str = 'population',
                                 x_column: str = 'nucleus_x',
                                 y_column: str = 'nucleus_y',
                                 land_use_column: Optional[str] = None,
                                 cell_size: float = 100.0) -> InitializationResult:
        """
        Initialize micro-clusters from dasymetric output data
        
        Args:
            dasymetric_data: DataFrame with dasymetric results
            population_column: Name of population column
            x_column: Name of x coordinate column
            y_column: Name of y coordinate column
            land_use_column: Name of land use column (optional)
            cell_size: Size of grid cells in meters
            
        Returns:
            InitializationResult with micro-clusters and metadata
        """
        import time
        start_time = time.time()
        
        logger.info(f"Initializing micro-clusters from {len(dasymetric_data)} dasymetric cells")
        
        # Filter cells by population threshold
        populated_cells = dasymetric_data[
            dasymetric_data[population_column] >= self.min_population_threshold
        ].copy()
        
        logger.info(f"Filtered to {len(populated_cells)} cells above population threshold ({self.min_population_threshold})")
        
        # Create micro-clusters
        micro_clusters = []
        cluster_lookup = {}
        
        for idx, row in populated_cells.iterrows():
            cluster_id = len(micro_clusters)
            
            # Extract basic properties
            population = row[population_column]
            x, y = row[x_column], row[y_column]
            
            # Determine land use
            if land_use_column and land_use_column in row:
                land_use = row[land_use_column]
            else:
                land_use = self.default_land_use
            
            # Create square geometry around the nucleus point
            half_size = cell_size / 2
            geometry = Polygon([
                (x - half_size, y - half_size),
                (x + half_size, y - half_size),
                (x + half_size, y + half_size),
                (x - half_size, y + half_size)
            ])
            
            # Calculate area
            area = geometry.area
            
            # Create micro-cluster
            micro_cluster = MicroCluster(
                cluster_id=cluster_id,
                population=population,
                centroid=(x, y),
                geometry=geometry,
                land_use=land_use,
                area=area,
                original_cell_ids={idx},
                neighbors=set()
            )
            
            micro_clusters.append(micro_cluster)
            cluster_lookup[cluster_id] = micro_cluster
        
        # Build spatial index for neighbor detection
        logger.info("Building spatial index for neighbor detection")
        spatial_index = self._build_spatial_index(micro_clusters, cell_size)
        
        # Update neighbor information in clusters
        for cluster_id, neighbors in spatial_index.items():
            cluster_lookup[cluster_id].neighbors = neighbors
        
        # Calculate summary statistics
        total_population = sum(cluster.population for cluster in micro_clusters)
        total_area = sum(cluster.area for cluster in micro_clusters)
        n_clusters = len(micro_clusters)
        
        processing_time = time.time() - start_time
        
        logger.info(f"Initialization completed in {processing_time:.2f} seconds")
        logger.info(f"Created {n_clusters} micro-clusters with {total_population:.0f} total population")
        logger.info(f"Total area covered: {total_area/1_000_000:.2f} km²")
        
        return InitializationResult(
            micro_clusters=micro_clusters,
            cluster_lookup=cluster_lookup,
            spatial_index=spatial_index,
            total_population=total_population,
            total_area=total_area,
            n_clusters=n_clusters,
            processing_time=processing_time
        )
    
    def _build_spatial_index(self, 
                           micro_clusters: List[MicroCluster], 
                           cell_size: float) -> Dict[int, Set[int]]:
        """
        Build spatial index for efficient neighbor detection using Queen's case
        
        Args:
            micro_clusters: List of micro-clusters
            cell_size: Size of grid cells
            
        Returns:
            Dictionary mapping cluster_id to set of neighbor cluster_ids
        """
        spatial_index = {}
        
        # Create spatial lookup by grid coordinates
        coord_to_cluster = {}
        for cluster in micro_clusters:
            x, y = cluster.centroid
            # Round to grid coordinates
            grid_x = round(x / cell_size) * cell_size
            grid_y = round(y / cell_size) * cell_size
            coord_to_cluster[(grid_x, grid_y)] = cluster.cluster_id
        
        # For each cluster, find neighbors using Queen's case (8-connectivity)
        for cluster in micro_clusters:
            neighbors = set()
            x, y = cluster.centroid
            grid_x = round(x / cell_size) * cell_size
            grid_y = round(y / cell_size) * cell_size
            
            # Check all 8 neighboring positions
            for dx in [-cell_size, 0, cell_size]:
                for dy in [-cell_size, 0, cell_size]:
                    if dx == 0 and dy == 0:
                        continue  # Skip self
                    
                    neighbor_coord = (grid_x + dx, grid_y + dy)
                    if neighbor_coord in coord_to_cluster:
                        neighbor_id = coord_to_cluster[neighbor_coord]
                        neighbors.add(neighbor_id)
            
            spatial_index[cluster.cluster_id] = neighbors
        
        # Log neighbor statistics
        neighbor_counts = [len(neighbors) for neighbors in spatial_index.values()]
        if neighbor_counts:
            avg_neighbors = np.mean(neighbor_counts)
            max_neighbors = max(neighbor_counts)
            logger.info(f"Neighbor statistics - Average: {avg_neighbors:.1f}, Max: {max_neighbors}")
        
        return spatial_index
    
    def validate_initialization(self, result: InitializationResult) -> Dict[str, bool]:
        """
        Validate the initialization result
        
        Args:
            result: InitializationResult to validate
            
        Returns:
            Dictionary of validation checks and their results
        """
        validations = {}
        
        # Check if we have clusters
        validations['has_clusters'] = result.n_clusters > 0
        
        # Check if all clusters have positive population
        validations['positive_populations'] = all(
            cluster.population > 0 for cluster in result.micro_clusters
        )
        
        # Check if all clusters have valid geometries
        validations['valid_geometries'] = all(
            cluster.geometry.is_valid for cluster in result.micro_clusters
        )
        
        # Check if spatial index is consistent
        validations['consistent_spatial_index'] = self._validate_spatial_index(result)
        
        # Check if cluster IDs are unique and sequential
        cluster_ids = [cluster.cluster_id for cluster in result.micro_clusters]
        expected_ids = list(range(result.n_clusters))
        validations['sequential_ids'] = cluster_ids == expected_ids
        
        # Overall validation
        validations['overall_valid'] = all(validations.values())
        
        return validations
    
    def _validate_spatial_index(self, result: InitializationResult) -> bool:
        """
        Validate that spatial index is symmetric and consistent
        
        Args:
            result: InitializationResult to validate
            
        Returns:
            True if spatial index is valid
        """
        try:
            for cluster_id, neighbors in result.spatial_index.items():
                # Check if cluster exists
                if cluster_id not in result.cluster_lookup:
                    return False
                
                # Check if all neighbors exist and have reciprocal relationships
                for neighbor_id in neighbors:
                    if neighbor_id not in result.cluster_lookup:
                        return False
                    
                    # Check reciprocal relationship
                    if cluster_id not in result.spatial_index.get(neighbor_id, set()):
                        return False
            
            return True
        except Exception:
            return False
