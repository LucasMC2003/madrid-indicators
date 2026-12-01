"""
Style configuration and color schemes for spatial model visualization.

This module provides consistent styling, color schemes, and visual parameters
for different types of spatial population models and visualization modes.
"""

import matplotlib.pyplot as plt
import matplotlib.colors as mcolors
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass
from enum import Enum


class ModelType(Enum):
    """Enumeration of supported spatial model types."""
    CENTROID = "centroid"
    KMEANS = "kmeans" 
    SCHAC2 = "schac2"
    DASYMETRIC = "dasymetric"


@dataclass
class ModelColorScheme:
    """Color scheme configuration for a specific model type."""
    primary_color: str
    secondary_color: str
    node_color: str
    boundary_color: str
    fill_alpha: float
    line_alpha: float
    node_size: float
    line_width: float


class StyleConfig:
    """
    Centralized configuration for visualization styles and colors.
    
    Provides consistent styling across all visualization components with
    support for different model types and visualization modes.
    """
    
    def __init__(self):
        """Initialize style configuration with default color schemes."""
        self._setup_color_schemes()
        self._setup_base_styles()
        self._setup_comparison_styles()
    
    def _setup_color_schemes(self):
        """Setup color schemes for different model types."""
        self.model_colors = {
            ModelType.CENTROID: ModelColorScheme(
                primary_color='#2E86AB',      # Blue
                secondary_color='#A23B72',    # Pink
                node_color='#F18F01',         # Orange
                boundary_color='#2E86AB',
                fill_alpha=0.3,
                line_alpha=0.8,
                node_size=50,
                line_width=1.5
            ),
            ModelType.KMEANS: ModelColorScheme(
                primary_color='#C73E1D',      # Red
                secondary_color='#F18F01',    # Orange
                node_color='#2E86AB',         # Blue
                boundary_color='#C73E1D',
                fill_alpha=0.3,
                line_alpha=0.8,
                node_size=40,
                line_width=1.2
            ),
            ModelType.SCHAC2: ModelColorScheme(
                primary_color='#7209B7',      # Purple
                secondary_color='#560BAD',    # Dark purple
                node_color='#F72585',         # Pink
                boundary_color='#7209B7',
                fill_alpha=0.3,
                line_alpha=0.8,
                node_size=30,
                line_width=1.0
            ),
            ModelType.DASYMETRIC: ModelColorScheme(
                primary_color='#2F9B69',      # Green
                secondary_color='#1B5E20',    # Dark green
                node_color='#81C784',         # Light green
                boundary_color='#2F9B69',
                fill_alpha=0.2,
                line_alpha=0.6,
                node_size=20,
                line_width=0.8
            )
        }
    
    def _setup_base_styles(self):
        """Setup base styling parameters."""
        self.base_style = {
            'figure_size': (12, 10),
            'dpi': 300,
            'font_size': 10,
            'title_size': 14,
            'label_size': 12,
            'legend_size': 10,
            'grid_alpha': 0.3,
            'municipality_boundary_color': '#FF0000',
            'municipality_boundary_width': 4.0,
            'municipality_fill_alpha': 0.05,
            'background_color': '#FAFAFA'
        }
    
    def _setup_comparison_styles(self):
        """Setup styles for comparison visualizations."""
        self.comparison_style = {
            'overlay_alpha_primary': 0.6,
            'overlay_alpha_secondary': 0.4,
            'legend_position': 'upper right',
            'legend_frameon': True,
            'legend_fancybox': True,
            'legend_shadow': True,
            'grid_columns': 2,
            'grid_rows': 2,
            'subplot_padding': 0.3
        }
    
    def get_model_colors(self, model_type: ModelType) -> ModelColorScheme:
        """
        Get color scheme for a specific model type.
        
        Args:
            model_type: Type of spatial model
            
        Returns:
            ModelColorScheme: Color configuration for the model
        """
        return self.model_colors.get(model_type, self.model_colors[ModelType.CENTROID])
    
    def get_comparison_colors(self, model_types: List[ModelType]) -> List[ModelColorScheme]:
        """
        Get color schemes for model comparison.
        
        Args:
            model_types: List of model types to compare
            
        Returns:
            List[ModelColorScheme]: Color configurations for each model
        """
        return [self.get_model_colors(model_type) for model_type in model_types]
    
    def get_colormap(self, model_type: ModelType, n_colors: int = 10) -> mcolors.LinearSegmentedColormap:
        """
        Generate a colormap for population density visualization.
        
        Args:
            model_type: Type of spatial model
            n_colors: Number of color segments
            
        Returns:
            LinearSegmentedColormap: Matplotlib colormap
        """
        colors = self.get_model_colors(model_type)
        color_list = [colors.secondary_color, colors.primary_color]
        return mcolors.LinearSegmentedColormap.from_list(
            f"{model_type.value}_cmap", color_list, N=n_colors
        )
    
    def setup_matplotlib_style(self):
        """Apply global matplotlib style settings."""
        plt.style.use('default')
        plt.rcParams.update({
            'figure.figsize': self.base_style['figure_size'],
            'figure.dpi': self.base_style['dpi'],
            'font.size': self.base_style['font_size'],
            'axes.titlesize': self.base_style['title_size'],
            'axes.labelsize': self.base_style['label_size'],
            'legend.fontsize': self.base_style['legend_size'],
            'grid.alpha': self.base_style['grid_alpha'],
            'figure.facecolor': self.base_style['background_color'],
            'axes.facecolor': 'white',
            'axes.edgecolor': '#CCCCCC',
            'axes.linewidth': 0.8,
            'xtick.direction': 'out',
            'ytick.direction': 'out'
        })
    
    def get_population_color_scale(self, population_values: List[float], 
                                 model_type: ModelType) -> Tuple[float, float, mcolors.LinearSegmentedColormap]:
        """
        Generate color scale for population visualization.
        
        Args:
            population_values: Population values to scale
            model_type: Type of spatial model
            
        Returns:
            Tuple of (vmin, vmax, colormap) for population visualization
        """
        vmin = min(population_values) if population_values else 0
        vmax = max(population_values) if population_values else 1
        colormap = self.get_colormap(model_type)
        
        return vmin, vmax, colormap
    
    def get_model_legend_entry(self, model_type: ModelType, model_name: str) -> Dict:
        """
        Get legend entry configuration for a model.
        
        Args:
            model_type: Type of spatial model
            model_name: Display name for the model
            
        Returns:
            Dict: Legend entry configuration
        """
        colors = self.get_model_colors(model_type)
        
        return {
            'label': model_name,
            'color': colors.primary_color,
            'marker': 'o',
            'markersize': 8,
            'linestyle': '-',
            'linewidth': colors.line_width,
            'alpha': colors.line_alpha
        }


# Global style configuration instance
style_config = StyleConfig()
