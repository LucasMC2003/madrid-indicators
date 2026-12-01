"""
Data Validation Module - Phase 0

Validates availability and quality of model outputs and POI data required
for the evaluation framework before processing begins.
"""

import os
import json
import logging
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass

import pandas as pd
import geopandas as gpd
from shapely.geometry import Point, Polygon


@dataclass
class ValidationResult:
    """Results of data validation process"""
    is_valid: bool
    errors: List[str]
    warnings: List[str]
    metadata: Dict[str, Any]


@dataclass
class ModelFiles:
    """Container for model output files"""
    csv_path: Optional[str] = None
    geojson_path: Optional[str] = None
    summary_path: Optional[str] = None
    
    @property
    def has_required_files(self) -> bool:
        return self.csv_path is not None and self.geojson_path is not None


class ModelDataValidator:
    """
    Validates spatial population distribution model outputs for evaluation framework.
    
    Ensures required files exist, spatial alignment, CRS consistency, and data quality.
    """
    
    def __init__(self, target_crs: str = "EPSG:25830"):
        self.target_crs = target_crs
        self.logger = logging.getLogger(__name__)
    
    def validate_municipality_models(self, municipality_name: str, 
                                   results_dir: Optional[str] = None) -> ValidationResult:
        """
        Validate all available models for a municipality.
        
        Args:
            municipality_name: Name of municipality to validate
            results_dir: Optional custom results directory path
            
        Returns:
            ValidationResult with validation status and details
        """
        errors = []
        warnings = []
        metadata = {}
        
        # Determine results directory
        if results_dir is None:
            results_dir = f"results_{municipality_name}"
        
        if not os.path.exists(results_dir):
            errors.append(f"Results directory not found: {results_dir}")
            return ValidationResult(False, errors, warnings, metadata)
        
        # Discover available models
        available_models = self._discover_models(results_dir)
        metadata['available_models'] = list(available_models.keys())
        
        if not available_models:
            errors.append(f"No model outputs found in {results_dir}")
            return ValidationResult(False, errors, warnings, metadata)
        
        # Validate dasymetric model (mandatory)
        if 'dasymetric' not in available_models:
            errors.append("Dasymetric model output is mandatory but not found")
            return ValidationResult(False, errors, warnings, metadata)
        
        # Validate each model
        model_validations = {}
        reference_bounds = None
        
        for model_name, files in available_models.items():
            model_result = self._validate_single_model(model_name, files)
            model_validations[model_name] = model_result
            
            if not model_result.is_valid:
                errors.extend([f"{model_name}: {err}" for err in model_result.errors])
            
            warnings.extend([f"{model_name}: {warn}" for warn in model_result.warnings])
            
            # Use dasymetric as spatial reference
            if model_name == 'dasymetric' and model_result.is_valid:
                reference_bounds = model_result.metadata.get('bounds')
        
        # Validate spatial alignment between models
        if len(available_models) > 1 and reference_bounds:
            alignment_result = self._validate_spatial_alignment(
                available_models, reference_bounds
            )
            if not alignment_result.is_valid:
                errors.extend(alignment_result.errors)
            warnings.extend(alignment_result.warnings)
        
        metadata['model_validations'] = {k: v.metadata for k, v in model_validations.items()}
        metadata['available_models'] = available_models
        metadata['spatial_reference'] = reference_bounds
        
        is_valid = len(errors) == 0
        return ValidationResult(is_valid, errors, warnings, metadata)
    
    def _discover_models(self, results_dir: str) -> Dict[str, ModelFiles]:
        """Discover available model outputs in results directory"""
        available_models = {}
        
        # Common file patterns for each model type
        model_patterns = {
            'dasymetric': {
                'csv': ['dasymetric_nodes.csv'],
                'geojson': ['dasymetric_nodes.geojson'],
                'summary': ['*dasymetric_summary.json']
            },
            'kmeans': {
                'csv': ['kmeans_clusters.csv'],
                'geojson': ['kmeans_clusters.geojson'], 
                'summary': ['*kmeans_summary.json']
            },
            'schac2': {
                'csv': ['schac2_population_nodes.csv'],
                'geojson': ['schac2_population_nodes.geojson'],
                'summary': ['*schac2_summary.json']
            }
        }
        
        results_path = Path(results_dir)
        
        for model_name, patterns in model_patterns.items():
            files = ModelFiles()
            
            # Find CSV file
            for pattern in patterns['csv']:
                matches = list(results_path.glob(pattern))
                if matches:
                    files.csv_path = str(matches[0])
                    break
            
            # Find GeoJSON file
            for pattern in patterns['geojson']:
                matches = list(results_path.glob(pattern))
                if matches:
                    files.geojson_path = str(matches[0])
                    break
            
            # Find summary file
            for pattern in patterns['summary']:
                matches = list(results_path.glob(pattern))
                if matches:
                    files.summary_path = str(matches[0])
                    break
            
            if files.has_required_files:
                available_models[model_name] = files
        
        return available_models
    
    def _validate_single_model(self, model_name: str, files: ModelFiles) -> ValidationResult:
        """Validate a single model's output files"""
        errors = []
        warnings = []
        metadata = {'model_name': model_name}
        
        try:
            # Load and validate CSV data
            if files.csv_path:
                df = pd.read_csv(files.csv_path)
                csv_validation = self._validate_csv_data(df, model_name)
                errors.extend(csv_validation['errors'])
                warnings.extend(csv_validation['warnings'])
                metadata.update(csv_validation['metadata'])
            
            # Load and validate GeoJSON data
            if files.geojson_path:
                gdf = gpd.read_file(files.geojson_path)
                geojson_validation = self._validate_geojson_data(gdf, model_name)
                errors.extend(geojson_validation['errors'])
                warnings.extend(geojson_validation['warnings'])
                metadata.update(geojson_validation['metadata'])
            
            # Load summary if available
            if files.summary_path:
                with open(files.summary_path, 'r') as f:
                    summary = json.load(f)
                metadata['summary'] = summary
        
        except Exception as e:
            errors.append(f"Error loading {model_name} files: {str(e)}")
        
        is_valid = len(errors) == 0
        return ValidationResult(is_valid, errors, warnings, metadata)
    
    def _validate_csv_data(self, df: pd.DataFrame, model_name: str) -> Dict:
        """Validate CSV data structure and content"""
        errors = []
        warnings = []
        metadata = {}
        
        # Check required columns based on model type
        required_columns = {
            'dasymetric': ['node_id', 'population', 'nucleus_x', 'nucleus_y'],
            'kmeans': ['node_id', 'population', 'nucleus_x', 'nucleus_y', 'cluster_id'],
            'schac2': ['node_id', 'population', 'nucleus_x', 'nucleus_y', 'cluster']
        }
        
        if model_name in required_columns:
            missing_cols = set(required_columns[model_name]) - set(df.columns)
            if missing_cols:
                errors.append(f"Missing required columns: {missing_cols}")
        
        # Validate data quality
        if 'population' in df.columns:
            total_pop = df['population'].sum()
            zero_pop_count = (df['population'] == 0).sum()
            negative_pop_count = (df['population'] < 0).sum()
            
            metadata['total_population'] = total_pop
            metadata['zero_population_nodes'] = int(zero_pop_count)
            metadata['negative_population_nodes'] = int(negative_pop_count)
            
            if negative_pop_count > 0:
                errors.append(f"Found {negative_pop_count} nodes with negative population")
            
            if zero_pop_count > len(df) * 0.8:
                warnings.append(f"High proportion of zero-population nodes: {zero_pop_count}/{len(df)}")
        
        # Validate coordinates
        if 'nucleus_x' in df.columns and 'nucleus_y' in df.columns:
            null_coords = df[['nucleus_x', 'nucleus_y']].isnull().any(axis=1).sum()
            if null_coords > 0:
                errors.append(f"Found {null_coords} nodes with null coordinates")
            
            # Check coordinate ranges (EPSG:25830 typical ranges)
            x_range = (df['nucleus_x'].min(), df['nucleus_x'].max())
            y_range = (df['nucleus_y'].min(), df['nucleus_y'].max())
            
            if not (200000 <= x_range[0] <= 800000) or not (200000 <= x_range[1] <= 800000):
                warnings.append(f"X coordinates outside typical EPSG:25830 range: {x_range}")
            
            if not (4000000 <= y_range[0] <= 5000000) or not (4000000 <= y_range[1] <= 5000000):
                warnings.append(f"Y coordinates outside typical EPSG:25830 range: {y_range}")
            
            metadata['coordinate_ranges'] = {'x': x_range, 'y': y_range}
        
        metadata['node_count'] = len(df)
        
        return {'errors': errors, 'warnings': warnings, 'metadata': metadata}
    
    def _validate_geojson_data(self, gdf: gpd.GeoDataFrame, model_name: str) -> Dict:
        """Validate GeoJSON spatial data"""
        errors = []
        warnings = []
        metadata = {}
        
        # Check CRS
        if gdf.crs is None:
            errors.append("GeoDataFrame has no CRS defined")
        elif gdf.crs.to_string() != self.target_crs:
            warnings.append(f"CRS mismatch: expected {self.target_crs}, got {gdf.crs}")
        
        # Check geometry validity
        invalid_geoms = ~gdf.geometry.is_valid
        if invalid_geoms.any():
            errors.append(f"Found {invalid_geoms.sum()} invalid geometries")
        
        # Check for null geometries
        null_geoms = gdf.geometry.isnull()
        if null_geoms.any():
            errors.append(f"Found {null_geoms.sum()} null geometries")
        
        # Calculate bounds
        if not gdf.empty and gdf.geometry.notna().any():
            bounds = gdf.total_bounds
            metadata['bounds'] = {
                'minx': bounds[0], 'miny': bounds[1],
                'maxx': bounds[2], 'maxy': bounds[3]
            }
            metadata['area_km2'] = gdf.geometry.area.sum() / 1_000_000
        
        metadata['geometry_count'] = len(gdf)
        metadata['crs'] = str(gdf.crs) if gdf.crs else None
        
        return {'errors': errors, 'warnings': warnings, 'metadata': metadata}
    
    def _validate_spatial_alignment(self, models: Dict[str, ModelFiles], 
                                   reference_bounds: Dict) -> ValidationResult:
        """Validate spatial alignment between models"""
        errors = []
        warnings = []
        metadata = {}
        
        tolerance = 1000  # 1km tolerance for bounds comparison
        
        for model_name, files in models.items():
            if model_name == 'dasymetric':  # Skip reference model
                continue
            
            try:
                gdf = gpd.read_file(files.geojson_path)
                if gdf.empty:
                    continue
                
                bounds = gdf.total_bounds
                model_bounds = {
                    'minx': bounds[0], 'miny': bounds[1],
                    'maxx': bounds[2], 'maxy': bounds[3]
                }
                
                # Check bounds overlap
                x_overlap = (model_bounds['minx'] <= reference_bounds['maxx'] + tolerance and
                           model_bounds['maxx'] >= reference_bounds['minx'] - tolerance)
                y_overlap = (model_bounds['miny'] <= reference_bounds['maxy'] + tolerance and
                           model_bounds['maxy'] >= reference_bounds['miny'] - tolerance)
                
                if not (x_overlap and y_overlap):
                    errors.append(f"{model_name} spatial bounds do not overlap with reference")
                
                # Calculate overlap percentage
                ref_area = ((reference_bounds['maxx'] - reference_bounds['minx']) * 
                           (reference_bounds['maxy'] - reference_bounds['miny']))
                model_area = ((model_bounds['maxx'] - model_bounds['minx']) * 
                             (model_bounds['maxy'] - model_bounds['miny']))
                
                overlap_ratio = min(ref_area, model_area) / max(ref_area, model_area)
                metadata[f'{model_name}_overlap_ratio'] = overlap_ratio
                
                if overlap_ratio < 0.8:
                    warnings.append(f"{model_name} has low spatial overlap with reference: {overlap_ratio:.2%}")
            
            except Exception as e:
                errors.append(f"Error validating {model_name} spatial alignment: {str(e)}")
        
        is_valid = len(errors) == 0
        return ValidationResult(is_valid, errors, warnings, metadata)


