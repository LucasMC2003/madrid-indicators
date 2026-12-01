#!/usr/bin/env python3
"""
Dasymetric Model - Step 1: Data Preparation and Alignment

Handles CRS alignment, rasterization, and spatial preprocessing for dasymetric mapping.
"""

import numpy as np
import pandas as pd
import geopandas as gpd
import rasterio
from rasterio.features import rasterize
from rasterio.transform import from_bounds
import logging
from typing import Dict, Tuple, Optional, List, Union
from dataclasses import dataclass
from shapely.geometry import box
import time

logger = logging.getLogger(__name__)


@dataclass
class PreparationResult:
    """Results from data preparation step."""
    zone_raster: np.ndarray
    ancillary_raster: np.ndarray
    grid_bounds: Tuple[float, float, float, float]
    grid_transform: rasterio.Affine
    grid_shape: Tuple[int, int]
    processed_population_zones: gpd.GeoDataFrame
    processed_ancillary_data: gpd.GeoDataFrame


class DataPreparationError(Exception):
    """Custom exception for data preparation errors."""
    pass


class DasymetricDataPreparator:
    """
    Handles data preparation and alignment for dasymetric mapping.
    
    This class implements Step 1 of the dasymetric algorithm:
    - CRS alignment between source population data and ancillary data
    - Grid definition and rasterization
    - Handling of small polygons (sliver polygon problem)
    """
    
    def __init__(self, target_crs: str = "EPSG:25830", cell_size: float = 100.0):
        """
        Initialize data preparator.
        
        Args:
            target_crs: Target coordinate reference system
            cell_size: Target grid cell size in CRS units (meters for UTM)
        """
        self.target_crs = target_crs
        self.cell_size = cell_size
        self.grid_bounds = None
        self.grid_transform = None
        self.grid_shape = None
        
    def prepare_source_population_data(self, 
                                     population_gdf: gpd.GeoDataFrame,
                                     population_column: str,
                                     id_column: str) -> gpd.GeoDataFrame:
        """
        Prepare source population polygons.
        
        Args:
            population_gdf: GeoDataFrame with population polygons
            population_column: Name of population count column
            id_column: Name of unique identifier column
            
        Returns:
            Prepared GeoDataFrame with aligned CRS and validated data
        """
        logger.info("Preparing source population data...")
        
        # Validate required columns
        if population_column not in population_gdf.columns:
            raise DataPreparationError(f"Population column '{population_column}' not found")
        if id_column not in population_gdf.columns:
            raise DataPreparationError(f"ID column '{id_column}' not found")
        
        # Create working copy
        gdf = population_gdf.copy()
        
        # Ensure CRS alignment
        if gdf.crs != self.target_crs:
            logger.info(f"Reprojecting from {gdf.crs} to {self.target_crs}")
            gdf = gdf.to_crs(self.target_crs)
        
        # Validate geometries
        invalid_geoms = ~gdf.geometry.is_valid
        if invalid_geoms.any():
            logger.warning(f"Found {invalid_geoms.sum()} invalid geometries, attempting to fix...")
            gdf.loc[invalid_geoms, 'geometry'] = gdf.loc[invalid_geoms, 'geometry'].buffer(0)
        
        # Remove empty geometries
        empty_geoms = gdf.geometry.is_empty
        if empty_geoms.any():
            logger.warning(f"Removing {empty_geoms.sum()} empty geometries")
            gdf = gdf[~empty_geoms].copy()
        
        # Validate population values
        invalid_pop = (gdf[population_column] < 0) | gdf[population_column].isna()
        if invalid_pop.any():
            logger.warning(f"Found {invalid_pop.sum()} invalid population values, setting to 0")
            gdf.loc[invalid_pop, population_column] = 0
        
        # Calculate polygon areas for sliver detection
        gdf['polygon_area_m2'] = gdf.geometry.area
        
        logger.info(f"Prepared {len(gdf)} population polygons")
        return gdf
    
    def define_target_grid(self, 
                          population_gdf: gpd.GeoDataFrame,
                          buffer_distance: float = 1000.0) -> Tuple[Tuple[float, float, float, float], 
                                                                   rasterio.Affine, 
                                                                   Tuple[int, int]]:
        """
        Define the target grid for dasymetric mapping.
        
        Args:
            population_gdf: Source population polygons
            buffer_distance: Buffer around data extent in CRS units
            
        Returns:
            Tuple of (bounds, transform, shape)
        """
        logger.info("Defining target grid...")
        
        # Calculate bounds with buffer
        total_bounds = population_gdf.total_bounds
        minx, miny, maxx, maxy = total_bounds
        
        # Add buffer
        minx -= buffer_distance
        miny -= buffer_distance
        maxx += buffer_distance
        maxy += buffer_distance
        
        # Align to grid
        minx = np.floor(minx / self.cell_size) * self.cell_size
        miny = np.floor(miny / self.cell_size) * self.cell_size
        maxx = np.ceil(maxx / self.cell_size) * self.cell_size
        maxy = np.ceil(maxy / self.cell_size) * self.cell_size
        
        # Calculate grid dimensions
        width = int((maxx - minx) / self.cell_size)
        height = int((maxy - miny) / self.cell_size)
        
        # Create transform
        transform = from_bounds(minx, miny, maxx, maxy, width, height)
        
        self.grid_bounds = (minx, miny, maxx, maxy)
        self.grid_transform = transform
        self.grid_shape = (height, width)
        
        logger.info(f"Grid defined: {width}x{height} cells, cell size: {self.cell_size}m")
        logger.info(f"Grid bounds: {self.grid_bounds}")
        
        return self.grid_bounds, self.grid_transform, self.grid_shape
    
    def handle_sliver_polygons(self, 
                             population_gdf: gpd.GeoDataFrame,
                             population_column: str,
                             id_column: str,
                             min_area_threshold: Optional[float] = None) -> gpd.GeoDataFrame:
        """
        Handle sliver polygons by merging with neighbors.
        
        Args:
            population_gdf: Source population polygons
            population_column: Name of population column
            id_column: Name of ID column
            min_area_threshold: Minimum area threshold (defaults to cell_size²)
            
        Returns:
            GeoDataFrame with sliver polygons merged
        """
        if min_area_threshold is None:
            min_area_threshold = self.cell_size ** 2
        
        logger.info(f"Handling sliver polygons (threshold: {min_area_threshold} m²)...")
        
        gdf = population_gdf.copy()
        
        # Identify sliver polygons
        sliver_mask = gdf['polygon_area_m2'] < min_area_threshold
        sliver_count = sliver_mask.sum()
        
        if sliver_count == 0:
            logger.info("No sliver polygons found")
            return gdf
        
        logger.info(f"Found {sliver_count} sliver polygons to merge")
        
        # Create spatial index for efficient neighbor finding
        sindex = gdf.sindex
        
        # Process each sliver polygon
        merged_ids = set()
        
        for idx in gdf[sliver_mask].index:
            if idx in merged_ids:
                continue
                
            sliver_geom = gdf.loc[idx, 'geometry']
            sliver_pop = gdf.loc[idx, population_column]
            
            # Find potential neighbors using spatial index
            possible_matches_idx = list(sindex.intersection(sliver_geom.bounds))
            possible_matches = gdf.iloc[possible_matches_idx]
            
            # Filter to actual neighbors (touching polygons)
            neighbors = possible_matches[
                (possible_matches.index != idx) & 
                (possible_matches.geometry.touches(sliver_geom) | 
                 possible_matches.geometry.intersects(sliver_geom))
            ]
            
            if len(neighbors) == 0:
                logger.warning(f"No neighbors found for sliver polygon {idx}")
                continue
            
            # Find neighbor with longest shared boundary
            max_shared_length = 0
            best_neighbor_idx = None
            
            for neighbor_idx in neighbors.index:
                if neighbor_idx in merged_ids:
                    continue
                    
                neighbor_geom = neighbors.loc[neighbor_idx, 'geometry']
                try:
                    shared_boundary = sliver_geom.boundary.intersection(neighbor_geom.boundary)
                    if hasattr(shared_boundary, 'length'):
                        shared_length = shared_boundary.length
                    else:
                        shared_length = 0
                    
                    if shared_length > max_shared_length:
                        max_shared_length = shared_length
                        best_neighbor_idx = neighbor_idx
                        
                except Exception as e:
                    logger.warning(f"Error calculating shared boundary: {e}")
                    continue
            
            if best_neighbor_idx is not None:
                # Merge sliver into best neighbor
                gdf.loc[best_neighbor_idx, population_column] += sliver_pop
                
                # Union geometries
                try:
                    union_geom = gdf.loc[best_neighbor_idx, 'geometry'].union(sliver_geom)
                    gdf.loc[best_neighbor_idx, 'geometry'] = union_geom
                    gdf.loc[best_neighbor_idx, 'polygon_area_m2'] = union_geom.area
                except Exception as e:
                    logger.warning(f"Error merging geometries: {e}")
                
                merged_ids.add(idx)
        
        # Remove merged sliver polygons
        if merged_ids:
            gdf = gdf.drop(index=list(merged_ids))
            logger.info(f"Merged {len(merged_ids)} sliver polygons")
        
        return gdf.reset_index(drop=True)
    
    def rasterize_population_zones(self, 
                                 population_gdf: gpd.GeoDataFrame,
                                 id_column: str) -> np.ndarray:
        """
        Rasterize population polygons to create zone ID raster.
        
        Args:
            population_gdf: Prepared population polygons
            id_column: Name of ID column
            
        Returns:
            Zone ID raster array
        """
        if self.grid_transform is None or self.grid_shape is None:
            raise DataPreparationError("Grid not defined. Call define_target_grid() first.")
        
        logger.info("Rasterizing population zones...")
        
        # Create shapes for rasterization - convert zone IDs to integers
        zone_id_mapping = {}
        numeric_zone_ids = []
        
        for i, zone_id in enumerate(population_gdf[id_column].unique()):
            zone_id_mapping[zone_id] = i + 1  # Start from 1, 0 is background
            
        for zone_id in population_gdf[id_column]:
            numeric_zone_ids.append(zone_id_mapping[zone_id])
            
        shapes = [(geom, numeric_id) for geom, numeric_id in 
                 zip(population_gdf.geometry, numeric_zone_ids)]
        
        # Rasterize
        zone_raster = rasterize(
            shapes=shapes,
            out_shape=self.grid_shape,
            transform=self.grid_transform,
            fill=0,  # Background value for cells outside any polygon
            dtype=np.int32
        )
        
        unique_zones = np.unique(zone_raster[zone_raster > 0])
        logger.info(f"Rasterized {len(unique_zones)} population zones")
        
        return zone_raster
    
    def create_ancillary_grid_from_cat(self, 
                                     cat_data: pd.DataFrame,
                                     default_land_use: str = 'M') -> np.ndarray:
        """
        Create ancillary land use grid from CAT data.
        
        Args:
            cat_data: Parsed CAT data with land use information
            default_land_use: Default land use for empty cells
            
        Returns:
            Land use raster array (string dtype)
        """
        if self.grid_transform is None or self.grid_shape is None:
            raise DataPreparationError("Grid not defined. Call define_target_grid() first.")
        
        logger.info("Creating ancillary grid from CAT data...")
        
        # Initialize grid with default land use
        land_use_grid = np.full(self.grid_shape, default_land_use, dtype='U2')
        
        # Filter CAT data with valid coordinates
        valid_coords = cat_data[
            (cat_data['coord_x_utm'].notna()) & 
            (cat_data['coord_y_utm'].notna())
        ].copy()
        
        if len(valid_coords) == 0:
            logger.warning("No valid coordinates in CAT data, using default land use")
            return land_use_grid
        
        # Convert coordinates to grid indices
        minx, miny, maxx, maxy = self.grid_bounds
        
        # Calculate grid indices
        col_indices = ((valid_coords['coord_x_utm'] - minx) / self.cell_size).astype(int)
        row_indices = ((maxy - valid_coords['coord_y_utm']) / self.cell_size).astype(int)
        
        # Filter indices within grid bounds
        valid_mask = (
            (col_indices >= 0) & (col_indices < self.grid_shape[1]) &
            (row_indices >= 0) & (row_indices < self.grid_shape[0])
        )
        
        valid_coords = valid_coords[valid_mask]
        col_indices = col_indices[valid_mask]
        row_indices = row_indices[valid_mask]
        
        # Assign land use values to grid
        for i, (row, col) in enumerate(zip(row_indices, col_indices)):
            land_use = valid_coords.iloc[i]['primary_land_use']
            if land_use and land_use != '00':  # Skip unknown/empty land use
                land_use_grid[row, col] = land_use
        
        unique_uses = np.unique(land_use_grid)
        logger.info(f"Created land use grid with {len(unique_uses)} land use types: {list(unique_uses)}")
        
        return land_use_grid
    
    def validate_alignment(self, 
                          zone_raster: np.ndarray, 
                          ancillary_raster: np.ndarray) -> bool:
        """
        Validate that zone and ancillary rasters are properly aligned.
        
        Args:
            zone_raster: Population zone raster
            ancillary_raster: Ancillary data raster
            
        Returns:
            True if properly aligned
        """
        if zone_raster.shape != ancillary_raster.shape:
            logger.error(f"Shape mismatch: zones {zone_raster.shape} vs ancillary {ancillary_raster.shape}")
            return False
        
        if zone_raster.shape != self.grid_shape:
            logger.error(f"Grid shape mismatch: expected {self.grid_shape}, got {zone_raster.shape}")
            return False
        
        logger.info("Data alignment validation passed")
        return True
    
    def prepare_data(self,
                    population_zones: gpd.GeoDataFrame,
                    ancillary_data: gpd.GeoDataFrame,
                    grid_resolution: float,
                    study_area_bounds: Optional[Tuple[float, float, float, float]] = None,
                    zone_id_column: str = 'zone_id',
                    land_use_column: str = 'land_use') -> 'PreparationResult':
        """
        Complete data preparation pipeline.
        
        Args:
            population_zones: Source population zones
            ancillary_data: Ancillary data with land use
            grid_resolution: Grid resolution in map units
            study_area_bounds: Optional bounds to limit processing
            zone_id_column: Name of zone ID column
            land_use_column: Name of land use column
            
        Returns:
            PreparationResult with prepared data
        """
        logger.info("Starting data preparation pipeline...")
        
        # Update cell size
        self.cell_size = grid_resolution
        
        # Prepare population data
        pop_data = self.prepare_source_population_data(
            population_zones, 'population', zone_id_column
        )
        
        # Define grid
        if study_area_bounds:
            # Use provided bounds
            minx, miny, maxx, maxy = study_area_bounds
            width = int((maxx - minx) / grid_resolution)
            height = int((maxy - miny) / grid_resolution)
            
            from rasterio.transform import from_bounds
            self.grid_bounds = study_area_bounds
            self.grid_transform = from_bounds(*study_area_bounds, width, height)
            self.grid_shape = (height, width)
        else:
            # Define grid from population data
            self.define_target_grid(pop_data)
        
        # Handle sliver polygons
        pop_data_clean = self.handle_sliver_polygons(
            pop_data, 'population', zone_id_column
        )
        
        # Rasterize population zones
        zone_raster = self.rasterize_population_zones(pop_data_clean, zone_id_column)
        
        # Create ancillary raster from land use data
        # For now, create a simple grid based on ancillary data points
        ancillary_raster = self._create_ancillary_raster_from_points(
            ancillary_data, land_use_column
        )
        
        # Validate alignment
        self.validate_alignment(zone_raster, ancillary_raster)
        
        return PreparationResult(
            zone_raster=zone_raster,
            ancillary_raster=ancillary_raster,
            grid_bounds=self.grid_bounds,
            grid_transform=self.grid_transform,
            grid_shape=self.grid_shape,
            processed_population_zones=pop_data_clean,
            processed_ancillary_data=ancillary_data
        )
    
    def _create_ancillary_raster_from_points(self, 
                                           ancillary_data: gpd.GeoDataFrame,
                                           land_use_column: str) -> np.ndarray:
        """Create ancillary raster from point or polygon data."""
        if self.grid_shape is None:
            raise ValueError("Grid not defined. Call define_target_grid first.")
        
        # Initialize with default land use
        ancillary_raster = np.full(self.grid_shape, 'M', dtype='U1')
        
        # Check if we have polygon or point geometries
        sample_geom = ancillary_data.geometry.iloc[0]
        
        if hasattr(sample_geom, 'x') and hasattr(sample_geom, 'y'):
            # Point geometry - use existing logic
            for idx, row in ancillary_data.iterrows():
                geom = row.geometry
                x, y = geom.x, geom.y
                
                # Convert to grid coordinates
                col = int((x - self.grid_bounds[0]) / self.cell_size)
                row_idx = int((self.grid_bounds[3] - y) / self.cell_size)
                
                # Check bounds
                if 0 <= row_idx < self.grid_shape[0] and 0 <= col < self.grid_shape[1]:
                    land_use = str(row[land_use_column])[:1] if land_use_column in row else 'M'
                    ancillary_raster[row_idx, col] = land_use
        else:
            # Polygon geometry - rasterize polygons
            from rasterio.features import rasterize
            
            # Create shapes for rasterization
            shapes = []
            for idx, row in ancillary_data.iterrows():
                land_use = str(row[land_use_column])[:1] if land_use_column in row else 'M'
                # Convert land use to numeric for rasterization, then back to string
                land_use_numeric = ord(land_use) if land_use else ord('M')
                shapes.append((row.geometry, land_use_numeric))
            
            if shapes:
                # Rasterize polygons
                rasterized = rasterize(
                    shapes,
                    out_shape=self.grid_shape,
                    transform=self.grid_transform,
                    fill=ord('M'),  # Default background
                    dtype='uint8'
                )
                
                # Convert back to string array
                ancillary_raster = np.array([[chr(cell) for cell in row] for row in rasterized], dtype='U1')
        
        logger.info(f"Created ancillary raster with land use types: {np.unique(ancillary_raster)}")
        return ancillary_raster

    def get_grid_info(self) -> Dict:
        """Get information about the defined grid."""
        return {
            'bounds': self.grid_bounds,
            'transform': self.grid_transform,
            'shape': self.grid_shape,
            'cell_size': self.cell_size,
            'crs': self.target_crs
        }
