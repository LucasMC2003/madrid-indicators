"""
Accessibility Orchestrator Module

Main orchestrator for running 2SFCA accessibility analysis with different population models.
Coordinates data loading, cost matrix calculation, and accessibility computation.
"""

import logging
import pandas as pd
import geopandas as gpd
from pathlib import Path
from typing import Dict, List, Optional, Union
import json
import time

from .data_loader import HealthcareDataLoader, HealthcareFacility
from .cost_matrix import CostMatrixCalculator, CostMatrixResult
from .two_step_fca import TwoStepFCA, AccessibilityResult

logger = logging.getLogger(__name__)


class AccessibilityOrchestrator:
    """
    Main orchestrator for 2SFCA accessibility analysis.
    
    Coordinates the complete workflow:
    1. Load healthcare facility data
    2. Load population model data (demand points)
    3. Calculate cost matrix between demand and supply
    4. Run 2SFCA analysis
    5. Export results and visualizations
    """
    
    def __init__(self, 
                 raw_data_path: str = "Raw-data",
                 output_directory: str = "accessibility_results",
                 catchment_threshold: float = 5000.0,
                 distance_method: str = "euclidean"):
        """
        Initialize accessibility orchestrator.
        
        Args:
            raw_data_path: Path to raw data directory
            output_directory: Directory for output files
            catchment_threshold: Maximum distance for catchment area (meters)
            distance_method: Distance calculation method
        """
        self.raw_data_path = raw_data_path
        self.output_directory = Path(output_directory)
        self.catchment_threshold = catchment_threshold
        self.distance_method = distance_method
        
        # Create output directory
        self.output_directory.mkdir(parents=True, exist_ok=True)
        
        # Initialize components
        self.data_loader = HealthcareDataLoader(raw_data_path)
        self.cost_calculator = CostMatrixCalculator(method=distance_method)
        self.fca_model = TwoStepFCA(catchment_threshold=catchment_threshold)
        
        self.logger = logging.getLogger(__name__)
    
    def load_population_model_data(self, 
                                 municipality: str,
                                 model_type: str,
                                 model_results_path: str) -> pd.DataFrame:
        """
        Load population model data (demand points) for accessibility analysis.
        
        Args:
            municipality: Municipality name
            model_type: Type of model ("dasymetric", "kmeans", "schac2")
            model_results_path: Path to model results
            
        Returns:
            DataFrame with population nodes
        """
        self.logger.info(f"Loading {model_type} model data for {municipality}...")
        
        # Construct file path based on model type
        results_path = Path(model_results_path)
        
        if model_type == "dasymetric":
            # Load dasymetric nodes
            file_path = results_path / f"{municipality.lower()}_nodes.csv"
            if not file_path.exists():
                file_path = results_path / "dasymetric_nodes.csv"
        
        elif model_type == "kmeans":
            # Load k-means clusters
            file_path = results_path / "kmeans_clusters.csv"
        
        elif model_type == "schac2":
            # Load SCHAC2 population nodes
            file_path = results_path / "schac2_population_nodes.csv"
        
        elif model_type == "schac2_unified":
            # Load unified SCHAC2 population nodes for zona sur
            file_path = results_path / "zona_sur_schac2_unified.csv"
        
        else:
            raise ValueError(f"Unsupported model type: {model_type}")
        
        if not file_path.exists():
            raise FileNotFoundError(f"Model data file not found: {file_path}")
        
        # Load data
        model_data = pd.read_csv(file_path)
        
        # Standardize column names based on model type
        if model_type == "dasymetric":
            # Dasymetric nodes have nucleus coordinates
            if 'nucleus_x' not in model_data.columns:
                # Try alternative column names
                if 'UTM_X' in model_data.columns and 'UTM_Y' in model_data.columns:
                    model_data['nucleus_x'] = model_data['UTM_X']
                    model_data['nucleus_y'] = model_data['UTM_Y']
                else:
                    raise ValueError("Could not find coordinate columns in dasymetric data")
        
        elif model_type in ["kmeans", "schac2", "schac2_unified"]:
            # Cluster data has centroid coordinates
            if 'centroid_x' in model_data.columns and 'centroid_y' in model_data.columns:
                model_data['nucleus_x'] = model_data['centroid_x']
                model_data['nucleus_y'] = model_data['centroid_y']
            elif 'UTM_X' in model_data.columns and 'UTM_Y' in model_data.columns:
                model_data['nucleus_x'] = model_data['UTM_X']
                model_data['nucleus_y'] = model_data['UTM_Y']
            else:
                raise ValueError(f"Could not find coordinate columns in {model_type} data")
        
        # Ensure node_id column exists
        if 'node_id' not in model_data.columns:
            if 'cluster_id' in model_data.columns:
                model_data['node_id'] = model_data['cluster_id']
            else:
                model_data['node_id'] = range(len(model_data))
        
        # Ensure population column exists
        if 'population' not in model_data.columns:
            if 'total_population' in model_data.columns:
                model_data['population'] = model_data['total_population']
            elif 'pop' in model_data.columns:
                model_data['population'] = model_data['pop']
            else:
                self.logger.warning("No population column found, using default value of 1")
                model_data['population'] = 1
        
        # Filter out nodes with zero population
        original_count = len(model_data)
        model_data = model_data[model_data['population'] > 0]
        filtered_count = len(model_data)
        
        if filtered_count < original_count:
            self.logger.info(f"Filtered out {original_count - filtered_count} nodes with zero population")
        
        self.logger.info(f"✅ Loaded {len(model_data)} population nodes from {model_type} model")
        return model_data
    
    def run_accessibility_analysis(self,
                                 municipality: str,
                                 model_type: str,
                                 model_results_path: str,
                                 include_health_centers: bool = True) -> AccessibilityResult:
        """
        Run complete accessibility analysis for a municipality and model.
        
        Args:
            municipality: Municipality name
            model_type: Type of population model
            model_results_path: Path to model results
            include_health_centers: Whether to include health centers
            
        Returns:
            AccessibilityResult with complete analysis
        """
        start_time = time.time()
        
        self.logger.info("=== Starting Accessibility Analysis ===")
        self.logger.info(f"Municipality: {municipality}")
        self.logger.info(f"Model type: {model_type}")
        self.logger.info(f"Catchment threshold: {self.catchment_threshold}m")
        
        # 1. Load healthcare facility data
        self.logger.info("Step 1: Loading healthcare facility data...")
        
        # Handle unified regional analysis
        if municipality.lower() == "zona_sur":
            municipalities = ['Leganés', 'Alcorcón', 'Fuenlabrada']
        else:
            municipalities = [municipality]
        
        healthcare_data = self.data_loader.load_all_healthcare_data(
            municipalities=municipalities,
            include_health_centers=include_health_centers
        )
        
        # Combine hospitals and health centers
        all_facilities = healthcare_data['hospitals']
        if include_health_centers and 'health_centers' in healthcare_data:
            all_facilities.extend(healthcare_data['health_centers'])
        
        self.logger.info(f"Total healthcare facilities: {len(all_facilities)}")
        
        # 2. Load population model data
        self.logger.info("Step 2: Loading population model data...")
        demand_data = self.load_population_model_data(
            municipality=municipality,
            model_type=model_type,
            model_results_path=model_results_path
        )
        
        # 3. Calculate cost matrix
        self.logger.info("Step 3: Calculating cost matrix...")
        cost_matrix = self.cost_calculator.calculate_cost_matrix(
            demand_data=demand_data,
            supply_facilities=all_facilities,
            demand_id_col="node_id",
            demand_coords_cols=("nucleus_x", "nucleus_y")
        )
        
        # 4. Run 2SFCA analysis
        self.logger.info("Step 4: Running 2SFCA analysis...")
        accessibility_result = self.fca_model.run_2sfca_analysis(
            supply_facilities=all_facilities,
            demand_data=demand_data,
            cost_matrix=cost_matrix,
            population_col="population"
        )
        
        total_time = time.time() - start_time
        self.logger.info(f"✅ Accessibility analysis completed in {total_time:.2f} seconds")
        
        return accessibility_result
    
    def export_results(self,
                      accessibility_result: AccessibilityResult,
                      demand_data: pd.DataFrame,
                      municipality: str,
                      model_type: str) -> Dict[str, str]:
        """
        Export accessibility analysis results to files.
        
        Args:
            accessibility_result: Results from 2SFCA analysis
            demand_data: Original demand data
            municipality: Municipality name
            model_type: Model type
            
        Returns:
            Dictionary with paths to exported files
        """
        self.logger.info("Exporting accessibility results...")
        
        output_files = {}
        
        # Create results DataFrame
        results_df = self.fca_model.create_results_dataframe(
            result=accessibility_result,
            demand_data=demand_data
        )
        
        # Export main results CSV
        results_csv_path = self.output_directory / f"{municipality.lower()}_{model_type}_accessibility.csv"
        results_df.to_csv(results_csv_path, index=False)
        output_files['results_csv'] = str(results_csv_path)
        
        # Export GeoJSON if coordinates are available
        if 'nucleus_x' in results_df.columns and 'nucleus_y' in results_df.columns:
            results_gdf = gpd.GeoDataFrame(
                results_df,
                geometry=gpd.points_from_xy(results_df['nucleus_x'], results_df['nucleus_y']),
                crs='EPSG:25830'
            )
            
            geojson_path = self.output_directory / f"{municipality.lower()}_{model_type}_accessibility.geojson"
            results_gdf.to_file(geojson_path, driver='GeoJSON')
            output_files['results_geojson'] = str(geojson_path)
        
        # Export summary statistics
        summary_stats = self.fca_model.calculate_summary_statistics(accessibility_result)
        
        summary_data = {
            'analysis_summary': {
                'municipality': municipality,
                'model_type': model_type,
                'catchment_threshold_m': accessibility_result.catchment_threshold,
                'total_demand_points': accessibility_result.total_demand_points,
                'total_supply_points': accessibility_result.total_supply_points,
                'processing_time_seconds': accessibility_result.processing_time,
                'distance_method': accessibility_result.method_parameters.get('distance_method', 'unknown')
            },
            'accessibility_statistics': summary_stats,
            'method_parameters': accessibility_result.method_parameters
        }
        
        summary_path = self.output_directory / f"{municipality.lower()}_{model_type}_accessibility_summary.json"
        with open(summary_path, 'w', encoding='utf-8') as f:
            json.dump(summary_data, f, indent=2, ensure_ascii=False)
        output_files['summary_json'] = str(summary_path)
        
        self.logger.info(f"✅ Exported {len(output_files)} result files")
        return output_files
    
    def run_complete_analysis(self,
                            municipality: str,
                            model_type: str,
                            model_results_path: str,
                            include_health_centers: bool = True) -> Dict[str, any]:
        """
        Run complete accessibility analysis and export results.
        
        Args:
            municipality: Municipality name
            model_type: Type of population model
            model_results_path: Path to model results
            include_health_centers: Whether to include health centers
            
        Returns:
            Dictionary with analysis results and file paths
        """
        # Run analysis
        accessibility_result = self.run_accessibility_analysis(
            municipality=municipality,
            model_type=model_type,
            model_results_path=model_results_path,
            include_health_centers=include_health_centers
        )
        
        # Load demand data for export
        demand_data = self.load_population_model_data(
            municipality=municipality,
            model_type=model_type,
            model_results_path=model_results_path
        )
        
        # Export results
        output_files = self.export_results(
            accessibility_result=accessibility_result,
            demand_data=demand_data,
            municipality=municipality,
            model_type=model_type
        )
        
        return {
            'accessibility_result': accessibility_result,
            'output_files': output_files,
            'summary_statistics': self.fca_model.calculate_summary_statistics(accessibility_result)
        }
