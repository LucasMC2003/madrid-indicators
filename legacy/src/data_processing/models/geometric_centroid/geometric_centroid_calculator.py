#!/usr/bin/env python3
"""
Geometric Centroid Calculator

Implements the mathematical formulation for calculating geometric centroids of polygons
using Green's Theorem. Provides both manual calculation and GeoPandas integration.
"""

import numpy as np
from typing import Tuple, List
from shapely.geometry import Polygon, Point
import geopandas as gpd


class GeometricCentroidCalculator:
    """
    Calculator for geometric centroids using mathematical formulation based on Green's Theorem.
    
    The geometric centroid is the geographic center of a polygon, calculated from vertex
    coordinates using signed area and centroid moment formulas.
    """
    
    @staticmethod
    def calculate_signed_area(vertices: List[Tuple[float, float]]) -> float:
        """
        Calculate the signed area of a polygon using the shoelace formula.
        
        Formula: A = (1/2) * Σ(xi * yi+1 - xi+1 * yi) for i=0 to n-1
        
        Args:
            vertices: List of (x, y) coordinate tuples defining polygon vertices
            
        Returns:
            Signed area of the polygon
        """
        if len(vertices) < 3:
            raise ValueError("Polygon must have at least 3 vertices")
        
        n = len(vertices)
        signed_area = 0.0
        
        for i in range(n):
            j = (i + 1) % n  # Wrap around to close the polygon
            xi, yi = vertices[i]
            xj, yj = vertices[j]
            signed_area += (xi * yj - xj * yi)
        
        return signed_area / 2.0
    
    @staticmethod
    def calculate_centroid_coordinates(vertices: List[Tuple[float, float]]) -> Tuple[float, float]:
        """
        Calculate geometric centroid coordinates using Green's Theorem formulation.
        
        Formulas:
        Cx = (1/6A) * Σ(xi + xi+1)(xi * yi+1 - xi+1 * yi)
        Cy = (1/6A) * Σ(yi + yi+1)(xi * yi+1 - xi+1 * yi)
        
        Args:
            vertices: List of (x, y) coordinate tuples defining polygon vertices
            
        Returns:
            Tuple of (Cx, Cy) centroid coordinates
            
        Raises:
            ValueError: If polygon has degenerate area (area = 0)
        """
        if len(vertices) < 3:
            raise ValueError("Polygon must have at least 3 vertices")
        
        # Calculate signed area
        signed_area = GeometricCentroidCalculator.calculate_signed_area(vertices)
        
        if abs(signed_area) < 1e-10:  # Avoid division by zero for degenerate polygons
            raise ValueError("Polygon has degenerate area (area ≈ 0)")
        
        n = len(vertices)
        cx_sum = 0.0
        cy_sum = 0.0
        
        for i in range(n):
            j = (i + 1) % n  # Wrap around to close the polygon
            xi, yi = vertices[i]
            xj, yj = vertices[j]
            
            cross_product = (xi * yj - xj * yi)
            cx_sum += (xi + xj) * cross_product
            cy_sum += (yi + yj) * cross_product
        
        # Apply the 1/6A factor
        factor = 1.0 / (6.0 * signed_area)
        cx = factor * cx_sum
        cy = factor * cy_sum
        
        return (cx, cy)
    
    @staticmethod
    def calculate_from_polygon(polygon: Polygon) -> Point:
        """
        Calculate geometric centroid from a Shapely Polygon object.
        
        Args:
            polygon: Shapely Polygon geometry
            
        Returns:
            Point geometry representing the centroid
        """
        if not isinstance(polygon, Polygon):
            raise TypeError("Input must be a Shapely Polygon")
        
        if polygon.is_empty:
            raise ValueError("Cannot calculate centroid of empty polygon")
        
        # Extract exterior coordinates (excluding the closing duplicate)
        coords = list(polygon.exterior.coords[:-1])
        
        # Calculate centroid using mathematical formulation
        cx, cy = GeometricCentroidCalculator.calculate_centroid_coordinates(coords)
        
        return Point(cx, cy)
    
    @staticmethod
    def calculate_from_geodataframe(gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
        """
        Calculate geometric centroids for all polygons in a GeoDataFrame.
        
        Args:
            gdf: GeoDataFrame containing polygon geometries
            
        Returns:
            GeoDataFrame with centroid geometries and validation metadata
        """
        if gdf.empty:
            raise ValueError("GeoDataFrame is empty")
        
        results = []
        
        for idx, row in gdf.iterrows():
            try:
                # Calculate centroid using mathematical formulation
                centroid = GeometricCentroidCalculator.calculate_from_polygon(row.geometry)
                
                # Validate centroid is within original polygon
                is_within = row.geometry.contains(centroid)
                
                # Calculate distance to boundary if outside
                distance_to_boundary = 0.0 if is_within else row.geometry.boundary.distance(centroid)
                
                result = {
                    'original_id': idx,
                    'geometry': centroid,
                    'centroid_within_polygon': is_within,
                    'distance_to_boundary_m': distance_to_boundary,
                    'original_area_m2': row.geometry.area,
                    'calculation_method': 'mathematical_formulation'
                }
                
                # Copy original attributes
                for col in gdf.columns:
                    if col != 'geometry':
                        result[col] = row[col]
                
                results.append(result)
                
            except Exception as e:
                # Handle degenerate polygons gracefully
                result = {
                    'original_id': idx,
                    'geometry': None,
                    'centroid_within_polygon': False,
                    'distance_to_boundary_m': np.nan,
                    'original_area_m2': 0.0,
                    'calculation_method': 'failed',
                    'error': str(e)
                }
                
                # Copy original attributes
                for col in gdf.columns:
                    if col != 'geometry':
                        result[col] = row[col]
                
                results.append(result)
        
        # Create result GeoDataFrame
        result_gdf = gpd.GeoDataFrame(results, crs=gdf.crs)
        
        return result_gdf
    
    @staticmethod
    def validate_centroid_quality(polygon: Polygon, centroid: Point) -> dict:
        """
        Validate the quality of a calculated centroid.
        
        Args:
            polygon: Original polygon geometry
            centroid: Calculated centroid point
            
        Returns:
            Dictionary with validation metrics
        """
        validation = {
            'is_within_polygon': polygon.contains(centroid),
            'distance_to_boundary': polygon.boundary.distance(centroid),
            'polygon_area': polygon.area,
            'polygon_is_convex': polygon.convex_hull.area == polygon.area,
            'polygon_compactness': 4 * np.pi * polygon.area / (polygon.length ** 2)
        }
        
        # Quality assessment
        if validation['is_within_polygon']:
            validation['quality'] = 'excellent'
        elif validation['distance_to_boundary'] < 100:  # Within 100m
            validation['quality'] = 'good'
        elif validation['distance_to_boundary'] < 1000:  # Within 1km
            validation['quality'] = 'acceptable'
        else:
            validation['quality'] = 'poor'
        
        return validation
