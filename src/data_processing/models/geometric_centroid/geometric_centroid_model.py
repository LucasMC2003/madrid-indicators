#!/usr/bin/env python3
"""
Geometric Centroid Model

Implementation of the geometric centroid model following the ProcessingModelBase interface.
This model serves as a baseline for comparison with more sophisticated population-aware approaches.
"""

import geopandas as gpd
import pandas as pd
from typing import List, Dict, Any
from pathlib import Path
import logging

import sys
import os
project_root = os.path.join(os.path.dirname(__file__), '../../../..')
sys.path.insert(0, project_root)

from src.data_processing.models.base_processing_model import ProcessingModelBase
from src.data_processing.models.municipality import Municipality
from src.data_processing.models.node import Node
from .geometric_centroid_calculator import GeometricCentroidCalculator


class GeometricCentroidModel(ProcessingModelBase):
    """
    Geometric Centroid Model for population nuclei identification.
    
    This model calculates the geometric center of municipal polygons using mathematical
    formulation based on Green's Theorem. It serves as a baseline model that completely
    disregards population distribution, making it ideal for benchmarking more advanced models.
    
    Key Characteristics:
    - Computationally simple and fast
    - Deterministic results based purely on geometry
    - May place centroids in unpopulated areas
    - Perfect baseline for measuring improvement of population-aware models
    """
    
    def __init__(self, config: Dict[str, Any] = None):
        """
        Initialize the Geometric Centroid Model.
        
        Args:
            config: Configuration dictionary with model parameters
        """
        default_config = {
            'model_name': 'geometric_centroid',
            'model_version': '1.0.0',
            'description': 'Baseline geometric centroid model using mathematical formulation',
            'use_fallback_for_invalid': True,
            'validate_centroids': True,
            'output_validation_metrics': True
        }
        
        if config:
            default_config.update(config)
        
        super().__init__(default_config)
        self.calculator = GeometricCentroidCalculator()
        self.logger = logging.getLogger(__name__)
    
    def process_municipality(self, municipality: Municipality, raw_data: Dict[str, Any]) -> List[Node]:
        """
        Process a single municipality to generate geometric centroid node.
        
        Args:
            municipality: Municipality object containing boundary geometry and metadata
            raw_data: Raw data dictionary (not used in geometric centroid model)
            
        Returns:
            List containing single Node representing the geometric centroid
            
        Raises:
            ValueError: If municipality geometry is invalid
        """
        self.logger.info(f"Processing municipality {municipality.identifier} - {municipality.name}")
        
        try:
            # Validate municipality geometry
            if municipality.geographic_position is None or municipality.geographic_position.is_empty:
                raise ValueError(f"Municipality {municipality.identifier} has invalid geometry")
            
            # Calculate geometric centroid using mathematical formulation
            centroid_point = self.calculator.calculate_from_polygon(municipality.geographic_position)
            
            # Validate centroid quality
            validation = self.calculator.validate_centroid_quality(
                municipality.geographic_position, 
                centroid_point
            )
            
            # Handle invalid centroids with fallback if configured
            if not validation['is_within_polygon'] and self.config['use_fallback_for_invalid']:
                self.logger.warning(
                    f"Centroid for municipality {municipality.identifier} falls outside polygon "
                    f"(distance: {validation['distance_to_boundary']:.2f}m). Using representative point fallback."
                )
                centroid_point = municipality.geographic_position.representative_point()
                validation['used_fallback'] = True
                validation['fallback_method'] = 'representative_point'
            else:
                validation['used_fallback'] = False
            
            # Create Node object
            node = Node(
                node_id=f"{municipality.identifier}_centroid",
                municipality_id=municipality.identifier,
                nucleus=centroid_point,
                extension=municipality.geographic_position,
                area=municipality.land_surface,
                population=municipality.inhabitants,
                population_density=municipality.inhabitants / municipality.land_surface if municipality.land_surface > 0 else 0,
                terrain='mixed',  # Geometric centroid doesn't consider land use
                model_type='geometric_centroid',
                metadata={
                    'calculation_method': 'mathematical_formulation',
                    'validation_metrics': validation if self.config['output_validation_metrics'] else {},
                    'model_version': self.config['model_version'],
                    'processing_timestamp': pd.Timestamp.now().isoformat()
                }
            )
            
            self.logger.info(
                f"Generated centroid for {municipality.name}: "
                f"quality={validation['quality']}, within_polygon={validation['is_within_polygon']}"
            )
            
            return [node]
            
        except Exception as e:
            self.logger.error(f"Failed to process municipality {municipality.identifier}: {str(e)}")
            raise
    
    def process_batch(self, municipalities: List[Municipality], raw_data: Dict[str, Any] = None) -> Dict[str, List[Node]]:
        """
        Process multiple municipalities in batch.
        
        Args:
            municipalities: List of Municipality objects to process
            raw_data: Raw data dictionary (not used in geometric centroid model)
            
        Returns:
            Dictionary mapping municipality identifiers to lists of nodes
        """
        self.logger.info(f"Processing batch of {len(municipalities)} municipalities")
        
        results = {}
        successful = 0
        failed = 0
        
        for municipality in municipalities:
            try:
                nodes = self.process_municipality(municipality, raw_data or {})
                results[municipality.identifier] = nodes
                successful += 1
            except Exception as e:
                self.logger.error(f"Failed to process municipality {municipality.identifier}: {str(e)}")
                results[municipality.identifier] = []
                failed += 1
        
        self.logger.info(f"Batch processing complete: {successful} successful, {failed} failed")
        
        return results
    
    def export_results(self, results: Dict[str, List[Node]], output_path: Path) -> None:
        """
        Export processing results to file formats.
        
        Args:
            results: Dictionary of processing results
            output_path: Path for output files
        """
        output_path.mkdir(parents=True, exist_ok=True)
        
        # Prepare data for export
        export_data = []
        
        for municipality_id, nodes in results.items():
            for node in nodes:
                record = {
                    'municipality_id': municipality_id,
                    'node_id': node.node_id,
                    'centroid_x': node.nucleus.x,
                    'centroid_y': node.nucleus.y,
                    'area_km2': node.area,
                    'population': node.population,
                    'population_density': node.population_density,
                    'model_type': node.model_type,
                    'geometry_wkt': node.nucleus.wkt
                }
                
                # Add validation metrics if available
                if 'validation_metrics' in node.metadata:
                    validation = node.metadata['validation_metrics']
                    record.update({
                        'centroid_within_polygon': validation.get('is_within_polygon', None),
                        'distance_to_boundary_m': validation.get('distance_to_boundary', None),
                        'polygon_compactness': validation.get('polygon_compactness', None),
                        'quality_assessment': validation.get('quality', None),
                        'used_fallback': validation.get('used_fallback', False)
                    })
                
                export_data.append(record)
        
        # Export to CSV
        df = pd.DataFrame(export_data)
        csv_path = output_path / 'geometric_centroid_results.csv'
        df.to_csv(csv_path, index=False)
        self.logger.info(f"Results exported to {csv_path}")
        
        # Export to GeoPackage for spatial analysis
        if export_data:
            gdf = gpd.GeoDataFrame(
                df.drop('geometry_wkt', axis=1),
                geometry=gpd.GeoSeries.from_wkt(df['geometry_wkt']),
                crs='EPSG:25830'  # Assuming ETRS89/UTM 30N for Madrid
            )
            gpkg_path = output_path / 'geometric_centroid_results.gpkg'
            gdf.to_file(gpkg_path, driver='GPKG')
            self.logger.info(f"Spatial results exported to {gpkg_path}")
    
    def get_model_info(self) -> Dict[str, Any]:
        """
        Get comprehensive model information.
        
        Returns:
            Dictionary with model metadata and capabilities
        """
        return {
            'model_name': self.config['model_name'],
            'model_version': self.config['model_version'],
            'description': self.config['description'],
            'model_type': 'baseline',
            'computational_complexity': 'O(n)',  # Linear in number of vertices
            'population_awareness': False,
            'spatial_accuracy': 'geometry_dependent',
            'primary_use_case': 'baseline_comparison',
            'strengths': [
                'Computationally efficient',
                'Deterministic results',
                'Simple implementation',
                'Perfect for benchmarking'
            ],
            'limitations': [
                'Ignores population distribution',
                'May place centroids in unpopulated areas',
                'Poor representation for irregular polygons',
                'Not suitable for travel distance estimation'
            ],
            'mathematical_basis': 'Green\'s Theorem for polygon centroids',
            'output_format': 'single_node_per_municipality',
            'configuration_options': list(self.config.keys())
        }
