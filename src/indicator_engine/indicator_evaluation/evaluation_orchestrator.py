"""
Indicator Evaluation Orchestrator

This module provides the main orchestrator for the indicators evaluation framework.
It coordinates the evaluation of indicators focusing on Internal Statistical Consistency,
comparing simplified node-based indicators against high-resolution dasymetric-based indicators.

The orchestrator handles data loading, surface generation, evaluation execution, and results export.
"""

import numpy as np
import pandas as pd
import geopandas as gpd
from typing import Dict, List, Tuple, Optional, Any, Union
from pathlib import Path
import logging
import time
from dataclasses import dataclass

from .internal_consistency import InternalConsistencyEvaluator, InternalConsistencyResult
from .results_exporter import EvaluationResultsExporter
from ..accessibility.accessibility_orchestrator import AccessibilityOrchestrator
from ..accessibility.enhanced_accessibility_orchestrator import EnhancedAccessibilityOrchestrator
from ..evaluation.proximity_indicator import ProximityIndicator


@dataclass
class IndicatorEvaluationConfig:
    """Configuration for indicator evaluation"""
    # Surface generation parameters
    grid_resolution: float = 100.0  # meters
    interpolation_method: str = "idw"  # "idw" or "kriging"
    idw_power: float = 2.0
    search_radius: float = 2000.0  # meters
    
    # Evaluation parameters
    accuracy_weight: float = 0.4
    ranking_weight: float = 0.4
    discriminatory_weight: float = 0.2
    
    # Export parameters
    export_surfaces: bool = True
    export_detailed_results: bool = True
    create_visualizations: bool = True


@dataclass
class IndicatorEvaluationResult:
    """Complete indicator evaluation result"""
    indicator_name: str
    municipality: str
    model_type: str
    internal_consistency: InternalConsistencyResult
    surface_metadata: Dict[str, Any]
    processing_time: float
    config: IndicatorEvaluationConfig
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'indicator_name': self.indicator_name,
            'municipality': self.municipality,
            'model_type': self.model_type,
            'internal_consistency': self.internal_consistency.to_dict(),
            'surface_metadata': self.surface_metadata,
            'processing_time': self.processing_time,
            'config': {
                'grid_resolution': self.config.grid_resolution,
                'interpolation_method': self.config.interpolation_method,
                'accuracy_weight': self.config.accuracy_weight,
                'ranking_weight': self.config.ranking_weight,
                'discriminatory_weight': self.config.discriminatory_weight
            }
        }


