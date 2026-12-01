#!/usr/bin/env python3
"""
Population-Weighted Centroid Model

Implementation of the population-weighted centroid model following the ProcessingModelBase interface.
This model calculates the center of mass based on population distribution within administrative boundaries.
"""

import geopandas as gpd
import pandas as pd
from typing import List, Dict, Any, Optional
from pathlib import Path
import logging

import sys
import os
project_root = os.path.join(os.path.dirname(__file__), '../../../..')
sys.path.insert(0, project_root)

from src.data_processing.models.base_processing_model import ProcessingModelBase
from src.data_processing.models.municipality import Municipality
from src.data_processing.models.node import Node
from .population_weighted_calculator import PopulationWeightedCalculator


class PopulationWeightedCentroidModel(ProcessingModelBase):
    """
    Population-Weighted Centroid Model for population nuclei identification.
    
    This model calculates the center of mass for population distribution within municipal
    boundaries using granular population data. It provides more accurate representation
    than geometric centroids by weighting coordinates by population density.
    
    Key Characteristics:
    - Population-aware centroid calculation
    - Uses granular census or population data
    - Shifts centroid towards high-density areas
    - More accurate for travel distance estimation
    """
    
    def __init__(self, config: Dict[str, Any] = None):
        """
        Initialize the Population-Weighted Centroid Model.
        
        Args:
            config: Configuration dictionary with model parameters
        """
        default_config = {
            'model_name': 'population_weighted_centroid',
            'model_version': '1.0.0',
            'description': 'Population-weighted centroid using center of mass calculation',
            'population_data_source': 'census_sections',  # 'census_sections' or 'population_points'
            'population_column': 'population',
            'minimum_population_threshold': 1,
            'use_fallback_geometric': True,
            'validate_centroids': True,
            'output_comparison_metrics': True
        }
        
        if config:
            default_config.update(config)
        
        super().__init__(default_config)
        self.calculator = PopulationWeightedCalculator()
        self.logger = logging.getLogger(__name__)
    
    def process_municipality(self, municipality: Municipality, raw_data: Dict[str, Any]) -> List[Node]:
        """
        Process a single municipality to generate population-weighted centroid node.
        
        Args:
            municipality: Municipality object containing boundary geometry and metadata
            raw_data: Raw data dictionary containing population data sources
            
        Returns:
            List containing single Node representing the population-weighted centroid
            
        Raises:
            ValueError: If municipality geometry is invalid or no population data available
        """
        self.logger.info(f"Processing municipality {municipality.identifier} - {municipality.name}")
        
        try:
            # Validate municipality geometry
            if municipality.geographic_position is None or municipality.geographic_position.is_empty:
                raise ValueError(f"Municipality {municipality.identifier} has invalid geometry")
            
            # Extract population data from raw_data
            population_data = self._extract_population_data(raw_data, municipality)
            
            if population_data is None:
                raise ValueError(f"No population data available for municipality {municipality.identifier}")
            
            # Calculate population-weighted centroid
            if self.config['population_data_source'] == 'census_sections':
                result = self.calculator.calculate_from_census_sections(
                    population_data,
                    municipality.geographic_position,
                    self.config['population_column']
                )
            else:
                result = self.calculator.calculate_from_geodataframe(
                    population_data,
                    self.config['population_column'],
                    municipality.geographic_position
                )
            
            centroid_point = result['centroid']
            
            # Handle fallback to geometric centroid if configured and needed
            if (not result['quality_metrics'].get('centroid_within_boundary', True) and 
                self.config['use_fallback_geometric']):
                
                self.logger.warning(
                    f"Population-weighted centroid for municipality {municipality.identifier} "
                    f"falls outside boundary. Using geometric centroid fallback."
                )
                centroid_point = municipality.geographic_position.centroid
                result['used_fallback'] = True
                result['fallback_method'] = 'geometric_centroid'
            else:
                result['used_fallback'] = False
            
            # Calculate comparison with geometric centroid if requested
            comparison_metrics = {}
            if self.config['output_comparison_metrics']:
                # Create population points for comparison
                population_points = self._extract_population_points_for_comparison(population_data)
                if population_points:
                    comparison_metrics = self.calculator.compare_with_geometric_centroid(
                        population_points, municipality.geographic_position
                    )
            
            # Create Node object
            node = Node(
                node_id=f"{municipality.identifier}_pop_weighted_centroid",
                municipality_id=municipality.identifier,
                nucleus=centroid_point,
                extension=municipality.geographic_position,
                area=municipality.land_surface,
                population=municipality.inhabitants,
                population_density=municipality.inhabitants / municipality.land_surface if municipality.land_surface > 0 else 0,
                terrain='population_weighted',  # Indicates population-aware calculation
                model_type='population_weighted_centroid',
                metadata={
                    'calculation_method': result['calculation_method'],
                    'total_population_used': result['total_population'],
                    'data_points_used': result.get('valid_points_count', result.get('sections_used', 0)),
                    'quality_metrics': result['quality_metrics'],
                    'comparison_metrics': comparison_metrics,
                    'used_fallback': result['used_fallback'],
                    'model_version': self.config['model_version'],
                    'processing_timestamp': pd.Timestamp.now().isoformat()
                }
            )
            
            self.logger.info(
                f"Generated population-weighted centroid for {municipality.name}: "
                f"population={result['total_population']:.0f}, "
                f"quality={result['quality_metrics']['quality']}"
            )
            
            return [node]
            
        except Exception as e:
            self.logger.error(f"Failed to process municipality {municipality.identifier}: {str(e)}")
            
            # Fallback to geometric centroid if configured
            if self.config['use_fallback_geometric']:
                self.logger.info(f"Using geometric centroid fallback for {municipality.identifier}")
                return self._create_geometric_fallback_node(municipality)
            else:
                raise
    
    def _extract_population_data(self, raw_data: Dict[str, Any], municipality: Municipality) -> Optional[gpd.GeoDataFrame]:
        """
        Extract population data from raw_data dictionary.
        
        Args:
            raw_data: Raw data dictionary
            municipality: Municipality object
            
        Returns:
            GeoDataFrame with population data or None if not available
        """
        # Look for population data in various expected keys
        population_keys = [
            'census_sections',
            'population_sections', 
            'sections',
            'population_data',
            'population_points'
        ]
        
        for key in population_keys:
            if key in raw_data:
                data = raw_data[key]
                if isinstance(data, gpd.GeoDataFrame) and not data.empty:
                    # Filter for current municipality if needed
                    if 'municipality_id' in data.columns:
                        filtered_data = data[data['municipality_id'] == municipality.identifier]
                        if not filtered_data.empty:
                            return filtered_data
                    return data
        
        return None
    
    def _extract_population_points_for_comparison(self, population_data: gpd.GeoDataFrame) -> List[Dict[str, Any]]:
        """
        Extract population points for comparison calculations.
        
        Args:
            population_data: GeoDataFrame with population data
            
        Returns:
            List of population points for comparison
        """
        points = []
        
        for idx, row in population_data.iterrows():
            population = row.get(self.config['population_column'], 0)
            
            if pd.isna(population) or population <= 0:
                continue
            
            # Get coordinates
            if hasattr(row.geometry, 'x') and hasattr(row.geometry, 'y'):
                x, y = row.geometry.x, row.geometry.y
            else:
                centroid = row.geometry.centroid
                x, y = centroid.x, centroid.y
            
            points.append({
                'x': x,
                'y': y,
                'population': population
            })
        
        return points
    
    def _create_geometric_fallback_node(self, municipality: Municipality) -> List[Node]:
        """
        Create a fallback node using geometric centroid.
        
        Args:
            municipality: Municipality object
            
        Returns:
            List with single fallback node
        """
        geometric_centroid = municipality.geographic_position.centroid
        
        node = Node(
            node_id=f"{municipality.identifier}_geometric_fallback",
            municipality_id=municipality.identifier,
            nucleus=geometric_centroid,
            extension=municipality.geographic_position,
            area=municipality.land_surface,
            population=municipality.inhabitants,
            population_density=municipality.inhabitants / municipality.land_surface if municipality.land_surface > 0 else 0,
            terrain='geometric_fallback',
            model_type='population_weighted_centroid',
            metadata={
                'calculation_method': 'geometric_fallback',
                'fallback_reason': 'no_population_data_available',
                'model_version': self.config['model_version'],
                'processing_timestamp': pd.Timestamp.now().isoformat()
            }
        )
        
        return [node]
    
    def process_batch(self, municipalities: List[Municipality], raw_data: Dict[str, Any] = None) -> Dict[str, List[Node]]:
        """
        Process multiple municipalities in batch.
        
        Args:
            municipalities: List of Municipality objects to process
            raw_data: Raw data dictionary containing population data
            
        Returns:
            Dictionary mapping municipality identifiers to lists of nodes
        """
        self.logger.info(f"Processing batch of {len(municipalities)} municipalities")
        
        results = {}
        successful = 0
        failed = 0
        fallback_used = 0
        
        for municipality in municipalities:
            try:
                nodes = self.process_municipality(municipality, raw_data or {})
                results[municipality.identifier] = nodes
                successful += 1
                
                # Check if fallback was used
                if nodes and 'used_fallback' in nodes[0].metadata and nodes[0].metadata['used_fallback']:
                    fallback_used += 1
                    
            except Exception as e:
                self.logger.error(f"Failed to process municipality {municipality.identifier}: {str(e)}")
                results[municipality.identifier] = []
                failed += 1
        
        self.logger.info(
            f"Batch processing complete: {successful} successful, {failed} failed, "
            f"{fallback_used} used fallback"
        )
        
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
                    'terrain': node.terrain,
                    'geometry_wkt': node.nucleus.wkt
                }
                
                # Add calculation metadata
                if 'calculation_method' in node.metadata:
                    record['calculation_method'] = node.metadata['calculation_method']
                    record['total_population_used'] = node.metadata.get('total_population_used', 0)
                    record['data_points_used'] = node.metadata.get('data_points_used', 0)
                    record['used_fallback'] = node.metadata.get('used_fallback', False)
                
                # Add quality metrics if available
                if 'quality_metrics' in node.metadata:
                    quality = node.metadata['quality_metrics']
                    record.update({
                        'centroid_within_boundary': quality.get('centroid_within_boundary', None),
                        'distance_to_boundary_m': quality.get('distance_to_boundary', None),
                        'quality_assessment': quality.get('quality', None),
                        'population_bias_effect_m': quality.get('population_bias_effect', None)
                    })
                
                # Add comparison metrics if available
                if 'comparison_metrics' in node.metadata:
                    comparison = node.metadata['comparison_metrics']
                    record.update({
                        'distance_from_geometric_m': comparison.get('distance_pop_vs_point_geometric', None),
                        'population_effect_magnitude_m': comparison.get('population_effect_magnitude', None)
                    })
                
                export_data.append(record)
        
        # Export to CSV
        df = pd.DataFrame(export_data)
        csv_path = output_path / 'population_weighted_centroid_results.csv'
        df.to_csv(csv_path, index=False)
        self.logger.info(f"Results exported to {csv_path}")
        
        # Export to GeoPackage for spatial analysis
        if export_data:
            gdf = gpd.GeoDataFrame(
                df.drop('geometry_wkt', axis=1),
                geometry=gpd.GeoSeries.from_wkt(df['geometry_wkt']),
                crs='EPSG:25830'  # Assuming ETRS89/UTM 30N for Madrid
            )
            gpkg_path = output_path / 'population_weighted_centroid_results.gpkg'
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
            'model_type': 'population_aware',
            'computational_complexity': 'O(n)',  # Linear in number of population points
            'population_awareness': True,
            'spatial_accuracy': 'high',
            'primary_use_case': 'population_representative_centroids',
            'strengths': [
                'Population-aware positioning',
                'Accurate for travel distance estimation',
                'Shifts towards high-density areas',
                'Uses granular demographic data'
            ],
            'limitations': [
                'Requires granular population data',
                'Still collapses distribution to single point',
                'Quality depends on input data resolution',
                'May be affected by data collection boundaries'
            ],
            'mathematical_basis': 'Center of mass calculation with population weights',
            'output_format': 'single_node_per_municipality',
            'data_requirements': [
                'Census sections with population',
                'Population points within boundaries',
                'Granular demographic data'
            ],
            'configuration_options': list(self.config.keys())
        }
