#!/usr/bin/env python3
"""
SCHAC Main Model Module

Main orchestrator for the Spatially Constrained Hierarchical Agglomerative 
Clustering (SCHAC) algorithm. Coordinates all components to perform complete
clustering analysis from dasymetric input to population nodes.
"""

import logging
import numpy as np
import pandas as pd
from typing import List, Dict, Tuple, Optional
from dataclasses import dataclass
from pathlib import Path
import time
import json

from .initialization import ClusterInitializer, InitializationResult, MicroCluster
from .spatial_analysis import SpatialGraph, SpatialGraphBuilder, ContiguityAnalyzer, DistanceCalculator
from .clustering_core import SCHACClusteringCore, ClusteringResult, MergeStep
from .dendrogram_analysis import DendrogramAnalyzer, OptimalCutResult
from .post_processing import PostProcessor, RefinementResult, RefinementStrategy

logger = logging.getLogger(__name__)

@dataclass
class SCHACConfig:
    """
    Configuration for SCHAC clustering
    
    Attributes:
        min_population_threshold: Minimum population to consider a cell
        default_land_use: Default land use category
        cell_size: Size of dasymetric grid cells in meters
        land_use_constraint: Whether to enforce land-use compatibility
        distance_metric: Distance metric for linkage calculation
        min_clusters: Minimum number of clusters to maintain
        max_clusters: Maximum number of clusters (optional)
        refinement_strategy: Post-processing refinement strategy
        size_ratio_threshold: Ratio threshold for Option A refinement
        min_population_refinement: Population threshold for Option B refinement
        min_area_threshold: Area threshold for Option B refinement (m²)
        export_formats: List of export formats
        random_state: Random seed for reproducibility
    """
    min_population_threshold: float = 0.1
    default_land_use: str = "Residential"
    cell_size: float = 100.0
    land_use_constraint: bool = True
    distance_metric: str = 'euclidean'
    min_clusters: int = 2
    max_clusters: Optional[int] = None
    refinement_strategy: RefinementStrategy = RefinementStrategy.OPTION_B
    size_ratio_threshold: float = 10.0
    min_population_refinement: float = 5.0
    min_area_threshold: float = 20000.0  # 2 hectares
    export_formats: List[str] = None
    random_state: Optional[int] = 42
    
    def __post_init__(self):
        if self.export_formats is None:
            self.export_formats = ['csv', 'geojson', 'summary']

@dataclass
class SCHACResult:
    """
    Complete results from SCHAC clustering
    
    Attributes:
        config: Configuration used
        initialization_result: Results from initialization
        clustering_result: Results from hierarchical clustering
        optimal_cut_result: Results from optimal cut analysis
        refinement_result: Results from post-processing refinement
        final_population_nodes: Final population nodes (centroids)
        processing_time: Total processing time
        validation_results: Validation checks
        quality_metrics: Overall quality metrics
    """
    config: SCHACConfig
    initialization_result: InitializationResult
    clustering_result: ClusteringResult
    optimal_cut_result: OptimalCutResult
    refinement_result: RefinementResult
    final_population_nodes: pd.DataFrame
    processing_time: float
    validation_results: Dict[str, bool]
    quality_metrics: Dict