class IndicatorEvaluationOrchestrator:
    """
    Main orchestrator for indicator evaluation framework.
    
    Coordinates the evaluation of spatial indicators by:
    1. Loading dasymetric and node-based population models
    2. Calculating indicators using both approaches
    3. Generating comparable surfaces
    4. Running internal consistency evaluation
    5. Exporting comprehensive results
    """
    
    def __init__(self, 
                 raw_data_path: str,
                 output_directory: str,
                 config: Optional[IndicatorEvaluationConfig] = None):
        """
        Initialize the indicator evaluation orchestrator.
        
        Args:
            raw_data_path: Path to raw healthcare and population data
            output_directory: Directory for evaluation results
            config: Evaluation configuration parameters
        """
        self.raw_data_path = Path(raw_data_path)
        self.output_directory = Path(output_directory)
        self.config = config or IndicatorEvaluationConfig()
        
        # Create output directory
        self.output_directory.mkdir(parents=True, exist_ok=True)
        
        # Initialize components
        self.internal_evaluator = InternalConsistencyEvaluator(
            accuracy_weight=self.config.accuracy_weight,
            ranking_weight=self.config.ranking_weight,
            discriminatory_weight=self.config.discriminatory_weight
        )
        
        self.results_exporter = EvaluationResultsExporter(
            output_directory=str(self.output_directory)
        )
        
        self.logger = logging.getLogger(__name__)
    
    def evaluate_accessibility_indicator(self,
                                       municipality: str,
                                       node_model_type: str,
                                       node_results_path: str,
                                       dasymetric_results_path: str,
                                       indicator_type: str = "standard_2sfca",
                                       catchment_threshold: float = 7500.0) -> IndicatorEvaluationResult:
        """
        Evaluate healthcare accessibility indicator comparing node-based vs dasymetric-based calculations.
        
        Args:
            municipality: Municipality name
            node_model_type: Type of node model ("schac2", "kmeans", etc.)
            node_results_path: Path to node model results
            dasymetric_results_path: Path to dasymetric model results
            indicator_type: Type of accessibility indicator ("standard_2sfca", "enhanced_2sfca")
            catchment_threshold: Catchment threshold for accessibility calculation
            
        Returns:
            IndicatorEvaluationResult with complete evaluation
        """
        start_time = time.time()
        
        self.logger.info("=== Starting Accessibility Indicator Evaluation ===")
        self.logger.info(f"Municipality: {municipality}")
        self.logger.info(f"Node model: {node_model_type}")
        self.logger.info(f"Indicator: {indicator_type}")
        
        # 1. Calculate accessibility using node-based model
        self.logger.info("Step 1: Calculating accessibility using node-based model...")
        node_accessibility = self._calculate_node_accessibility(
            municipality, node_model_type, node_results_path, 
            indicator_type, catchment_threshold
        )
        
        # 2. Calculate accessibility using dasymetric model
        self.logger.info("Step 2: Calculating accessibility using dasymetric model...")
        dasymetric_accessibility = self._calculate_dasymetric_accessibility(
            municipality, dasymetric_results_path, 
            indicator_type, catchment_threshold
        )
        
        # 3. Generate comparable surfaces
        self.logger.info("Step 3: Generating comparable surfaces...")
        ground_truth_surface, simplified_surface, surface_metadata = self._generate_comparable_surfaces(
            dasymetric_accessibility, node_accessibility, municipality
        )
        
        # 4. Run internal consistency evaluation
        self.logger.info("Step 4: Running internal consistency evaluation...")
        internal_result = self.internal_evaluator.evaluate_complete(
            ground_truth_indicator=ground_truth_surface.flatten(),
            simplified_indicator=simplified_surface.flatten(),
            metadata={
                'municipality': municipality,
                'node_model_type': node_model_type,
                'indicator_type': indicator_type,
                'catchment_threshold': catchment_threshold
            }
        )
        
        # 5. Create evaluation result
        processing_time = time.time() - start_time
        
        evaluation_result = IndicatorEvaluationResult(
            indicator_name=f"{indicator_type}_accessibility",
            municipality=municipality,
            model_type=node_model_type,
            internal_consistency=internal_result,
            surface_metadata=surface_metadata,
            processing_time=processing_time,
            config=self.config
        )
        
        self.logger.info(f"✅ Accessibility indicator evaluation completed in {processing_time:.2f}s")
        return evaluation_result
    
    def evaluate_proximity_indicator(self,
                                   municipality: str,
                                   node_model_type: str,
                                   node_results_path: str,
                                   dasymetric_results_path: str,
                                   poi_type: str = "pharmacies",
                                   k_nearest: int = 5) -> IndicatorEvaluationResult:
        """
        Evaluate proximity indicator comparing node-based vs dasymetric-based calculations.
        
        Args:
            municipality: Municipality name
            node_model_type: Type of node model
            node_results_path: Path to node model results
            dasymetric_results_path: Path to dasymetric model results
            poi_type: Type of POI ("pharmacies", "schools", etc.)
            k_nearest: Number of nearest POIs to consider
            
        Returns:
            IndicatorEvaluationResult with complete evaluation
        """
        start_time = time.time()
        
        self.logger.info("=== Starting Proximity Indicator Evaluation ===")
        self.logger.info(f"Municipality: {municipality}")
        self.logger.info(f"POI type: {poi_type}")
        
        # 1. Calculate proximity using node-based model
        self.logger.info("Step 1: Calculating proximity using node-based model...")
        node_proximity = self._calculate_node_proximity(
            municipality, node_model_type, node_results_path, poi_type, k_nearest
        )
        
        # 2. Calculate proximity using dasymetric model
        self.logger.info("Step 2: Calculating proximity using dasymetric model...")
        dasymetric_proximity = self._calculate_dasymetric_proximity(
            municipality, dasymetric_results_path, poi_type, k_nearest
        )
        
        # 3. Generate comparable surfaces
        self.logger.info("Step 3: Generating comparable surfaces...")
        ground_truth_surface, simplified_surface, surface_metadata = self._generate_comparable_surfaces(
            dasymetric_proximity, node_proximity, municipality
        )
        
        # 4. Run internal consistency evaluation
        self.logger.info("Step 4: Running internal consistency evaluation...")
        internal_result = self.internal_evaluator.evaluate_complete(
            ground_truth_indicator=ground_truth_surface.flatten(),
            simplified_indicator=simplified_surface.flatten(),
            metadata={
                'municipality': municipality,
                'node_model_type': node_model_type,
                'indicator_type': f"{poi_type}_proximity",
                'k_nearest': k_nearest
            }
        )
        
        # 5. Create evaluation result
        processing_time = time.time() - start_time
        
        evaluation_result = IndicatorEvaluationResult(
            indicator_name=f"{poi_type}_proximity",
            municipality=municipality,
            model_type=node_model_type,
            internal_consistency=internal_result,
            surface_metadata=surface_metadata,
            processing_time=processing_time,
            config=self.config
        )
        
        self.logger.info(f"✅ Proximity indicator evaluation completed in {processing_time:.2f}s")
        return evaluation_result
    
    def _calculate_node_accessibility(self, 
                                    municipality: str,
                                    model_type: str,
                                    results_path: str,
                                    indicator_type: str,
                                    catchment_threshold: float) -> pd.DataFrame:
        """Calculate accessibility indicator using node-based population model"""
        
        if indicator_type == "enhanced_2sfca":
            orchestrator = EnhancedAccessibilityOrchestrator(
                raw_data_path=str(self.raw_data_path),
                output_directory=str(self.output_directory / "temp_enhanced")
            )
            result = orchestrator.run_enhanced_accessibility_analysis(
                municipality=municipality,
                model_type=model_type,
                model_results_path=results_path
            )
            return result.results_data
        else:
            orchestrator = AccessibilityOrchestrator(
                raw_data_path=str(self.raw_data_path),
                output_directory=str(self.output_directory / "temp_standard"),
                catchment_threshold=catchment_threshold
            )
            result = orchestrator.run_accessibility_analysis(
                municipality=municipality,
                model_type=model_type,
                model_results_path=results_path
            )
            return result.results_data
    
    def _calculate_dasymetric_accessibility(self,
                                          municipality: str,
                                          dasymetric_path: str,
                                          indicator_type: str,
                                          catchment_threshold: float) -> pd.DataFrame:
        """Calculate accessibility indicator using dasymetric population model"""
        
        if indicator_type == "enhanced_2sfca":
            orchestrator = EnhancedAccessibilityOrchestrator(
                raw_data_path=str(self.raw_data_path),
                output_directory=str(self.output_directory / "temp_enhanced_dasy")
            )
            result = orchestrator.run_enhanced_accessibility_analysis(
                municipality=municipality,
                model_type="dasymetric",
                model_results_path=dasymetric_path
            )
            return result.results_data
        else:
            orchestrator = AccessibilityOrchestrator(
                raw_data_path=str(self.raw_data_path),
                output_directory=str(self.output_directory / "temp_standard_dasy"),
                catchment_threshold=catchment_threshold
            )
            result = orchestrator.run_accessibility_analysis(
                municipality=municipality,
                model_type="dasymetric",
                model_results_path=dasymetric_path
            )
            return result.results_data
    
    def _calculate_node_proximity(self,
                                municipality: str,
                                model_type: str,
                                results_path: str,
                                poi_type: str,
                                k_nearest: int) -> pd.DataFrame:
        """Calculate proximity indicator using node-based population model"""
        
        proximity_indicator = ProximityIndicator(
            raw_data_path=str(self.raw_data_path),
            output_directory=str(self.output_directory / "temp_proximity_node"),
            k_nearest=k_nearest
        )
        
        result = proximity_indicator.calculate_proximity_indicator(
            municipality=municipality,
            model_type=model_type,
            model_results_path=results_path,
            poi_type=poi_type
        )
        
        return result.results_data
    
    def _calculate_dasymetric_proximity(self,
                                      municipality: str,
                                      dasymetric_path: str,
                                      poi_type: str,
                                      k_nearest: int) -> pd.DataFrame:
        """Calculate proximity indicator using dasymetric population model"""
        
        proximity_indicator = ProximityIndicator(
            raw_data_path=str(self.raw_data_path),
            output_directory=str(self.output_directory / "temp_proximity_dasy"),
            k_nearest=k_nearest
        )
        
        result = proximity_indicator.calculate_proximity_indicator(
            municipality=municipality,
            model_type="dasymetric",
            model_results_path=dasymetric_path,
            poi_type=poi_type
        )
        
        return result.results_data
    
    def _generate_comparable_surfaces(self,
                                    ground_truth_data: pd.DataFrame,
                                    simplified_data: pd.DataFrame,
                                    municipality: str) -> Tuple[np.ndarray, np.ndarray, Dict[str, Any]]:
        """
        Generate comparable surfaces from ground truth and simplified indicator data.
        
        Args:
            ground_truth_data: High-resolution indicator data (dasymetric-based)
            simplified_data: Simplified indicator data (node-based)
            municipality: Municipality name for bounds calculation
            
        Returns:
            Tuple of (ground_truth_surface, simplified_surface, metadata)
        """
        
        # Get spatial bounds from both datasets
        all_x = np.concatenate([
            ground_truth_data['nucleus_x'].values,
            simplified_data['nucleus_x'].values
        ])
        all_y = np.concatenate([
            ground_truth_data['nucleus_y'].values,
            simplified_data['nucleus_y'].values
        ])
        
        # Define grid bounds with buffer
        buffer = 500  # meters
        x_min, x_max = np.min(all_x) - buffer, np.max(all_x) + buffer
        y_min, y_max = np.min(all_y) - buffer, np.max(all_y) + buffer
        
        # Create grid
        x_coords = np.arange(x_min, x_max, self.config.grid_resolution)
        y_coords = np.arange(y_min, y_max, self.config.grid_resolution)
        xx, yy = np.meshgrid(x_coords, y_coords)
        
        # Interpolate surfaces
        ground_truth_surface = self._interpolate_surface(
            ground_truth_data, xx, yy, 'accessibility_score'
        )
        
        simplified_surface = self._interpolate_surface(
            simplified_data, xx, yy, 'accessibility_score'
        )
        
        # Metadata
        metadata = {
            'grid_shape': ground_truth_surface.shape,
            'grid_resolution': self.config.grid_resolution,
            'spatial_bounds': {
                'x_min': x_min, 'x_max': x_max,
                'y_min': y_min, 'y_max': y_max
            },
            'interpolation_method': self.config.interpolation_method,
            'ground_truth_points': len(ground_truth_data),
            'simplified_points': len(simplified_data)
        }
        
        return ground_truth_surface, simplified_surface, metadata
    
    def _interpolate_surface(self,
                           data: pd.DataFrame,
                           xx: np.ndarray,
                           yy: np.ndarray,
                           value_column: str) -> np.ndarray:
        """Interpolate point data to regular grid using IDW or Kriging"""
        
        from scipy.spatial.distance import cdist
        
        # Extract coordinates and values
        points = data[['nucleus_x', 'nucleus_y']].values
        values = data[value_column].values
        
        # Grid points
        grid_points = np.column_stack([xx.ravel(), yy.ravel()])
        
        if self.config.interpolation_method == "idw":
            # Inverse Distance Weighting
            distances = cdist(grid_points, points)
            
            # Avoid division by zero
            distances = np.maximum(distances, 1e-10)
            
            # Calculate weights
            weights = 1 / (distances ** self.config.idw_power)
            
            # Apply search radius if specified
            if self.config.search_radius > 0:
                weights[distances > self.config.search_radius] = 0
            
            # Normalize weights
            weight_sums = np.sum(weights, axis=1)
            weight_sums[weight_sums == 0] = 1  # Avoid division by zero
            
            # Calculate interpolated values
            interpolated = np.sum(weights * values[np.newaxis, :], axis=1) / weight_sums
            
        else:
            raise ValueError(f"Unsupported interpolation method: {self.config.interpolation_method}")
        
        return interpolated.reshape(xx.shape)
    
    def export_evaluation_results(self,
                                evaluation_result: IndicatorEvaluationResult,
                                export_prefix: str = None) -> Dict[str, str]:
        """
        Export comprehensive evaluation results.
        
        Args:
            evaluation_result: Complete evaluation result
            export_prefix: Optional prefix for output files
            
        Returns:
            Dictionary of exported file paths
        """
        return self.results_exporter.export_complete_evaluation(
            evaluation_result, export_prefix
        )
