"""
Spatial utilities for model visualization including Voronoi diagrams and shapefile handling.

This module provides utilities for generating spatial regions, handling geographic data,
and creating geometric representations of population models.
"""

import numpy as np
import pandas as pd
import geopandas as gpd
from scipy.spatial import Voronoi, voronoi_plot_2d
from shapely.geometry import Point, Polygon, MultiPolygon
from shapely.ops import unary_union
from typing import List, Tuple, Optional, Dict, Any
import matplotlib.pyplot as plt
import logging

logger = logging.getLogger(__name__)


class SpatialUtils:
    """
    Utility class for spatial operations and geographic data handling.
    
    Provides methods for loading shapefiles, coordinate transformations,
    and spatial analysis operations needed for model visualization.
    """
    
    @staticmethod
    def load_municipality_shapefile(municipality: str, 
                                  shapefile_base_path: str = "Raw-data/28_UA_17012025_SHP") -> Optional[gpd.GeoDataFrame]:
        """
        Load municipality shapefile data.
        
        Args:
            municipality: Municipality name
            shapefile_base_path: Base path to shapefile directory
            
        Returns:
            GeoDataFrame with municipality boundaries or None if not found
        """
        try:
            # Try to find municipality shapefile
            import os
            import glob
            
            # Look for municipality directory
            pattern = f"{shapefile_base_path}/*{municipality.upper()}*"
            municipality_dirs = glob.glob(pattern)
            
            if not municipality_dirs:
                logger.warning(f"No shapefile directory found for municipality: {municipality}")
                return None
            
            # Look for .shp files in the directory
            shp_pattern = os.path.join(municipality_dirs[0], "*.shp")
            shp_files = glob.glob(shp_pattern)
            
            if not shp_files:
                logger.warning(f"No .shp files found in directory: {municipality_dirs[0]}")
                return None
            
            # Load the first shapefile found
            gdf = gpd.read_file(shp_files[0])
            logger.info(f"Loaded shapefile for {municipality}: {len(gdf)} features")
            
            return gdf
            
        except Exception as e:
            logger.error(f"Error loading shapefile for {municipality}: {str(e)}")
            return None
    
    @staticmethod
    def create_bounding_box(points: List[Tuple[float, float]], 
                          buffer_percent: float = 0.05) -> Tuple[float, float, float, float]:
        """
        Create bounding box from a list of points with optional buffer.
        
        Args:
            points: List of (x, y) coordinate tuples
            buffer_percent: Buffer as percentage of range
            
        Returns:
            Tuple of (xmin, ymin, xmax, ymax)
        """
        if not points:
            return (0, 0, 1, 1)
        
        x_coords = [p[0] for p in points]
        y_coords = [p[1] for p in points]
        
        xmin, xmax = min(x_coords), max(x_coords)
        ymin, ymax = min(y_coords), max(y_coords)
        
        # Add buffer
        x_range = xmax - xmin
        y_range = ymax - ymin
        
        x_buffer = x_range * buffer_percent
        y_buffer = y_range * buffer_percent
        
        return (xmin - x_buffer, ymin - y_buffer, 
                xmax + x_buffer, ymax + y_buffer)
    
    @staticmethod
    def points_to_geopandas(points_data: pd.DataFrame, 
                           x_col: str = None, 
                           y_col: str = None,
                           crs: str = 'EPSG:25830') -> gpd.GeoDataFrame:
        """
        Convert points DataFrame to GeoDataFrame.
        
        Args:
            points_data: DataFrame with point coordinates
            x_col: Column name for x coordinates
            y_col: Column name for y coordinates
            crs: Coordinate reference system
            
        Returns:
            GeoDataFrame with Point geometries
        """
        # Auto-detect coordinate columns if not specified
        if x_col is None:
            possible_x_cols = ['centroid_x', 'x', 'nucleus_x', 'longitude', 'lon']
            for col in possible_x_cols:
                if col in points_data.columns:
                    x_col = col
                    break
            if x_col is None:
                raise ValueError(f"No x coordinate column found. Available columns: {list(points_data.columns)}")
        
        if y_col is None:
            possible_y_cols = ['centroid_y', 'y', 'nucleus_y', 'latitude', 'lat']
            for col in possible_y_cols:
                if col in points_data.columns:
                    y_col = col
                    break
            if y_col is None:
                raise ValueError(f"No y coordinate column found. Available columns: {list(points_data.columns)}")
        
        geometry = [Point(xy) for xy in zip(points_data[x_col], points_data[y_col])]
        gdf = gpd.GeoDataFrame(points_data, geometry=geometry, crs=crs)
        return gdf
    
    @staticmethod
    def calculate_centroid_areas(points_data: pd.DataFrame,
                               municipality_boundary: Optional[gpd.GeoDataFrame] = None,
                               x_col: str = 'centroid_x',
                               y_col: str = 'centroid_y') -> List[Polygon]:
        """
        Calculate approximate areas for centroid-based models.
        
        For centroid models, creates circular areas around each centroid
        based on population density or uses Voronoi if boundary is available.
        
        Args:
            points_data: DataFrame with centroid points
            municipality_boundary: Optional boundary for clipping
            x_col: Column name for x coordinates
            y_col: Column name for y coordinates
            
        Returns:
            List of Polygon geometries representing areas
        """
        areas = []
        
        for _, row in points_data.iterrows():
            center = Point(row[x_col], row[y_col])
            
            # Calculate radius based on population or area if available
            if 'area_km2' in row:
                # Use actual area to calculate equivalent circle radius
                radius = np.sqrt(row['area_km2'] * 1000000 / np.pi)  # Convert km2 to m2
            elif 'population' in row:
                # Estimate radius based on population (rough approximation)
                radius = np.sqrt(row['population'] / np.pi) * 10  # 10m per person approximation
            else:
                # Default radius
                radius = 500  # 500 meters default
            
            # Create circular area
            area = center.buffer(radius)
            areas.append(area)
        
        return areas


