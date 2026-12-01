"""
Surface Generator Module - Phase 2

Converts different model outputs (grid-based and node-based) into comparable
continuous surfaces for evaluation framework.
"""

import logging
from typing import Dict, List, Optional, Tuple, Union, Any
from dataclasses import dataclass
import numpy as np
import pandas as pd
import geopandas as gpd
from shapely.geometry import Point, Polygon

from ..utils.interpolation import IDWInterpolator
from ..utils.adaptive_kde import AdaptiveKDE, StandardDeviationalEllipse


@dataclass
class SurfaceResult:
    """Results of surface generation process"""
    surface_array: np.ndarray
    grid_x: np.ndarray
    grid_y: np.ndarray
    bounds: Dict[str, float]
    metadata: Dict[str, Any]
    processing_time: float


class GridSurfaceGenerator:
    """
    Generates continuous surfaces from grid-based models (e.g., dasymetric).
    
    Uses IDW interpolation to create smooth surfaces from discrete grid cells.
    """
    
    def __init__(self, target_crs: str = "EPSG:25830"):
        self.target_crs = target_crs
        self.logger = logging.getLogger(__name__)
    
    def generate_surface(self,
                        grid_data: gpd.GeoDataFrame,
                        output_resolution: float = 100.0,
                        interpolation_power: float = 2.0,
                        population_column: str = 'population',
                        bounds: Optional[Tuple[float, float, float, float]] = None) -> SurfaceResult:
        """
        Generate continuous surface from grid-based model data.
        
        Args:
            grid_data: GeoDataFrame with grid cells and population values
            output_resolution: Output raster resolution in map units
            interpolation_power: Power parameter for IDW interpolation
            population_column: Column name containing population values
            bounds: Optional (x_min, y_min, x_max, y_max) bounds for output
            
        Returns:
            SurfaceResult with generated surface and metadata
        """
        import time
        start_time = time.time()
        
        self.logger.info(f"Generating surface from {len(grid_data)} grid cells")
        
        # Filter to populated cells only
        populated_mask = grid_data[population_column] > 0
        populated_data = grid_data[populated_mask].copy()
        
        if populated_data.empty:
            raise ValueError("No populated cells found in grid data")
        
        # Extract points and values for interpolation
        interpolation_points = []
        interpolation_values = []
        
        for _, row in populated_data.iterrows():
            geom = row.geometry
            population = row[population_column]
            
            if isinstance(geom, Point):
                interpolation_points.append((geom.x, geom.y))
            elif isinstance(geom, Polygon):
                centroid = geom.centroid
                interpolation_points.append((centroid.x, centroid.y))
            else:
                continue
            
            interpolation_values.append(population)
        
        if not interpolation_points:
            raise ValueError("No valid geometries found for interpolation")
        
        # Determine output bounds
        if bounds is None:
            grid_bounds = populated_data.total_bounds
            x_min, y_min, x_max, y_max = grid_bounds
            
            # Add buffer
            buffer = output_resolution * 2
            x_min -= buffer
            y_min -= buffer
            x_max += buffer
            y_max += buffer
        else:
            x_min, y_min, x_max, y_max = bounds
        
        # Create output grid coordinates
        x_coords = np.arange(x_min, x_max + output_resolution, output_resolution)
        y_coords = np.arange(y_min, y_max + output_resolution, output_resolution)
        
        # Perform IDW interpolation
        interpolator = IDWInterpolator(power=interpolation_power)
        surface_array = interpolator.interpolate_grid(
            points=interpolation_points,
            values=interpolation_values,
            grid_x=x_coords,
            grid_y=y_coords
        )
        
        # Prepare metadata
        processing_time = time.time() - start_time
        
        bounds_dict = {
            'x_min': x_min, 'y_min': y_min,
            'x_max': x_max, 'y_max': y_max
        }
        
        metadata = {
            'model_type': 'grid',
            'input_cells': len(grid_data),
            'populated_cells': len(populated_data),
            'interpolation_points': len(interpolation_points),
            'interpolation_power': interpolation_power,
            'output_resolution': output_resolution,
            'output_shape': surface_array.shape,
            'surface_statistics': {
                'min': float(np.nanmin(surface_array)),
                'max': float(np.nanmax(surface_array)),
                'mean': float(np.nanmean(surface_array)),
                'std': float(np.nanstd(surface_array)),
                'finite_count': int(np.isfinite(surface_array).sum())
            }
        }
        
        self.logger.info(f"Generated grid surface ({surface_array.shape}) in {processing_time:.2f}s")
        
        return SurfaceResult(
            surface_array=surface_array,
            grid_x=x_coords,
            grid_y=y_coords,
            bounds=bounds_dict,
            metadata=metadata,
            processing_time=processing_time
        )


