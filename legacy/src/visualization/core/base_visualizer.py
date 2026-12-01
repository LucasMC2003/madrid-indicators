"""
Base visualizer class providing common functionality for all visualization types.

This module defines the abstract base class and common utilities shared across
all spatial model visualizers.
"""

import matplotlib.pyplot as plt
import pandas as pd
import geopandas as gpd
from abc import ABC, abstractmethod
from typing import Dict, List, Optional, Tuple, Any
import logging
from pathlib import Path

from .style_config import StyleConfig, ModelType, style_config
from .spatial_utils import SpatialUtils, VoronoiGenerator

logger = logging.getLogger(__name__)


class BaseVisualizer(ABC):
    """
    Abstract base class for all spatial model visualizers.
    
    Provides common functionality including data loading, coordinate handling,
    styling setup, and export capabilities shared across all visualization types.
    """
    
    def __init__(self, municipality: str, output_dir: str = "visualization_outputs"):
        """
        Initialize base visualizer.
        
        Args:
            municipality: Municipality name for visualization
            output_dir: Directory for saving visualization outputs
        """
        self.municipality = municipality
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        
        # Initialize style configuration
        self.style_config = style_config
        self.style_config.setup_matplotlib_style()
        
        # Initialize spatial utilities
        self.spatial_utils = SpatialUtils()
        
        # Data storage
        self.municipality_boundary = None
        self.models_data = {}
        
        logger.info(f"Initialized visualizer for municipality: {municipality}")
    
    def load_municipality_boundary(self, shapefile_path: Optional[str] = None) -> bool:
        """
        Load municipality boundary shapefile.
        
        Args:
            shapefile_path: Optional custom path to shapefile
            
        Returns:
            bool: True if boundary loaded successfully
        """
        try:
            if shapefile_path:
                self.municipality_boundary = gpd.read_file(shapefile_path)
            else:
                self.municipality_boundary = self.spatial_utils.load_municipality_shapefile(
                    self.municipality
                )
            
            if self.municipality_boundary is not None:
                logger.info(f"Loaded municipality boundary: {len(self.municipality_boundary)} features")
                return True
            else:
                logger.warning("Failed to load municipality boundary")
                return False
                
        except Exception as e:
            logger.error(f"Error loading municipality boundary: {str(e)}")
            return False
    
    def load_model_data(self, model_name: str, model_type: ModelType, 
                       data_path: str, **kwargs) -> bool:
        """
        Load spatial model data from file.
        
        Args:
            model_name: Display name for the model
            model_type: Type of spatial model
            data_path: Path to model data file
            **kwargs: Additional parameters for data loading
            
        Returns:
            bool: True if data loaded successfully
        """
        try:
            # Determine file type and load accordingly
            if data_path.endswith('.csv'):
                data = pd.read_csv(data_path)
            elif data_path.endswith('.geojson'):
                data = gpd.read_file(data_path)
            else:
                raise ValueError(f"Unsupported file format: {data_path}")
            
            # Store model data with metadata
            self.models_data[model_name] = {
                'data': data,
                'type': model_type,
                'path': data_path,
                'metadata': kwargs
            }
            
            logger.info(f"Loaded model '{model_name}' ({model_type.value}): {len(data)} records")
            return True
            
        except Exception as e:
            logger.error(f"Error loading model data '{model_name}': {str(e)}")
            return False
    
    def prepare_model_geometries(self, model_name: str) -> Optional[gpd.GeoDataFrame]:
        """
        Prepare geometric representations for a model.
        
        Args:
            model_name: Name of the model to prepare
            
        Returns:
            GeoDataFrame with geometric representations or None if failed
        """
        if model_name not in self.models_data:
            logger.error(f"Model '{model_name}' not found in loaded data")
            return None
        
        model_info = self.models_data[model_name]
        data = model_info['data']
        model_type = model_info['type']
        
        try:
            if isinstance(data, gpd.GeoDataFrame):
                # Already has geometry
                return data
            
            # Convert to GeoDataFrame based on model type
            if model_type == ModelType.CENTROID:
                # Create point geometries and circular areas
                gdf = self.spatial_utils.points_to_geopandas(data)
                areas = self.spatial_utils.calculate_centroid_areas(
                    data, self.municipality_boundary
                )
                gdf['area_geometry'] = areas
                
            elif model_type == ModelType.KMEANS:
                # Create Voronoi regions - first convert to points
                gdf = self.spatial_utils.points_to_geopandas(data)
                # TODO: Add Voronoi generation if needed
                # voronoi_gen = VoronoiGenerator(self.municipality_boundary)
                # gdf = voronoi_gen.generate_voronoi_from_dataframe(data)
                
            elif model_type == ModelType.SCHAC2:
                # Use existing geometries or create points
                gdf = self.spatial_utils.points_to_geopandas(data)
                
            elif model_type == ModelType.DASYMETRIC:
                # Handle dasymetric parcels (might be complex)
                if 'geometry' in data.columns:
                    gdf = gpd.GeoDataFrame(data)
                else:
                    gdf = self.spatial_utils.points_to_geopandas(data)
            
            else:
                # Default: create point geometries
                gdf = self.spatial_utils.points_to_geopandas(data)
            
            logger.info(f"Prepared geometries for model '{model_name}' ({model_type.value})")
            return gdf
            
        except Exception as e:
            logger.error(f"Error preparing geometries for model '{model_name}': {str(e)}")
            return None
    
    def setup_map_axes(self, ax: plt.Axes, title: str = "") -> plt.Axes:
        """
        Setup map axes with consistent styling.
        
        Args:
            ax: Matplotlib axes to setup
            title: Optional title for the map
            
        Returns:
            Configured matplotlib axes
        """
        # Set equal aspect ratio for proper geographic display
        ax.set_aspect('equal')
        
        # Add title if provided
        if title:
            ax.set_title(title, fontsize=self.style_config.base_style['title_size'], 
                        fontweight='bold', pad=20)
        
        # Setup grid
        ax.grid(True, alpha=self.style_config.base_style['grid_alpha'], 
               linestyle='--', linewidth=0.5)
        
        # Remove axis labels for cleaner look
        ax.set_xlabel('')
        ax.set_ylabel('')
        
        # Style axis
        ax.spines['top'].set_visible(False)
        ax.spines['right'].set_visible(False)
        ax.spines['bottom'].set_color('#CCCCCC')
        ax.spines['left'].set_color('#CCCCCC')
        
        return ax
    
    def plot_municipality_boundary(self, ax: plt.Axes, **kwargs) -> None:
        """
        Plot municipality boundary on the given axes.
        
        Args:
            ax: Matplotlib axes to plot on
            **kwargs: Additional styling parameters
        """
        if self.municipality_boundary is not None:
            boundary_style = {
                'facecolor': 'none',
                'edgecolor': self.style_config.base_style['municipality_boundary_color'],
                'linewidth': self.style_config.base_style['municipality_boundary_width'],
                'alpha': 1.0,
                'zorder': 100,  # Higher z-order to ensure it's on top
                'linestyle': '-'  # Solid line
            }
            boundary_style.update(kwargs)
            
            self.municipality_boundary.plot(ax=ax, **boundary_style)
    
    def add_legend(self, ax: plt.Axes, legend_elements: List[Dict], **kwargs) -> None:
        """
        Add legend to the plot.
        
        Args:
            ax: Matplotlib axes to add legend to
            legend_elements: List of legend element configurations
            **kwargs: Additional legend parameters
        """
        if not legend_elements:
            return
        
        legend_style = {
            'loc': self.style_config.comparison_style['legend_position'],
            'frameon': self.style_config.comparison_style['legend_frameon'],
            'fancybox': self.style_config.comparison_style['legend_fancybox'],
            'shadow': self.style_config.comparison_style['legend_shadow'],
            'fontsize': self.style_config.base_style['legend_size']
        }
        legend_style.update(kwargs)
        
        # Create legend handles
        handles = []
        labels = []
        
        for element in legend_elements:
            handles.append(plt.Line2D([0], [0], **element))
            labels.append(element.get('label', ''))
        
        ax.legend(handles, labels, **legend_style)
    
    def save_visualization(self, fig: plt.Figure, filename: str, **kwargs) -> str:
        """
        Save visualization to file.
        
        Args:
            fig: Matplotlib figure to save
            filename: Output filename (without extension)
            **kwargs: Additional save parameters
            
        Returns:
            str: Path to saved file
        """
        save_params = {
            'dpi': self.style_config.base_style['dpi'],
            'bbox_inches': 'tight',
            'facecolor': 'white',
            'edgecolor': 'none'
        }
        save_params.update(kwargs)
        
        # Save as PNG and PDF
        png_path = self.output_dir / f"{filename}.png"
        pdf_path = self.output_dir / f"{filename}.pdf"
        
        fig.savefig(png_path, format='png', **save_params)
        fig.savefig(pdf_path, format='pdf', **save_params)
        
        logger.info(f"Saved visualization: {png_path}")
        return str(png_path)
    
    @abstractmethod
    def create_visualization(self, **kwargs) -> plt.Figure:
        """
        Create the main visualization.
        
        This method must be implemented by subclasses to define
        the specific visualization logic.
        
        Returns:
            matplotlib.figure.Figure: The created visualization
        """
        pass
    
    def get_model_summary(self) -> Dict[str, Any]:
        """
        Get summary information about loaded models.
        
        Returns:
            Dict with model summary information
        """
        summary = {
            'municipality': self.municipality,
            'models_count': len(self.models_data),
            'has_boundary': self.municipality_boundary is not None,
            'models': {}
        }
        
        for model_name, model_info in self.models_data.items():
            data = model_info['data']
            summary['models'][model_name] = {
                'type': model_info['type'].value,
                'records': len(data),
                'columns': list(data.columns) if hasattr(data, 'columns') else [],
                'path': model_info['path']
            }
        
        return summary