class VoronoiGenerator:
    """
    Generator for Voronoi diagrams from point data.
    
    Creates Voronoi regions for K-means and other point-based models,
    with support for boundary clipping and area calculations.
    """
    
    def __init__(self, boundary_gdf: Optional[gpd.GeoDataFrame] = None):
        """
        Initialize Voronoi generator.
        
        Args:
            boundary_gdf: Optional boundary for clipping Voronoi regions
        """
        self.boundary_gdf = boundary_gdf
        self.boundary_polygon = None
        
        if boundary_gdf is not None:
            # Combine all boundary geometries into single polygon
            self.boundary_polygon = unary_union(boundary_gdf.geometry.values)
    
    def generate_voronoi_regions(self, points: List[Tuple[float, float]]) -> List[Polygon]:
        """
        Generate Voronoi regions from points.
        
        Args:
            points: List of (x, y) coordinate tuples
            
        Returns:
            List of Polygon geometries representing Voronoi regions
        """
        if len(points) < 3:
            logger.warning("Need at least 3 points for Voronoi diagram")
            return []
        
        try:
            # Create Voronoi diagram
            vor = Voronoi(points)
            
            regions = []
            for region_idx in vor.regions:
                if len(region_idx) > 0 and -1 not in region_idx:
                    # Get vertices for this region
                    region_vertices = [vor.vertices[i] for i in region_idx]
                    
                    if len(region_vertices) >= 3:
                        # Create polygon from vertices
                        polygon = Polygon(region_vertices)
                        
                        # Clip to boundary if available
                        if self.boundary_polygon is not None:
                            try:
                                clipped_polygon = polygon.intersection(self.boundary_polygon)
                                if not clipped_polygon.is_empty:
                                    if isinstance(clipped_polygon, (Polygon, MultiPolygon)):
                                        regions.append(clipped_polygon)
                            except Exception as e:
                                logger.warning(f"Error clipping Voronoi region: {str(e)}")
                                regions.append(polygon)
                        else:
                            regions.append(polygon)
            
            logger.info(f"Generated {len(regions)} Voronoi regions from {len(points)} points")
            return regions
            
        except Exception as e:
            logger.error(f"Error generating Voronoi regions: {str(e)}")
            return []
    
    def generate_voronoi_from_dataframe(self, points_data: pd.DataFrame,
                                      x_col: str = 'centroid_x',
                                      y_col: str = 'centroid_y') -> gpd.GeoDataFrame:
        """
        Generate Voronoi regions from DataFrame and return as GeoDataFrame.
        
        Args:
            points_data: DataFrame with point coordinates
            x_col: Column name for x coordinates
            y_col: Column name for y coordinates
            
        Returns:
            GeoDataFrame with Voronoi regions and original data
        """
        # Extract points
        points = [(row[x_col], row[y_col]) for _, row in points_data.iterrows()]
        
        # Generate Voronoi regions
        voronoi_regions = self.generate_voronoi_regions(points)
        
        # Create GeoDataFrame
        if len(voronoi_regions) == len(points_data):
            # Direct mapping
            gdf = gpd.GeoDataFrame(points_data.copy(), geometry=voronoi_regions)
        else:
            # Need to match regions to points
            logger.warning(f"Voronoi regions ({len(voronoi_regions)}) don't match points ({len(points_data)})")
            # Use first N regions that match
            n_regions = min(len(voronoi_regions), len(points_data))
            gdf = gpd.GeoDataFrame(
                points_data.iloc[:n_regions].copy(), 
                geometry=voronoi_regions[:n_regions]
            )
        
        return gdf
    
    def plot_voronoi_diagram(self, points: List[Tuple[float, float]], 
                           ax: Optional[plt.Axes] = None,
                           show_points: bool = True,
                           show_vertices: bool = False) -> plt.Axes:
        """
        Plot Voronoi diagram for visualization.
        
        Args:
            points: List of (x, y) coordinate tuples
            ax: Optional matplotlib axes
            show_points: Whether to show original points
            show_vertices: Whether to show Voronoi vertices
            
        Returns:
            Matplotlib axes with Voronoi plot
        """
        if ax is None:
            fig, ax = plt.subplots(figsize=(10, 8))
        
        if len(points) >= 3:
            vor = Voronoi(points)
            voronoi_plot_2d(vor, ax=ax, show_vertices=show_vertices, 
                           line_colors='blue', line_width=1, point_size=4)
        
        if show_points:
            x_coords = [p[0] for p in points]
            y_coords = [p[1] for p in points]
            ax.scatter(x_coords, y_coords, c='red', s=50, zorder=5)
        
        ax.set_aspect('equal')
        ax.grid(True, alpha=0.3)
        
        return ax