class NodeSurfaceGenerator:
    """
    Generates continuous surfaces from node-based models (e.g., K-means, SCHAC2).
    
    Uses adaptive KDE with elliptical kernels based on Standard Deviational Ellipse
    to create surfaces that respect cluster geometry.
    """
    
    def __init__(self, target_crs: str = "EPSG:25830"):
        self.target_crs = target_crs
        self.logger = logging.getLogger(__name__)
    
    def generate_surface(self,
                        nodes_data: gpd.GeoDataFrame,
                        output_resolution: float = 100.0,
                        bandwidth_factor: float = 1.0,
                        min_bandwidth: float = 100.0,
                        population_column: str = 'population',
                        cluster_column: Optional[str] = 'cluster',
                        bounds: Optional[Tuple[float, float, float, float]] = None) -> SurfaceResult:
        """
        Generate continuous surface from node-based model data using adaptive KDE.
        
        Args:
            nodes_data: GeoDataFrame with nodes/clusters and population values
            output_resolution: Output raster resolution in map units
            bandwidth_factor: Multiplier for automatic bandwidth calculation
            min_bandwidth: Minimum bandwidth to prevent overly narrow kernels
            population_column: Column name containing population values
            cluster_column: Optional column name for cluster assignments
            bounds: Optional (x_min, y_min, x_max, y_max) bounds for output
            
        Returns:
            SurfaceResult with generated surface and metadata
        """
        import time
        start_time = time.time()
        
        self.logger.info(f"Generating KDE surface from {len(nodes_data)} nodes")
        
        # Filter to populated nodes only
        populated_mask = nodes_data[population_column] > 0
        populated_data = nodes_data[populated_mask].copy()
        
        if populated_data.empty:
            raise ValueError("No populated nodes found in data")
        
        # Determine output bounds
        if bounds is None:
            data_bounds = populated_data.total_bounds
            x_min, y_min, x_max, y_max = data_bounds
            
            # Add buffer
            buffer = output_resolution * 5  # Larger buffer for KDE
            x_min -= buffer
            y_min -= buffer
            x_max += buffer
            y_max += buffer
        else:
            x_min, y_min, x_max, y_max = bounds
        
        # Create output grid coordinates
        x_coords = np.arange(x_min, x_max + output_resolution, output_resolution)
        y_coords = np.arange(y_min, y_max + output_resolution, output_resolution)
        
        # Prepare node data for KDE
        nodes_list = []
        cluster_info = {}
        
        for _, row in populated_data.iterrows():
            node_dict = {
                'geometry': row.geometry,
                'population': row[population_column]
            }
            
            # Add cluster information if available
            if cluster_column and cluster_column in row:
                cluster_id = row[cluster_column]
                node_dict['cluster_id'] = cluster_id
                
                # Track cluster statistics
                if cluster_id not in cluster_info:
                    cluster_info[cluster_id] = {
                        'node_count': 0,
                        'total_population': 0,
                        'geometries': []
                    }
                
                cluster_info[cluster_id]['node_count'] += 1
                cluster_info[cluster_id]['total_population'] += row[population_column]
                cluster_info[cluster_id]['geometries'].append(row.geometry)
            
            nodes_list.append(node_dict)
        
        # Generate KDE surface
        kde_generator = AdaptiveKDE(
            bandwidth_factor=bandwidth_factor,
            min_bandwidth=min_bandwidth
        )
        
        use_adaptive = cluster_column is not None and cluster_column in populated_data.columns
        
        surface_array = kde_generator.generate_kde_surface(
            nodes_data=nodes_list,
            grid_x=x_coords,
            grid_y=y_coords,
            use_adaptive_kernels=use_adaptive
        )
        
        # Calculate cluster-specific metadata if clusters are available
        cluster_metadata = {}
        if cluster_info:
            for cluster_id, info in cluster_info.items():
                if len(info['geometries']) >= 2:
                    # Calculate SDE for cluster
                    points = []
                    for geom in info['geometries']:
                        if isinstance(geom, Point):
                            points.append((geom.x, geom.y))
                        elif isinstance(geom, Polygon):
                            centroid = geom.centroid
                            points.append((centroid.x, centroid.y))
                    
                    if len(points) >= 2:
                        sde_calc = StandardDeviationalEllipse()
                        ellipse_params = sde_calc.calculate_sde(points)
                        
                        cluster_metadata[str(cluster_id)] = {
                            'node_count': info['node_count'],
                            'total_population': info['total_population'],
                            'ellipse_area': ellipse_params.area,
                            'semi_major': ellipse_params.semi_major,
                            'semi_minor': ellipse_params.semi_minor,
                            'rotation_angle': ellipse_params.rotation_angle
                        }
        
        # Prepare metadata
        processing_time = time.time() - start_time
        
        bounds_dict = {
            'x_min': x_min, 'y_min': y_min,
            'x_max': x_max, 'y_max': y_max
        }
        
        metadata = {
            'model_type': 'nodes',
            'input_nodes': len(nodes_data),
            'populated_nodes': len(populated_data),
            'use_adaptive_kernels': use_adaptive,
            'bandwidth_factor': bandwidth_factor,
            'min_bandwidth': min_bandwidth,
            'output_resolution': output_resolution,
            'output_shape': surface_array.shape,
            'cluster_count': len(cluster_info) if cluster_info else None,
            'cluster_metadata': cluster_metadata,
            'surface_statistics': {
                'min': float(np.nanmin(surface_array)),
                'max': float(np.nanmax(surface_array)),
                'mean': float(np.nanmean(surface_array)),
                'std': float(np.nanstd(surface_array)),
                'finite_count': int(np.isfinite(surface_array).sum()),
                'total_density': float(np.nansum(surface_array))
            }
        }
        
        self.logger.info(f"Generated KDE surface ({surface_array.shape}) in {processing_time:.2f}s")
        
        return SurfaceResult(
            surface_array=surface_array,
            grid_x=x_coords,
            grid_y=y_coords,
            bounds=bounds_dict,
            metadata=metadata,
            processing_time=processing_time
        )
    
    def generate_cluster_surfaces(self,
                                nodes_data: gpd.GeoDataFrame,
                                output_resolution: float = 100.0,
                                cluster_column: str = None,
                                population_column: str = 'population',
                                bounds: Optional[Tuple[float, float, float, float]] = None) -> Dict[Any, SurfaceResult]:
        """
        Generate separate surfaces for each cluster.
        
        Args:
            nodes_data: GeoDataFrame with clustered nodes
            output_resolution: Output raster resolution
            cluster_column: Column name for cluster assignments
            population_column: Column name containing population values
            bounds: Optional bounds for all surfaces
            
        Returns:
            Dictionary mapping cluster_id to SurfaceResult
        """
        # Auto-detect cluster column if not provided
        if cluster_column is None:
            if 'cluster' in nodes_data.columns:
                cluster_column = 'cluster'
            elif 'cluster_id' in nodes_data.columns:
                cluster_column = 'cluster_id'
            else:
                raise ValueError("No cluster column found. Expected 'cluster' or 'cluster_id'")
        
        if cluster_column not in nodes_data.columns:
            raise ValueError(f"Cluster column '{cluster_column}' not found in data")
        
        cluster_surfaces = {}
        unique_clusters = nodes_data[cluster_column].unique()
        
        self.logger.info(f"Generating surfaces for {len(unique_clusters)} clusters")
        
        for cluster_id in unique_clusters:
            cluster_mask = nodes_data[cluster_column] == cluster_id
            cluster_data = nodes_data[cluster_mask].copy()
            
            if len(cluster_data) == 0:
                continue
            
            try:
                surface_result = self.generate_surface(
                    nodes_data=cluster_data,
                    output_resolution=output_resolution,
                    population_column=population_column,
                    cluster_column=None,  # Don't use clustering within single cluster
                    bounds=bounds
                )
                
                cluster_surfaces[cluster_id] = surface_result
                
            except Exception as e:
                self.logger.warning(f"Failed to generate surface for cluster {cluster_id}: {str(e)}")
        
        return cluster_surfaces


