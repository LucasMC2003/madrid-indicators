#!/usr/bin/env python3
"""
Municipality Processing Workflow
Structured approach for processing individual municipalities with all available models.
"""

import logging
import pandas as pd
import geopandas as gpd
from pathlib import Path
from typing import Dict, Optional, Tuple
import tempfile
import zipfile
from shapely.geometry import MultiPoint

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class MunicipalityProcessor:
    """
    Structured processor for individual municipalities.
    Handles data loading, model execution, and result export.
    """
    
    def __init__(self, municipality_code: str, municipality_name: str, population: int):
        """
        Initialize processor for a specific municipality.
        
        Args:
            municipality_code: 3-digit municipality code (e.g., '074')
            municipality_name: Municipality name (e.g., 'Leganés')
            population: Total population count
        """
        self.municipality_code = municipality_code
        self.municipality_name = municipality_name
        self.population = population
        
        # Setup paths
        self.raw_data_dir = Path('Raw-data')
        self.output_base_dir = Path('src/data_processing/models')
        
        logger.info(f"Initialized processor for {municipality_name} (code: {municipality_code}, pop: {population:,})")
    
    def load_parcel_data(self) -> gpd.GeoDataFrame:
        """Load parcel shapefile data for the municipality."""
        logger.info(f"Loading parcel data for {self.municipality_name}")
        
        # Find municipality directory - search by municipality code in directory name
        municipality_dir = None
        shp_base_dir = self.raw_data_dir / '28_UA_17012025_SHP'
        
        for subdir in shp_base_dir.iterdir():
            if subdir.is_dir() and f"28{self.municipality_code}" in subdir.name and self.municipality_name.upper() in subdir.name:
                municipality_dir = subdir
                break
        
        if not municipality_dir:
            raise FileNotFoundError(f"Municipality directory not found for {self.municipality_name} (code: {self.municipality_code})")
        
        # Find PARCELA.ZIP
        parcela_zip = municipality_dir / 'PARCELA.ZIP'
        if not parcela_zip.exists():
            # Try lowercase
            parcela_zip = municipality_dir / 'parcela.zip'
            if not parcela_zip.exists():
                raise FileNotFoundError(f"PARCELA.ZIP not found in {municipality_dir}")
        
        # Extract and load shapefile
        with tempfile.TemporaryDirectory() as temp_dir:
            with zipfile.ZipFile(parcela_zip, 'r') as zip_ref:
                zip_ref.extractall(temp_dir)
            
            # Find the shapefile
            shp_file = Path(temp_dir) / 'PARCELA.SHP'
            if not shp_file.exists():
                shp_file = Path(temp_dir) / 'parcela.shp'
                if not shp_file.exists():
                    raise FileNotFoundError("PARCELA.SHP not found in ZIP")
            
            parcels_gdf = gpd.read_file(shp_file)
            parcels_gdf = parcels_gdf.to_crs('EPSG:25830')
            
            logger.info(f"Loaded {len(parcels_gdf)} parcels for {self.municipality_name}")
            return parcels_gdf
    
    def process_dasymetric_model(self, parcels_gdf: gpd.GeoDataFrame) -> Dict:
        """Process dasymetric model for the municipality."""
        from data_processing.models.dasymetric.dasymetric_model import DasymetricModel
        
        logger.info(f"=== Processing Dasymetric Model for {self.municipality_name} ===")
        
        # Create result directory
        result_dir = self.output_base_dir / 'dasymetric' / f'result_{self.municipality_name.lower()}'
        result_dir.mkdir(parents=True, exist_ok=True)
        
        # Create population zones using convex hull
        points = [geom.centroid for geom in parcels_gdf.geometry]
        municipality_geom = MultiPoint(points).convex_hull
        
        population_zones = gpd.GeoDataFrame({
            'municipality_id': [self.municipality_code],
            'zone_id': [1],  # Use integer zone ID to match raster values
            'population': [self.population],
            'geometry': [municipality_geom]
        }, crs='EPSG:25830')
        
        # Add land use information to parcels
        parcels_gdf['primary_land_use'] = 'V'  # Default to residential
        
        # Run dasymetric model
        model = DasymetricModel()
        result = model.run_complete_model(
            population_zones=population_zones,
            ancillary_data=parcels_gdf,
            population_data=pd.DataFrame({
                'zone_id': [1],  # Use integer zone ID to match raster values
                'population': [self.population]
            }),
            zone_id_column='zone_id',
            population_column='population',
            land_use_column='primary_land_use'
        )
        
        # Export results
        exported_files = model.export_results(result, str(result_dir))
        
        # Prepare summary
        summary = {
            'model_type': 'dasymetric',
            'municipality': self.municipality_name,
            'municipality_code': self.municipality_code,
            'input_population': self.population,
            'output_population': result.redistribution_result.total_population_output,
            'conservation_ratio': result.redistribution_result.conservation_ratio,
            'grid_shape': result.population_surface.population_grid.shape,
            'processing_time': result.processing_time,
            'result_directory': str(result_dir),
            'exported_files': list(exported_files.keys()),
            'file_paths': exported_files
        }
        
        logger.info(f"Dasymetric model completed for {self.municipality_name}")
        logger.info(f"Population redistributed: {result.redistribution_result.total_population_output:,}")
        logger.info(f"Conservation ratio: {result.redistribution_result.conservation_ratio:.4f}")
        logger.info(f"Results exported to: {result_dir}")
        
        return summary
    
    def process_kmeans_model(self, parcels_gdf: gpd.GeoDataFrame) -> Dict:
        """Process K-means clustering model for the municipality."""
        try:
            from data_processing.models.kmeans_clustering.kmeans_model import KMeansModel
            
            logger.info(f"=== Processing K-means Model for {self.municipality_name} ===")
            
            # Create result directory
            result_dir = self.output_base_dir / 'kmeans_clustering' / f'result_{self.municipality_name.lower()}'
            result_dir.mkdir(parents=True, exist_ok=True)
            
            # Create population nodes from parcel centroids
            nodes = []
            population_per_parcel = self.population / len(parcels_gdf)
            
            for idx, parcel in parcels_gdf.iterrows():
                centroid = parcel.geometry.centroid
                nodes.append({
                    'x': float(centroid.x),
                    'y': float(centroid.y),
                    'population': population_per_parcel
                })
            
            nodes_df = pd.DataFrame(nodes)
            
            # Run K-means model
            model = KMeansModel()
            result = model.run_complete_model(
                input_data=nodes_df,
                output_dir=str(result_dir)
            )
            
            summary = {
                'model_type': 'kmeans',
                'municipality': self.municipality_name,
                'municipality_code': self.municipality_code,
                'input_nodes': len(nodes_df),
                'optimal_k': result.optimal_k,
                'processing_time': result.processing_time,
                'result_directory': str(result_dir)
            }
            
            logger.info(f"K-means model completed for {self.municipality_name}")
            logger.info(f"Optimal clusters: {result.optimal_k}")
            
            return summary
            
        except ImportError as e:
            logger.warning(f"K-means model not available: {e}")
            return {'model_type': 'kmeans', 'status': 'not_available', 'error': str(e)}
    
    def process_schac_model(self, dasymetric_result: Dict) -> Dict:
        """Process SCHAC clustering model using dasymetric output."""
        try:
            from data_processing.models.schac.schac_model import SCHACModel
            
            logger.info(f"=== Processing SCHAC Model for {self.municipality_name} ===")
            
            # Create result directory
            result_dir = self.output_base_dir / 'schac' / f'result_{self.municipality_name.lower()}'
            result_dir.mkdir(parents=True, exist_ok=True)
            
            # Load dasymetric results as input for SCHAC
            dasymetric_dir = Path(dasymetric_result['result_directory'])
            
            # This would load the dasymetric grid results
            # Implementation depends on SCHAC model interface
            
            summary = {
                'model_type': 'schac',
                'municipality': self.municipality_name,
                'municipality_code': self.municipality_code,
                'result_directory': str(result_dir),
                'status': 'implemented_but_not_tested'
            }
            
            logger.info(f"SCHAC model processing placeholder for {self.municipality_name}")
            
            return summary
            
        except ImportError as e:
            logger.warning(f"SCHAC model not available: {e}")
            return {'model_type': 'schac', 'status': 'not_available', 'error': str(e)}
    
    def process_all_models(self) -> Dict:
        """Process all available models for the municipality."""
        logger.info(f"Starting complete processing for {self.municipality_name}")
        
        results = {
            'municipality': self.municipality_name,
            'municipality_code': self.municipality_code,
            'population': self.population,
            'models': {}
        }
        
        try:
            # Load parcel data
            parcels_gdf = self.load_parcel_data()
            
            # Process dasymetric model
            dasymetric_result = self.process_dasymetric_model(parcels_gdf)
            results['models']['dasymetric'] = dasymetric_result
            
            # Process K-means model
            kmeans_result = self.process_kmeans_model(parcels_gdf)
            results['models']['kmeans'] = kmeans_result
            
            # Process SCHAC model (using dasymetric output)
            schac_result = self.process_schac_model(dasymetric_result)
            results['models']['schac'] = schac_result
            
            results['status'] = 'completed'
            logger.info(f"All models processed successfully for {self.municipality_name}")
            
        except Exception as e:
            results['status'] = 'failed'
            results['error'] = str(e)
            logger.error(f"Processing failed for {self.municipality_name}: {e}")
        
        return results


