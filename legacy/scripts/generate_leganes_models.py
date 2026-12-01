#!/usr/bin/env python3
"""
Generate all model results for Leganés municipality as checkpoint validation.
Creates result_leganes directories for each model with complete outputs.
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
from dataclasses import dataclass
from typing import List

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class PopulationNode:
    x: float
    y: float
    population: float
    land_use: str = 'mixed'

def load_leganes_parcels():
    """Load parcel data for Leganés from shapefile."""
    municipality_code = '074'
    shapefile_dir = f'Raw-data/28_UA_17012025_SHP/28074uA 28129 LEGANES'
    parcela_zip = f'{shapefile_dir}/28074uA_28129_18012025_PARCELA.ZIP'
    
    if not os.path.exists(parcela_zip):
        raise FileNotFoundError(f"Parcela ZIP not found: {parcela_zip}")
    
    # Extract and load shapefile
    with tempfile.TemporaryDirectory() as temp_dir:
        with zipfile.ZipFile(parcela_zip, 'r') as zip_ref:
            zip_ref.extractall(temp_dir)
        
        # Find the shapefile (look for PARCELA.SHP specifically)
        shp_file = Path(temp_dir) / 'PARCELA.SHP'
        if not shp_file.exists():
            # Try lowercase
            shp_file = Path(temp_dir) / 'parcela.shp'
            if not shp_file.exists():
                raise FileNotFoundError("PARCELA.SHP not found in ZIP")
        
        parcels_gdf = gpd.read_file(shp_file)
        parcels_gdf = parcels_gdf.to_crs('EPSG:25830')
        
        logger.info(f"Loaded {len(parcels_gdf)} parcels for Leganés")
        return parcels_gdf

def create_population_nodes(parcels_gdf, total_population):
    """Create population nodes from parcel centroids."""
    nodes = []
    population_per_parcel = total_population / len(parcels_gdf)
    
    for idx, parcel in parcels_gdf.iterrows():
        centroid = parcel.geometry.centroid
        node = PopulationNode(
            x=float(centroid.x),
            y=float(centroid.y),
            population=population_per_parcel,
            land_use='mixed'
        )
        nodes.append(node)
    
    return nodes

def generate_dasymetric_model():
    """Generate parcel-based dasymetric model results for Leganés."""
    from src.data_processing.models.dasymetric.parcel_based_dasymetric import ParcelBasedDasymetricModel, ParcelBasedDasymetricConfig
    
    logger.info("=== Generating Parcel-Based Dasymetric Model for Leganés ===")
    
    # Create result directory
    result_dir = Path('src/data_processing/models/dasymetric/result_leganes')
    result_dir.mkdir(exist_ok=True)
    
    # Define paths for Leganés data
    municipality_code = '074'
    municipality_name = 'Leganés'
    population = 188685
    
    # Paths to CAT and PARCELA files for Leganés
    base_path = Path('Raw-data')
    rural_cat_path = base_path / '28_R_17012025_CAT_descomprimidos' / f'28{municipality_code}R_17012025.CAT'
    urban_cat_path = base_path / '28_U_17012025_CAT_descomprimidos' / f'28{municipality_code}U_17012025.CAT'
    
    # Find PARCELA shapefile for Leganés
    parcela_dir = base_path / '28_UA_17012025_SHP' / f'28{municipality_code}uA 28129 LEGANES'
    parcela_files = list(parcela_dir.glob('PARCELA.shp'))
    if parcela_files:
        parcela_path = parcela_files[0]
    else:
        raise FileNotFoundError(f"No PARCELA shapefile found in {parcela_dir}")
    
    logger.info(f"Using CAT files: {rural_cat_path}, {urban_cat_path}")
    logger.info(f"Using PARCELA file: {parcela_path}")
    
    # Configure parcel-based dasymetric model
    config = ParcelBasedDasymetricConfig(
        municipality_code=municipality_code,
        expected_population=population,
        target_crs="EPSG:25830",
        export_formats=['csv', 'geojson', 'summary']
    )
    
    # Run parcel-based dasymetric model
    model = ParcelBasedDasymetricModel(config)
    result = model.run_complete_model(
        rural_cat_path=str(rural_cat_path),
        urban_cat_path=str(urban_cat_path),
        parcela_path=str(parcela_path)
    )
    
    # Export results
    exported_files = model.export_results(result, str(result_dir))
    
    logger.info(f"Parcel-based dasymetric model completed for Leganés")
    logger.info(f"Results saved to: {result_dir}")
    logger.info(f"Generated {len(result.nodes)} nodes")
    logger.info(f"Total population distributed: {sum(node.population for node in result.nodes):,}")
    logger.info(f"Exported files: {list(exported_files.keys())}")
    
    return result

def generate_kmeans_model(parcels_gdf):
    """Generate K-means clustering results for Leganés."""
    from data_processing.models.kmeans.kmeans_model import KMeansModel
    
    logger.info("=== Generating K-means Model for Leganés ===")
    
    # Create result directory
    result_dir = Path('src/data_processing/models/kmeans/result_leganes')
    result_dir.mkdir(exist_ok=True)
    
    # Create population nodes
    population_nodes = create_population_nodes(parcels_gdf, 188685)
    
    # Configure K-means model
    config = {
        'min_k': 3,
        'max_k': 15,
        'random_state': 42,
        'n_init': 10,
        'max_iter': 300
    }
    
    # Run K-means model
    model = KMeansModel(config)
    result = model.run_model(population_nodes, result_dir)
    
    logger.info(f"K-means model completed for Leganés")
    logger.info(f"Results saved to: {result_dir}")
    logger.info(f"Optimal K: {result.optimal_k}")
    logger.info(f"Total clusters: {len(result.clusters)}")
    
    return result

def generate_schac2_model(parcels_gdf):
    """Generate SCHAC2 clustering results for Leganés."""
    from data_processing.models.schac2.schac2_model import SCHAC2Model
    
    logger.info("=== Generating SCHAC2 Model for Leganés ===")
    
    # Create result directory
    result_dir = Path('src/data_processing/models/schac2/result_leganes')
    result_dir.mkdir(exist_ok=True)
    
    # Create population nodes
    population_nodes = create_population_nodes(parcels_gdf, 188685)
    
    # Configure dasymetric model
    config = DasymetricConfig(
        target_crs="EPSG:25830",
        grid_resolution=100.0,
        weighting_method="expert_knowledge",
        export_formats=['geotiff', 'summary', 'nodes_csv']
    )
    
    # Run SCHAC2 model
    model = SCHAC2Model(config)
    result = model.run_model(population_nodes, result_dir)
    
    logger.info(f"SCHAC2 model completed for Leganés")
    logger.info(f"Results saved to: {result_dir}")
    logger.info(f"Final clusters: {result.final_clusters}")
    logger.info(f"Reduction ratio: {result.reduction_ratio:.4f}")
    
    return result

def main():
    """Generate all models for Leganés municipality."""
    try:
        logger.info("Starting model generation for Leganés municipality")
        
        # Generate dasymetric model
        dasymetric_result = generate_dasymetric_model()
        parcels_gdf = load_leganes_parcels()
        
        # Generate K-means model
        kmeans_result = generate_kmeans_model(parcels_gdf)
        
        # Generate SCHAC2 model
        schac2_result = generate_schac2_model(parcels_gdf)
        
        logger.info("=== CHECKPOINT VALIDATION COMPLETE ===")
        logger.info("All models successfully generated for Leganés:")
        logger.info(f"  • Dasymetric: {dasymetric_result.population_surface.population_grid.sum():.0f} population redistributed")
        logger.info(f"  • K-means: {kmeans_result.optimal_k} optimal clusters")
        logger.info(f"  • SCHAC2: {schac2_result.final_clusters} final clusters")
        logger.info("")
        logger.info("Result directories created:")
        logger.info("  • src/data_processing/models/dasymetric/result_leganes/")
        logger.info("  • src/data_processing/models/kmeans/result_leganes/")
        logger.info("  • src/data_processing/models/schac2/result_leganes/")
        
        return True
        
    except Exception as e:
        logger.error(f"Error generating models for Leganés: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)
