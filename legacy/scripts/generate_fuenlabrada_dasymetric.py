#!/usr/bin/env python3
"""
Dasymetric Parcel-Based Population Model for Fuenlabrada Municipality

This script implements a dasymetric population redistribution model for Fuenlabrada,
using parcel-level cadastral data and land use information to generate spatially
distributed population nodes with detailed validation and export functionality.

Municipality: Fuenlabrada (28058)
Population: 192,612 (2021)
Type: Large urban municipality adjacent to Leganés
"""

import logging
import time
import os
import sys
from pathlib import Path
import geopandas as gpd
import pandas as pd
import json

# Add src to path for imports
sys.path.append(str(Path(__file__).parent / 'src'))

from data_processing.models.dasymetric.parcel_based_dasymetric import (
    ParcelBasedDasymetricModel, 
    ParcelBasedDasymetricConfig
)

def setup_logging():
    """Configure logging for the dasymetric model execution."""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler('fuenlabrada_dasymetric.log')
        ]
    )
    return logging.getLogger(__name__)

def load_fuenlabrada_data():
    """Load and prepare data for Fuenlabrada municipality."""
    logger = logging.getLogger(__name__)
    
    # Population zones configuration for Fuenlabrada
    population_zones = gpd.GeoDataFrame({
        'zone_id': [1],
        'municipality_code': ['058'],
        'municipality_name': ['Fuenlabrada'],
        'population': [192612],
        'geometry': [None]  # Will be set from parcels boundary
    })
    
    logger.info(f"Configured population zones for Fuenlabrada: {population_zones['population'].sum()} people")
    return population_zones

def extract_parcels_from_zip(zip_path, target_dir):
    """Extract PARCELA.SHP and related files from municipality ZIP."""
    import zipfile
    import tempfile
    
    logger = logging.getLogger(__name__)
    
    try:
        with zipfile.ZipFile(zip_path, 'r') as zip_ref:
            # List all files in the ZIP
            file_list = zip_ref.namelist()
            logger.info(f"ZIP contains {len(file_list)} files")
            
            # Find PARCELA shapefile components (case-insensitive)
            parcela_files = []
            for file in file_list:
                filename = os.path.basename(file).upper()
                if filename.startswith('PARCELA.') and filename.split('.')[-1] in ['SHP', 'DBF', 'SHX', 'PRJ', 'CPG']:
                    parcela_files.append(file)
            
            if not parcela_files:
                raise FileNotFoundError("No PARCELA shapefile found in ZIP")
            
            logger.info(f"Found PARCELA files: {parcela_files}")
            
            # Extract PARCELA files to target directory
            os.makedirs(target_dir, exist_ok=True)
            for file in parcela_files:
                zip_ref.extract(file, target_dir)
                logger.info(f"Extracted: {file}")
            
            # Return path to the main shapefile
            shp_files = [f for f in parcela_files if f.upper().endswith('.SHP')]
            if shp_files:
                return os.path.join(target_dir, shp_files[0])
            else:
                raise FileNotFoundError("No .SHP file found among PARCELA files")
                
    except Exception as e:
        logger.error(f"Error extracting parcels from ZIP: {e}")
        raise

