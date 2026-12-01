"""
Data Validator

Validates geospatial data integrity, format, and consistency for the Madrid
Community geospatial data processing engine.
"""

import logging
from typing import Dict, List, Optional, Tuple, Any, Union
import pandas as pd
import geopandas as gpd
from shapely.geometry.base import BaseGeometry
from shapely.geometry import Point, Polygon, MultiPolygon
import numpy as np


logger = logging.getLogger(__name__)


class ValidationResult:
    """Container for validation results."""
    
    def __init__(self, is_valid: bool = True, errors: Optional[List[str]] = None, 
                 warnings: Optional[List[str]] = None):
        self.is_valid = is_valid
        self.errors = errors or []
        self.warnings = warnings or []
        
    def add_error(self, message: str) -> None:
        """Add an error message."""
        self.errors.append(message)
        self.is_valid = False
        
    def add_warning(self, message: str) -> None:
        """Add a warning message."""
        self.warnings.append(message)
        
    def __str__(self) -> str:
        status = "VALID" if self.is_valid else "INVALID"
        return f"ValidationResult: {status} ({len(self.errors)} errors, {len(self.warnings)} warnings)"


class DataValidator:
    """Comprehensive validator for geospatial data."""
    
    def __init__(self, target_crs: str = "EPSG:25830"):
        """Initialize the data validator.
        
        Args:
            target_crs: Expected coordinate reference system
        """
        self.target_crs = target_crs
        
    def validate_geodataframe(self, gdf: gpd.GeoDataFrame, dataset_name: str) -> ValidationResult:
        """Comprehensive validation of a GeoDataFrame.
        
        Args:
            gdf: GeoDataFrame to validate
            dataset_name: Name of the dataset for error reporting
            
        Returns:
            ValidationResult with errors and warnings
        """
        result = ValidationResult()
        
        # Basic structure validation
        self._validate_basic_structure(gdf, dataset_name, result)
        
        # Geometry validation
        self._validate_geometries(gdf, dataset_name, result)
        
        # CRS validation
        self._validate_crs(gdf, dataset_name, result)
        
        # Data quality validation
        self._validate_data_quality(gdf, dataset_name, result)
        
        logger.info(f"Validation completed for {dataset_name}: {result}")
        return result
        
    def validate_municipal_boundaries(self, gdf: gpd.GeoDataFrame) -> ValidationResult:
        """Specialized validation for municipal boundary data.
        
        Args:
            gdf: GeoDataFrame with municipal boundaries
            
        Returns:
            ValidationResult
        """
        result = self.validate_geodataframe(gdf, "municipal_boundaries")
        
        # Municipal-specific validations
        self._validate_municipal_specific(gdf, result)
        
        return result
        
    def validate_population_data(self, gdf: gpd.GeoDataFrame) -> ValidationResult:
        """Specialized validation for population data.
        
        Args:
            gdf: GeoDataFrame with population data
            
        Returns:
            ValidationResult
        """
        result = self.validate_geodataframe(gdf, "population_data")
        
        # Population-specific validations
        self._validate_population_specific(gdf, result)
        
        return result
        
    def validate_data_consistency(
        self, 
        boundaries_gdf: gpd.GeoDataFrame,
        population_gdf: gpd.GeoDataFrame
    ) -> ValidationResult:
        """Validate consistency between boundary and population data.
        
        Args:
            boundaries_gdf: Municipal boundaries GeoDataFrame
            population_gdf: Population data GeoDataFrame
            
        Returns:
            ValidationResult
        """
        result = ValidationResult()
        
        # Check spatial overlap
        self._validate_spatial_consistency(boundaries_gdf, population_gdf, result)
        
        # Check attribute consistency
        self._validate_attribute_consistency(boundaries_gdf, population_gdf, result)
        
        return result
        
    def _validate_basic_structure(
        self, 
        gdf: gpd.GeoDataFrame, 
        dataset_name: str, 
        result: ValidationResult
    ) -> None:
        """Validate basic structure of GeoDataFrame."""
        
        # Check if empty
        if gdf.empty:
            result.add_error(f"{dataset_name}: Dataset is empty")
            return
            
        # Check for geometry column
        if 'geometry' not in gdf.columns:
            result.add_error(f"{dataset_name}: No geometry column found")
            
        # Check for null geometries
        null_geoms = gdf.geometry.isnull().sum()
        if null_geoms > 0:
            result.add_error(f"{dataset_name}: {null_geoms} null geometries found")
            
        # Check for empty geometries
        empty_geoms = gdf.geometry.is_empty.sum()
        if empty_geoms > 0:
            result.add_warning(f"{dataset_name}: {empty_geoms} empty geometries found")
            
    def _validate_geometries(
        self, 
        gdf: gpd.GeoDataFrame, 
        dataset_name: str, 
        result: ValidationResult
    ) -> None:
        """Validate geometry integrity."""
        
        if 'geometry' not in gdf.columns:
            return
            
        # Check for invalid geometries
        invalid_geoms = ~gdf.geometry.is_valid
        invalid_count = invalid_geoms.sum()
        
        if invalid_count > 0:
            result.add_error(f"{dataset_name}: {invalid_count} invalid geometries found")
            
            # Try to identify specific issues
            for idx in gdf[invalid_geoms].index:
                geom = gdf.loc[idx, 'geometry']
                if hasattr(geom, 'is_valid') and not geom.is_valid:
                    reason = getattr(geom, 'is_valid_reason', 'Unknown reason')
                    result.add_warning(f"{dataset_name}: Invalid geometry at index {idx}: {reason}")
                    
        # Check geometry types
        geom_types = gdf.geometry.geom_type.value_counts()
        logger.info(f"{dataset_name} geometry types: {geom_types.to_dict()}")
        
        # Check for mixed geometry types (might be intentional)
        if len(geom_types) > 1:
            result.add_warning(f"{dataset_name}: Mixed geometry types found: {list(geom_types.index)}")
            
    def _validate_crs(
        self, 
        gdf: gpd.GeoDataFrame, 
        dataset_name: str, 
        result: ValidationResult
    ) -> None:
        """Validate coordinate reference system."""
        
        if gdf.crs is None:
            result.add_error(f"{dataset_name}: No CRS defined")
        elif gdf.crs.to_string() != self.target_crs:
            result.add_warning(
                f"{dataset_name}: CRS is {gdf.crs.to_string()}, expected {self.target_crs}"
            )
            
    def _validate_data_quality(
        self, 
        gdf: gpd.GeoDataFrame, 
        dataset_name: str, 
        result: ValidationResult
    ) -> None:
        """Validate data quality issues."""
        
        # Check for duplicate rows
        duplicates = gdf.duplicated().sum()
        if duplicates > 0:
            result.add_warning(f"{dataset_name}: {duplicates} duplicate rows found")
            
        # Check for missing values in non-geometry columns
        non_geom_cols = [col for col in gdf.columns if col != 'geometry']
        for col in non_geom_cols:
            missing_count = gdf[col].isnull().sum()
            if missing_count > 0:
                missing_pct = (missing_count / len(gdf)) * 100
                if missing_pct > 50:
                    result.add_error(f"{dataset_name}: Column '{col}' has {missing_pct:.1f}% missing values")
                elif missing_pct > 10:
                    result.add_warning(f"{dataset_name}: Column '{col}' has {missing_pct:.1f}% missing values")
                    
    def _validate_municipal_specific(self, gdf: gpd.GeoDataFrame, result: ValidationResult) -> None:
        """Municipal boundary specific validations."""
        
        # Check for polygon geometries
        non_polygon_count = sum(
            1 for geom_type in gdf.geometry.geom_type 
            if geom_type not in ['Polygon', 'MultiPolygon']
        )
        
        if non_polygon_count > 0:
            result.add_warning(f"Municipal boundaries: {non_polygon_count} non-polygon geometries found")
            
        # Check for reasonable area sizes (Madrid municipalities should be > 0.1 km²)
        if 'geometry' in gdf.columns:
            areas_km2 = gdf.geometry.area / 1_000_000  # Convert to km²
            small_areas = (areas_km2 < 0.1).sum()
            
            if small_areas > 0:
                result.add_warning(f"Municipal boundaries: {small_areas} municipalities with area < 0.1 km²")
                
            # Check for unreasonably large areas (> 1000 km²)
            large_areas = (areas_km2 > 1000).sum()
            if large_areas > 0:
                result.add_warning(f"Municipal boundaries: {large_areas} municipalities with area > 1000 km²")
                
    def _validate_population_specific(self, gdf: gpd.GeoDataFrame, result: ValidationResult) -> None:
        """Population data specific validations."""
        
        # Look for population-related columns
        pop_columns = [col for col in gdf.columns if any(
            keyword in col.lower() for keyword in ['poblacion', 'population', 'habitantes', 'pop']
        )]
        
        if not pop_columns:
            result.add_warning("Population data: No population columns identified")
            return
            
        for col in pop_columns:
            if gdf[col].dtype in ['object', 'string']:
                result.add_warning(f"Population data: Column '{col}' is not numeric")
                continue
                
            # Check for negative population values
            negative_pop = (gdf[col] < 0).sum()
            if negative_pop > 0:
                result.add_error(f"Population data: {negative_pop} negative values in column '{col}'")
                
            # Check for unreasonably high population values
            max_pop = gdf[col].max()
            if max_pop > 1_000_000:  # More than 1 million inhabitants in one area
                result.add_warning(f"Population data: Very high population value found: {max_pop}")
                
    def _validate_spatial_consistency(
        self, 
        boundaries_gdf: gpd.GeoDataFrame,
        population_gdf: gpd.GeoDataFrame,
        result: ValidationResult
    ) -> None:
        """Validate spatial consistency between datasets."""
        
        if boundaries_gdf.empty or population_gdf.empty:
            result.add_error("Cannot validate spatial consistency: one or both datasets are empty")
            return
            
        # Check CRS consistency
        if boundaries_gdf.crs != population_gdf.crs:
            result.add_warning(
                f"CRS mismatch: boundaries ({boundaries_gdf.crs}) vs population ({population_gdf.crs})"
            )
            
        # Check spatial overlap
        try:
            bounds1 = boundaries_gdf.total_bounds
            bounds2 = population_gdf.total_bounds
            
            # Check if bounding boxes overlap
            if (bounds1[2] < bounds2[0] or bounds2[2] < bounds1[0] or 
                bounds1[3] < bounds2[1] or bounds2[3] < bounds1[1]):
                result.add_error("No spatial overlap between boundary and population data")
                
        except Exception as e:
            result.add_warning(f"Could not validate spatial overlap: {str(e)}")
            
    def _validate_attribute_consistency(
        self, 
        boundaries_gdf: gpd.GeoDataFrame,
        population_gdf: gpd.GeoDataFrame,
        result: ValidationResult
    ) -> None:
        """Validate attribute consistency between datasets."""
        
        # This is a placeholder for more sophisticated attribute matching
        # In practice, you would check for matching municipality IDs, names, etc.
        
        boundary_count = len(boundaries_gdf)
        population_count = len(population_gdf)
        
        if boundary_count != population_count:
            result.add_warning(
                f"Record count mismatch: {boundary_count} boundaries vs {population_count} population records"
            )
            
    def generate_validation_report(self, results: List[Tuple[str, ValidationResult]]) -> Dict[str, Any]:
        """Generate a comprehensive validation report.
        
        Args:
            results: List of (dataset_name, ValidationResult) tuples
            
        Returns:
            Dictionary with validation summary
        """
        report = {
            "total_datasets": len(results),
            "valid_datasets": sum(1 for _, result in results if result.is_valid),
            "total_errors": sum(len(result.errors) for _, result in results),
            "total_warnings": sum(len(result.warnings) for _, result in results),
            "datasets": {}
        }
        
        for dataset_name, result in results:
            report["datasets"][dataset_name] = {
                "is_valid": result.is_valid,
                "errors": result.errors,
                "warnings": result.warnings
            }
            
        return report
