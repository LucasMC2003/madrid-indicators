"""
Point of Interest Loader Module

Handles loading and preprocessing of essential services data (pharmacies, schools)
from various sources including Nomecalles IGN portal.
"""

import logging
from pathlib import Path
from typing import Optional, Dict, List, Union
from urllib.parse import urlparse

import pandas as pd
import geopandas as gpd
import requests
from shapely.geometry import Point


class POILoader:
    """
    Loads Point of Interest data for essential services.
    
    Supports multiple data sources and formats with automatic preprocessing
    for use in proximity indicator calculations.
    """
    
    def __init__(self, target_crs: str = "EPSG:25830"):
        self.target_crs = target_crs
        self.logger = logging.getLogger(__name__)
    
    def load_pharmacies(self, data_source: Union[str, Path, gpd.GeoDataFrame]) -> gpd.GeoDataFrame:
        """
        Load pharmacy locations data.
        
        Args:
            data_source: File path, URL, or GeoDataFrame with pharmacy data
            
        Returns:
            GeoDataFrame with pharmacy locations
        """
        return self._load_poi_data(data_source, 'pharmacies')
    
    def load_schools(self, data_source: Union[str, Path, gpd.GeoDataFrame]) -> gpd.GeoDataFrame:
        """
        Load school locations data.
        
        Args:
            data_source: File path, URL, or GeoDataFrame with school data
            
        Returns:
            GeoDataFrame with school locations
        """
        return self._load_poi_data(data_source, 'schools')
    
    def load_combined_services(self, 
                             pharmacies_source: Optional[Union[str, Path, gpd.GeoDataFrame]] = None,
                             schools_source: Optional[Union[str, Path, gpd.GeoDataFrame]] = None) -> Dict[str, gpd.GeoDataFrame]:
        """
        Load multiple POI datasets simultaneously.
        
        Args:
            pharmacies_source: Optional pharmacy data source
            schools_source: Optional school data source
            
        Returns:
            Dictionary with loaded POI datasets
        """
        results = {}
        
        if pharmacies_source is not None:
            try:
                results['pharmacies'] = self.load_pharmacies(pharmacies_source)
                self.logger.info(f"Loaded {len(results['pharmacies'])} pharmacies")
            except Exception as e:
                self.logger.error(f"Failed to load pharmacies: {str(e)}")
        
        if schools_source is not None:
            try:
                results['schools'] = self.load_schools(schools_source)
                self.logger.info(f"Loaded {len(results['schools'])} schools")
            except Exception as e:
                self.logger.error(f"Failed to load schools: {str(e)}")
        
        return results
    
    def _load_poi_data(self, data_source: Union[str, Path, gpd.GeoDataFrame], 
                      poi_type: str) -> gpd.GeoDataFrame:
        """Load POI data from various source types"""
        
        if isinstance(data_source, gpd.GeoDataFrame):
            gdf = data_source.copy()
        elif isinstance(data_source, (str, Path)):
            gdf = self._load_from_file_or_url(data_source)
        else:
            raise ValueError(f"Unsupported data source type: {type(data_source)}")
        
        # Preprocess the data
        gdf = self._preprocess_poi_data(gdf, poi_type)
        
        return gdf
    
    def _load_from_file_or_url(self, source: Union[str, Path]) -> gpd.GeoDataFrame:
        """Load data from file path or URL"""
        source_str = str(source)
        
        # Check if it's a URL
        if self._is_url(source_str):
            return self._load_from_url(source_str)
        else:
            return self._load_from_file(source_str)
    
    def _is_url(self, source: str) -> bool:
        """Check if source is a URL"""
        try:
            result = urlparse(source)
            return all([result.scheme, result.netloc])
        except:
            return False
    
    def _load_from_url(self, url: str) -> gpd.GeoDataFrame:
        """Load data from URL (e.g., WFS service)"""
        self.logger.info(f"Loading POI data from URL: {url}")
        
        try:
            # Try loading as GeoJSON/WFS first
            gdf = gpd.read_file(url)
            return gdf
        except Exception as e:
            self.logger.error(f"Failed to load from URL {url}: {str(e)}")
            raise
    
    def _load_from_file(self, file_path: str) -> gpd.GeoDataFrame:
        """Load data from local file"""
        file_path = Path(file_path)
        
        if not file_path.exists():
            raise FileNotFoundError(f"POI data file not found: {file_path}")
        
        self.logger.info(f"Loading POI data from file: {file_path}")
        
        # Determine file format and load accordingly
        suffix = file_path.suffix.lower()
        
        if suffix in ['.geojson', '.json']:
            gdf = gpd.read_file(file_path)
        elif suffix in ['.shp']:
            gdf = gpd.read_file(file_path)
        elif suffix in ['.csv']:
            # Try to load CSV with geometry columns
            df = pd.read_csv(file_path)
            gdf = self._csv_to_geodataframe(df)
        elif suffix in ['.gpkg']:
            gdf = gpd.read_file(file_path)
        else:
            # Try generic geopandas read
            gdf = gpd.read_file(file_path)
        
        return gdf
    
    def _csv_to_geodataframe(self, df: pd.DataFrame) -> gpd.GeoDataFrame:
        """Convert CSV with coordinate columns to GeoDataFrame"""
        
        # Common coordinate column names
        x_cols = ['x', 'lon', 'longitude', 'lng', 'coord_x', 'nucleus_x']
        y_cols = ['y', 'lat', 'latitude', 'coord_y', 'nucleus_y']
        
        x_col = None
        y_col = None
        
        # Find coordinate columns
        for col in df.columns:
            col_lower = col.lower()
            if col_lower in x_cols:
                x_col = col
            elif col_lower in y_cols:
                y_col = col
        
        if x_col is None or y_col is None:
            raise ValueError("Could not identify coordinate columns in CSV")
        
        # Create geometry from coordinates
        geometry = [Point(x, y) for x, y in zip(df[x_col], df[y_col])]
        gdf = gpd.GeoDataFrame(df, geometry=geometry)
        
        return gdf
    
    def _preprocess_poi_data(self, gdf: gpd.GeoDataFrame, poi_type: str) -> gpd.GeoDataFrame:
        """Preprocess POI data for consistency"""
        
        # Remove invalid geometries
        valid_mask = gdf.geometry.is_valid & gdf.geometry.notna()
        if not valid_mask.all():
            invalid_count = (~valid_mask).sum()
            self.logger.warning(f"Removing {invalid_count} invalid geometries from {poi_type}")
            gdf = gdf[valid_mask].copy()
        
        # Ensure Point geometries
        non_point_mask = ~gdf.geometry.apply(lambda g: isinstance(g, Point))
        if non_point_mask.any():
            non_point_count = non_point_mask.sum()
            self.logger.warning(f"Converting {non_point_count} non-Point geometries to centroids")
            gdf.loc[non_point_mask, 'geometry'] = gdf.loc[non_point_mask, 'geometry'].centroid
        
        # Set/convert CRS
        if gdf.crs is None:
            self.logger.warning(f"No CRS defined for {poi_type}, assuming {self.target_crs}")
            gdf = gdf.set_crs(self.target_crs)
        elif gdf.crs.to_string() != self.target_crs:
            self.logger.info(f"Converting {poi_type} CRS from {gdf.crs} to {self.target_crs}")
            gdf = gdf.to_crs(self.target_crs)
        
        # Add POI type column
        gdf['poi_type'] = poi_type
        
        # Ensure required columns exist
        if 'poi_id' not in gdf.columns:
            gdf['poi_id'] = range(len(gdf))
        
        # Reset index
        gdf = gdf.reset_index(drop=True)
        
        self.logger.info(f"Preprocessed {len(gdf)} {poi_type} locations")
        
        return gdf
    
    def create_sample_data(self, bounds: tuple, poi_type: str, 
                          count: int = 50, seed: int = 42) -> gpd.GeoDataFrame:
        """
        Create sample POI data for testing purposes.
        
        Args:
            bounds: (minx, miny, maxx, maxy) bounding box
            poi_type: Type of POI ('pharmacies' or 'schools')
            count: Number of points to generate
            seed: Random seed for reproducibility
            
        Returns:
            GeoDataFrame with sample POI data
        """
        import numpy as np
        
        np.random.seed(seed)
        
        minx, miny, maxx, maxy = bounds
        
        # Generate random points within bounds
        x_coords = np.random.uniform(minx, maxx, count)
        y_coords = np.random.uniform(miny, maxy, count)
        
        # Create GeoDataFrame
        geometry = [Point(x, y) for x, y in zip(x_coords, y_coords)]
        
        data = {
            'poi_id': range(count),
            'poi_type': poi_type,
            'name': [f"{poi_type.capitalize()} {i+1}" for i in range(count)]
        }
        
        gdf = gpd.GeoDataFrame(data, geometry=geometry, crs=self.target_crs)
        
        self.logger.info(f"Created {count} sample {poi_type} locations")
        
        return gdf