def main():
    """Main execution function for Fuenlabrada dasymetric model."""
    logger = setup_logging()
    logger.info("=== Starting Fuenlabrada Dasymetric Model ===")
    
    start_time = time.time()
    
    try:
        # Configuration
        config = ParcelBasedDasymetricConfig(
            municipality_code="058",
            expected_population=192612,
            target_crs="EPSG:25830",
            validate_conservation=True,
            conservation_threshold=0.95,
            export_formats=['csv', 'geojson', 'summary']
        )
        
        logger.info("Configuration:")
        logger.info(f"  Municipality code: {config.municipality_code}")
        logger.info(f"  Expected population: {config.expected_population}")
        logger.info(f"  Target CRS: {config.target_crs}")
        logger.info(f"  Validate conservation: {config.validate_conservation}")
        logger.info(f"  Export formats: {config.export_formats}")
        
        # Load population data
        population_zones = load_fuenlabrada_data()
        
        # Load parcels data
        parcels_dir_path = "Raw-data/28_UA_17012025_SHP/28058uA 28157 FUENLABRADA"
        if not os.path.exists(parcels_dir_path):
            raise FileNotFoundError(f"Parcels directory not found: {parcels_dir_path}")
        
        # Find PARCELA ZIP file in directory
        parcela_zip_path = None
        for file in os.listdir(parcels_dir_path):
            if 'PARCELA.ZIP' in file.upper():
                parcela_zip_path = os.path.join(parcels_dir_path, file)
                break
        
        if not parcela_zip_path:
            raise FileNotFoundError(f"PARCELA ZIP file not found in: {parcels_dir_path}")
        
        logger.info(f"Found PARCELA ZIP: {parcela_zip_path}")
        
        # Extract PARCELA shapefile from ZIP
        import tempfile
        with tempfile.TemporaryDirectory() as temp_dir:
            parcels_shp_path = extract_parcels_from_zip(parcela_zip_path, temp_dir)
            logger.info(f"Using PARCELA shapefile: {parcels_shp_path}")
            
            # Load CAT file for land use data
            cat_file_path = "Raw-data/28_U_17012025_CAT_descomprimidos/28058U_17012025.CAT"
            
            # Initialize and run model
            logger.info("Initializing dasymetric model...")
            model = ParcelBasedDasymetricModel(config)
            
            logger.info("Running dasymetric model...")
            result = model.run_complete_model(
                rural_cat_path=cat_file_path,
                urban_cat_path=cat_file_path,  # Use same file for both
                parcela_path=parcels_shp_path
            )
        
        processing_time = time.time() - start_time
        logger.info(f"Dasymetric processing completed in {processing_time:.2f} seconds")
        
        # Log results summary
        logger.info("\n=== DASYMETRIC RESULTS SUMMARY ===")
        logger.info(f"Municipality: Fuenlabrada (28058)")
        logger.info(f"Processing time: {processing_time:.2f}s")
        logger.info(f"Total nodes: {len(result.nodes)}")
        logger.info(f"Populated nodes: {len([n for n in result.nodes if n.population > 0])}")
        logger.info(f"Total population: {sum(n.population for n in result.nodes):.0f}")
        logger.info(f"Expected population: {population_zones['population'].sum()}")
        
        # Population conservation
        total_redistributed = sum(n.population for n in result.nodes)
        expected_population = population_zones['population'].sum()
        conservation_ratio = total_redistributed / expected_population if expected_population > 0 else 0
        logger.info(f"Population conservation: {conservation_ratio:.1%} ({total_redistributed:.0f}/{expected_population})")
        
        # Land use distribution
        land_use_counts = {}
        for node in result.nodes:
            land_use = getattr(node, 'terrain', 'Unknown')
            land_use_counts[land_use] = land_use_counts.get(land_use, 0) + 1
        
        logger.info("\nLand use distribution:")
        for land_use, count in sorted(land_use_counts.items()):
            logger.info(f"  {land_use}: {count} nodes")
        
        # Export results
        logger.info("Exporting results...")
        exported_files = model.export_results(result, "results_Fuenlabrada")
        
        # Export detailed summary
        summary_data = {
            'municipality': {
                'name': 'Fuenlabrada',
                'code': '28058',
                'expected_population': 192612
            },
            'processing': {
                'time_seconds': processing_time,
                'total_nodes': len(result.nodes),
                'populated_nodes': len([n for n in result.nodes if n.population > 0]),
                'total_population': int(total_redistributed)
            },
            'conservation': {
                'ratio': conservation_ratio,
                'redistributed_population': int(total_redistributed),
                'expected_population': int(expected_population),
                'population_loss': int(expected_population - total_redistributed)
            },
            'land_use_distribution': land_use_counts,
            'validation': result.validation_results if hasattr(result, 'validation_results') else {}
        }
        
        summary_path = "results_Fuenlabrada/fuenlabrada_dasymetric_summary.json"
        os.makedirs(os.path.dirname(summary_path), exist_ok=True)
        with open(summary_path, 'w') as f:
            json.dump(summary_data, f, indent=2, default=str)
        
        logger.info(f"Detailed summary saved to: {summary_path}")
        
        # List output files
        logger.info(f"\nGenerated {len(exported_files)} output files:")
        for file_type, file_path in exported_files.items():
            file_size = Path(file_path).stat().st_size
            logger.info(f"  {file_type}: {Path(file_path).name} ({file_size} bytes)")
        
        logger.info(f"\nResults exported to: {Path('results_Fuenlabrada').absolute()}")
        logger.info("=== Dasymetric Processing Complete ===")
            
    except Exception as e:
        logger.error(f"Error in dasymetric processing: {e}")
        raise

if __name__ == "__main__":
    main()
