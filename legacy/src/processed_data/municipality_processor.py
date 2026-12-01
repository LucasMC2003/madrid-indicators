"""
Municipality Processor

Processes a single municipality through all available models:
- Dasymetric Model
- K-means Clustering  
- SCHAC (Spatially Constrained Hierarchical Agglomerative Clustering)
- SCHAC2 (Optimized SCHAC)
"""

import sys
import pandas as pd
import geopandas as gpd
from pathlib import Path
from dataclasses import dataclass
from typing import Dict, List, Optional, Any
import logging
import time
import json
from datetime import datetime

# Add project root to path for imports
project_root = Path(__file__).parent.parent.parent
sys.path.append(str(project_root))

from .data_loader import MunicipalityData
from src.data_processing.models.dasymetric.dasymetric_model import DasymetricModel, DasymetricConfig
from src.data_processing.models.kmeans_clustering.kmeans_model import KMeansModel, KMeansConfig
from src.data_processing.models.schac.schac_model import SCHACModel, SCHACConfig
from src.data_processing.models.schac2.schac2_model import SCHAC2Model, SCHAC2Config

@dataclass
class ProcessingConfig:
    """Configuration for municipality processing"""
    # Output settings
    output_base_dir: Path
    create_subdirectories: bool = True
    
    # Model selection
    models_to_run: List[str] = None
    run_dasymetric: bool = True
    run_kmeans: bool = True
    run_schac: bool = True
    run_schac2: bool = True
    
    def __post_init__(self):
        if self.models_to_run is None:
            self.models_to_run = []
            if self.run_dasymetric:
                self.models_to_run.append('dasymetric')
            if self.run_kmeans:
                self.models_to_run.append('kmeans')
            if self.run_schac:
                self.models_to_run.append('schac')
            if self.run_schac2:
                self.models_to_run.append('schac2')
    
    # Dasymetric settings
    dasymetric_cell_size: float = 25.0
    dasymetric_crs: str = "EPSG:25830"
    
    # K-means settings
    kmeans_k_range: tuple = (2, 15)
    kmeans_method: str = "elbow"
    kmeans_generate_voronoi: bool = True
    
    # SCHAC settings
    schac_min_clusters: int = 3
    schac_max_clusters: int = 20
    schac_population_weight: float = 0.3
    
    # SCHAC2 settings
    schac2_top_n_priority: int = 50
    schac2_population_threshold_pct: float = 0.05
    schac2_min_clusters: int = 5
    schac2_max_clusters: int = 25
    
    # Performance settings
    max_processing_time_minutes: int = 120
    enable_detailed_logging: bool = True

@dataclass
class ProcessingResult:
    """Result of processing a municipality"""
    municipality_code: str
    municipality_name: str
    population: int
    
    # Processing status
    success: bool
    processing_time: float
    error_message: Optional[str] = None
    
    # Model results
    dasymetric_success: bool = False
    dasymetric_nodes_count: int = 0
    dasymetric_processing_time: float = 0.0
    
    kmeans_success: bool = False
    kmeans_optimal_k: int = 0
    kmeans_processing_time: float = 0.0
    
    schac_success: bool = False
    schac_final_clusters: int = 0
    schac_processing_time: float = 0.0
    
    schac2_success: bool = False
    schac2_final_clusters: int = 0
    schac2_processing_time: float = 0.0
    schac2_reduction_ratio: float = 0.0
    
    # Output paths
    output_directory: Optional[Path] = None
    dasymetric_output_dir: Optional[Path] = None
    kmeans_output_dir: Optional[Path] = None
    schac_output_dir: Optional[Path] = None
    schac2_output_dir: Optional[Path] = None

