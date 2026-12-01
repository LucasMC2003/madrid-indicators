"""
Evaluation Orchestrator Module

Main coordinator for the 4-phase model evaluation framework.
Orchestrates the complete evaluation pipeline from data validation to metrics calculation.
"""

import logging
import json
import os
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any, Union
from dataclasses import dataclass, asdict
import time

import geopandas as gpd
import numpy as np

from .data_validator import ModelDataValidator, POIDataValidator, ValidationResult
from .proximity_indicator import ProximityIndicator
from .surface_generator import GridSurfaceGenerator, NodeSurfaceGenerator, SurfaceResult, SurfaceComparator
from .surface_normalizer import SurfaceNormalizer, NormalizationResult
from .metrics_calculator import MetricsCalculator, MetricsResult
from ..poi_services.poi_loader import POILoader


@dataclass
class EvaluationConfig:
    """Configuration for evaluation framework"""
    # General settings
    municipality_name: str
    results_directory: str
    output_directory: str
    target_crs: str = "EPSG:25830"
    
    # Surface generation settings
    output_resolution: float = 100.0
    interpolation_power: float = 2.0
    bandwidth_factor: float = 1.0
    min_bandwidth: float = 100.0
    
    # Proximity indicator settings
    k_neighbors: int = 5
    poi_types: List[str] = None
    
    # Normalization settings
    normalization_method: str = "minmax"
    global_normalization: bool = False
    
    # Metrics settings
    calculate_ssim: bool = True
    ssim_window_size: Optional[int] = None
    
    def __post_init__(self):
        if self.poi_types is None:
            self.poi_types = ['pharmacies', 'schools']


@dataclass
class EvaluationResult:
    """Complete evaluation results"""
    municipality_name: str
    config: EvaluationConfig
    validation_results: Dict[str, ValidationResult]
    ground_truth_metadata: Dict[str, Any]
    model_surfaces: Dict[str, SurfaceResult]
    normalized_surfaces: Dict[str, NormalizationResult]
    metrics_results: Dict[str, MetricsResult]
    comparison_report: Dict[str, Any]
    processing_times: Dict[str, float]
    total_processing_time: float
    output_files: Dict[str, str]


