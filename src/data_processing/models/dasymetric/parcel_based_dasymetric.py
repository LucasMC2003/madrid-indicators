#!/usr/bin/env python3
"""
Parcel-Based Dasymetric Model Implementation
Integrates the comprehensive coverage solution into the dasymetric model framework
"""

import sys
import os
sys.path.append('/Users/<user>/Documents/TFG/Engine/src')

import geopandas as gpd
import pandas as pd
import numpy as np
from shapely.geometry import Point, Polygon
import logging
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass
import json
from pathlib import Path

from data_processing.ingestion.cat_parser_official import parse_cat_file
from data_processing.models import Node
from shared.utils.refcat_normalizer import RefcatNormalizer

logger = logging.getLogger(__name__)

@dataclass
class ParcelBasedDasymetricConfig:
    """Configuration for parcel-based dasymetric model"""
    municipality_code: str = "28006"
    expected_population: int = 116000
    target_crs: str = "EPSG:25830"
    validate_conservation: bool = True
    conservation_threshold: float = 0.95
    export_formats: List[str] = None
    
    def __post_init__(self):
        if self.export_formats is None:
            self.export_formats = ['csv', 'geojson', 'summary']

@dataclass
class ParcelBasedResult:
    """Results from parcel-based dasymetric model"""
    nodes: List[Node]
    coverage_stats: Dict
    processing_time: float
    config: ParcelBasedDasymetricConfig
    validation_results: Dict[str, bool]