class POIDataValidator:
    """
    Validates Point of Interest data for proximity indicator calculation.
    
    Ensures pharmacies and schools data is available and has adequate coverage.
    """
    
    def __init__(self, target_crs: str = "EPSG:25830"):
        self.target_crs = target_crs
        self.logger = logging.getLogger(__name__)
    
    def validate_poi_data(self, municipality_bounds: Polygon, 
                         pharmacies_data: Optional[gpd.GeoDataFrame] = None,
                         schools_data: Optional[gpd.GeoDataFrame] = None) -> ValidationResult:
        """
        Validate POI data availability and coverage for a municipality.
        
        Args:
            municipality_bounds: Polygon defining municipality boundaries
            pharmacies_data: Optional pharmacies GeoDataFrame
            schools_data: Optional schools GeoDataFrame
            
        Returns:
            ValidationResult with validation status and details
        """
        errors = []
        warnings = []
        metadata = {}
        
        # Calculate municipality area
        municipality_area_km2 = municipality_bounds.area / 1_000_000
        metadata['municipality_area_km2'] = municipality_area_km2
        
        # Validate pharmacies
        if pharmacies_data is not None:
            pharmacy_result = self._validate_poi_dataset(
                pharmacies_data, municipality_bounds, 'pharmacies'
            )
            errors.extend(pharmacy_result['errors'])
            warnings.extend(pharmacy_result['warnings'])
            metadata['pharmacies'] = pharmacy_result['metadata']
        else:
            warnings.append("No pharmacies data provided")
        
        # Validate schools
        if schools_data is not None:
            school_result = self._validate_poi_dataset(
                schools_data, municipality_bounds, 'schools'
            )
            errors.extend(school_result['errors'])
            warnings.extend(school_result['warnings'])
            metadata['schools'] = school_result['metadata']
        else:
            warnings.append("No schools data provided")
        
        # Check minimum coverage requirements
        min_density_per_km2 = 0.2  # Minimum 1 facility per 5km²
        
        if pharmacies_data is not None:
            pharmacy_count = metadata.get('pharmacies', {}).get('count_in_bounds', 0)
            pharmacy_density = pharmacy_count / municipality_area_km2
            
            if pharmacy_density < min_density_per_km2:
                warnings.append(
                    f"Low pharmacy density: {pharmacy_density:.3f}/km² "
                    f"(minimum recommended: {min_density_per_km2}/km²)"
                )
        
        if schools_data is not None:
            school_count = metadata.get('schools', {}).get('count_in_bounds', 0)
            school_density = school_count / municipality_area_km2
            
            if school_density < min_density_per_km2:
                warnings.append(
                    f"Low school density: {school_density:.3f}/km² "
                    f"(minimum recommended: {min_density_per_km2}/km²)"
                )
        
        # Require at least one POI dataset
        if pharmacies_data is None and schools_data is None:
            errors.append("At least one POI dataset (pharmacies or schools) is required")
        
        is_valid = len(errors) == 0
        return ValidationResult(is_valid, errors, warnings, metadata)
    
    def _validate_poi_dataset(self, poi_data: gpd.GeoDataFrame, 
                             municipality_bounds: Polygon, 
                             poi_type: str) -> Dict:
        """Validate a single POI dataset"""
        errors = []
        warnings = []
        metadata = {'poi_type': poi_type}
        
        # Check basic data structure
        if poi_data.empty:
            errors.append(f"{poi_type} dataset is empty")
            return {'errors': errors, 'warnings': warnings, 'metadata': metadata}
        
        # Check CRS
        if poi_data.crs is None:
            errors.append(f"{poi_type} dataset has no CRS defined")
        elif poi_data.crs.to_string() != self.target_crs:
            warnings.append(f"{poi_type} CRS mismatch: expected {self.target_crs}, got {poi_data.crs}")
        
        # Check geometry validity
        invalid_geoms = ~poi_data.geometry.is_valid
        if invalid_geoms.any():
            errors.append(f"{poi_type}: Found {invalid_geoms.sum()} invalid geometries")
        
        null_geoms = poi_data.geometry.isnull()
        if null_geoms.any():
            errors.append(f"{poi_type}: Found {null_geoms.sum()} null geometries")
        
        # Check geometry types (should be Points)
        non_point_geoms = ~poi_data.geometry.apply(lambda g: isinstance(g, Point) if g is not None else False)
        if non_point_geoms.any():
            warnings.append(f"{poi_type}: Found {non_point_geoms.sum()} non-Point geometries")
        
        # Check coverage within municipality bounds
        valid_geoms = poi_data[poi_data.geometry.is_valid & poi_data.geometry.notna()]
        if not valid_geoms.empty:
            within_bounds = valid_geoms.geometry.within(municipality_bounds)
            count_in_bounds = within_bounds.sum()
            count_total = len(valid_geoms)
            
            metadata['count_total'] = count_total
            metadata['count_in_bounds'] = int(count_in_bounds)
            metadata['coverage_ratio'] = count_in_bounds / count_total if count_total > 0 else 0
            
            if count_in_bounds == 0:
                errors.append(f"No {poi_type} found within municipality bounds")
            elif count_in_bounds < 3:
                warnings.append(f"Very few {poi_type} within bounds: {count_in_bounds}")
        
        return {'errors': errors, 'warnings': warnings, 'metadata': metadata}