class SurfaceComparator:
    """
    Utility class for comparing and aligning surfaces from different models.
    """
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
    
    def align_surfaces(self, surfaces: List[SurfaceResult], 
                      target_resolution: Optional[float] = None) -> List[SurfaceResult]:
        """
        Align multiple surfaces to common grid and bounds.
        
        Args:
            surfaces: List of SurfaceResult objects to align
            target_resolution: Optional target resolution (uses finest if None)
            
        Returns:
            List of aligned SurfaceResult objects
        """
        if not surfaces:
            return []
        
        # Determine common bounds
        all_bounds = [s.bounds for s in surfaces]
        
        x_min = min(b['x_min'] for b in all_bounds)
        y_min = min(b['y_min'] for b in all_bounds)
        x_max = max(b['x_max'] for b in all_bounds)
        y_max = max(b['y_max'] for b in all_bounds)
        
        # Determine target resolution
        if target_resolution is None:
            # Use finest resolution among surfaces
            resolutions = []
            for surface in surfaces:
                x_res = (surface.bounds['x_max'] - surface.bounds['x_min']) / len(surface.grid_x)
                y_res = (surface.bounds['y_max'] - surface.bounds['y_min']) / len(surface.grid_y)
                resolutions.append(min(x_res, y_res))
            target_resolution = min(resolutions)
        
        # Create target grid
        target_x = np.arange(x_min, x_max + target_resolution, target_resolution)
        target_y = np.arange(y_min, y_max + target_resolution, target_resolution)
        
        aligned_surfaces = []
        
        for i, surface in enumerate(surfaces):
            # Resample surface to target grid
            aligned_array = self._resample_surface(
                surface.surface_array,
                surface.grid_x,
                surface.grid_y,
                target_x,
                target_y
            )
            
            # Create aligned SurfaceResult
            aligned_bounds = {
                'x_min': x_min, 'y_min': y_min,
                'x_max': x_max, 'y_max': y_max
            }
            
            aligned_metadata = surface.metadata.copy()
            aligned_metadata['aligned'] = True
            aligned_metadata['target_resolution'] = target_resolution
            aligned_metadata['original_shape'] = surface.surface_array.shape
            aligned_metadata['aligned_shape'] = aligned_array.shape
            
            aligned_surface = SurfaceResult(
                surface_array=aligned_array,
                grid_x=target_x,
                grid_y=target_y,
                bounds=aligned_bounds,
                metadata=aligned_metadata,
                processing_time=surface.processing_time
            )
            
            aligned_surfaces.append(aligned_surface)
        
        self.logger.info(f"Aligned {len(surfaces)} surfaces to {aligned_array.shape} grid")
        
        return aligned_surfaces
    
    def _resample_surface(self, surface: np.ndarray, 
                         source_x: np.ndarray, source_y: np.ndarray,
                         target_x: np.ndarray, target_y: np.ndarray) -> np.ndarray:
        """Resample surface to target grid using interpolation"""
        from scipy.interpolate import RegularGridInterpolator
        
        # Create interpolator
        interpolator = RegularGridInterpolator(
            (source_y, source_x),  # Note: y first for array indexing
            surface,
            method='linear',
            bounds_error=False,
            fill_value=0.0
        )
        
        # Create target grid points
        target_Y, target_X = np.meshgrid(target_y, target_x, indexing='ij')
        target_points = np.column_stack([target_Y.ravel(), target_X.ravel()])
        
        # Interpolate
        resampled_flat = interpolator(target_points)
        resampled_surface = resampled_flat.reshape(target_Y.shape)
        
        return resampled_surface
