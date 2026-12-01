"""
Indicator visualizer for creating color-gradient maps of spatial indicators.

This module provides visualization capabilities for continuous indicator surfaces
with customizable color schemes, legends, and styling options.
"""

import logging
import numpy as np
import pandas as pd
import geopandas as gpd
import matplotlib.pyplot as plt
import matplotlib.colors as mcolors
from matplotlib.colors import LinearSegmentedColormap, Normalize
from matplotlib.patches import Rectangle
from matplotlib.contour import QuadContourSet
from typing import Dict, List, Optional, Tuple, Union, Any
from pathlib import Path

from ..core.base_visualizer import BaseVisualizer
from ..core.style_config import StyleConfig
from .surface_generator import SurfaceGenerator

logger = logging.getLogger(__name__)


class IndicatorVisualizer(BaseVisualizer):
    """
    Visualizer for spatial indicator surfaces with color gradients.
    
    Creates professional cartographic visualizations of continuous indicator
    surfaces with customizable color schemes and styling.
    """
    
    def __init__(self, municipality: str, output_dir: str = "indicator_visualizations"):
        """
        Initialize indicator visualizer.
        
        Args:
            municipality: Municipality name
            output_dir: Output directory for visualizations
        """
        super().__init__(municipality, output_dir)
        
        # Define color schemes for different indicator types
        self.color_schemes = {
            'accessibility': {
                'colors': ['#d73027', '#f46d43', '#fdae61', '#fee08b', 
                          '#e6f598', '#abdda4', '#66c2a5', '#3288bd'],
                'name': 'Accessibility (Red-Blue)',
                'reverse': False
            },
            'proximity': {
                'colors': ['#762a83', '#9970ab', '#c2a5cf', '#e7d4e8',
                          '#f7f7f7', '#d9f0d3', '#a6dba0', '#5aae61'],
                'name': 'Proximity (Purple-Green)',
                'reverse': True
            },
            'density': {
                'colors': ['#ffffcc', '#ffeda0', '#fed976', '#feb24c',
                          '#fd8d3c', '#fc4e2a', '#e31a1c', '#b10026'],
                'name': 'Density (Yellow-Red)',
                'reverse': False
            },
            'quality': {
                'colors': ['#f7fcf0', '#e0f3db', '#ccebc5', '#a8ddb5',
                          '#7bccc4', '#4eb3d3', '#2b8cbe', '#08589e'],
                'name': 'Quality (Light-Blue)',
                'reverse': False
            },
            'viridis': {
                'colors': plt.cm.viridis.colors,
                'name': 'Viridis',
                'reverse': False
            },
            'plasma': {
                'colors': plt.cm.plasma.colors,
                'name': 'Plasma',
                'reverse': False
            }
        }
        
        logger.info(f"Initialized indicator visualizer for {municipality}")
    
    def create_indicator_surface_map(self, surface_data: Dict[str, Any],
                                   indicator_name: str,
                                   color_scheme: str = 'accessibility',
                                   title: Optional[str] = None,
                                   show_contours: bool = False,
                                   contour_levels: int = 8,
                                   alpha: float = 0.8,
                                   **kwargs) -> plt.Figure:
        """
        Create indicator surface visualization with color gradients.
        
        Args:
            surface_data: Surface data from SurfaceGenerator
            indicator_name: Name of the indicator being visualized
            color_scheme: Color scheme to use
            title: Optional custom title
            show_contours: Whether to show contour lines
            contour_levels: Number of contour levels
            alpha: Transparency of surface
            **kwargs: Additional styling parameters
            
        Returns:
            Matplotlib figure with the visualization
        """
        try:
            # Extract surface components
            X_grid = surface_data['X_grid']
            Y_grid = surface_data['Y_grid']
            Z_surface = surface_data['Z_surface']
            stats = surface_data['statistics']
            
            # Create figure and axis
            fig, ax = plt.subplots(figsize=self.style_config.base_style['figure_size'],
                                 dpi=self.style_config.base_style['dpi'])
            
            # Setup map axes
            if title is None:
                title = f"{self.municipality.title()} - {indicator_name} Surface"
            ax = self.setup_map_axes(ax, title)
            
            # Get color scheme
            cmap = self._get_colormap(color_scheme)
            
            # Create normalization
            vmin = kwargs.get('vmin', stats['min_value'])
            vmax = kwargs.get('vmax', stats['max_value'])
            norm = Normalize(vmin=vmin, vmax=vmax)
            
            # Plot surface
            im = ax.contourf(X_grid, Y_grid, Z_surface, 
                           levels=50, cmap=cmap, norm=norm, alpha=alpha,
                           extend='both')
            
            # Add contour lines if requested
            if show_contours:
                contour_levels_array = np.linspace(vmin, vmax, contour_levels)
                cs = ax.contour(X_grid, Y_grid, Z_surface, 
                              levels=contour_levels_array, 
                              colors='black', alpha=0.3, linewidths=0.5)
                ax.clabel(cs, inline=True, fontsize=8, fmt='%.3f')
            
            # Plot municipality boundary
            self.plot_municipality_boundary(ax)
            
            # Add colorbar
            self._add_colorbar(fig, ax, im, indicator_name, stats)
            
            # Add statistics text
            if kwargs.get('show_stats', True):
                self._add_statistics_text(ax, stats, indicator_name)
            
            # Set axis properties
            ax.set_xlabel('X Coordinate (m)', fontsize=self.style_config.base_style['label_size'])
            ax.set_ylabel('Y Coordinate (m)', fontsize=self.style_config.base_style['label_size'])
            
            # Adjust layout
            plt.tight_layout()
            
            logger.info(f"Created indicator surface map for {indicator_name}")
            return fig
            
        except Exception as e:
            logger.error(f"Error creating indicator surface map: {str(e)}")
            raise
    
    def create_comparative_surface_map(self, surface_data_list: List[Dict[str, Any]],
                                     indicator_names: List[str],
                                     color_schemes: Optional[List[str]] = None,
                                     title: Optional[str] = None,
                                     layout: Tuple[int, int] = None,
                                     **kwargs) -> plt.Figure:
        """
        Create comparative visualization of multiple indicator surfaces.
        
        Args:
            surface_data_list: List of surface data dictionaries
            indicator_names: List of indicator names
            color_schemes: Optional list of color schemes for each surface
            title: Optional overall title
            layout: Grid layout (rows, cols)
            **kwargs: Additional styling parameters
            
        Returns:
            Matplotlib figure with comparative visualization
        """
        try:
            n_surfaces = len(surface_data_list)
            
            if layout is None:
                # Auto-determine layout
                if n_surfaces <= 2:
                    layout = (1, n_surfaces)
                elif n_surfaces <= 4:
                    layout = (2, 2)
                else:
                    layout = (2, 3)
            
            # Create figure with subplots
            fig, axes = plt.subplots(layout[0], layout[1], 
                                   figsize=(layout[1] * 6, layout[0] * 5),
                                   dpi=self.style_config.base_style['dpi'])
            
            if n_surfaces == 1:
                axes = [axes]
            elif layout[0] == 1 or layout[1] == 1:
                axes = axes.flatten()
            else:
                axes = axes.flatten()
            
            # Set default color schemes
            if color_schemes is None:
                color_schemes = ['accessibility', 'proximity', 'density', 'quality', 'viridis', 'plasma']
            
            # Plot each surface
            for i, (surface_data, indicator_name) in enumerate(zip(surface_data_list, indicator_names)):
                if i >= len(axes):
                    break
                
                ax = axes[i]
                color_scheme = color_schemes[i % len(color_schemes)]
                
                # Extract surface components
                X_grid = surface_data['X_grid']
                Y_grid = surface_data['Y_grid']
                Z_surface = surface_data['Z_surface']
                stats = surface_data['statistics']
                
                # Setup axis
                ax.set_title(f"{indicator_name}", fontsize=12, fontweight='bold')
                ax.set_aspect('equal')
                
                # Get colormap and normalization
                cmap = self._get_colormap(color_scheme)
                norm = Normalize(vmin=stats['min_value'], vmax=stats['max_value'])
                
                # Plot surface
                im = ax.contourf(X_grid, Y_grid, Z_surface, 
                               levels=30, cmap=cmap, norm=norm, alpha=0.8)
                
                # Plot boundary
                if self.municipality_boundary is not None:
                    self.municipality_boundary.plot(ax=ax, facecolor='none', 
                                                   edgecolor='red', linewidth=2, alpha=1.0)
                
                # Add colorbar for each subplot
                cbar = plt.colorbar(im, ax=ax, shrink=0.8)
                cbar.set_label(indicator_name, rotation=270, labelpad=15)
                
                # Set labels
                ax.set_xlabel('X (m)', fontsize=10)
                ax.set_ylabel('Y (m)', fontsize=10)
            
            # Hide unused subplots
            for i in range(n_surfaces, len(axes)):
                axes[i].set_visible(False)
            
            # Set overall title
            if title is None:
                title = f"{self.municipality.title()} - Indicator Comparison"
            fig.suptitle(title, fontsize=16, fontweight='bold', y=0.95)
            
            plt.tight_layout(rect=[0, 0.03, 1, 0.93])
            
            logger.info(f"Created comparative surface map with {n_surfaces} indicators")
            return fig
            
        except Exception as e:
            logger.error(f"Error creating comparative surface map: {str(e)}")
            raise
    
    def _get_colormap(self, color_scheme: str) -> LinearSegmentedColormap:
        """
        Get colormap for the specified color scheme.
        
        Args:
            color_scheme: Name of color scheme
            
        Returns:
            Matplotlib colormap
        """
        if color_scheme not in self.color_schemes:
            logger.warning(f"Unknown color scheme '{color_scheme}', using 'accessibility'")
            color_scheme = 'accessibility'
        
        scheme = self.color_schemes[color_scheme]
        colors = scheme['colors']
        
        if scheme.get('reverse', False):
            colors = colors[::-1]
        
        cmap = LinearSegmentedColormap.from_list(scheme['name'], colors, N=256)
        return cmap
    
    def _add_colorbar(self, fig: plt.Figure, ax: plt.Axes, 
                     im: QuadContourSet, indicator_name: str,
                     stats: Dict[str, Any]) -> None:
        """
        Add colorbar to the visualization.
        
        Args:
            fig: Matplotlib figure
            ax: Matplotlib axes
            im: Contour plot object
            indicator_name: Name of indicator
            stats: Surface statistics
        """
        # Create colorbar
        cbar = plt.colorbar(im, ax=ax, shrink=0.8, aspect=30)
        
        # Set label
        cbar.set_label(f"{indicator_name} Value", 
                      rotation=270, labelpad=20,
                      fontsize=self.style_config.base_style['label_size'])
        
        # Format ticks
        cbar.ax.tick_params(labelsize=self.style_config.base_style['font_size'])
    
    def _add_statistics_text(self, ax: plt.Axes, stats: Dict[str, Any],
                           indicator_name: str) -> None:
        """
        Add statistics text box to the visualization.
        
        Args:
            ax: Matplotlib axes
            stats: Surface statistics
            indicator_name: Name of indicator
        """
        stats_text = (
            f"{indicator_name} Statistics:\n"
            f"Min: {stats['min_value']:.4f}\n"
            f"Max: {stats['max_value']:.4f}\n"
            f"Mean: {stats['mean_value']:.4f}\n"
            f"Coverage: {stats['coverage_percent']:.1f}%"
        )
        
        # Add text box
        ax.text(0.02, 0.98, stats_text, transform=ax.transAxes,
               verticalalignment='top', bbox=dict(boxstyle='round',
               facecolor='white', alpha=0.8),
               fontsize=self.style_config.base_style['font_size'])
    
    def save_indicator_visualization(self, fig: plt.Figure, 
                                   indicator_name: str,
                                   output_filename: Optional[str] = None,
                                   **kwargs) -> str:
        """
        Save indicator visualization to file.
        
        Args:
            fig: Matplotlib figure to save
            indicator_name: Name of indicator
            output_filename: Optional custom filename
            **kwargs: Additional save parameters
            
        Returns:
            Path to saved file
        """
        if output_filename is None:
            safe_name = indicator_name.lower().replace(' ', '_').replace('/', '_')
            output_filename = f"{self.municipality}_{safe_name}_surface.png"
        
        return self.save_visualization(fig, output_filename, **kwargs)
    
    def create_visualization(self, **kwargs) -> plt.Figure:
        """
        Create indicator surface visualization (implementation of abstract method).
        
        This method provides the required implementation of the abstract method
        from BaseVisualizer. For indicator visualizations, use the specific
        methods like create_surface_map() or create_comparative_map().
        
        Args:
            **kwargs: Visualization parameters
            
        Returns:
            Matplotlib figure
        """
        # Default implementation creates a basic surface map
        surface_data = kwargs.get('surface_data')
        indicator_name = kwargs.get('indicator_name', 'Indicator')
        
        if surface_data is None:
            raise ValueError("surface_data is required for indicator visualization")
        
        return self.create_surface_map(surface_data, indicator_name, **kwargs)
