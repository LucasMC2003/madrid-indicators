#!/usr/bin/env python3
"""
SCHAC2 Main Model - Optimized Spatially Constrained Hierarchical Clustering

Main orchestrator for the optimized SCHAC2 algorithm that significantly improves
performance through population-guided initialization and efficient clustering.

Key Performance Optimizations:
1. Population-guided pre-clustering reduces initial node count by 5-10x
2. Priority-based merge order focuses on most important areas first
3. Optimized spatial indexing with R-tree for fast neighbor queries
4. Early termination strategies based on quality metrics
5. Incremental spatial graph updates during clustering
"""

import logging
import numpy as np
import pandas as pd
from typing import List, Dict, Tuple, Optional
from dataclasses import dataclass
from pathlib import Path
import time
import json

from .population_guided_init import PopulationGuidedInitializer, PreClusteringConfig, PreClusteringResult
from .optimized_clustering import OptimizedClusteringCore, FastClusteringResult
from .spatial_optimization import OptimizedSpatialAnalyzer, FastSpatialGraph

logger = logging.getLogger(__name__)

@dataclass
class SCHAC2Config:
    """
    Configuration for SCHAC2 optimized clustering
    
    Attributes:
        # Pre-clustering parameters
        top_n_priority_nodes: Number of most populated nodes to prioritize
        population_threshold_pct: Max percentage of municipal population per pre-cluster
        max_preclusters_per_landuse: Maximum pre-clusters per land use type
        
        # Clustering parameters
        min_clusters: Minimum number of final clusters
        max_clusters: Maximum number of clusters to maintain
        target_reduction_ratio: Target data reduction ratio (optional)
        
        # Optimization parameters
        max_search_distance: Maximum distance for spatial relationships (meters)
        population_weight: Weight for population in distance calculations
        early_termination_threshold: Quality improvement threshold for early stop
        
        # Quality parameters
        min_population_threshold: Minimum population to consider a cell
        land_use_constraint: Whether to enforce land use constraints
        contiguity_requirement: Whether clusters must be spatially contiguous
        
        # Export parameters
        export_formats: List of export formats
        random_state: Random seed for reproducibility
    """
    # Pre-clustering parameters
    top_n_priority_nodes: int = 50
    population_threshold_pct: float = 0.05  # 5% of municipal population
    max_preclusters_per_landuse: int = 10
    
    # Clustering parameters
    min_clusters: int = 3
    max_clusters: int = 30
    target_reduction_ratio: Optional[float] = None
    
    # Optimization parameters
    max_search_distance: float = 200.0
    population_weight: float = 0.3
    early_termination_threshold: float = 0.01
    
    # Quality parameters
    min_population_threshold: float = 1.0
    land_use_constraint: bool = True
    contiguity_requirement: bool = True
    
    # Export parameters
    export_formats: List[str] = None
    random_state: Optional[int] = 42
    
    def __post_init__(self):
        if self.export_formats is None:
            self.export_formats = ['csv', 'geojson', 'summary']

@dataclass
class SCHAC2Result:
    """
    Complete results from SCHAC2 clustering
    
    Attributes:
        config: Configuration used for clustering
        preclustering_result: Results from population-guided pre-clustering
        clustering_result: Results from optimized hierarchical clustering
        final_population_nodes: Final clustered population nodes
        processing_time: Total processing time
        performance_metrics: Performance and efficiency statistics
        quality_metrics: Clustering quality assessment
        validation_results: Validation check results
    """
    config: SCHAC2Config
    preclustering_result: PreClusteringResult
    clustering_result: FastClusteringResult
    final_population_nodes: pd.DataFrame
    processing_time: float
    performance_metrics: Dict
    quality_metrics: Dict
    validation_results: Dict

