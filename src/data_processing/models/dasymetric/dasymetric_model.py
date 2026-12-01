#!/usr/bin/env python3
"""
Complete Dasymetric Model Implementation

Orchestrates the 4-step dasymetric algorithm for population redistribution.
"""

import numpy as np
import pandas as pd
import geopandas as gpd
import logging
from typing import Dict, Tuple, Optional, List, Union
from dataclasses import dataclass
from pathlib import Path
import time

from .data_preparation import DasymetricDataPreparator, PreparationResult
from .class_weights import DasymetricClassWeights, WeightingMethod
from .population_redistribution import PopulationRedistributor, RedistributionResult
from .final_surface import PopulationSurfaceGenerator, PopulationSurface

logger = logging.getLogger(__name__)


@dataclass
class DasymetricConfig:
    """Configuration for dasymetric model execution."""
    target_crs: str = "EPSG:25830"
    grid_resolution: float = 100.0  # meters
    weighting_method: str = "expert_knowledge"  # expert_knowledge, construction_area, hybrid
    validate_conservation: bool = True
    conservation_threshold: float = 0.95
    min_export_population: float = 0.1
    sliver_threshold: float = 1000.0  # m²
    export_formats: List[str] = None  # ['geotiff', 'vector', 'summary']
    
    def __post_init__(self):
        if self.export_formats is None:
            self.export_formats = ['geotiff', 'summary', 'nodes_csv']


@dataclass
class DasymetricResult:
    """Complete results from dasymetric model execution."""
    population_surface: PopulationSurface
    preparation_result: PreparationResult
    class_weights: Dict[str, float]
    redistribution_result: RedistributionResult
    processing_time: float
    config: DasymetricConfig
    validation_results: Dict[str, bool]
    municipality_id: Optional[str] = None


