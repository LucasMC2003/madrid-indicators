#!/usr/bin/env python3
"""
Debug script for dasymetric model issues with Leganés municipality.
Identifies why population redistribution shows 0.
"""

import sys
import os
sys.path.append('src')

import geopandas as gpd
import pandas as pd
import numpy as np
from pathlib import Path
import zipfile
import tempfile
import logging
from shapely.geometry import Point, MultiPoint

# Setup logging
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

def load_leganes_parcels():
    """Load parcel data for Leganés from shapefile."""
    municipality_code = '074'
    shapefile_dir = f'Raw-data/28_UA_17012025_SHP/28074uA 28129 LEGANES'
    parcela_zip = f'{shapefile_dir}/28074uA_28129_18012025_PARCELA.ZIP'
    
    # Extract and load shapefile
    with tempfile.TemporaryDirectory() as temp_dir:
        with zipfile.ZipFile(parcela_zip, 'r') as zip_ref:
            zip_ref.extractall(temp_dir)
        
        shp_file = Path(temp_dir) / 'PARCELA.SHP'
        parcels_gdf = gpd.read_file(shp_file)
        parcels_gdf = parcels_gdf.to_crs('EPSG:25830')
        
        logger.info(f"Loaded {len(parcels_gdf)} parcels for Leganés")
        return parcels_gdf

def debug_dasymetric_inputs():
    """Debug the inputs to the dasymetric model."""
    logger.info("=== DEBUGGING DASYMETRIC MODEL INPUTS ===")
    
    # Load data
    municipality_code = '074'
    population = 188685
    
    parcels_gdf = load_leganes_parcels()
    
    # Debug parcel data
    logger.info(f"Parcels GDF columns: {list(parcels_gdf.columns)}")
    logger.info(f"Parcels GDF CRS: {parcels_gdf.crs}")
    logger.info(f"Parcels bounds: {parcels_gdf.total_bounds}")
    logger.info(f"Sample parcel data:")
    logger.info(parcels_gdf.head())
    
    # Create population zones using convex hull
    points = [geom.centroid for geom in parcels_gdf.geometry]
    municipality_geom = MultiPoint(points).convex_hull
    
    population_zones = gpd.GeoDataFrame({
        'municipality_id': [municipality_code],
        'zone_id': [municipality_code],
        'population': [population],
        'geometry': [municipality_geom]
    }, crs='EPSG:25830')
    
    # Debug population zones
    logger.info(f"Population zones columns: {list(population_zones.columns)}")
    logger.info(f"Population zones CRS: {population_zones.crs}")
    logger.info(f"Population zones bounds: {population_zones.total_bounds}")
    logger.info(f"Population zones data:")
    logger.info(population_zones)
    
    # Add land use information to parcels
    parcels_gdf['primary_land_use'] = 'V'  # Default to residential
    
    # Debug spatial overlap
    logger.info("=== CHECKING SPATIAL OVERLAP ===")
    parcels_within = parcels_gdf[parcels_gdf.geometry.within(municipality_geom)]
    parcels_intersects = parcels_gdf[parcels_gdf.geometry.intersects(municipality_geom)]
    
    logger.info(f"Parcels within population zone: {len(parcels_within)}")
    logger.info(f"Parcels intersecting population zone: {len(parcels_intersects)}")
    
    if len(parcels_within) == 0 and len(parcels_intersects) == 0:
        logger.error("NO SPATIAL OVERLAP between parcels and population zone!")
        logger.info("Parcel bounds vs Population zone bounds:")
        logger.info(f"Parcels: {parcels_gdf.total_bounds}")
        logger.info(f"Pop zone: {population_zones.total_bounds}")
        return None, None
    
    # Create population data DataFrame
    population_data = pd.DataFrame({
        'zone_id': [municipality_code],
        'population': [population]
    })
    
    logger.info(f"Population data:")
    logger.info(population_data)
    
    return parcels_gdf, population_zones, population_data

def debug_dasymetric_step_by_step():
    """Run dasymetric model step by step with debugging."""
    from data_processing.models.dasymetric.dasymetric_model import DasymetricModel
    
    logger.info("=== DEBUGGING DASYMETRIC MODEL STEP BY STEP ===")
    
    # Get inputs
    result = debug_dasymetric_inputs()
    if result is None:
        return False
    
    parcels_gdf, population_zones, population_data = result
    
    # Debug the model inputs before calling
    logger.info("=== MODEL INPUT VALIDATION ===")
    logger.info(f"Ancillary data (parcels) shape: {parcels_gdf.shape}")
    logger.info(f"Population zones shape: {population_zones.shape}")
    logger.info(f"Population data shape: {population_data.shape}")
    
    # Check required columns
    logger.info(f"Parcels has 'primary_land_use': {'primary_land_use' in parcels_gdf.columns}")
    logger.info(f"Population zones has 'zone_id': {'zone_id' in population_zones.columns}")
    logger.info(f"Population zones has 'population': {'population' in population_zones.columns}")
    
    # Check land use values
    if 'primary_land_use' in parcels_gdf.columns:
        land_use_counts = parcels_gdf['primary_land_use'].value_counts()
        logger.info(f"Land use distribution: {land_use_counts.to_dict()}")
    
    # Run the model with detailed logging
    try:
        model = DasymetricModel()
        
        logger.info("=== CALLING DASYMETRIC MODEL ===")
        result = model.run_complete_model(
            population_zones=population_zones,
            ancillary_data=parcels_gdf,
            population_data=population_data,
            zone_id_column='zone_id',
            population_column='population',
            land_use_column='primary_land_use'
        )
        
        logger.info("=== MODEL RESULTS ===")
        logger.info(f"Population surface shape: {result.population_surface.population_grid.shape}")
        logger.info(f"Population surface sum: {result.population_surface.population_grid.sum()}")
        logger.info(f"Population surface max: {result.population_surface.population_grid.max()}")
        logger.info(f"Population surface min: {result.population_surface.population_grid.min()}")
        logger.info(f"Non-zero cells: {np.count_nonzero(result.population_surface.population_grid)}")
        
        # Check if any population was actually distributed
        if result.population_surface.population_grid.sum() == 0:
            logger.error("PROBLEM: No population was redistributed!")
            
            # Debug the intermediate steps
            logger.info("=== DEBUGGING INTERMEDIATE STEPS ===")
            
            # Check class weights
            if hasattr(result, 'class_weights'):
                logger.info(f"Class weights: {result.class_weights}")
            
            return False
        else:
            logger.info("SUCCESS: Population was redistributed correctly")
            return True
            
    except Exception as e:
        logger.error(f"Error running dasymetric model: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    """Main debug function."""
    success = debug_dasymetric_step_by_step()
    
    if success:
        logger.info("✅ Dasymetric model debugging completed successfully")
    else:
        logger.error("❌ Dasymetric model has issues that need to be fixed")
    
    return success

if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)
