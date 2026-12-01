#!/usr/bin/env python3
"""
Population-Weighted Centroid Calculator

Implements the mathematical formulation for calculating population-weighted centroids
using granular population data points within larger administrative boundaries.
"""

import numpy as np
import pandas as pd
import geopandas as gpd
from typing import List, Tuple, Dict, Any, Optional
from shapely.geometry import Point, Polygon
from shapely.ops import transform
import warnings


class PopulationWeightedCalculator:
    """
    Calculator for population-weighted centroids using center of mass formulation.
    
    The population-weighted centroid represents the average location of all residents
    within a boundary, calculated by weighting coordinate positions by population counts.
    """
    
    @staticmethod
    def calculate_weighted_centroid(population_points: List[Dict[str, Any]]) -> Tuple[float, float]:
        """
        Calculate population-weighted centroid using the mathematical formulation.
        
        Formulas:
        C*x = Σ(pi * xi) / Σ(pi)
        C*y = Σ(pi * yi) / Σ(pi)
        
        Args:
            population_points: List of dictionaries with keys 'x', 'y', 'population'
            
        Returns:
            Tuple of (C*x, C*y) weighted centroid coordinates
            
        Raises:
            ValueError: If no valid population points or total population is zero
        """
        if not population_points:
            raise ValueError("No population points provided")
        
        # Filter out points with zero or negative population
        valid_points = [p for p in population_points if p.get('population', 0) > 0]
        
        if not valid_points:
            raise ValueError("No points with positive population")
        
        # Calculate weighted sums
        total_population = 0.0
        weighted_x_sum = 0.0
        weighted_y_sum = 0.0
        
        for point in valid_points:
            population = float(point['population'])
            x = float(point['x'])
            y = float(point['y'])
            
            total_population += population
            weighted_x_sum += population * x
            weighted_y_sum += population * y
        
        if total_population == 0:
            raise ValueError("Total population is zero")
        
        # Calculate weighted centroid coordinates
        centroid_x = weighted_x_sum / total_population
        centroid_y = weighted_y_sum / total_population
        
        return (centroid_x, centroid_y)
    
    @staticmethod
    def calculate_from_geodataframe(population_gdf: gpd.GeoDataFrame, 
                                  population_column: str = 'population',
                                  boundary_polygon: Optional[Polygon] = None) -> Dict[str, Any]:
        """
        Calculate population-weighted centroid from a GeoDataFrame of population points.
        
        Args:
            population_gdf: GeoDataFrame with population points
            population_column: Name of column containing population values
            boundary_polygon: Optional boundary to filter points
            
        Returns:
            Dictionary with centroid coordinates and calculation metadata
        """
        if population_gdf.empty:
            raise ValueError("Population GeoDataFrame is empty")
        
        if population_column not in population_gdf.columns:
            raise ValueError(f"Population column '{population_column}' not found")
        
        # Filter points within boundary if provided
        working_gdf = population_gdf.copy()
        if boundary_polygon is not None:
            # Use spatial intersection to filter points
            within_boundary = working_gdf.geometry.within(boundary_polygon)
            working_gdf = working_gdf[within_boundary]
            
            if working_gdf.empty:
                raise ValueError("No population points found within boundary")
        
        # Extract coordinates and population
        population_points = []
        total_input_population = 0
        valid_points_count = 0
        
        for idx, row in working_gdf.iterrows():
            population = row[population_column]
            
            if pd.isna(population) or population <= 0:
                continue
            
            # Get point coordinates
            if hasattr(row.geometry, 'x') and hasattr(row.geometry, 'y'):
                x, y = row.geometry.x, row.geometry.y
            else:
                # Handle non-point geometries by using centroid
                centroid = row.geometry.centroid
                x, y = centroid.x, centroid.y
            
            population_points.append({
                'x': x,
                'y': y,
                'population': population,
                'original_index': idx
            })
            
            total_input_population += population
            valid_points_count += 1
        
        if not population_points:
            raise ValueError("No valid population points found")
        
        # Calculate weighted centroid
        centroid_x, centroid_y = PopulationWeightedCalculator.calculate_weighted_centroid(population_points)
        
        # Create result point
        centroid_point = Point(centroid_x, centroid_y)
        
        # Calculate quality metrics
        quality_metrics = PopulationWeightedCalculator._calculate_quality_metrics(
            population_points, centroid_point, boundary_polygon
        )
        
        return {
            'centroid': centroid_point,
            'centroid_x': centroid_x,
            'centroid_y': centroid_y,
            'total_population': total_input_population,
            'valid_points_count': valid_points_count,
            'input_points_count': len(working_gdf),
            'quality_metrics': quality_metrics,
            'calculation_method': 'population_weighted_mathematical'
        }
    
    @staticmethod
    def calculate_from_census_sections(sections_gdf: gpd.GeoDataFrame,
                                     municipality_boundary: Polygon,
                                     population_column: str = 'population') -> Dict[str, Any]:
        """
        Calculate population-weighted centroid from census sections within a municipality.
        
        Args:
            sections_gdf: GeoDataFrame with census sections
            municipality_boundary: Municipal boundary polygon
            population_column: Name of population column
            
        Returns:
            Dictionary with centroid and calculation metadata
        """
        # Filter sections within municipality
        sections_within = sections_gdf[sections_gdf.geometry.intersects(municipality_boundary)].copy()
        
        if sections_within.empty:
            raise ValueError("No census sections found within municipality boundary")
        
        # Calculate section centroids as population points
        sections_within['section_centroid'] = sections_within.geometry.centroid
        
        # Create population points from section centroids
        population_points = []
        for idx, row in sections_within.iterrows():
            if pd.isna(row[population_column]) or row[population_column] <= 0:
                continue
                
            centroid = row['section_centroid']
            population_points.append({
                'x': centroid.x,
                'y': centroid.y,
                'population': row[population_column],
                'section_id': idx
            })
        
        if not population_points:
            raise ValueError("No sections with valid population data")
        
        # Calculate weighted centroid
        centroid_x, centroid_y = PopulationWeightedCalculator.calculate_weighted_centroid(population_points)
        centroid_point = Point(centroid_x, centroid_y)
        
        # Calculate quality metrics
        quality_metrics = PopulationWeightedCalculator._calculate_quality_metrics(
            population_points, centroid_point, municipality_boundary
        )
        
        return {
            'centroid': centroid_point,
            'centroid_x': centroid_x,
            'centroid_y': centroid_y,
            'total_population': sum(p['population'] for p in population_points),
            'sections_used': len(population_points),
            'sections_available': len(sections_within),
            'quality_metrics': quality_metrics,
            'calculation_method': 'census_sections_weighted'
        }
    
    @staticmethod
    def _calculate_quality_metrics(population_points: List[Dict[str, Any]], 
                                 centroid: Point,
                                 boundary: Optional[Polygon] = None) -> Dict[str, Any]:
        """
        Calculate quality metrics for the weighted centroid.
        
        Args:
            population_points: List of population points used in calculation
            centroid: Calculated centroid point
            boundary: Optional boundary polygon for validation
            
        Returns:
            Dictionary with quality assessment metrics
        """
        metrics = {}
        
        # Basic validation
        if boundary is not None:
            metrics['centroid_within_boundary'] = boundary.contains(centroid)
            metrics['distance_to_boundary'] = boundary.boundary.distance(centroid)
        else:
            metrics['centroid_within_boundary'] = None
            metrics['distance_to_boundary'] = None
        
        # Population distribution metrics
        populations = [p['population'] for p in population_points]
        metrics['total_population'] = sum(populations)
        metrics['mean_population_per_point'] = np.mean(populations)
        metrics['population_std'] = np.std(populations)
        metrics['population_cv'] = metrics['population_std'] / metrics['mean_population_per_point'] if metrics['mean_population_per_point'] > 0 else 0
        
        # Spatial distribution metrics
        coordinates = [(p['x'], p['y']) for p in population_points]
        x_coords = [c[0] for c in coordinates]
        y_coords = [c[1] for c in coordinates]
        
        metrics['spatial_extent_x'] = max(x_coords) - min(x_coords)
        metrics['spatial_extent_y'] = max(y_coords) - min(y_coords)
        metrics['centroid_x_range'] = (min(x_coords), max(x_coords))
        metrics['centroid_y_range'] = (min(y_coords), max(y_coords))
        
        # Distance from geometric centroid of points
        geometric_centroid_x = np.mean(x_coords)
        geometric_centroid_y = np.mean(y_coords)
        geometric_centroid = Point(geometric_centroid_x, geometric_centroid_y)
        
        metrics['distance_from_geometric_centroid'] = centroid.distance(geometric_centroid)
        metrics['population_bias_effect'] = metrics['distance_from_geometric_centroid']
        
        # Quality assessment
        if boundary is not None and not metrics['centroid_within_boundary']:
            if metrics['distance_to_boundary'] > 1000:  # > 1km outside
                metrics['quality'] = 'poor'
            elif metrics['distance_to_boundary'] > 100:  # > 100m outside
                metrics['quality'] = 'acceptable'
            else:
                metrics['quality'] = 'good'
        else:
            # Assess based on population distribution
            if metrics['population_cv'] < 0.5:  # Low variability
                metrics['quality'] = 'excellent'
            elif metrics['population_cv'] < 1.0:
                metrics['quality'] = 'good'
            else:
                metrics['quality'] = 'acceptable'
        
        return metrics
    
    @staticmethod
    def compare_with_geometric_centroid(population_points: List[Dict[str, Any]], 
                                      boundary: Optional[Polygon] = None) -> Dict[str, Any]:
        """
        Compare population-weighted centroid with geometric centroid.
        
        Args:
            population_points: List of population points
            boundary: Optional boundary polygon
            
        Returns:
            Dictionary with comparison metrics
        """
        # Calculate population-weighted centroid
        pop_weighted = PopulationWeightedCalculator.calculate_weighted_centroid(population_points)
        pop_weighted_point = Point(pop_weighted[0], pop_weighted[1])
        
        # Calculate geometric centroid of points
        coordinates = [(p['x'], p['y']) for p in population_points]
        geometric_x = np.mean([c[0] for c in coordinates])
        geometric_y = np.mean([c[1] for c in coordinates])
        geometric_point = Point(geometric_x, geometric_y)
        
        # Calculate boundary geometric centroid if available
        boundary_geometric = None
        if boundary is not None:
            boundary_geometric = boundary.centroid
        
        comparison = {
            'population_weighted_centroid': pop_weighted_point,
            'geometric_centroid_of_points': geometric_point,
            'boundary_geometric_centroid': boundary_geometric,
            'distance_pop_vs_point_geometric': pop_weighted_point.distance(geometric_point),
            'population_effect_magnitude': pop_weighted_point.distance(geometric_point)
        }
        
        if boundary_geometric is not None:
            comparison['distance_pop_vs_boundary_geometric'] = pop_weighted_point.distance(boundary_geometric)
            comparison['distance_point_vs_boundary_geometric'] = geometric_point.distance(boundary_geometric)
        
        # Assess population bias direction
        dx = pop_weighted[0] - geometric_x
        dy = pop_weighted[1] - geometric_y
        
        comparison['population_bias_direction'] = {
            'dx': dx,
            'dy': dy,
            'magnitude': np.sqrt(dx**2 + dy**2),
            'angle_degrees': np.degrees(np.arctan2(dy, dx))
        }
        
        return comparison