class ParcelBasedDasymetricModel:
    """
    Parcel-based dasymetric model using comprehensive coverage approach
    """
    
    def __init__(self, config: Optional[ParcelBasedDasymetricConfig] = None):
        self.config = config or ParcelBasedDasymetricConfig()
        self.nodes = []
        self.coverage_stats = {}
        
    def run_complete_model(self, 
                          rural_cat_path: str,
                          urban_cat_path: str, 
                          parcela_path: str) -> ParcelBasedResult:
        """
        Run complete parcel-based dasymetric model
        
        Args:
            rural_cat_path: Path to rural CAT file
            urban_cat_path: Path to urban CAT file  
            parcela_path: Path to PARCELA shapefile
            
        Returns:
            ParcelBasedResult with nodes and statistics
        """
        import time
        start_time = time.time()
        
        logger.info("=== PARCEL-BASED DASYMETRIC MODEL ===")
        
        # Load data
        cat_data = self._load_combined_cat_data(rural_cat_path, urban_cat_path)
        parcela_data = gpd.read_file(parcela_path)
        
        logger.info(f"Loaded {len(cat_data)} CAT records and {len(parcela_data)} PARCELA geometries")
        
        # Generate nodes using comprehensive coverage approach
        nodes = self._generate_comprehensive_coverage_nodes(cat_data, parcela_data)
        
        # Validate results
        validation_results = self._validate_results(nodes, parcela_data)
        
        # Create result
        processing_time = time.time() - start_time
        result = ParcelBasedResult(
            nodes=nodes,
            coverage_stats=self.coverage_stats,
            processing_time=processing_time,
            config=self.config,
            validation_results=validation_results
        )
        
        logger.info(f"Model completed in {processing_time:.2f} seconds")
        return result
    
    def _generate_comprehensive_coverage_nodes(self, cat_data: pd.DataFrame, parcela_data: gpd.GeoDataFrame) -> List[Node]:
        """Generate nodes using comprehensive coverage approach"""
        
        # Strategy 1: Direct REFCAT matching
        matched_nodes = self._strategy_1_refcat_matching(cat_data, parcela_data)
        
        # Strategy 2: Spatial proximity matching
        spatial_nodes = self._strategy_2_spatial_matching(cat_data, parcela_data, matched_nodes)
        
        # Strategy 3: Land use inference
        inference_nodes = self._strategy_3_land_use_inference(parcela_data, matched_nodes + spatial_nodes)
        
        # Strategy 4: Uniform distribution
        uniform_nodes = self._strategy_4_uniform_distribution(parcela_data, matched_nodes + spatial_nodes + inference_nodes)
        
        # Combine all nodes
        all_nodes = matched_nodes + spatial_nodes + inference_nodes + uniform_nodes
        
        # Distribute population
        self._distribute_population_across_strategies(all_nodes)
        
        # Validate coverage
        self._validate_complete_coverage(all_nodes, parcela_data)
        
        return all_nodes
    
    def _strategy_1_refcat_matching(self, cat_data: pd.DataFrame, parcela_data: gpd.GeoDataFrame) -> List[Node]:
        """Strategy 1: Use REFCAT matching approach"""
        logger.info("--- Strategy 1: REFCAT Matching ---")
        
        normalizer = RefcatNormalizer()
        cat_refcats = cat_data['cadastral_ref'].astype(str).tolist()
        parcela_refcats = parcela_data['REFCAT'].astype(str).tolist()
        
        refcat_matches = normalizer.find_best_matches(cat_refcats, parcela_refcats, threshold=0.3)
        
        if not refcat_matches:
            logger.warning("No REFCAT matches found")
            return []
        
        # Create mapping and join
        mapping_df = pd.DataFrame([
            {'cat_refcat': cat_ref, 'parcela_refcat': parcela_ref}
            for cat_ref, parcela_ref in refcat_matches.items()
        ])
        
        cat_with_mapping = cat_data.merge(mapping_df, left_on='cadastral_ref', right_on='cat_refcat', how='inner')
        joined_data = cat_with_mapping.merge(parcela_data[['REFCAT', 'geometry']], left_on='parcela_refcat', right_on='REFCAT', how='inner')
        
        # Group by REFCAT and create nodes
        grouped_data = joined_data.groupby('REFCAT').agg({
            'primary_land_use': 'first',
            'cadastral_ref': 'first',
            'total_construction_area_m2': 'sum',
            'geometry': 'first'
        }).reset_index()
        
        nodes = []
        for idx, row in grouped_data.iterrows():
            node = self._create_node_from_row(row, "refcat_matched")
            nodes.append(node)
        
        logger.info(f"Strategy 1 generated {len(nodes)} nodes")
        return nodes
    
    def _strategy_2_spatial_matching(self, cat_data: pd.DataFrame, parcela_data: gpd.GeoDataFrame, existing_nodes: List[Node]) -> List[Node]:
        """Strategy 2: Spatial proximity matching"""
        logger.info("--- Strategy 2: Spatial Proximity Matching ---")
        
        # Get already matched REFCAT codes
        matched_refcats = set()
        for node in existing_nodes:
            if 'refcat' in node.generation_parameters:
                matched_refcats.add(node.generation_parameters['refcat'])
        
        # Find unmatched parcels
        unmatched_parcels = parcela_data[~parcela_data['REFCAT'].isin(matched_refcats)]
        
        # Filter CAT data with valid coordinates
        cat_with_coords = cat_data[
            (cat_data['coord_x_utm'].notna()) & 
            (cat_data['coord_y_utm'].notna()) &
            (cat_data['coord_x_utm'] > 0) &
            (cat_data['coord_y_utm'] > 0)
        ]
        
        nodes = []
        if len(cat_with_coords) > 0:
            # Create spatial index for CAT points
            cat_points = gpd.GeoDataFrame(
                cat_with_coords,
                geometry=gpd.points_from_xy(cat_with_coords['coord_x_utm'], cat_with_coords['coord_y_utm']),
                crs='EPSG:25830'
            )
            
            # Match parcels with CAT points inside
            for idx, parcel in unmatched_parcels.iterrows():
                points_in_parcel = cat_points[cat_points.geometry.within(parcel.geometry)]
                if len(points_in_parcel) > 0:
                    cat_record = points_in_parcel.iloc[0]
                    
                    synthetic_row = {
                        'REFCAT': parcel['REFCAT'],
                        'primary_land_use': cat_record['primary_land_use'],
                        'cadastral_ref': cat_record['cadastral_ref'],
                        'total_construction_area_m2': cat_record.get('total_construction_area_m2', 0),
                        'geometry': parcel.geometry
                    }
                    
                    node = self._create_node_from_row(pd.Series(synthetic_row), "spatial_matched")
                    nodes.append(node)
        
        logger.info(f"Strategy 2 generated {len(nodes)} nodes")
        return nodes
    
    def _strategy_3_land_use_inference(self, parcela_data: gpd.GeoDataFrame, existing_nodes: List[Node]) -> List[Node]:
        """Strategy 3: Land use inference based on parcel characteristics"""
        logger.info("--- Strategy 3: Land Use Inference ---")
        
        # Get already processed REFCAT codes
        processed_refcats = set()
        for node in existing_nodes:
            if 'refcat' in node.generation_parameters:
                processed_refcats.add(node.generation_parameters['refcat'])
        
        # Find remaining unmatched parcels
        remaining_parcels = parcela_data[~parcela_data['REFCAT'].isin(processed_refcats)]
        
        nodes = []
        for idx, parcel in remaining_parcels.iterrows():
            # Infer land use based on parcel characteristics
            area_m2 = parcel.geometry.area
            
            # Land use inference rules
            if area_m2 < 500:  # Small parcels - likely residential
                inferred_land_use = 'V'  # Residential
            elif area_m2 < 2000:  # Medium parcels - mixed use
                inferred_land_use = 'M'  # Mixed/Infrastructure
            elif area_m2 < 10000:  # Large parcels - could be commercial/industrial
                inferred_land_use = 'I'  # Industrial
            else:  # Very large parcels - likely agricultural or undeveloped
                inferred_land_use = 'Z'  # Agricultural
            
            synthetic_row = {
                'REFCAT': parcel['REFCAT'],
                'primary_land_use': inferred_land_use,
                'cadastral_ref': f"INFERRED_{parcel['REFCAT']}",
                'total_construction_area_m2': 0,
                'geometry': parcel.geometry
            }
            
            node = self._create_node_from_row(pd.Series(synthetic_row), "land_use_inferred")
            nodes.append(node)
        
        logger.info(f"Strategy 3 generated {len(nodes)} nodes")
        return nodes
    
    def _strategy_4_uniform_distribution(self, parcela_data: gpd.GeoDataFrame, existing_nodes: List[Node]) -> List[Node]:
        """Strategy 4: Uniform distribution for remaining parcels"""
        logger.info("--- Strategy 4: Uniform Distribution ---")
        
        # Get already processed REFCAT codes
        processed_refcats = set()
        for node in existing_nodes:
            if 'refcat' in node.generation_parameters:
                processed_refcats.add(node.generation_parameters['refcat'])
        
        # Find any remaining parcels
        remaining_parcels = parcela_data[~parcela_data['REFCAT'].isin(processed_refcats)]
        
        nodes = []
        for idx, parcel in remaining_parcels.iterrows():
            synthetic_row = {
                'REFCAT': parcel['REFCAT'],
                'primary_land_use': 'M',  # Mixed/Infrastructure
                'cadastral_ref': f"UNIFORM_{parcel['REFCAT']}",
                'total_construction_area_m2': 0,
                'geometry': parcel.geometry
            }
            
            node = self._create_node_from_row(pd.Series(synthetic_row), "uniform_distributed")
            nodes.append(node)
        
        logger.info(f"Strategy 4 generated {len(nodes)} nodes")
        return nodes
    
    def _create_node_from_row(self, row: pd.Series, strategy: str) -> Node:
        """Create a Node instance from a data row"""
        population_weight = self._get_population_weight(row['primary_land_use'])
        parcel_area = row.geometry.area if row.geometry else 0
        centroid = row.geometry.centroid if row.geometry else Point(0, 0)
        area_km2 = parcel_area / 1_000_000
        
        node = Node(
            municipality_id=self.config.municipality_code,
            node_id=f"parcel_{row['REFCAT']}",
            model_type=f"parcel_based_{strategy}",
            nucleus=centroid,
            extension=row.geometry,
            area=area_km2,
            population=0,  # Will be calculated later
            population_density=0.0,
            terrain=row['primary_land_use'],
            terrain_confidence=0.9 if strategy == "refcat_matched" else 0.6,
            generation_parameters={
                'cadastral_ref': row['cadastral_ref'],
                'refcat': row['REFCAT'],
                'population_weight': population_weight,
                'built_area_m2': row.get('total_construction_area_m2', 0),
                'parcel_area_m2': parcel_area,
                'generation_strategy': strategy
            }
        )
        
        return node
    
    def _get_population_weight(self, land_use_code: str) -> float:
        """Get population weight for land use code"""
        weights = {
            'V': 10.0,  # Residential
            'G': 3.0,   # Hospitality
            'O': 2.0,   # Office
            'C': 1.5,   # Commercial
            'Y': 1.0,   # Healthcare
            'E': 0.5,   # Cultural
            'R': 0.2,   # Religious
            'P': 1.0,   # Special
            'I': 0.1,   # Industrial
            'J': 0.05,  # Agricultural industrial
            'A': 0.0,   # Warehouse
            'K': 0.0,   # Sports
            'T': 0.0,   # Entertainment
            'M': 0.02,  # Infrastructure/Mixed
            'B': 0.0,   # Agricultural
            'Z': 0.0,   # Agricultural
        }
        return weights.get(land_use_code, 0.01)  # Default small weight
    
    def _distribute_population_across_strategies(self, nodes: List[Node]):
        """Distribute population across all nodes proportionally"""
        logger.info("Distributing population across all strategies...")
        
        # Calculate total weighted area
        total_weighted_area = sum(
            node.generation_parameters['population_weight'] * node.generation_parameters['parcel_area_m2'] 
            for node in nodes
        )
        
        if total_weighted_area == 0:
            # Uniform distribution if no weights
            population_per_node = self.config.expected_population / len(nodes)
            for node in nodes:
                node.population = int(population_per_node)
                node.population_density = node.population / node.area if node.area > 0 else 0.0
        else:
            # Weighted distribution
            for node in nodes:
                weighted_area = node.generation_parameters['population_weight'] * node.generation_parameters['parcel_area_m2']
                node.population = int((weighted_area / total_weighted_area) * self.config.expected_population)
                node.population_density = node.population / node.area if node.area > 0 else 0.0
        
        total_distributed = sum(node.population for node in nodes)
        logger.info(f"Distributed {total_distributed:,} people across {len(nodes)} nodes")
    
    def _validate_complete_coverage(self, nodes: List[Node], parcela_data: gpd.GeoDataFrame):
        """Validate complete coverage"""
        logger.info("=== COMPLETE COVERAGE VALIDATION ===")
        
        # Check area coverage
        total_node_area = sum(node.area * 1_000_000 for node in nodes)  # Convert to m²
        total_parcela_area = parcela_data.geometry.area.sum()
        coverage_ratio = total_node_area / total_parcela_area
        
        # Check population conservation
        total_population = sum(node.population for node in nodes)
        conservation_ratio = total_population / self.config.expected_population
        
        # Strategy breakdown
        strategy_counts = {}
        strategy_population = {}
        for node in nodes:
            strategy = node.generation_parameters['generation_strategy']
            strategy_counts[strategy] = strategy_counts.get(strategy, 0) + 1
            strategy_population[strategy] = strategy_population.get(strategy, 0) + node.population
        
        self.coverage_stats = {
            'area_coverage_ratio': coverage_ratio,
            'population_conservation_ratio': conservation_ratio,
            'total_nodes': len(nodes),
            'strategy_breakdown': strategy_counts,
            'strategy_population': strategy_population
        }
        
        logger.info(f"Area coverage: {coverage_ratio:.1%}")
        logger.info(f"Population conservation: {conservation_ratio:.1%}")
        logger.info(f"Total nodes: {len(nodes)}")
    
    def _validate_results(self, nodes: List[Node], parcela_data: gpd.GeoDataFrame) -> Dict[str, bool]:
        """Validate model results"""
        validation_results = {}
        
        # Area coverage validation
        total_node_area = sum(node.area * 1_000_000 for node in nodes)
        total_parcela_area = parcela_data.geometry.area.sum()
        coverage_ratio = total_node_area / total_parcela_area
        validation_results['area_coverage_valid'] = coverage_ratio >= 0.95
        
        # Population conservation validation
        total_population = sum(node.population for node in nodes)
        conservation_ratio = total_population / self.config.expected_population
        validation_results['population_conservation_valid'] = conservation_ratio >= self.config.conservation_threshold
        
        # Node integrity validation
        validation_results['no_duplicate_nodes'] = len(set(node.node_id for node in nodes)) == len(nodes)
        validation_results['all_nodes_have_geometry'] = all(node.extension is not None for node in nodes)
        validation_results['all_nodes_have_population'] = all(node.population >= 0 for node in nodes)
        
        # Overall validation
        validation_results['overall_valid'] = all(validation_results.values())
        
        return validation_results
    
    def _load_combined_cat_data(self, rural_cat_path: str, urban_cat_path: str) -> pd.DataFrame:
        """Load and combine CAT data"""
        cat_dataframes = []
        
        # Load rural CAT
        if os.path.exists(rural_cat_path):
            rural_df = parse_cat_file(rural_cat_path)
            if rural_df is not None and not rural_df.empty:
                rural_df['cat_type'] = 'rural'
                cat_dataframes.append(rural_df)
        
        # Load urban CAT
        if os.path.exists(urban_cat_path):
            urban_df = parse_cat_file(urban_cat_path)
            if urban_df is not None and not urban_df.empty:
                urban_df['cat_type'] = 'urban'
                cat_dataframes.append(urban_df)
        
        if cat_dataframes:
            return pd.concat(cat_dataframes, ignore_index=True)
        return pd.DataFrame()
    
    def export_results(self, result: ParcelBasedResult, output_dir: str) -> Dict[str, str]:
        """Export results in multiple formats"""
        logger.info(f"Exporting results to {output_dir}")
        
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        
        exported_files = {}
        
        # Export nodes as CSV
        if 'csv' in self.config.export_formats:
            csv_path = output_dir / "dasymetric_nodes.csv"
            nodes_df = self._nodes_to_dataframe(result.nodes)
            nodes_df.to_csv(csv_path, index=False)
            exported_files['nodes_csv'] = str(csv_path)
        
        # Export nodes as GeoJSON
        if 'geojson' in self.config.export_formats:
            geojson_path = output_dir / "dasymetric_nodes.geojson"
            nodes_gdf = self._nodes_to_geodataframe(result.nodes)
            nodes_gdf.to_file(geojson_path, driver='GeoJSON')
            exported_files['nodes_geojson'] = str(geojson_path)
        
        # Export summary statistics
        if 'summary' in self.config.export_formats:
            summary_path = output_dir / "model_summary.json"
            summary_data = {
                'coverage_stats': result.coverage_stats,
                'validation_results': {k: bool(v) for k, v in result.validation_results.items()},
                'processing_time': result.processing_time,
                'config': {
                    'municipality_code': result.config.municipality_code,
                    'expected_population': result.config.expected_population,
                    'target_crs': result.config.target_crs
                }
            }
            with open(summary_path, 'w') as f:
                json.dump(summary_data, f, indent=2, default=str)
            exported_files['summary'] = str(summary_path)
        
        logger.info(f"Exported {len(exported_files)} result files")
        return exported_files
    
    def _nodes_to_dataframe(self, nodes: List[Node]) -> pd.DataFrame:
        """Convert nodes to pandas DataFrame"""
        data = []
        for node in nodes:
            row = {
                'municipality_id': node.municipality_id,
                'node_id': node.node_id,
                'model_type': node.model_type,
                'area_km2': node.area,
                'population': node.population,
                'population_density': node.population_density,
                'terrain': node.terrain,
                'terrain_confidence': node.terrain_confidence,
                'nucleus_x': node.nucleus.x if node.nucleus else None,
                'nucleus_y': node.nucleus.y if node.nucleus else None,
                'cadastral_ref': node.generation_parameters.get('cadastral_ref', ''),
                'refcat': node.generation_parameters.get('refcat', ''),
                'population_weight': node.generation_parameters.get('population_weight', 0),
                'built_area_m2': node.generation_parameters.get('built_area_m2', 0),
                'parcel_area_m2': node.generation_parameters.get('parcel_area_m2', 0),
                'generation_strategy': node.generation_parameters.get('generation_strategy', '')
            }
            data.append(row)
        
        return pd.DataFrame(data)
    
    def _nodes_to_geodataframe(self, nodes: List[Node]) -> gpd.GeoDataFrame:
        """Convert nodes to GeoDataFrame"""
        df = self._nodes_to_dataframe(nodes)
        
        # Create geometry from extension (parcel geometry)
        geometries = [node.extension for node in nodes]
        
        gdf = gpd.GeoDataFrame(df, geometry=geometries, crs='EPSG:25830')
        return gdf