class MunicipalityProcessor:
    """Processes a single municipality through all models"""
    
    def __init__(self, config: ProcessingConfig):
        """
        Initialize processor
        
        Args:
            config: Processing configuration
        """
        self.config = config
        self.logger = logging.getLogger(__name__)
        
    def process_municipality(self, municipality_data: MunicipalityData) -> ProcessingResult:
        """
        Process a municipality through all selected models
        
        Args:
            municipality_data: Municipality data to process
            
        Returns:
            ProcessingResult with outcomes of all models
        """
        start_time = time.time()
        
        self.logger.info(f"Starting processing for {municipality_data.municipality_name} "
                        f"(Code: {municipality_data.municipality_code}, "
                        f"Population: {municipality_data.population:,})")
        
        # Create output directory structure
        output_dir = self._create_output_directory(municipality_data)
        
        result = ProcessingResult(
            municipality_code=municipality_data.municipality_code,
            municipality_name=municipality_data.municipality_name,
            population=municipality_data.population,
            success=False,
            processing_time=0.0,
            output_directory=output_dir
        )
        
        try:
            # Step 1: Run Dasymetric Model
            # Available models (SCHAC removed due to inefficiency)
            dasymetric_nodes = None
            if 'dasymetric' in self.config.models_to_run:
                dasymetric_nodes, result = self._run_dasymetric_model(municipality_data, result, output_dir)
            
            if 'kmeans' in self.config.models_to_run and dasymetric_nodes:
                result = self._run_kmeans_model(dasymetric_nodes, result, output_dir)
            
            # SCHAC model disabled due to inefficiency - use SCHAC2 instead
            if 'schac' in self.config.models_to_run:
                self.logger.warning("SCHAC model skipped - inefficient. Use SCHAC2 instead.")
            
            if 'schac2' in self.config.models_to_run and dasymetric_nodes:
                result = self._run_schac2_model(dasymetric_nodes, result, output_dir)
            
            # Mark as successful if at least one model succeeded
            result.success = any([
                result.dasymetric_success,
                result.kmeans_success,
                result.schac_success,
                result.schac2_success
            ])
            
        except Exception as e:
            self.logger.error(f"Error processing {municipality_data.municipality_name}: {e}")
            result.error_message = str(e)
        
        result.processing_time = time.time() - start_time
        
        # Save processing summary
        self._save_processing_summary(result)
        
        self.logger.info(f"Completed processing for {municipality_data.municipality_name} "
                        f"in {result.processing_time:.2f}s (Success: {result.success})")
        
        return result
    
    def _create_output_directory(self, municipality_data: MunicipalityData) -> Path:
        """Create output directory structure for municipality"""
        if self.config.create_subdirectories:
            output_dir = (self.config.output_base_dir / 
                         f"{municipality_data.municipality_code}_{municipality_data.municipality_name.replace(' ', '_').replace(',', '')}")
        else:
            output_dir = self.config.output_base_dir
        
        output_dir.mkdir(parents=True, exist_ok=True)
        
        # Create model subdirectories
        for model_name in ['dasymetric', 'kmeans', 'schac', 'schac2']:
            (output_dir / model_name).mkdir(exist_ok=True)
        
        return output_dir
    
    def _run_dasymetric_model(self, 
                             municipality_data: MunicipalityData,
                             result: ProcessingResult,
                             output_dir: Path) -> tuple:
        """Run dasymetric model"""
        self.logger.info(f"Running Dasymetric Model for {municipality_data.municipality_name}")
        
        try:
            start_time = time.time()
            
            # Configure dasymetric model
            dasymetric_config = DasymetricConfig(
                grid_resolution=self.config.dasymetric_cell_size,
                target_crs=self.config.dasymetric_crs,
                export_formats=['geotiff', 'vector', 'summary']
            )
            
            # Load municipality boundary geometry for dasymetric model
            import geopandas as gpd
            from shapely.geometry import box
            
            # Create a simple municipality geometry (we'll need to load the actual boundary later)
            # For now, create a placeholder geometry
            municipality_geometry = gpd.GeoDataFrame(
                {'municipality_id': [municipality_data.municipality_code]},
                geometry=[box(0, 0, 1000, 1000)],  # Placeholder geometry
                crs=self.config.dasymetric_crs
            )
            
            # Run dasymetric model
            dasymetric_model = DasymetricModel(dasymetric_config)
            dasymetric_result = dasymetric_model.run_model_for_municipality(
                municipality_id=municipality_data.municipality_code,
                cat_file_path=str(municipality_data.cat_file_path),
                parcela_shapefile_path=str(municipality_data.shp_directory_path) if municipality_data.shp_directory_path else "",
                municipality_population=float(municipality_data.population),
                municipality_geometry=municipality_geometry
            )
            
            # Extract population nodes from dasymetric result
            population_nodes = self._extract_population_nodes_from_grid(dasymetric_result)
        
            # Debug: Check why we have 0 nodes
            if len(population_nodes) == 0:
                self.logger.warning(f"No population nodes extracted from dasymetric result")
                self.logger.warning(f"Population grid shape: {dasymetric_result.population_surface.population_grid.shape}")
                self.logger.warning(f"Population grid sum: {dasymetric_result.population_surface.population_grid.sum()}")
                self.logger.warning(f"Population grid max: {dasymetric_result.population_surface.population_grid.max()}")
        
            # Update result
            result.dasymetric_success = True
            result.dasymetric_nodes_count = len(population_nodes)
            result.dasymetric_processing_time = time.time() - start_time
            result.dasymetric_output_dir = output_dir / 'dasymetric'
        
            self.logger.info(f"Dasymetric model completed: {result.dasymetric_nodes_count} nodes "
                           f"in {result.dasymetric_processing_time:.2f}s")
            
            return population_nodes, result
            
        except Exception as e:
            self.logger.error(f"Dasymetric model failed: {e}")
            result.dasymetric_success = False
            result.error_message = f"Dasymetric: {str(e)}"
            return None, result
    
    def _run_kmeans_model(self, 
                         dasymetric_nodes: List,
                         result: ProcessingResult,
                         output_dir: Path) -> ProcessingResult:
        """Run K-means clustering model"""
        self.logger.info(f"Running K-means Clustering for {result.municipality_name}")
        
        try:
            start_time = time.time()
            
            # Configure K-means model
            kmeans_config = KMeansConfig(
                k_range=self.config.kmeans_k_range,
                k_selection_method=self.config.kmeans_method,
                generate_voronoi_regions=self.config.kmeans_generate_voronoi,
                export_formats=['csv', 'geojson', 'summary'],
                output_directory=output_dir / 'kmeans'
            )
            
            # Run K-means model
            kmeans_model = KMeansModel(kmeans_config)
            kmeans_result = kmeans_model.run_complete_model(dasymetric_nodes)
            
            # Update result
            result.kmeans_success = True
            result.kmeans_optimal_k = kmeans_result.optimal_k
            result.kmeans_processing_time = time.time() - start_time
            result.kmeans_output_dir = output_dir / 'kmeans'
            
            self.logger.info(f"K-means clustering completed: k={result.kmeans_optimal_k} "
                           f"in {result.kmeans_processing_time:.2f}s")
            
        except Exception as e:
            self.logger.error(f"K-means clustering failed: {e}")
            result.kmeans_success = False
            if not result.error_message:
                result.error_message = f"K-means: {str(e)}"
        
        return result
    
    def _run_schac_model(self,
                        dasymetric_nodes: List,
                        result: ProcessingResult,
                        output_dir: Path) -> ProcessingResult:
        """Run SCHAC clustering model"""
        self.logger.info(f"Running SCHAC Clustering for {result.municipality_name}")
        
        try:
            start_time = time.time()
            
            # Configure SCHAC model
            schac_config = SCHACConfig(
                min_clusters=self.config.schac_min_clusters,
                max_clusters=self.config.schac_max_clusters,
                population_weight=self.config.schac_population_weight,
                export_formats=['csv', 'geojson', 'summary'],
                output_directory=output_dir / 'schac'
            )
            
            # Run SCHAC model
            schac_model = SCHACModel(schac_config)
            schac_result = schac_model.run_complete_clustering(dasymetric_nodes)
            
            # Update result
            result.schac_success = True
            result.schac_final_clusters = len(schac_result.final_clusters)
            result.schac_processing_time = time.time() - start_time
            result.schac_output_dir = output_dir / 'schac'
            
            self.logger.info(f"SCHAC clustering completed: {result.schac_final_clusters} clusters "
                           f"in {result.schac_processing_time:.2f}s")
            
        except Exception as e:
            self.logger.error(f"SCHAC clustering failed: {e}")
            result.schac_success = False
            if not result.error_message:
                result.error_message = f"SCHAC: {str(e)}"
        
        return result
    
    def _run_schac2_model(self,
                         dasymetric_nodes: List,
                         result: ProcessingResult,
                         output_dir: Path) -> ProcessingResult:
        """Run SCHAC2 optimized clustering model"""
        self.logger.info(f"Running SCHAC2 Optimized Clustering for {result.municipality_name}")
        
        try:
            start_time = time.time()
            
            # Configure SCHAC2 model
            schac2_config = SCHAC2Config(
                top_n_priority_nodes=self.config.schac2_top_n_priority,
                population_threshold_pct=self.config.schac2_population_threshold_pct,
                min_clusters=self.config.schac2_min_clusters,
                max_clusters=self.config.schac2_max_clusters,
                export_formats=['csv', 'geojson', 'summary'],
                output_directory=output_dir / 'schac2'
            )
            
            # Convert nodes to DataFrame if needed
            if hasattr(dasymetric_nodes, '__iter__') and not isinstance(dasymetric_nodes, pd.DataFrame):
                # Convert Node objects to DataFrame
                node_data = []
                for node in dasymetric_nodes:
                    node_data.append({
                        'x': node.x,
                        'y': node.y,
                        'population': node.population,
                        'land_use': getattr(node, 'land_use', 'unknown'),
                        'geometry': f"POINT({node.x} {node.y})"
                    })
                dasymetric_df = pd.DataFrame(node_data)
            else:
                dasymetric_df = dasymetric_nodes
            
            # Run SCHAC2 model
            schac2_model = SCHAC2Model(schac2_config)
            schac2_result = schac2_model.run_complete_clustering(dasymetric_df)
            
            # Update result
            result.schac2_success = True
            result.schac2_final_clusters = len(schac2_result.final_population_nodes)
            result.schac2_processing_time = time.time() - start_time
            result.schac2_reduction_ratio = (len(dasymetric_nodes) / 
                                           len(schac2_result.final_population_nodes) 
                                           if len(schac2_result.final_population_nodes) > 0 else 0)
            result.schac2_output_dir = output_dir / 'schac2'
            
            self.logger.info(f"SCHAC2 clustering completed: {result.schac2_final_clusters} clusters "
                           f"({result.schac2_reduction_ratio:.1f}x reduction) "
                           f"in {result.schac2_processing_time:.2f}s")
            
        except Exception as e:
            self.logger.error(f"SCHAC2 clustering failed: {e}")
            result.schac2_success = False
            if not result.error_message:
                result.error_message = f"SCHAC2: {str(e)}"
        
        return result
    
    def _save_processing_summary(self, result: ProcessingResult):
        """Save processing summary to JSON file"""
        if result.output_directory:
            summary_path = result.output_directory / 'processing_summary.json'
            
            summary_data = {
                'municipality_info': {
                    'code': result.municipality_code,
                    'name': result.municipality_name,
                    'population': result.population
                },
                'processing_info': {
                    'timestamp': datetime.now().isoformat(),
                    'total_processing_time': result.processing_time,
                    'success': result.success,
                    'error_message': result.error_message
                },
                'model_results': {
                    'dasymetric': {
                        'success': result.dasymetric_success,
                        'nodes_count': result.dasymetric_nodes_count,
                        'processing_time': result.dasymetric_processing_time
                    },
                    'kmeans': {
                        'success': result.kmeans_success,
                        'optimal_k': result.kmeans_optimal_k,
                        'processing_time': result.kmeans_processing_time
                    },
                    'schac': {
                        'success': result.schac_success,
                        'final_clusters': result.schac_final_clusters,
                        'processing_time': result.schac_processing_time
                    },
                    'schac2': {
                        'success': result.schac2_success,
                        'final_clusters': result.schac2_final_clusters,
                        'reduction_ratio': result.schac2_reduction_ratio,
                        'processing_time': result.schac2_processing_time
                    }
                }
            }
            
            with open(summary_path, 'w', encoding='utf-8') as f:
                json.dump(summary_data, f, indent=2, ensure_ascii=False)
