#!/usr/bin/env python3
"""
Generate Dasymetric Parcel-Based Model Results for Carabaña Municipality

This script processes the parcel data for Carabaña (code: 035, population: 2,169)
through the dasymetric parcel-based model to generate population nodes with
spatial distribution based on cadastral parcels and land use data.
"""

import sys
import logging
import pandas as pd
from pathlib import Path
import time

# Add src to path for imports
sys.path.append(str(Path(__file__).parent / 'src'))

from data_processing.models.dasymetric.parcel_based_dasymetric import ParcelBasedDasymetricModel, ParcelBasedDasymetricConfig

def setup_logging():
    """Configure logging for the dasymetric processing"""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler('carabana_dasymetric.log')
        ]
    )

def create_dasymetric_config() -> ParcelBasedDasymetricConfig:
    """
    Create dasymetric configuration optimized for Carabaña (rural municipality)
    
    Returns:
        ParcelBasedDasymetricConfig with parameters tuned for rural characteristics
    """
    return ParcelBasedDasymetricConfig(
        municipality_code="28035",
        expected_population=2169,
        target_crs="EPSG:25830",
        validate_conservation=True,
        conservation_threshold=0.90,  # 90% conservation for rural areas
        export_formats=['csv', 'geojson', 'summary']
    )