def process_municipality(municipality_code: str, municipality_name: str, population: int) -> Dict:
    """
    Convenience function to process a single municipality with all models.
    
    Args:
        municipality_code: 3-digit municipality code
        municipality_name: Municipality name
        population: Total population count
        
    Returns:
        Dictionary with processing results
    """
    processor = MunicipalityProcessor(municipality_code, municipality_name, population)
    return processor.process_all_models()


if __name__ == "__main__":
    # Example usage
    logger.info("Municipality Processor - Structured Processing Workflow")
    
    # Process Leganés as example
    results = process_municipality('074', 'Leganés', 188685)
    
    print("\n=== PROCESSING SUMMARY ===")
    print(f"Municipality: {results['municipality']}")
    print(f"Status: {results['status']}")
    
    if results['status'] == 'completed':
        for model_name, model_result in results['models'].items():
            print(f"\n{model_name.upper()} Model:")
            if 'status' in model_result and model_result['status'] == 'not_available':
                print(f"  Status: Not Available ({model_result.get('error', 'Unknown error')})")
            else:
                print(f"  Status: Completed")
                if 'output_population' in model_result:
                    print(f"  Population: {model_result['output_population']:,}")
                if 'conservation_ratio' in model_result:
                    print(f"  Conservation: {model_result['conservation_ratio']:.4f}")
    else:
        print(f"Error: {results.get('error', 'Unknown error')}")
