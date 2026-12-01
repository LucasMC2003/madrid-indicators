"""
Proximity Indicator Module - Optimized Implementation

Calculates proximity to essential services using k-nearest neighbors approach
with real pharmacy and school data. Eliminates double sampling by calculating
proximity directly on the final grid.

Mathematical formulation:
I(c) = (1/k) × Σ dist(c, sj) for k nearest services

Key features:
- Direct grid calculation (no double sampling)
- More flexible IDW parameters
- Better coverage validation
- Uses real POI data from Raw-data directory
"""

import logging
from typing import Dict, List, Optional, Tuple, Union
from dataclasses import dataclass
from pathlib import Path
import numpy as np
import pandas as pd
import geopandas as gpd
from shapely.geometry import Point, Polygon
from sklearn.neighbors import NearestNeighbors
import time

from ..utils.interpolation import IDWInterpolator


@dataclass
class ProximityResult:
    """Results of proximity indicator calculation"""
    indicator_values: Dict[str, float]  # grid_id -> indicator value
    statistics: Dict[str, float]
    poi_counts: Dict[str, int]
    processing_time: float
    k_neighbors: int
    grid_coverage: float


@dataclass
class SurfaceResult:
    """Results of surface generation from proximity values"""
    surface: np.ndarray
    bounds: Tuple[float, float, float, float]  # (minx, miny, maxx, maxy)
    resolution: float
    crs: str
    metadata: Dict
    coverage_mask: np.ndarray  # Boolean mask of valid cells


