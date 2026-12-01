#!/usr/bin/env python3
"""
K-Means Clustering Model

Main orchestrator class for K-means clustering of population data.
Integrates all components: preprocessing, initialization, clustering, and evaluation.
"""

import numpy as np
import pandas as pd
import geopandas as gpd
from typing import Optional, List, Tuple, Dict, Union
from dataclasses import dataclass
from pathlib import Path
import json
import time
import logging

from .data_preprocessing import KMeansDataPreprocessor, PreprocessingResult
from .initialization import KMeansInitializer, InitializationMethod
from .clustering_core import KMeansClusteringCore, ClusteringResult
from .evaluation_metrics import KMeansEvaluator, EvaluationResult
from .voronoi_regions import VoronoiRegionsGenerator, VoronoiResult

logger = logging.getLogger(__name__)

@dataclass
class KMeansConfig:
    """Configuration for K-means clustering model"""
    k: Optional[int] = None  # Number of clusters (None for auto-selection)
    k_range: Tuple[int, int] = (2, 15)  # Range for optimal k search
    k_selection_method: str = "silhouette"  # "elbow", "silhouette", or "both"
    initialization_method: str = "kmeans++"  # "kmeans++", "random", "population_weighted"
    max_iterations: int = 300
    tolerance: float = 1e-4
    use_population_weights: bool = True
    min_population_threshold: float = 0.1
    n_trials: int = 3  # Number of trials per k value for evaluation
    random_state: Optional[int] = 42
    export_formats: List[str] = None
    generate_voronoi_regions: bool = True  # Generate Voronoi influence zones
    voronoi_buffer_factor: float = 0.1  # Buffer factor for Voronoi computation bounds
    
    def __post_init__(self):
        if self.export_formats is None:
            self.export_formats = ['csv', 'geojson', 'summary']

@dataclass
class KMeansResult:
    """Complete results from K-means clustering"""
    preprocessing_result: PreprocessingResult
    clustering_result: ClusteringResult
    evaluation_result: Optional[EvaluationResult]
    voronoi_result: Optional[VoronoiResult]
    final_k: int
    cluster_statistics: Dict
    quality_metrics: Dict
    processing_time: float
    config: KMeansConfig
    validation_results: Dict[str, bool]

