"""
Cost Matrix Calculator Module

Calculates travel cost (distance/time) matrices between demand points (population nodes)
and supply points (healthcare facilities) for 2SFCA accessibility analysis.
"""

import logging
import numpy as np
import pandas as pd
import geopandas as gpd
from typing import Dict, List, Tuple, Optional, Union
from dataclasses import dataclass
from scipy.spatial.distance import cdist
from sklearn.neighbors import BallTree

from .data_loader import HealthcareFacility

logger = logging.getLogger(__name__)


@dataclass
class CostMatrixResult:
    """Results of cost matrix calculation."""
    cost_matrix: np.ndarray
    demand_ids: List[str]
    supply_ids: List[str]
    method: str
    processing_time: float


class CostMatrixCalculator:
    """
    Calculates cost matrices between demand and supply points.
    
    Supports multiple distance calculation methods:
    - Euclidean distance (basic implementation)
    - Network-based routing (future enhancement)
    """
    
    def __init__(self, method: str = "euclidean"):
        """
        Initialize cost matrix calculator.
        
        Args:
            method: Distance calculation method ("euclidean", "network")
        """
        self.method = method
        self.logger = logging.getLogger(__name__)
        
        if method not in ["euclidean", "network"]:
            raise ValueError(f"Unsupported method: {method}")
    
    def calculate_euclidean_distances(self,
                                    demand_points: List[Tuple[float, float]],
                                    supply_points: List[Tuple[float, float]]) -> np.ndarray:
        """
        Calculate Euclidean distances between demand and supply points.
        
        Args:
            demand_points: List of (x, y) coordinates for demand points
            supply_points: List of (x, y) coordinates for supply points
            
        Returns:
            Distance matrix (demand_points x supply_points)
        """
        self.logger.info(f"Calculating Euclidean distances: {len(demand_points)} demand × {len(supply_points)} supply")
        
        # Convert to numpy arrays
        demand_coords = np.array(demand_points)
        supply_coords = np.array(supply_points)
        
        # Calculate distance matrix using scipy
        distance_matrix = cdist(demand_coords, supply_coords, metric='euclidean')
        
        self.logger.info(f"✅ Calculated {distance_matrix.shape[0]}×{distance_matrix.shape[1]} distance matrix")
        return distance_matrix
    
    def calculate_cost_matrix(self,
                            demand_data: Union[pd.DataFrame, gpd.GeoDataFrame, List],
                            supply_facilities: List[HealthcareFacility],
                            demand_id_col: str = "node_id",
                            demand_coords_cols: Tuple[str, str] = ("nucleus_x", "nucleus_y")) -> CostMatrixResult:
        """
        Calculate cost matrix between demand points and supply facilities.
        
        Args:
            demand_data: Demand points data (DataFrame with coordinates or list of coordinates)
            supply_facilities: List of healthcare facilities
            demand_id_col: Column name for demand point IDs
            demand_coords_cols: Column names for demand point coordinates (x, y)
            
        Returns:
            CostMatrixResult with distance matrix and metadata
        """
        import time
        start_time = time.time()
        
        self.logger.info("Calculating cost matrix...")
        
        # Extract demand point coordinates and IDs
        if isinstance(demand_data, (pd.DataFrame, gpd.GeoDataFrame)):
            # Extract coordinates from DataFrame
            if demand_coords_cols[0] in demand_data.columns and demand_coords_cols[1] in demand_data.columns:
                demand_points = list(zip(demand_data[demand_coords_cols[0]], demand_data[demand_coords_cols[1]]))
            elif hasattr(demand_data, 'geometry'):
                # Extract from geometry column
                demand_points = [(point.x, point.y) for point in demand_data.geometry]
            else:
                raise ValueError("Could not extract coordinates from demand data")
            
            # Extract IDs
            if demand_id_col in demand_data.columns:
                demand_ids = demand_data[demand_id_col].astype(str).tolist()
            else:
                demand_ids = [f"demand_{i}" for i in range(len(demand_points))]
        
        elif isinstance(demand_data, list):
            # Assume list of coordinate tuples
            demand_points = demand_data
            demand_ids = [f"demand_{i}" for i in range(len(demand_points))]
        
        else:
            raise ValueError(f"Unsupported demand_data type: {type(demand_data)}")
        
        # Extract supply point coordinates and IDs
        supply_points = [facility.coordinates for facility in supply_facilities]
        supply_ids = [facility.facility_id for facility in supply_facilities]
        
        # Calculate distance matrix based on method
        if self.method == "euclidean":
            cost_matrix = self.calculate_euclidean_distances(demand_points, supply_points)
        else:
            raise NotImplementedError(f"Method {self.method} not yet implemented")
        
        processing_time = time.time() - start_time
        
        result = CostMatrixResult(
            cost_matrix=cost_matrix,
            demand_ids=demand_ids,
            supply_ids=supply_ids,
            method=self.method,
            processing_time=processing_time
        )
        
        self.logger.info(f"✅ Cost matrix calculated in {processing_time:.2f} seconds")
        return result
    
    def create_od_matrix_dataframe(self, cost_result: CostMatrixResult) -> pd.DataFrame:
        """
        Convert cost matrix to Origin-Destination DataFrame format.
        
        Args:
            cost_result: Result from calculate_cost_matrix
            
        Returns:
            DataFrame with columns: origin_id, destination_id, cost
        """
        self.logger.info("Converting cost matrix to OD DataFrame format...")
        
        od_records = []
        
        for i, demand_id in enumerate(cost_result.demand_ids):
            for j, supply_id in enumerate(cost_result.supply_ids):
                cost = cost_result.cost_matrix[i, j]
                
                od_records.append({
                    'origin_id': demand_id,
                    'destination_id': supply_id,
                    'cost': cost
                })
        
        od_df = pd.DataFrame(od_records)
        
        self.logger.info(f"✅ Created OD matrix DataFrame with {len(od_df)} records")
        return od_df
    
    def filter_by_threshold(self,
                          cost_result: CostMatrixResult,
                          threshold: float) -> CostMatrixResult:
        """
        Filter cost matrix by distance threshold (for efficiency).
        
        Args:
            cost_result: Original cost matrix result
            threshold: Maximum distance threshold
            
        Returns:
            Filtered cost matrix result (distances > threshold set to infinity)
        """
        self.logger.info(f"Filtering cost matrix by threshold: {threshold}")
        
        # Create copy of cost matrix
        filtered_matrix = cost_result.cost_matrix.copy()
        
        # Set distances above threshold to infinity
        filtered_matrix[filtered_matrix > threshold] = np.inf
        
        # Count filtered connections
        original_connections = np.sum(np.isfinite(cost_result.cost_matrix))
        filtered_connections = np.sum(np.isfinite(filtered_matrix))
        
        self.logger.info(f"Filtered connections: {original_connections} → {filtered_connections}")
        
        return CostMatrixResult(
            cost_matrix=filtered_matrix,
            demand_ids=cost_result.demand_ids,
            supply_ids=cost_result.supply_ids,
            method=f"{cost_result.method}_filtered_{threshold}",
            processing_time=cost_result.processing_time
        )
    
    def get_neighbors_within_threshold(self,
                                     cost_result: CostMatrixResult,
                                     threshold: float) -> Dict[str, List[Tuple[str, float]]]:
        """
        Get neighbors within threshold for each demand point.
        
        Args:
            cost_result: Cost matrix result
            threshold: Distance threshold
            
        Returns:
            Dictionary mapping demand_id to list of (supply_id, distance) tuples
        """
        self.logger.info(f"Finding neighbors within threshold: {threshold}")
        
        neighbors = {}
        
        for i, demand_id in enumerate(cost_result.demand_ids):
            demand_neighbors = []
            
            for j, supply_id in enumerate(cost_result.supply_ids):
                distance = cost_result.cost_matrix[i, j]
                
                if distance <= threshold:
                    demand_neighbors.append((supply_id, distance))
            
            # Sort by distance
            demand_neighbors.sort(key=lambda x: x[1])
            neighbors[demand_id] = demand_neighbors
        
        total_connections = sum(len(neighbors_list) for neighbors_list in neighbors.values())
        self.logger.info(f"✅ Found {total_connections} total connections within threshold")
        
        return neighbors
    
    def calculate_summary_statistics(self, cost_result: CostMatrixResult) -> Dict[str, float]:
        """
        Calculate summary statistics for the cost matrix.
        
        Args:
            cost_result: Cost matrix result
            
        Returns:
            Dictionary with summary statistics
        """
        finite_distances = cost_result.cost_matrix[np.isfinite(cost_result.cost_matrix)]
        
        if len(finite_distances) == 0:
            return {
                'min_distance': 0.0,
                'max_distance': 0.0,
                'mean_distance': 0.0,
                'median_distance': 0.0,
                'std_distance': 0.0,
                'total_connections': 0
            }
        
        return {
            'min_distance': float(np.min(finite_distances)),
            'max_distance': float(np.max(finite_distances)),
            'mean_distance': float(np.mean(finite_distances)),
            'median_distance': float(np.median(finite_distances)),
            'std_distance': float(np.std(finite_distances)),
            'total_connections': len(finite_distances)
        }
