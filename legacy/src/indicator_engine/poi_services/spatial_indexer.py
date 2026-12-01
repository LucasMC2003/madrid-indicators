"""
Spatial Indexer Module

Provides efficient spatial indexing for k-nearest neighbor queries
using R-tree data structures for POI proximity calculations.
"""

import logging
from typing import List, Tuple, Optional, Union
import numpy as np
from rtree import index
import geopandas as gpd
from shapely.geometry import Point


class SpatialIndexer:
    """
    Efficient spatial indexing for Point of Interest data using R-tree.
    
    Optimized for k-nearest neighbor queries required by proximity indicators.
    """
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self.spatial_index = None
        self.poi_data = None
        self.indexed = False
    
    def build_index(self, poi_gdf: gpd.GeoDataFrame) -> None:
        """
        Build spatial index from POI GeoDataFrame.
        
        Args:
            poi_gdf: GeoDataFrame containing POI locations as Point geometries
        """
        if poi_gdf.empty:
            raise ValueError("Cannot build index from empty GeoDataFrame")
        
        # Validate geometries are Points
        non_point_mask = ~poi_gdf.geometry.apply(lambda g: isinstance(g, Point) if g is not None else False)
        if non_point_mask.any():
            raise ValueError(f"Found {non_point_mask.sum()} non-Point geometries in POI data")
        
        self.logger.info(f"Building spatial index for {len(poi_gdf)} POI locations")
        
        # Create R-tree index
        self.spatial_index = index.Index()
        self.poi_data = poi_gdf.copy()
        
        # Insert each point into the index
        for idx, row in poi_gdf.iterrows():
            point = row.geometry
            if point is not None and point.is_valid:
                # R-tree expects (minx, miny, maxx, maxy) bounds
                bounds = (point.x, point.y, point.x, point.y)
                self.spatial_index.insert(idx, bounds)
        
        self.indexed = True
        self.logger.info("Spatial index built successfully")
    
    def find_k_nearest(self, query_point: Union[Point, Tuple[float, float]], 
                      k: int = 5) -> List[Tuple[int, float]]:
        """
        Find k nearest POI locations to a query point.
        
        Args:
            query_point: Query location as Point or (x, y) tuple
            k: Number of nearest neighbors to find
            
        Returns:
            List of (poi_index, distance) tuples sorted by distance
        """
        if not self.indexed:
            raise RuntimeError("Spatial index not built. Call build_index() first.")
        
        if isinstance(query_point, tuple):
            query_x, query_y = query_point
            query_point = Point(query_x, query_y)
        elif isinstance(query_point, Point):
            query_x, query_y = query_point.x, query_point.y
        else:
            raise ValueError("Query point must be Point geometry or (x, y) tuple")
        
        # Get candidate points using R-tree nearest neighbor
        # Request more candidates than k to ensure we have enough valid ones
        candidate_count = min(k * 3, len(self.poi_data))
        candidate_indices = list(self.spatial_index.nearest(
            (query_x, query_y, query_x, query_y), 
            candidate_count
        ))
        
        # Calculate exact distances and sort
        distances = []
        for idx in candidate_indices:
            if idx in self.poi_data.index:
                poi_point = self.poi_data.loc[idx, 'geometry']
                if poi_point is not None and poi_point.is_valid:
                    distance = query_point.distance(poi_point)
                    distances.append((idx, distance))
        
        # Sort by distance and return top k
        distances.sort(key=lambda x: x[1])
        return distances[:k]
    
    def find_within_radius(self, query_point: Union[Point, Tuple[float, float]], 
                          radius: float) -> List[Tuple[int, float]]:
        """
        Find all POI locations within a specified radius.
        
        Args:
            query_point: Query location as Point or (x, y) tuple
            radius: Search radius in map units
            
        Returns:
            List of (poi_index, distance) tuples within radius
        """
        if not self.indexed:
            raise RuntimeError("Spatial index not built. Call build_index() first.")
        
        if isinstance(query_point, tuple):
            query_x, query_y = query_point
            query_point = Point(query_x, query_y)
        elif isinstance(query_point, Point):
            query_x, query_y = query_point.x, query_point.y
        else:
            raise ValueError("Query point must be Point geometry or (x, y) tuple")
        
        # Define search bounds
        search_bounds = (
            query_x - radius, query_y - radius,
            query_x + radius, query_y + radius
        )
        
        # Get candidate indices from R-tree
        candidate_indices = list(self.spatial_index.intersection(search_bounds))
        
        # Calculate exact distances and filter by radius
        results = []
        for idx in candidate_indices:
            if idx in self.poi_data.index:
                poi_point = self.poi_data.loc[idx, 'geometry']
                if poi_point is not None and poi_point.is_valid:
                    distance = query_point.distance(poi_point)
                    if distance <= radius:
                        results.append((idx, distance))
        
        # Sort by distance
        results.sort(key=lambda x: x[1])
        return results
    
    def batch_k_nearest(self, query_points: List[Union[Point, Tuple[float, float]]], 
                       k: int = 5) -> List[List[Tuple[int, float]]]:
        """
        Find k nearest neighbors for multiple query points efficiently.
        
        Args:
            query_points: List of query locations
            k: Number of nearest neighbors per query point
            
        Returns:
            List of k-nearest results for each query point
        """
        if not self.indexed:
            raise RuntimeError("Spatial index not built. Call build_index() first.")
        
        results = []
        for query_point in query_points:
            nearest = self.find_k_nearest(query_point, k)
            results.append(nearest)
        
        return results
    
    def get_poi_info(self, poi_index: int) -> dict:
        """
        Get information about a POI by its index.
        
        Args:
            poi_index: Index of the POI in the original GeoDataFrame
            
        Returns:
            Dictionary with POI information
        """
        if not self.indexed:
            raise RuntimeError("Spatial index not built. Call build_index() first.")
        
        if poi_index not in self.poi_data.index:
            raise KeyError(f"POI index {poi_index} not found")
        
        row = self.poi_data.loc[poi_index]
        
        info = {
            'index': poi_index,
            'geometry': row.geometry,
            'coordinates': (row.geometry.x, row.geometry.y) if row.geometry else None
        }
        
        # Add all other columns
        for col in self.poi_data.columns:
            if col != 'geometry':
                info[col] = row[col]
        
        return info
    
    def calculate_mean_k_distance(self, query_point: Union[Point, Tuple[float, float]], 
                                 k: int = 5) -> float:
        """
        Calculate mean distance to k nearest POI locations.
        
        This is the core calculation for the proximity indicator.
        
        Args:
            query_point: Query location
            k: Number of nearest neighbors
            
        Returns:
            Mean distance to k nearest POIs
        """
        nearest_pois = self.find_k_nearest(query_point, k)
        
        if not nearest_pois:
            return float('inf')  # No POIs found
        
        distances = [distance for _, distance in nearest_pois]
        return np.mean(distances)
    
    def batch_mean_k_distance(self, query_points: List[Union[Point, Tuple[float, float]]], 
                             k: int = 5) -> List[float]:
        """
        Calculate mean k-distance for multiple query points efficiently.
        
        Args:
            query_points: List of query locations
            k: Number of nearest neighbors
            
        Returns:
            List of mean distances for each query point
        """
        results = []
        for query_point in query_points:
            mean_distance = self.calculate_mean_k_distance(query_point, k)
            results.append(mean_distance)
        
        return results
    
    def get_index_stats(self) -> dict:
        """
        Get statistics about the spatial index.
        
        Returns:
            Dictionary with index statistics
        """
        if not self.indexed:
            return {'indexed': False}
        
        stats = {
            'indexed': True,
            'poi_count': len(self.poi_data),
            'poi_types': self.poi_data['poi_type'].value_counts().to_dict() if 'poi_type' in self.poi_data.columns else {},
            'bounds': {
                'minx': self.poi_data.geometry.bounds['minx'].min(),
                'miny': self.poi_data.geometry.bounds['miny'].min(),
                'maxx': self.poi_data.geometry.bounds['maxx'].max(),
                'maxy': self.poi_data.geometry.bounds['maxy'].max()
            }
        }
        
        return stats