class KMeansModel:
    """
    Complete K-means clustering model for population data.
    
    Orchestrates the full pipeline:
    1. Data preprocessing (scaling, filtering)
    2. Optimal k selection (if not specified)
    3. Centroid initialization
    4. Clustering execution
    5. Result evaluation and export
    """
    
    def __init__(self, config: Optional[KMeansConfig] = None):
        """
        Initialize K-means model.
        
        Args:
            config: Model configuration
        """
        self.config = config or KMeansConfig()
        
        # Initialize components
        self.preprocessor = KMeansDataPreprocessor(
            min_population_threshold=self.config.min_population_threshold
        )
        self.initializer = KMeansInitializer(random_state=self.config.random_state)
        self.clusterer = KMeansClusteringCore(
            max_iterations=self.config.max_iterations,
            tolerance=self.config.tolerance,
            use_population_weights=self.config.use_population_weights
        )
        self.evaluator = KMeansEvaluator()
        
        # Initialize Voronoi generator if enabled
        if self.config.generate_voronoi_regions:
            self.voronoi_generator = VoronoiRegionsGenerator(
                buffer_factor=self.config.voronoi_buffer_factor
            )
    
    def run_complete_model(self,
                          data_source: Union[str, gpd.GeoDataFrame, List],
                          population_column: str = 'population',
                          x_column: str = 'nucleus_x',
                          y_column: str = 'nucleus_y',
                          boundary_geometry: Optional[gpd.GeoDataFrame] = None) -> KMeansResult:
        """
        Run complete K-means clustering pipeline.
        
        Args:
            data_source: CSV path, GeoDataFrame, or list of Node objects
            population_column: Name of population column
            x_column: Name of X coordinate column (for CSV)
            y_column: Name of Y coordinate column (for CSV)
            boundary_geometry: Administrative boundary for Voronoi clipping
            
        Returns:
            KMeansResult with complete clustering results including Voronoi regions
        """
        logger.info("Starting complete K-means clustering pipeline...")
        start_time = time.time()
        
        try:
            # Step 1: Data Preprocessing
            logger.info("Step 1: Data Preprocessing")
            preprocessing_result = self._preprocess_data(
                data_source, population_column, x_column, y_column
            )
            
            # Step 2: Determine optimal k (if not specified)
            evaluation_result = None
            if self.config.k is None:
                logger.info(f"Step 2: Optimal k Selection using {self.config.k_selection_method} method")
                evaluation_result = self._find_optimal_k(preprocessing_result)
                final_k = self._get_optimal_k_from_evaluation(evaluation_result)
                if final_k is None:
                    logger.warning("Could not determine optimal k, using middle of range")
                    final_k = (self.config.k_range[0] + self.config.k_range[1]) // 2
            else:
                final_k = self.config.k
            
            logger.info(f"Using k = {final_k} clusters")
            
            # Step 3: Initialize centroids
            logger.info("Step 3: Centroid Initialization")
            init_method = self._get_initialization_method()
            population_weights = preprocessing_result.population_values if self.config.use_population_weights else None
            
            init_result = self.initializer.initialize_centroids(
                preprocessing_result.scaled_coordinates,
                final_k,
                init_method,
                population_weights
            )
            
            # Step 4: Perform clustering
            logger.info("Step 4: K-means Clustering")
            clustering_result = self.clusterer.fit_predict(
                preprocessing_result.scaled_coordinates,
                init_result.initial_centroids,
                population_weights
            )
            
            # Step 5: Calculate statistics and metrics
            logger.info("Step 5: Result Analysis")
            cluster_statistics = self.clusterer.get_cluster_statistics(
                preprocessing_result.scaled_coordinates,
                clustering_result,
                population_weights
            )
            
            quality_metrics = self.evaluator.get_clustering_quality_metrics(
                preprocessing_result.scaled_coordinates,
                clustering_result.cluster_assignments,
                clustering_result.final_centroids,
                population_weights
            )
            
            # Step 6: Generate Voronoi regions (if enabled)
            voronoi_result = None
            if self.config.generate_voronoi_regions:
                logger.info("Step 6: Voronoi Regions Generation")
                voronoi_result = self._generate_voronoi_regions(
                    clustering_result, preprocessing_result, boundary_geometry
                )
            
            # Step 7: Validate results
            validation_results = self._validate_results(
                preprocessing_result, clustering_result, final_k, voronoi_result
            )
            
            # Create complete result
            total_time = time.time() - start_time
            
            result = KMeansResult(
                preprocessing_result=preprocessing_result,
                clustering_result=clustering_result,
                evaluation_result=evaluation_result,
                voronoi_result=voronoi_result,
                final_k=final_k,
                cluster_statistics=cluster_statistics,
                quality_metrics=quality_metrics,
                processing_time=total_time,
                config=self.config,
                validation_results=validation_results
            )
            
            logger.info(f"K-means clustering completed successfully in {total_time:.2f} seconds")
            logger.info(f"Final k: {final_k}, WCSS: {clustering_result.final_wcss:.2f}")
            logger.info(f"Silhouette score: {quality_metrics['silhouette_score']:.3f}")
            if voronoi_result:
                logger.info(f"Voronoi regions: {voronoi_result.n_regions} zones covering {voronoi_result.total_area_covered/1_000_000:.2f} km²")
            
            return result
            
        except Exception as e:
            logger.error(f"K-means clustering failed: {e}")
            raise
    
    def _preprocess_data(self,
                        data_source: Union[str, gpd.GeoDataFrame, List],
                        population_column: str,
                        x_column: str,
                        y_column: str) -> PreprocessingResult:
        """Preprocess input data for clustering"""
        
        if isinstance(data_source, str):
            # CSV file path
            return self.preprocessor.preprocess_from_csv(
                data_source, population_column, x_column, y_column
            )
        elif isinstance(data_source, gpd.GeoDataFrame):
            # GeoDataFrame
            return self.preprocessor.preprocess_from_geodataframe(
                data_source, population_column
            )
        elif isinstance(data_source, list):
            # List of Node objects
            return self.preprocessor.preprocess_from_nodes(data_source)
        else:
            raise ValueError("Unsupported data source type")
    
    def _find_optimal_k(self, preprocessing_result: PreprocessingResult) -> EvaluationResult:
        """Find optimal number of clusters using elbow method"""
        
        population_weights = preprocessing_result.population_values if self.config.use_population_weights else None
        
        return self.evaluator.evaluate_k_range(
            preprocessing_result.scaled_coordinates,
            self.config.k_range,
            population_weights,
            self.config.initialization_method,
            self.config.max_iterations,
            self.config.n_trials,
            self.config.random_state,
            method=self.config.k_selection_method
        )
    
    def _get_initialization_method(self) -> InitializationMethod:
        """Convert string initialization method to enum"""
        method_map = {
            "kmeans++": InitializationMethod.KMEANS_PLUS_PLUS,
            "random": InitializationMethod.RANDOM,
            "population_weighted": InitializationMethod.POPULATION_WEIGHTED
        }
        return method_map.get(self.config.initialization_method, InitializationMethod.KMEANS_PLUS_PLUS)
    
    def _get_optimal_k_from_evaluation(self, evaluation_result: EvaluationResult) -> Optional[int]:
        """Extract optimal k based on the configured selection method"""
        
        if self.config.k_selection_method == "elbow":
            return evaluation_result.optimal_k_elbow
        elif self.config.k_selection_method == "silhouette":
            return evaluation_result.optimal_k_silhouette
        elif self.config.k_selection_method == "both":
            # Priority: Silhouette > Elbow (Silhouette is more robust)
            if evaluation_result.optimal_k_silhouette is not None:
                logger.info(f"Using Silhouette-based k={evaluation_result.optimal_k_silhouette} (score: {evaluation_result.best_silhouette_score:.3f})")
                if evaluation_result.optimal_k_elbow is not None:
                    logger.info(f"Elbow method suggested k={evaluation_result.optimal_k_elbow} (score: {evaluation_result.elbow_score:.3f})")
                return evaluation_result.optimal_k_silhouette
            else:
                logger.info("Falling back to Elbow method")
                return evaluation_result.optimal_k_elbow
        else:
            logger.warning(f"Unknown k selection method: {self.config.k_selection_method}")
            return evaluation_result.optimal_k_elbow
    
    def _generate_voronoi_regions(self,
                                 clustering_result: ClusteringResult,
                                 preprocessing_result: PreprocessingResult,
                                 boundary_geometry: Optional[gpd.GeoDataFrame] = None) -> VoronoiResult:
        """Generate Voronoi regions for cluster centroids"""
        
        # Transform centroids back to original coordinate system
        original_centroids = preprocessing_result.scaler.inverse_transform(
            clustering_result.final_centroids
        )
        
        # Extract boundary polygon if provided
        boundary_polygon = None
        if boundary_geometry is not None:
            if hasattr(boundary_geometry, 'geometry'):
                # GeoDataFrame - union all geometries
                from shapely.ops import unary_union
                boundary_polygon = unary_union(boundary_geometry.geometry.values)
            elif hasattr(boundary_geometry, 'area'):  # Shapely geometry
                boundary_polygon = boundary_geometry
        
        # Prepare cluster information for Voronoi regions
        cluster_info = {
            'cluster_size': clustering_result.cluster_sizes,
            'cluster_population': clustering_result.cluster_populations,
            'cluster_inertia': [
                self.clusterer.calculate_cluster_inertia(
                    preprocessing_result.scaled_coordinates,
                    clustering_result.cluster_assignments,
                    clustering_result.final_centroids[i],
                    i,
                    preprocessing_result.population_values if self.config.use_population_weights else None
                )
                for i in range(len(original_centroids))
            ]
        }
        
        # Generate Voronoi regions
        voronoi_result = self.voronoi_generator.generate_voronoi_regions(
            centroids=original_centroids,
            boundary_geometry=boundary_polygon,
            cluster_info=cluster_info
        )
        
        # Validate Voronoi result
        voronoi_validations = self.voronoi_generator.validate_voronoi_result(voronoi_result)
        if not voronoi_validations['overall_valid']:
            logger.warning("Voronoi regions validation failed - proceeding with results")
        
        return voronoi_result
    
    def _validate_results(self,
                         preprocessing_result: PreprocessingResult,
                         clustering_result: ClusteringResult,
                         final_k: int,
                         voronoi_result: Optional[VoronoiResult] = None) -> Dict[str, bool]:
        """Validate clustering results"""
        
        validations = {}
        
        # Preprocessing validation
        validations['preprocessing_valid'] = self.preprocessor.validate_preprocessing_result(preprocessing_result)
        
        # Clustering validations
        validations['k_in_range'] = self.config.k_range[0] <= final_k <= self.config.k_range[1]
        validations['converged'] = clustering_result.converged
        validations['valid_assignments'] = len(set(clustering_result.cluster_assignments)) == final_k
        validations['no_empty_clusters'] = all(size > 0 for size in clustering_result.cluster_sizes)
        
        # Voronoi validations (if applicable)
        if voronoi_result is not None:
            voronoi_validations = self.voronoi_generator.validate_voronoi_result(voronoi_result)
            validations['voronoi_valid'] = voronoi_validations['overall_valid']
            validations['voronoi_regions_count'] = voronoi_validations['regions_count_match']
        
        # Overall validation
        validations['overall_valid'] = all(validations.values())
        
        return validations
    
    def export_results(self, result: KMeansResult, output_dir: str) -> Dict[str, str]:
        """
        Export clustering results in multiple formats.
        
        Args:
            result: KMeansResult object
            output_dir: Output directory path
            
        Returns:
            Dictionary mapping format names to output file paths
        """
        logger.info(f"Exporting K-means results to {output_dir}")
        
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        
        exported_files = {}
        
        # Export clustered points as CSV
        if 'csv' in self.config.export_formats:
            csv_path = output_dir / "kmeans_clusters.csv"
            clustered_df = self._create_clustered_dataframe(result)
            clustered_df.to_csv(csv_path, index=False)
            exported_files['clusters_csv'] = str(csv_path)
        
        # Export clustered points as GeoJSON
        if 'geojson' in self.config.export_formats:
            geojson_path = output_dir / "kmeans_clusters.geojson"
            clustered_gdf = self._create_clustered_geodataframe(result)
            clustered_gdf.to_file(geojson_path, driver='GeoJSON')
            exported_files['clusters_geojson'] = str(geojson_path)
        
        # Export cluster centroids
        centroids_path = output_dir / "cluster_centroids.csv"
        centroids_df = self._create_centroids_dataframe(result)
        centroids_df.to_csv(centroids_path, index=False)
        exported_files['centroids_csv'] = str(centroids_path)
        
        # Export summary statistics
        if 'summary' in self.config.export_formats:
            summary_path = output_dir / "kmeans_summary.json"
            summary_data = self._create_summary_data(result)
            with open(summary_path, 'w') as f:
                json.dump(summary_data, f, indent=2, default=str)
            exported_files['summary'] = str(summary_path)
        
        # Export evaluation curves if evaluation was performed
        if result.evaluation_result is not None:
            if result.evaluation_result.evaluation_method in ['elbow', 'both']:
                elbow_path = output_dir / "elbow_curve.png"
                self.evaluator.plot_elbow_curve(
                    result.evaluation_result, str(elbow_path), show_plot=False
                )
                exported_files['elbow_curve'] = str(elbow_path)
            
            if result.evaluation_result.evaluation_method in ['silhouette', 'both']:
                eval_path = output_dir / "evaluation_curves.png"
                self.evaluator.plot_evaluation_curves(
                    result.evaluation_result, str(eval_path), show_plot=False
                )
                exported_files['evaluation_curves'] = str(eval_path)
        
        # Export Voronoi regions if generated
        if result.voronoi_result is not None:
            voronoi_files = self.voronoi_generator.export_voronoi_results(
                result.voronoi_result,
                str(output_dir),
                export_formats=['geojson', 'csv']
            )
            exported_files.update(voronoi_files)
        
        logger.info(f"Exported {len(exported_files)} result files")
        return exported_files
    
    def _create_clustered_dataframe(self, result: KMeansResult) -> pd.DataFrame:
        """Create DataFrame with clustered points"""
        
        # Get original coordinates
        original_coords = result.preprocessing_result.original_coordinates
        
        data = {
            'point_id': range(len(original_coords)),
            'x': original_coords[:, 0],
            'y': original_coords[:, 1],
            'population': result.preprocessing_result.population_values,
            'cluster_id': result.clustering_result.cluster_assignments,
            'distance_to_centroid': self._calculate_distances_to_assigned_centroids(result)
        }
        
        # Add original data if available
        if hasattr(result.preprocessing_result.points_gdf, 'columns'):
            for col in result.preprocessing_result.points_gdf.columns:
                if col not in ['geometry', 'x', 'y', 'population']:
                    data[col] = result.preprocessing_result.points_gdf[col].values
        
        # Add Voronoi region ID if available
        if result.voronoi_result is not None:
            data['voronoi_region_id'] = result.clustering_result.cluster_assignments
        
        # Add k-selection method information
        data['k_selection_method'] = result.config.k_selection_method
        if result.evaluation_result:
            if result.config.k_selection_method == 'silhouette' and result.evaluation_result.best_silhouette_score:
                data['selection_score'] = result.evaluation_result.best_silhouette_score
            elif result.config.k_selection_method == 'elbow' and result.evaluation_result.elbow_score:
                data['selection_score'] = result.evaluation_result.elbow_score
        
        return pd.DataFrame(data)
    
    def _create_clustered_geodataframe(self, result: KMeansResult) -> gpd.GeoDataFrame:
        """Create GeoDataFrame with clustered points"""
        
        df = self._create_clustered_dataframe(result)
        
        # Use original geometries if available, otherwise create from coordinates
        if hasattr(result.preprocessing_result.points_gdf, 'geometry'):
            geometries = result.preprocessing_result.points_gdf.geometry.values
        else:
            from shapely.geometry import Point
            geometries = [Point(x, y) for x, y in zip(df['x'], df['y'])]
        
        gdf = gpd.GeoDataFrame(df, geometry=geometries, crs='EPSG:25830')
        return gdf
    
    def _create_centroids_dataframe(self, result: KMeansResult) -> pd.DataFrame:
        """Create DataFrame with cluster centroids"""
        
        # Transform centroids back to original coordinate system
        original_centroids = result.preprocessing_result.scaler.inverse_transform(
            result.clustering_result.final_centroids
        )
        
        data = {
            'cluster_id': range(len(original_centroids)),
            'centroid_x': original_centroids[:, 0],
            'centroid_y': original_centroids[:, 1],
            'cluster_size': result.clustering_result.cluster_sizes,
            'cluster_population': result.clustering_result.cluster_populations,
            'cluster_inertia': [
                result.cluster_statistics[i]['inertia'] 
                for i in range(len(original_centroids))
            ]
        }
        
        # Add Voronoi region areas if available
        if result.voronoi_result is not None:
            data['voronoi_area_km2'] = [
                result.voronoi_result.clipped_regions.iloc[i]['clipped_area_km2']
                for i in range(len(original_centroids))
            ]
        
        # Add k-selection method information
        data['k_selection_method'] = result.config.k_selection_method
        if result.evaluation_result:
            if result.config.k_selection_method == 'silhouette' and result.evaluation_result.best_silhouette_score:
                data['optimal_k_score'] = result.evaluation_result.best_silhouette_score
            elif result.config.k_selection_method == 'elbow' and result.evaluation_result.elbow_score:
                data['optimal_k_score'] = result.evaluation_result.elbow_score
        
        return pd.DataFrame(data)
    
    def _calculate_distances_to_assigned_centroids(self, result: KMeansResult) -> np.ndarray:
        """Calculate distance from each point to its assigned centroid"""
        
        distances = []
        scaled_coords = result.preprocessing_result.scaled_coordinates
        centroids = result.clustering_result.final_centroids
        assignments = result.clustering_result.cluster_assignments
        
        for i, assignment in enumerate(assignments):
            point = scaled_coords[i]
            centroid = centroids[assignment]
            distance = np.linalg.norm(point - centroid)
            distances.append(distance)
        
        return np.array(distances)
    
    def _create_summary_data(self, result: KMeansResult) -> Dict:
        """Create comprehensive summary data"""
        
        return {
            'model_info': {
                'final_k': result.final_k,
                'initialization_method': result.config.initialization_method,
                'use_population_weights': result.config.use_population_weights,
                'processing_time_seconds': result.processing_time,
                'convergence_achieved': result.clustering_result.convergence_achieved,
                'n_iterations': result.clustering_result.n_iterations
            },
            'data_info': {
                'n_points': result.preprocessing_result.n_points,
                'total_population': result.preprocessing_result.total_population,
                'coordinate_bounds': result.preprocessing_result.coordinate_bounds,
                'min_population_threshold': result.config.min_population_threshold
            },
            'clustering_results': {
                'final_wcss': result.clustering_result.final_wcss,
                'silhouette_score': result.quality_metrics['silhouette_score'],
                'cluster_balance': result.quality_metrics['cluster_balance'],
                'cluster_sizes': result.clustering_result.cluster_sizes.tolist(),
                'cluster_populations': result.clustering_result.cluster_populations.tolist()
            },
            'evaluation_info': {
                'optimal_k_method': 'elbow_method' if result.evaluation_result else 'manual',
                'k_range_evaluated': result.config.k_range if result.evaluation_result else None,
                'elbow_score': result.evaluation_result.elbow_score if result.evaluation_result else None
            },
            'validation_results': result.validation_results,
            'cluster_statistics': result.cluster_statistics
        }
    
    def predict_new_points(self,
                          result: KMeansResult,
                          new_data: Union[np.ndarray, pd.DataFrame, gpd.GeoDataFrame]) -> np.ndarray:
        """
        Predict cluster assignments for new data points.
        
        Args:
            result: Trained KMeansResult
            new_data: New data points to classify
            
        Returns:
            Cluster assignments for new points
        """
        # Preprocess new data using same scaler
        if isinstance(new_data, (pd.DataFrame, gpd.GeoDataFrame)):
            if 'x' in new_data.columns and 'y' in new_data.columns:
                coordinates = new_data[['x', 'y']].values
            else:
                coordinates = np.column_stack([new_data.geometry.x, new_data.geometry.y])
        else:
            coordinates = new_data
        
        # Scale using same scaler
        scaled_coordinates = result.preprocessing_result.scaler.transform(coordinates)
        
        # Predict using trained centroids
        assignments = self.clusterer.predict(scaled_coordinates, result.clustering_result.final_centroids)
        
        return assignments
    
    def get_model_summary(self, result: KMeansResult) -> Dict:
        """Get comprehensive model summary"""
        return self._create_summary_data(result)
