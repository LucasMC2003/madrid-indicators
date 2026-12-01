#!/usr/bin/env python3
"""
Detailed debug of population redistribution algorithm.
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
    
    with tempfile.TemporaryDirectory() as temp_dir:
        with zipfile.ZipFile(parcela_zip, 'r') as zip_ref:
            zip_ref.extractall(temp_dir)
        
        shp_file = Path(temp_dir) / 'PARCELA.SHP'
        parcels_gdf = gpd.read_file(shp_file)
        parcels_gdf = parcels_gdf.to_crs('EPSG:25830')
        
        return parcels_gdf

def debug_redistribution_step_by_step():
    """Debug the redistribution algorithm step by step."""
    from data_processing.models.dasymetric.data_preparation import DasymetricDataPreparator
    from data_processing.models.dasymetric.population_redistribution import PopulationRedistributor
    
    logger.info("=== DEBUGGING REDISTRIBUTION STEP BY STEP ===")
    
    # Load data
    municipality_code = '074'
    population = 188685
    parcels_gdf = load_leganes_parcels()
    
    # Create population zones
    points = [geom.centroid for geom in parcels_gdf.geometry]
    municipality_geom = MultiPoint(points).convex_hull
    
    population_zones = gpd.GeoDataFrame({
        'municipality_id': [municipality_code],
        'zone_id': [1],  # Use integer zone ID to match raster values
        'population': [population],
        'geometry': [municipality_geom]
    }, crs='EPSG:25830')
    
    parcels_gdf['primary_land_use'] = 'V'
    
    population_data = pd.DataFrame({
        'zone_id': [1],  # Use integer zone ID to match raster values
        'population': [population]
    })
    
    # Prepare data
    preparator = DasymetricDataPreparator()
    prep_result = preparator.prepare_data(
        population_zones=population_zones,
        ancillary_data=parcels_gdf,
        grid_resolution=100.0,
        zone_id_column='zone_id',
        land_use_column='primary_land_use'
    )
    
    logger.info(f"Zone raster shape: {prep_result.zone_raster.shape}")
    logger.info(f"Zone raster unique values: {np.unique(prep_result.zone_raster)}")
    logger.info(f"Zone raster non-zero count: {np.count_nonzero(prep_result.zone_raster)}")
    
    logger.info(f"Ancillary raster shape: {prep_result.ancillary_raster.shape}")
    logger.info(f"Ancillary raster unique values: {np.unique(prep_result.ancillary_raster)}")
    
    # Count land use distribution
    unique_land_uses, counts = np.unique(prep_result.ancillary_raster, return_counts=True)
    for land_use, count in zip(unique_land_uses, counts):
        logger.info(f"Land use '{land_use}': {count} cells")
    
    # Debug population data
    logger.info(f"Population data: {population_data}")
    
    # Class weights
    class_weights = {'V': 10.0, 'M': 0.0}
    logger.info(f"Class weights: {class_weights}")
    
    # Run redistribution with detailed debugging
    redistributor = PopulationRedistributor()
    
    # Manual step-by-step redistribution
    zone_raster = prep_result.zone_raster
    ancillary_raster = prep_result.ancillary_raster
    
    logger.info("\n=== MANUAL REDISTRIBUTION DEBUG ===")
    
    # Get unique zones
    unique_zones = np.unique(prep_result.zone_raster[prep_result.zone_raster > 0])
    logger.info(f"Unique zones in raster: {unique_zones}")
    logger.info(f"Zone data types: {[type(z) for z in unique_zones]}")
    
    # Create population lookup
    pop_lookup = population_data.set_index('zone_id')['population'].to_dict()
    logger.info(f"Population lookup: {pop_lookup}")
    logger.info(f"Population lookup key types: {[type(k) for k in pop_lookup.keys()]}")
    
    # Process each zone manually
    for zone_id in unique_zones:
        logger.info(f"\n--- Processing zone {zone_id} (type: {type(zone_id)}) ---")
        zone_pop = pop_lookup.get(zone_id, 0)
        logger.info(f"Zone population: {zone_pop}")
        
        # Try different key types
        logger.info(f"Lookup with int(zone_id): {pop_lookup.get(int(zone_id), 'NOT_FOUND')}")
        logger.info(f"Lookup with str(zone_id): {pop_lookup.get(str(zone_id), 'NOT_FOUND')}")
        
        if zone_pop <= 0:
            logger.warning(f"No population found for zone {zone_id}")
            continue
        
        # Get cells belonging to this zone
        zone_mask = (zone_raster == zone_id)
        zone_cells = np.sum(zone_mask)
        logger.info(f"Zone cells: {zone_cells}")
        
        if zone_cells == 0:
            logger.warning(f"No cells found for zone {zone_id}")
            continue
        
        # Get land use classes within the zone
        zone_land_uses = ancillary_raster[zone_mask]
        unique_classes, class_counts = np.unique(zone_land_uses, return_counts=True)
        
        logger.info(f"Land use classes in zone: {dict(zip(unique_classes, class_counts))}")
        
        # Calculate weighted area
        weighted_area = 0.0
        for land_use, count in zip(unique_classes, class_counts):
            weight = class_weights.get(str(land_use), 0.0)
            weighted_area += count * weight
            logger.info(f"Land use '{land_use}': {count} cells × weight {weight} = {count * weight}")
        
        logger.info(f"Total weighted area: {weighted_area}")
        
        if weighted_area <= 0:
            logger.warning(f"Zero weighted area for zone {zone_id}")
        else:
            logger.info(f"Population density: {zone_pop / weighted_area:.4f} per weighted unit")

def main():
    """Main debug function."""
    debug_redistribution_step_by_step()

if __name__ == "__main__":
    main()