def run_dasymetric_for_carabana():
    """
    Main function to run dasymetric parcel-based model for Carabaña municipality
    """
    logger = logging.getLogger(__name__)
    logger.info("=== Starting Dasymetric Parcel-Based Processing for Carabaña ===")
    
    # Municipality information
    municipality_code = "035"
    municipality_name = "Carabaña"
    population = 2169
    
    # Define paths
    base_dir = Path(__file__).parent
    parcels_dir = base_dir / f"Raw-data/28_UA_17012025_SHP/28{municipality_code}uA 28309 CARABAÑA"
    cat_file = base_dir / f"Raw-data/28_U_17012025_CAT_descomprimidos/28{municipality_code}U_17012025.CAT"
    output_dir = base_dir / "results_Carabaña"
    
    # Create output directory
    output_dir.mkdir(exist_ok=True)
    logger.info(f"Output directory: {output_dir}")
    
    try:
        # Create dasymetric configuration
        config = create_dasymetric_config()
        logger.info("Dasymetric Configuration:")
        logger.info(f"  Municipality: {config.municipality_code}")
        logger.info(f"  Expected population: {config.expected_population}")
        logger.info(f"  Conservation threshold: {config.conservation_threshold}")
        
        # Initialize dasymetric model
        dasymetric_model = ParcelBasedDasymetricModel(config)
        
        # Load and process parcel data
        logger.info(f"Loading parcel data from: {parcels_dir}")
        
        # Prepare file paths
        parcela_zip = parcels_dir / "28035uA_28309_18012025_PARCELA.ZIP"
        
        # Extract PARCELA shapefile if needed
        import zipfile
        import tempfile
        
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            
            # Extract PARCELA shapefile
            with zipfile.ZipFile(parcela_zip, 'r') as zip_ref:
                zip_ref.extractall(temp_path)
            
            # Find the shapefile (look for PARCELA.SHP specifically)
            parcela_shp = None
            for file in temp_path.iterdir():
                if file.name.upper() == "PARCELA.SHP":
                    parcela_shp = str(file)
                    break
            
            if not parcela_shp:
                raise FileNotFoundError("PARCELA shapefile not found in ZIP")
            
            logger.info(f"Using PARCELA shapefile: {parcela_shp}")
            
            # Run complete dasymetric pipeline
            logger.info("Running dasymetric parcel-based model...")
            start_time = time.time()
            
            result = dasymetric_model.run_complete_model(
                rural_cat_path=str(cat_file),
                urban_cat_path=str(cat_file),  # Use same file for both
                parcela_path=parcela_shp
            )
        
        processing_time = time.time() - start_time
        logger.info(f"Dasymetric processing completed in {processing_time:.2f} seconds")
        
        # Print comprehensive summary
        logger.info("\n=== DASYMETRIC RESULTS SUMMARY ===")
        logger.info(f"Municipality: {municipality_name} ({municipality_code})")
        logger.info(f"Total population: {population:,}")
        logger.info(f"Processing time: {processing_time:.2f}s")
        
        if result and hasattr(result, 'nodes'):
            logger.info(f"Generated nodes: {len(result.nodes)}")
            
            # Population conservation
            total_node_population = sum(node.population for node in result.nodes)
            conservation_rate = total_node_population / population if population > 0 else 0
            logger.info(f"Population conservation: {conservation_rate:.4f} ({total_node_population:,.0f}/{population:,})")
            
            # Node statistics
            populated_nodes = [node for node in result.nodes if node.population > 0]
            if populated_nodes:
                populations = [node.population for node in populated_nodes]
                logger.info(f"Populated nodes: {len(populated_nodes)}")
                logger.info(f"Population per node - Mean: {sum(populations)/len(populations):.1f}, "
                           f"Max: {max(populations):.1f}, Min: {min(populations):.1f}")
            
            # Land use distribution
            land_use_counts = {}
            for node in result.nodes:
                terrain = getattr(node, 'terrain', 'unknown')
                land_use_counts[terrain] = land_use_counts.get(terrain, 0) + 1
            
            logger.info("Land use distribution:")
            for land_use, count in sorted(land_use_counts.items()):
                logger.info(f"  {land_use}: {count} nodes")
            
            # Export results
            logger.info("Exporting results...")
            exported_files = dasymetric_model.export_results(result, output_dir)
            
            logger.info(f"Generated {len(exported_files)} output files:")
            for file_type, file_path in exported_files.items():
                logger.info(f"  {file_type}: {file_path}")
                
            # Also save a detailed summary
            summary_data = {
                'municipality': {
                    'name': 'Carabaña',
                    'code': '28035',
                    'expected_population': 2169
                },
                'processing': {
                    'time_seconds': processing_time,
                    'total_nodes': len(result.nodes),
                    'populated_nodes': len([n for n in result.nodes if n.population > 0])
                },
                'population': {
                    'total_redistributed': sum(n.population for n in result.nodes),
                    'conservation_ratio': sum(n.population for n in result.nodes) / 2169,
                    'mean_per_node': sum(n.population for n in result.nodes) / len([n for n in result.nodes if n.population > 0]) if len([n for n in result.nodes if n.population > 0]) > 0 else 0,
                    'max_per_node': max(n.population for n in result.nodes) if result.nodes else 0,
                    'min_per_node': min(n.population for n in result.nodes if n.population > 0) if any(n.population > 0 for n in result.nodes) else 0
                },
                'land_use_distribution': {}
            }
            
            # Count land use distribution
            from collections import Counter
            land_uses = [n.generation_parameters.get('primary_land_use', 'Unknown') for n in result.nodes]
            land_use_counts = Counter(land_uses)
            summary_data['land_use_distribution'] = dict(land_use_counts)
            
            # Save detailed summary
            summary_path = output_dir / "carabana_dasymetric_summary.json"
            with open(summary_path, 'w') as f:
                import json
                json.dump(summary_data, f, indent=2, default=str)
            logger.info(f"Detailed summary saved to: {summary_path}")
        
        # Check output files
        output_files = list(output_dir.glob("*"))
        logger.info(f"\nGenerated {len(output_files)} output files:")
        for file_path in sorted(output_files):
            logger.info(f"  {file_path.name} ({file_path.stat().st_size} bytes)")
        
        logger.info(f"\nResults exported to: {output_dir}")
        logger.info("=== Dasymetric Processing Complete ===")
        
        return result
        
    except Exception as e:
        logger.error(f"Error during dasymetric processing: {str(e)}")
        raise

if __name__ == "__main__":
    setup_logging()
    result = run_dasymetric_for_carabana()