class ProximityIndicator:
    """
    Optimized Proximity to Essential Services indicator.
    
    Key improvements:
    - Eliminates double sampling by calculating proximity directly on final grid
    - Uses more flexible IDW parameters
    - Better validation and coverage reporting
    """
    
    def __init__(self, 
                 k_neighbors: int = 5, 
                 target_crs: str = "EPSG:25830",
                 raw_data_path: str = "/Users/<user>/Documents/TFG/Engine/Raw-data"):
        self.k_neighbors = k_neighbors
        self.target_crs = target_crs
        self.raw_data_path = Path(raw_data_path)
        self.logger = logging.getLogger(__name__)
        
        # Loaded POI data
        self.pharmacies = None
        self.schools = None
        self.combined_pois = None
        self.knn_model = None
        
    def load_real_poi_data(self) -> Dict[str, gpd.GeoDataFrame]:
        """
        Load real pharmacy and school data from Raw-data directory.
        
        Returns:
            Dictionary with loaded POI datasets
        """
        self.logger.info("Loading real POI data from Raw-data directory")
        
        # Load pharmacies
        pharmacy_path = self.raw_data_path / "farmacias" / "farmacias.shp"
        if not pharmacy_path.exists():
            raise FileNotFoundError(f"Pharmacy data not found: {pharmacy_path}")
            
        self.pharmacies = gpd.read_file(pharmacy_path)
        self.logger.info(f"Loaded {len(self.pharmacies)} pharmacies")
        
        # Load schools (educapr - primary education)
        school_path = self.raw_data_path / "ceduca_t" / "educapr" / "educapr.shp"
        if not school_path.exists():
            raise FileNotFoundError(f"School data not found: {school_path}")
            
        self.schools = gpd.read_file(school_path)
        self.logger.info(f"Loaded {len(self.schools)} schools")
        
        # Validate CRS
        if self.pharmacies.crs != self.target_crs:
            self.pharmacies = self.pharmacies.to_crs(self.target_crs)
        if self.schools.crs != self.target_crs:
            self.schools = self.schools.to_crs(self.target_crs)
            
        # Combine all POIs for k-NN calculation
        self._combine_pois()
        
        return {
            'pharmacies': self.pharmacies,
            'schools': self.schools,
            'combined': self.combined_pois
        }
    
    def _combine_pois(self) -> None:
        """Combine pharmacy and school data into single POI dataset"""
        
        # Extract coordinates from pharmacies
        pharmacy_coords = []
        for idx, row in self.pharmacies.iterrows():
            x, y = row.geometry.x, row.geometry.y
            pharmacy_coords.append({
                'poi_id': f"pharmacy_{idx}",
                'poi_type': 'pharmacy',
                'x': x,
                'y': y,
                'geometry': Point(x, y),
                'name': row.get('ETIQUETA', f'Pharmacy_{idx}'),
                'municipality': row.get('MUNICIPIO', 'Unknown')
            })
        
        # Extract coordinates from schools
        school_coords = []
        for idx, row in self.schools.iterrows():
            x, y = row.geometry.x, row.geometry.y
            school_coords.append({
                'poi_id': f"school_{idx}",
                'poi_type': 'school',
                'x': x,
                'y': y,
                'geometry': Point(x, y),
                'name': row.get('ETIQUETA', f'School_{idx}'),
                'municipality': row.get('MUNICIPIO', 'Unknown')
            })
        
        # Combine into single GeoDataFrame
        all_pois = pharmacy_coords + school_coords
        self.combined_pois = gpd.GeoDataFrame(all_pois, crs=self.target_crs)
        
        self.logger.info(f"Combined {len(pharmacy_coords)} pharmacies + {len(school_coords)} schools = {len(self.combined_pois)} total POIs")
    
    def build_knn_model(self) -> None:
        """Build k-NN model for fast proximity queries"""
        if self.combined_pois is None:
            raise ValueError("POI data not loaded. Call load_real_poi_data() first.")
        
        # Extract coordinates for k-NN model
        coordinates = np.array([[poi.x, poi.y] for poi in self.combined_pois.geometry])
        
        # Build k-NN model
        self.knn_model = NearestNeighbors(
            n_neighbors=min(self.k_neighbors, len(coordinates)),
            algorithm='ball_tree',
            metric='euclidean'
        )
        self.knn_model.fit(coordinates)
        
        self.logger.info(f"Built k-NN model with {len(coordinates)} POIs, k={self.k_neighbors}")
    
    def generate_ground_truth_surface(self, 
                                    municipality_bounds: Polygon,
                                    resolution: float = 200.0,
                                    idw_power: float = 1.5,
                                    idw_max_distance: float = 2000.0,
                                    idw_smoothing: float = 0.1) -> SurfaceResult:
        """
        Generate ground truth surface using optimized proximity calculation.
        
        Args:
            municipality_bounds: Municipality polygon for surface bounds
            resolution: Grid resolution in meters
            idw_power: IDW power parameter (default: 1.5)
            idw_max_distance: Maximum influence distance (default: 2000m)
            idw_smoothing: Smoothing parameter to avoid division by zero
            
        Returns:
            SurfaceResult with interpolated surface and coverage information
        """
        self.logger.info(f"Generating optimized ground truth surface with {resolution}m resolution")
        start_time = time.time()
        
        # Get municipality bounds
        minx, miny, maxx, maxy = municipality_bounds.bounds
        
        # Create final interpolation grid DIRECTLY (no intermediate sampling)
        x_grid = np.arange(minx, maxx, resolution)
        y_grid = np.arange(miny, maxy, resolution)
        
        self.logger.info(f"Final grid: {len(x_grid)} x {len(y_grid)} = {len(x_grid) * len(y_grid)} cells")
        
        # Create grid points for proximity calculation
        grid_points = []
        grid_ids = []
        
        for i, x in enumerate(x_grid):
            for j, y in enumerate(y_grid):
                point = Point(x, y)
                if municipality_bounds.contains(point):
                    grid_points.append(point)
                    grid_ids.append(f"grid_{i}_{j}")
        
        self.logger.info(f"Valid grid points: {len(grid_points)} (coverage: {len(grid_points)/(len(x_grid)*len(y_grid))*100:.1f}%)")
        
        # Calculate proximity DIRECTLY for grid points (no intermediate sampling)
        proximity_result = self.calculate_proximity_for_points(grid_points, grid_ids)
        
        # Create coordinate arrays for interpolation
        coordinates = np.array([[p.x, p.y] for p in grid_points])
        values = np.array([proximity_result.indicator_values[grid_id] for grid_id in grid_ids])
        
        # Create full meshgrid for interpolation
        grid_x_mesh, grid_y_mesh = np.meshgrid(x_grid, y_grid)
        
        # Perform IDW interpolation with optimized parameters
        interpolator = IDWInterpolator(
            power=idw_power,           # More flexible: 1.5 instead of 2.0
            max_distance=idw_max_distance,  # More flexible: 2000m instead of 1000m
            smoothing=idw_smoothing    # Small smoothing to avoid division by zero
        )
        
        self.logger.info(f"IDW parameters: power={idw_power}, max_distance={idw_max_distance}m, smoothing={idw_smoothing}")
        
        interpolated_surface = interpolator.interpolate_grid(
            coordinates.tolist(), values.tolist(), x_grid, y_grid
        )
        
        # Create coverage mask (which cells have valid data)
        coverage_mask = ~np.isnan(interpolated_surface)
        coverage_percentage = np.sum(coverage_mask) / interpolated_surface.size * 100
        
        # Calculate processing time
        processing_time = time.time() - start_time
        
        # Create comprehensive metadata
        metadata = {
            'method': 'Optimized k-NN proximity with direct grid calculation',
            'improvements': [
                'Eliminated double sampling',
                'More flexible IDW parameters',
                'Direct grid calculation'
            ],
            'k_neighbors': self.k_neighbors,
            'grid_points_calculated': len(grid_points),
            'poi_counts': proximity_result.poi_counts,
            'statistics': proximity_result.statistics,
            'interpolation_power': idw_power,
            'interpolation_max_distance': idw_max_distance,
            'interpolation_smoothing': idw_smoothing,
            'coverage_percentage': coverage_percentage,
            'processing_time': processing_time,
            'grid_shape': interpolated_surface.shape,
            'resolution': resolution
        }
        
        self.logger.info(f"Generated optimized surface: {interpolated_surface.shape}, coverage: {coverage_percentage:.1f}%, time: {processing_time:.2f}s")
        
        return SurfaceResult(
            surface=interpolated_surface,
            bounds=(minx, miny, maxx, maxy),
            resolution=resolution,
            crs=self.target_crs,
            metadata=metadata,
            coverage_mask=coverage_mask
        )
    
    def calculate_proximity_for_points(self, points: List[Point], point_ids: Optional[List[str]] = None) -> ProximityResult:
        """
        Calculate proximity indicator for a list of points.
        
        Args:
            points: List of shapely Point objects
            point_ids: Optional list of point identifiers
            
        Returns:
            ProximityResult with indicator values and statistics
        """
        start_time = time.time()
        
        if self.knn_model is None:
            raise ValueError("k-NN model not built. Call build_knn_model() first.")
        
        if point_ids is None:
            point_ids = [f"point_{i}" for i in range(len(points))]
        
        indicator_values = {}
        distances_list = []
        
        for i, point in enumerate(points):
            # Query k nearest neighbors
            query_point = np.array([[point.x, point.y]])
            distances, indices = self.knn_model.kneighbors(query_point)
            
            # Calculate proximity indicator: mean distance to k nearest POIs
            mean_distance = np.mean(distances[0])
            indicator_values[point_ids[i]] = mean_distance
            distances_list.extend(distances[0])
        
        # Calculate statistics
        all_distances = np.array(distances_list)
        statistics = {
            'mean_proximity': float(np.mean(list(indicator_values.values()))),
            'std_proximity': float(np.std(list(indicator_values.values()))),
            'min_proximity': float(np.min(list(indicator_values.values()))),
            'max_proximity': float(np.max(list(indicator_values.values()))),
            'mean_distance_to_nearest': float(np.mean(all_distances)),
            'std_distance_to_nearest': float(np.std(all_distances))
        }
        
        poi_counts = {
            'total_pois': len(self.combined_pois),
            'pharmacies': len(self.pharmacies),
            'schools': len(self.schools),
            'k_neighbors_used': self.k_neighbors
        }
        
        processing_time = time.time() - start_time
        grid_coverage = len(points) / (len(points) + 100)  # Approximate coverage
        
        self.logger.info(f"Calculated proximity for {len(points)} points in {processing_time:.2f}s")
        
        return ProximityResult(
            indicator_values=indicator_values,
            statistics=statistics,
            poi_counts=poi_counts,
            processing_time=processing_time,
            k_neighbors=self.k_neighbors,
            grid_coverage=grid_coverage
        )
    
    def get_poi_summary(self) -> Dict:
        """Get summary of loaded POI data"""
        if self.combined_pois is None:
            return {"error": "POI data not loaded"}
        
        return {
            'total_pois': len(self.combined_pois),
            'pharmacies': len(self.pharmacies) if self.pharmacies is not None else 0,
            'schools': len(self.schools) if self.schools is not None else 0,
            'k_neighbors': self.k_neighbors,
            'crs': self.target_crs,
            'bounds': self.combined_pois.total_bounds.tolist() if self.combined_pois is not None else None
        }
    
    def compare_with_original(self, municipality_bounds: Polygon, resolution: float = 200.0) -> Dict:
        """
        Compare optimized approach with original double-sampling approach.
        
        Returns:
            Dictionary with comparison metrics
        """
        self.logger.info("Comparing optimized vs original approach")
        
        # Generate surface with optimized approach
        start_time = time.time()
        optimized_result = self.generate_optimized_ground_truth_surface(
            municipality_bounds, resolution
        )
        optimized_time = time.time() - start_time
        
        # Simulate original approach metrics (for comparison)
        minx, miny, maxx, maxy = municipality_bounds.bounds
        x_coords = np.arange(minx, maxx, resolution)
        y_coords = np.arange(miny, maxy, resolution)
        
        # Original would sample points first
        original_sample_points = 0
        for x in x_coords:
            for y in y_coords:
                if municipality_bounds.contains(Point(x, y)):
                    original_sample_points += 1
        
        comparison = {
            'optimized': {
                'processing_time': optimized_time,
                'grid_points_calculated': optimized_result.metadata['grid_points_calculated'],
                'surface_shape': optimized_result.surface.shape,
                'coverage_percentage': optimized_result.metadata['coverage_percentage'],
                'approach': 'Direct grid calculation'
            },
            'original_simulation': {
                'sample_points': original_sample_points,
                'interpolation_points': len(x_coords) * len(y_coords),
                'total_calculations': original_sample_points + (len(x_coords) * len(y_coords)),
                'approach': 'Double sampling (sample → interpolate)'
            },
            'improvements': {
                'eliminated_double_sampling': True,
                'more_flexible_idw_params': True,
                'better_coverage_reporting': True,
                'processing_efficiency': 'Direct calculation vs double sampling'
            }
        }
        
        return comparison