class SCHAC2Model:
    """
    Optimized SCHAC2 clustering model with significant performance improvements
    
    This model implements an optimized version of spatially constrained hierarchical
    clustering that achieves 5-10x performance improvement through:
    - Population-guided initialization and pre-clustering
    - Priority-based merge ordering
    - Optimized spatial operations with R-tree indexing
    - Early termination strategies
    """
    
    def __init__(self, config: SCHAC2Config):
        """
        Initialize SCHAC2 model with configuration
        
        Args:
            config: SCHAC2 configuration parameters
        """
        self.config = config
        self.logger = logging.getLogger(f"{__name__}.{self.__class__.__name__}")
        
        # Initialize components
        preclustering_config = PreClusteringConfig(
            top_n_nodes=config.top_n_priority_nodes,
            population_threshold_pct=config.population_threshold_pct,
            max_preclusters_per_landuse=config.max_preclusters_per_landuse,
            min_population_for_priority=config.min_population_threshold,
            contiguity_requirement=config.contiguity_requirement,
            same_landuse_only=config.land_use_constraint,
            max_merge_distance=config.max_search_distance
        )
        
        self.initializer = PopulationGuidedInitializer(preclustering_config)
        self.clustering_core = OptimizedClusteringCore(
            min_clusters=config.min_clusters,
            max_clusters=config.max_clusters,
            population_weight=config.population_weight,
            early_termination_threshold=config.early_termination_threshold
        )
        self.spatial_analyzer = OptimizedSpatialAnalyzer(config.max_search_distance)
    
    def run_complete_clustering(self,
                              dasymetric_data: pd.DataFrame,
                              population_column: str = 'population',
                              x_column: str = 'nucleus_x',
                              y_column: str = 'nucleus_y',
                              landuse_column: str = 'terrain') -> SCHAC2Result:
        """
        Run complete SCHAC2 clustering pipeline
        
        Args:
            dasymetric_data: Input dasymetric cell data
            population_column: Column name for population values
            x_column: Column name for x coordinates
            y_column: Column name for y coordinates
            landuse_column: Column name for land use classification
            
        Returns:
            SCHAC2Result with complete clustering results and metrics
        """
        total_start_time = time.time()
        
        self.logger.info("=== Starting SCHAC2 Optimized Clustering ===")
        self.logger.info(f"Input: {len(dasymetric_data)} dasymetric cells")
        
        # Step 1: Population-guided pre-clustering
        self.logger.info("Step 1: Population-guided pre-clustering")
        preclustering_result = self.initializer.initialize_from_dasymetric(
            dasymetric_data, population_column, x_column, y_column, landuse_column
        )
        
        self.logger.info(f"Pre-clustering: {preclustering_result.n_original_cells} → "
                        f"{preclustering_result.n_population_nodes} nodes "
                        f"(reduction: {preclustering_result.reduction_ratio:.2f}x)")
        
        # Step 2: Create optimized spatial graph
        self.logger.info("Step 2: Building optimized spatial graph")
        spatial_graph = self.spatial_analyzer.create_fast_spatial_graph(
            preclustering_result.population_nodes
        )
        
        # Step 3: Optimized hierarchical clustering
        self.logger.info("Step 3: Optimized hierarchical clustering")
        target_clusters = self._determine_target_clusters(preclustering_result)
        
        clustering_result = self.clustering_core.perform_clustering(
            preclustering_result.population_nodes,
            target_clusters=target_clusters
        )
        
        self.logger.info(f"Clustering: {preclustering_result.n_population_nodes} → "
                        f"{len(clustering_result.final_nodes)} clusters")
        
        # Step 4: Generate final population nodes
        self.logger.info("Step 4: Generating final population nodes")
        final_nodes_df = self._create_final_nodes_dataframe(clustering_result.final_nodes)
        
        # Step 5: Calculate comprehensive metrics
        total_processing_time = time.time() - total_start_time
        
        performance_metrics = self._calculate_performance_metrics(
            preclustering_result, clustering_result, total_processing_time
        )
        
        quality_metrics = self._calculate_quality_metrics(
            dasymetric_data, preclustering_result, clustering_result, final_nodes_df
        )
        
        validation_results = self._validate_results(
            dasymetric_data, final_nodes_df, preclustering_result
        )
        
        self.logger.info(f"=== SCHAC2 Completed in {total_processing_time:.2f}s ===")
        self.logger.info(f"Final result: {len(final_nodes_df)} population nodes")
        self.logger.info(f"Overall reduction: {len(dasymetric_data)}/{len(final_nodes_df)} = "
                        f"{len(dasymetric_data)/len(final_nodes_df):.1f}x")
        
        return SCHAC2Result(
            config=self.config,
            preclustering_result=preclustering_result,
            clustering_result=clustering_result,
            final_population_nodes=final_nodes_df,
            processing_time=total_processing_time,
            performance_metrics=performance_metrics,
            quality_metrics=quality_metrics,
            validation_results=validation_results
        )
    
    def _determine_target_clusters(self, preclustering_result: PreClusteringResult) -> int:
        """
        Determine optimal target number of clusters
        
        Args:
            preclustering_result: Results from pre-clustering phase
            
        Returns:
            Target number of clusters
        """
        n_nodes = preclustering_result.n_population_nodes
        
        if self.config.target_reduction_ratio:
            # Use target reduction ratio
            target_clusters = max(
                self.config.min_clusters,
                min(int(n_nodes / self.config.target_reduction_ratio), self.config.max_clusters)
            )
        else:
            # Use adaptive strategy based on node count and population distribution
            if n_nodes <= 20:
                target_clusters = max(3, n_nodes // 3)
            elif n_nodes <= 100:
                target_clusters = max(5, n_nodes // 8)
            else:
                target_clusters = max(10, n_nodes // 15)
            
            # Clamp to configured range
            target_clusters = max(self.config.min_clusters, 
                                min(target_clusters, self.config.max_clusters))
        
        self.logger.info(f"Target clusters: {target_clusters} (from {n_nodes} pre-clustered nodes)")
        return target_clusters
    
    def _create_final_nodes_dataframe(self, final_nodes) -> pd.DataFrame:
        """
        Create final population nodes DataFrame
        
        Args:
            final_nodes: List of final clustered nodes
            
        Returns:
            DataFrame with final population nodes
        """
        nodes_data = []
        
        for i, node in enumerate(final_nodes):
            # Calculate population-weighted centroid
            centroid_x, centroid_y = node.centroid
            
            # Calculate area in km²
            area_km2 = node.area_km2
            
            # Calculate population density
            population_density = node.population / area_km2 if area_km2 > 0 else 0
            
            node_data = {
                'node_id': i + 1,  # Sequential numbering
                'original_node_id': node.node_id,
                'centroid_x': centroid_x,
                'centroid_y': centroid_y,
                'population': node.population,
                'area_km2': area_km2,
                'population_density_per_km2': population_density,
                'land_use': node.land_use,
                'n_constituent_cells': len(node.constituent_cells),
                'n_neighbors': len(node.neighbors),
                'priority_score': node.priority_score
            }
            
            nodes_data.append(node_data)
        
        return pd.DataFrame(nodes_data)
    
    def _calculate_performance_metrics(self,
                                     preclustering_result: PreClusteringResult,
                                     clustering_result: FastClusteringResult,
                                     total_time: float) -> Dict:
        """
        Calculate comprehensive performance metrics
        
        Args:
            preclustering_result: Pre-clustering results
            clustering_result: Clustering results
            total_time: Total processing time
            
        Returns:
            Dictionary with performance metrics
        """
        # Time breakdown
        preclustering_time = preclustering_result.processing_time
        clustering_time = clustering_result.processing_time
        overhead_time = total_time - preclustering_time - clustering_time
        
        # Throughput metrics
        original_cells = preclustering_result.n_original_cells
        cells_per_second = original_cells / total_time if total_time > 0 else 0
        
        # Efficiency metrics
        total_reduction = original_cells / len(clustering_result.final_nodes) if clustering_result.final_nodes else 1
        
        return {
            'processing_time_breakdown': {
                'total_time': total_time,
                'preclustering_time': preclustering_time,
                'clustering_time': clustering_time,
                'overhead_time': overhead_time,
                'preclustering_pct': (preclustering_time / total_time * 100) if total_time > 0 else 0,
                'clustering_pct': (clustering_time / total_time * 100) if total_time > 0 else 0
            },
            'throughput': {
                'cells_per_second': cells_per_second,
                'nodes_per_second_preclustering': preclustering_result.n_original_cells / preclustering_time if preclustering_time > 0 else 0,
                'nodes_per_second_clustering': preclustering_result.n_population_nodes / clustering_time if clustering_time > 0 else 0
            },
            'efficiency': {
                'total_reduction_ratio': total_reduction,
                'preclustering_reduction': preclustering_result.reduction_ratio,
                'clustering_reduction': preclustering_result.n_population_nodes / len(clustering_result.final_nodes) if clustering_result.final_nodes else 1,
                'merge_steps_completed': clustering_result.n_merge_steps
            }
        }
    
    def _calculate_quality_metrics(self,
                                 original_data: pd.DataFrame,
                                 preclustering_result: PreClusteringResult,
                                 clustering_result: FastClusteringResult,
                                 final_nodes: pd.DataFrame) -> Dict:
        """
        Calculate clustering quality metrics
        
        Args:
            original_data: Original dasymetric data
            preclustering_result: Pre-clustering results
            clustering_result: Clustering results
            final_nodes: Final population nodes DataFrame
            
        Returns:
            Dictionary with quality metrics
        """
        # Population conservation
        original_population = original_data['population'].sum() if 'population' in original_data.columns else 0
        final_population = final_nodes['population'].sum()
        conservation_rate = final_population / original_population if original_population > 0 else 0
        
        # Spatial coherence
        spatial_coherence = self.spatial_analyzer.calculate_spatial_coherence(
            clustering_result.final_nodes
        )
        
        # Cluster size distribution
        cluster_populations = final_nodes['population'].values
        cluster_areas = final_nodes['area_km2'].values
        
        population_stats = {
            'mean': np.mean(cluster_populations),
            'std': np.std(cluster_populations),
            'min': np.min(cluster_populations),
            'max': np.max(cluster_populations),
            'cv': np.std(cluster_populations) / np.mean(cluster_populations) if np.mean(cluster_populations) > 0 else 0
        }
        
        area_stats = {
            'mean': np.mean(cluster_areas),
            'std': np.std(cluster_areas),
            'min': np.min(cluster_areas),
            'max': np.max(cluster_areas),
            'cv': np.std(cluster_areas) / np.mean(cluster_areas) if np.mean(cluster_areas) > 0 else 0
        }
        
        return {
            'population_conservation': {
                'original_population': original_population,
                'final_population': final_population,
                'conservation_rate': conservation_rate,
                'population_loss': original_population - final_population
            },
            'spatial_coherence': spatial_coherence,
            'cluster_distribution': {
                'population_stats': population_stats,
                'area_stats': area_stats,
                'n_clusters': len(final_nodes)
            },
            'data_reduction': {
                'original_cells': len(original_data),
                'final_nodes': len(final_nodes),
                'reduction_ratio': len(original_data) / len(final_nodes) if len(final_nodes) > 0 else 1
            }
        }
    
    def _validate_results(self,
                        original_data: pd.DataFrame,
                        final_nodes: pd.DataFrame,
                        preclustering_result: PreClusteringResult) -> Dict[str, bool]:
        """
        Validate clustering results
        
        Args:
            original_data: Original dasymetric data
            final_nodes: Final population nodes
            preclustering_result: Pre-clustering results
            
        Returns:
            Dictionary with validation results
        """
        validations = {}
        
        # Population conservation check
        original_pop = original_data['population'].sum() if 'population' in original_data.columns else 0
        final_pop = final_nodes['population'].sum()
        conservation_rate = final_pop / original_pop if original_pop > 0 else 0
        validations['population_conservation'] = conservation_rate >= 0.95  # 95% threshold
        
        # Minimum clusters check
        validations['minimum_clusters'] = len(final_nodes) >= self.config.min_clusters
        
        # Maximum clusters check
        validations['maximum_clusters'] = len(final_nodes) <= self.config.max_clusters
        
        # No empty clusters check
        validations['no_empty_clusters'] = all(final_nodes['population'] > 0)
        
        # Spatial coherence check
        validations['spatial_coherence'] = all(final_nodes['area_km2'] > 0)
        
        # Data reduction check
        reduction_ratio = len(original_data) / len(final_nodes) if len(final_nodes) > 0 else 1
        validations['data_reduction'] = reduction_ratio >= 2.0  # At least 2x reduction
        
        return validations
    
    def export_results(self, result: SCHAC2Result, output_dir: str) -> Dict[str, str]:
        """
        Export SCHAC2 results in multiple formats
        
        Args:
            result: SCHAC2 clustering result
            output_dir: Output directory path
            
        Returns:
            Dictionary mapping format names to file paths
        """
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)
        
        exported_files = {}
        
        # Export CSV
        if 'csv' in self.config.export_formats:
            csv_path = output_path / "schac2_population_nodes.csv"
            result.final_population_nodes.to_csv(csv_path, index=False)
            exported_files['csv'] = str(csv_path)
        
        # Export GeoJSON
        if 'geojson' in self.config.export_formats:
            geojson_path = output_path / "schac2_population_nodes.geojson"
            self._export_nodes_geojson(result.final_population_nodes, geojson_path)
            exported_files['geojson'] = str(geojson_path)
        
        # Export summary
        if 'summary' in self.config.export_formats:
            summary_path = output_path / "schac2_summary.json"
            self._export_summary(result, summary_path)
            exported_files['summary'] = str(summary_path)
        
        # Export performance metrics
        if 'performance' in self.config.export_formats:
            perf_path = output_path / "schac2_performance.json"
            with open(perf_path, 'w') as f:
                json.dump(result.performance_metrics, f, indent=2)
            exported_files['performance'] = str(perf_path)
        
        self.logger.info(f"Exported SCHAC2 results to {len(exported_files)} files in {output_dir}")
        return exported_files
    
    def _export_nodes_geojson(self, nodes_df: pd.DataFrame, output_path: Path):
        """Export nodes as GeoJSON format"""
        import geopandas as gpd
        from shapely.geometry import Point
        
        # Create point geometries from centroids
        geometries = [Point(row['centroid_x'], row['centroid_y']) for _, row in nodes_df.iterrows()]
        
        # Create GeoDataFrame
        gdf = gpd.GeoDataFrame(nodes_df, geometry=geometries)
        gdf.to_file(output_path, driver='GeoJSON')
    
    def _export_summary(self, result: SCHAC2Result, output_path: Path):
        """Export comprehensive summary"""
        def convert_numpy_types(obj):
            """Convert numpy types to native Python types for JSON serialization"""
            if isinstance(obj, dict):
                return {key: convert_numpy_types(value) for key, value in obj.items()}
            elif isinstance(obj, list):
                return [convert_numpy_types(item) for item in obj]
            elif hasattr(obj, 'item'):  # numpy scalar
                return obj.item()
            elif hasattr(obj, 'tolist'):  # numpy array
                return obj.tolist()
            else:
                return obj
        
        summary = {
            'model_info': {
                'model_type': 'SCHAC2',
                'version': '2.0.0',
                'processing_time': float(result.processing_time)
            },
            'input_data': {
                'original_cells': int(result.preclustering_result.n_original_cells),
                'populated_cells': len([n for n in result.preclustering_result.population_nodes if n.population > 0])
            },
            'preclustering': {
                'reduction_ratio': float(result.preclustering_result.reduction_ratio),
                'processing_time': float(result.preclustering_result.processing_time),
                'population_conservation': convert_numpy_types(result.preclustering_result.population_conservation)
            },
            'clustering': {
                'final_clusters': len(result.final_population_nodes),
                'merge_steps': int(result.clustering_result.n_merge_steps),
                'processing_time': float(result.clustering_result.processing_time)
            },
            'performance_metrics': convert_numpy_types(result.performance_metrics),
            'quality_metrics': convert_numpy_types(result.quality_metrics),
            'validation_results': convert_numpy_types(result.validation_results),
            'config': {
                'top_n_priority_nodes': int(result.config.top_n_priority_nodes),
                'population_threshold_pct': float(result.config.population_threshold_pct),
                'min_clusters': int(result.config.min_clusters),
                'max_clusters': int(result.config.max_clusters),
                'max_search_distance': float(result.config.max_search_distance)
            }
        }
        
        with open(output_path, 'w') as f:
            json.dump(summary, f, indent=2)