class DasymetricModel:
    """
    Complete dasymetric model implementation.
    
    Orchestrates the 4-step algorithm:
    1. Data Preparation and Alignment
    2. Determine Class Densities/Weights  
    3. Population Redistribution
    4. Generate Final Population Surface
    """
    
    def __init__(self, config: Optional[DasymetricConfig] = None):
        """
        Initialize dasymetric model.
        
        Args:
            config: Model configuration
        """
        self.config = config or DasymetricConfig()
        
        # Initialize processors
        self.data_processor = DasymetricDataPreparator(
            target_crs=self.config.target_crs
        )
        
        self.weight_determinator = DasymetricClassWeights()
        
        self.population_redistributor = PopulationRedistributor(
            validate_conservation=self.config.validate_conservation,
            conservation_threshold=self.config.conservation_threshold
        )
        
        self.surface_generator = PopulationSurfaceGenerator(
            target_crs=self.config.target_crs
        )
    
    def run_complete_model(self,
                          population_zones: gpd.GeoDataFrame,
                          ancillary_data: gpd.GeoDataFrame,
                          population_data: pd.DataFrame,
                          study_area_bounds: Optional[Tuple[float, float, float, float]] = None,
                          zone_id_column: str = 'zone_id',
                          population_column: str = 'population',
                          land_use_column: str = 'land_use') -> DasymetricResult:
        """
        Run complete dasymetric model pipeline.
        
        Args:
            population_zones: Source population zones (municipalities, census tracts, etc.)
            ancillary_data: Ancillary data with land use classifications
            population_data: Population counts by zone
            study_area_bounds: Optional bounds to limit processing area
            zone_id_column: Name of zone ID column
            population_column: Name of population column
            land_use_column: Name of land use column in ancillary data
            
        Returns:
            DasymetricResult with complete results
        """
        logger.info("Starting complete dasymetric model execution...")
        start_time = time.time()
        
        try:
            # Step 1: Data Preparation and Alignment
            logger.info("Step 1: Data Preparation and Alignment")
            preparation_result = self.data_processor.prepare_data(
                population_zones=population_zones,
                ancillary_data=ancillary_data,
                grid_resolution=self.config.grid_resolution,
                study_area_bounds=study_area_bounds,
                zone_id_column=zone_id_column,
                land_use_column=land_use_column
            )
            
            # Step 2: Determine Class Densities/Weights
            logger.info("Step 2: Determine Class Densities/Weights")
            class_weights = self.weight_determinator.calculate_weights()
            
            # Step 3: Population Redistribution
            logger.info("Step 3: Population Redistribution")
            redistribution_result = self.population_redistributor.redistribute_population(
                zone_raster=preparation_result.zone_raster,
                ancillary_raster=preparation_result.ancillary_raster,
                population_data=population_data,
                class_weights=class_weights,
                zone_id_column=zone_id_column,
                population_column=population_column
            )
            
            # Step 4: Generate Final Population Surface
            logger.info("Step 4: Generate Final Population Surface")
            
            # Prepare processing parameters for metadata
            processing_parameters = {
                'grid_resolution': self.config.grid_resolution,
                'weighting_method': self.config.weighting_method,
                'target_crs': self.config.target_crs,
                'conservation_threshold': self.config.conservation_threshold,
                'total_zones_processed': len(redistribution_result.zone_statistics),
                'land_use_classes': len(class_weights)
            }
            
            population_surface = self.surface_generator.generate_surface(
                population_grid=redistribution_result.population_grid,
                bounds=preparation_result.grid_bounds,
                resolution=self.config.grid_resolution,
                zone_statistics=redistribution_result.zone_statistics,
                land_use_statistics=None,
                processing_parameters=processing_parameters
            )
            
            # Validate results
            validation_results = self.surface_generator.validate_surface(population_surface)
            
            # Extract municipality ID from population zones
            municipality_id = None
            if 'municipality_id' in population_zones.columns:
                municipality_id = str(population_zones['municipality_id'].iloc[0])
            elif 'zone_id' in population_zones.columns:
                municipality_id = str(population_zones['zone_id'].iloc[0])
            
            # Create complete result
            total_time = time.time() - start_time
            
            result = DasymetricResult(
                population_surface=population_surface,
                preparation_result=preparation_result,
                class_weights=class_weights,
                redistribution_result=redistribution_result,
                processing_time=total_time,
                config=self.config,
                validation_results=validation_results,
                municipality_id=municipality_id
            )
            
            logger.info(f"Dasymetric model completed successfully in {total_time:.2f} seconds")
            logger.info(f"Total population redistributed: {population_surface.metadata.total_population:,.0f}")
            logger.info(f"Conservation ratio: {redistribution_result.conservation_ratio:.4f}")
            
            return result
            
        except Exception as e:
            logger.error(f"Dasymetric model execution failed: {e}")
            raise
    
    def export_results(self, result: DasymetricResult, output_dir: str) -> Dict[str, str]:
        """
        Export dasymetric model results in multiple formats.
        
        Args:
            result: DasymetricResult object
            output_dir: Output directory path
            
        Returns:
            Dictionary mapping format names to output file paths
        """
        logger.info(f"Exporting results to {output_dir}")
        
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        
        exported_files = {}
        
        # Export population surface as GeoTIFF
        if 'geotiff' in self.config.export_formats:
            pop_tiff = output_dir / "population_surface.tif"
            density_tiff = output_dir / "density_surface.tif"
            
            exported_files['population_geotiff'] = self.surface_generator.export_geotiff(
                result.population_surface, str(pop_tiff), 'population'
            )
            exported_files['density_geotiff'] = self.surface_generator.export_geotiff(
                result.population_surface, str(density_tiff), 'density'
            )
        
        # Export vector grid
        if 'vector' in self.config.export_formats:
            vector_path = output_dir / "population_grid.gpkg"
            exported_files['vector_grid'] = self.surface_generator.export_vector_grid(
                result.population_surface, str(vector_path), self.config.min_export_population
            )
        
        # Export summary statistics
        if 'summary' in self.config.export_formats:
            summary_path = output_dir / "model_summary.json"
            exported_files['summary'] = self.surface_generator.export_summary_statistics(
                result.population_surface, str(summary_path)
            )
        
        # Export zone statistics
        zone_stats_path = output_dir / "zone_statistics.csv"
        result.redistribution_result.zone_statistics.to_csv(zone_stats_path, index=False)
        exported_files['zone_statistics'] = str(zone_stats_path)
        
        # Export class weights
        weights_path = output_dir / "class_weights.json"
        import json
        with open(weights_path, 'w') as f:
            json.dump(result.class_weights, f, indent=2)
        exported_files['class_weights'] = str(weights_path)
        
        # Export model configuration
        config_path = output_dir / "model_config.json"
        config_dict = {
            'target_crs': self.config.target_crs,
            'grid_resolution': self.config.grid_resolution,
            'weighting_method': self.config.weighting_method,
            'conservation_threshold': self.config.conservation_threshold,
            'export_formats': self.config.export_formats,
            'processing_time': result.processing_time,
            'validation_passed': result.validation_results['overall_valid']
        }
        with open(config_path, 'w') as f:
            json.dump(config_dict, f, indent=2)
        exported_files['config'] = str(config_path)
        
        # Export Node CSV if requested
        if 'nodes_csv' in self.config.export_formats:
            # Extract municipality ID from result or use default
            municipality_id = getattr(result, 'municipality_id', '074')  # Default to Leganés
            
            # Generate nodes from population surface
            nodes = self.surface_generator.generate_nodes_from_surface(
                result.population_surface, 
                municipality_id=municipality_id,
                min_population=self.config.min_export_population
            )
            
            # Export nodes to CSV
            nodes_csv_path = output_dir / "dasymetric_nodes.csv"
            self.surface_generator.export_nodes_csv(nodes, str(nodes_csv_path))
            exported_files['nodes_csv'] = str(nodes_csv_path)
        
        logger.info(f"Exported {len(exported_files)} result files")
        return exported_files
    
    def get_model_summary(self, result: DasymetricResult) -> Dict:
        """
        Get comprehensive model summary.
        
        Args:
            result: DasymetricResult object
            
        Returns:
            Dictionary with model summary statistics
        """
        summary = {
            'model_info': {
                'processing_time_seconds': result.processing_time,
                'grid_resolution_meters': self.config.grid_resolution,
                'weighting_method': self.config.weighting_method,
                'target_crs': self.config.target_crs,
                'validation_passed': result.validation_results['overall_valid']
            },
            'population_summary': {
                'total_population': result.population_surface.metadata.total_population,
                'max_density_km2': result.population_surface.metadata.max_density,
                'mean_density_km2': result.population_surface.metadata.mean_density,
                'populated_cells': int(np.sum(result.redistribution_result.population_grid > 0)),
                'total_cells': result.redistribution_result.population_grid.size
            },
            'redistribution_summary': self.population_redistributor.get_redistribution_summary(
                result.redistribution_result
            ),
            'data_preparation_summary': {
                'grid_shape': result.preparation_result.zone_raster.shape,
                'grid_bounds': result.preparation_result.grid_bounds,
                'unique_zones': len(np.unique(result.preparation_result.zone_raster[result.preparation_result.zone_raster > 0])),
                'unique_land_uses': len(np.unique(result.preparation_result.ancillary_raster))
            },
            'weight_summary': {
                'total_classes': len(result.class_weights),
                'inhabited_classes': len([w for w in result.class_weights.values() if w > 0]),
                'max_weight': max(result.class_weights.values()) if result.class_weights else 0,
                'min_weight': min(result.class_weights.values()) if result.class_weights else 0
            }
        }
        
        return summary
    
    def run_model_for_municipality(self,
                                 municipality_id: str,
                                 cat_file_path: str,
                                 parcela_shapefile_path: str,
                                 municipality_population: float,
                                 municipality_geometry: gpd.GeoDataFrame) -> DasymetricResult:
        """
        Run dasymetric model for a single municipality using CAT and PARCELA data.
        
        Args:
            municipality_id: Municipality identifier
            cat_file_path: Path to CAT file
            parcela_shapefile_path: Path to PARCELA shapefile
            municipality_population: Total population for the municipality
            municipality_geometry: Municipality boundary geometry
            
        Returns:
            DasymetricResult for the municipality
        """
        logger.info(f"Running dasymetric model for municipality {municipality_id}")
        
        try:
            # Load and parse CAT data
            from ...ingestion.cat_parser_official import parse_cat_file
            cat_data = parse_cat_file(cat_file_path)
            logger.info(f"Parsed {len(cat_data)} parcels from CAT file")
            
            # Load PARCELA shapefile (extract from ZIP if needed)
            import zipfile
            import tempfile
            import os
            
            # Find PARCELA ZIP file in the directory
            parcela_zip_path = None
            if os.path.isdir(parcela_shapefile_path):
                for file in os.listdir(parcela_shapefile_path):
                    if 'PARCELA.ZIP' in file.upper():
                        parcela_zip_path = os.path.join(parcela_shapefile_path, file)
                        break
            
            if not parcela_zip_path or not os.path.exists(parcela_zip_path):
                raise FileNotFoundError(f"PARCELA.ZIP not found in {parcela_shapefile_path}")
            
            # Extract and read shapefile from ZIP
            with tempfile.TemporaryDirectory() as temp_dir:
                with zipfile.ZipFile(parcela_zip_path, 'r') as zip_ref:
                    zip_ref.extractall(temp_dir)
                
                # Find the .shp file (case insensitive)
                shp_file = None
                for file in os.listdir(temp_dir):
                    if file.upper().endswith('.SHP'):
                        shp_file = os.path.join(temp_dir, file)
                        break
                
                if not shp_file:
                    raise FileNotFoundError(f"No .shp file found in {parcela_zip_path}")
                
                parcela_gdf = gpd.read_file(shp_file)
                logger.info(f"Loaded {len(parcela_gdf)} parcels from shapefile")
            
            # Join CAT data with PARCELA geometries
            parcela_gdf['REFCAT'] = parcela_gdf['REFCAT'].str.strip()
            cat_df = pd.DataFrame(cat_data)
            
            # Debug: Check column names
            logger.info(f"CAT DataFrame columns: {list(cat_df.columns)}")
            logger.info(f"PARCELA DataFrame columns: {list(parcela_gdf.columns)}")
            
            # Find the correct column name for cadastral reference
            refcat_col = None
            for col in cat_df.columns:
                if 'refcat' in col.lower() or 'cadastral' in col.lower():
                    refcat_col = col
                    break
            
            if refcat_col is None:
                raise ValueError(f"No cadastral reference column found in CAT data. Available columns: {list(cat_df.columns)}")
            
            # Merge on REFCAT
            merged_parcels = parcela_gdf.merge(
                cat_df, left_on='REFCAT', right_on=refcat_col, how='left'
            )
            
            # Calculate population weights based on land use
            def calculate_population_weight(row):
                """Calculate population weight based on land use and construction area"""
                if pd.isna(row.get('primary_land_use')):
                    return 0.02  # Default agricultural weight
                
                land_use = str(row['primary_land_use']).upper()
                construction_area = row.get('total_construction_area_m2', 0) or 0
                
                # Residential areas get higher weights
                if any(code in land_use for code in ['1', '2']):  # Urban/residential
                    if construction_area > 0:
                        return 0.8  # High residential weight
                    else:
                        return 0.3  # Residential land without construction
                # Commercial/industrial
                elif any(code in land_use for code in ['3', '4', '5']):
                    return 0.1  # Low commercial/industrial weight
                # Agricultural/natural
                else:
                    return 0.02  # Very low agricultural weight
            
            merged_parcels['population_weight'] = merged_parcels.apply(calculate_population_weight, axis=1)
            
            logger.info(f"Successfully joined {len(merged_parcels[merged_parcels['population_weight'].notna()])} parcels")
            
            # Create population zones with population data merged
            population_zones = municipality_geometry.copy()
            population_zones['zone_id'] = municipality_id
            population_zones['population'] = municipality_population
            
            # Create separate population data DataFrame for compatibility
            population_data = pd.DataFrame({
                'zone_id': [municipality_id],
                'population': [municipality_population]
            })
            
            # Debug: Check population zones structure
            logger.info(f"Population zones columns: {list(population_zones.columns)}")
            logger.info(f"Population zones data: {population_zones[['zone_id', 'population']].to_dict()}")
            
            # Use merged parcels as ancillary data
            ancillary_data = merged_parcels.copy()
            ancillary_data['land_use'] = 'mixed'  # Simplified for this implementation
            
            # Run complete model
            result = self.run_complete_model(
                population_zones=population_zones,
                ancillary_data=ancillary_data,
                population_data=population_data,
                zone_id_column='zone_id',
                population_column='population',
                land_use_column='population_weight'  # Use population_weight as land_use proxy
            )
            
            return result
            
        except Exception as e:
            logger.error(f"Failed to run model for municipality {municipality_id}: {e}")
            raise


def run_dasymetric_model_simple(population_zones: gpd.GeoDataFrame,
                              ancillary_data: gpd.GeoDataFrame,
                              population_data: pd.DataFrame,
                              output_dir: str,
                              config: Optional[DasymetricConfig] = None) -> DasymetricResult:
    """
    Simplified function to run complete dasymetric model.
    
    Args:
        population_zones: Source population zones
        ancillary_data: Ancillary data with land use
        population_data: Population counts by zone
        output_dir: Output directory for results
        config: Optional model configuration
        
    Returns:
        DasymetricResult object
    """
    model = DasymetricModel(config)
    result = model.run_complete_model(population_zones, ancillary_data, population_data)
    model.export_results(result, output_dir)
    return result


if __name__ == "__main__":
    # Test with synthetic data
    logging.basicConfig(level=logging.INFO)
    
    # This would normally load real data
    logger.info("Dasymetric model implementation completed")
    logger.info("Use run_dasymetric_model_simple() or DasymetricModel class for execution")