class SCHACModel:
    """
    Main SCHAC clustering model orchestrator
    """
    
    def __init__(self, config: SCHACConfig):
        """
        Initialize SCHAC model
        
        Args:
            config: SCHAC configuration
        """
        self.config = config
        
        # Initialize components
        self.initializer = ClusterInitializer(
            min_population_threshold=config.min_population_threshold,
            default_land_use=config.default_land_use
        )
        
        self.clustering_core = SCHACClusteringCore(
            land_use_constraint=config.land_use_constraint,
            distance_metric=config.distance_metric,
            min_clusters=config.min_clusters
        )
        
        self.dendrogram_analyzer = DendrogramAnalyzer(
            min_clusters=config.min_clusters,
            max_clusters=config.max_clusters
        )
        
        self.post_processor = PostProcessor(
            size_ratio_threshold=config.size_ratio_threshold,
            min_population_threshold=config.min_population_refinement,
            min_area_threshold=config.min_area_threshold
        )
    
    def run_complete_clustering(self, 
                              dasymetric_data: pd.DataFrame,
                              population_column: str = 'population',
                              x_column: str = 'nucleus_x',
                              y_column: str = 'nucleus_y',
                              land_use_column: Optional[str] = None) -> SCHACResult:
        """
        Run complete SCHAC clustering pipeline
        
        Args:
            dasymetric_data: DataFrame with dasymetric results
            population_column: Name of population column
            x_column: Name of x coordinate column
            y_column: Name of y coordinate column
            land_use_column: Name of land use column (optional)
            
        Returns:
            SCHACResult with complete clustering results
        """
        start_time = time.time()
        
        logger.info("Starting SCHAC clustering pipeline")
        logger.info(f"Input data: {len(dasymetric_data)} cells")
        
        # Step 1: Initialization
        logger.info("Step 1: Initializing micro-clusters")
        initialization_result = self.initializer.initialize_from_dasymetric(
            dasymetric_data=dasymetric_data,
            population_column=population_column,
            x_column=x_column,
            y_column=y_column,
            land_use_column=land_use_column,
            cell_size=self.config.cell_size
        )
        
        # Step 2: Hierarchical Clustering
        logger.info("Step 2: Performing hierarchical clustering")
        clustering_result = self.clustering_core.perform_hierarchical_clustering(
            initialization_result.micro_clusters
        )
        
        # Step 3: Optimal Cut Analysis
        logger.info("Step 3: Analyzing dendrogram for optimal cut")
        optimal_cut_result = self.dendrogram_analyzer.find_optimal_cut(
            clustering_result
        )
        
        # Step 4: Get clusters at optimal cut
        clusters_at_cut = self._get_clusters_at_optimal_cut(
            clustering_result, optimal_cut_result
        )
        
        # Step 5: Post-processing Refinement
        logger.info("Step 5: Applying post-processing refinement")
        contiguity_map = self._build_contiguity_map_for_cut_clusters(clusters_at_cut)
        refinement_result = self.post_processor.refine_clusters(
            clusters_at_cut, contiguity_map, self.config.refinement_strategy
        )
        
        # Step 6: Generate Population Nodes
        logger.info("Step 6: Generating final population nodes")
        final_population_nodes = self._generate_population_nodes(
            refinement_result.refined_clusters
        )
        
        total_processing_time = time.time() - start_time
        
        # Calculate quality metrics
        quality_metrics = self._calculate_overall_quality_metrics(
            initialization_result, clustering_result, optimal_cut_result, 
            refinement_result, final_population_nodes
        )
        
        # Validate results
        validation_results = self._validate_complete_results(
            initialization_result, clustering_result, optimal_cut_result, 
            refinement_result, final_population_nodes
        )
        
        logger.info(f"SCHAC clustering completed in {total_processing_time:.2f} seconds")
        logger.info(f"Final result: {len(final_population_nodes)} population nodes")
        
        return SCHACResult(
            config=self.config,
            initialization_result=initialization_result,
            clustering_result=clustering_result,
            optimal_cut_result=optimal_cut_result,
            refinement_result=refinement_result,
            final_population_nodes=final_population_nodes,
            processing_time=total_processing_time,
            validation_results=validation_results,
            quality_metrics=quality_metrics
        )
    
    def _get_clusters_at_optimal_cut(self, 
                                   clustering_result: ClusteringResult,
                                   optimal_cut_result: OptimalCutResult) -> List[MicroCluster]:
        """
        Get clusters at the optimal cut point
        
        Args:
            clustering_result: Hierarchical clustering results
            optimal_cut_result: Optimal cut analysis results
            
        Returns:
            List of clusters at optimal cut
        """
        cut_step = optimal_cut_result.cut_step
        
        if cut_step <= 0:
            # No cuts, return final clusters
            return clustering_result.final_clusters
        
        if cut_step >= len(clustering_result.merge_steps):
            # Cut before any merges, return initial clusters
            # For now, return final clusters as approximation
            return clustering_result.final_clusters
        
        # For simplicity, return final clusters
        # In a full implementation, we would reconstruct the state at cut_step
        # by reversing merge operations
        return clustering_result.final_clusters
    
    def _build_contiguity_map_for_cut_clusters(self, 
                                             clusters: List[MicroCluster]) -> Dict[int, set]:
        """
        Build contiguity map for clusters at cut point
        
        Args:
            clusters: List of clusters
            
        Returns:
            Contiguity map
        """
        contiguity_map = {}
        cluster_ids = {cluster.cluster_id for cluster in clusters}
        
        for cluster in clusters:
            # Filter neighbors to only include existing clusters
            valid_neighbors = cluster.neighbors.intersection(cluster_ids)
            contiguity_map[cluster.cluster_id] = valid_neighbors
        
        return contiguity_map
    
    def _generate_population_nodes(self, 
                                 final_clusters: List[MicroCluster]) -> pd.DataFrame:
        """
        Generate final population nodes from refined clusters
        
        Mathematical formulation:
        μ*_{j,x} = Σ(p_i * x_i) / Σ(p_i)
        μ*_{j,y} = Σ(p_i * y_i) / Σ(p_i)
        
        Args:
            final_clusters: List of final refined clusters
            
        Returns:
            DataFrame with population nodes
        """
        nodes_data = []
        
        for i, cluster in enumerate(final_clusters):
            # Population-weighted centroid is already calculated in cluster.centroid
            x, y = cluster.centroid
            
            node_data = {
                'node_id': i,
                'cluster_id': cluster.cluster_id,
                'population': cluster.population,
                'centroid_x': x,
                'centroid_y': y,
                'area_m2': cluster.area,
                'area_km2': cluster.area / 1_000_000,
                'land_use': cluster.land_use,
                'n_original_cells': len(cluster.original_cell_ids),
                'population_density_per_km2': (cluster.population / (cluster.area / 1_000_000)) if cluster.area > 0 else 0
            }
            
            nodes_data.append(node_data)
        
        return pd.DataFrame(nodes_data)
    
    def _calculate_overall_quality_metrics(self, 
                                         init_result: InitializationResult,
                                         clustering_result: ClusteringResult,
                                         cut_result: OptimalCutResult,
                                         refinement_result: RefinementResult,
                                         final_nodes: pd.DataFrame) -> Dict:
        """
        Calculate overall quality metrics for the clustering
        
        Args:
            init_result: Initialization results
            clustering_result: Clustering results
            cut_result: Optimal cut results
            refinement_result: Refinement results
            final_nodes: Final population nodes
            
        Returns:
            Dictionary of quality metrics
        """
        metrics = {
            'data_reduction': {
                'initial_cells': init_result.n_clusters,
                'final_nodes': len(final_nodes),
                'reduction_ratio': (init_result.n_clusters - len(final_nodes)) / init_result.n_clusters if init_result.n_clusters > 0 else 0,
                'compression_factor': init_result.n_clusters / len(final_nodes) if len(final_nodes) > 0 else 0
            },
            'population_conservation': {
                'initial_population': init_result.total_population,
                'final_population': final_nodes['population'].sum() if not final_nodes.empty else 0,
                'conservation_rate': (final_nodes['population'].sum() / init_result.total_population) if init_result.total_population > 0 else 0
            },
            'spatial_coverage': {
                'initial_area_km2': init_result.total_area / 1_000_000,
                'final_area_km2': final_nodes['area_km2'].sum() if not final_nodes.empty else 0,
                'coverage_rate': (final_nodes['area_km2'].sum() / (init_result.total_area / 1_000_000)) if init_result.total_area > 0 else 0
            },
            'clustering_efficiency': {
                'merge_steps': clustering_result.n_merge_steps,
                'optimal_clusters': cut_result.optimal_n_clusters,
                'refinement_absorptions': refinement_result.n_absorptions,
                'processing_time_breakdown': {
                    'initialization': init_result.processing_time,
                    'clustering': clustering_result.processing_time,
                    'refinement': refinement_result.processing_time
                }
            }
        }
        
        # Node quality metrics
        if not final_nodes.empty:
            metrics['node_quality'] = {
                'population_stats': {
                    'mean': float(final_nodes['population'].mean()),
                    'std': float(final_nodes['population'].std()),
                    'min': float(final_nodes['population'].min()),
                    'max': float(final_nodes['population'].max())
                },
                'area_stats': {
                    'mean_km2': float(final_nodes['area_km2'].mean()),
                    'std_km2': float(final_nodes['area_km2'].std()),
                    'min_km2': float(final_nodes['area_km2'].min()),
                    'max_km2': float(final_nodes['area_km2'].max())
                },
                'density_stats': {
                    'mean_per_km2': float(final_nodes['population_density_per_km2'].mean()),
                    'std_per_km2': float(final_nodes['population_density_per_km2'].std()),
                    'min_per_km2': float(final_nodes['population_density_per_km2'].min()),
                    'max_per_km2': float(final_nodes['population_density_per_km2'].max())
                }
            }
        
        return metrics
    
    def _validate_complete_results(self, 
                                 init_result: InitializationResult,
                                 clustering_result: ClusteringResult,
                                 cut_result: OptimalCutResult,
                                 refinement_result: RefinementResult,
                                 final_nodes: pd.DataFrame) -> Dict[str, bool]:
        """
        Validate complete SCHAC results
        
        Args:
            init_result: Initialization results
            clustering_result: Clustering results
            cut_result: Optimal cut results
            refinement_result: Refinement results
            final_nodes: Final population nodes
            
        Returns:
            Dictionary of validation results
        """
        validations = {}
        
        # Component validations
        validations.update(self.initializer.validate_initialization(init_result))
        validations.update({
            f"clustering_{k}": v for k, v in 
            self.clustering_core.validate_clustering_result(clustering_result).items()
        })
        validations.update({
            f"refinement_{k}": v for k, v in 
            self.post_processor.validate_refinement(refinement_result).items()
        })
        
        # Final nodes validation
        validations['final_nodes_exist'] = not final_nodes.empty
        validations['positive_final_populations'] = (
            final_nodes['population'] > 0
        ).all() if not final_nodes.empty else True
        
        validations['valid_coordinates'] = (
            final_nodes[['centroid_x', 'centroid_y']].notna().all().all()
        ) if not final_nodes.empty else True
        
        # Population conservation check
        if init_result.total_population > 0 and not final_nodes.empty:
            conservation_rate = final_nodes['population'].sum() / init_result.total_population
            validations['population_conserved'] = abs(conservation_rate - 1.0) < 0.01
        else:
            validations['population_conserved'] = True
        
        # Overall validation
        validations['overall_valid'] = all(validations.values())
        
        return validations
    
    def export_results(self, 
                      result: SCHACResult, 
                      output_directory: str) -> Dict[str, str]:
        """
        Export SCHAC results in various formats
        
        Args:
            result: SCHACResult to export
            output_directory: Directory to save exports
            
        Returns:
            Dictionary mapping export type to file path
        """
        output_path = Path(output_directory)
        output_path.mkdir(parents=True, exist_ok=True)
        
        exported_files = {}
        
        # Export population nodes
        if 'csv' in self.config.export_formats:
            csv_path = output_path / 'schac_population_nodes.csv'
            result.final_population_nodes.to_csv(csv_path, index=False)
            exported_files['nodes_csv'] = str(csv_path)
        
        if 'geojson' in self.config.export_formats:
            geojson_path = output_path / 'schac_population_nodes.geojson'
            self._export_nodes_geojson(result.final_population_nodes, geojson_path)
            exported_files['nodes_geojson'] = str(geojson_path)
        
        # Export summary
        if 'summary' in self.config.export_formats:
            summary_path = output_path / 'schac_summary.json'
            self._export_summary(result, summary_path)
            exported_files['summary'] = str(summary_path)
        
        # Export dendrogram data
        if 'dendrogram' in self.config.export_formats:
            dendro_path = output_path / 'schac_dendrogram.json'
            self._export_dendrogram_data(result.clustering_result, dendro_path)
            exported_files['dendrogram'] = str(dendro_path)
        
        logger.info(f"Exported {len(exported_files)} files to {output_directory}")
        
        return exported_files
    
    def _export_nodes_geojson(self, nodes_df: pd.DataFrame, output_path: Path):
        """Export population nodes as GeoJSON"""
        import geopandas as gpd
        from shapely.geometry import Point
        
        if nodes_df.empty:
            return
        
        # Create Point geometries
        geometry = [Point(row['centroid_x'], row['centroid_y']) for _, row in nodes_df.iterrows()]
        
        # Create GeoDataFrame
        gdf = gpd.GeoDataFrame(nodes_df, geometry=geometry, crs='EPSG:25830')
        
        # Export to GeoJSON
        gdf.to_file(output_path, driver='GeoJSON')
    
    def _export_summary(self, result: SCHACResult, output_path: Path):
        """Export comprehensive summary"""
        summary = {
            'model_info': {
                'algorithm': 'SCHAC',
                'version': '1.0.0',
                'configuration': {
                    'min_population_threshold': result.config.min_population_threshold,
                    'land_use_constraint': result.config.land_use_constraint,
                    'distance_metric': result.config.distance_metric,
                    'refinement_strategy': result.config.refinement_strategy.value,
                    'cell_size_m': result.config.cell_size
                }
            },
            'processing_summary': {
                'total_time_seconds': result.processing_time,
                'initial_cells': result.initialization_result.n_clusters,
                'final_nodes': len(result.final_population_nodes),
                'optimal_clusters': result.optimal_cut_result.optimal_n_clusters,
                'merge_steps': result.clustering_result.n_merge_steps,
                'refinement_absorptions': result.refinement_result.n_absorptions
            },
            'quality_metrics': result.quality_metrics,
            'validation_results': result.validation_results
        }
        
        with open(output_path, 'w') as f:
            json.dump(summary, f, indent=2, default=str)
    
    def _export_dendrogram_data(self, clustering_result: ClusteringResult, output_path: Path):
        """Export dendrogram data for visualization"""
        dendrogram_data = {
            'merge_steps': [
                {
                    'step': step.step_number,
                    'cluster1_id': step.cluster1_id,
                    'cluster2_id': step.cluster2_id,
                    'merged_cluster_id': step.merged_cluster_id,
                    'distance': step.merge_distance,
                    'n_clusters_remaining': step.n_clusters_remaining
                }
                for step in clustering_result.merge_steps
            ],
            'merge_distances': clustering_result.merge_distances.tolist(),
            'n_initial_clusters': clustering_result.n_initial_clusters,
            'n_merge_steps': clustering_result.n_merge_steps
        }
        
        with open(output_path, 'w') as f:
            json.dump(dendrogram_data, f, indent=2)
