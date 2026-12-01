#!/usr/bin/env python3
"""
K-Means Data Preprocessing Module

Handles conversion of dasymetric model outputs to clustering-ready format.
Implements raster-to-vector conversion and attribute scaling for K-means clustering.
"""

import numpy as np
import pandas as pd
import geopandas as gpd
from shapely.geometry import Point
from sklearn.preprocessing import StandardScaler
from typing import Tuple, Optional, List
from dataclasses import dataclass
import logging

logger = logging.getLogger(__name__)

@dataclass
class PreprocessingResult:
    """Results from K-means data preprocessing"""
    points_gdf: gpd.GeoDataFrame
    scaled_coordinates: np.ndarray
    scaler: StandardScaler
    original_coordinates: np.ndarray
    population_values: np.ndarray
    total_population: float
    n_points: int
    coordinate_bounds: Tuple[float, float, float, float]  # (minx, miny, maxx, maxy)

class KMeansDataPreprocessor:
    """
    Preprocesses dasymetric model outputs for K-means clustering.
    
    Handles:
    1. Conversion from Node objects or CSV to point geometries
    2. Filtering points with population > 0
    3. Coordinate scaling for distance-based clustering
    4. Data validation and quality checks
    """
    
    def __init__(self, min_population_threshold: float = 0.1):
        """
        Initialize preprocessor.
        
        Args:
            min_population_threshold: Minimum population to include a point
        """
        self.min_population_threshold = min_population_threshold
        self.scaler = StandardScaler()
    
    def preprocess_from_csv(self, 
                           csv_path: str,
                           population_column: str = 'population',
                           x_column: str = 'nucleus_x',
                           y_column: str = 'nucleus_y',
                           crs: str = 'EPSG:25830') -> PreprocessingResult:
        """
        Preprocess data from CSV file (e.g., dasymetric model output).
        
        Args:
            csv_path: Path to CSV file with population points
            population_column: Name of population column
            x_column: Name of X coordinate column
            y_column: Name of Y coordinate column
            crs: Coordinate reference system
            
        Returns:
            PreprocessingResult with processed data
        """
        logger.info(f"Loading data from CSV: {csv_path}")
        
        # Load CSV data
        df = pd.read_csv(csv_path)
        logger.info(f"Loaded {len(df)} records from CSV")
        
        # Filter points with sufficient population
        populated_df = df[df[population_column] >= self.min_population_threshold].copy()
        logger.info(f"Filtered to {len(populated_df)} points with population >= {self.min_population_threshold}")
        
        if len(populated_df) == 0:
            raise ValueError("No points found with sufficient population for clustering")
        
        # Create point geometries
        geometries = [Point(x, y) for x, y in zip(populated_df[x_column], populated_df[y_column])]
        points_gdf = gpd.GeoDataFrame(populated_df, geometry=geometries, crs=crs)
        
        # Extract coordinates and population values
        coordinates = np.column_stack([populated_df[x_column].values, populated_df[y_column].values])
        population_values = populated_df[population_column].values
        
        return self._process_coordinates_and_population(points_gdf, coordinates, population_values)
    
    def preprocess_from_geodataframe(self,
                                   gdf: gpd.GeoDataFrame,
                                   population_column: str = 'population') -> PreprocessingResult:
        """
        Preprocess data from GeoDataFrame.
        
        Args:
            gdf: GeoDataFrame with point geometries and population data
            population_column: Name of population column
            
        Returns:
            PreprocessingResult with processed data
        """
        logger.info(f"Processing GeoDataFrame with {len(gdf)} records")
        
        # Filter points with sufficient population
        populated_gdf = gdf[gdf[population_column] >= self.min_population_threshold].copy()
        logger.info(f"Filtered to {len(populated_gdf)} points with population >= {self.min_population_threshold}")
        
        if len(populated_gdf) == 0:
            raise ValueError("No points found with sufficient population for clustering")
        
        # Extract coordinates from geometries
        coordinates = np.column_stack([
            populated_gdf.geometry.x.values,
            populated_gdf.geometry.y.values
        ])
        population_values = populated_gdf[population_column].values
        
        return self._process_coordinates_and_population(populated_gdf, coordinates, population_values)
    
    def preprocess_from_nodes(self,
                            nodes: List,
                            min_population: float = None) -> PreprocessingResult:
        """
        Preprocess data from Node objects.
        
        Args:
            nodes: List of Node objects from dasymetric model
            min_population: Override minimum population threshold
            
        Returns:
            PreprocessingResult with processed data
        """
        if min_population is not None:
            threshold = min_population
        else:
            threshold = self.min_population_threshold
            
        logger.info(f"Processing {len(nodes)} Node objects")
        
        # Extract data from nodes
        data = []
        for node in nodes:
            if node.population >= threshold and node.nucleus is not None:
                data.append({
                    'node_id': node.node_id,
                    'municipality_id': node.municipality_id,
                    'population': node.population,
                    'x': node.nucleus.x,
                    'y': node.nucleus.y,
                    'area_km2': node.area,
                    'terrain': node.terrain,
                    'geometry': node.nucleus
                })
        
        if not data:
            raise ValueError("No nodes found with sufficient population for clustering")
        
        # Create GeoDataFrame
        df = pd.DataFrame(data)
        points_gdf = gpd.GeoDataFrame(df, geometry='geometry', crs='EPSG:25830')
        
        logger.info(f"Filtered to {len(points_gdf)} nodes with population >= {threshold}")
        
        # Extract coordinates and population values
        coordinates = np.column_stack([df['x'].values, df['y'].values])
        population_values = df['population'].values
        
        return self._process_coordinates_and_population(points_gdf, coordinates, population_values)
    
    def _process_coordinates_and_population(self,
                                          points_gdf: gpd.GeoDataFrame,
                                          coordinates: np.ndarray,
                                          population_values: np.ndarray) -> PreprocessingResult:
        """
        Process coordinates and population data for clustering.
        
        Args:
            points_gdf: GeoDataFrame with point data
            coordinates: Array of [x, y] coordinates
            population_values: Array of population values
            
        Returns:
            PreprocessingResult with processed data
        """
        # Validate inputs
        if len(coordinates) != len(population_values):
            raise ValueError("Coordinates and population arrays must have same length")
        
        if len(coordinates) < 2:
            raise ValueError("At least 2 points required for clustering")
        
        # Calculate coordinate bounds
        minx, miny = coordinates.min(axis=0)
        maxx, maxy = coordinates.max(axis=0)
        coordinate_bounds = (minx, miny, maxx, maxy)
        
        # Scale coordinates for K-means
        logger.info("Scaling coordinates for distance-based clustering")
        scaled_coordinates = self.scaler.fit_transform(coordinates)
        
        # Calculate statistics
        total_population = float(population_values.sum())
        n_points = len(coordinates)
        
        logger.info(f"Preprocessing complete:")
        logger.info(f"  - Points: {n_points:,}")
        logger.info(f"  - Total population: {total_population:,.0f}")
        logger.info(f"  - Coordinate bounds: ({minx:.1f}, {miny:.1f}) to ({maxx:.1f}, {maxy:.1f})")
        logger.info(f"  - Population range: {population_values.min():.1f} to {population_values.max():.1f}")
        
        return PreprocessingResult(
            points_gdf=points_gdf,
            scaled_coordinates=scaled_coordinates,
            scaler=self.scaler,
            original_coordinates=coordinates,
            population_values=population_values,
            total_population=total_population,
            n_points=n_points,
            coordinate_bounds=coordinate_bounds
        )
    
    def inverse_transform_coordinates(self, scaled_coordinates: np.ndarray) -> np.ndarray:
        """
        Transform scaled coordinates back to original coordinate system.
        
        Args:
            scaled_coordinates: Scaled coordinate array
            
        Returns:
            Original coordinate system coordinates
        """
        return self.scaler.inverse_transform(scaled_coordinates)
    
    def validate_preprocessing_result(self, result: PreprocessingResult) -> bool:
        """
        Validate preprocessing result for clustering readiness.
        
        Args:
            result: PreprocessingResult to validate
            
        Returns:
            True if valid for clustering
        """
        validations = []
        
        # Check minimum points
        validations.append(result.n_points >= 2)
        
        # Check population values
        validations.append(result.total_population > 0)
        validations.append(np.all(result.population_values >= 0))
        
        # Check coordinate scaling
        scaled_mean = np.mean(result.scaled_coordinates, axis=0)
        scaled_std = np.std(result.scaled_coordinates, axis=0)
        validations.append(np.allclose(scaled_mean, 0, atol=1e-10))
        validations.append(np.allclose(scaled_std, 1, atol=1e-10))
        
        # Check coordinate bounds
        bounds = result.coordinate_bounds
        validations.append(bounds[2] > bounds[0])  # maxx > minx
        validations.append(bounds[3] > bounds[1])  # maxy > miny
        
        is_valid = all(validations)
        
        if not is_valid:
            logger.warning("Preprocessing validation failed")
            logger.warning(f"  - Minimum points: {result.n_points >= 2}")
            logger.warning(f"  - Positive population: {result.total_population > 0}")
            logger.warning(f"  - Scaled mean ≈ 0: {np.allclose(scaled_mean, 0, atol=1e-10)}")
            logger.warning(f"  - Scaled std ≈ 1: {np.allclose(scaled_std, 1, atol=1e-10)}")
        
        return is_valid
    
    def get_preprocessing_summary(self, result: PreprocessingResult) -> dict:
        """
        Get summary statistics of preprocessing result.
        
        Args:
            result: PreprocessingResult to summarize
            
        Returns:
            Dictionary with summary statistics
        """
        return {
            'n_points': result.n_points,
            'total_population': result.total_population,
            'mean_population': float(np.mean(result.population_values)),
            'median_population': float(np.median(result.population_values)),
            'population_std': float(np.std(result.population_values)),
            'coordinate_bounds': result.coordinate_bounds,
            'coordinate_range_x': result.coordinate_bounds[2] - result.coordinate_bounds[0],
            'coordinate_range_y': result.coordinate_bounds[3] - result.coordinate_bounds[1],
            'scaled_coordinates_mean': np.mean(result.scaled_coordinates, axis=0).tolist(),
            'scaled_coordinates_std': np.std(result.scaled_coordinates, axis=0).tolist()
        }
