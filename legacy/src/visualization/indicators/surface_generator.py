"""
Surface generator for creating continuous spatial surfaces from indicator data.

This module handles the conversion of interpolated grids into spatial surfaces
with proper coordinate reference systems and boundary clipping.
"""

import numpy as np
import pandas as pd
import geopandas as gpd
from shapely.geometry import Point, Polygon
from rasterio.transform import from_bounds
import rasterio
from typing import Tuple, Optional, Dict, Any
import logging

logger = logging.getLogger(__name__)


class SurfaceGenerator:
    """
    Generator for creating spatial surfaces from interpolated indicator data.
    
    Converts interpolation grids into georeferenced surfaces with proper
    coordinate systems and municipality boundary clipping.
    """
    
    def __init__(self, crs: str = 'EPSG:25830'):
        """
        Initialize surface generator.
        
        Args:
            crs: Coordinate reference system for surfaces
        """
        self.crs = crs
        logger.info(f"Initialized surface generator with CRS: {crs}")
    
    def create_surface_from_grid(self, X_grid: np.ndarray, Y_grid: np.ndarray,
                               Z_surface: np.ndarray,
                               municipality_boundary: Optional[gpd.GeoDataFrame] = None
                               ) -> Dict[str, Any]:
        """
        Create georeferenced surface from interpolation grid.
        
        Args:
            X_grid: X coordinate grid
            Y_grid: Y coordinate grid  
            Z_surface: Interpolated values grid
            municipality_boundary: Optional boundary for clipping
            
        Returns:
            Dictionary with surface data and metadata
        """
        try:
            # Get grid bounds
            xmin, xmax = X_grid.min(), X_grid.max()
            ymin, ymax = Y_grid.min(), Y_grid.max()
            
            # Create transform for georeferencing
            transform = from_bounds(xmin, ymin, xmax, ymax, 
                                 Z_surface.shape[1], Z_surface.shape[0])
            
            # Apply boundary clipping if provided
            if municipality_boundary is not None:
                Z_surface = self._clip_surface_to_boundary(
                    X_grid, Y_grid, Z_surface, municipality_boundary
                )
            
            # Calculate statistics
            valid_mask = ~np.isnan(Z_surface)
            stats = {
                'min_value': float(np.nanmin(Z_surface)),
                'max_value': float(np.nanmax(Z_surface)),
                'mean_value': float(np.nanmean(Z_surface)),
                'std_value': float(np.nanstd(Z_surface)),
                'valid_cells': int(valid_mask.sum()),
                'total_cells': int(Z_surface.size),
                'coverage_percent': float(valid_mask.sum() / Z_surface.size * 100)
            }
            
            surface_data = {
                'X_grid': X_grid,
                'Y_grid': Y_grid,
                'Z_surface': Z_surface,
                'bounds': (xmin, ymin, xmax, ymax),
                'transform': transform,
                'crs': self.crs,
                'statistics': stats,
                'shape': Z_surface.shape
            }
            
            logger.info(f"Created surface: {Z_surface.shape[0]}x{Z_surface.shape[1]} cells")
            logger.info(f"Value range: {stats['min_value']:.6f} - {stats['max_value']:.6f}")
            logger.info(f"Coverage: {stats['coverage_percent']:.1f}%")
            
            return surface_data
            
        except Exception as e:
            logger.error(f"Error creating surface from grid: {str(e)}")
            raise
    
    def _clip_surface_to_boundary(self, X_grid: np.ndarray, Y_grid: np.ndarray,
                                Z_surface: np.ndarray,
                                municipality_boundary: gpd.GeoDataFrame) -> np.ndarray:
        """
        Clip surface values to municipality boundary.
        
        Args:
            X_grid: X coordinate grid
            Y_grid: Y coordinate grid
            Z_surface: Surface values to clip
            municipality_boundary: Boundary geometry
            
        Returns:
            Clipped surface array
        """
        try:
            # Get boundary geometry
            if len(municipality_boundary) > 0:
                boundary_geom = municipality_boundary.unary_union
            else:
                logger.warning("Empty municipality boundary, skipping clipping")
                return Z_surface
            
            # Create mask for points inside boundary
            clipped_surface = Z_surface.copy()
            
            # Check each grid point
            for i in range(Z_surface.shape[0]):
                for j in range(Z_surface.shape[1]):
                    point = Point(X_grid[i, j], Y_grid[i, j])
                    if not boundary_geom.contains(point):
                        clipped_surface[i, j] = np.nan
            
            logger.info("Applied municipality boundary clipping")
            return clipped_surface
            
        except Exception as e:
            logger.warning(f"Error clipping surface to boundary: {str(e)}")
            return Z_surface
    
    def create_contour_lines(self, surface_data: Dict[str, Any],
                           num_levels: int = 10) -> gpd.GeoDataFrame:
        """
        Generate contour lines from surface data.
        
        Args:
            surface_data: Surface data dictionary
            num_levels: Number of contour levels
            
        Returns:
            GeoDataFrame with contour line geometries
        """
        try:
            import matplotlib.pyplot as plt
            from matplotlib.collections import LineCollection
            from shapely.geometry import LineString
            
            X_grid = surface_data['X_grid']
            Y_grid = surface_data['Y_grid']
            Z_surface = surface_data['Z_surface']
            
            # Generate contour levels
            z_min, z_max = np.nanmin(Z_surface), np.nanmax(Z_surface)
            levels = np.linspace(z_min, z_max, num_levels)
            
            # Create contours
            fig, ax = plt.subplots()
            cs = ax.contour(X_grid, Y_grid, Z_surface, levels=levels)
            plt.close(fig)
            
            # Convert to GeoDataFrame
            contour_lines = []
            contour_values = []
            
            for i, collection in enumerate(cs.collections):
                level_value = levels[i]
                for path in collection.get_paths():
                    vertices = path.vertices
                    if len(vertices) > 1:
                        line = LineString(vertices)
                        contour_lines.append(line)
                        contour_values.append(level_value)
            
            contour_gdf = gpd.GeoDataFrame({
                'level': contour_values,
                'geometry': contour_lines
            }, crs=self.crs)
            
            logger.info(f"Generated {len(contour_lines)} contour lines")
            return contour_gdf
            
        except Exception as e:
            logger.error(f"Error generating contour lines: {str(e)}")
            return gpd.GeoDataFrame(columns=['level', 'geometry'], crs=self.crs)
    
    def export_surface_raster(self, surface_data: Dict[str, Any],
                            output_path: str) -> bool:
        """
        Export surface as GeoTIFF raster.
        
        Args:
            surface_data: Surface data dictionary
            output_path: Output file path
            
        Returns:
            True if export successful
        """
        try:
            Z_surface = surface_data['Z_surface']
            transform = surface_data['transform']
            
            # Write raster
            with rasterio.open(
                output_path,
                'w',
                driver='GTiff',
                height=Z_surface.shape[0],
                width=Z_surface.shape[1],
                count=1,
                dtype=Z_surface.dtype,
                crs=self.crs,
                transform=transform,
                compress='lzw'
            ) as dst:
                dst.write(Z_surface, 1)
            
            logger.info(f"Exported surface raster to: {output_path}")
            return True
            
        except Exception as e:
            logger.error(f"Error exporting surface raster: {str(e)}")
            return False
    
    def get_surface_statistics(self, surface_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Calculate comprehensive surface statistics.
        
        Args:
            surface_data: Surface data dictionary
            
        Returns:
            Dictionary with detailed statistics
        """
        Z_surface = surface_data['Z_surface']
        valid_mask = ~np.isnan(Z_surface)
        valid_values = Z_surface[valid_mask]
        
        if len(valid_values) == 0:
            return {'error': 'No valid surface values'}
        
        # Basic statistics
        stats = {
            'count': len(valid_values),
            'min': float(np.min(valid_values)),
            'max': float(np.max(valid_values)),
            'mean': float(np.mean(valid_values)),
            'median': float(np.median(valid_values)),
            'std': float(np.std(valid_values)),
            'var': float(np.var(valid_values))
        }
        
        # Percentiles
        percentiles = [5, 10, 25, 75, 90, 95]
        for p in percentiles:
            stats[f'p{p}'] = float(np.percentile(valid_values, p))
        
        # Spatial statistics
        stats.update({
            'grid_shape': surface_data['shape'],
            'bounds': surface_data['bounds'],
            'coverage_percent': surface_data['statistics']['coverage_percent'],
            'total_area_cells': surface_data['statistics']['total_cells']
        })
        
        return stats