class ModelEvaluationFramework:
    """
    Main orchestrator for the complete model evaluation framework.
    
    Implements the 4-phase evaluation algorithm:
    Phase 0: Data validation
    Phase 1: Ground truth generation with proximity indicators
    Phase 2: Model surface generation
    Phase 3: Surface normalization
    Phase 4: Metrics calculation and comparison
    """
    
    def __init__(self, config: EvaluationConfig):
        self.config = config
        self.logger = logging.getLogger(__name__)
        
        # Initialize components
        self.model_validator = ModelDataValidator(target_crs=config.target_crs)
        self.poi_validator = POIDataValidator(target_crs=config.target_crs)
        self.poi_loader = POILoader(target_crs=config.target_crs)
        self.proximity_indicator = ProximityIndicator(k_neighbors=config.k_neighbors)
        self.grid_surface_generator = GridSurfaceGenerator(target_crs=config.target_crs)
        self.node_surface_generator = NodeSurfaceGenerator(target_crs=config.target_crs)
        self.surface_comparator = SurfaceComparator()
        self.surface_normalizer = SurfaceNormalizer()
        self.metrics_calculator = MetricsCalculator()
        
        # Create output directory
        os.makedirs(config.output_directory, exist_ok=True)
    
    def run_complete_evaluation(self, 
                              poi_data_sources: Optional[Dict[str, Union[str, gpd.GeoDataFrame]]] = None) -> EvaluationResult:
        """
        Run the complete 4-phase evaluation framework.
        
        Args:
            poi_data_sources: Optional dictionary mapping POI type to data source
                            If None, will attempt to create sample data
            
        Returns:
            EvaluationResult with complete evaluation results
        """
        start_time = time.time()
        processing_times = {}
        
        self.logger.info(f"Starting complete evaluation for {self.config.municipality_name}")
        
        # Phase 0: Data Validation
        phase_start = time.time()
        validation_results = self._phase_0_data_validation(poi_data_sources)
        processing_times['phase_0_validation'] = time.time() - phase_start
        
        # Phase 1: Ground Truth Generation
        phase_start = time.time()
        ground_truth_surface = self._phase_1_ground_truth_generation(
            validation_results, poi_data_sources
        )
        processing_times['phase_1_ground_truth'] = time.time() - phase_start
        
        # Phase 2: Model Surface Generation
        phase_start = time.time()
        model_surfaces, aligned_ground_truth = self._phase_2_model_surface_generation(validation_results, ground_truth_surface)
        processing_times['phase_2_surfaces'] = time.time() - phase_start
        
        # Phase 3: Surface Normalization
        phase_start = time.time()
        normalized_surfaces = self._phase_3_surface_normalization(
            model_surfaces, aligned_ground_truth
        )
        processing_times['phase_3_normalization'] = time.time() - phase_start
        
        # Phase 4: Metrics Calculation
        phase_start = time.time()
        metrics_results, comparison_report = self._phase_4_metrics_calculation(normalized_surfaces)
        processing_times['phase_4_metrics'] = time.time() - phase_start
        
        # Generate outputs
        phase_start = time.time()
        output_files = self._generate_outputs(
            ground_truth_surface, model_surfaces, normalized_surfaces, 
            metrics_results, comparison_report
        )
        processing_times['output_generation'] = time.time() - phase_start
        
        total_time = time.time() - start_time
        
        # Create final result
        result = EvaluationResult(
            municipality_name=self.config.municipality_name,
            config=self.config,
            validation_results=validation_results,
            ground_truth_metadata=ground_truth_surface.metadata,
            model_surfaces=model_surfaces,
            normalized_surfaces=normalized_surfaces,
            metrics_results=metrics_results,
            comparison_report=comparison_report,
            processing_times=processing_times,
            total_processing_time=total_time,
            output_files=output_files
        )
        
        self.logger.info(f"Completed evaluation in {total_time:.2f}s")
        
        return result
    
    def _phase_0_data_validation(self, 
                               poi_data_sources: Optional[Dict[str, Union[str, gpd.GeoDataFrame]]]) -> Dict[str, ValidationResult]:
        """Phase 0: Validate data availability and quality"""
        
        self.logger.info("Phase 0: Data validation")
        
        validation_results = {}
        
        # Validate model data
        model_validation = self.model_validator.validate_municipality_models(
            municipality_name=self.config.municipality_name,
            results_dir=self.config.results_directory
        )
        validation_results['models'] = model_validation
        
        if not model_validation.is_valid:
            raise ValueError(f"Model validation failed: {model_validation.errors}")
        
        # Load and validate POI data
        if poi_data_sources:
            poi_datasets = self.poi_loader.load_combined_services(**poi_data_sources)
        else:
            # Create sample POI data for testing
            self.logger.warning("No POI data provided, creating sample data")
            poi_datasets = self._create_sample_poi_data()
        
        # Get municipality bounds for POI validation
        dasymetric_files = model_validation.metadata['available_models']['dasymetric']
        dasymetric_gdf = gpd.read_file(dasymetric_files.geojson_path)
        municipality_bounds = dasymetric_gdf.unary_union.convex_hull
        
        poi_validation = self.poi_validator.validate_poi_data(
            municipality_bounds=municipality_bounds,
            pharmacies_data=poi_datasets.get('pharmacies'),
            schools_data=poi_datasets.get('schools')
        )
        validation_results['poi'] = poi_validation
        
        if not poi_validation.is_valid:
            self.logger.warning(f"POI validation issues: {poi_validation.errors}")
        
        return validation_results
    
    def _phase_1_ground_truth_generation(self, 
                                       validation_results: Dict[str, ValidationResult],
                                       poi_data_sources: Optional[Dict[str, Union[str, gpd.GeoDataFrame]]]) -> Tuple[np.ndarray, Dict]:
        """Phase 1: Generate ground truth surface with proximity indicators"""
        
        self.logger.info("Phase 1: Ground truth generation")
        
        # Load dasymetric data
        model_validation = validation_results['models']
        dasymetric_files = model_validation.metadata['available_models']['dasymetric']
        dasymetric_gdf = gpd.read_file(dasymetric_files.geojson_path)
        
        # Load POI data
        if poi_data_sources:
            poi_datasets = self.poi_loader.load_combined_services(**poi_data_sources)
        else:
            poi_datasets = self._create_sample_poi_data()
        
        # Generate ground truth surface
        # Load POI data and build k-NN model
        self.proximity_indicator.load_real_poi_data()
        self.proximity_indicator.build_knn_model()
        
        # Generate ground truth surface using municipality bounds
        municipality_bounds = dasymetric_gdf.unary_union
        ground_truth_surface = self.proximity_indicator.generate_ground_truth_surface(
            municipality_bounds=municipality_bounds,
            resolution=self.config.output_resolution,
            idw_power=self.config.interpolation_power
        )
        
        return ground_truth_surface
    
    def _phase_2_model_surface_generation(self, 
                                        validation_results: Dict[str, ValidationResult],
                                        ground_truth_surface: SurfaceResult) -> Dict[str, SurfaceResult]:
        """Phase 2: Generate surfaces for all available models"""
        
        self.logger.info("Phase 2: Model surface generation")
        
        model_surfaces = {}
        available_models = validation_results['models'].metadata['available_models']
        
        for model_name, model_files in available_models.items():
            try:
                model_gdf = gpd.read_file(model_files.geojson_path)
                
                if model_name == 'dasymetric':
                    # Use grid surface generator for dasymetric model
                    # Use same bounds as ground truth for consistency
                    surface_result = self.grid_surface_generator.generate_surface(
                        grid_data=model_gdf,
                        output_resolution=self.config.output_resolution,
                        interpolation_power=self.config.interpolation_power,
                        bounds=(ground_truth_surface.bounds['x_min'], 
                               ground_truth_surface.bounds['y_min'],
                               ground_truth_surface.bounds['x_max'], 
                               ground_truth_surface.bounds['y_max'])
                    )
                else:
                    # Use node surface generator for clustering models
                    cluster_column = 'cluster' if 'cluster' in model_gdf.columns else None
                    
                    surface_result = self.node_surface_generator.generate_surface(
                        nodes_data=model_gdf,
                        output_resolution=self.config.output_resolution,
                        bandwidth_factor=self.config.bandwidth_factor,
                        min_bandwidth=self.config.min_bandwidth,
                        bounds=(ground_truth_surface.bounds['x_min'], 
                               ground_truth_surface.bounds['y_min'],
                               ground_truth_surface.bounds['x_max'], 
                               ground_truth_surface.bounds['y_max']),
                        cluster_column=cluster_column
                    )
                
                model_surfaces[model_name] = surface_result
                
                self.logger.info(f"Generated surface for {model_name}: {surface_result.surface_array.shape}")
                
            except Exception as e:
                self.logger.error(f"Failed to generate surface for {model_name}: {str(e)}")
        
        # Align all surfaces to ground truth grid
        all_surfaces_list = [ground_truth_surface] + list(model_surfaces.values())
        aligned_surfaces = self.surface_comparator.align_surfaces(
            all_surfaces_list,
            target_resolution=self.config.output_resolution
        )
        
        # Update ground truth and model surfaces with aligned versions
        aligned_ground_truth = aligned_surfaces[0]
        for i, (model_name, _) in enumerate(model_surfaces.items()):
            model_surfaces[model_name] = aligned_surfaces[i + 1]
        
        return model_surfaces, aligned_ground_truth
    
    def _phase_3_surface_normalization(self, 
                                     model_surfaces: Dict[str, SurfaceResult],
                                     ground_truth_surface: SurfaceResult) -> Dict[str, NormalizationResult]:
        """Phase 3: Normalize all surfaces for comparison"""
        
        self.logger.info("Phase 3: Surface normalization")
        
        # Prepare surfaces for normalization (include ground truth)
        all_surfaces = list(model_surfaces.values())
        
        # Ground truth surface is already a SurfaceResult object
        all_surfaces.insert(0, ground_truth_surface)
        
        # Normalize all surfaces
        normalization_results = self.surface_normalizer.normalize_multiple_surfaces(
            surfaces=all_surfaces,
            method=self.config.normalization_method,
            global_normalization=self.config.global_normalization
        )
        
        # Map results back to model names
        normalized_surfaces = {}
        normalized_surfaces['ground_truth'] = normalization_results[0]
        
        for i, model_name in enumerate(model_surfaces.keys()):
            normalized_surfaces[model_name] = normalization_results[i + 1]
        
        return normalized_surfaces
    
    def _phase_4_metrics_calculation(self, 
                                   normalized_surfaces: Dict[str, NormalizationResult]) -> Tuple[Dict[str, MetricsResult], Dict[str, Any]]:
        """Phase 4: Calculate comparison metrics"""
        
        self.logger.info("Phase 4: Metrics calculation")
        
        ground_truth_normalized = normalized_surfaces['ground_truth'].normalized_surface
        
        # Calculate metrics for each model
        model_surfaces_dict = {}
        for model_name, norm_result in normalized_surfaces.items():
            if model_name != 'ground_truth':
                model_surfaces_dict[model_name] = norm_result.normalized_surface
        
        metrics_results = self.metrics_calculator.calculate_batch_metrics(
            model_surfaces=model_surfaces_dict,
            ground_truth_surface=ground_truth_normalized,
            calculate_ssim=self.config.calculate_ssim
        )
        
        # Generate comparison report
        comparison_report = self.metrics_calculator.generate_comparison_report(
            metrics_results=metrics_results
        )
        
        return metrics_results, comparison_report
    
    def _generate_outputs(self, 
                        ground_truth_surface: SurfaceResult,
                        model_surfaces: Dict[str, SurfaceResult],
                        normalized_surfaces: Dict[str, NormalizationResult],
                        metrics_results: Dict[str, MetricsResult],
                        comparison_report: Dict) -> Dict[str, str]:
        """Generate all output files"""
        
        self.logger.info("Generating output files")
        
        output_files = {}
        output_dir = Path(self.config.output_directory)
        
        # Create subdirectories
        surfaces_dir = output_dir / "surfaces"
        metrics_dir = output_dir / "metrics"
        surfaces_dir.mkdir(exist_ok=True)
        metrics_dir.mkdir(exist_ok=True)
        
        # Save ground truth surface
        gt_path = surfaces_dir / "ground_truth_surface.tif"
        # Save ground truth surface as GeoTIFF
        import rasterio
        from rasterio.transform import from_bounds
        
        surface_array = ground_truth_surface.surface
        bounds = ground_truth_surface.metadata['bounds']
        transform = from_bounds(*bounds, surface_array.shape[1], surface_array.shape[0])
        
        with rasterio.open(
            gt_path, 'w',
            driver='GTiff',
            height=surface_array.shape[0],
            width=surface_array.shape[1],
            count=1,
            dtype=surface_array.dtype,
            crs='EPSG:25830',
            transform=transform
        ) as dst:
            dst.write(surface_array, 1)
        output_files['ground_truth_surface'] = str(gt_path)
        
        # Save normalized ground truth
        gt_norm_path = surfaces_dir / "ground_truth_normalized.tif"
        gt_norm_surface = self.surface_normalizer.create_normalized_surface_result(
            original_surface=ground_truth_surface,
            normalization_result=normalized_surfaces['ground_truth']
        )
        self.surface_normalizer.save_normalized_surface(gt_norm_surface, str(gt_norm_path))
        output_files['ground_truth_normalized'] = str(gt_norm_path)
        
        # Save model surfaces (original and normalized)
        for model_name, surface_result in model_surfaces.items():
            # Original surface
            orig_path = surfaces_dir / f"{model_name}_surface.tif"
            self._save_surface_as_geotiff(surface_result, str(orig_path))
            output_files[f'{model_name}_surface'] = str(orig_path)
            
            # Normalized surface
            norm_path = surfaces_dir / f"{model_name}_normalized.tif"
            norm_surface = self.surface_normalizer.create_normalized_surface_result(
                original_surface=surface_result,
                normalization_result=normalized_surfaces[model_name]
            )
            self.surface_normalizer.save_normalized_surface(norm_surface, str(norm_path))
            output_files[f'{model_name}_normalized'] = str(norm_path)
        
        # Save metrics results
        metrics_path = metrics_dir / "evaluation_summary.json"
        with open(metrics_path, 'w') as f:
            json.dump(comparison_report, f, indent=2, default=str)
        output_files['evaluation_summary'] = str(metrics_path)
        
        # Save detailed metrics
        detailed_path = metrics_dir / "detailed_metrics.json"
        detailed_metrics = {}
        for model_name, result in metrics_results.items():
            if hasattr(result, 'mae'):
                detailed_metrics[model_name] = {
                    'mae': result.mae,
                    'rmse': result.rmse,
                    'ssim': result.ssim_score,
                    'ssim_components': result.ssim_components,
                    'additional_metrics': result.additional_metrics,
                    'pixel_count': result.pixel_count,
                    'valid_pixel_count': result.valid_pixel_count,
                    'processing_time': result.processing_time
                }
            elif isinstance(result, dict):
                detailed_metrics[model_name] = {
                    'mae': result.get('mae', float('inf')),
                    'rmse': result.get('rmse', float('inf')),
                    'ssim': result.get('ssim_score', 0.0),
                    'error': result.get('error', 'Unknown error'),
                    'pixel_count': 0,
                    'valid_pixel_count': 0,
                    'processing_time': 0.0
                }
        
        with open(detailed_path, 'w') as f:
            json.dump(detailed_metrics, f, indent=2, default=str)
        output_files['detailed_metrics'] = str(detailed_path)
        
        # Save configuration
        config_path = output_dir / "evaluation_config.json"
        with open(config_path, 'w') as f:
            json.dump(asdict(self.config), f, indent=2, default=str)
        output_files['config'] = str(config_path)
        
        return output_files
    
    def _save_surface_as_geotiff(self, surface_result: SurfaceResult, output_path: str):
        """Save surface result as GeoTIFF"""
        import rasterio
        from rasterio.transform import from_bounds
        
        bounds = surface_result.bounds
        surface_array = surface_result.surface_array
        height, width = surface_array.shape
        
        transform = from_bounds(
            bounds['x_min'], bounds['y_min'],
            bounds['x_max'], bounds['y_max'],
            width, height
        )
        
        with rasterio.open(
            output_path,
            'w',
            driver='GTiff',
            height=height,
            width=width,
            count=1,
            dtype=np.float32,
            crs=self.config.target_crs,
            transform=transform,
            compress='lzw'
        ) as dst:
            dst.write(surface_array.astype(np.float32), 1)
    
    def _create_sample_poi_data(self) -> Dict[str, gpd.GeoDataFrame]:
        """Create sample POI data for testing"""
        
        # Get bounds from dasymetric data
        model_validation = self.model_validator.validate_municipality_models(
            municipality_name=self.config.municipality_name,
            results_dir=self.config.results_directory
        )
        
        dasymetric_files = model_validation.metadata['available_models']['dasymetric']
        dasymetric_gdf = gpd.read_file(dasymetric_files.geojson_path)
        bounds = dasymetric_gdf.total_bounds
        
        # Create sample pharmacies and schools
        poi_datasets = {}
        
        for poi_type in self.config.poi_types:
            sample_gdf = self.poi_loader.create_sample_data(
                bounds=tuple(bounds),
                poi_type=poi_type,
                count=20,  # 20 sample points per type
                seed=42
            )
            poi_datasets[poi_type] = sample_gdf
        
        return poi_datasets


def create_evaluation_config(municipality_name: str,
                           results_directory: Optional[str] = None,
                           output_directory: Optional[str] = None,
                           **kwargs) -> EvaluationConfig:
    """
    Create evaluation configuration with sensible defaults.
    
    Args:
        municipality_name: Name of municipality to evaluate
        results_directory: Directory containing model results
        output_directory: Directory for evaluation outputs
        **kwargs: Additional configuration parameters
        
    Returns:
        EvaluationConfig object
    """
    
    if results_directory is None:
        results_directory = f"results_{municipality_name}"
    
    if output_directory is None:
        output_directory = f"evaluation_results/{municipality_name}"
    
    config_dict = {
        'municipality_name': municipality_name,
        'results_directory': results_directory,
        'output_directory': output_directory
    }
    
    # Add any additional parameters
    config_dict.update(kwargs)
    
    return EvaluationConfig(**config_dict)
