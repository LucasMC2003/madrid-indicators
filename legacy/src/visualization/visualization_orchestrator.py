"""
Main orchestrator for spatial model visualization framework.

This module provides the central coordination for all visualization types,
data loading, and output management for spatial population model comparisons.
"""

import pandas as pd
import geopandas as gpd
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
import logging
import json

from .core.style_config import ModelType, style_config
from .visualizers.single_model import SingleModelVisualizer
from .visualizers.comparison import ComparisonVisualizer
from .visualizers.multi_model_grid import MultiModelGridVisualizer

logger = logging.getLogger(__name__)


class VisualizationOrchestrator:
    """
    Main orchestrator for spatial model visualization framework.
    
    Coordinates data loading, model preparation, and visualization generation
    across all visualization types with consistent styling and output management.
    """
    
    def __init__(self, municipality: str, output_dir: str = "visualization_outputs"):
        """
        Initialize visualization orchestrator.
        
        Args:
            municipality: Municipality name for visualization
            output_dir: Base directory for saving outputs
        """
        self.municipality = municipality
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        
        # Initialize visualizers
        self.single_visualizer = SingleModelVisualizer(municipality, str(self.output_dir))
        self.comparison_visualizer = ComparisonVisualizer(municipality, str(self.output_dir))
        self.grid_visualizer = MultiModelGridVisualizer(municipality, str(self.output_dir))
        
        # Model registry
        self.loaded_models = {}
        self.model_metadata = {}
        
        logger.info(f"Initialized visualization orchestrator for {municipality}")
    
    def load_model_data(self, model_name: str, model_type: ModelType,
                       data_path: str, **kwargs) -> bool:
        """
        Load spatial model data for visualization.
        
        Args:
            model_name: Display name for the model
            model_type: Type of spatial model
            data_path: Path to model data file
            **kwargs: Additional metadata and parameters
            
        Returns:
            bool: True if data loaded successfully
        """
        try:
            # Load data to all visualizers
            success = True
            success &= self.single_visualizer.load_model_data(model_name, model_type, data_path, **kwargs)
            success &= self.comparison_visualizer.load_model_data(model_name, model_type, data_path, **kwargs)
            success &= self.grid_visualizer.load_model_data(model_name, model_type, data_path, **kwargs)
            
            if success:
                self.loaded_models[model_name] = {
                    'type': model_type,
                    'path': data_path,
                    'metadata': kwargs
                }
                
                logger.info(f"Successfully loaded model '{model_name}' ({model_type.value})")
                return True
            else:
                logger.error(f"Failed to load model '{model_name}' to one or more visualizers")
                return False
                
        except Exception as e:
            logger.error(f"Error loading model '{model_name}': {str(e)}")
            return False
    
    def load_municipality_boundary(self, shapefile_path: Optional[str] = None) -> bool:
        """
        Load municipality boundary for all visualizers.
        
        Args:
            shapefile_path: Optional custom path to shapefile
            
        Returns:
            bool: True if boundary loaded successfully
        """
        try:
            success = True
            success &= self.single_visualizer.load_municipality_boundary(shapefile_path)
            success &= self.comparison_visualizer.load_municipality_boundary(shapefile_path)
            success &= self.grid_visualizer.load_municipality_boundary(shapefile_path)
            
            if success:
                logger.info("Successfully loaded municipality boundary for all visualizers")
            else:
                logger.warning("Failed to load municipality boundary for some visualizers")
            
            return success
            
        except Exception as e:
            logger.error(f"Error loading municipality boundary: {str(e)}")
            return False
    
    def create_single_model_visualization(self, model_name: str, **kwargs) -> str:
        """
        Create and save single model visualization.
        
        Args:
            model_name: Name of the model to visualize
            **kwargs: Visualization parameters
            
        Returns:
            str: Path to saved visualization
        """
        if model_name not in self.loaded_models:
            raise ValueError(f"Model '{model_name}' not loaded")
        
        try:
            output_path = self.single_visualizer.save_model_visualization(model_name, **kwargs)
            logger.info(f"Created single model visualization: {output_path}")
            return output_path
            
        except Exception as e:
            logger.error(f"Error creating single model visualization for '{model_name}': {str(e)}")
            raise
    
    def create_comparison_visualization(self, model1_name: str, model2_name: str,
                                     comparison_mode: str = "overlay", **kwargs) -> str:
        """
        Create and save model comparison visualization.
        
        Args:
            model1_name: Name of the first model
            model2_name: Name of the second model
            comparison_mode: "overlay", "side_by_side", or "difference"
            **kwargs: Visualization parameters
            
        Returns:
            str: Path to saved visualization
        """
        for model_name in [model1_name, model2_name]:
            if model_name not in self.loaded_models:
                raise ValueError(f"Model '{model_name}' not loaded")
        
        try:
            output_path = self.comparison_visualizer.save_comparison_visualization(
                model1_name, model2_name, comparison_mode, **kwargs
            )
            logger.info(f"Created comparison visualization: {output_path}")
            return output_path
            
        except Exception as e:
            logger.error(f"Error creating comparison visualization: {str(e)}")
            raise
    
    def create_grid_visualization(self, model_names: Optional[List[str]] = None,
                                grid_layout: Optional[Tuple[int, int]] = None,
                                **kwargs) -> str:
        """
        Create and save multi-model grid visualization.
        
        Args:
            model_names: List of model names to include (None for all)
            grid_layout: Grid layout specification
            **kwargs: Visualization parameters
            
        Returns:
            str: Path to saved visualization
        """
        if model_names is None:
            model_names = list(self.loaded_models.keys())
        
        for model_name in model_names:
            if model_name not in self.loaded_models:
                raise ValueError(f"Model '{model_name}' not loaded")
        
        try:
            output_path = self.grid_visualizer.save_grid_visualization(
                model_names, grid_layout, **kwargs
            )
            logger.info(f"Created grid visualization: {output_path}")
            return output_path
            
        except Exception as e:
            logger.error(f"Error creating grid visualization: {str(e)}")
            raise
    
    def create_comprehensive_visualization_suite(self, **kwargs) -> Dict[str, List[str]]:
        """
        Create a comprehensive suite of all visualization types.
        
        Args:
            **kwargs: Visualization parameters
            
        Returns:
            Dict mapping visualization types to lists of output paths
        """
        results = {
            'single_models': [],
            'comparisons': [],
            'grids': []
        }
        
        model_names = list(self.loaded_models.keys())
        
        if not model_names:
            logger.warning("No models loaded for comprehensive visualization suite")
            return results
        
        try:
            # Create single model visualizations
            logger.info("Creating single model visualizations...")
            for model_name in model_names:
                try:
                    path = self.create_single_model_visualization(model_name, **kwargs)
                    results['single_models'].append(path)
                except Exception as e:
                    logger.warning(f"Failed to create single model visualization for '{model_name}': {str(e)}")
            
            # Create comparison visualizations (all pairs)
            logger.info("Creating comparison visualizations...")
            for i, model1 in enumerate(model_names):
                for j, model2 in enumerate(model_names[i+1:], i+1):
                    try:
                        # Create overlay comparison
                        path = self.create_comparison_visualization(
                            model1, model2, "overlay", **kwargs
                        )
                        results['comparisons'].append(path)
                        
                        # Create side-by-side comparison
                        path = self.create_comparison_visualization(
                            model1, model2, "side_by_side", **kwargs
                        )
                        results['comparisons'].append(path)
                        
                    except Exception as e:
                        logger.warning(f"Failed to create comparison visualization for '{model1}' vs '{model2}': {str(e)}")
            
            # Create grid visualizations
            logger.info("Creating grid visualizations...")
            try:
                # All models grid
                path = self.create_grid_visualization(model_names, **kwargs)
                results['grids'].append(path)
                
                # Subsets if many models
                if len(model_names) > 4:
                    # First 4 models
                    path = self.create_grid_visualization(model_names[:4], **kwargs)
                    results['grids'].append(path)
                    
            except Exception as e:
                logger.warning(f"Failed to create grid visualizations: {str(e)}")
            
            # Save suite summary
            self._save_suite_summary(results)
            
            logger.info(f"Created comprehensive visualization suite: {sum(len(v) for v in results.values())} files")
            return results
            
        except Exception as e:
            logger.error(f"Error creating comprehensive visualization suite: {str(e)}")
            raise
    
    def load_models_from_directory(self, models_config: Dict[str, Dict[str, Any]]) -> int:
        """
        Load multiple models from configuration.
        
        Args:
            models_config: Dictionary mapping model names to configuration dicts
                          Each config should have: 'type', 'path', and optional metadata
            
        Returns:
            int: Number of models successfully loaded
        """
        loaded_count = 0
        
        for model_name, config in models_config.items():
            try:
                model_type_str = config['type']
                model_type = ModelType(model_type_str.lower())
                data_path = config['path']
                metadata = {k: v for k, v in config.items() if k not in ['type', 'path']}
                
                if self.load_model_data(model_name, model_type, data_path, **metadata):
                    loaded_count += 1
                    
            except Exception as e:
                logger.error(f"Failed to load model '{model_name}' from config: {str(e)}")
        
        logger.info(f"Loaded {loaded_count}/{len(models_config)} models from configuration")
        return loaded_count
    
    def get_visualization_summary(self) -> Dict[str, Any]:
        """
        Get summary of loaded models and visualization capabilities.
        
        Returns:
            Dict with summary information
        """
        summary = {
            'municipality': self.municipality,
            'output_directory': str(self.output_dir),
            'loaded_models': len(self.loaded_models),
            'models': {},
            'visualization_types': {
                'single_model': True,
                'comparison': len(self.loaded_models) >= 2,
                'grid': len(self.loaded_models) >= 1
            },
            'possible_comparisons': max(0, len(self.loaded_models) * (len(self.loaded_models) - 1) // 2)
        }
        
        for model_name, model_info in self.loaded_models.items():
            summary['models'][model_name] = {
                'type': model_info['type'].value,
                'path': model_info['path'],
                'metadata': model_info['metadata']
            }
        
        return summary
    
    def _save_suite_summary(self, results: Dict[str, List[str]]) -> None:
        """Save comprehensive suite summary."""
        try:
            summary = {
                'municipality': self.municipality,
                'generation_timestamp': pd.Timestamp.now().isoformat(),
                'models_included': list(self.loaded_models.keys()),
                'visualizations_created': {
                    'single_models': len(results['single_models']),
                    'comparisons': len(results['comparisons']),
                    'grids': len(results['grids']),
                    'total': sum(len(v) for v in results.values())
                },
                'output_files': results
            }
            
            summary_path = self.output_dir / f"{self.municipality}_visualization_suite_summary.json"
            with open(summary_path, 'w') as f:
                json.dump(summary, f, indent=2)
                
            logger.info(f"Saved visualization suite summary: {summary_path}")
            
        except Exception as e:
            logger.warning(f"Failed to save suite summary: {str(e)}")


def create_zona_sur_models_config() -> Dict[str, Dict[str, Any]]:
    """
    Create configuration for Zona Sur models based on existing output files.
    
    Returns:
        Dict with model configurations for Zona Sur
    """
    base_path = "results_zona_sur"
    
    models_config = {
        "SCHAC2 Unified": {
            "type": "schac2",
            "path": f"{base_path}/zona_sur_schac2_unified.csv",
            "description": "SCHAC2 unified population nodes for Zona Sur region"
        }
    }
    
    # Add other models if they exist
    additional_models = {
        "Dasymetric Nodes": {
            "type": "dasymetric", 
            "path": f"{base_path}/zona_sur_dasymetric_nodes.csv"
        },
        "K-means Clusters": {
            "type": "kmeans",
            "path": f"{base_path}/zona_sur_kmeans_clusters.csv"
        }
    }
    
    for name, config in additional_models.items():
        try:
            if Path(config["path"]).exists():
                models_config[name] = config
        except:
            pass
    
    return models_config
